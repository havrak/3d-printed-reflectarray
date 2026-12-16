"""
The (phi, theta) grid, and running it.

A sweep is a set of points; the grid is the default set. Nothing here decides
what a point means -- that is ``deembed`` -- or how it is solved -- that is
``backend``.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import config
import store as store_mod


# --------------------------------------------------------------------------- #
# Points
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Point:
    """One (phi, theta) pair on a fixed geometry."""

    phi_deg: float
    theta_deg: float

    @property
    def label(self) -> str:
        return f"phi={self.phi_deg:g} theta={self.theta_deg:g}"


def build_grid(phi_deg=None, theta_deg=None,
               corner_theta_deg: float | None = None) -> list[Point]:
    """
    The default (phi, theta) grid, or a caller-supplied one.

    The azimuth range is [0, 45] degrees and that is the whole distinct range.
    The cell is mirror-symmetric about both diagonals, so a rotation of the
    plane of incidence by 90 degrees swaps the two principal axes without
    changing anything else; phi and phi + 90 are the same measurement with the
    labels exchanged. The interesting azimuth is therefore 45, where the plane
    of incidence contains the major axis.

    ``corner_theta_deg`` appends the polar angle a cell at the corner of a
    square aperture sees, which is the largest tilt any cell in the array is
    exposed to. It is added once, at phi = 45, because that is the worst case
    of the two.
    """
    if phi_deg is None:
        phi_deg = config.SWEEP_PHI_DEG
    if theta_deg is None:
        theta_deg = config.SWEEP_THETA_DEG

    points = [Point(float(p), float(t)) for p in phi_deg for t in theta_deg]

    if corner_theta_deg is not None:
        corner = Point(45.0, float(corner_theta_deg))
        if corner not in points:
            points.append(corner)

    return points


def corner_theta_deg(aperture_mm: float, focal_mm: float) -> float:
    """
    Polar angle of the corner cell of a square aperture.

    ``arctan(D / (sqrt(2) f))``, which is ``arctan(sqrt(2) tan(theta_edge))``:
    the corner of a square is a factor sqrt(2) further out than the middle of
    an edge, and the tilt follows the same factor in tangent space.
    """
    return float(np.rad2deg(np.arctan(aperture_mm / (np.sqrt(2.0) * focal_mm))))


# --------------------------------------------------------------------------- #
# The sweep
# --------------------------------------------------------------------------- #

@dataclass
class SweepResult:
    """Summary of a completed sweep."""

    records: list[store_mod.RunRecord] = field(default_factory=list)
    output_dir: Path | None = None

    @property
    def n_ok(self) -> int:
        return sum(1 for r in self.records if not r.problems)

    @property
    def n_flagged(self) -> int:
        return sum(1 for r in self.records if r.problems)

    @property
    def n_solved(self) -> int:
        """Points that cost a solve; the rest came from the store."""
        return sum(1 for r in self.records if r.role != "cache")

    @property
    def total_seconds(self) -> float:
        return sum(r.wall_time_s for r in self.records if r.wall_time_s == r.wall_time_s)

    def flagged(self) -> list[store_mod.RunRecord]:
        return [r for r in self.records if r.problems]


def run_sweep(backend, points: list[Point], a_mm: float,
              ratio: float, h_pillar_mm: float,
              progress: bool = True) -> SweepResult:
    """
    Solve every point, one solve each, and return what came out.

    The geometry is a required argument. A sweep measures one cell, and the
    cell has to be named by the caller: there is no default to fall back on.

    Points already in the store are not re-solved. The store is written as the
    sweep goes, so an interrupted sweep loses at most the point it was on.
    """
    a_mm = float(a_mm)
    ratio = float(ratio)
    h_pillar_mm = float(h_pillar_mm)

    result = SweepResult(output_dir=backend.out_dir)
    total = len(points)
    started = time.perf_counter()

    for index, point in enumerate(points, start=1):
        t0 = time.perf_counter()
        record = backend(a_mm, ratio, h_pillar_mm,
                         point.phi_deg, point.theta_deg)
        result.records.append(record)

        if progress:
            marker = "cached" if record.role == "cache" else f"{time.perf_counter() - t0:.0f}s"
            line = (
                f"[{index}/{total}] {point.label:<28} "
                f"phi_major={record.phi_major_deg:8.2f}  "
                f"dphi={record.delta_phi_deg:7.2f}  "
                f"|r|={record.mag_major:.3f}/{record.mag_minor:.3f}  ({marker})"
            )
            print(line)
            for problem in record.problems:
                print(f"        ! {problem}")

    if progress:
        print(
            f"sweep done: {result.n_solved} solved, "
            f"{total - result.n_solved} cached, "
            f"{result.n_flagged} flagged, "
            f"{time.perf_counter() - started:.0f}s total"
        )

    return result
