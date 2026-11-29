"""
Diagnose why a filter stage removes everything.

A filter that removes 100% of candidates across every height is almost always
structural rather than physical: a genuine limit leaves a handful of marginal
points near the boundary, whereas a NaN or an off-by-one stencil removes the
whole region cleanly.

This script reports, for the points that pass the offset condition, what the
sensitivity values actually look like — including how many are NaN. That
distinguishes three causes that otherwise look identical from the outside:

    1. the values are genuinely above the threshold
    2. the values are NaN, so every comparison fails
    3. the values are fine but the threshold is set below the achievable minimum

Usage
-----
    python diagnose.py --dir path/to/run
    python diagnose.py --dir path/to/run --stage sens_dphi
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from coverage import filter_stages
from sensitivity import load_grid


def summarise(values: np.ndarray, label: str, threshold: float) -> None:
    """Print the distribution of one field, separating NaN from finite."""
    total = values.size
    n_nan = int(np.count_nonzero(~np.isfinite(values)))
    finite = values[np.isfinite(values)]

    print(f"  {label:<12} n={total:<8d} NaN={n_nan:<8d} "
          f"({100 * n_nan / total:5.1f}%)", end="")

    if finite.size == 0:
        print("  <- no finite values at all")
        return

    print(f"  min={finite.min():7.3f}  median={np.median(finite):7.3f}  "
          f"p95={np.quantile(finite, 0.95):7.3f}  max={finite.max():7.3f}  "
          f"pass@<{threshold:.1f}={100 * (finite <= threshold).mean():5.1f}%")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--dir", type=Path, default=config.DEFAULT_RUN_DIR)
    args = parser.parse_args(argv)

    grid = load_grid(args.dir.resolve())

    if "sens_dphi" not in grid:
        print("error: sensitivities missing; run sensitivity.py first")
        return 1

    h_values = grid["h_values"]
    print(f"grid: {len(h_values)} heights, "
          f"{len(grid['a_values'])} a-values, "
          f"{len(grid['ratio_values'])} ratio-values")

    # Pool the points that pass the offset condition across all heights, then
    # describe what the later stages see. This is the population the funnel
    # applies to, and it is NOT the same as all finite grid points — which is
    # exactly why a 87 % pass rate over the whole grid can coexist with zero
    # survivors in the funnel.
    #
    # `ratio` is an axis, not a field, so it has to be rebuilt from the mesh the
    # same way sensitivity.py does.
    a_values = grid["a_values"]
    ratio_values = grid["ratio_values"]
    A, R = np.meshgrid(a_values, ratio_values, indexing="ij")

    pooled = {key: [] for key in
              ("sens_dphi", "sens_phi", "slope_da", "sigma_dphi",
               "mag_major", "mag_minor")}
    pooled_ratio: list[np.ndarray] = []
    pooled_a: list[np.ndarray] = []

    n_dphi = 0
    n_nan_sens = 0

    print("\n=== per height, among points passing the offset condition ===")
    print(f"{'h':>7} {'n_dphi':>8} {'nan_sensD':>10} {'finite':>8} "
          f"{'pass':>8} {'min_sensD':>10}")
    print("-" * 58)

    for i in range(len(h_values)):
        stages = filter_stages(grid, i)
        mask = stages["dphi"]
        if not np.any(mask):
            continue
        n_dphi += int(mask.sum())

        for key in pooled:
            pooled[key].append(grid[key][i][mask])
        pooled_ratio.append(R[mask])
        pooled_a.append(A[mask])

        sens = grid["sens_dphi"][i][mask]
        n_nan = int(np.count_nonzero(~np.isfinite(sens)))
        n_nan_sens += n_nan

        finite = sens[np.isfinite(sens)]
        n_pass = int(np.count_nonzero(finite <= config.SENS_DPHI_MAX_DEG))
        min_v = float(finite.min()) if finite.size else float("nan")

        print(f"{h_values[i]:7.2f} {int(mask.sum()):8d} {n_nan:10d} "
              f"{finite.size:8d} {n_pass:8d} {min_v:10.3f}")

    if n_dphi == 0:
        print("\nno point passes the offset condition at any height.")
        print("That is a different problem: check that dphi reaches "
              f"{config.DPHI_TARGET:.0f} somewhere.")
        return 0

    print(f"\npoints passing |dphi-{config.DPHI_TARGET:.0f}| "
          f"<= {config.DPHI_TOL_DEG:.1f}: {n_dphi:,}")
    print(f"  of which sens_dphi is NaN: {n_nan_sens:,} "
          f"({100 * n_nan_sens / n_dphi:.1f}%)")

    print("\n=== fields among the dphi-passing points ===")
    arrays = {k: np.concatenate(v) for k, v in pooled.items() if v}

    summarise(arrays["sens_dphi"], "sens_dphi", config.SENS_DPHI_MAX_DEG)
    summarise(arrays["sens_phi"], "sens_phi", config.SENS_PHI_MAX_DEG)
    summarise(arrays["slope_da"], "slope_da", config.SLOPE_MAX_DEG_PER_MM)
    summarise(arrays["sigma_dphi"], "sigma_dphi", config.SIGMA_DPHI_MAX_DEG)
    summarise(arrays["mag_major"], "mag_major", config.MAG_FLOOR)
    summarise(arrays["mag_minor"], "mag_minor", config.MAG_FLOOR)

    # Where the dphi-passing points sit in ratio tells you whether they are
    # pressed against the edge of the grid, which is where the central-difference
    # stencil runs out of neighbours and produces NaN.
    ratios = np.concatenate(pooled_ratio)
    print(f"\n  ratio of dphi-passing points: "
          f"min={ratios.min():.2f} median={np.median(ratios):.2f} "
          f"max={ratios.max():.2f}   (grid max {ratio_values[-1]:.2f})")

    edge = np.isclose(ratios, ratio_values[-1])
    print(f"  sitting on the top ratio value: {int(edge.sum()):,} "
          f"({100 * edge.mean():.1f}%)")

    # Same question in `a`, because the invalid-geometry boundary is a function
    # of a as well: at high ratio the low-a side is cut off by B_MIN_MM.
    a_of = np.concatenate(pooled_a)
    print(f"  a of dphi-passing points:     "
          f"min={a_of.min():.2f} median={np.median(a_of):.2f} "
          f"max={a_of.max():.2f}   (grid max {a_values[-1]:.2f})")

    # Verdict: which of the three causes is responsible.
    print("\n=== verdict ===")
    finite_sens = arrays["sens_dphi"][np.isfinite(arrays["sens_dphi"])]

    if n_nan_sens / n_dphi > 0.5:
        print("  The majority of dphi-passing points have NaN sensitivity.")
        print("  The central-difference stencil needs neighbours on both sides,")
        print("  so points within the step of an invalid-geometry boundary are")
        print("  NaN. If dphi reaches its target only near that boundary, every")
        print("  candidate is lost. Fix: fall back to a one-sided difference")
        print("  near the boundary, or shrink SENSITIVITY_STEP_CELLS.")
    elif finite_sens.size and finite_sens.min() > config.SENS_DPHI_MAX_DEG:
        print(f"  All finite values exceed the threshold. The minimum is "
              f"{finite_sens.min():.2f} deg against a limit of "
              f"{config.SENS_DPHI_MAX_DEG:.1f}.")
        print("  This is a real physical limit at this printer bias, not a bug:")
        print("  the offset reaches 90 only where the geometry is sensitive.")
        print(f"  A limit of {1.05 * finite_sens.min():.2f} deg would admit the "
              f"best candidates.")
    else:
        print("  Some values are below the threshold, so the filter is not the")
        print("  whole story; check the later stages in the funnel.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
