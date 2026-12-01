# Unit-cell designer

Turns the trained ensemble into a design decision: which pillar heights are
needed, and which geometry delivers each required phase.

Consumes `dataset.npz`, `ensemble.pt` and `ensemble_meta.npz` from a training
run, and writes everything beside them.

## Run

```bash
cd simulations/surrogate/uc-designer

python grid.py        --run-dir ../../data --dry-run   # sizes only
python grid.py        --run-dir ../../data             # ~2 min, cached
python sensitivity.py --run-dir ../../data             # finite differences
python coverage.py    --run-dir ../../data             # phase intervals per height
python select.py      --run-dir ../../data             # minimal height set
python lookup.py      --run-dir ../../data             # phase -> geometry table
python plots.py       --run-dir ../../data             # figures
```

`grid.py` is the only expensive step. It caches to `uc_grid.npz` and skips on a
second run unless `--force` is given; the rest are seconds.

## What each stage does

### `grid.py`

Evaluates a dense `(a, ratio)` grid at every height that was **simulated at the
target permittivity**. Sweeping a height the model never saw at that `epsilon_r`
would be extrapolation in a direction with no training support.

Stores the ensemble mean and spread of every quantity on a 3-D array
`(n_heights, n_a, n_ratio)`, with invalid geometry as `NaN` rather than dropped —
the axes stay aligned, so the finite differences in the next stage can mask
cleanly.

Geometry validity applies two rules: the clearance rule for the 45°-rotated
ellipse's bounding box, and a minimum printable semi-minor axis `B_MIN_MM` set by
the nozzle.

### `sensitivity.py`

Two quantities, computed by central differences over the grid:

| quantity | units | meaning |
|---|---|---|
| `sens_dphi` | deg | change in `Δφ` for the measured printer **bias** |
| `sens_phi` | deg | change in `φ_major` for the same bias |

Both are needed, and they have different consequences. An offset error degrades
the axial ratio, which is what ruins an LP-to-CP design. A phase error only
shifts the beam and costs gain. So the two get separate limits, and
`coverage.py` applies them separately so the funnel shows which is binding.

Also produced: `slope_da` (deg/mm), the local slope of `φ_major` along `a`, used
as a resonance guard — a cell whose phase moves hundreds of degrees per
millimetre cannot be printed repeatably.

Differencing is in **(a, b) space**, not `(a, ratio)`. The printer produces
semi-axes, so a tolerance on `ratio` would mix the two tolerances with weights
that depend on the operating point.

Bias can be swept without editing config:

```bash
python sensitivity.py --dir ... --force --bias-a 0.02 --bias-b 0.02
```

### `coverage.py`

Applies five filters in order and extracts **contiguous intervals**, not a range:

1. `|Δφ − 90| ≤ DPHI_TOL_DEG` — the CP condition
2. `σ_Δφ ≤ SIGMA_DPHI_MAX_DEG` — model uncertainty
3. `sens_dphi ≤ SENS_DPHI_MAX_DEG` — printer bias, offset (tight)
4. `sens_phi ≤ SENS_PHI_MAX_DEG` — printer bias, phase (loose)
5. `|slope_da| ≤ SLOPE_MAX_DEG_PER_MM` — resonance guard
6. `|R| ≥ MAG_FLOOR` — loss and residual resonances

Stages are cumulative, so the counts in `uc_coverage.csv` show how much each
criterion removes on top of the previous ones. That ordering is the diagnostic
that separates a **data limit** (more simulations would help) from a **physics
limit** (nothing would).

Intervals rather than ranges because a range hides gaps, and a gap in the middle
of 360° leaves an array with missing phases.

### `select.py`

Interval covering: a set of heights whose intervals cover the target range
without gaps. The greedy algorithm is optimal for a fixed start; the start is
optimised over, because phase is a circle and insisting on coverage beginning at
0° would report nothing whenever the achievable band sits elsewhere.

**Ranking is coverage first, then height span.** The span — shortest to tallest
element — is what decides how close the array is to a uniform height. Two heights
0.2 mm apart give a nearly flat surface; two heights 5 mm apart do not, even
though both are two heights. Counting heights cannot distinguish them, and the
count is the quantity the mechanical argument cares least about.

Ties are broken by summed systematic sensitivity, so an equally compact solution
with more robust bands wins.

`best_single_height()` reports the widest single height separately, because a
uniform-height design is materially simpler to build and its feasibility is worth
knowing explicitly.

### `lookup.py`

One row per target phase, giving `a` and `ratio` directly. Where several
geometries can serve a phase, the choice is **lexicographic**:

1. lowest `σ_Δφ`
2. lowest `sens_sys`
3. highest `|R|`

Lexicographic rather than weighted because the criteria are not comparable
quantities — degrees of uncertainty, degrees of sensitivity, and a dimensionless
magnitude. A weighting would be arbitrary; the order states the priority.

Unresolved targets are reported as ranges, so a gap is visible rather than
silently omitted.

### `plots.py`

Four figures:

| file | question it answers |
|---|---|
| `uc_coverage.pdf` | which heights deliver what, and where the gaps are |
| `uc_sensitivity.pdf` | whether steep regions are usable at all |
| `uc_uncertainty.pdf` | where the model is thin, i.e. where more sims help |
| `uc_lookup.pdf` | whether lookup quality degrades at the ends of the range |

## Outputs

Written beside the dataset:

| file | contents |
|---|---|
| `uc_grid.npz` | the cached grid, with sensitivities attached |
| `uc_coverage.csv` | intervals and filter counts per height |
| `uc_selection.csv` | the chosen height set |
| `uc_lookup.csv` | the phase → geometry table |
| `uc_*.pdf` | figures |

## Feature construction

`ensemble.build_features()` does **not** reimplement the feature transforms. It
drives the data processor's own `FEATURE_TRANSFORMS` list, calling the same
functions on the same `RawGeometry` object. That list is the single definition of
what the model expects, so the designer cannot drift out of step with it.

This matters because a mismatch would be **silently wrong**, not loudly wrong:
the model would simply receive columns it was not trained on and nothing would
raise. The design constants (`EPS_R_TARGET`, `P_RATIO`, `H_BASE_MM`) are the only
values supplied by the designer; everything else follows from `a`, `ratio` and
the pillar height.

`LAMBDA0_MM` is taken from the processor's config rather than written as a
literal, because `299.792458 / 30 = 9.9931 mm` and a rounded `10.0` would shift
every normalised feature by 0.07 %.

## Known limitations

**Height extrapolation is permitted but asymmetric.** `H_EXTRAPOLATE_BELOW_MM`
and `H_EXTRAPOLATE_ABOVE_MM` extend the search beyond the simulated height range.
Below the minimum the response is gentle and extrapolation is cheap; above the
maximum the pillar approaches the half-wave resonance where the response turns
steep, so less room is granted there. Set both to 0 to restrict the search
strictly to simulated heights.

**The coverage target may be less than a full cycle.** `PHASE_RANGE_DEG` defaults
to 360 but can be lowered: with a small array and an illumination taper, the
outermost elements contribute little, so a modest shortfall costs aperture
efficiency rather than correctness. `select.py --sweep` reports the height count
for several targets at once, which is usually flat over a wide range and then
rises sharply.

**Printer tolerances are placeholders.** `DELTA_A_BIAS_MM` and
`DELTA_B_BIAS_MM` must be replaced by a measurement on a printed test coupon. The
ellipse is rotated 45° relative to the array axes, so it also sits at 45° to a
rectilinear raster; whether the bias is equal along both semi-axes is worth
measuring rather than assuming.

**`sens_rand` is approximate.** The grid stores only the ensemble mean, so
per-member derivatives are unavailable. The scatter is estimated by first-order
propagation from the stored spread, which overestimates slightly when
neighbouring points are correlated — the safe direction for a manufacturability
check.

**The ranking is a preference, not an optimum.** Among geometries that can serve
a phase, the lexicographic order picks the most certain one. That is a defensible
choice, not a proof that it is the best element for the array, which would also
depend on where the element sits in the illumination taper.
