"""
Configuration for the unit-cell designer.

Everything tunable lives here: paths, the geometry grid, the feasibility
filters, the printer tolerances and the output filenames.

No logic lives in this module, so a design decision can be changed without
touching the algorithms that consume it.

Units
-----
Lengths are millimetres, phases are degrees, permittivity is relative and
dimensionless, matching the rest of the surrogate pipeline.
"""

from __future__ import annotations

from pathlib import Path

# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #
#
# The designer consumes the ensemble produced by training/ensemble_train.py and
# the dataset it was trained on. Both live beside each other by default.

# Directory holding dataset.npz, ensemble.pt and ensemble_meta.npz.
DEFAULT_RUN_DIR = Path("simulations/data")

DATASET_FILENAME = "dataset.npz"
ENSEMBLE_FILENAME = "ensemble.pt"
ENSEMBLE_META_FILENAME = "ensemble_meta.npz"

# Column names inside ensemble_meta.npz that carry the scalers.
META_X_MEAN = "x_mean"
META_X_STD = "x_std"
META_Y_MEAN = "y_mean"
META_Y_STD = "y_std"

# Column order of the target array, matching data-processor/processor.py.
TARGET_ORDER = ["re_major", "im_major", "re_minor", "im_minor", "dphi_df"]


# --------------------------------------------------------------------------- #
# Design point
# --------------------------------------------------------------------------- #
#
# Permittivity is fixed rather than optimised: the material is printed at 100 %
# infill so the permittivity is a property of the filament, not a design
# variable. Everything below therefore concerns geometry only.
#
# The dataset was built around one permittivity, and only plausible heights were
# simulated for it. Set this to the nominal value used for that dataset.

EPS_R_TARGET = 4.5

# Heights to consider. `None` means "every height present in the dataset",
# which is the usual case; a list restricts the search to specific values, e.g.
# when checking whether a particular pair of layer counts suffices.
H_LIST: list[float] | None = None

# Permitted extrapolation beyond the simulated height range, mm.
#
# The dataset was built around plausible heights for the target permittivity,
# but the boundary values are not sharp: the model interpolates smoothly in
# `H` and a little extrapolation is acceptable, particularly below the minimum
# where the response is gentle. The margin is asymmetric because the two ends
# differ in risk — above the maximum the pillar approaches the half-wave
# resonance where the response turns steep, so less room is granted there.
#
# Set both to 0 to restrict the search strictly to simulated heights.
H_EXTRAPOLATE_BELOW_MM = -2.0 # actually skip lowest heights, they are useless
H_EXTRAPOLATE_ABOVE_MM = 0.5

# Height quantisation, mm. Elements are printed at whole layers, so a height is
# only realisable on this grid. The searched heights are generated on this step
# across the simulated range plus the margins above.
LAYER_HEIGHT_MM = 0.05 # 0.1 mm at 15 GHz


# --------------------------------------------------------------------------- #
# Geometry grid
# --------------------------------------------------------------------------- #
#
# The grid is evaluated once and cached; every later question is a query
# against the cache. Resolution is therefore cheap to increase, bounded only by
# the memory of the resulting array.
#
# `a` and `ratio` are both swept on a regular grid. `b` is derived as a/ratio
# but is stored explicitly, because the sensitivity calculation needs it and
# recomputing it downstream invites drift.

A_MIN_MM = 0.40
A_MAX_MM = 2.73
A_STEP_MM = 0.0025

RATIO_MIN = 1.00
RATIO_MAX = 3.35
RATIO_STEP = 0.0025

# Minimum printable semi-minor axis, mm. Sets the smallest usable `b`, and
# therefore the largest `ratio` at a given `a`. A 0.4 mm nozzle cannot reliably
# produce a feature narrower than roughly half its diameter.
B_MIN_MM = 0.30

# Clearance between the rotated ellipse's bounding box and the cell edge, mm.
# Must match or be bigger than the value used when the dataset was built,
# so that the grid excludes the same geometries the model never saw.
CLEARANCE_MM = 0.075 # 0.15~mm at 15 GHz, 0.2 mm would be safer

# Cell footprint as a fraction of lambda0. Fixed by the design decision to use
# the smaller cell; must match the dataset.
P_RATIO = 0.4

# Base layer thickness, mm. Structural, held constant.
H_BASE_MM = 0.6

# Design wavelength, mm. NOT free: the data processor derives it as
# c0 / f0 = 299.792458 / 30 = 9.9931 mm, and every normalised feature depends on
# it. Overridden below by the processor's own constant so the two cannot drift;
# the literal is kept only so this module is readable on its own.
LAMBDA0_MM = 299.792458 / 30.0


# --------------------------------------------------------------------------- #
# Feasibility filters
# --------------------------------------------------------------------------- #
#
# Three independent criteria decide whether a grid point is usable. They are
# kept separate rather than combined into one score because they have different
# remedies: a point rejected by model uncertainty would become usable with more
# simulations, whereas one rejected by printer sensitivity never will.

# Target inter-axis offset, degrees.
DPHI_TARGET = 90.0

# Tolerance on the offset, degrees. This is the number that sets everything:
# for a single element the axial ratio follows AR = 20*log10(tan(delta/2)), so
# 3 deg gives roughly 32 dB, and systematic bias does not average down over the
# array. Deliberately tight.
#
# since structure is senstivie we want each cell to be as precise as possible,
# so that error in manufacturing doesn't compound on already existing imperfections
DPHI_TOL_DEG = 1.5

# Maximum ensemble spread on the offset, degrees. Points above this are
# rejected as insufficiently known, regardless of how good the nominal value
# looks. This is the filter that more simulations would tighten.
SIGMA_DPHI_MAX_DEG = 2.0

# Width of an uncertainty bin used when ranking lookup candidates, degrees.
#
# The ranking is lexicographic, and an exact tie on a continuous quantity never
# happens, so ordering directly on the raw uncertainty would let that one
# criterion decide every comparison and make the later ones dead. Quantising it
# states the tolerance on the uncertainty explicitly: candidates within this
# width of each other are treated as equally well known, and the printer
# sensitivity decides between them.
SIGMA_BIN_DEG = 0.5

# Maximum systematic sensitivity of the OFFSET, degrees. Predicted change in
# dphi for the measured printer bias, i.e. |d(dphi)/da|*delta_a +
# |d(dphi)/db|*delta_b. A hard constraint: no amount of simulation improves it.
#
# This is the tighter of the two sensitivity limits because an offset error
# degrades the axial ratio, which is what ruins an LP-to-CP design. A phase
# error, by contrast, only shifts the beam and costs gain.
SENS_DPHI_MAX_DEG = 3.0

# Maximum systematic sensitivity of the PHASE DELAY, degrees. Predicted change
# in phi_major for the same bias. Looser than the offset limit, because a phase
# error costs aperture efficiency rather than polarisation purity.
SENS_PHI_MAX_DEG = 10.0

# Minimum printer tolerance a grid point must sustain, mm.
#
# Sensitivity is linear in the bias, so a run at one assumed bias carries no
# information a run at another would add: the useful quantity is the inverse,
# how much error a point can absorb before it breaches either limit above. This
# floor is what the coverage filter compares against, and it is the number a
# measured printer calibration should be checked against.
#
# Raise it to see what a better printer would buy; lower it to see what the
# design can do with the printer you have.
BIAS_TOL_MIN_MM = 0.010

# Reflection magnitude floor, linear. Below this the element is too lossy to be
# worth using, and a magnitude notch is also the signature of a resonance.
MAG_FLOOR = 0.95

# Maximum local phase slope, degrees per mm, computed from neighbouring `a`
# values on the grid. A resonance shows up as a near-vertical segment, and a
# cell whose phase moves hundreds of degrees per millimetre cannot be printed
# repeatably. This is a coarse resonance guard that does not rely on the
# magnitude alone.
SLOPE_MAX_DEG_PER_MM = 400.0


# --------------------------------------------------------------------------- #
# Printer tolerances
# --------------------------------------------------------------------------- #
#
# Systematic bias and random scatter are separated because they behave
# completely differently at array level. A systematic error does not average
# over the array; a random one falls as 1/sqrt(N). Only the first constrains the
# design, so only the first enters the feasibility filter.
#
# These are placeholder values to be replaced by a measurement on a printed test
# coupon. The ellipse is rotated 45 degrees relative to the array axes, so it
# also sits at 45 degrees to a rectilinear raster; whether the bias is the same
# along both semi-axes is worth measuring rather than assuming.

DELTA_A_BIAS_MM = 0.01
DELTA_B_BIAS_MM = 0.01


# --------------------------------------------------------------------------- #
# Sensitivity computation
# --------------------------------------------------------------------------- #
#
# Finite differences over the cached grid, never the model's native slope
# output. The network predicts dphi_df, which is a frequency slope, and nothing
# forces it to be consistent with the phase it predicts. Differencing the phase
# guarantees the slope describes the same surface that is used for selection.
#
# The step is a multiple of the grid spacing: one cell amplifies float32 noise
# from the network, while a large step smooths over the resonance curvature the
# measurement is meant to detect.

SENSITIVITY_STEP_CELLS = 3


# --------------------------------------------------------------------------- #
# Coverage and selection
# --------------------------------------------------------------------------- #
#
# Phase is discretised only for reporting and lookup, not for the interval
# extraction: the intervals come from the surviving grid points directly, so a
# gap between two clusters is visible as a gap rather than being averaged away.

PHASE_BIN_DEG = 1.0

# Minimum interval length worth keeping, degrees. Shorter fragments are
# discarded so a single stray point does not appear as coverage.
MIN_INTERVAL_DEG = 2.0

# Phase range the design must cover, degrees.
#
# 360 is the strict requirement for a full phase cycle, but a smaller range may
# be sufficient in practice: the array is small and the illumination taper means
# the outermost elements contribute little, so a modest shortfall costs aperture
# efficiency rather than correctness. Set this to the range actually required
# rather than to the theoretical maximum.
PHASE_RANGE_DEG = 360.0


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #

GRID_FILENAME = "uc_grid.npz"
COVERAGE_FILENAME = "uc_coverage.csv"
SELECTION_FILENAME = "uc_selection.csv"
LOOKUP_FILENAME = "uc_lookup.csv"
REPORT_FILENAME = "uc_report.txt"
