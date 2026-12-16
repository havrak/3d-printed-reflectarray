"""
Command line for the AoI sweep.

    python cli.py sweep --a-mm 1.8 --ratio 1.4 --h-pillar 6
    python cli.py plot  --a-mm 1.8 --ratio 1.4 --h-pillar 6
    python cli.py show  --a-mm 1.8 --ratio 1.4 --h-pillar 6

Run from this directory. The geometry is required on every subcommand: it both
identifies the cell and picks the output directory, so a run cannot mix two
configurations or leave results whose cell is unrecorded.

The sweep is resumable: points already in the store are not re-solved, so an
interrupted run picks up where it stopped.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import config
import store as store_mod
import sweep as sweep_mod

# Columns exported to the CSV, in this order. ``role`` and ``problems`` are
# kept because a flagged row is only useful if the flag survives the export.
CSV_COLUMNS = (
    "a_mm", "ratio", "h_pillar_mm",
    "phi_deg", "theta_deg", "d_mm",
    "phi_major_deg", "phi_minor_deg", "delta_phi_deg",
    "mag_major", "mag_minor", "axial_ratio",
    "residual_linear", "residual_relative",
    "recovered_angle_deg", "angle_offset_deg",
    "role", "problems",
)


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #

def write_csv(records, path: Path | str) -> Path:
    """
    Write the records to a CSV, one row per point.

    ``path`` is required: the CSV belongs in the configuration's output
    directory and this function is not the place that knows which one that is.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_COLUMNS)
        for record in records:
            row = []
            for column in CSV_COLUMNS:
                value = getattr(record, column)
                if column == "problems":
                    value = "; ".join(value)
                row.append(value)
            writer.writerow(row)

    return path


def print_table(records) -> None:
    """Print the store as a fixed-width table."""
    header = (
        f"{'phi':>6} {'theta':>6} {'d':>7} "
        f"{'phi_maj':>9} {'dphi':>8} "
        f"{'|r_u|':>7} {'|r_v|':>7} {'AR':>6} {'resid':>7} {'rec_ang':>8}  flag"
    )
    print(header)
    print("-" * len(header))

    for r in sorted(records, key=lambda r: (r.theta_deg, r.phi_deg)):
        flag = "!" if r.problems else ""
        print(
            f"{r.phi_deg:6.2f} {r.theta_deg:6.2f} {r.d_mm:7.3f} "
            f"{r.phi_major_deg:9.2f} {r.delta_phi_deg:8.2f} "
            f"{r.mag_major:7.3f} {r.mag_minor:7.3f} {r.axial_ratio:6.2f} "
            f"{r.residual_relative:7.4f} {r.recovered_angle_deg:8.2f}  {flag}"
        )


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #

def write_geometry(out_dir: Path, a_mm: float, ratio: float,
                   h_pillar_mm: float) -> Path:
    """
    Drop a small geometry.json next to the store.

    The directory name already says which cell this is, but a name is not
    readable by anything downstream. This file is what a later script reads to
    find out what the numbers in the store describe.
    """
    path = out_dir / config.GEOMETRY_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "a_mm": float(a_mm),
        "ratio": float(ratio),
        "h_pillar_mm": float(h_pillar_mm),
        "d_mm": config.port_distance_mm(h_pillar_mm),
        "f0_ghz": config.F0_GHZ,
        "lambda0_mm": config.LAMBDA0_MM,
        "p_ratio": config.P_RATIO,
        "h_base_mm": config.H_BASE_MM,
        "eps_r": config.EPS_R_TARGET,
        "space_fraction_of_lambda": config.SPACE_FRACTION_OF_LAMBDA,
        "space_reference_freq_ghz": config.SPACE_REFERENCE_FREQ_GHZ,
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")
    return path


def cmd_sweep(args) -> int:
    import plots
    from backend import open_backend

    out_dir = config.geometry_out_dir(args.a_mm, args.ratio, args.h_pillar,
                                      args.out_root)

    corner = args.corner
    if args.aperture is not None and args.focal is not None:
        corner = sweep_mod.corner_theta_deg(args.aperture, args.focal)

    points = sweep_mod.build_grid(
        phi_deg=args.phi, theta_deg=args.theta, corner_theta_deg=corner
    )
    print(f"{len(points)} points on the grid, {args.a_mm} mm / ratio "
          f"{args.ratio} / pillar {args.h_pillar} mm")
    print(f"out dir: {out_dir}")

    with open_backend(project=args.project, out_dir=out_dir,
                      phase_mode=args.phase_mode) as backend:
        result = sweep_mod.run_sweep(
            backend, points,
            a_mm=args.a_mm, ratio=args.ratio, h_pillar_mm=args.h_pillar,
            progress=not args.quiet,
        )

    records = result.records
    print(f"wrote {write_geometry(out_dir, args.a_mm, args.ratio, args.h_pillar)}")
    print(f"wrote {write_csv(records, out_dir / config.RESULTS_CSV_FILENAME)}")

    if not args.no_plots:
        for fn in (plots.plot_phase_delay, plots.plot_delta_phi,
                   plots.plot_delta_phi_shift):
            try:
                print(f"wrote {fn(records, out_dir)}")
            except ValueError as exc:
                print(f"  no plot: {exc}")

    return 0 if result.n_flagged == 0 else 1


def cmd_plot(args) -> int:
    import plots

    out_dir = config.geometry_out_dir(args.a_mm, args.ratio, args.h_pillar,
                                      args.out_root)
    records = store_mod.open_store(out_dir).records()
    if not records:
        print(f"the store in {out_dir} is empty; run `sweep` first")
        return 1

    for fn in (plots.plot_phase_delay, plots.plot_delta_phi,
               plots.plot_delta_phi_shift):
        try:
            print(f"wrote {fn(records, out_dir)}")
        except ValueError as exc:
            print(f"  no plot: {exc}")
    return 0


def cmd_show(args) -> int:
    out_dir = config.geometry_out_dir(args.a_mm, args.ratio, args.h_pillar,
                                      args.out_root)
    records = store_mod.open_store(out_dir).records()
    if not records:
        print(f"the store in {out_dir} is empty")
        return 1

    print(f"geometry: a={args.a_mm} ratio={args.ratio} "
          f"h_pillar={args.h_pillar}  ({out_dir})")
    print_table(records)
    for record in records:
        for problem in record.problems:
            print(f"  ! phi={record.phi_deg:g} theta={record.theta_deg:g}: {problem}")
    return 0


# --------------------------------------------------------------------------- #
# Argument parsing
# --------------------------------------------------------------------------- #

def add_geometry_arguments(parser: argparse.ArgumentParser) -> None:
    """
    The cell identity, required on every subcommand.

    Not optional and not defaulted: a run that does not say which cell it is
    measuring is a run whose numbers mean nothing, and the same three values
    also pick the output directory.
    """
    parser.add_argument("--a-mm", type=float, required=True,
                        help="pillar major semi-axis, mm")
    parser.add_argument("--ratio", type=float, required=True,
                        help="axis ratio a/b")
    parser.add_argument("--h-pillar", type=float, required=True,
                        help="pillar height, mm")
    parser.add_argument("--out-root", default=str(config.DEFAULT_OUT_ROOT),
                        help="parent of the per-configuration output directories")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aoi-analyzer",
        description="Angle-of-incidence sweep of one reflectarray cell.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_sweep = sub.add_parser("sweep", help="solve the grid and plot")
    p_sweep.set_defaults(func=cmd_sweep)
    add_geometry_arguments(p_sweep)
    p_sweep.add_argument("--project", default=None,
                         help="path to the .cst project")
    p_sweep.add_argument("--phi", type=float, nargs="+", default=None,
                         help="azimuth grid in degrees")
    p_sweep.add_argument("--theta", type=float, nargs="+", default=None,
                         help="polar grid in degrees")
    p_sweep.add_argument("--corner", type=float, default=None,
                         help="extra polar angle: the aperture corner cell")
    p_sweep.add_argument("--aperture", type=float, default=None,
                         help="aperture side D in mm, to compute the corner angle")
    p_sweep.add_argument("--focal", type=float, default=None,
                         help="focal length f in mm, to compute the corner angle")
    p_sweep.add_argument("--phase-mode", default="relative",
                         choices=("relative", "absolute"),
                         help="relative (default) keeps the dataset's reference")
    p_sweep.add_argument("--no-plots", action="store_true")
    p_sweep.add_argument("--quiet", action="store_true")

    p_plot = sub.add_parser("plot", help="re-plot from the store")
    p_plot.set_defaults(func=cmd_plot)
    add_geometry_arguments(p_plot)

    p_show = sub.add_parser("show", help="print the store as a table")
    p_show.set_defaults(func=cmd_show)
    add_geometry_arguments(p_show)

    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
