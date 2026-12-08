"""
The refinement loop: seed, probe, step, repeat.

Shape of the search
-------------------
The surrogate has already chosen the geometry, so this is not a global search.
It is a local one, and the local model is a linearisation of the two phases
about the seed. That gives the loop its structure:

1.  **Solve the seed.** If it already hits the target, stop -- a refinement that
    moves a good answer is worse than one that leaves it alone.
2.  **Probe.** Two extra solves, one per geometry axis, to estimate the
    Jacobian. The probe size is not a fixed number of millimetres: it is the
    box half-width from :func:`jacobian.box_half_widths`, so a sensitive cell is
    probed with a small displacement and a flat one with a large one.
3.  **Step.** Invert the linear model and move. The step is clamped to the box,
    because outside it the linear model is not believed.
4.  **Shrink and repeat.** If a step overshoots, the box halves and the next
    stage works closer in. Bounded by ``MAX_STAGES``, so a cell that will not
    converge is reported as such instead of burning solves.

Two things this loop deliberately does not do. It does not touch ``H_pillar`` --
height is fixed by the surrogate's choice and refining it would be a different,
larger search. And it does not use the band: the target is a pair of numbers at
one frequency, so the whole band is discarded at extraction.

Failure is a result
-------------------
Every exit path produces a ``SearchResult`` carrying the best point found, its
residual, whether it converged, and why it stopped. A cell that cannot be
refined is information about the surrogate's error and belongs in the report, so
no path raises merely because the target was missed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

import config
import jacobian
import objective


# --------------------------------------------------------------------------- #
# Solver interface
# --------------------------------------------------------------------------- #

# The one thing this module needs from the outside world: given a geometry, give
# back a measurement. Injected rather than imported so the loop can be tested
# against a synthetic surface, and so the CST backend stays replaceable.
SolverFn = Callable[[objective.Geometry, objective.Target, int, str],
                    objective.Measurement]


@dataclass
class SearchResult:
    """
    Outcome of refining one target.

    ``converged`` means the final residual is inside both tolerances. It is not
    the same as "did the loop terminate" -- ``stop_reason`` says why the loop
    ended, and a cell can terminate cleanly on a residual it could not reduce
    further.

    ``trajectory`` holds every point solved for this target in order, which is
    what ``report.py`` turns into the per-element path. It is the full record,
    not just the winner, because the shape of the path is how a non-converging
    cell is diagnosed.
    """

    target: objective.Target
    best_geometry: objective.Geometry
    best_measurement: objective.Measurement
    best_residual: objective.Residual
    converged: bool
    stop_reason: str
    n_solves: int
    stages_used: int
    trajectory: list[tuple[objective.Geometry, objective.Measurement]] = field(
        default_factory=list
    )

    @property
    def label(self) -> str:
        return self.target.label

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "target": self.target.to_dict(),
            "best_geometry": self.best_geometry.to_dict(),
            "best_measurement": self.best_measurement.to_dict(),
            "best_residual": self.best_residual.to_dict(),
            "converged": self.converged,
            "stop_reason": self.stop_reason,
            "n_solves": self.n_solves,
            "stages_used": self.stages_used,
            "displacement_mm": {
                "a": self.best_geometry.a_mm - self.target.a_seed_mm,
                "ratio": self.best_geometry.ratio - self.target.ratio_seed,
                "b": (self.best_geometry.b_mm
                      - self.target.a_seed_mm / self.target.ratio_seed),
            },
            "trajectory": [
                {"geometry": g.to_dict(), "measurement": m.to_dict()}
                for g, m in self.trajectory
            ],
        }


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _probe_geometry(
    seed: objective.Geometry, axis: int, half_widths: tuple[float, float]
) -> objective.Geometry | None:
    """
    The probe point along one geometry axis, or None if it leaves the bounds.

    Probes are placed at the box edge rather than at an arbitrary small delta so
    that the finite difference spans the region the step will actually move in.
    A probe at 1 micrometre would measure the local derivative of a meshed
    structure, which is noise; a probe at the box edge measures the average
    slope over the distance the search cares about.

    The sign is chosen to stay inside the geometry bounds, so a cell sitting on
    ``A_MAX_MM`` is probed downwards.
    """
    da, dratio = 0.0, 0.0
    if axis == 0:
        da = half_widths[0]
    else:
        dratio = half_widths[1]

    for sign in (1.0, -1.0):
        probe = objective.Geometry(
            a_mm=seed.a_mm + sign * da,
            ratio=seed.ratio + sign * dratio,
            h_pillar_mm=seed.h_pillar_mm,
            h_base_mm=seed.h_base_mm,
            eps_r=seed.eps_r,
        )
        if probe.in_bounds():
            return probe
    return None


def _snap(geometry: objective.Geometry) -> objective.Geometry:
    """
    Round to the precision the CST model is driven at.

    ``Parameters.json`` takes ``a`` and ``ratio`` as free floats, but the store
    keys on rounded values and the printer cannot do better than the CAD
    decimals, so snapping here keeps the solved point and the recorded point the
    same point. Without it a re-solve of "the same" geometry can miss the cache.
    """
    return objective.Geometry(
        a_mm=round(geometry.a_mm, config.A_DECIMALS),
        ratio=round(geometry.ratio, config.RATIO_DECIMALS),
        h_pillar_mm=geometry.h_pillar_mm,
        h_base_mm=geometry.h_base_mm,
        eps_r=geometry.eps_r,
    )


# --------------------------------------------------------------------------- #
# The loop
# --------------------------------------------------------------------------- #

def refine_target(
    target: objective.Target,
    solver: SolverFn,
    stage_offset: int = 0,
) -> SearchResult:
    """
    Refine one target. Pure function of the target and the solver.

    No file handles, no global state, no printing of results. The solver is
    responsible for persistence (it owns the store), which keeps this function
    callable from a test with a three-line stub and keeps the CST dependency at
    the edge of the module graph.

    ``stage_offset`` lets the caller number the stages of successive targets
    continuously, so the trajectory column in the report does not restart at
    zero for every element.
    """
    seed = objective.Geometry(
        a_mm=target.a_seed_mm,
        ratio=target.ratio_seed,
        h_pillar_mm=target.h_pillar_mm,
        h_base_mm=target.h_base_mm,
        eps_r=target.eps_r,
    )

    trajectory: list[tuple[objective.Geometry, objective.Measurement]] = []
    n_solves = 0

    def solve(geometry: objective.Geometry, role: str, stage: int):
        """Solve once, append to the trajectory, and count it."""
        nonlocal n_solves
        geometry = _snap(geometry)
        measurement = solver(geometry, target, stage_offset + stage, role)
        trajectory.append((geometry, measurement))
        n_solves += 1
        return geometry, measurement

    # -- stage 0: the seed ------------------------------------------------ #

    seed_geometry, seed_measurement = solve(seed, "seed", 0)
    best = objective.best_of(target, [(seed_geometry, seed_measurement)])
    best_geometry, best_measurement, best_residual = best

    if best_residual.converged:
        return SearchResult(
            target=target,
            best_geometry=best_geometry,
            best_measurement=best_measurement,
            best_residual=best_residual,
            converged=True,
            stop_reason="seed within tolerance",
            n_solves=n_solves,
            stages_used=1,
            trajectory=trajectory,
        )

    # -- stages 1..MAX_STAGES --------------------------------------------- #

    current_geometry, current_measurement = seed_geometry, seed_measurement
    half_widths: tuple[float, float] | None = None
    jac: np.ndarray | None = None
    stop_reason = "stage limit reached"
    stages_used = 1

    for stage in range(1, config.MAX_STAGES + 1):
        if n_solves >= config.MAX_RUNS_PER_TARGET:
            stop_reason = f"solve budget exhausted ({config.MAX_RUNS_PER_TARGET})"
            break

        stages_used = stage + 1

        # -- estimate or reuse the Jacobian ------------------------------ #
        if jac is None:
            # Before the first Jacobian there is no sensitivity information, so
            # the probe distance falls back to the minimum box. Once a Jacobian
            # exists the probe moves out to the box edge, which is the region the
            # step will actually traverse.
            probe_widths = half_widths or (
                config.BOX_MIN_DA_MM, config.BOX_MIN_DRATIO
            )

            probes: list[tuple[objective.Geometry, objective.Measurement]] = []
            for axis in (0, 1):
                if n_solves >= config.MAX_RUNS_PER_TARGET:
                    break
                probe = _probe_geometry(current_geometry, axis, probe_widths)
                if probe is None or probe.key == current_geometry.key:
                    continue
                probes.append(solve(probe, "probe", stage))

            if not probes:
                stop_reason = "no in-bounds probe point; geometry sits on a bound"
                break

            try:
                jac = jacobian.estimate(
                    probes + [(current_geometry, current_measurement)],
                    reference=current_geometry,
                    reference_measurement=current_measurement,
                )
            except ValueError as exc:
                stop_reason = f"jacobian failed: {exc}"
                break

            if half_widths is None:
                half_widths = jacobian.box_half_widths(jac)

        # ``half_widths`` is concrete from here on: either it survived from an
        # earlier stage or the block above just built it. The assert states the
        # invariant for the type checker (and for the reader).
        assert half_widths is not None

        # -- take the step ----------------------------------------------- #
        residual_vector = objective.residual(target, current_measurement).vector
        step = jacobian.newton_step(jac, residual_vector)
        step = jacobian.clamp_step(step, half_widths)

        if (abs(step[0]) < config.MIN_STEP_MM
                and abs(step[1]) < config.MIN_STEP_RATIO):
            stop_reason = (
                f"step below resolution "
                f"(da={step[0]:+.4f} mm, dratio={step[1]:+.4f})"
            )
            break

        candidate = objective.Geometry(
            a_mm=current_geometry.a_mm + step[0],
            ratio=current_geometry.ratio + step[1],
            h_pillar_mm=current_geometry.h_pillar_mm,
            h_base_mm=current_geometry.h_base_mm,
            eps_r=current_geometry.eps_r,
        )

        if not candidate.in_bounds():
            # A step out of bounds is not a reason to give up: shrink the box
            # and re-derive, which pulls the step back in from the same point.
            shrunk = _shrink(half_widths)
            if shrunk is None:
                stop_reason = (
                    f"box collapsed at a bound: "
                    f"{', '.join(candidate.violations())}"
                )
                break
            half_widths = shrunk
            jac = None
            continue

        candidate, candidate_measurement = solve(candidate, "step", stage)

        # Keep the best point seen so far, not just the latest.
        improved = objective.best_of(
            target,
            [(best_geometry, best_measurement),
             (candidate, candidate_measurement)],
        )
        best_geometry, best_measurement, best_residual = improved

        if best_residual.converged:
            stop_reason = "converged"
            break

        # Did the step actually help? If not, the linear model is wrong here and
        # the box is too big, so shrink and re-derive the Jacobian closer in.
        if (objective.residual(target, candidate_measurement).cost
                >= objective.residual(target, current_measurement).cost):
            shrunk = _shrink(half_widths)
            if shrunk is None:
                stop_reason = "box collapsed; residual not decreasing"
                break
            half_widths = shrunk
            jac = None
            continue

        current_geometry, current_measurement = candidate, candidate_measurement

    return SearchResult(
        target=target,
        best_geometry=best_geometry,
        best_measurement=best_measurement,
        best_residual=best_residual,
        converged=best_residual.converged,
        stop_reason=stop_reason,
        n_solves=n_solves,
        stages_used=stages_used,
        trajectory=trajectory,
    )


def _shrink(half_widths: tuple[float, float]) -> tuple[float, float] | None:
    """
    Halve the box, or None once it is no longer resolvable.

    Returning None rather than a floor value makes "the box has collapsed" a
    distinct outcome, so the caller can stop with a clear reason instead of
    looping on steps too small to mean anything.
    """
    da = half_widths[0] * config.BOX_SHRINK
    dratio = half_widths[1] * config.BOX_SHRINK
    if da < config.BOX_MIN_DA_MM or dratio < config.BOX_MIN_DRATIO:
        return None
    return da, dratio
