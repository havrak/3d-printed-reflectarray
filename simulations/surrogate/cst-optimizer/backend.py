"""
The CST side of the refinement stage.

This module is the only place in the package that talks to a solver. It
implements the ``search.SolverFn`` contract::

    (geometry, target, stage, role) -> Measurement

and does nothing else -- no stepping, no convergence logic, no reporting. Those
live in ``search.py`` and ``report.py``.

How a solve happens
-------------------
Nothing here re-implements CST plumbing. ``CstSession`` already knows how to
apply parameters, trigger the solver and read the result tree, and
``runner.capture_s_matrix`` already knows how to turn a set of S-parameter tree
items into a dense matrix. The work of this module is the three lines in
between them: which parameters to write, which tree items to hand over, and how
to map the resulting ports onto the ``(xx, yy, xy, yx)`` names that
``extract.py`` expects.

Caching
-------
Every solve is recorded in the ``RunStore`` before the measurement is returned,
and the store is consulted before the solver. A repeated geometry -- the same
pillar wanted by a second element, or a re-run after a crash -- costs a JSONL
read instead of a five-minute solve. A cache hit is still appended to the store
under the current target label, so the per-target history stays complete; only
the index keeps a single copy.

Port mapping
------------
``ModelHistory.json`` excites ``Zmax`` with ``TE(0,0);TM(0,0)``, so CST mode 1
is the global-x Floquet mode and mode 2 the global-y one::

    S11 = Sxx    S12 = Sxy    S21 = Syx    S22 = Syy

No renormalisation is applied. CST labels the Floquet reference 50 ohm in the
touchstone file, but the coefficients themselves are referred to the free-space
wave impedance; rescaling them to 50 ohm would corrupt every phase in the
dataset. The reference impedance reported by the tree is recorded in the run log
and otherwise ignored.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import config
import extract
import objective
import store as store_mod
import sweeprunner

# --------------------------------------------------------------------------- #
# sweeprunner import
# --------------------------------------------------------------------------- #

# def _import_sweeprunner():
#    """
#    Import ``sweeprunner``, falling back to the vendored submodule.
#
#    The supported installation is ``pip install -e lib/CST-Sweep-Runner``, in
#    which case the plain import works. The path fallback exists so that a fresh
#    clone can run without an editable install, which matters when the package is
#    only ever used from this directory.
#    """
#    try:
#          # noqa: F401
#        return sweeprunner
#    except ImportError:
#        pass
#
#
#    path = str(config.SWEEPRUNNER_DIR)
#    if path not in sys.path:
#        sys.path.insert(0, path)
#
#    import sweeprunner  # noqa: F811
#    return sweeprunner


# --------------------------------------------------------------------------- #
# Frozen mesh
# --------------------------------------------------------------------------- #
#
# MESH_MODE = "frozen" means the discretisation must depend only on the
# geometry, never on how many times the project has been solved. CST's adaptive
# tetrahedral refinement violates that: the mesh a geometry gets depends on the
# mesh the previous geometry left behind, which turns a 0.5 degree convergence
# tolerance into noise.
#
# The project is tetrahedral (ModelHistory.json selects "Tetrahedral"/"Tet" for
# the frequency-domain solver), so the knob that matters is
# StepsPerWavelengthTet. The VBA below is written to mirror the history entries
# the project already carries. If CST rejects it, the error is raised rather
# than swallowed: silently solving on a mesh nobody chose is worse than stopping.
#
# ``SetMeshType`` is a method of ``MeshSettings``, not of ``Mesh`` -- calling it
# on ``Mesh`` raises "no such property or method". ``Mesh`` is what carries the
# steps-per-wavelength value.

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

    The session is opened on the first solve, not in the constructor, so that
    constructing a backend does not spawn CST.
    A CST instance takes tens of seconds to become usable and a licence seat
    while it lives, so opening it speculatively is expensive.

    Not thread-safe, for the same reason ``RunStore`` is not: the solver
    serialises its own queue, and a second thread would only add failure modes.

    Parameters
    ----------
    project
        Path to the ``.cst`` project. Resolved against the repository root by
        the caller, because ``config.DEFAULT_PROJECT`` is relative.
    out_dir
        Where the run store lives. Created on first write.
    cst_install
        Override the CST installation directory. Passed straight to
        ``CstSession``; None lets it auto-discover.
    reuse_existing
        Attach to an already-open instance of this project instead of spawning
        one. This is almost always what you want -- the GUI shows the solve, and
        spawning takes far longer than attaching.
    """

    project: Path
    out_dir: Path = config.DEFAULT_OUT_DIR
    cst_install: Path | None = None
    reuse_existing: bool = True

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
        # sweeprunner = _import_sweeprunner()

        session = sweeprunner.CstSession(
            project_path=self.project,
            quiet=True,
            reuse_existing=self.reuse_existing,
            cst_install=self.cst_install,
        )

        self._session = session
        self._apply_frozen_mesh()
        return session

    def _ensure_terms(self) -> None:
        """
        Cache the S-parameter names of the current results tree, once.

        The names are a property of the model (which Floquet ports exist), not of
        a particular run, so they only have to be read once per session. They
        cannot be read at open time, though: ``_solve_and_measure`` empties the
        results tree after every solve, so a freshly opened session starts with
        nothing in it and the enumeration would come back empty. The call site is
        therefore after ``solve()``, never before.
        """
        if self._terms is not None:
            return

        from sweeprunner import touchstone

        names = self._session.s_parameter_tree_items()
        terms, n_ports = touchstone.order_terms(names)
        if n_ports != 2:
            raise RuntimeError(
                f"expected a 2-port Floquet model, found {n_ports} ports "
                f"in {names}"
            )
        self._terms, self._n_ports = terms, n_ports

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

    def _clear_results(self) -> None:
        """
        Empty the project's results tree, keeping the model and parameters.

        Called after every solve, not before the next one: the accumulation CST
        suffers from happens between solves, so leaving the tree populated
        across the gap is exactly the state that makes the model-save stage grow.
        A failure here is logged and swallowed -- the measurement has already
        been taken, and losing a converged run to a housekeeping error would be
        a poor trade.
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

    def _apply_geometry(self, geometry: objective.Geometry) -> None:
        """
        Write the search variables into the model.

        ``b`` is absent on purpose: the model derives it as ``a / ratio``, and
        writing it would either be ignored or break the expression.
        """
        self.session.apply(
            {
                config.PARAM_A: geometry.a_mm,
                config.PARAM_RATIO: geometry.ratio,
                config.PARAM_H_PILLAR: geometry.h_pillar_mm,
                config.PARAM_H_BASE: geometry.h_base_mm,
                config.PARAM_EPS_R: geometry.eps_r,
            }
        )

    # -- the solve --------------------------------------------------------- #

    def _solve_and_measure(self, geometry: objective.Geometry) -> objective.Measurement:
        """One CST solve, reduced to the two phases the search cares about."""
        from sweeprunner import runner as sweep_runner

        self._apply_geometry(geometry)

        t0 = time.perf_counter()
        try:
            self.session.solve()
            self._ensure_terms()

            s_mat, freq_ghz, _ref_ohms = sweep_runner.capture_s_matrix(
                self.session, self._terms, self._n_ports
            )
        finally:
            # CST keeps every solved run in the live results tree for the
            # lifetime of the project, so the "saving model" stage grows with
            # each solve and eventually dominates the wall time. The refinement
            # reads nothing back from the tree -- capture_s_matrix above already
            # took the current run, and the store is the real record -- so the
            # results can go as soon as they have been read. In the ``finally``
            # because a failed capture must not leave the tree growing either.
            self._clear_results()
        wall_time_s = time.perf_counter() - t0

        measurement = extract.measure_from_arrays(
            freq_ghz,
            sxx=s_mat[0, 0, :],
            syy=s_mat[1, 1, :],
            sxy=s_mat[0, 1, :],
            syx=s_mat[1, 0, :],
            ratio=geometry.ratio,
            strict=True,
        )

        self._last_wall_time_s = wall_time_s
        return measurement

    # -- SolverFn ---------------------------------------------------------- #

    def __call__(
        self,
        geometry: objective.Geometry,
        target: objective.Target,
        stage: int = 0,
        role: str = "seed",
    ) -> objective.Measurement:
        """
        Solve one geometry and record it.

        Satisfies ``search.SolverFn``. A geometry already in the store is served
        from there; the measurement is identical either way, so the search does
        not need to know which happened. The distinction survives in the store as
        ``role="cache"``, which keeps the solve count in the report honest.
        """
        if not geometry.in_bounds():
            raise ValueError(
                f"geometry outside the designer grid: {geometry.violations()}"
            )

        cached = self.store.get(geometry)
        if cached is not None:
            record = store_mod.RunRecord(
                target_label=target.label,
                geometry=geometry,
                measurement=cached.measurement,
                residual=objective.residual(target, cached.measurement),
                stage=stage,
                role="cache",
                run_id=cached.run_id,
                solved_at=cached.solved_at,
                wall_time_s=cached.wall_time_s,
                mesh_steps_per_wave=cached.mesh_steps_per_wave,
            )
            self.store.append(record)
            return record.measurement

        measurement = self._solve_and_measure(geometry)
        record = store_mod.RunRecord(
            target_label=target.label,
            geometry=geometry,
            measurement=measurement,
            residual=objective.residual(target, measurement),
            stage=stage,
            role=role,
            run_id=f"r{self.session.solve_count:04d}",
            solved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            wall_time_s=getattr(self, "_last_wall_time_s", float("nan")),
            mesh_steps_per_wave=(
                float("nan") if config.MESH_MODE == "project"
                else float(config.MESH_STEPS_PER_WAVE)
            ),
        )
        self.store.append(record)
        return measurement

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

    # -- gates ------------------------------------------------------------- #
    #
    # The gates live here because they all need a solver, but they are not part
    # of the SolverFn contract and nothing in search.py calls them.

    def verify_extraction(
        self,
        target: objective.Target,
        ref_phi_deg: float,
        ref_dphi_deg: float,
        tol_deg: float = 2.0,
    ) -> list[str]:
        """
        Gate A: re-solve a geometry the surrogate dataset already contains.

        Catches the failure modes that a converged residual cannot: a swapped
        port pair, a wrong frequency sample, a broken principal-axis rotation.
        Any of those produces a plausible-looking phase that is simply the wrong
        one, so the only reliable check is against numbers obtained another way.

        Returns a list of problems; empty means the extraction agrees.
        """
        measurement = self(target.geometry(target.a_seed_mm, target.ratio_seed),
                           target, stage=0, role="verify")
        return extract.compare_to_reference(
            measurement, ref_phi_deg, ref_dphi_deg, tol_deg
        )

    def mesh_floor_deg(self, geometry: objective.Geometry,
                       target: objective.Target) -> float:
        """
        Gate B: the run-to-run scatter of a single geometry under two meshes.

        The result is the noise floor. No search step is worth taking if it is
        smaller than this, which is why ``MIN_STEP_MM`` exists. Costs one extra
        solve and is therefore run once per session, not per target.

        Leaves the session on the dense mesh; callers that care should follow up
        with a fresh ``CstBackend`` or accept the extra cost.
        """
        measurement = self(geometry, target, stage=0, role="verify")
        coarse = measurement

        vba = _FROZEN_MESH_VBA.format(steps=config.MESH_STEPS_PER_WAVE_CHECK)
        self.session._modeler.run_vba(vba)
        measurement = self._solve_and_measure(geometry)
        dense = measurement

        vba = _FROZEN_MESH_VBA.format(steps=config.MESH_STEPS_PER_WAVE)
        self.session._modeler.run_vba(vba)

        return float(
            max(
                abs(objective.wrap180(dense.phi_deg - coarse.phi_deg)),
                abs(objective.wrap180(dense.dphi_deg - coarse.dphi_deg)),
            )
        )


# --------------------------------------------------------------------------- #
# Convenience
# --------------------------------------------------------------------------- #

def open_backend(
    project: Path | str | None = None,
    out_dir: Path | str = config.DEFAULT_OUT_DIR,
    cst_install: Path | str | None = None,
) -> CstBackend:
    """
    Construct a backend, resolving the default project against the repo root.

    ``config.DEFAULT_PROJECT`` is relative to the repository, and the refinement
    stage is normally launched from this directory, so the path is resolved
    upwards from here rather than from the process working directory.
    """
    if project is None:
        project = config.MODULE_DIR.parents[2] / config.DEFAULT_PROJECT

    return CstBackend(
        project=Path(project),
        out_dir=Path(out_dir),
        cst_install=None if cst_install is None else Path(cst_install),
    )
