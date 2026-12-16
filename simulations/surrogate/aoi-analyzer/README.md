# aoi-analyzer

Angle-of-incidence sweep of one reflectarray cell: change the scan angle, solve
in CST, de-embed the geometry, plot the result.

The cell geometry is fixed for a sweep; only the two project parameters `theta`
(polar) and `phi` (azimuth of the plane of incidence) move. `theta` and `phi`
are ordinary CST parameters, so a solve is one `session.apply` and one
`solve`.

## Usage

Run from this directory. `sweeprunner` (and with it `py4cst`) must be
importable, which the pip install takes care of.

The geometry is **required** on every subcommand. It is not defaulted, because
several cells have to be measured and a run that does not say which cell it is
measuring produces numbers that mean nothing. The same three values also pick
the output directory.

```
python cli.py sweep --a-mm 1.8 --ratio 1.4 --h-pillar 6    # solve the 3x4 grid
python cli.py sweep --a-mm 1.8 --ratio 1.4 --h-pillar 6 --corner 42.2
python cli.py sweep --a-mm 1.8 --ratio 1.4 --h-pillar 6 \
                    --aperture 190 --focal 148             # corner from D and f
python cli.py plot  --a-mm 1.8 --ratio 1.4 --h-pillar 6    # re-plot, no solves
python cli.py show  --a-mm 1.8 --ratio 1.4 --h-pillar 6    # the store as a table
```

The sweep is resumable. Every solved point is appended to the configuration's
store; a rerun reads it first and only solves the points it has never seen.

## One directory per configuration

A sweep tests one cell, so the geometry is written into the path:

    out/a1.800_ratio1.400_h6.000/
        aoi_runs.jsonl     the store
        geometry.json      what cell this is
        aoi_results.csv
        aoi_*.png

`--out-root` moves the parent directory (default `out/`). `geometry.json` holds
the geometry, `d`, and the CST constants the run assumed, so a downstream
script can read what a set of numbers describes without parsing the directory
name. The store key carries the geometry as well, so a directory that somehow
collected two cells still reads correctly.

## The grid

`phi` in {0, 22.5, 45} degrees, `theta` in {0, 15, 30, 40} degrees, optionally
one extra point at the aperture-corner angle. That is 12 solves, 9 of them new.

`[0, 45]` degrees is the whole distinct range of the azimuth. The cell is
mirror-symmetric about both diagonals, so rotating the plane of incidence by
90 degrees swaps the two principal axes and changes nothing else: `phi` and
`phi + 90` are the same measurement with the labels exchanged.

## What comes out

Per point: the reflection phase along each principal axis, the phase
difference between them, the magnitudes, the axial ratio, and two diagnostics
(the diagonal residual, and the angle the data itself prefers).

Two plots matter:

- `phi_major` -- the reflection phase along the major axis, the delay the cell
  is chosen for.
- `delta_phi` -- the phase difference between the axes, the other half of the
  design pair. `aoi_delta_phi_shift.png` shows its change relative to normal
  incidence, which is the question the sweep exists to answer.

## De-embedding

The measurement is a reflection coefficient referred to the Floquet port, not
to the cell. Three things are removed, in this order (`deembed.py`):

1. **The port renormalisation.** The two Floquet modes have different wave
   impedances at oblique incidence, so `S` is not directly the field ratio.
   `R = D S D^-1` with `D = diag(sqrt(eta0/cos(theta)), sqrt(eta0 cos(theta)))`.
2. **The propagation phase** over the distance from the port to the cell,
   `exp(-2 j k0 d cos(theta))`. See below for `d`.
3. **The rotation** from the (TE, TM) port basis to the cell's own principal
   axes, a single congruence at `alpha = 45 + phi` degrees.

The rotation comes last because the renormalisation is not a scalar and does
not commute with it.

### The reference distance

The CST model's expanded domain is `H_base + H_pillar + d_space`, where
`d_space` is `OpenAddSpaceFactor / 2 * lambda` at the reference frequency:

    d = H_base + H_pillar + 0.25 * lambda(30 GHz)   # 0.6 + H_pillar + 2.498 mm

The reference frequency is the centre of the *monitors*, not of the solver
range, so `d_space` moves if the monitor list changes. Freeze the monitor list
before extracting a dataset.

### Relative, not absolute

The existing dataset was extracted without de-embedding, so it carries the
port-to-cell phase. The sweep must be comparable with it. Therefore only the
*difference* from normal incidence is removed:

    exp(+2 j k0 d (cos(theta) - 1))

which is exactly 1 at `theta = 0`. The `(0, 0)` point is then the unmodified
baseline, and the oblique points differ from it only by the physics.
`phase_mode="absolute"` removes the whole propagation phase instead, which is
the right thing if you ever want to compare against a reference plane at the
cell surface.

## The mesh

The mesh is frozen for the whole sweep, at 18 steps per wavelength. An
adaptive mesh makes the discretisation a function of the solve, and here the
angle-to-angle difference *is* the measurement: a mesh that moves between
angles would be measured along with the physics.

The project's own solver sequence adapts once on the first sweep entry and
reuses that mesh for the single-point entry at `f0`. The sweep therefore takes
the adapted mesh of the first solve and holds it.

## Diagnostics

Every point reports two numbers that should be small and are not:

- **the recovered eigenbasis angle** -- the angle the data itself prefers,
  found by a grid search minimising the off-diagonal terms. It should sit at
  `45 + phi`. It is the only check on the Floquet mode ordering: swap the two
  modes and it comes out at `45 - phi`, which coincides with the expected
  value at `phi = 0` and nowhere else.
- **the diagonal residual** -- the off-diagonal magnitude after the rotation.
  Should be near zero, because the angle is applied exactly rather than
  searched for. A large one means the pillar has lost its diagonal symmetry.

A point with a non-empty `problems` list is flagged in the table and in the
CSV. Circular pillars (`ratio = 1`) are exempt from the first check: with no
preferred axis the residual is flat and the argmin is noise.

## Files

| file | what it does |
|---|---|
| `config.py` | paths, CST parameter names, the grid, `d`, the per-configuration output directory |
| `deembed.py` | the de-embedding and the rotation, in one place |
| `store.py` | the JSONL run record |
| `backend.py` | the CST session: apply, solve, capture |
| `sweep.py` | the grid and the loop over it |
| `plots.py` | the surfaces |
| `cli.py` | the command line |
