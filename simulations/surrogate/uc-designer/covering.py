"""
Choose the set of heights whose intervals cover the required phase range.

The problem is interval covering: given, for each height, a set of contiguous
phase intervals, find a small set of heights whose union covers the target range
without gaps.

The greedy algorithm is optimal for interval covering from a fixed start — at
each step, from the current frontier, take the interval that reaches furthest.
The start itself is not fixed: phase is a circle, so the search runs from every
interval lower bound and keeps the best result.

What "best" means
-----------------
Coverage first, then how close the result is to a uniform-height build.

The cost is the height SPAN, not the height count. Two heights 0.2 mm apart give
a nearly flat surface, which is what the uniform-height architecture was chosen
for; two heights 5 mm apart do not, even though both are two heights. Counting
heights cannot tell those apart, and the count is the quantity the mechanical
argument cares least about.

Ties beyond the span are broken by the summed systematic sensitivity of the
chosen bands, so an equally compact solution with more robust bands wins.
"""

from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from coverage import HeightCoverage, Interval, all_coverages


# --------------------------------------------------------------------------- #
# Coverage arithmetic
# --------------------------------------------------------------------------- #

def merge_intervals(intervals: list[tuple[float, float]],
                    tol: float = 0.5) -> list[tuple[float, float]]:
    """Merge overlapping or nearly-touching intervals, sorted by lower bound."""
    if not intervals:
        return []
    ordered = sorted(intervals)
    merged = [list(ordered[0])]
    for lo, hi in ordered[1:]:
        if lo <= merged[-1][1] + tol:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    return [(lo, hi) for lo, hi in merged]


def uncovered(
    covered: list[tuple[float, float]],
    target: tuple[float, float] = (0.0, config.PHASE_RANGE_DEG),
    tol: float = 0.5,
) -> list[tuple[float, float]]:
    """Gaps left in the target range after merging the covered intervals."""
    lo_t, hi_t = target
    gaps = []
    cursor = lo_t
    for lo, hi in merge_intervals(covered, tol):
        if hi < cursor:
            continue
        if lo > cursor + tol:
            gaps.append((cursor, min(lo, hi_t)))
        cursor = max(cursor, hi)
        if cursor >= hi_t:
            break
    if cursor < hi_t - tol:
        gaps.append((cursor, hi_t))
    return gaps


# --------------------------------------------------------------------------- #
# Selection
# --------------------------------------------------------------------------- #

@dataclass
class Selection:
    """One candidate solution: a set of heights and what it achieves."""

    heights: list[float]
    intervals: list[Interval]
    covered: float
    gaps: list[tuple[float, float]]
    total_sensitivity: float

    @property
    def n_heights(self) -> int:
        return len(self.heights)

    @property
    def complete(self) -> bool:
        return not self.gaps

    @property
    def height_span(self) -> float:
        """
        Distance from the shortest to the tallest element, mm.

        This is the quantity that decides how close the array is to a uniform
        height. Two heights 0.2 mm apart are nearly flat; two heights 5 mm apart
        are a genuinely stepped surface. Counting heights alone cannot tell those
        apart, so the span is what the search should minimise after coverage.
        """
        return max(self.heights) - min(self.heights) if self.heights else 0.0

    @property
    def height_step(self) -> float:
        """
        Largest gap between adjacent heights, mm.

        A better measure of buildability than the span when there are three or
        more heights: a set spread evenly across a small span is easier to print
        than one with a single large jump. Zero for a uniform-height design.
        """
        if len(self.heights) < 2:
            return 0.0
        ordered = sorted(self.heights)
        return max(b - a for a, b in zip(ordered, ordered[1:]))


def _sensitivity_of(
    coverage: HeightCoverage,
    grid: dict[str, np.ndarray],
    h_index: int,
) -> float:
    """
    Mean systematic sensitivity over the points that survived the filters.

    Used only as a tie-break, so a mean is adequate: it ranks whole intervals by
    how fragile they are, without needing to align them to a phase grid.
    """
    from coverage import filter_stages

    stages = filter_stages(grid, h_index)
    sens = grid["sens_dphi"][h_index][stages["mag"]]
    finite = sens[np.isfinite(sens)]
    return float(finite.mean()) if finite.size else float("inf")


def _greedy_from(
    coverages: list[HeightCoverage],
    sens_by_height: dict[int, float],
    start_deg: float,
    width_deg: float,
) -> Selection:
    """
    Greedy interval covering beginning at one specific phase.

    Phase lives on a circle, so which point is called zero is arbitrary. The
    caller runs this from every plausible start and keeps the best result, rather
    than insisting that coverage begin at exactly 0 degrees. Insisting on that
    would report zero coverage whenever the achievable band happens to sit away
    from the branch cut, which is a property of the coordinate choice and not of
    the design.
    """
    # Normalise the window start into [0, 360). Phase is periodic, so a window
    # beginning at -65.8 degrees is the same window as one beginning at 294.2,
    # and normalising means the interval-shifting logic below only ever needs
    # shifts of 0 and +360 rather than an unbounded set.
    lo_t = float(np.remainder(start_deg, 360.0))
    hi_t = lo_t + width_deg
    frontier = lo_t

    chosen: list[Interval] = []
    chosen_idx: list[int] = []
    chosen_heights: list[float] = []

    while frontier < hi_t - 0.5:
        best = None
        for i, cov in enumerate(coverages):
            if i in chosen_idx:
                continue
            for iv in cov.intervals:
                # An interval is stored in [0, 360), or slightly above 360 when
                # it wraps the cut. Trying shift 0 and +360 therefore covers
                # every position on the circle relative to a window that itself
                # lies in [0, 720).
                for shift in (0.0, 360.0):
                    lo = iv.phi_lo + shift
                    hi = iv.phi_hi + shift

                    if lo > frontier + 0.5:
                        continue
                    if hi <= frontier + 0.5:
                        continue

                    reach = min(hi, hi_t)
                    key = (reach, -sens_by_height[i])
                    if best is None or key > best[0]:
                        best = (key, i, iv, reach)

        if best is None:
            break

        _, i, iv, reach = best
        chosen_idx.append(i)
        chosen_heights.append(coverages[i].h_mm)
        chosen.append(iv)
        frontier = reach

    # Coverage is measured against the requested window, applying the same
    # shifts that were used to reach it.
    covered_spans = []
    for iv in chosen:
        for shift in (0.0, 360.0):
            lo = iv.phi_lo + shift
            hi = iv.phi_hi + shift
            if hi > lo_t and lo < hi_t:
                covered_spans.append((max(lo, lo_t), min(hi, hi_t)))
                break

    covered_spans = merge_intervals(covered_spans)
    covered_width = sum(hi - lo for lo, hi in covered_spans)
    gaps = uncovered(covered_spans, (lo_t, hi_t))

    return Selection(
        heights=sorted(chosen_heights),
        intervals=chosen,
        covered=covered_width,
        gaps=gaps,
        total_sensitivity=sum(sens_by_height[i] for i in chosen_idx),
    )


def greedy_cover(
    coverages: list[HeightCoverage],
    grid: dict[str, np.ndarray],
    target: tuple[float, float] | None = None,
) -> Selection:
    """
    Greedy interval covering, optimised over the starting phase.

    At each step, among the unused heights whose intervals reach the current
    frontier, pick the one extending furthest. Ties are broken by summed
    sensitivity, so an equal-count solution with more robust bands wins.

    The greedy algorithm is optimal for interval covering from a FIXED start. The
    start itself is not fixed here: phase is a circle, so the search runs from
    every interval lower bound and keeps the solution covering the most. Without
    that, a band sitting away from 0 degrees would be reported as no coverage at
    all — a consequence of where the branch cut happens to fall.
    """
    width = config.PHASE_RANGE_DEG if target is None else target[1] - target[0]

    sens_by_height = {
        i: _sensitivity_of(cov, grid, i) for i, cov in enumerate(coverages)
    }

    # Candidate starts: every interval lower bound. An optimal covering can
    # always be shifted so that it begins exactly at one of them, so there is no
    # need to sample the circle more finely.
    starts: list[float] = []
    for cov in coverages:
        for iv in cov.intervals:
            starts.append(iv.phi_lo)
    if not starts:
        return Selection([], [], 0.0, [(0.0, width)], float("inf"))

    best: Selection | None = None
    best_key: tuple | None = None

    for s in sorted(set(starts)):
        sel = _greedy_from(coverages, sens_by_height, s, width)

        # Rank by what was ACHIEVED, then by how close the result is to a
        # uniform-height build. Coverage comes first so an empty selection
        # cannot win by needing no heights.
        #
        # The cost term is the height SPAN, not the height count. Two heights
        # 0.2 mm apart give a nearly flat surface, which is what the uniform-
        # height architecture was chosen for; two heights 5 mm apart do not.
        # Counting heights cannot distinguish those, and the count is what the
        # thesis actually cares least about.
        complete = sel.covered >= width - 0.5
        key = (
            complete,
            sel.covered,
            -sel.height_span,
            -sel.n_heights,
            -sel.total_sensitivity,
        )

        if best_key is None or key > best_key:
            best_key = key
            best = sel

    return best


def best_single_height(
    coverages: list[HeightCoverage],
    grid: dict[str, np.ndarray],
) -> Selection | None:
    """
    The height with the widest contiguous coverage, ties broken by sensitivity.

    This is the case where a single height might suffice: it is reported
    explicitly rather than left implicit in the general result, because a
    uniform-height design is materially simpler to build.
    """
    best = None
    for i, cov in enumerate(coverages):
        if not cov.intervals:
            continue
        widest = max(cov.intervals, key=lambda iv: iv.width)
        sens = _sensitivity_of(cov, grid, i)

        # A single interval cannot be judged against a [0, 360) window; the only
        # meaningful question is how wide it is. Gaps are therefore reported
        # relative to the interval itself, which is empty by construction.
        key = (widest.width, -sens)
        if best is None or key > best[0]:
            best = (key, Selection(
                heights=[cov.h_mm],
                intervals=[widest],
                covered=widest.width,
                gaps=[] if widest.width >= config.PHASE_RANGE_DEG else
                     [(0.0, config.PHASE_RANGE_DEG - widest.width)],
                total_sensitivity=sens,
            ))
    return best[1] if best else None


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #

def write_csv(path: Path, selections: list[Selection]) -> None:
    rows = []
    for sel in selections:
        rows.append({
            "n_heights": sel.n_heights,
            "heights": " ".join(f"{h:.2f}" for h in sel.heights),
            "height_span_mm": sel.height_span,
            "height_step_mm": sel.height_step,
            "covered_deg": sel.covered,
            "complete": int(sel.complete),
            "n_gaps": len(sel.gaps),
            "gaps": " ".join(f"{lo:.0f}-{hi:.0f}" for lo, hi in sel.gaps),
            "total_sensitivity": sel.total_sensitivity,
        })
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {path}")


def report(selection: Selection, single: Selection | None,
           target_deg: float = config.PHASE_RANGE_DEG) -> None:
    print("\n=== selection ===")

    if single is not None:
        print(f"widest single height : {single.heights[0]:.2f} mm, "
              f"{single.covered:.1f} deg"
              f"{'' if single.complete else f', {len(single.gaps)} gap(s)'}")

    print(f"minimal set          : {selection.n_heights} height(s) "
          f"{[f'{h:.2f}' for h in selection.heights]}")
    print(f"height span          : {selection.height_span:.2f} mm"
          + (f"  (largest step {selection.height_step:.2f} mm)"
             if selection.n_heights > 1 else "  (uniform height)"))
    print(f"covered              : {selection.covered:.1f} of "
          f"{target_deg:.0f} deg")

    # Gaps are reported in the window's own coordinates, which are normalised
    # into [0, 720). Converting back to the phase they correspond to keeps the
    # output readable.
    if selection.complete:
        print("coverage             : COMPLETE")
    else:
        print(f"coverage             : {len(selection.gaps)} gap(s)")
        for lo, hi in selection.gaps:
            lo_p = float(np.remainder(lo, 360.0))
            hi_p = float(np.remainder(hi, 360.0))
            print(f"    {lo_p:6.1f} … {hi_p:6.1f}  ({hi - lo:.1f} deg)")

    for iv in selection.intervals:
        lo_p = float(np.remainder(iv.phi_lo, 360.0))
        hi_p = float(np.remainder(iv.phi_hi, 360.0))
        print(f"  h={iv.h_mm:6.2f}  {lo_p:6.1f} … {hi_p:6.1f}  "
              f"({iv.width:.1f} deg, {iv.n_points} points)")


def main(argv: list[str] | None = None) -> int:
    import argparse

    from sensitivity import load_grid

    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "The coverage target defaults to config.PHASE_RANGE_DEG. Sweeping it "
            "is informative: the number of heights needed is usually flat over a "
            "wide range and then rises sharply, so the sweep shows what a small "
            "shortfall would buy."
        ),
    )
    parser.add_argument("--dir", type=Path, default=config.DEFAULT_RUN_DIR)
    parser.add_argument("--range-deg", type=float, default=config.PHASE_RANGE_DEG,
                        help="phase range the design must cover")
    parser.add_argument("--sweep", type=float, nargs="*", default=None,
                        help="report the height count for each of these ranges")
    args = parser.parse_args(argv)

    run_dir = args.dir.resolve()
    grid = load_grid(run_dir)

    if "sens_dphi" not in grid:
        print("error: sensitivities missing; run sensitivity.py first")
        return 1

    coverages = all_coverages(grid)

    if args.sweep:
        print("\n=== height count versus required range ===")
        print(f"{'range (deg)':>12} {'heights':>8} {'covered':>9} "
              f"{'span':>7}  set")
        print("-" * 78)
        for rng in sorted(args.sweep, reverse=True):
            sel = greedy_cover(coverages, grid, (0.0, rng))
            heights = " ".join(f"{h:.1f}" for h in sel.heights)
            print(f"{rng:12.0f} {sel.n_heights:8d} {sel.covered:9.1f} "
                  f"{sel.height_span:7.2f}  {heights}")
        print()

    single = best_single_height(coverages, grid)
    selection = greedy_cover(coverages, grid, (0.0, args.range_deg))

    report(selection, single, args.range_deg)
    write_csv(run_dir / config.SELECTION_FILENAME, [selection])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
