"""
The refinement objective.

The surrogate designer answers two questions per element: what phase delay
should the major axis present, and what phase delta should sit between the two
principal axes. The refinement asks CST the same two questions and drives the
difference to zero.

Nothing here touches CST or the filesystem. It is pure arithmetic on two
complex reflection coefficients, which makes it the one part of the stage that
can be unit-tested without a licence.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import config


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def wrap180(deg: float) -> float:
    """Map an angle in degrees into (-180, 180]."""
    return (float(deg) + 180.0) % 360.0 - 180.0


# --------------------------------------------------------------------------- #
# What we are aiming at, and what we got
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Target:
    """
    One element to refine.

    The first two fields are the objective. The rest is context: the geometry
    axes the search does *not* move, and the seed the surrogate proposed for the
    two axes it does.

    ``h_pillar_mm`` is carried but never varied -- the height gap between the
    first and second axial resonance is physical, so the designer already picked
    a height and re-searching it would be re-doing the designer's job. It is
    recorded because the CST solve needs it and the report needs to identify the
    row.
    """

    phi_deg: float
    dphi_deg: float

    h_pillar_mm: float
    h_base_mm: float = config.H_BASE_MM
    eps_r: float = config.EPS_R_TARGET

    a_seed_mm: float = float("nan")
    ratio_seed: float = float("nan")

    element_id: str = ""

    def __post_init__(self) -> None:
        if self.dphi_deg <= 0.0:
            raise ValueError(f"dphi target must be positive, got {self.dphi_deg}")
        if self.ratio_seed < config.RATIO_FLOOR:
            raise ValueError(
                f"seed ratio {self.ratio_seed} is below RATIO_FLOOR "
                f"{config.RATIO_FLOOR}; the cell would be near-circular and "
                f"cannot reach a {self.dphi_deg} degree delta"
            )

    @property
    def label(self) -> str:
        """Stable identifier, used as the store key and the report row id."""
        if self.element_id:
            return self.element_id
        return (
            f"phi{self.phi_deg:.1f}_dphi{self.dphi_deg:.1f}"
            f"_h{self.h_pillar_mm:.2f}_eps{self.eps_r:g}"
        )

    def geometry(self, a_mm: float, ratio: float) -> "Geometry":
        """Build a full geometry from the two search axes plus the fixed context."""
        return Geometry(
            a_mm=a_mm,
            ratio=ratio,
            h_pillar_mm=self.h_pillar_mm,
            h_base_mm=self.h_base_mm,
            eps_r=self.eps_r,
        )

    def to_dict(self) -> dict:
        return {
            "element_id": self.element_id,
            "label": self.label,
            "phi_deg": self.phi_deg,
            "dphi_deg": self.dphi_deg,
            "h_pillar_mm": self.h_pillar_mm,
            "h_base_mm": self.h_base_mm,
            "eps_r": self.eps_r,
            "a_seed_mm": self.a_seed_mm,
            "ratio_seed": self.ratio_seed,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Target":
        return cls(
            phi_deg=float(d["phi_deg"]),
            dphi_deg=float(d["dphi_deg"]),
            h_pillar_mm=float(d["h_pillar_mm"]),
            h_base_mm=float(d.get("h_base_mm", config.H_BASE_MM)),
            eps_r=float(d.get("eps_r", config.EPS_R_TARGET)),
            a_seed_mm=float(d.get("a_seed_mm", float("nan"))),
            ratio_seed=float(d.get("ratio_seed", float("nan"))),
            element_id=str(d.get("element_id", "")),
        )


@dataclass(frozen=True)
class Geometry:
    """
    A point in the search space, complete enough to write into CST.

    ``b_mm`` is derived, never stored independently, because the CST model
    derives it too (``b = a / ratio``). Deriving it here from the same relation
    means the two can never disagree.
    """

    a_mm: float
    ratio: float
    h_pillar_mm: float
    h_base_mm: float = config.H_BASE_MM
    eps_r: float = config.EPS_R_TARGET

    @property
    def b_mm(self) -> float:
        return self.a_mm / self.ratio

    @property
    def key(self) -> str:
        """
        Rounding-tolerant identity, so a resumed run recognises a point it has
        already solved instead of paying for the same solve twice.
        """
        return (
            f"a{self.a_mm:.{config.A_DECIMALS}f}"
            f"_r{self.ratio:.{config.RATIO_DECIMALS}f}"
            f"_h{self.h_pillar_mm:.3f}"
            f"_hb{self.h_base_mm:.3f}"
            f"_e{self.eps_r:g}"
        )

    def in_bounds(self) -> bool:
        """True when the point is inside the grid the designer searched."""
        return (
            config.A_MIN_MM <= self.a_mm <= config.A_MAX_MM
            and config.RATIO_FLOOR <= self.ratio <= config.RATIO_MAX
            and self.b_mm >= config.B_MIN_MM
        )

    def violations(self) -> list[str]:
        """Human-readable list of the bounds this point breaks, empty if none."""
        out = []
        if self.a_mm < config.A_MIN_MM:
            out.append(f"a={self.a_mm:.4f} < A_MIN_MM={config.A_MIN_MM}")
        if self.a_mm > config.A_MAX_MM:
            out.append(f"a={self.a_mm:.4f} > A_MAX_MM={config.A_MAX_MM}")
        if self.ratio < config.RATIO_FLOOR:
            out.append(f"ratio={self.ratio:.4f} < RATIO_FLOOR={config.RATIO_FLOOR}")
        if self.ratio > config.RATIO_MAX:
            out.append(f"ratio={self.ratio:.4f} > RATIO_MAX={config.RATIO_MAX}")
        if self.b_mm < config.B_MIN_MM:
            out.append(f"b={self.b_mm:.4f} < B_MIN_MM={config.B_MIN_MM}")
        return out

    def to_dict(self) -> dict:
        return {
            "a_mm": self.a_mm,
            "b_mm": self.b_mm,
            "ratio": self.ratio,
            "h_pillar_mm": self.h_pillar_mm,
            "h_base_mm": self.h_base_mm,
            "eps_r": self.eps_r,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Geometry":
        return cls(
            a_mm=float(d["a_mm"]),
            ratio=float(d["ratio"]),
            h_pillar_mm=float(d["h_pillar_mm"]),
            h_base_mm=float(d.get("h_base_mm", config.H_BASE_MM)),
            eps_r=float(d.get("eps_r", config.EPS_R_TARGET)),
        )


@dataclass(frozen=True)
class Measurement:
    """
    What one CST solve yielded at the design frequency, already rotated into the
    principal basis.

    ``phi_deg`` is the phase delay of the major axis, ``dphi_deg`` the angle
    from major to minor. ``theta_star_deg`` and ``residual_linear`` are carried
    so a run can be rejected on the same eigenbasis terms the dataset build
    used -- a geometry whose principal axes are not where the mirror symmetry
    says they should be has been solved badly, and its phases are not
    trustworthy.
    """

    phi_deg: float
    dphi_deg: float

    mag_major: float = float("nan")
    mag_minor: float = float("nan")
    theta_star_deg: float = float("nan")
    residual_linear: float = float("nan")

    @property
    def eigenbasis_ok(self) -> bool:
        """Whether the rotated reflection operator actually diagonalised."""
        return bool(
            np.isfinite(self.residual_linear)
            and self.residual_linear <= config.RESIDUAL_MAX_LINEAR
        )

    def to_dict(self) -> dict:
        return {
            "phi_deg": self.phi_deg,
            "dphi_deg": self.dphi_deg,
            "mag_major": self.mag_major,
            "mag_minor": self.mag_minor,
            "theta_star_deg": self.theta_star_deg,
            "residual_linear": self.residual_linear,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Measurement":
        return cls(
            phi_deg=float(d["phi_deg"]),
            dphi_deg=float(d["dphi_deg"]),
            mag_major=float(d.get("mag_major", float("nan"))),
            mag_minor=float(d.get("mag_minor", float("nan"))),
            theta_star_deg=float(d.get("theta_star_deg", float("nan"))),
            residual_linear=float(d.get("residual_linear", float("nan"))),
        )


# --------------------------------------------------------------------------- #
# Residual
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Residual:
    """
    Signed error of a measurement against a target.

    Both components are circular: a phase delay that misses by +359 degrees
    misses by -1 degree. ``dphi`` is compared the same way for consistency, even
    though a 90 degree target sits far from the branch cut and the wrap rarely
    matters.

    ``cost`` is the residual expressed in tolerance units, so a value of 1 means
    "exactly at the acceptance limit" for either component independently. That
    makes the scalar comparable across targets with different absolute
    tolerances and lets the least-squares fallback weight the two components
    without inventing a scale.
    """

    dphi_deg: float
    phi_deg: float

    @property
    def cost(self) -> float:
        return float(
            (self.dphi_deg / config.DPHI_TOL_DEG) ** 2
            + (self.phi_deg / config.PHI_TOL_DEG) ** 2
        )

    @property
    def worst_component_deg(self) -> float:
        """Largest residual, useful for logging a single scalar per run."""
        return float(max(abs(self.dphi_deg), abs(self.phi_deg)))

    @property
    def converged(self) -> bool:
        return bool(
            abs(self.dphi_deg) <= config.DPHI_TOL_DEG
            and abs(self.phi_deg) <= config.PHI_TOL_DEG
        )

    @property
    def vector(self) -> np.ndarray:
        """
        Residual as a 2-vector, ordered to match the Jacobian columns
        (dphi first, then phi).

        The ordering is the contract with ``jacobian.py``: J[i, j] is the
        derivative of residual component i with respect to search variable j,
        and both files build the vector through this property so they cannot
        drift apart.
        """
        return np.array([self.dphi_deg, self.phi_deg], dtype=float)

    def to_dict(self) -> dict:
        return {
            "dphi_deg": self.dphi_deg,
            "phi_deg": self.phi_deg,
            "cost": self.cost,
            "worst_component_deg": self.worst_component_deg,
            "converged": self.converged,
        }


def residual(target: Target, measurement: Measurement) -> Residual:
    """
    Signed error of ``measurement`` against ``target``.

    Positive means the simulation came out ahead of the target: too much phase
    delta, or too much phase delay.
    """
    return Residual(
        dphi_deg=wrap180(measurement.dphi_deg - target.dphi_deg),
        phi_deg=wrap180(measurement.phi_deg - target.phi_deg),
    )


def cost(target: Target, measurement: Measurement) -> float:
    """Scalar objective, in tolerance units. Lower is better."""
    return residual(target, measurement).cost


def best_of(
    target: Target, candidates: list[tuple[Geometry, Measurement]]
) -> tuple[Geometry, Measurement, Residual]:
    """
    Pick the candidate that best meets the target.

    Ties are broken by geometry key so the result is deterministic and a rerun
    of the same inputs reports the same winner.
    """
    if not candidates:
        raise ValueError("best_of called with no candidates")

    scored = [(residual(target, m), g, m) for g, m in candidates]
    scored.sort(key=lambda t: (t[0].cost, t[1].key))
    res, geo, meas = scored[0]
    return geo, meas, res
