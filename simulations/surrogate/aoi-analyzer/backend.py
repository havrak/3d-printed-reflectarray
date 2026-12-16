"""
Talking to CST: change the scan angle, solve, read the reflection matrix.

Mirrors ``cst-optimizer/backend.py``, with two differences that follow from
what is being measured.

The geometry is fixed. Only ``theta`` and ``phi`` move, and those are ordinary
project parameters, so a solve is one ``session.apply`` and one ``solve``.

The mesh is frozen for the whole sweep. An adaptive mesh makes the
discretisation a function of the solve, and here the angle-to-angle difference
*is* the measurement -- a mesh that moves between angles would be measured
along with the physics. ``cst-optimizer`` freezes the mesh for a different
reason (so that a search compares geometries rather than meshes) but the same
VBA does both jobs.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import config
import deembed
import store as store_mod

try:
    import sweeprunner
    from sweeprunner import runner as sweep_runner
    from sweeprunner import touchstone
except ImportError as exc:  # pragma: no cover - environment problem
    raise ImportError(
        "sweeprunner is not importable. It is installed with pip "
        "(`python -m pip install -e lib/CST-Sweep-Runner`) and pulls py4cst in "
        "as a dependency."
    ) from exc


# --------------------------------------------------------------------------- #
# The frozen mesh
# --------------------------------------------------------------------------- #
#
# ``SetMeshType`` is a method of ``MeshSettings``; ``Mesh`` carries the
# steps-per-wavelength value. Written to mirror the history entries the
# project already contains.

_FROZEN_MESH_VBA = """
With MeshSettings
    .SetMeshType "Tet"
End With
With Mesh
    .SetCreator "High Frequency"
    .MeshType "Tetrahedral"
    .StepsPerWavelengthTet {steps}
End With
"""


# --------------------------------------------------------------------------- #
# Backend
# --------------------------------------------------------------------------- #

@dataclass
class CstBackend:
    """
    Solver callable backed by a live CST session.

    The session is opened on the first solve, not in the constructor: a CST
    instance takes tens of seconds to become usable and holds a licence seat
    while it lives.

    Not thread-safe. The solver serialises its own queue and a second thread
    would only add failure modes.

    Parameters
    ----------
    project
        Path to the ``.cst`` project.
    out_dir
        Where the run store lives. Created on first write.
    cst_install
        Override the CST installation directory; None auto-discovers.
    reuse_existing
        Attach to an already-open instance of this project instead of spawning
        one. Almost always what you want: the GUI shows the solve, and
        spawning is far slower than attaching.
    phase_mode
        Passed to ``deembed.deembed_phase``. ``"relative"`` keeps the dataset's
        reference; see that function.
    """

    project: Path
    out_dir: Path
    cst_install: Path | None = None
    reuse_existing: bool = True
    phase_mode: str = "relative"

    store: store_mod.RunStore = field(init=False)
    _session: object | None = field(default=None, init=False, repr=False)
    _mesh_done: bool = field(default=False, init=False, repr=False)
    _terms: list[str] | None = field(default=None, init=False, repr=False)
    _n_ports: int = field(default=0, init=False, repr=False)
    _last_wall_time_s: float = field(default=float("nan"), init=False, repr=False)

    def __post_init__(self) -> None:
        self.project = Path(self.project)
        self.out_dir = Path(self.out_dir)
        self.store = store_mod.open_store(self.out_dir)

    # -- session ----------------------------------------------------------- #

    def _open(self):
        """Open the CST session and install the frozen mesh rule."""
        session = sweeprunner.CstSession(
            project_path=self.project,
            quiet=True,
            reuse_existing=self.reuse_existing,
            cst_install=self.cst_install,
        )
        self._session = session
        self._apply_frozen_mesh()
        return session

    @property
    def session(self):
        """The live session, opened on first access."""
        if self._session is None:
            return self._open()
        return self._session

    def _apply_frozen_mesh(self) -> None:
        """Install the fixed mesh rule once per session, per ``MESH_MODE``."""
        if config.MESH_MODE == "project" or self._mesh_done:
            return

        vba = _FROZEN_MESH_VBA.format(steps=config.MESH_STEPS_PER_WAVE)
        self._session._modeler.run_vba(vba)
        self._mesh_done = True

    def _ensure_terms(self) -> None:
        """
        Cache the S-parameter names of the current results tree, once.

        The names are a property of the model, not of a run, so they are read
        once per session. They cannot be read at open time: the results tree is
        emptied after every solve, so a freshly opened session has nothing in
        it. The call site is therefore after ``solve()``, never before.
        """
        if self._terms is not None:
            return

        names = self.session.s_parameter_tree_items()
        terms, n_ports = touchstone.order_terms(names)
        if n_ports != 2:
            raise RuntimeError(
                f"expected a 2-port Floquet model, found {n_ports} ports in {names}"
            )
        self._terms, self._n_ports = terms, n_ports

    def _clear_results(self) -> None:
        """
        Empty the project's results tree, keeping the model and parameters.

        Called after every solve. CST keeps every solved run in the live tree,
        so the save stage grows with each solve and eventually dominates the
        wall time. Nothing is read back from the tree after the capture. A
        failure here is swallowed: the measurement is already taken.
        """
        try:
            self.session.clear_results()
        except Exception as exc:  # noqa: BLE001 - housekeeping, never fatal
            print(
                f"  warning: could not clear the CST results tree ({exc}); "
                f"subsequent solves may slow down",
                file=sys.stderr,
            )

    # -- parameters -------------------------------------------------------- #

    def _apply_point(self, a_mm: float, ratio: float, h_pillar_mm: float,
                     phi_deg: float, theta_deg: float) -> None:
        """
        Write the scan angle, and the geometry with it.

        The geometry is written on every point even though it does not change,
        because a previous session may have left something else in the model
        and a stale ``a`` would be a silent, plausible wrong answer.

        ``b`` is absent on purpose: the model derives it as ``a / ratio``.
        """
        self.session.apply(
            {
                config.PARAM_A: a_mm,
                config.PARAM_RATIO: ratio,
                config.PARAM_H_PILLAR: h_pillar_mm,
                config.PARAM_H_BASE: config.H_BASE_MM,
                config.PARAM_EPS_R: config.EPS_R_TARGET,
                config.PARAM_PHI: phi_deg,
                config.PARAM_THETA: theta_deg,
            }
        )

    # -- the solve --------------------------------------------------------- #

    def _solve_point(self, a_mm: float, ratio: float, h_pillar_mm: float,
                     phi_deg: float, theta_deg: float) -> deembed.AoIResult:
        """One CST solve, reduced to the two principal phases."""
        self._apply_point(a_mm, ratio, h_pillar_mm, phi_deg, theta_deg)

        t0 = time.perf_counter()
        try:
            self.session.solve()
            self._ensure_terms()

            s_mat, freq_ghz, _ref_ohms = sweep_runner.capture_s_matrix(
                self.session, self._terms, self._n_ports
            )
        finally:
            self._clear_results()
        self._last_wall_time_s = time.perf_counter() - t0

        idx = deembed.sample_index(freq_ghz)
        return deembed.analyse_matrix(
            s_mat[:, :, idx],
            phi_deg=phi_deg,
            theta_deg=theta_deg,
            d_mm=config.port_distance_mm(h_pillar_mm),
            phase_mode=self.phase_mode,
        )

    # -- the callable ------------------------------------------------------ #

    def __call__(self, a_mm: float, ratio: float, h_pillar_mm: float,
                 phi_deg: float, theta_deg: float,
                 role: str = "sweep") -> store_mod.RunRecord:
        """
        Solve one point and record it, or serve it from the store.

        A point already in the store is not re-solved: the measurement is
        identical either way and the sweep does not need to know which
        happened. The distinction survives in the record as ``role="cache"``,
        which keeps the solve count in the report honest.
        """
        key = store_mod.point_key(a_mm, ratio, h_pillar_mm, phi_deg, theta_deg)
        cached = self.store.get(key)

        if cached is not None:
            # Returned, not re-appended: the store is a log of solves, and
            # reading a point back is not one. The role is changed on the
            # in-memory copy only, so the sweep can report how many solves it
            # actually paid for.
            return store_mod.RunRecord(**{**cached.__dict__, "role": "cache"})

        result = self._solve_point(a_mm, ratio, h_pillar_mm, phi_deg, theta_deg)

        record = store_mod.RunRecord(
            a_mm=a_mm,
            ratio=ratio,
            h_pillar_mm=h_pillar_mm,
            phi_deg=phi_deg,
            theta_deg=theta_deg,
            d_mm=result.d_mm,
            phi_major_deg=result.phi_major_deg,
            phi_minor_deg=result.phi_minor_deg,
            delta_phi_deg=result.delta_phi_deg,
            mag_major=result.mag_major,
            mag_minor=result.mag_minor,
            axial_ratio=result.axial_ratio,
            residual_linear=result.residual_linear,
            residual_relative=result.residual_relative,
            recovered_angle_deg=result.recovered_angle_deg,
            angle_offset_deg=result.angle_offset_deg,
            role=role,
            solved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            wall_time_s=self._last_wall_time_s,
            mesh_steps_per_wave=(
                float("nan") if config.MESH_MODE == "project"
                else float(config.MESH_STEPS_PER_WAVE)
            ),
            problems=self._diagnose(result, ratio),
        )
        self.store.append(record)
        return record

    # -- diagnostics ------------------------------------------------------- #

    def _diagnose(self, result: deembed.AoIResult, ratio: float) -> list[str]:
        """
        Things worth saying about a solve that has already happened.

        Returned rather than raised: the point is solved and paid for, and a
        suspicious number is more useful recorded than discarded. The caller
        decides what to do with a non-empty list.

        Two checks.

        *The angle the data prefers* should sit at ``45 + phi``. It is the only
        check on the mode ordering: if the two Floquet modes are swapped, the
        recovered angle comes out at ``45 - phi``, which coincides with the
        expected value at phi = 0 and nowhere else.

        *The diagonal residual* should be near zero, because the geometric
        angle is applied exactly rather than searched for. A large one means
        the pillar has lost its diagonal symmetry.
        """
        problems: list[str] = []

        # A circular pillar has no preferred axis: the residual is flat in the
        # angle and the argmin is floating-point noise. Same exemption as the
        # dataset build.
        if abs(ratio - 1.0) > 1e-3 and result.angle_offset_deg > 5.0:
            problems.append(
                f"recovered eigenbasis angle {result.recovered_angle_deg:.2f} deg "
                f"is {result.angle_offset_deg:.2f} deg from the expected "
                f"{45.0 + result.phi_deg:.2f} deg -- check the Floquet mode "
                f"ordering (config.PORT1_IS_TE)"
            )

        if result.residual_relative > 0.05:
            problems.append(
                f"diagonal residual {result.residual_relative:.4f} is large; "
                f"the cell is not diagonal-symmetric at this angle"
            )

        return problems

    # -- lifecycle --------------------------------------------------------- #

    def close(self) -> None:
        """Close the session if it was ever opened."""
        if self._session is not None:
            self._session.close()
            self._session = None
            self._mesh_done = False
            self._terms = None
            self._n_ports = 0

    def __enter__(self) -> "CstBackend":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()


# --------------------------------------------------------------------------- #
# Convenience
# --------------------------------------------------------------------------- #

def open_backend(
    project: Path | str | None = None,
    out_dir: Path | str = None,
    cst_install: Path | str | None = None,
    phase_mode: str = "relative",
) -> CstBackend:
    """
    Construct a backend, resolving the default project against the repo root.

    ``config.DEFAULT_PROJECT`` is relative to the repository and this is
    normally launched from the package directory, so the path is resolved
    upwards from here rather than from the process working directory.

    ``out_dir`` has no default: it is ``config.geometry_out_dir(a, ratio, h)``
    for the cell being measured, and only the caller knows which cell that is.
    """
    if project is None:
        project = config.MODULE_DIR.parents[2] / config.DEFAULT_PROJECT
    if out_dir is None:
        raise ValueError(
            "a backend needs an output directory; pass "
            "config.geometry_out_dir(a_mm, ratio, h_pillar_mm)"
        )

    return CstBackend(
        project=Path(project),
        out_dir=Path(out_dir),
        cst_install=None if cst_install is None else Path(cst_install),
        phase_mode=phase_mode,
    )
