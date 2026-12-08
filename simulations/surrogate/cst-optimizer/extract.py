"""
Turn raw reflection coefficients into the two numbers the search optimises.

Two jobs live here, and they are deliberately separate from the solver:

1.  Pick the frequency sample. The sweep is read at the design frequency only.
    Nothing in this stage wants the band, so a sample far from f0 is a bug, not
    an interpolation problem, and the code says so.

2.  Rotate into the principal basis. CST excites the cell along global x and y.
    The cell is mirror-symmetric about its diagonals, so its principal axes sit
    at 45 and 135 degrees and the x/y reflection matrix is *not* diagonal: an
    x-polarised wave couples into y. The phase delay of the major axis and the
    delta between the axes only exist after the congruence transform.

The transform itself is not reimplemented. ``data-processor/rotation.py`` is the
single definition used by the dataset build, so a geometry solved here and the
same geometry in ``dataset.npz`` are reduced by identical arithmetic. That is
what makes the extraction gate meaningful.
"""

from __future__ import annotations

from typing import Protocol

import numpy as np

import config
import objective

rotation = config.processor_rotation


# --------------------------------------------------------------------------- #
# Type of the rotation result
# --------------------------------------------------------------------------- #
#
# ``rotation`` is not an importable module: ``data-processor`` has a hyphen in
# its name, so ``config`` loads ``rotation.py`` from an explicit path and binds
# the resulting module object to a variable. A type checker cannot follow that,
# so ``rotation.PrincipalBasis`` is not a valid type expression to it even
# though it resolves fine at runtime.
#
# Rather than silence the checker, the shape is stated here as a Protocol. It
# is structural, so the real ``PrincipalBasis`` satisfies it without any
# import, and it is checked: if the dataclass in ``data-processor/rotation.py``
# loses a field or a property, the uses in ``measure`` below stop type-checking.
# Keep in sync with ``data-processor/rotation.py``.

class PrincipalBasis(Protocol):
    """Structural mirror of ``data-processor/rotation.PrincipalBasis``."""

    theta_star_deg: float      # angle of minimum off-diagonal energy
    r_major: complex           # reflection along the major axis
    r_minor: complex           # reflection along the minor axis
    residual_linear: float     # |off-diagonal| sum after rotation
    residual_relative: float   # residual normalised by the diagonal magnitude

    @property
    def phi_major_deg(self) -> float: ...

    @property
    def phi_minor_deg(self) -> float: ...

    @property
    def delta_phi_deg(self) -> float: ...

    @property
    def mag_major(self) -> float: ...

    @property
    def mag_minor(self) -> float: ...


# --------------------------------------------------------------------------- #
# Frequency sample
# --------------------------------------------------------------------------- #

def sample_index(freq_ghz: np.ndarray, f0_ghz: float = config.F0_GHZ) -> int:
    """
    Index of the frequency sample nearest ``f0_ghz``.

    No interpolation. The sweep is dense around f0, so the nearest sample is f0
    to within the sweep resolution, and interpolating between two complex
    reflection coefficients would invent a resonance that is not there.

    Raises when the nearest sample is further than ``F0_SAMPLE_WINDOW_GHZ``
    from f0 -- that means the sweep does not cover the design frequency and the
    run is meaningless rather than merely imprecise.
    """
    freq = np.asarray(freq_ghz, dtype=float).ravel()
    if freq.size == 0:
        raise ValueError("frequency axis is empty")

    idx = int(np.argmin(np.abs(freq - f0_ghz)))
    offset = float(abs(freq[idx] - f0_ghz))

    if offset > config.F0_SAMPLE_WINDOW_GHZ:
        raise ValueError(
            f"no sample within {config.F0_SAMPLE_WINDOW_GHZ} GHz of f0="
            f"{f0_ghz} GHz; nearest is {freq[idx]:.6g} GHz "
            f"({offset:.3g} GHz away) across {freq.size} samples "
            f"[{freq.min():.6g}, {freq.max():.6g}] GHz"
        )

    if config.REQUIRE_EXACT_SAMPLE and offset > 0.0:
        # Not fatal: the sweep resolution is a property of the project, and a
        # 1 MHz offset at 30 GHz is harmless. But it is worth seeing in the log
        # because a large one means the design frequency moved.
        print(
            f"  note: nearest sample {freq[idx]:.6g} GHz is {offset * 1e3:.3f} MHz "
            f"from f0={f0_ghz} GHz"
        )

    return idx


# --------------------------------------------------------------------------- #
# Rotation
# --------------------------------------------------------------------------- #

def rotate(
    sxx: complex, syy: complex, sxy: complex, syx: complex
) -> PrincipalBasis:
    """
    Diagonalise the reflection matrix at a single frequency.

    Port convention is the dataset's: CST port Zmax mode 1 is global x and
    carries TE00, mode 2 is global y and carries TM00, so ``sxx`` is S11,
    ``syy`` is S22, ``sxy`` is S12 and ``syx`` is S21.

    Handedness: the phase convention is ``np.angle`` on the complex coefficient,
    unmodified. The VBA export macro writes the same quantity without negation,
    and ``data-processor`` reads it back the same way, so the sign is consistent
    end to end. Negating anywhere would silently conjugate the phase and turn a
    working design into its mirror image.
    """
    return rotation.rotate_to_principal(
        complex(sxx),
        complex(syy),
        complex(sxy),
        complex(syx),
        step_deg=config.THETA_SCAN_STEP_DEG,
    )


def check_eigenbasis(basis: PrincipalBasis, ratio: float) -> list[str]:
    """
    Reject a solve whose principal axes are not where the geometry says they are.

    The cell is mirror-symmetric about its diagonals only if the pillar really is
    a 45-degree ellipse. If the mesher resolved the curved surface badly, or the
    pillar clipped the cell wall, the recovered theta* drifts away from
    ``ELLIPSE_ROTATION_DEG`` and the diagonal residual grows. Either way the two
    principal phases are contaminated and the search would be chasing noise.

    A near-circular pillar is exempt: with no anisotropy there is no preferred
    axis, so theta* is decided by floating-point noise and comparing it to 45
    degrees is meaningless. Same exemption, and same tolerance, as the dataset
    build.
    """
    problems: list[str] = []

    if abs(ratio - 1.0) > config.CIRCULAR_TOL:
        # Compare modulo 90 degrees: theta* and theta* + 90 name the same pair
        # of axes, only swapping which one is called major.
        delta = (basis.theta_star_deg - config.ELLIPSE_ROTATION_DEG) % 90.0
        delta = min(delta, 90.0 - delta)
        if delta > config.THETA_STAR_TOL_DEG:
            problems.append(
                f"theta*={basis.theta_star_deg:.2f} deg is {delta:.2f} deg from "
                f"the expected {config.ELLIPSE_ROTATION_DEG:.0f} deg "
                f"(tol {config.THETA_STAR_TOL_DEG:.0f})"
            )

    if not (basis.residual_linear <= config.RESIDUAL_MAX_LINEAR):
        problems.append(
            f"eigenbasis residual {basis.residual_linear:.4f} exceeds "
            f"RESIDUAL_MAX_LINEAR={config.RESIDUAL_MAX_LINEAR}"
        )

    return problems


# --------------------------------------------------------------------------- #
# The public entry point
# --------------------------------------------------------------------------- #

def measure(
    sxx: complex,
    syy: complex,
    sxy: complex,
    syx: complex,
    ratio: float,
    strict: bool = True,
) -> tuple[objective.Measurement, list[str]]:
    """
    Reduce one frequency sample to a ``Measurement``.

    Returns the measurement and a list of problems. With ``strict`` the caller
    is expected to treat a non-empty list as a rejected run; returning it rather
    than raising lets the search record *why* a point was dropped instead of
    losing the solve.
    """
    basis = rotate(sxx, syy, sxy, syx)
    problems = check_eigenbasis(basis, ratio)

    measurement = objective.Measurement(
        phi_deg=basis.phi_major_deg,
        dphi_deg=basis.delta_phi_deg,
        mag_major=basis.mag_major,
        mag_minor=basis.mag_minor,
        theta_star_deg=(float("nan")
                        if abs(ratio - 1.0) <= config.CIRCULAR_TOL
                        else basis.theta_star_deg),
        residual_linear=basis.residual_linear,
    )

    if strict and problems:
        raise ValueError("; ".join(problems))

    return measurement, problems


def measure_from_arrays(
    freq_ghz: np.ndarray,
    sxx: np.ndarray,
    syy: np.ndarray,
    sxy: np.ndarray,
    syx: np.ndarray,
    ratio: float,
    strict: bool = True,
) -> objective.Measurement:
    """
    Convenience wrapper for a full sweep: pick f0, then reduce it.

    The band is accepted and immediately discarded. It is here because the
    solver returns a sweep whether or not the caller wants one, and slicing at
    the call site would be the same three lines repeated everywhere.
    """
    idx = sample_index(freq_ghz)
    measurement, _ = measure(
        sxx[idx], syy[idx], sxy[idx], syx[idx], ratio=ratio, strict=strict
    )
    return measurement


# --------------------------------------------------------------------------- #
# Extraction gate (gate A)
# --------------------------------------------------------------------------- #

def compare_to_reference(
    measured: objective.Measurement,
    ref_phi_deg: float,
    ref_dphi_deg: float,
    tol_deg: float,
) -> list[str]:
    """
    Compare an extracted pair against a stored dataset row.

    The stored phase delay is a wrapped angle, so the comparison is circular;
    the delta is stored in [0, 360) and is compared the same way for symmetry.

    This is gate A: it proves the whole chain -- port assignment, frequency
    sample, rotation handedness -- reproduces numbers the dataset already
    agrees with. If it fails, every refined geometry afterwards is garbage, so
    it runs before the first search.
    """
    problems: list[str] = []

    d_phi = objective.wrap180(measured.phi_deg - ref_phi_deg)
    if abs(d_phi) > tol_deg:
        problems.append(
            f"phase delay {measured.phi_deg:.3f} deg vs reference "
            f"{ref_phi_deg:.3f} deg (off by {d_phi:+.3f} deg, tol {tol_deg})"
        )

    d_dphi = objective.wrap180(measured.dphi_deg - ref_dphi_deg)
    if abs(d_dphi) > tol_deg:
        problems.append(
            f"phase delta {measured.dphi_deg:.3f} deg vs reference "
            f"{ref_dphi_deg:.3f} deg (off by {d_dphi:+.3f} deg, tol {tol_deg})"
        )

    return problems
