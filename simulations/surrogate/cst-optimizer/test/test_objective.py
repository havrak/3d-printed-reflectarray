"""
Tests for the refinement objective.

No CST licence, no files, no surrogate: everything here is arithmetic on two
angles, which is exactly why this module exists separately from the solver.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config                                     # noqa: E402
import objective                                  # noqa: E402


# --------------------------------------------------------------------------- #
# wrap180
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize(
    "value, expected",
    [
        (0.0, 0.0),
        (90.0, 90.0),
        (180.0, 180.0),
        (-180.0, 180.0),
        (190.0, -170.0),
        (-190.0, 170.0),
        (359.0, -1.0),
        (360.0, 0.0),
        (540.0, 180.0),
    ],
)
def test_wrap180(value, expected):
    assert objective.wrap180(value) == pytest.approx(expected)


# --------------------------------------------------------------------------- #
# Geometry
# --------------------------------------------------------------------------- #

def test_b_is_derived_from_a_and_ratio():
    """b must follow a/ratio, the same relation the CST model uses."""
    geo = objective.Geometry(a_mm=2.0, ratio=4.0, h_pillar_mm=5.0)
    assert geo.b_mm == pytest.approx(0.5)


def test_geometry_key_is_rounding_tolerant():
    """Two points that differ below the stored precision are the same point."""
    a = objective.Geometry(a_mm=1.5000001, ratio=2.0000001, h_pillar_mm=5.0)
    b = objective.Geometry(a_mm=1.5000002, ratio=2.0000002, h_pillar_mm=5.0)
    assert a.key == b.key


def test_geometry_key_distinguishes_real_differences():
    a = objective.Geometry(a_mm=1.50, ratio=2.0, h_pillar_mm=5.0)
    b = objective.Geometry(a_mm=1.51, ratio=2.0, h_pillar_mm=5.0)
    assert a.key != b.key


def test_geometry_round_trip():
    geo = objective.Geometry(a_mm=1.83, ratio=2.7, h_pillar_mm=4.6)
    assert objective.Geometry.from_dict(geo.to_dict()) == geo


def test_in_bounds_accepts_a_typical_point():
    geo = objective.Geometry(a_mm=1.8, ratio=2.5, h_pillar_mm=4.6)
    assert geo.in_bounds()
    assert geo.violations() == []


def test_in_bounds_rejects_circular_pillar():
    """ratio -> 1 destroys the anisotropy the design depends on."""
    geo = objective.Geometry(a_mm=1.8, ratio=1.0, h_pillar_mm=4.6)
    assert not geo.in_bounds()
    assert any("RATIO_FLOOR" in v for v in geo.violations())


def test_in_bounds_rejects_unprintable_minor_axis():
    """b = a/ratio can fall below the printer floor even when a and ratio pass."""
    geo = objective.Geometry(a_mm=2.7, ratio=3.3, h_pillar_mm=4.6)
    assert geo.b_mm < config.B_MIN_MM
    assert not geo.in_bounds()
    assert any("B_MIN_MM" in v for v in geo.violations())


# --------------------------------------------------------------------------- #
# Residual
# --------------------------------------------------------------------------- #

def test_residual_is_zero_for_an_exact_hit():
    t = objective.Target(phi_deg=120.0, dphi_deg=90.0, h_pillar_mm=4.6)
    m = objective.Measurement(phi_deg=120.0, dphi_deg=90.0)
    r = objective.residual(t, m)
    assert r.phi_deg == pytest.approx(0.0)
    assert r.dphi_deg == pytest.approx(0.0)
    assert r.cost == pytest.approx(0.0)
    assert r.converged


def test_residual_wraps_phase_across_the_branch_cut():
    """A phase delay that misses by +359 misses by -1, not by +359."""
    t = objective.Target(phi_deg=0.0, dphi_deg=90.0, h_pillar_mm=4.6)
    m = objective.Measurement(phi_deg=359.0, dphi_deg=90.0)
    r = objective.residual(t, m)
    assert r.phi_deg == pytest.approx(-1.0)
    assert r.converged


def test_residual_cost_is_in_tolerance_units():
    """Cost 1 means one component sits exactly at its acceptance limit."""
    t = objective.Target(phi_deg=0.0, dphi_deg=90.0, h_pillar_mm=4.6)
    at_phi_limit = objective.Measurement(phi_deg=config.PHI_TOL_DEG, dphi_deg=90.0)
    assert objective.residual(t, at_phi_limit).cost == pytest.approx(1.0)

    at_dphi_limit = objective.Measurement(phi_deg=0.0, dphi_deg=90.0 + config.DPHI_TOL_DEG)
    assert objective.residual(t, at_dphi_limit).cost == pytest.approx(1.0)


def test_residual_vector_order_matches_jacobian_contract():
    """dphi comes first; jacobian.py builds its columns against this order."""
    t = objective.Target(phi_deg=0.0, dphi_deg=90.0, h_pillar_mm=4.6)
    m = objective.Measurement(phi_deg=2.0, dphi_deg=93.0)
    v = objective.residual(t, m).vector
    assert v[0] == pytest.approx(3.0)     # dphi
    assert v[1] == pytest.approx(2.0)     # phi


def test_converged_requires_both_components():
    t = objective.Target(phi_deg=0.0, dphi_deg=90.0, h_pillar_mm=4.6)
    m = objective.Measurement(phi_deg=0.0, dphi_deg=90.0 + 2 * config.DPHI_TOL_DEG)
    assert not objective.residual(t, m).converged


def test_worst_component_is_the_larger_magnitude():
    t = objective.Target(phi_deg=0.0, dphi_deg=90.0, h_pillar_mm=4.6)
    m = objective.Measurement(phi_deg=-4.0, dphi_deg=91.0)
    assert objective.residual(t, m).worst_component_deg == pytest.approx(4.0)


# --------------------------------------------------------------------------- #
# Measurement
# --------------------------------------------------------------------------- #

def test_eigenbasis_ok_uses_the_dataset_threshold():
    ok = objective.Measurement(phi_deg=0.0, dphi_deg=90.0, residual_linear=0.01)
    bad = objective.Measurement(
        phi_deg=0.0, dphi_deg=90.0, residual_linear=config.RESIDUAL_MAX_LINEAR * 2
    )
    assert ok.eigenbasis_ok
    assert not bad.eigenbasis_ok


def test_eigenbasis_not_ok_when_residual_is_nan():
    m = objective.Measurement(phi_deg=0.0, dphi_deg=90.0)
    assert not m.eigenbasis_ok


def test_measurement_round_trip():
    m = objective.Measurement(
        phi_deg=12.5, dphi_deg=88.0, mag_major=0.97, mag_minor=0.93,
        theta_star_deg=45.0, residual_linear=0.004,
    )
    assert objective.Measurement.from_dict(m.to_dict()) == m


# --------------------------------------------------------------------------- #
# Target
# --------------------------------------------------------------------------- #

def test_target_geometry_fills_in_the_fixed_context():
    t = objective.Target(
        phi_deg=100.0, dphi_deg=90.0, h_pillar_mm=4.6, h_base_mm=0.6, eps_r=4.5
    )
    geo = t.geometry(1.9, 2.4)
    assert geo.a_mm == pytest.approx(1.9)
    assert geo.ratio == pytest.approx(2.4)
    assert geo.h_pillar_mm == pytest.approx(4.6)
    assert geo.h_base_mm == pytest.approx(0.6)
    assert geo.eps_r == pytest.approx(4.5)


def test_target_rejects_non_positive_dphi():
    with pytest.raises(ValueError, match="dphi"):
        objective.Target(phi_deg=0.0, dphi_deg=0.0, h_pillar_mm=4.6)


def test_target_rejects_seed_below_ratio_floor():
    with pytest.raises(ValueError, match="RATIO_FLOOR"):
        objective.Target(
            phi_deg=0.0, dphi_deg=90.0, h_pillar_mm=4.6,
            ratio_seed=config.RATIO_FLOOR * 0.5,
        )


def test_target_label_is_stable_without_an_id():
    t = objective.Target(
        phi_deg=100.0, dphi_deg=90.0, h_pillar_mm=4.6, a_seed_mm=1.9, ratio_seed=2.4
    )
    assert t.label == t.label
    assert "phi100.0" in t.label


def test_target_label_prefers_an_explicit_id():
    t = objective.Target(
        phi_deg=100.0, dphi_deg=90.0, h_pillar_mm=4.6,
        a_seed_mm=1.9, ratio_seed=2.4, element_id="row_042",
    )
    assert t.label == "row_042"


def test_target_round_trip():
    t = objective.Target(
        phi_deg=100.0, dphi_deg=90.0, h_pillar_mm=4.6,
        a_seed_mm=1.9, ratio_seed=2.4, element_id="row_042",
    )
    assert objective.Target.from_dict(t.to_dict()) == t


# --------------------------------------------------------------------------- #
# best_of
# --------------------------------------------------------------------------- #

def test_best_of_picks_the_lowest_cost():
    t = objective.Target(phi_deg=0.0, dphi_deg=90.0, h_pillar_mm=4.6)
    poor = (
        objective.Geometry(a_mm=1.80, ratio=2.4, h_pillar_mm=4.6),
        objective.Measurement(phi_deg=8.0, dphi_deg=90.0),
    )
    good = (
        objective.Geometry(a_mm=1.82, ratio=2.4, h_pillar_mm=4.6),
        objective.Measurement(phi_deg=0.3, dphi_deg=90.2),
    )
    geo, _, res = objective.best_of(t, [poor, good])
    assert geo.a_mm == pytest.approx(1.82)
    assert res.cost < 1.0


def test_best_of_breaks_ties_deterministically():
    """Equal cost must not depend on input order, or a rerun reports a new winner."""
    t = objective.Target(phi_deg=0.0, dphi_deg=90.0, h_pillar_mm=4.6)
    m = objective.Measurement(phi_deg=1.0, dphi_deg=90.0)
    g1 = objective.Geometry(a_mm=1.80, ratio=2.4, h_pillar_mm=4.6)
    g2 = objective.Geometry(a_mm=1.90, ratio=2.4, h_pillar_mm=4.6)

    first = objective.best_of(t, [(g1, m), (g2, m)])[0]
    second = objective.best_of(t, [(g2, m), (g1, m)])[0]
    assert first == second


def test_best_of_rejects_an_empty_list():
    t = objective.Target(phi_deg=0.0, dphi_deg=90.0, h_pillar_mm=4.6)
    with pytest.raises(ValueError, match="no candidates"):
        objective.best_of(t, [])
