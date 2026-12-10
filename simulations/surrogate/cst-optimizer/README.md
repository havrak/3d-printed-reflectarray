# cst-optimizer

Local refinement of surrogate-proposed unit-cell geometries against CST.

The surrogate in `simulations/surrogate/` predicts a phase pair `(φ, Δφ)` for a
geometry and does it in milliseconds. Its accuracy is a degree or two, which is
fine for choosing a geometry and not fine enough to print one. This package
takes the surrogate's answer, re-solves it in CST, and walks `a` and `ratio`
until the *measured* pair lands on the target.

It is not a global optimiser and it does not search the design space. The
surrogate already did that. This is a two-variable Newton iteration with a
finite-difference Jacobian, and it is small on purpose.

## Install

From `simulations/surrogate/cst-optimizer/`:

```bash
# the vendored submodules (sweep runner, and py4cst inside it)
git submodule update --init --recursive

python -m venv .venv
# Windows
.venv\Scripts\Activate.ps1
# Linux / macOS
source .venv/bin/activate

# order matters: sweeprunner deliberately does not depend on py4cst
python -m pip install --upgrade pip
python -m pip install -e lib/CST-Sweep-Runner/lib/py4cst
python -m pip install -e lib/CST-Sweep-Runner

python -m pip install numpy pytest
```

Requires Python 3.11+ (`sweeprunner` declares `>=3.11`). Always `python -m pip`,
never bare `pip`: a stale venv on `PATH` silently installs into the wrong
interpreter.

`backend.py` falls back to putting `lib/CST-Sweep-Runner` on `sys.path` if the
editable install is missing, so a fresh clone runs either way. The editable
install is still preferred: it makes `import sweeprunner` work from anywhere and
keeps the two copies of the path from drifting.

CST itself is not a Python dependency. `CstSession` finds the installation
through the `CST Studio Suite 20xx` directory under `Program Files`; pass
`cst_install=` to override.

## Use

### From the command line

```bash
cd simulations/surrogate/cst-optimizer
python cli.py --lookup ../uc-designer/out/uc_lookup.csv --limit 2
```

`--lookup` reads a designer table directly; `--targets file.csv` reads the
refinement's own column format instead. Useful flags: `--limit N` (try one
cell), `--phi 12.0 90.0` (pick specific element phases), `--out DIR`,
`--dump-targets converted.csv` (also write the parsed target list, so it can be
edited by hand and fed back with `--targets`).

```bash
# exercise the whole loop with no CST and no licence
python cli.py --lookup ../uc-designer/out/uc_lookup.csv --limit 2 --dry-run
```

`--dry-run` swaps in a synthetic two-variable response. The search, the store
and the report all run for real; only the numbers are fake. Use it to check the
plumbing before spending licence time.

Exit code is 0 when every target converged, 1 otherwise, so the CLI can be
chained in a script.

### From Python

```python
import refine

results = refine.refine(
    refine.lookup_to_targets("../uc-designer/out/uc_lookup.csv"),
    project="simulations/cst/feasibility_study_elip_pillar/...cst",
)
```

`refine.targets_from_csv` takes the refinement's own format: `phi_deg`,
`dphi_deg`, `h_pillar_mm`, `a_seed_mm`, `ratio_seed`, and optionally `label`.
`refine.lookup_to_targets` converts a designer lookup table into that form and
`refine.targets_to_csv` writes it back out.

Everything lands in `out/`:

| file | contents |
|---|---|
| `refine_runs.jsonl` | every solve, append-only — the record |
| `refine_report.csv` | one row per target, the final answer |
| `refine_report.json` | the same plus trajectories and a summary |
| `refine_trajectory.csv` | one row per solve, for plotting the path |

Re-running is cheap. `backend.py` consults the store before the solver, so a
geometry that has already been solved costs a JSONL read instead of a solve.
Interrupting a batch and starting it again resumes where it stopped.

## Modules

| file | role |
|---|---|
| `config.py` | every tunable, plus the inherited surrogate constants |
| `objective.py` | `Target`, `Geometry`, `Measurement`, `Residual` — pure arithmetic |
| `extract.py` | S-parameters → the phase pair, with the principal-axis rotation |
| `jacobian.py` | finite differences, box sizing, damped Newton step |
| `search.py` | the loop; takes a solver, knows nothing about CST |
| `backend.py` | the solver; the only module that talks to CST |
| `refine.py` | entry point: targets in, results and a report out |
| `cli.py` | thin argument-parsing wrapper around `refine.refine` |
| `report.py` | store + results → CSV/JSON |
| `store.py` | the append-only run log |

The split is `search.py` ↔ `backend.py`. The loop is testable against a
synthetic surface with no licence, and the backend could be swapped for a
different solver without touching it.

## Things that are easy to get wrong

**Never renormalise the S-parameters.** CST writes `R 50.0` into the touchstone
header, but the Floquet coefficients are referred to the free-space wave
impedance. Renormalising them to 50 Ω corrupts every phase in the dataset.

**`b` is not a search variable.** The model derives it as `a / ratio`. Writing
`b` directly either does nothing or breaks the expression.

**The mesh is frozen on purpose.** `MESH_MODE = "frozen"` pins the tetrahedral
steps-per-wavelength so the discretisation depends on the geometry and not on
how many times the project has been solved. CST's adaptive refinement
otherwise makes a 0.5° tolerance meaningless.

**The results tree is emptied after every solve.** CST keeps each solved run in
the live results tree for the lifetime of the project, so the "saving model"
stage grows as a batch progresses and eventually dominates the wall time.
`backend._solve_and_measure` calls `session.clear_results()` in a `finally` right
after `capture_s_matrix` has read the current run. Nothing is read back from the
tree — the JSONL store is the record — so this is safe.

**The target is the ideal, the seed is the surrogate.** A `uc_lookup.csv` row
carries both what the designer *asked for* (`phi_target_deg`) and what the
surrogate *achieved* (`phi_actual_deg`, `dphi_deg`). `refine.lookup_to_targets`
takes the target phase from the former and the Δφ target from
`designer_config.DPHI_TARGET` (90°), and takes only `a_mm` / `ratio` / `h_mm` as
the seed. Using the achieved values as targets would make the seed correct by
construction and leave the refinement nothing to correct — the whole point is to
recover the ideal 90° the surrogate fell short of.

**Height is not searched.** `H_pillar` is fixed at the surrogate's choice.
Adding it as a third axis is a larger search and a different problem.

## Tests

```bash
pytest test/
```

No licence needed — nothing in `test/` imports `backend.py`.
