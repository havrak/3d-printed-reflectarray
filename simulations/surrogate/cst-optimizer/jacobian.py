"""
The 2x2 map from geometry displacement to phase displacement.

What this is for
----------------
The search runs over ``(a, ratio)`` -- ``b`` is a dependent expression ``a/ratio``
in the CST model, so it cannot be an independent variable. The two things being
targeted are the phase delay of the major axis and the phase delta between the
axes. So at every accepted point the search needs the derivative of that 2-vector
with respect to that 2-vector, and needs it as a matrix that can be inverted.

Three jobs, and the module is organised around them:

*   **Estimate the Jacobian** from finite differences of already-solved points.
    No extra solves: every point the search visits is already a finite difference
    against the previous one.
*   **Size the search box** from that Jacobian. This is the sensitivity-driven
    part. A steep cell gets a narrow box, a flat cell a wide one, and the
    criterion is expressed in tolerance units so the two axes -- which have
    different physical dimensions -- are commensurate.
*   **Convert between ``(a, ratio)`` and ``(a, b)``.** Reporting and the printer
    tolerance model live in ``(a, b)`` because the printed pillar has two
    semi-axes; the search lives in ``(a, ratio)``. The conversion is exact and
    lives here so no other module invents its own version of it.

Units
-----
Everything entering this module is in degrees for phase and millimetres or
dimensionless for geometry. The Jacobian rows are therefore degrees per mm and
degrees per unit ratio, which have different units and must never be compared
directly -- that is precisely why the tolerance normalisation exists.
"""

from __future__ import annotations

import numpy as np

import config
import objective


# --------------------------------------------------------------------------- #
# Geometry <-> displacement basis
# --------------------------------------------------------------------------- #

def delta_to_ab(
    a_mm: float, ratio: float, da_mm: float, dratio: float
) -> tuple[float, float]:
    """
    Convert a step in ``(a, ratio)`` to the equivalent step in ``(a, b)``.

    With ``b = a / ratio``,

        db = da / ratio  -  a / ratio^2 * dratio

    which is the first-order form and is exact to the order at which a finite
    difference is meaningful. The ``db`` term is why a ratio step at large ``a``
    moves the minor axis much more than the same ratio step at small ``a``: the
    minor axis is the sensitive one, and this is the arithmetic that shows it.
    """
    db_mm = da_mm / ratio - a_mm / (ratio * ratio) * dratio
    return da_mm, db_mm


def delta_to_ratio(
    a_mm: float, ratio: float, da_mm: float, db_mm: float
) -> tuple[float, float]:
    """
    Inverse of :func:`delta_to_ab`.

    Solves the 2x2 system directly rather than inverting the formula, so a
    degenerate request (``da = 0`` and a pure ``db``) still returns a sensible
    ratio step instead of dividing by something near zero.
    """
    # db = da/ratio - a/ratio^2 * dratio  =>  dratio = (da/ratio - db) * ratio^2 / a
    if a_mm <= 0.0:
        raise ValueError(f"a_mm must be positive, got {a_mm}")
    dratio = (da_mm / ratio - db_mm) * (ratio * ratio) / a_mm
    return da_mm, dratio


# --------------------------------------------------------------------------- #
# Jacobian
# --------------------------------------------------------------------------- #

def estimate(
    points: list[tuple[objective.Geometry, objective.Measurement]],
    reference: objective.Geometry,
    reference_measurement: objective.Measurement,
) -> np.ndarray:
    """
    Least-squares Jacobian of ``(dphi, phi)`` with respect to ``(a, ratio)``.

    ``points`` are solved geometries with their measurements; the expansion is
    around ``reference`` with its own measurement supplied separately. Every
    point contributes one row per output component, so two non-collinear points
    are enough to determine the matrix and more than two over-determine it and
    are averaged.

    The rows are ordered ``[dphi, phi]`` to match ``objective.Residual.vector``
    and the columns are ordered ``[a, ratio]``. That ordering is the contract
    with :mod:`search` and :mod:`refine`; it is asserted in the tests.

    Returns a 2x2 array. Raises when the points are collinear in geometry space,
    because then the Jacobian is rank-deficient and no amount of least squares
    will fix it -- the caller must solve another point.
    """
    if len(points) < 2:
        raise ValueError(f"need at least 2 points to estimate a Jacobian, got {len(points)}")

    # Displacements, in the (a, ratio) basis the search moves in.
    d_geom = np.array(
        [[g.a_mm - reference.a_mm, g.ratio - reference.ratio] for g, _ in points],
        dtype=float,
    )
    # Phase displacements, in the residual's order: delta first, then delay.
    d_phase = np.array(
        [[objective.wrap180(m.dphi_deg - reference_measurement.dphi_deg),
          objective.wrap180(m.phi_deg - reference_measurement.phi_deg)]
         for _, m in points],
        dtype=float,
    )

    if np.linalg.matrix_rank(d_geom) < 2:
        raise ValueError(
            "geometry samples are collinear; solve a point that is not a "
            "multiple of the existing step direction"
        )

    # Solve d_phase = d_geom @ J^T in the least-squares sense.
    jac_t, *_ = np.linalg.lstsq(d_geom, d_phase, rcond=None)
    return jac_t.T


def normalised(jacobian: np.ndarray) -> np.ndarray:
    """
    Divide each row by its tolerance, so the matrix acts on tolerance units.

    Row 0 is the delta residual against ``DPHI_TOL_DEG``, row 1 the delay
    residual against ``PHI_TOL_DEG``. Afterwards a unit input to the matrix
    moves the objective by one acceptance limit, which makes a column norm a
    meaningful "how sensitive is this axis" number even though its two entries
    have different physical units.
    """
    scale = np.array([config.DPHI_TOL_DEG, config.PHI_TOL_DEG], dtype=float)
    return np.asarray(jacobian, dtype=float) / scale[:, None]


# --------------------------------------------------------------------------- #
# Box sizing -- the sensitivity-driven part
# --------------------------------------------------------------------------- #

def box_half_widths(jacobian: np.ndarray) -> tuple[float, float]:
    """
    Half-widths of the initial search box in ``(a, ratio)``.

    The rule: the box edge is where the linear model predicts a phase movement
    of ``BOX_BUDGET_TOL`` acceptance limits. In tolerance units the movement for
    a unit step along axis ``j`` is ``||J_norm[:, j]||``, so the half-width that
    spends the budget is ``BOX_BUDGET_TOL / ||J_norm[:, j]||``.

    A sensitive axis (large column norm) therefore gets a small half-width and a
    flat axis a large one, which is the behaviour asked for. Each result is then
    clamped into ``[BOX_MIN, BOX_MAX]``: the lower clamp because the search must
    be able to express a correction at all, the upper clamp because past that
    point the linearisation is no longer what is being trusted -- the surrogate's
    own error is, and beyond a certain distance the right move is to reject the
    seed rather than hunt around it.

    Only a single RMS value for each of delay and delta is available, not a
    dense error surface, so the budget is deliberately a single global constant
    rather than something evaluated per geometry.
    """
    jn = normalised(jacobian)
    norms = np.linalg.norm(jn, axis=0)          # one norm per geometry axis

    half = np.empty(2, dtype=float)
    for axis, (lo, hi) in enumerate(
        ((config.BOX_MIN_DA_MM, config.BOX_MAX_DA_MM),
         (config.BOX_MIN_DRATIO, config.BOX_MAX_DRATIO))
    ):
        n = norms[axis]
        if not np.isfinite(n) or n <= 0.0:
            # A flat axis: no information, so take the widest box the budget
            # allows rather than a division by zero.
            half[axis] = hi
            continue
        half[axis] = float(np.clip(config.BOX_BUDGET_TOL / n, lo, hi))

    return float(half[0]), float(half[1])


# --------------------------------------------------------------------------- #
# Newton step
# --------------------------------------------------------------------------- #

def newton_step(jacobian: np.ndarray, residual: np.ndarray) -> np.ndarray:
    """
    Geometry step that zeroes the residual under the linear model.

    Solves ``J dx = -r``. The Jacobian is 2x2, so the exact solve is cheap; it is
    only abandoned when the matrix is near-singular, which happens when the two
    geometry axes push the phase delay and the phase delta in nearly the same
    direction. There the exact step is enormous and physically meaningless, so a
    Tikhonov-damped least-squares step is taken instead: shorter, in the
    direction the data actually supports, and left for the next stage to
    improve.

    ``residual`` is in the order of ``objective.Residual.vector``: delta first,
    then delay.
    """
    j = np.asarray(jacobian, dtype=float)
    r = np.asarray(residual, dtype=float)

    cond = np.linalg.cond(j)
    if not np.isfinite(cond) or cond > config.JACOBIAN_MAX_COND:
        jtj = j.T @ j
        damp = config.NEWTON_DAMPING * max(np.trace(jtj), 1.0)
        step = -np.linalg.solve(jtj + damp * np.eye(2), j.T @ r)
    else:
        step = -np.linalg.solve(j, r)

    return step


def clamp_step(
    step: np.ndarray, half_widths: tuple[float, float]
) -> np.ndarray:
    """
    Keep a Newton step inside the box the Jacobian is trusted over.

    A step that leaves the box is a step whose linear prediction is not believed,
    so it is scaled back along its own direction rather than clipped per axis.
    Scaling preserves the ratio between the two components, which is the part the
    Jacobian actually determined; clipping each axis separately would change the
    direction of the move and lose that information.
    """
    step = np.asarray(step, dtype=float)
    hw = np.asarray(half_widths, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.abs(step) / hw
    worst = float(np.max(ratio)) if ratio.size else 0.0
    if worst > 1.0:
        step = step / worst
    return step
