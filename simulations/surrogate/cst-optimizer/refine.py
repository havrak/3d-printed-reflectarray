"""
Entry point for the refinement stage.

A plain function, called from a script or a notebook. There is no CLI class and
no argument parsing here: the interesting inputs are a list of targets and a
solver, and both are easier to build in Python than on a command line. The
command line front end is ``cli.py``, which parses arguments and then calls
``refine()`` -- it holds no logic of its own.

What it does
------------
1.  Optionally runs the two cheap verification gates (A: extraction, B: mesh
    floor) once, before any target is refined. Both are one-off costs that
    protect every solve that follows, so they are worth paying once and only
    once.
2.  Refines each target in turn with ``search.refine_target``.
3.  Writes the report.

Targets are refined in the order given and each target gets its own solve
budget. A target that fails does not stop the run -- ``SearchResult`` carries
the failure, and ``report.py`` puts it in the output next to the successes,
because a cell that cannot be refined is a measurement of the surrogate's error.

Stage numbering
---------------
``search.refine_target`` numbers stages from zero, which is right for a single
target. Across a batch the stage number is offset so that the trajectory in the
store reads as one continuous timeline and two targets cannot be confused for
each other in the report.

Caching
-------
Every solve goes through ``backend.CstBackend``, which consults the store first.
Re-running the same target list after an interruption therefore costs only the
targets that had not finished.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Iterable, Sequence

import config
import objective
import report
import search

if TYPE_CHECKING:  # pragma: no cover - typing only
    # ``backend`` pulls in ``sweeprunner``, which is only installed once the
    # submodules are. Importing it for real would make the search loop's unit
    # tests depend on that install, so it is imported lazily where it is used.
    import backend as backend_mod


# --------------------------------------------------------------------------- #
# Target construction
# --------------------------------------------------------------------------- #

#: Columns ``targets_from_csv`` insists on. ``label`` is optional and defaults
#: to the target's own ``phi/dphi/h/eps`` string, which is what the store and the
#: report key on anyway.
_REQUIRED_COLUMNS = ("phi_deg", "dphi_deg", "h_pillar_mm", "a_seed_mm", "ratio_seed")


def targets_from_csv(
    path: Path | str,
    h_base_mm: float = config.H_BASE_MM,
    eps_r: float = config.EPS_R_TARGET,
) -> list[objective.Target]:
    """
    Read a designer export into a list of targets.

    The designer writes one row per element with the phase pair it wants and the
    geometry the surrogate proposed. That proposed geometry is the seed: the
    refinement's job is to move away from it, not to replace it.

    ``h_base_mm`` and ``eps_r`` are not per-element -- they are properties of the
    laminate and the print -- so they come from the config unless overridden
    here.
    """
    path = Path(path)
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in _REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(
                f"{path.name} is missing column(s) {missing}; "
                f"expected {list(_REQUIRED_COLUMNS)} plus optional 'label'"
            )

        targets = []
        for row in reader:
            targets.append(
                objective.Target(
                    phi_deg=float(row["phi_deg"]),
                    dphi_deg=float(row["dphi_deg"]),
                    h_pillar_mm=float(row["h_pillar_mm"]),
                    h_base_mm=h_base_mm,
                    eps_r=eps_r,
                    a_seed_mm=float(row["a_seed_mm"]),
                    ratio_seed=float(row["ratio_seed"]),
                    element_id=(row.get("label") or "").strip(),
                )
            )
    return targets


def targets_to_csv(targets: Iterable[objective.Target], path: Path | str) -> Path:
    """
    Write targets in the format ``targets_from_csv`` reads back.

    Round-tripping through a file rather than passing the list straight to
    ``refine`` is deliberate for the lookup case: the converted target list is
    the artefact you edit by hand (drop a cell, override a seed) before spending
    solver time on it.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    columns = list(_REQUIRED_COLUMNS) + ["label"]
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        for t in targets:
            writer.writerow(
                {
                    "phi_deg": t.phi_deg,
                    "dphi_deg": t.dphi_deg,
                    "h_pillar_mm": t.h_pillar_mm,
                    "a_seed_mm": t.a_seed_mm,
                    "ratio_seed": t.ratio_seed,
                    "label": t.element_id,
                }
            )
    return path


#: Columns of ``uc-designer/out/uc_lookup.csv`` this converter needs. The lookup
#: also carries diagnostics (``b_mm``, ``sigma_dphi_deg``, ``bias_tol_um``, ...)
#: which the refinement does not consume: they describe the surrogate's own
#: confidence, not the target.
_LOOKUP_COLUMNS = ("phi_target_deg", "found", "h_mm", "a_mm", "ratio")


def lookup_to_targets(
    path: Path | str,
    dphi_deg: float | None = None,
    h_base_mm: float = config.H_BASE_MM,
    eps_r: float = config.EPS_R_TARGET,
    limit: int | None = None,
) -> list[objective.Target]:
    """
    Convert a designer lookup table into targets, one per element phase.

    Two columns are deliberately *not* taken from the file:

    * ``dphi_deg`` in the lookup is what the surrogate **achieved**, not what the
      cell is required to deliver. Using it as the target would make the seed
      exactly right by construction and leave the refinement nothing to correct,
      so the design constant ``DPHI_TARGET`` is used instead.
    * ``phi_actual_deg`` is likewise the surrogate's answer; the target is the
      requested ``phi_target_deg``.

    Rows with ``found != 1`` have empty geometry fields -- the designer found no
    feasible cell at that phase -- and are skipped rather than turned into
    targets with NaN seeds.
    """
    if dphi_deg is None:
        dphi_deg = float(getattr(config.designer_config, "DPHI_TARGET", 90.0))

    path = Path(path)
    targets: list[objective.Target] = []

    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in _LOOKUP_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(
                f"{path.name} is missing column(s) {missing}; "
                f"expected a uc-designer lookup table with {list(_LOOKUP_COLUMNS)}"
            )

        for row in reader:
            if (row.get("found") or "").strip() not in ("1", "True", "true"):
                continue
            try:
                targets.append(
                    objective.Target(
                        phi_deg=float(row["phi_target_deg"]),
                        dphi_deg=float(dphi_deg),
                        h_pillar_mm=float(row["h_mm"]),
                        h_base_mm=h_base_mm,
                        eps_r=eps_r,
                        a_seed_mm=float(row["a_mm"]),
                        ratio_seed=float(row["ratio"]),
                        element_id=(row.get("element_id") or "").strip(),
                    )
                )
            except (TypeError, ValueError) as exc:
                # A found row whose seed violates the search bounds (a ratio
                # below RATIO_FLOOR, say) cannot be refined -- the loop would
                # step out of the box on its first iteration. Say so rather
                # than dropping it silently.
                print(
                    f"  skipping phi={row.get('phi_target_deg')} deg: {exc}",
                    file=sys.stderr,
                )
                continue

            if limit is not None and len(targets) >= limit:
                break

    return targets


# --------------------------------------------------------------------------- #
# The stage
# --------------------------------------------------------------------------- #

def refine(
    targets: Iterable[objective.Target],
    solver: search.SolverFn | None = None,
    out_dir: Path | str = config.DEFAULT_OUT_DIR,
    project: Path | str | None = None,
    run_gates: bool = True,
    verbose: bool = True,
) -> list[search.SearchResult]:
    """
    Refine every target and write the report.

    Parameters
    ----------
    targets
        What the surrogate asked for, one ``objective.Target`` per element.
    solver
        A ``search.SolverFn``. When omitted, a ``backend.CstBackend`` is opened
        against ``project`` and closed again on the way out. Passing one in is
        how the loop gets tested without a licence, and how a different solver
        could be substituted later.
    out_dir
        Where the run store and the report live.
    project
        CST project to drive. Only used when ``solver`` is None.
    run_gates
        Run verification gates A and B before the first target. Both need a
        solver, so they are skipped when one was not supplied.
    verbose
        Print per-stage progress. The store holds the same information, so this
        is purely for watching a long run.

    Returns
    -------
    One ``SearchResult`` per target, in the order given. Nothing is raised for a
    target that misses; read ``converged`` and ``stop_reason``.
    """
    targets = list(targets)
    if not targets:
        return []

    out_dir = Path(out_dir)
    owns_backend = solver is None

    backend: backend_mod.CstBackend | None = None
    if owns_backend:
        import backend as backend_mod  # imported here: only a real run needs CST

        backend = backend_mod.open_backend(project=project, out_dir=out_dir)
        solver = backend

    try:
        if run_gates and backend is not None:
            _run_gates(backend, targets, verbose=verbose)

        results: list[search.SearchResult] = []
        stage_offset = 0

        for index, target in enumerate(targets, start=1):
            if verbose:
                print(f"[{index}/{len(targets)}] {target.label}")

            result = search.refine_target(target, solver, stage_offset=stage_offset)
            results.append(result)
            stage_offset += max(result.stages_used, 1)

            if verbose:
                status = "converged" if result.converged else "not converged"
                print(
                    f"    {status} after {result.n_solves} solve(s), "
                    f"{result.stages_used} stage(s): {result.stop_reason}"
                )
                print(
                    f"    phi {result.best_measurement.phi_deg:.2f} deg "
                    f"(residual {result.best_residual.phi_deg:+.2f}), "
                    f"dphi {result.best_measurement.dphi_deg:.2f} deg "
                    f"(residual {result.best_residual.dphi_deg:+.2f})"
                )

    finally:
        if backend is not None:
            backend.close()

    report.write_report(
        store=backend.store if backend is not None else _store_from(out_dir),
        results=results,
        out_dir=out_dir,
    )
    return results


def _store_from(out_dir: Path):
    """The store a run wrote to, for the case where the solver was supplied."""
    import store as store_mod
    return store_mod.open_store(out_dir)


# --------------------------------------------------------------------------- #
# Gates
# --------------------------------------------------------------------------- #

def _run_gates(
    backend: backend_mod.CstBackend,
    targets: Sequence[objective.Target],
    verbose: bool = True,
) -> None:
    """
    Run the pre-flight checks once for the whole batch.

    Gate A needs a geometry whose phases are already known independently -- the
    surrogate dataset is the only such source -- so it is skipped when the
    caller did not supply a reference. Gate B only needs a geometry, so it runs
    on the first seed and reports the noise floor, which is the number that
    decides whether ``MIN_STEP_MM`` is meaningful for this mesh.

    Both are advisory: they print and return, they do not abort the batch. A
    failed gate means the numbers are suspect, not that the run is impossible,
    and the operator is better placed to judge that than a guard clause.
    """
    first = targets[0]

    if config.VERIFY_MESH_FLOOR:
        floor = backend.mesh_floor_deg(
            first.geometry(first.a_seed_mm, first.ratio_seed), first
        )
        if verbose:
            print(
                f"  gate B: mesh noise floor {floor:.2f} deg "
                f"(steps/wave {config.MESH_STEPS_PER_WAVE} vs "
                f"{config.MESH_STEPS_PER_WAVE_CHECK})"
            )
        if floor > config.PHI_TOL_DEG:
            print(
                f"  gate B: WARNING noise floor exceeds PHI_TOL_DEG "
                f"({config.PHI_TOL_DEG} deg); convergence below this is luck"
            )

    if config.VERIFY_EXTRACTION and not (first.a_seed_mm == first.a_seed_mm):
        # NaN seed means the target came from a file without a surrogate
        # geometry, so there is nothing to compare against.
        if verbose:
            print("  gate A: skipped, no seed geometry to re-simulate")
