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
from coverage import HeightCoverage, Interval, all_coverages, filter_stages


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
    Mean tolerated bias over the points that survived the filters, mm.

    Used only as a tie-break, so a mean is adequate. Higher is better: it ranks
    whole intervals by how much printer error they absorb, so among equally
    compact solutions the more robust one wins.
    """
    stages = filter_stages(grid, h_index)
    tol = grid["bias_tol"][h_index][stages["mag"]]
    finite = tol[np.isfinite(tol)]
    # Negated so the ranking code, which maximises, prefers the LARGER tolerance.
    return -float(finite.mean()) if finite.size else float("inf")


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


def bias_sweep(
    grid: dict[str, np.ndarray],
    biases_um: list[float],
    range_deg: float,
) -> None:
    """
    Coverage achievable at each printer tolerance.

    This is the question the design actually needs answered. A single run says
    "at 10 um you get 360 degrees in three heights"; this says how that degrades
    as the printer gets worse, and therefore what tolerance the build has to meet.

    Each bias is evaluated by re-thresholding `bias_tol`, which is stored once.
    No sensitivities are recomputed, because sensitivity is linear in the bias —
    only the comparison against the floor changes.
    """
    print("\n=== coverage versus printer tolerance ===")
    print(f"{'bias (um)':>10} {'heights':>8} {'covered':>9} {'span':>7}  set")
    print("-" * 76)

    original = config.BIAS_TOL_MIN_MM
    try:
        for bias_um in biases_um:
            config.BIAS_TOL_MIN_MM = bias_um * 1e-3

            coverages = all_coverages(grid)
            sel = greedy_cover(coverages, grid, (0.0, range_deg))
            heights = " ".join(f"{h:.1f}" for h in sel.heights)

            print(f"{bias_um:10.0f} {sel.n_heights:8d} {sel.covered:9.1f} "
                  f"{sel.height_span:7.2f}  {heights}")
    finally:
        config.BIAS_TOL_MIN_MM = original
    print()


def union_coverage(
    coverages: list[HeightCoverage],
    target: float = config.PHASE_RANGE_DEG,
) -> tuple[float, list[tuple[float, float]]]:
    """
    Total phase covered by the union of the given heights' intervals.

    Intervals are placed on the circle, so each is added at three offsets before
    merging. Without that, a band spanning the branch cut would count as two
    fragments and the union would understate the coverage.

    Returns (covered degrees, merged spans clipped to the first cycle).
    """
    spans: list[tuple[float, float]] = []
    for cov in coverages:
        for iv in cov.intervals:
            for shift in (-360.0, 0.0, 360.0):
                spans.append((iv.phi_lo + shift, iv.phi_hi + shift))

    merged = merge_intervals(spans)
    if not merged:
        return 0.0, []

    # Clip to the first cycle so the total is a coverage figure rather than a
    # count inflated by the three offsets.
    clipped = []
    for lo, hi in merged:
        lo_c, hi_c = max(lo, 0.0), min(hi, 360.0)
        if hi_c > lo_c:
            clipped.append((lo_c, hi_c))

    covered = min(sum(hi - lo for lo, hi in clipped), target)
    return covered, clipped


def per_height_bias(
    grid: dict[str, np.ndarray],
    coverages: list[HeightCoverage],
) -> list[tuple[float, float, float]]:
    """
    Bias slack of each selected height: (h, min_bias_tol, median_bias_tol), in mm.

    Only points INSIDE the height's surviving intervals are considered, so the
    numbers describe the band the design actually uses rather than stray survivors
    elsewhere in the grid.

    Every such point already clears the floor — that is what put it in an interval
    — so the interesting quantity is the slack above it. A height whose minimum
    sits on the floor is PRINTER-LIMITED: it would deliver more phase range if the
    printer were better. A height whose minimum sits well above the floor is
    limited by the physics instead (the slope guard or the magnitude floor ended
    the interval), so improving the printer would buy nothing there.
    """
    out = []
    for cov in coverages:
        idx = int(np.argmin(np.abs(grid["h_values"] - cov.h_mm)))
        stages = filter_stages(grid, idx)
        phi_all = grid["phi_major"][idx]
        tol_all = grid["bias_tol"][idx]

        # Collect the point indices belonging to any of this height's intervals.
        member = np.zeros(phi_all.shape, dtype=bool)
        finite_phi = np.isfinite(phi_all)
        phi = np.remainder(phi_all, 360.0)
        for iv in cov.intervals:
            # Wrapping intervals already read continuously (phi_lo…phi_hi), so
            # only the samples need lifting past the cut.
            lo, hi = iv.phi_lo, iv.phi_hi
            lifted = phi + np.where(phi < lo, 360.0, 0.0)
            member |= finite_phi & (lifted >= lo) & (lifted <= hi)

        tol = tol_all[member & stages["mag"]]
        finite = tol[np.isfinite(tol)]
        if finite.size:
            out.append((float(grid["h_values"][idx]),
                        float(finite.min()), float(np.median(finite))))
        else:
            out.append((float(grid["h_values"][idx]), float("nan"), float("nan")))
    return out


def phase_margins(
    grid: dict[str, np.ndarray],
    coverages: list[HeightCoverage],
    floor_mm: float,
    n_bins: int = 12,
) -> None:
    """
    Report how much bias each part of the covered phase range can absorb.

    `per_height_bias` gives one number per height: it says whether a height is
    usable but not WHICH part of the phase range is fragile. Here the points that
    pass the PHYSICS filters are assigned to the intervals each height covers, and
    each bin takes the maximum over all selected heights:

        ok        some cell covers this bin while absorbing at least the floor
        marginal  the best cell in the bin needs a smaller bias than the floor
        fail      the best cell in the bin needs under half the floor

    The MAXIMUM, not the minimum, is the right aggregate. A reflectarray picks the
    cell that realises each required phase, so a bin is covered as long as ONE
    selected height delivers it; the design does not depend on every cell in the
    bin. Taking the minimum would report the interval edge — which is fragile by
    construction, since the last surviving point is the one the filters cut — and
    would call every covered interval fragile.

    Points are masked by the `sigma` stage, i.e. before the tolerance floor. The
    stages are cumulative, so masking by `mag` would admit only points that
    already absorb the floor, and the maximum could never fall below it.

    Bins are laid inside the covered intervals rather than over the full circle,
    so the table does not waste rows on phase the design never claimed. A
    branch-cut interval already reads continuously (`phi_lo`…`phi_hi`, with
    `phi_hi` past 360), so it is not split by the cut.
    """
    width = 360.0 / n_bins
    best: dict[int, float] = {}

    for cov in coverages:
        idx = int(np.argmin(np.abs(grid["h_values"] - cov.h_mm)))
        stages = filter_stages(grid, idx)
        keep_stage = stages["sigma"]
        phi = grid["phi_major"][idx][keep_stage]
        tol = grid["bias_tol"][idx][keep_stage]
        keep = np.isfinite(phi) & np.isfinite(tol)
        phi, tol = np.remainder(phi[keep], 360.0), tol[keep]

        for iv in cov.intervals:
            # For a wrapping interval `phi_lo`/`phi_hi` are already continuous
            # (e.g. 340…380), so the span needs no adjustment — only the phase
            # samples have to be lifted past the cut before testing membership.
            lo, hi = iv.phi_lo, iv.phi_hi
            unwrapped = phi + np.where(phi < lo, 360.0, 0.0)
            in_span = (unwrapped >= lo) & (unwrapped <= hi)
            if not in_span.any():
                continue
            p, t = unwrapped[in_span], tol[in_span]
            b = np.floor(np.remainder(p, 360.0) / width).astype(int) % n_bins
            for k in np.unique(b):
                tk = float(t[b == k].max())
                if k not in best or tk > best[k]:
                    best[k] = tk

    if not best:
        print("\nno surviving points to bin")
        return

    print(f"\n=== phase margin across the covered range ({n_bins} bins) ===")
    print(f"{'phase (deg)':>13} {'best bias':>10}  verdict")
    print("-" * 45)

    counts = {"ok": 0, "marginal": 0, "fail": 0}
    for b in range(n_bins):
        lo, hi = b * width, (b + 1) * width
        t = best.get(b)
        if t is None:
            print(f"{lo:5.0f} - {hi:5.0f} {'-':>10}  not covered")
            continue
        if t >= floor_mm:
            verdict = "ok"
        elif t >= 0.5 * floor_mm:
            verdict = "marginal"
        else:
            verdict = "fail"
        counts[verdict] += 1
        print(f"{lo:5.0f} - {hi:5.0f} {t * 1000:9.1f}  {verdict}")

    print()
    for label, key in (("holds at the floor", "ok"),
                       ("needs a smaller bias", "marginal"),
                       ("needs under half the floor", "fail")):
        n = counts[key]
        print(f"  {label:<28} {n * width:6.1f} deg  "
              f"({100.0 * n / n_bins:3.0f}%)")

    # Inside a covered interval the best point normally clears the floor, so the
    # verdict alone is close to tautological. The headroom is what carries
    # information: it is how far the printer could degrade before this bin is lost.
    covered_bins = {k: v for k, v in best.items()}
    if covered_bins:
        weak = min(covered_bins, key=covered_bins.get)
        strong = max(covered_bins, key=covered_bins.get)
        print(f"\n  weakest bin {weak * width:5.0f} - {(weak + 1) * width:5.0f} deg"
              f" at {covered_bins[weak] * 1000:.1f} um, "
              f"strongest {strong * width:5.0f} - {(strong + 1) * width:5.0f} deg"
              f" at {covered_bins[strong] * 1000:.1f} um.")
        print("  That spread is the headroom per bin, not a failure: coverage is")
        print("  held by the best cell, and the floor is what the design assumed.")


def coverage_robustness(
    grid: dict[str, np.ndarray],
    selection: Selection,
    biases_um: list[float],
    range_deg: float,
    n_bins: int = 12,
) -> None:
    """
    How much of the SELECTED coverage survives at each printer tolerance.

    This is deliberately different from `bias_sweep`. There, relaxing the
    tolerance lets new heights enter the selection, so the height set changes
    between rows and the comparison mixes configurations from different
    resonance regions — useful for asking "what could a better printer buy", but
    not for judging one design.

    Here the height set is frozen at the floor tolerance and only the coverage it
    delivers is re-measured. That answers the question a build actually faces:
    of the phase range this design claims, how much survives if the printer is
    worse than hoped.
    """
    if not selection.heights:
        print("\nno selection to test; nothing to report")
        return

    print("\n=== robustness of the selected design ===")
    print(f"heights fixed at: {' '.join(f'{h:.1f}' for h in selection.heights)}")
    print(f"\n{'bias (um)':>10} {'covered':>9} {'of target':>10}  note")
    print("-" * 52)

    floor_um = config.BIAS_TOL_MIN_MM * 1000.0
    original = config.BIAS_TOL_MIN_MM

    try:
        for bias_um in biases_um:
            config.BIAS_TOL_MIN_MM = bias_um * 1e-3

            # Recompute every height's intervals at this tolerance, then keep
            # only the selected ones.
            coverages = all_coverages(grid)
            chosen = [c for c in coverages
                      if any(abs(c.h_mm - h) < 1e-6 for h in selection.heights)]

            covered, _ = union_coverage(chosen, range_deg)
            pct = 100.0 * covered / range_deg if range_deg else 0.0

            note = ""
            if bias_um < floor_um:
                note = "tighter than floor"
            elif bias_um > floor_um:
                note = "looser than floor"

            print(f"{bias_um:10.0f} {covered:9.1f} {pct:9.1f}%  {note}")
    finally:
        config.BIAS_TOL_MIN_MM = original

    # The tolerance is restored to the floor here, so recomputing the intervals
    # gives exactly the coverage the selection was built from.
    floor_covs = [c for c in all_coverages(grid)
                  if any(abs(c.h_mm - h) < 1e-6 for h in selection.heights)]

    # Per-height slack, which shows whether the printer or the physics is the
    # limit at each height.
    print(f"\n{'h (mm)':>8} {'min bias':>10} {'median':>9}  limit")
    print("-" * 52)
    for h, lo, med in per_height_bias(grid, floor_covs):
        if not np.isfinite(lo):
            print(f"{h:8.2f} {'-':>10} {'-':>9}  no points")
            continue
        # Every point here already clears the floor, so a minimum at the floor
        # means the printer is what ends the interval.
        limit = "printer" if lo <= floor_um * 1e-3 * 1.1 else "physics"
        print(f"{h:8.2f} {lo * 1000:9.1f} {med * 1000:8.1f}  {limit}")

    print(f"\n  floor is {floor_um:.0f} um. A min bias at the floor means the")
    print("  interval ends because of the printer; well above it means the slope")
    print("  guard or the magnitude floor ended it, so a better printer buys nothing.")

    phase_margins(grid, floor_covs, floor_um * 1e-3, n_bins)


def main(argv: list[str] | None = None) -> int:
    import argparse

    from sensitivity import load_grid

    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "--bias-sweep relaxes the tolerance and lets new heights enter, which "
            "answers 'what could a better printer buy'. --robustness freezes the "
            "selected heights and answers 'how much of this design survives a "
            "worse printer'. They are different questions."
        ),
    )
    parser.add_argument("--dir", type=Path, default=config.DEFAULT_RUN_DIR)
    parser.add_argument("--range-deg", type=float, default=config.PHASE_RANGE_DEG,
                        help="phase range the design must cover")
    parser.add_argument("--bias-min", type=float, default=None, metavar="UM",
                        help="minimum printer tolerance to design for, in um; "
                             "overrides config.BIAS_TOL_MIN_MM")
    parser.add_argument("--sweep", type=float, nargs="*", default=None,
                        help="report the height count for each of these ranges")
    parser.add_argument("--bias-sweep", type=float, nargs="*", default=None,
                        metavar="UM",
                        help="relax the tolerance and let new heights enter")
    parser.add_argument("--robustness", type=float, nargs="*", default=None,
                        metavar="UM",
                        help="freeze the selection and test it at these tolerances")
    parser.add_argument("--bins", type=int, default=12, metavar="N",
                        help="number of phase bins in the margin table")
    args = parser.parse_args(argv)

    run_dir = args.dir.resolve()
    grid = load_grid(run_dir)

    if "bias_tol" not in grid:
        print("error: sensitivities missing; run sensitivity.py first")
        return 1

    if args.bias_min is not None:
        config.BIAS_TOL_MIN_MM = args.bias_min * 1e-3
        print(f"bias floor: {args.bias_min:.0f} um")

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

    if args.bias_sweep:
        bias_sweep(grid, sorted(args.bias_sweep, reverse=True), args.range_deg)

    single = best_single_height(coverages, grid)
    selection = greedy_cover(coverages, grid, (0.0, args.range_deg))

    report(selection, single, args.range_deg)

    if args.robustness:
        coverage_robustness(
            grid, selection, sorted(args.robustness, reverse=True),
            args.range_deg, args.bins,
        )

    write_csv(run_dir / config.SELECTION_FILENAME, [selection])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
