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
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -e lib/CST-Sweep-Runner/lib/py4cst
pip install -e lib/CST-Sweep-Runner

pip install numpy pytest
```

`backend.py` falls back to putting `lib/CST-Sweep-Runner` on `sys.path` if the
editable install is missing, so a fresh clone runs either way. The editable
install is still preferred: it makes `import sweeprunner` work from anywhere and
keeps the two copies of the path from drifting.

CST itself is not a Python dependency. `CstSession` finds the installation
through the `CST Studio Suite 20xx` directory under `Program Files`; pass
`cst_install=` to override.

## Use

```python
import refine

results = refine.refine(
    refine.targets_from_csv("targets.csv"),
    project="simulations/cst/feasibility_study_elip_pillar/...cst",
)
```

`targets.csv` needs `phi_deg`, `dphi_deg`, `h_pillar_mm`, `a_seed_mm`,
`ratio_seed`, and optionally `label`.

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

**Height is not searched.** `H_pillar` is fixed at the surrogate's choice.
Adding it as a third axis is a larger search and a different problem.

## Tests

```bash
pytest test/
```

No licence needed — nothing in `test/` imports `backend.py`.
