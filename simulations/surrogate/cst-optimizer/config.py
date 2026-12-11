"""
Configuration for the CST refinement stage.

The refinement takes a geometry proposed by the surrogate designer, together
with the phase delay and phase delta the surrogate predicted for it, re-solves
that geometry in CST, and then walks ``a`` and ``ratio`` a short distance so
that the *measured* pair lands on the target the designer asked for instead of
the one the surrogate guessed.

Everything tunable lives here. No algorithm lives in this module, so a design
decision can be changed without touching the code that consumes it.

Units
-----
Lengths are millimetres, phases are degrees, frequencies are GHz, permittivity
is relative. Identical to the rest of the surrogate pipeline.

Search variables
----------------
The CST model derives the minor semi-axis from the major one, ``b = a / ratio``
(see ``Model/Parameters.json``). ``b`` is therefore *not* free, and the search
runs over ``(a, ratio)``. Quantities expressed in ``b`` elsewhere in the
pipeline -- the printer-bias tolerances, for instance -- are converted at the
reporting boundary by ``jacobian.delta_to_ab``.

Why the sibling configs are loaded by path
------------------------------------------
``data-processor`` and ``uc-designer`` are directories with a hyphen in the
name, so they are not importable packages, and their modules are flat siblings
all called ``config``. Importing either by name would collide with this module.
Both are loaded under an alias instead, exactly the way
``uc-designer/ensemble.py`` loads the processor config.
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

    Caching in ``sys.modules`` matters: the sibling modules are loaded by more
    than one consumer, and re-executing ``rotation.py`` would create a second
    distinct ``PrincipalBasis`` class that fails ``isinstance`` checks.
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
processor_rotation = load_module(
    "processor_rotation", SURROGATE_DIR / "data-processor" / "rotation.py"
)

# --------------------------------------------------------------------------- #
# Inherited constants
# --------------------------------------------------------------------------- #
#
# These are not free choices of the refinement stage. They are properties of
# the cell, the dataset and the designer, and they are re-exported rather than
# redefined so that a change in the upstream config propagates here.

F0_GHZ = processor_config.F0_GHZ                    # design frequency
LAMBDA0_MM = processor_config.LAMBDA0_MM            # free-space wavelength at f0
EPS_R_TARGET = designer_config.EPS_R_TARGET         # printed dielectric
P_RATIO = designer_config.P_RATIO                   # cell pitch / lambda0
H_BASE_MM = designer_config.H_BASE_MM               # substrate thickness
B_MIN_MM = designer_config.B_MIN_MM                 # smallest printable minor axis
CLEARANCE_MM = designer_config.CLEARANCE_MM         # raster clearance at the cell edge

# Geometry grid the designer searched. A refined point that leaves this box is
# no longer a refinement of the surrogate answer, so the search stays inside it.
A_MIN_MM = designer_config.A_MIN_MM
A_MAX_MM = designer_config.A_MAX_MM
RATIO_MAX = designer_config.RATIO_MAX

# Eigenbasis validation, shared with the data processor so that a run rejected
# during the dataset build is rejected here on the same terms.
THETA_STAR_TOL_DEG = processor_config.THETA_STAR_TOL_DEG
ELLIPSE_ROTATION_DEG = processor_config.ELLIPSE_ROTATION_DEG
THETA_SCAN_STEP_DEG = processor_config.THETA_SCAN_STEP_DEG
RESIDUAL_MAX_LINEAR = processor_config.RESIDUAL_MAX_LINEAR
CIRCULAR_TOL = processor_config.CIRCULAR_TOL

# --------------------------------------------------------------------------- #
# Extraction
# --------------------------------------------------------------------------- #
#
# S-parameters are read in memory from the result tree at the design frequency
# only. No Touchstone round trip: the file would carry the whole frequency
# sweep, and CST labels the Floquet reference impedance 50 ohm while the
# coefficients are actually referred to the free-space wave impedance. Reading
# the tree items directly sidesteps both issues.

# The nearest frequency sample to F0_GHZ is taken. 0.5 GHz is a sanity bound,
# not an interpolation window: the sweep is dense around f0, so the nearest
# sample is f0 itself. If it is not, something upstream changed and the run
# should fail loudly rather than silently evaluate at a different frequency.
F0_SAMPLE_WINDOW_GHZ = 0.5
REQUIRE_EXACT_SAMPLE = True

# --------------------------------------------------------------------------- #
# Surrogate accuracy
# --------------------------------------------------------------------------- #
#
# Ensemble RMS error reported by training/evaluate.py, in degrees. Used only to
# size the initial search box: it answers "how far can the surrogate be trusted
# to extrapolate before its own error consumes the whole phase budget". These
# are measured numbers, not tolerances -- re-read them from the evaluation
# report if the ensemble is retrained.

SURROGATE_SIGMA_PHI_DEG = 1.5
SURROGATE_SIGMA_DPHI_DEG = 1.5

# --------------------------------------------------------------------------- #
# Search
# --------------------------------------------------------------------------- #
#
# The loop is: probe a 5-point cross around the seed, fit the local gradients of
# phi and dphi in (a, ratio), take a Newton step, shrink the box, repeat.
#
# Probe step. The probe has to be large enough that the resulting phase change
# clears the surrogate error, otherwise the fitted gradient is noise. Phase
# sensitivity is roughly 1 degree per 3.6 micrometre of a, so 20 micrometre
# moves the phase by about 5.5 degrees -- four times sigma_phi. That is the
# smallest probe that gives a usable gradient, and it is deliberately small
# because the fit is only local: the resonance curvature that makes the
# surrogate hard to fit also makes a long chord a bad tangent.
PROBE_DA_MM = 0.020
PROBE_DRATIO = 0.020

# Box half-widths are derived from the local gradient, not fixed. A steep cell
# gets a narrow box because a small displacement already exhausts the phase
# budget; a flat cell gets a wide one because the surrogate can be trusted
# further. The bounds below stop either extreme from becoming absurd: below
# BOX_MIN the search cannot resolve anything, above BOX_MAX it is no longer
# refining a nearby answer but re-searching the design space, which is the
# designer's job.
BOX_MIN_DA_MM = 0.020
BOX_MAX_DA_MM = 0.250
BOX_MIN_DRATIO = 0.020
BOX_MAX_DRATIO = 0.400

# How much phase movement the initial box is allowed to span, in tolerance
# units. The Jacobian column for an axis is converted to tolerance units by
# dividing each gradient by its tolerance, so 8 means "a step to the edge of the
# box moves the objective by eight acceptance limits". Small enough that the
# linear model still describes the cell, large enough to correct a surrogate
# miss of several degrees.
BOX_BUDGET_TOL = 8.0

# A Newton step needs a 2x2 solve. When the two columns are nearly parallel --
# phase delay and phase delta both driven by the same geometry change -- the
# system is ill-conditioned and the step explodes. Above this condition number
# the step is taken as a damped least-squares step instead of an exact solve.
JACOBIAN_MAX_COND = 1.0e6
NEWTON_DAMPING = 1.0e-6

# Each stage halves the box. Two stages therefore reduce the reachable
# displacement by 4x, which is enough for the residual to fall below the mesh
# noise floor in the cases where the target is reachable at all.
BOX_SHRINK = 0.5
MAX_STAGES = 3

# Budget arithmetic: 1 seed solve + 4 initial probes + 3 stages x (1 step + 4
# probes) = 20. The remaining 4 are headroom for a re-probe after a rejected
# step and for the verification gates.
MAX_RUNS_PER_TARGET = 24

# A Newton step shorter than this cannot be realised by the printer either, so
# continuing would chase the mesh noise. Matches RATIO_DECIMALS precision.
MIN_STEP_MM = 0.002
MIN_STEP_RATIO = 0.002

# Convergence is declared when both residuals fall below these. 0.5 degree is
# below the run-to-run mesh scatter of a 30 GHz unit-cell solve, so asking for
# less is asking for a number the solver cannot deliver reproducibly.
PHI_TOL_DEG = 0.25
DPHI_TOL_DEG = 0.25

# ratio -> 1 makes the pillar circular, which destroys the anisotropy the whole
# design depends on. The dphi target of 90 degrees already makes it
# unreachable; this is a belt-and-braces guard against a corrupted target file.
RATIO_FLOOR = 1.05

# Geometry keys are rounded to this many decimals so that a resumed run
# recognises a point it has already solved. Matches the lookup CSV precision.
RATIO_DECIMALS = 4
A_DECIMALS = 4

# --------------------------------------------------------------------------- #
# CST
# --------------------------------------------------------------------------- #

DEFAULT_PROJECT = Path("simulations/cst/feasibility_study_elip_pillar.cst")

# Names as they appear in Model/Parameters.json. b is a dependent expression
# (a/ratio) and is never written.
PARAM_A = "a"
PARAM_RATIO = "ratio"
PARAM_H_PILLAR = "H_pillar"
PARAM_H_BASE = "H_base"
PARAM_EPS_R = "epsilon_r"

# "frozen" installs a fixed mesh rule before the first solve and never touches
# it again, so the discretisation depends only on the geometry. "project"
# leaves whatever the project already carries, which is right when the seed
# model was hand-tuned.
MESH_MODE = "frozen"
MESH_STEPS_PER_WAVE = 18
MESH_STEPS_PER_WAVE_CHECK = 25      # second setting for the mesh-floor gate

# The sweeprunner submodule. `pip install -e lib/CST-Sweep-Runner` is the
# supported route; this path is the fallback for a fresh clone.
SWEEPRUNNER_DIR = MODULE_DIR / "lib" / "CST-Sweep-Runner"

# --------------------------------------------------------------------------- #
# Verification gates
# --------------------------------------------------------------------------- #
#
# Gate A: re-simulate a geometry that is already in dataset.npz and compare the
#         extracted phases against the stored ones. Catches port swaps, wrong
#         frequency samples and a broken rotation. Costs one solve.
# Gate B: solve one geometry twice with different mesh density. The spread is
#         the noise floor; no search step should be smaller than it. Costs one
#         extra solve and is therefore worth doing once, not per target.
# Gate C: re-solve the refined geometry with a fresh mesh to confirm the
#         residual is real and not a mesh artefact.

VERIFY_EXTRACTION = True        # gate A
VERIFY_MESH_FLOOR = True        # gate B
VERIFY_FINAL = False            # gate C -- doubles the cost per target

# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #

DEFAULT_OUT_DIR = MODULE_DIR / "out"
STORE_FILENAME = "refine_runs.jsonl"
REPORT_CSV_FILENAME = "refine_report.csv"
REPORT_JSON_FILENAME = "refine_report.json"
TRAJECTORY_CSV_FILENAME = "refine_trajectory.csv"
