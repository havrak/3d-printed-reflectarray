"""
Command line front end for the refinement stage.

``refine.py`` stays a plain function; this module only parses arguments, builds
the target list, picks a solver and prints a verdict. Everything it does is
available from Python -- if a run needs logic a flag cannot express, call
``refine.refine`` directly instead of growing this file.

Typical use, from ``simulations/surrogate/cst-optimizer/``::

    # no CST, no licence: exercise the whole loop against a synthetic solver
    python cli.py --lookup ../uc-designer/out/uc_lookup.csv --limit 2 --dry-run

    # real solve of the first two cells of the lookup table
    python cli.py --lookup ../uc-designer/out/uc_lookup.csv --limit 2

    # a hand-written target list in the refinement's own column format
    python cli.py --targets targets.csv --out out/try1

The dry run exists because the search loop, the store and the report are all
testable without a solver, and a CST licence seat is the expensive resource. It
substitutes a smooth two-variable response so the loop has something to
converge on; the numbers it produces are meaningless, only the control flow is
real.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import config
import objective
import refine


# --------------------------------------------------------------------------- #
# Dry-run solver
# --------------------------------------------------------------------------- #
#
# Two outputs, two search variables, deliberately linear and well conditioned so
# that a correct Newton loop converges in one stage. ``ratio`` drives the phase
# delta (it is the anisotropy knob) and ``a`` drives the phase delay; the cross
# terms are small but non-zero so the Jacobian is not diagonal and the
# least-squares path is exercised rather than bypassed.

_DRY_PHI_BASE = 150.0
_DRY_PHI_PER_MM = 90.0
_DRY_PHI_PER_RATIO = 10.0
_DRY_DPHI_BASE = 60.0
_DRY_DPHI_PER_RATIO = 15.0
_DRY_DPHI_PER_MM = 2.0


def dry_run_solver(
    geometry: objective.Geometry,
    target: objective.Target,
    stage: int = 0,
    role: str = "seed",
) -> objective.Measurement:
    """Stand-in ``SolverFn``: a smooth synthetic response, no CST involved."""
    phi = (
        _DRY_PHI_BASE
        + _DRY_PHI_PER_MM * (geometry.a_mm - 1.0)
        + _DRY_PHI_PER_RATIO * (geometry.ratio - 1.0)
    )
    dphi = (
        _DRY_DPHI_BASE
        + _DRY_DPHI_PER_RATIO * (geometry.ratio - 1.0)
        + _DRY_DPHI_PER_MM * (geometry.a_mm - 1.0)
    )
    return objective.Measurement(
        phi_deg=phi % 360.0,
        dphi_deg=dphi,
        mag_major=0.9,
        mag_minor=0.7,
        theta_star_deg=config.ELLIPSE_ROTATION_DEG,
        residual_linear=1e-6,
    )


# --------------------------------------------------------------------------- #
# Argument parsing
# --------------------------------------------------------------------------- #

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Refine surrogate-proposed unit cells against CST.",
    )

    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--lookup",
        type=Path,
        help="uc-designer lookup table (uc_lookup.csv) to take seeds from",
    )
    source.add_argument(
        "--targets",
        type=Path,
        help="target list in the refinement's own format "
             "(phi_deg, dphi_deg, h_pillar_mm, a_seed_mm, ratio_seed)",
    )

    parser.add_argument(
        "--limit", type=int, default=None,
        help="use only the first N targets (cheap way to try one cell)",
    )
    parser.add_argument(
        "--phi", type=float, nargs="*", default=None,
        help="with --lookup: keep only these phi_target_deg values",
    )
    parser.add_argument(
        "--out", type=Path, default=config.DEFAULT_OUT_DIR,
        help=f"output directory (default: {config.DEFAULT_OUT_DIR})",
    )
    parser.add_argument(
        "--project", type=Path, default=None,
        help="CST project path (default: the feasibility study project)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="use a synthetic solver instead of CST; writes to --out",
    )
    parser.add_argument(
        "--no-gates", action="store_true",
        help="skip the pre-flight verification gates",
    )
    parser.add_argument(
        "--dump-targets", type=Path, default=None,
        help="write the parsed target list to this CSV before solving",
    )
    parser.add_argument(
        "--quiet", action="store_true",
        help="suppress the per-stage progress output",
    )
    return parser


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

def _load_targets(args: argparse.Namespace) -> list[objective.Target]:
    if args.lookup is not None:
        targets = refine.lookup_to_targets(args.lookup)
        if args.phi:
            wanted = {round(p, 1) for p in args.phi}
            targets = [t for t in targets if round(t.phi_deg, 1) in wanted]
    else:
        targets = refine.targets_from_csv(args.targets)

    if args.limit is not None:
        targets = targets[: args.limit]

    if not targets:
        raise SystemExit("no targets to refine (empty table, or --phi matched nothing)")
    return targets


def _print_results(results) -> None:
    print()
    print(f"{'target':38s} {'phi':>8s} {'dphi':>7s} {'res':>7s} "
          f"{'a':>7s} {'ratio':>6s}  verdict")
    print("-" * 96)
    for r in results:
        m = r.best_measurement
        res = r.best_residual
        print(
            f"{r.label[:38]:38s} {m.phi_deg:8.2f} {m.dphi_deg:7.2f} "
            f"{res.worst_component_deg:7.2f} "
            f"{r.best_geometry.a_mm:7.4f} {r.best_geometry.ratio:6.3f}  "
            f"{'OK' if r.converged else r.stop_reason}"
        )
    n_ok = sum(1 for r in results if r.converged)
    print("-" * 96)
    print(f"{n_ok}/{len(results)} converged, "
          f"{sum(r.n_solves for r in results)} solves")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    targets = _load_targets(args)
    print(f"{len(targets)} target(s) from "
          f"{'lookup table' if args.lookup else 'target list'}: {args.lookup or args.targets}")

    if args.dump_targets is not None:
        path = refine.targets_to_csv(targets, args.dump_targets)
        print(f"  targets written to {path}")

    out_dir = Path(args.out)
    solver = dry_run_solver if args.dry_run else None

    if args.dry_run:
        print("  dry run: synthetic solver, no CST, results are not physical")

    results = refine.refine(
        targets,
        solver=solver,
        out_dir=out_dir,
        project=args.project,
        # The gates compare against a real mesh and a real extraction; under the
        # dry-run solver they would measure nothing and take real CST time.
        run_gates=not (args.no_gates or args.dry_run),
        verbose=not args.quiet,
    )

    _print_results(results)
    print(f"\nreport: {out_dir}")
    return 0 if all(r.converged for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
