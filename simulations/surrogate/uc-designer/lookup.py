"""
Per-element phase to geometry lookup table.

For each required phase, find the geometry that delivers it at the chosen height,
picking among candidates by a lexicographic ranking. The table is what the array
layout consumes: one row per phase step, giving `a` and `ratio` directly.

Ranking is lexicographic rather than weighted, because the criteria are not
comparable quantities. Uncertainty is in degrees, sensitivity is in degrees.
Any weighting between them would be arbitrary, and a lexicographic order states
the priority explicitly instead of hiding it in a coefficient.

Order of preference:
    1. lowest ensemble uncertainty on the offset, BINNED
    2. most systematic printer tolerance

Binning is what makes this a real ordering rather than a single criterion.
`sigma_dphi` is continuous, so two candidates essentially never tie on it and a
raw lexicographic comparison would let the first rule decide every case,
leaving the sensitivity criterion unreachable. Quantising the uncertainty into
bins of `config.SIGMA_BIN_DEG` states the tolerance on it explicitly: anything
inside one bin is treated as equally well known, and the printer tolerance
breaks the tie. That is the right priority — the ensemble spread is a statement
about how well we have characterised a cell, while the tolerance is a statement
about whether the cell survives being built, and the second is what breaks a
manufactured array.

"""

from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from coverage import filter_stages


# --------------------------------------------------------------------------- #
# Data structures
# --------------------------------------------------------------------------- #

@dataclass
class Candidate:
    """One grid point that can deliver a given phase."""

    phi: float
    a_mm: float
    b_mm: float
    ratio: float
    dphi: float
    sigma_dphi: float
    bias_tol_mm: float
    sens_phi: float
    mag_major: float
    mag_minor: float

    def rank_key(self) -> tuple:
        """
        Binned uncertainty first, then printer tolerance.

        The bin index is an integer, so ties are common by construction and the
        second element actually gets used. Ordering on the raw `sigma_dphi`
        would almost never tie, making the sensitivity criterion dead code.

        `bias_tol_mm` is negated because more tolerance is better, and the
        comparison minimises.
        """
        return (int(self.sigma_dphi // config.SIGMA_BIN_DEG), -self.bias_tol_mm)


@dataclass
class LookupRow:
    """The chosen geometry for one target phase."""

    phi_target: float
    h_mm: float
    candidate: Candidate | None
    n_candidates: int

    @property
    def found(self) -> bool:
        return self.candidate is not None


# --------------------------------------------------------------------------- #
# Extraction
# --------------------------------------------------------------------------- #

def candidates_at_height(
    grid: dict[str, np.ndarray],
    h_index: int,
) -> list[Candidate]:
    """
    Every feasible point at one height, as a flat list of candidates.

    The filters are the same ones coverage.py applies, so the table can only
    offer geometries that the coverage analysis considered usable.
    """
    stages = filter_stages(grid, h_index)
    mask = stages["mag"]

    a_values = grid["a_values"]
    ratio_values = grid["ratio_values"]

    A, R = np.meshgrid(a_values, ratio_values, indexing="ij")
    B = A / R

    def take(key: str) -> np.ndarray:
        return grid[key][h_index][mask]

    phi = take("phi_major")
    dphi = take("dphi")
    sigma = take("sigma_dphi")
    sens = take("bias_tol")
    sens_phi = take("sens_phi")
    mag_major = take("mag_major")
    mag_minor = take("mag_minor")

    out = []
    for i in range(phi.size):
        out.append(Candidate(
            phi=float(phi[i]),
            a_mm=float(A[mask][i]),
            b_mm=float(B[mask][i]),
            ratio=float(R[mask][i]),
            dphi=float(dphi[i]),
            sigma_dphi=float(sigma[i]),
            bias_tol_mm=float(sens[i]),
            sens_phi=float(sens_phi[i]),
            mag_major=float(mag_major[i]),
            mag_minor=float(mag_minor[i]),
        ))
    return out


def build_lookup(
    grid: dict[str, np.ndarray],
    heights: list[float],
    phase_step: float = config.PHASE_BIN_DEG,
) -> list[LookupRow]:
    """
    One row per target phase, across the chosen height set.

    A target phase is served by whichever height can deliver it. Where more than
    one height can, the candidate ranking decides, so the table naturally prefers
    the more certain option rather than an arbitrary one.
    """
    # Map requested heights onto grid indices, snapping to the simulated values.
    h_values = grid["h_values"]
    indices = []
    for h in heights:
        idx = int(np.argmin(np.abs(h_values - h)))
        if abs(float(h_values[idx]) - h) > 1e-6:
            print(f"  note: height {h:.2f} not in grid, using "
                  f"{float(h_values[idx]):.2f}")
        indices.append(idx)

    per_height = {i: candidates_at_height(grid, i) for i in indices}

    targets = np.arange(0.0, 360.0, phase_step)
    rows: list[LookupRow] = []

    for target in targets:
        best: Candidate | None = None
        best_h = float("nan")
        n_found = 0

        for i in indices:
            for cand in per_height[i]:
                if abs(_wrap(cand.phi - target)) > 0.5 * phase_step + 1e-6:
                    continue
                n_found += 1
                if best is None or cand.rank_key() < best.rank_key():
                    best = cand
                    best_h = float(h_values[i])

        rows.append(LookupRow(
            phi_target=float(target),
            h_mm=best_h,
            candidate=best,
            n_candidates=n_found,
        ))

    return rows


def _wrap(delta: float) -> float:
    """Wrap an angular difference to (-180, 180]."""
    return float(np.remainder(delta + 180.0, 360.0) - 180.0)


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #

def write_csv(path: Path, rows: list[LookupRow]) -> None:
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow([
            "phi_target_deg", "found", "h_mm", "a_mm", "b_mm", "ratio",
            "phi_actual_deg", "dphi_deg", "sigma_dphi_deg",
            "bias_tol_um", "sens_phi_deg",
            "mag_major", "mag_minor", "n_candidates",
        ])
        for row in rows:
            if not row.found:
                writer.writerow([
                    f"{row.phi_target:.1f}", 0, "", "", "", "",
                    "", "", "", "", "", "", "", row.n_candidates,
                ])
                continue
            c = row.candidate
            writer.writerow([
                f"{row.phi_target:.1f}", 1, f"{row.h_mm:.2f}",
                f"{c.a_mm:.4f}", f"{c.b_mm:.4f}", f"{c.ratio:.4f}",
                f"{c.phi:.2f}", f"{c.dphi:.2f}", f"{c.sigma_dphi:.3f}",
                f"{c.bias_tol_mm * 1000:.1f}", f"{c.sens_phi:.3f}",
                f"{c.mag_major:.4f}", f"{c.mag_minor:.4f}",
                row.n_candidates,
            ])
    print(f"wrote {path}")


def report(rows: list[LookupRow]) -> None:
    found = [r for r in rows if r.found]
    print(f"\n=== lookup ===")
    print(f"targets      : {len(rows)}")
    print(f"resolved     : {len(found)} "
          f"({100 * len(found) / max(len(rows), 1):.1f}%)")

    if not found:
        print("no phase could be served; check the selection and filters")
        return

    sigma = np.array([r.candidate.sigma_dphi for r in found])
    bias_tol = np.array([r.candidate.bias_tol_mm for r in found])
    sens_phi = np.array([r.candidate.sens_phi for r in found])
    multi = np.array([r.n_candidates for r in found])

    print(f"sigma_dphi   : median {np.median(sigma):.2f}  max {sigma.max():.2f} deg")
    print(f"bias_tol     : median {np.median(bias_tol) * 1000:.1f}  "
          f"min {bias_tol.min() * 1000:.1f} um")
    print(f"sens_phi     : median {np.median(sens_phi):.2f}  max {sens_phi.max():.2f} deg")
    print(f"candidates   : median {np.median(multi):.0f}  min {multi.min():.0f}")

    missing = [r.phi_target for r in rows if not r.found]
    if missing:
        # Condense consecutive missing targets into ranges for readability.
        runs = []
        start = prev = missing[0]
        for m in missing[1:]:
            if m - prev <= config.PHASE_BIN_DEG + 1e-6:
                prev = m
                continue
            runs.append((start, prev))
            start = prev = m
        runs.append((start, prev))
        print(f"unresolved   : {len(missing)} targets")
        for lo, hi in runs:
            print(f"    {lo:6.1f} … {hi:6.1f} deg")


def main(argv: list[str] | None = None) -> int:
    import argparse

    from sensitivity import load_grid
    from covering import greedy_cover
    from coverage import all_coverages

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=config.DEFAULT_RUN_DIR)
    parser.add_argument("--heights", type=float, nargs="*", default=None,
                        help="override the selected heights")
    parser.add_argument("--step", type=float, default=config.PHASE_BIN_DEG)
    args = parser.parse_args(argv)

    run_dir = args.dir.resolve()
    grid = load_grid(run_dir)

    if "bias_tol" not in grid:
        print("error: sensitivities missing; run sensitivity.py first")
        return 1

    if args.heights:
        heights = args.heights
    else:
        selection = greedy_cover(all_coverages(grid), grid)
        heights = selection.heights
        if not heights:
            print("error: selection produced no heights")
            return 1

    print(f"heights: {[f'{h:.2f}' for h in heights]}")
    rows = build_lookup(grid, heights, args.step)
    report(rows)
    write_csv(run_dir / config.LOOKUP_FILENAME, rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
