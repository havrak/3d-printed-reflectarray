"""
Report generation: the store in, tables out.

The run store is the ground truth. It is append-only and it holds every solve,
including the probes and the ones that were stepped back from. Nothing here
writes to it, and nothing here re-derives a measurement -- the report is a
projection of the JSONL, plus the ``SearchResult`` objects the run returned.

Three files, three audiences:

``refine_report.csv``
    One row per target, the final answer. For the designer, who wants to know
    what to print, and for the thesis tables.
``refine_report.json``
    The same rows plus the full trajectory and the raw records. For scripts and
    for whoever has to work out why a cell did not converge.
``refine_trajectory.csv``
    One row per solve. For plotting the path, and for the solve-count budget.

CSV because it opens in everything and diffs sanely in git; JSON because CSV
cannot hold nested geometry and a trajectory without inventing a schema nobody
will remember. Both are written every time: they are small, and a report that
exists in only one form is a report that gets re-run.
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Iterable, Sequence

import config
import objective
import search
import store as store_mod


# --------------------------------------------------------------------------- #
# Column definitions
# --------------------------------------------------------------------------- #

#: One row per target. Ordered as the reader wants it: identity, then the
#: target, then the answer, then the movement, then the verdict.
_REPORT_COLUMNS = (
    "label",
    "element_id",
    "phi_target_deg",
    "dphi_target_deg",
    "a_seed_mm",
    "ratio_seed_mm",
    "a_mm",
    "ratio",
    "b_mm",
    "h_pillar_mm",
    "h_base_mm",
    "eps_r",
    "phi_deg",
    "dphi_deg",
    "phi_residual_deg",
    "dphi_residual_deg",
    "cost",
    "converged",
    "stop_reason",
    "n_solves",
    "stages_used",
    "da_mm",
    "dratio",
    "db_mm",
    "mag_major",
    "mag_minor",
    "theta_star_deg",
    "residual_linear",
)

#: One row per solve. ``role`` is what makes the table readable: it separates
#: the seed from the probes from the accepted steps from the cache hits.
_TRAJECTORY_COLUMNS = (
    "label",
    "stage",
    "role",
    "run_id",
    "a_mm",
    "ratio",
    "b_mm",
    "phi_deg",
    "dphi_deg",
    "phi_residual_deg",
    "dphi_residual_deg",
    "cost",
    "mag_major",
    "mag_minor",
    "theta_star_deg",
    "residual_linear",
    "solved_at",
    "wall_time_s",
    "mesh_steps_per_wave",
)


# --------------------------------------------------------------------------- #
# Serialisation helpers
# --------------------------------------------------------------------------- #

def _num(value) -> object:
    """
    Make a value safe for both CSV and JSON.

    NaN is the awkward one: ``csv`` writes it as ``nan`` and ``json`` refuses it
    outright unless told otherwise. Emitting an empty cell keeps the CSV
    readable and keeps the JSON strict, which matters because a strict parser
    rejecting a NaN is a much better failure than a downstream tool silently
    averaging one.
    """
    if value is None:
        return ""
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return ""
        return value
    return value


def _jsonable(value):
    """Recursively replace NaN/Inf with None so ``json`` stays strict."""
    if isinstance(value, float):
        return None if (math.isnan(value) or math.isinf(value)) else value
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


# --------------------------------------------------------------------------- #
# Row builders
# --------------------------------------------------------------------------- #

def _report_row(result: search.SearchResult) -> dict:
    """Flatten one ``SearchResult`` into the report columns."""
    target = result.target
    geom = result.best_geometry
    meas = result.best_measurement
    res = result.best_residual

    seed_b = (
        target.a_seed_mm / target.ratio_seed
        if target.ratio_seed and target.ratio_seed == target.ratio_seed
        else float("nan")
    )

    return {
        "label": result.label,
        "element_id": target.element_id,
        "phi_target_deg": target.phi_deg,
        "dphi_target_deg": target.dphi_deg,
        "a_seed_mm": target.a_seed_mm,
        "ratio_seed_mm": target.ratio_seed,
        "a_mm": geom.a_mm,
        "ratio": geom.ratio,
        "b_mm": geom.b_mm,
        "h_pillar_mm": geom.h_pillar_mm,
        "h_base_mm": geom.h_base_mm,
        "eps_r": geom.eps_r,
        "phi_deg": meas.phi_deg,
        "dphi_deg": meas.dphi_deg,
        "phi_residual_deg": res.phi_deg,
        "dphi_residual_deg": res.dphi_deg,
        "cost": res.cost,
        "converged": result.converged,
        "stop_reason": result.stop_reason,
        "n_solves": result.n_solves,
        "stages_used": result.stages_used,
        "da_mm": geom.a_mm - target.a_seed_mm,
        "dratio": geom.ratio - target.ratio_seed,
        "db_mm": geom.b_mm - seed_b,
        "mag_major": meas.mag_major,
        "mag_minor": meas.mag_minor,
        "theta_star_deg": meas.theta_star_deg,
        "residual_linear": meas.residual_linear,
    }


def _trajectory_rows(records: Iterable[store_mod.RunRecord]) -> list[dict]:
    """One row per stored solve, ordered as the store appended them."""
    rows = []
    for rec in records:
        rows.append(
            {
                "label": rec.target_label,
                "stage": rec.stage,
                "role": rec.role,
                "run_id": rec.run_id,
                "a_mm": rec.geometry.a_mm,
                "ratio": rec.geometry.ratio,
                "b_mm": rec.geometry.b_mm,
                "phi_deg": rec.measurement.phi_deg,
                "dphi_deg": rec.measurement.dphi_deg,
                "phi_residual_deg": rec.residual.phi_deg,
                "dphi_residual_deg": rec.residual.dphi_deg,
                "cost": rec.residual.cost,
                "mag_major": rec.measurement.mag_major,
                "mag_minor": rec.measurement.mag_minor,
                "theta_star_deg": rec.measurement.theta_star_deg,
                "residual_linear": rec.measurement.residual_linear,
                "solved_at": rec.solved_at,
                "wall_time_s": rec.wall_time_s,
                "mesh_steps_per_wave": rec.mesh_steps_per_wave,
            }
        )
    return rows


# --------------------------------------------------------------------------- #
# Writers
# --------------------------------------------------------------------------- #

def _write_csv(path: Path, columns: Sequence[str], rows: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(columns), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: _num(row.get(k)) for k in columns})


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(_jsonable(payload), fh, indent=2, sort_keys=False)
        fh.write("\n")


# --------------------------------------------------------------------------- #
# Summary
# --------------------------------------------------------------------------- #

def _summary(
    results: Sequence[search.SearchResult],
    records: Sequence[store_mod.RunRecord],
) -> dict:
    """
    The few numbers that answer "did this run work".

    Kept separate from the per-target rows because they are what a supervisor or
    a thesis table asks for first, and recomputing them by hand from a CSV is
    the sort of thing that gets done differently each time.
    """
    n = len(results)
    converged = [r for r in results if r.converged]
    residuals = [abs(r.best_residual.worst_component_deg) for r in results]
    solved = [r for r in records if r.role != "cache"]

    return {
        "n_targets": n,
        "n_converged": len(converged),
        "fraction_converged": (len(converged) / n) if n else float("nan"),
        "n_records": len(records),
        "n_solves": len(solved),
        "n_cache_hits": len(records) - len(solved),
        "worst_residual_deg": max(residuals) if residuals else float("nan"),
        "median_residual_deg": (
            sorted(residuals)[len(residuals) // 2] if residuals else float("nan")
        ),
        "total_wall_time_s": sum(
            r.wall_time_s for r in solved
            if isinstance(r.wall_time_s, float) and not math.isnan(r.wall_time_s)
        ),
        "solve_budget_per_target": config.MAX_RUNS_PER_TARGET,
        "mesh_steps_per_wave": config.MESH_STEPS_PER_WAVE,
        "mesh_mode": config.MESH_MODE,
        "tolerances_deg": {
            "phi": config.PHI_TOL_DEG,
            "dphi": config.DPHI_TOL_DEG,
        },
    }


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #

def write_report(
    store: store_mod.RunStore,
    results: Sequence[search.SearchResult],
    out_dir: Path | str = config.DEFAULT_OUT_DIR,
) -> dict[str, Path]:
    """
    Write the three report files and return their paths.

    ``store`` supplies the full solve history; ``results`` supplies the verdicts.
    They are passed separately rather than one being derived from the other
    because the store cannot know why a loop stopped -- it only sees solves --
    and the results do not carry the probe records that make the trajectory
    legible.

    Re-running overwrites. The JSONL is the record; these are views of it.
    """
    out_dir = Path(out_dir)
    records = list(store.records())
    report_rows = [_report_row(r) for r in results]

    # The trajectory is restricted to the targets in this run. A store shared
    # between runs would otherwise accumulate every target ever attempted, and a
    # plot of it would be unreadable.
    labels = {r.label for r in results}
    trajectory_rows = _trajectory_rows(
        rec for rec in records if rec.target_label in labels
    )

    csv_path = out_dir / config.REPORT_CSV_FILENAME
    json_path = out_dir / config.REPORT_JSON_FILENAME
    traj_path = out_dir / config.TRAJECTORY_CSV_FILENAME

    _write_csv(csv_path, _REPORT_COLUMNS, report_rows)
    _write_csv(traj_path, _TRAJECTORY_COLUMNS, trajectory_rows)

    _write_json(
        json_path,
        {
            "summary": _summary(results, records),
            "targets": [_jsonable(row) for row in report_rows],
            "results": [r.to_dict() for r in results],
        },
    )

    return {"csv": csv_path, "json": json_path, "trajectory": traj_path}
