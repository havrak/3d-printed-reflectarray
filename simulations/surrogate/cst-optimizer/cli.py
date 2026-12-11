"""
Command line front end for the refinement stage.

``refine.py`` stays a plain function; this module only parses arguments, builds
the target list and prints a verdict. Everything it does is available from
Python -- if a run needs logic a flag cannot express, call ``refine.refine``
directly instead of growing this file.

Typical use, from ``simulations/surrogate/cst-optimizer/``::

    # real solve of the first two cells of the lookup table
    python cli.py --lookup ../uc-designer/out/uc_lookup.csv --limit 2

    # a hand-written target list in the refinement's own column format
    python cli.py --targets targets.csv --out out/try1

The search loop, the store and the report are exercised by ``test/`` against a
stub solver, which is where a synthetic response belongs. This module always
talks to CST.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import config
import objective
import refine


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

    results = refine.refine(
        targets,
        out_dir=out_dir,
        project=args.project,
        run_gates=not args.no_gates,
        verbose=not args.quiet,
    )

    _print_results(results)
    print(f"\nreport: {out_dir}")
    return 0 if all(r.converged for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
