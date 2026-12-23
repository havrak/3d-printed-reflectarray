"""
De-embedding an oblique-incidence reflection matrix into principal phases.

Three things sit between what CST reports and what the design cares about, and
all three are removed here, in this order:

1.  **Impedance renormalisation.** The Floquet port reports power waves. The
    two modes carry different impedances at oblique incidence, so the
    reflection matrix has to be similarity-transformed to field ratios:

        R = D S D^-1,    D = diag(sqrt(eta0 / cos t), sqrt(eta0 cos t))

    so the off-diagonals scale by 1/cos(theta) and cos(theta) while the
    diagonals are untouched. At 40 degrees that is a 30 percent change in the
    cross terms. Not removable.

2.  **The empty space in front of the cell.** The port does not sit on the
    ground plane; see ``config.port_distance_mm``. The round trip through that
    space contributes ``exp(-2 j k0 d cos(theta))``.

    *This is applied relatively, not absolutely.* The existing dataset was
    built at normal incidence and already contains ``exp(-2 j k0 d)``; it is
    what the designer was trained on. Removing the whole propagation phase
    would move every number in the dataset and make the two incomparable.
    Only the *difference* from the normal-incidence value is removed:

        exp(+2 j k0 d (cos(theta) - 1))

    which is exactly 1 at theta = 0. So the baseline is untouched and an
    oblique point is directly comparable with the normal-incidence data.

3.  **The basis.** CST excites in the plane-of-incidence frame (t, m), which
    is not the cell's eigenbasis. The cell is mirror-symmetric about its
    diagonals, so the eigenbasis is the diagonal at 45 degrees, and the
    rotation that carries (t, m) onto it is

        alpha = 45 + phi

    -- a single congruence, no search. See ``rotate_to_diagonal`` for why the
    angle depends on the azimuth at all.

What is *not* done here is the eigenbasis search that ``data-processor``
performs. That search exists because at normal incidence the port's x/y basis
is an arbitrary frame with no relation to the geometry, so the angle has to be
recovered from the data. At oblique incidence the frame is fixed by the plane
of incidence and the geometry by the pillar, so the angle is known and the
recovered angle becomes a diagnostic instead of an unknown.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import config


# --------------------------------------------------------------------------- #
# 1. Impedance renormalisation
# --------------------------------------------------------------------------- #

def to_field_basis(s_tt: complex, s_mm: complex, s_tm: complex, s_mt: complex,
                   theta_deg: float) -> np.ndarray:
    """
    Convert power-wave S-parameters to field reflection ratios.

    ``R = D S D^-1`` with ``D = diag(sqrt(eta0/cos t), sqrt(eta0 cos t))``.
    The absolute impedance cancels, so only the ratio of the two diagonal
    entries survives, which is ``1/cos(theta)`` for the tm entry and
    ``cos(theta)`` for the mt entry.

    At normal incidence the two impedances are equal and this is the identity,
    which is why the existing dataset never needed it.
    """
    cos_t = np.cos(np.deg2rad(theta_deg))
    if cos_t <= 0.0:
        raise ValueError(f"theta={theta_deg} deg is not a valid incidence angle")

    return np.array(
        [
            [complex(s_tt), complex(s_tm) / cos_t],
            [complex(s_mt) * cos_t, complex(s_mm)],
        ],
        dtype=complex,
    )


# --------------------------------------------------------------------------- #
# 2. The propagation phase
# --------------------------------------------------------------------------- # LGTM

def deembed_phase(theta_deg: float, d_mm: float, f_ghz: float | None = None,
                  mode: str = "relative") -> complex:
    """
    Phase factor that removes the empty space between the port and the cell.

    ``mode = "relative"`` (the default, and the one the pipeline uses) removes
    only the change from normal incidence, so theta = 0 gives exactly 1. The
    dataset was built at theta = 0 and carries the full propagation phase; this
    keeps oblique results on the same reference.

    ``mode = "absolute"`` removes the whole ``exp(-2 j k0 d cos(theta))``,
    which puts the reflection coefficient on the ground plane. Useful for
    checking a single cell against an analytic model, useless for comparing
    against the dataset.

    The two-way path is why the exponent carries a 2: the wave goes down to the
    surface and back up.
    """
    if f_ghz is None:
        f_ghz = config.F0_GHZ

    k0_per_mm = 2.0 * np.pi * (f_ghz / 300.0)
    cos_t = np.cos(np.deg2rad(theta_deg))

    if mode == "relative":
        return complex(np.exp(1j * 2.0 * k0_per_mm * d_mm * (cos_t - 1.0)))
    if mode == "absolute":
        return complex(np.exp(1j * 2.0 * k0_per_mm * d_mm * cos_t))
    raise ValueError(f"unknown mode {mode!r}")


# --------------------------------------------------------------------------- #
# 3. The congruence
# --------------------------------------------------------------------------- #

def rotate_to_diagonal(s_tm: np.ndarray, phi_deg: float) -> tuple[complex, complex]:
    """
    Rotate the (t, m) reflection matrix onto the cell's eigenbasis.

    CST's frame is the plane of incidence: ``t_hat = (-sin phi, cos phi)`` is
    the TE direction and ``m_hat = (cos phi, sin phi)`` the TM direction. The
    eigenbasis is the ellipse's major and minor axis, at 45 and 135 degrees in
    the global frame. Measured from ``t_hat``, the major axis is at

        alpha = 45 + phi

    degrees: at phi = 0 the frame is (y, x) and 45 degrees from it is the
    global diagonal, while at phi = 45 the frame's m axis *is* the diagonal
    and the angle closes to 90. That azimuth dependence is the whole reason
    this module exists -- at normal incidence the frame is arbitrary and the
    angle had to be searched for, but here it is known.

    Returns the reflection along the major axis (``r_u``) and along the minor
    axis (``r_v``). The congruence is applied to a 2x2 matrix, so the
    off-diagonals enter only as the sum ``s_tm + s_mt``.
    """
    alpha = np.deg2rad(45.0 + phi_deg)
    c, s = np.cos(alpha), np.sin(alpha)


    r_u = c * c * s_tm[0, 0] + c * s * (s_tm[0, 1] + s_tm[1, 0]) + s * s * s_tm[1, 1]
    r_v = s * s * s_tm[0, 0] - c * s * (s_tm[0, 1] + s_tm[1, 0]) + c * c * s_tm[1, 1]
    return complex(r_u), complex(r_v)


def residual_at(s_tm: np.ndarray, alpha_deg: float) -> float:
    """Off-diagonal magnitude left after rotating by a given angle."""
    alpha = np.deg2rad(alpha_deg)
    c, s = np.cos(alpha), np.sin(alpha)
    r = np.array([[c, s], [-s, c]])
    rp = r @ s_tm @ r.T
    return float(abs(rp[0, 1]) + abs(rp[1, 0]))


def recover_angle(s_tm: np.ndarray, step_deg: float = 0.5) -> float:
    """
    Angle in [0, 90) that diagonalises the matrix, found by search.

    *Diagnostic only.* The pipeline uses the geometric angle ``45 + phi``; this
    is what the data itself says, and the two must agree. They disagree in
    exactly one situation that matters: if the two Floquet modes are ordered
    the other way round from what ``config.PORT1_IS_TE`` claims, the recovered
    angle lands at ``45 - phi`` instead of ``45 + phi``. At phi = 0 the two
    coincide, so the check is only meaningful away from normal incidence.

    A near-circular pillar has no preferred axis, the residual is flat in the
    angle and the argmin is floating-point noise; ignore it there.
    """
    best_angle = 0.0
    best_residual = np.inf
    for angle in np.arange(0.0, 90.0, step_deg):
        value = residual_at(s_tm, float(angle))
        if value < best_residual:
            best_residual = value
            best_angle = float(angle)
    return best_angle


# --------------------------------------------------------------------------- #
# The result
# --------------------------------------------------------------------------- #

@dataclass
class AoIResult:
    """Everything measured at one (phi, theta) point."""

    phi_deg: float
    theta_deg: float
    d_mm: float

    r_u: complex            # reflection along the major axis, de-embedded
    r_v: complex            # reflection along the minor axis, de-embedded

    residual_linear: float      # |off-diagonal| sum at the geometric angle
    residual_relative: float    # the same, normalised by the diagonal magnitude
    recovered_angle_deg: float  # angle the data prefers, diagnostic

    @property
    def phi_major_deg(self) -> float:
        """Reflection phase along the major axis, degrees."""
        return float(np.angle(self.r_u, deg=True))

    @property
    def phi_minor_deg(self) -> float:
        return float(np.angle(self.r_v, deg=True))

    @property
    def delta_phi_deg(self) -> float:
        """Minor-minus-major phase, wrapped to [0, 360)."""
        return float(np.mod(self.phi_minor_deg - self.phi_major_deg, 360.0))

    @property
    def mag_major(self) -> float:
        return float(abs(self.r_u))

    @property
    def mag_minor(self) -> float:
        return float(abs(self.r_v))

    @property
    def axial_ratio(self) -> float:
        """
        Magnitude ratio of the two principal reflections, >= 1.

        Taken as max/min so that it does not depend on which axis is called
        major -- it is a measure of how much the cell splits the two
        polarisations, and that is symmetric in the pair.
        """
        big, small = max(self.mag_major, self.mag_minor), min(self.mag_major, self.mag_minor)
        return float(big / small) if small > 0.0 else float("inf")

    @property
    def angle_offset_deg(self) -> float:
        """
        Distance between the geometric angle and the one the data prefers.

        Wrapped to [-45, 45) because a rotation by alpha and by alpha + 90 name
        the same pair of axes with the two principal coefficients exchanged.
        Should be near zero; anything else means either the mode ordering in
        ``config.PORT1_IS_TE`` is wrong or the solve is bad.
        """
        delta = (self.recovered_angle_deg - (45.0 + self.phi_deg)) % 90.0
        return float(min(delta, 90.0 - delta))


# --------------------------------------------------------------------------- #
# The entry point
# --------------------------------------------------------------------------- #

def analyse(s_tt: complex, s_mm: complex, s_tm: complex, s_mt: complex,
            phi_deg: float, theta_deg: float, d_mm: float,
            f_ghz: float | None = None, phase_mode: str = "relative") -> AoIResult:
    """
    Reduce one frequency sample at one incidence angle to a result.

    The four inputs are the raw Floquet-port terms at the design frequency, in
    the (t, m) order: ``s_tt`` is the TE-to-TE term, ``s_mm`` the TM-to-TM
    term, and the two cross terms are TE-to-TM and TM-to-TE. With
    ``config.PORT1_IS_TE`` set, that is S11, S22, S12 and S21 respectively.

    Order of operations is fixed and matters: renormalise, then remove the
    propagation phase, then rotate. The rotation must come last because the
    renormalisation is not a scalar and does not commute with it.
    """
    s_tm = to_field_basis(s_tt, s_mm, s_tm, s_mt, theta_deg)
    s_tm = s_tm * deembed_phase(theta_deg, d_mm, f_ghz, mode=phase_mode)

    r_u, r_v = rotate_to_diagonal(s_tm, phi_deg)

    residual = residual_at(s_tm, 45.0 + phi_deg)
    diag_mag = abs(r_u) + abs(r_v)
    relative = residual / diag_mag if diag_mag > 0.0 else float("inf")

    return AoIResult(
        phi_deg=float(phi_deg),
        theta_deg=float(theta_deg),
        d_mm=float(d_mm),
        r_u=r_u,
        r_v=r_v,
        residual_linear=float(residual),
        residual_relative=float(relative),
        recovered_angle_deg=recover_angle(s_tm), #INFO slightly different approach than how this is handled in rotation.py
    )


def analyse_matrix(s_mat: np.ndarray, phi_deg: float, theta_deg: float,
                   d_mm: float, f_ghz: float | None = None,
                   phase_mode: str = "relative") -> AoIResult:
    """
    Same, from a 2x2 array indexed by CST's port order.

    ``s_mat[i, j]`` is the response at port ``i`` due to port ``j``, which is
    what ``sweeprunner.capture_s_matrix`` returns once the frequency axis has
    been sliced away. ``config.PORT1_IS_TE`` decides whether port 1 is the TE
    or the TM mode; everything above this line is written in terms of t and m.
    """
    s11, s12 = s_mat[0, 0], s_mat[0, 1]
    s21, s22 = s_mat[1, 0], s_mat[1, 1]

    if config.PORT1_IS_TE:
        s_tt, s_tm, s_mt, s_mm = s11, s12, s21, s22
    else:
        s_tt, s_tm, s_mt, s_mm = s22, s21, s12, s11

    return analyse(
        s_tt, s_mm, s_tm, s_mt,
        phi_deg=phi_deg, theta_deg=theta_deg, d_mm=d_mm,
        f_ghz=f_ghz, phase_mode=phase_mode,
    )


# --------------------------------------------------------------------------- #
# Frequency selection
# --------------------------------------------------------------------------- #

def sample_index(freq_ghz: np.ndarray, f0_ghz: float | None = None) -> int:
    """
    Index of the frequency sample nearest the design frequency.

    The solver returns a band whether or not one is wanted, and the design is
    a single-frequency one, so everything here is evaluated at f0. Refusing a
    sample that is not exactly f0 would be brittle; a window plus a printed
    note is what ``cst-optimizer`` does and it catches the real failure, which
    is the design frequency having moved.
    """
    if f0_ghz is None:
        f0_ghz = config.F0_GHZ

    freq = np.asarray(freq_ghz, dtype=float)
    if freq.size == 0:
        raise ValueError("empty frequency axis")

    idx = int(np.argmin(np.abs(freq - f0_ghz)))
    offset = abs(freq[idx] - f0_ghz)

    if offset > config.F0_SAMPLE_WINDOW_GHZ:
        raise ValueError(
            f"no sample within {config.F0_SAMPLE_WINDOW_GHZ} GHz of "
            f"f0={f0_ghz} GHz; nearest is {freq[idx]:.6g} GHz "
            f"({offset:.3g} GHz away) across {freq.size} samples "
            f"[{freq.min():.6g}, {freq.max():.6g}] GHz"
        )

    if config.REQUIRE_EXACT_SAMPLE and offset > 0.0:
        print(
            f"  note: nearest sample {freq[idx]:.6g} GHz is "
            f"{offset * 1e3:.3f} MHz from f0={f0_ghz} GHz"
        )

    return idx
