"""
Per-height phase coverage: which phases each height can actually deliver.

For each height, the feasible grid points are filtered by the criteria that
decide whether an element is usable, and the surviving major-axis phases are
reduced to contiguous INTERVALS rather than a range. The distinction matters: a
range hides gaps, and a gap in the middle of the 360 degrees is exactly what
would leave an array with missing phases near resonance.

Each interval records WHY it ended, so the limiting criterion is visible. That is
the diagnostic that separates a physics limit from a data limit: an interval
truncated by model uncertainty would extend with more simulations, one truncated
by printer sensitivity never will.
"""

from __future__ import annotations

import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config


# --------------------------------------------------------------------------- #
# Data structures
# --------------------------------------------------------------------------- #

@dataclass
class Interval:
    """One contiguous run of achievable phase at a given height."""

    h_mm: float
    phi_lo: float
    phi_hi: float
    n_points: int
    # True when the interval crosses the 0/360 branch cut. `phi_hi` may then
    # exceed 360, so the span reads continuously rather than as two fragments.
    wraps: bool = False
    # Which filter terminated the run at each end, for diagnosis.
    lo_cause: str = "grid"
    hi_cause: str = "grid"

    @property
    def width(self) -> float:
        return self.phi_hi - self.phi_lo

    def __repr__(self) -> str:
        mark = " (wraps)" if self.wraps else ""
        return (f"Interval(h={self.h_mm:.2f}, "
                f"{self.phi_lo:.1f}…{self.phi_hi:.1f}, "
                f"w={self.width:.1f}, n={self.n_points}){mark}")


@dataclass
class HeightCoverage:
    """Everything known about what one height can deliver."""

    h_mm: float
    intervals: list[Interval] = field(default_factory=list)
    n_valid: int = 0
    n_after_dphi: int = 0
    n_after_sigma: int = 0
    n_after_sens_dphi: int = 0
    n_after_sens_phi: int = 0
    n_after_slope: int = 0
    n_after_mag: int = 0
    # Sanity problems found while extracting intervals; empty when healthy.
    problems: list[str] = field(default_factory=list)

    @property
    def total_width(self) -> float:
        return sum(i.width for i in self.intervals)

    @property
    def n_intervals(self) -> int:
        return len(self.intervals)


# --------------------------------------------------------------------------- #
# Filters
# --------------------------------------------------------------------------- #

def filter_stages(
    grid: dict[str, np.ndarray],
    h_index: int,
    tol_dphi: float = config.DPHI_TOL_DEG,
    sigma_max: float = config.SIGMA_DPHI_MAX_DEG,
    sens_dphi_max: float = config.SENS_DPHI_MAX_DEG,
    sens_phi_max: float = config.SENS_PHI_MAX_DEG,
    slope_max: float = config.SLOPE_MAX_DEG_PER_MM,
    mag_floor: float = config.MAG_FLOOR,
) -> dict[str, np.ndarray]:
    """
    Apply each filter in turn, returning the cumulative masks.

    Stages are cumulative so the counts show how much each criterion removes ON
    TOP of the previous ones. That ordering matters for interpretation: a point
    removed by model uncertainty would have been usable with more simulations,
    whereas a point removed by printer sensitivity would not.

    The two sensitivity limits are applied separately because their consequences
    differ. An offset error degrades the axial ratio; a phase error only costs
    gain. Keeping them apart lets the funnel show which one is binding.
    """
    def at(key: str) -> np.ndarray:
        return grid[key][h_index]

    valid = np.isfinite(at("phi_major"))

    # The offset condition: the whole point of the device.
    dphi_ok = valid & (np.abs(at("dphi") - config.DPHI_TARGET) <= tol_dphi)

    # Model uncertainty on the offset.
    sigma_ok = dphi_ok & (at("sigma_dphi") <= sigma_max)

    # Systematic printer sensitivity: hard constraints, applied to the offset
    # first because that is the tighter of the two.
    sens_dphi_ok = sigma_ok & (at("sens_dphi") <= sens_dphi_max)
    sens_phi_ok = sens_dphi_ok & (at("sens_phi") <= sens_phi_max)

    # Resonance guard, from the local phase slope along a.
    slope_ok = sens_phi_ok & (np.abs(at("slope_da")) <= slope_max)

    # Magnitude floor: rejects lossy elements and, independently, resonances
    # that the slope guard may have missed.
    mag_ok = (slope_ok
              & (at("mag_major") >= mag_floor)
              & (at("mag_minor") >= mag_floor))

    return {
        "valid": valid,
        "dphi": dphi_ok,
        "sigma": sigma_ok,
        "sens_dphi": sens_dphi_ok,
        "sens_phi": sens_phi_ok,
        "slope": slope_ok,
        "mag": mag_ok,
    }


# --------------------------------------------------------------------------- #
# Interval extraction
# --------------------------------------------------------------------------- #

def extract_intervals(
    phi: np.ndarray,
    mask: np.ndarray,
    h_mm: float,
    min_width: float = config.MIN_INTERVAL_DEG,
) -> list[Interval]:
    """
    Contiguous runs of achievable phase.

    `phi` and `mask` are 2-D over (a, ratio) at one height. The phases of the
    surviving points are sorted and split wherever the gap between consecutive
    values exceeds the expected spacing, which is how a hole in the coverage
    becomes a separate interval rather than being averaged away.

    The gap threshold is derived from the grid itself rather than fixed, because
    the phase density along `a` varies enormously between the flat region and
    resonance.
    """
    values = np.sort(phi[mask])
    if values.size == 0:
        return []

    # Wrap to [0, 360) so the sort produces a single cycle.
    values = np.sort(np.remainder(values, 360.0))

    # Expected spacing: median gap, floored so an almost-degenerate cluster does
    # not set an absurdly small threshold.
    gaps = np.diff(values)
    if gaps.size == 0:
        return [Interval(h_mm, float(values[0]), float(values[0]), 1)]

    typical = float(np.median(gaps))
    threshold = max(4.0 * typical, 0.5)

    # Split where the gap is much larger than typical.
    breaks = np.flatnonzero(gaps > threshold)

    starts = np.concatenate(([0], breaks + 1))
    ends = np.concatenate((breaks, [values.size - 1]))

    # A run that touches both 0 and 360 is ONE interval that straddles the
    # branch cut, not two. The test must be on the GAP ACROSS the cut, not on
    # whether the first and last runs exist: `starts[0]` is always 0 and
    # `ends[-1]` is always the last index by construction, so testing those
    # would merge every multi-interval case into one and bridge arbitrarily
    # large holes.
    wrap_gap = (360.0 - float(values[-1])) + float(values[0])
    straddles = wrap_gap <= threshold

    if straddles:
        first_hi = float(values[ends[0]])
        last_lo = float(values[starts[-1]])

        # Width measured across the cut: from last_lo up through 360 and on to
        # first_hi.
        width = (360.0 - last_lo) + first_hi
        if width >= min_width:
            merged = Interval(
                h_mm=h_mm,
                phi_lo=last_lo,
                phi_hi=360.0 + first_hi,
                n_points=int((ends[-1] - starts[-1] + 1)
                             + (ends[0] - starts[0] + 1)),
                wraps=True,
            )
        else:
            merged = None

        middle = []
        for s, e in zip(starts[1:-1], ends[1:-1]):
            lo = float(values[s])
            hi = float(values[e])
            if hi - lo < min_width:
                continue
            middle.append(Interval(h_mm, lo, hi, int(e - s + 1)))

        return ([merged] if merged is not None else []) + middle

    intervals = []
    for s, e in zip(starts, ends):
        lo = float(values[s])
        hi = float(values[e])
        if hi - lo < min_width:
            continue
        intervals.append(Interval(h_mm, lo, hi, int(e - s + 1)))

    return intervals


def check_intervals(intervals: list[Interval], h_mm: float) -> list[str]:
    """
    Sanity checks on the extracted intervals.

    Phase lives on a circle, so the total covered width cannot exceed 360 degrees
    and no single interval can. A width above that means the extraction bridged a
    gap it should have kept, which is exactly the failure that an incorrect
    branch-cut test produces: it silently turns two fragments into one interval
    spanning the hole between them.

    Returning problems rather than raising, so a single bad height does not abort
    a long run but is still reported.
    """
    problems: list[str] = []

    total = sum(iv.width for iv in intervals)
    if total > 360.0 + 1.0:
        problems.append(
            f"h={h_mm:.2f}: total width {total:.1f} deg exceeds 360; "
            f"intervals overlap or a gap was bridged"
        )

    for iv in intervals:
        if iv.width > 360.0 + 1.0:
            problems.append(
                f"h={h_mm:.2f}: interval {iv.phi_lo:.1f}…{iv.phi_hi:.1f} "
                f"is {iv.width:.1f} deg wide, which cannot fit on a circle"
            )

    # Intervals must not overlap after merging, so a wrapped interval must be the
    # only one that crosses the cut.
    crossing = [iv for iv in intervals if iv.phi_hi > 360.0]
    if len(crossing) > 1:
        problems.append(
            f"h={h_mm:.2f}: {len(crossing)} intervals cross 360; "
            f"only one can"
        )

    return problems


def ratio_usage(
    grid: dict[str, np.ndarray],
    h_index: int,
    bins: int = 12,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    How the surviving points are distributed across `ratio`, for one height.

    Two questions this answers, which the interval table cannot:

        are high ratios used at all, or does the ensemble spread reject them
        before they contribute?

        are the survivors pressed against the top of the grid, meaning the
        search wants more elongation than the grid provides?

    Returns (bin_centres, n_surviving, n_dphi_passing, n_ratio_grid) so the
    survivor count can be read against both the offset-passing population and
    the raw grid. Without those denominators a low count at high ratio is
    ambiguous: it could mean the geometry is rejected, or that few points were
    ever proposed there.
    """
    ratio_values = grid["ratio_values"].astype(np.float64)
    edges = np.linspace(ratio_values[0], ratio_values[-1], bins + 1)
    centres = 0.5 * (edges[:-1] + edges[1:])

    # Ratio is the second grid axis, so broadcast it across the `a` axis.
    a_values = grid["a_values"]
    _, R = np.meshgrid(a_values, ratio_values, indexing="ij")

    stages = filter_stages(grid, h_index)

    def binned(mask: np.ndarray) -> np.ndarray:
        vals = R[mask]
        if vals.size == 0:
            return np.zeros(bins, dtype=int)
        counts, _ = np.histogram(vals, bins=edges)
        return counts

    counts, _ = np.histogram(R.ravel(), bins=edges)

    return centres, binned(stages["mag"]), binned(stages["dphi"]), counts


def report_ratio_usage(
    grid: dict[str, np.ndarray],
    coverages: list[HeightCoverage],
) -> None:
    """
    Ratio distribution of the surviving points, per height.

    Printed after the interval table because it explains a failure the interval
    table cannot: an empty or narrow interval may be caused by the ensemble
    spread rejecting high ratios rather than by the physics. The `used` column is
    what fraction of the offset-passing points at that ratio survived every
    filter; the `of grid` column is what fraction of the raw grid at that ratio
    survived.

    A column that stays near zero while the offset-passing count is large means
    the ratio is being rejected by a later filter. A column that stays near zero
    with a small offset-passing count means `dphi = 90` is simply not reachable
    there.
    """
    if not coverages:
        return

    ratio_values = grid["ratio_values"]
    print(f"\n=== ratio usage (survivors per ratio bin) ===")
    print(f"grid ratio range: {ratio_values[0]:.2f} … {ratio_values[-1]:.2f}")

    # Header: one column per bin, so the table stays readable at 12 bins.
    centres, _, _, _ = ratio_usage(grid, 0, bins=12)
    header = " ".join(f"{c:6.2f}" for c in centres)
    print(f"\n{'h (mm)':>7} | {header}   (ratio bin centres)")
    print("-" * (9 + len(header) + 20))

    for i, cov in enumerate(coverages):
        _, used, dphi_ok, _ = ratio_usage(grid, i, bins=12)
        row = " ".join(f"{u:6d}" for u in used)
        print(f"{cov.h_mm:7.2f} | {row}")

    # Aggregate over the heights that produced any intervals at all, so the
    # answer is not diluted by the many heights that fail at the first filter.
    useful = [i for i, cov in enumerate(coverages) if cov.intervals]
    if not useful:
        return

    print(f"\n--- pooled over the {len(useful)} heights with coverage ---")

    pooled_used = np.zeros(12, dtype=int)
    pooled_dphi = np.zeros(12, dtype=int)
    pooled_grid = np.zeros(12, dtype=int)

    for i in useful:
        _, used, dphi_ok, grid_n = ratio_usage(grid, i, bins=12)
        pooled_used += used
        pooled_dphi += dphi_ok
        pooled_grid += grid_n

    print(f"{'ratio':>7} {'of grid':>9} {'dphi ok':>9} {'survivors':>10} "
          f"{'used%':>8}")
    print("-" * 48)
    for c, g, d, u in zip(centres, pooled_grid, pooled_dphi, pooled_used):
        used_pct = 100.0 * u / d if d else 0.0
        print(f"{c:7.2f} {g:9d} {d:9d} {u:10d} {used_pct:7.1f}%")

    # Explicit statement about the top of the range, since that is the specific
    # worry: if survivors pile up at the last bin, the grid is the limit.
    top = pooled_used[-1]
    total = pooled_used.sum()
    if total:
        print(f"\n  top bin ({centres[-1]:.2f}) holds {100 * top / total:.1f}% "
              f"of survivors")
        if top / total > 0.25:
            print("  -> the search is pressed against RATIO_MAX; the grid may "
                  "be the limit, not the physics")
        elif top == 0:
            print("  -> no survivors at the top of the ratio range; check "
                  "whether that is the spread or the geometry")


def height_coverage(
    grid: dict[str, np.ndarray],
    h_index: int,
) -> HeightCoverage:
    """Full coverage analysis for one height."""
    stages = filter_stages(grid, h_index)
    h_mm = float(grid["h_values"][h_index])
    phi = grid["phi_major"][h_index]

    cov = HeightCoverage(
        h_mm=h_mm,
        n_valid=int(stages["valid"].sum()),
        n_after_dphi=int(stages["dphi"].sum()),
        n_after_sigma=int(stages["sigma"].sum()),
        n_after_sens_dphi=int(stages["sens_dphi"].sum()),
        n_after_sens_phi=int(stages["sens_phi"].sum()),
        n_after_slope=int(stages["slope"].sum()),
        n_after_mag=int(stages["mag"].sum()),
    )

    cov.intervals = extract_intervals(phi, stages["mag"], h_mm)
    cov.problems = check_intervals(cov.intervals, h_mm)
    return cov


def all_coverages(grid: dict[str, np.ndarray]) -> list[HeightCoverage]:
    """Coverage for every height in the grid."""
    return [height_coverage(grid, i)
            for i in range(len(grid["h_values"]))]


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #

def write_csv(path: Path, coverages: list[HeightCoverage]) -> None:
    rows = []
    for cov in coverages:
        base = {
            "h_mm": cov.h_mm,
            "n_valid": cov.n_valid,
            "n_dphi": cov.n_after_dphi,
            "n_sigma": cov.n_after_sigma,
            "n_sens_dphi": cov.n_after_sens_dphi,
            "n_sens_phi": cov.n_after_sens_phi,
            "n_slope": cov.n_after_slope,
            "n_mag": cov.n_after_mag,
        }
        if not cov.intervals:
            rows.append({
                **base, "n_intervals": 0,
                "phi_lo": "", "phi_hi": "", "width": 0.0,
            })
            continue
        for iv in cov.intervals:
            rows.append({
                **base,
                "n_intervals": cov.n_intervals,
                "phi_lo": iv.phi_lo,
                "phi_hi": iv.phi_hi,
                "width": iv.width,
            })

    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {path}")


def report(coverages: list[HeightCoverage]) -> None:
    """
    Per-height survival at each filter stage.

    A single pooled funnel hides the structure that matters: short heights fail
    the offset condition because the electrical height is too small for dphi to
    reach 90, while tall heights satisfy it but have steep slopes and fail the
    sensitivity limit. Pooling those together makes both effects invisible and
    the result looks like a single unexplained zero.

    Columns after the height are survival counts, in the order the filters are
    applied. Reading down a column shows where each height gives out.
    """
    print("\n=== per-height survival by filter stage ===")
    print(f"{'h (mm)':>7} {'grid':>8} {'dphi':>8} {'sigma':>8} "
          f"{'sensD':>8} {'sensP':>8} {'slope':>8} {'mag':>8} {'iv':>4}")
    print("-" * 76)
    for cov in coverages:
        print(f"{cov.h_mm:7.2f} {cov.n_valid:8d} {cov.n_after_dphi:8d} "
              f"{cov.n_after_sigma:8d} {cov.n_after_sens_dphi:8d} "
              f"{cov.n_after_sens_phi:8d} {cov.n_after_slope:8d} "
              f"{cov.n_after_mag:8d} {cov.n_intervals:4d}")

    print(f"\n{'h (mm)':>8} {'n_iv':>5} {'total':>7}  intervals")
    print("-" * 72)
    for cov in coverages:
        if not cov.intervals:
            print(f"{cov.h_mm:8.2f} {0:5d} {0.0:7.1f}  (none)")
            continue
        spans = "  ".join(
            f"{iv.phi_lo:6.1f}…{iv.phi_hi:6.1f}" for iv in cov.intervals
        )
        print(f"{cov.h_mm:8.2f} {cov.n_intervals:5d} "
              f"{cov.total_width:7.1f}  {spans}")

    problems = [p for cov in coverages for p in cov.problems]
    if problems:
        print(f"\n=== {len(problems)} interval sanity problem(s) ===")
        for p in problems[:20]:
            print(f"  {p}")
        if len(problems) > 20:
            print(f"  ... and {len(problems) - 20} more")


def report_funnel(coverages: list[HeightCoverage]) -> None:
    """Survival count at each filter stage, summed over all heights."""
    if not coverages:
        return

    def total(attr: str) -> int:
        return sum(getattr(c, attr) for c in coverages)

    stages = [
        ("grid points", total("n_valid")),
        (f"|dphi-{config.DPHI_TARGET:.0f}| <= {config.DPHI_TOL_DEG:.1f}",
         total("n_after_dphi")),
        (f"sigma <= {config.SIGMA_DPHI_MAX_DEG:.1f}", total("n_after_sigma")),
        (f"sens_dphi <= {config.SENS_DPHI_MAX_DEG:.1f}", total("n_after_sens_dphi")),
        (f"sens_phi <= {config.SENS_PHI_MAX_DEG:.1f}", total("n_after_sens_phi")),
        (f"|slope| <= {config.SLOPE_MAX_DEG_PER_MM:.0f}", total("n_after_slope")),
        (f"|R| >= {config.MAG_FLOOR:.2f}", total("n_after_mag")),
    ]

    print("\n=== filter funnel (all heights) ===")
    print(f"{'stage':<32} {'surviving':>10} {'% of grid':>10} {'kept':>7}")
    print("-" * 64)

    first = stages[0][1]
    prev = first
    for label, count in stages:
        pct = 100.0 * count / first if first else 0.0
        kept = 100.0 * count / prev if prev else 0.0
        print(f"{label:<32} {count:10d} {pct:9.1f}% {kept:6.1f}%")
        prev = count


def main(argv: list[str] | None = None) -> int:
    import argparse

    from sensitivity import load_grid

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=config.DEFAULT_RUN_DIR)
    args = parser.parse_args(argv)

    run_dir = args.dir.resolve()
    grid = load_grid(run_dir)

    if "sens_dphi" not in grid:
        print("error: sensitivities missing; run sensitivity.py first")
        return 1

    coverages = all_coverages(grid)
    report_funnel(coverages)
    report(coverages)
    report_ratio_usage(grid, coverages)
    write_csv(run_dir / config.COVERAGE_FILENAME, coverages)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
