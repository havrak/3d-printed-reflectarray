"""
Configuration for the angle-of-incidence (AoI) analysis.

The surrogate dataset was built at normal incidence, ``theta = 0``.
A real reflectarray illuminates its cells obliquely: the polar angle
``theta`` is set by the feed position, and the azimuth ``phi`` says which
vertical plane the wave arrives in. This package re-solves one cell over a
grid of ``(phi, theta)`` and reports how the two phases the design depends
on move away from the normal-incidence value.

Everything tunable lives here. No algorithm lives in this module.

Units
-----
Lengths are millimetres, phases are degrees, frequencies are GHz,
permittivity is relative. Identical to the rest of the surrogate pipeline.

The scan angle is a model parameter
-----------------------------------
``ModelHistory.json`` writes

    .PeriodicUseConstantAngles "False"
    .SetPeriodicBoundaryAngles "theta", "phi"

so CST reads the scan angle from the two project parameters ``theta`` and
``phi``. Steering the Floquet port is therefore the same operation as
changing ``a``: one ``session.apply({...})`` followed by a solve. Nothing
here has to talk to the Floquet port dialog directly.

Why the sibling configs are loaded by path
------------------------------------------
``data-processor`` and ``uc-designer`` are directories with a hyphen in the
name, so they are not importable packages, and their modules are flat
siblings all called ``config``. Importing either by name would collide with
this module. Both are loaded under an alias instead, exactly the way
``cst-optimizer/config.py`` does it.
"""

from __future__ import annotations

import importlib.util as _ilu
import sys
from pathlib import Path

# --------------------------------------------------------------------------- #
# Sibling configurations
# --------------------------------------------------------------------------- #

MODULE_DIR = Path(__file__).resolve().parent
SURROGATE_DIR = MODULE_DIR.parent


def load_module(name: str, path: Path):
    """
    Import a module from an explicit path and cache it under ``name``.

    Caching in ``sys.modules`` matters: a module loaded twice would produce a
    second, distinct set of classes, and the sibling modules are read by more
    than one consumer.
    """
    cached = sys.modules.get(name)
    if cached is not None:
        return cached

    spec = _ilu.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {name!r} from {path}")

    module = _ilu.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        # A half-initialised module in sys.modules poisons every later import.
        sys.modules.pop(name, None)
        raise
    return module


processor_config = load_module(
    "processor_config", SURROGATE_DIR / "data-processor" / "config.py"
)
designer_config = load_module(
    "designer_config", SURROGATE_DIR / "uc-designer" / "config.py"
)

# --------------------------------------------------------------------------- #
# Inherited constants
# --------------------------------------------------------------------------- #
#
# Properties of the cell, the dataset and the designer, re-exported rather
# than redefined so that a change upstream propagates here.

F0_GHZ = processor_config.F0_GHZ                    # design frequency
LAMBDA0_MM = processor_config.LAMBDA0_MM            # free-space wavelength at f0
EPS_R_TARGET = designer_config.EPS_R_TARGET         # printed dielectric
P_RATIO = designer_config.P_RATIO                   # cell pitch / lambda0
H_BASE_MM = designer_config.H_BASE_MM               # substrate thickness

# --------------------------------------------------------------------------- #
# CST
# --------------------------------------------------------------------------- #

DEFAULT_PROJECT = Path("simulations/cst/feasibility_study_elip_pillar.cst")

# Names as they appear in Model/Parameters.json. ``b`` is a dependent
# expression (a/ratio) and is never written.
PARAM_A = "a"
PARAM_RATIO = "ratio"
PARAM_H_PILLAR = "H_pillar"
PARAM_H_BASE = "H_base"
PARAM_EPS_R = "epsilon_r"
PARAM_THETA = "theta"
PARAM_PHI = "phi"

# There is deliberately no default geometry. The point of this package is to
# answer "how does *this* cell behave off-normal", and several cells have to be
# measured, so (a, ratio, H_pillar) is a required part of every request rather
# than a value baked into the module. Nothing here may guess a cell.

# "frozen" installs a fixed tetrahedral steps-per-wavelength rule before the
# first solve, so the discretisation depends on the geometry and not on how
# many angles have been solved. "project" leaves whatever the project already
# carries.
#
# The argument for freezing is the same as in cst-optimizer, plus one of its
# own: a scan-angle sweep re-solves the *same* structure, so any mesh that
# adapts per angle makes the angle-to-angle difference partly a mesh artefact
# -- and the angle-to-angle difference is the whole point of this sweep.
MESH_MODE = "frozen"
MESH_STEPS_PER_WAVE = 18

# --------------------------------------------------------------------------- #
# Port geometry: the de-embedding distance
# --------------------------------------------------------------------------- #
#
# The Floquet port does not sit on the ground plane. The Z boundaries are
# "expanded open" with
#
#     .OpenAddSpaceFactor "0.5"
#
# and CST interprets that factor as a fraction of a *half* wavelength, so the
# added space is
#
#     d_space = (factor / 2) * lambda(f_ref) = 0.25 * lambda(f_ref).
#
# ``f_ref`` is the reference frequency of the open boundary, which this
# project sets to the centre of the monitors -- and the monitors sit at f0,
# not at the centre of the solver band. Hence the 30 GHz that shows up in the
# geometry even though the solver runs 27-33 GHz.
#
# The distance from the port to the reflecting surface is therefore
#
#     d = H_base + H_pillar + d_space,
#
# which for H_base = 0.6 mm, H_pillar = 14 mm and lambda0 = 10 mm is
# 0.6 + 14 + 2.5 = 17.1 mm = 1.71 lambda0. At that distance the round-trip
# phase 2 k0 d is about 21.5 rad, so it cannot be ignored.
#
# Verify it against the model with the ``[BBOX:...]`` / ``[BBOX_STRUCTURE:...]``
# pair in ModelCache/Model.mif: BBOX_STRUCTURE top is H_base + H_pillar and the
# difference to the BBOX top is d_space.

OPEN_ADD_SPACE_FACTOR = 0.5
SPACE_FRACTION_OF_LAMBDA = OPEN_ADD_SPACE_FACTOR / 2.0      # 0.25

# The frequency the added space is sized from. It is the monitor frequency,
# not the band centre; freeze the monitor list before extracting a dataset.
SPACE_REFERENCE_FREQ_GHZ = F0_GHZ


def port_distance_mm(
    h_pillar_mm: float,
    h_base_mm: float = H_BASE_MM,
    space_mm: float | None = None,
) -> float:
    """
    Distance from the Floquet port to the ground plane, in millimetres.

    The two-way propagation phase of the empty space between the port and the
    cell is ``exp(-2 j k0 d cos(theta))`` and is removed by ``deembed.py``.
    ``d`` depends on the pillar height, so a sweep over several geometries
    needs one distance per cell, not one for the batch.
    """
    if space_mm is None:
        space_mm = SPACE_FRACTION_OF_LAMBDA * (300.0 / SPACE_REFERENCE_FREQ_GHZ)
    return float(h_base_mm) + float(h_pillar_mm) + float(space_mm)


# --------------------------------------------------------------------------- #
# Floquet port basis
# --------------------------------------------------------------------------- #
#
# CST orders the two Floquet modes as TE then TM with respect to the plane of
# incidence, which at azimuth phi is spanned by
#
#     t_hat = (-sin phi, cos phi)     (TE, perpendicular to that plane)
#     m_hat = ( cos phi, sin phi)     (TM, in that plane)
#
# and at phi = 0 that is t_hat = y_hat, m_hat = x_hat. So
#
#     S11 = S_tt    S12 = S_tm    S21 = S_mt    S22 = S_mm
#
# and at phi = 0 the *first* mode is the global-y one, not the global-x one.
#
# This is the single assumption in the whole package that cannot be checked
# from the outside, so it is written down here rather than buried in an index.
# To verify: solve one cell at (phi, theta) = (0, 45) with the ellipse at 45
# degrees and confirm that slot 0 recovers the major-axis reflection, i.e.
# |r_u| is the larger of the two and the recovered angle of minimum
# off-diagonal energy sits at 45 degrees. If the slots come out swapped, flip
# this flag -- everything downstream is written in terms of t and m.

PORT1_IS_TE = True

# Reference impedance the Floquet coefficients are referred to. CST writes
# "R 50.0" into the touchstone header, but the coefficients themselves are
# free-space. Never renormalise to 50 ohm.
ETA0_OHM = 376.730313668

# --------------------------------------------------------------------------- #
# Frequency extraction
# --------------------------------------------------------------------------- #

# The nearest frequency sample to F0_GHZ is taken. 0.5 GHz is a sanity bound,
# not an interpolation window.
F0_SAMPLE_WINDOW_GHZ = 0.5
REQUIRE_EXACT_SAMPLE = True

# --------------------------------------------------------------------------- #
# Sweep
# --------------------------------------------------------------------------- #
#
# The cell is mirror-symmetric about both diagonals, so the reflection
# operator at azimuth phi and at phi + 90 is the same operator with the two
# principal axes exchanged. That makes [0, 45] degrees the whole distinct
# range of azimuth and 45 the worst case.
#
# The polar grid is deliberately coarse. The interesting question is whether
# the phase pair moves at all, not what its curvature is, and every point
# costs one solve.

SWEEP_PHI_DEG = (0.0, 22.5, 45.0)
SWEEP_THETA_DEG = (0.0, 15.0, 30.0, 40.0)

# The polar angle of a cell at the corner of a square aperture of side D and
# focal length f, which is the largest tilt any cell sees:
#
#     theta_corner = arctan(D / (sqrt(2) f)) = arctan(sqrt(2) tan(theta_edge))
#
# Pass one of these with --corner to append it to the polar grid. Values from
# the reflectarray literature the thesis surveys: 42.2 (F/D 0.78), 47.8
# (F/D 0.64), 25.2 (F/D 1.5).
CORNER_THETA_DEG = None

# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #
#
# One configuration per run, one directory per configuration. A sweep only ever
# touches a single cell, so the geometry is written into the path and the
# results cannot be mistaken for those of a different cell. The store key still
# carries the geometry as well, which means a directory that has somehow
# collected two cells reads correctly rather than silently mixing them.

DEFAULT_OUT_ROOT = MODULE_DIR / "out"
STORE_FILENAME = "aoi_runs.jsonl"
RESULTS_CSV_FILENAME = "aoi_results.csv"
GEOMETRY_FILENAME = "geometry.json"
SURFACE_PHI_PNG = "aoi_phase_delay.png"
SURFACE_DPHI_PNG = "aoi_delta_phi.png"
SURFACE_SHIFT_PNG = "aoi_delta_phi_shift.png"


def geometry_dirname(a_mm: float, ratio: float, h_pillar_mm: float) -> str:
    """
    Directory name for one configuration, e.g. ``a1.800_ratio1.400_h6.000``.

    Fixed decimals and no locale-dependent formatting: the name is a key, and
    ``1.8`` and ``1.800`` must not produce two directories for one cell.
    """
    return (f"a{a_mm:.3f}_ratio{ratio:.3f}_h{h_pillar_mm:.3f}")


def geometry_out_dir(a_mm: float, ratio: float, h_pillar_mm: float,
                     out_root: Path | str | None = None) -> Path:
    """Output directory for one configuration under ``out_root``."""
    root = DEFAULT_OUT_ROOT if out_root is None else Path(out_root)
    return Path(root) / geometry_dirname(a_mm, ratio, h_pillar_mm)

# Geometry keys are rounded to this many decimals so that a resumed run
# recognises a point it has already solved.
ROUND_DECIMALS = 4
