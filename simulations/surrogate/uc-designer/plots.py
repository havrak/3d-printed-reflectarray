"""
Figures for the unit-cell design study.

Produces the plots that answer what the tables cannot answer at a glance, in the
order they matter for the design decision:

    1. coverage per height       which heights can deliver what, and where the gaps are
    2. sensitivity vs a          whether steep regions are usable at all
    3. sigma vs a and ratio      where the model is thin, i.e. where more sims help
    4. lookup quality            uncertainty and sensitivity across the phase range

Saved as PDF next to the run directory so they can go into the thesis directly.

Usage
-----
    python plots.py --dir path/to/run
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config


def _plt():
    """Import matplotlib lazily, with a non-interactive backend."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def load_grid(run_dir: Path) -> dict[str, np.ndarray]:
    path = run_dir / config.GRID_FILENAME
    if not path.is_file():
        raise FileNotFoundError(f"grid not found: {path}; run grid.py first")
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with open(path, "r", encoding="utf-8", newline="") as fh:
        raw = list(csv.DictReader(fh))
    rows = []
    for row in raw:
        parsed = {}
        for key, value in row.items():
            try:
                parsed[key] = float(value)
            except (TypeError, ValueError):
                parsed[key] = value
        rows.append(parsed)
    return rows


# --------------------------------------------------------------------------- #
# 1. Coverage per height
# --------------------------------------------------------------------------- #

def plot_coverage(rows: list[dict], out_path: Path) -> None:
    """
    Horizontal bars, one row per height, showing the achievable phase intervals.

    This is the figure that answers the architecture question: whether a single
    height spans the range, and if not, which heights fill which gaps.
    """
    if not rows:
        return
    plt = _plt()

    heights = sorted({r["h_mm"] for r in rows})
    fig, ax = plt.subplots(figsize=(9, 0.28 * len(heights) + 1.5))

    for i, h in enumerate(heights):
        for r in rows:
            if r["h_mm"] != h or r["phi_lo"] == "":
                continue
            ax.barh(i, r["phi_hi"] - r["phi_lo"], left=r["phi_lo"],
                    height=0.7, color="tab:blue", alpha=0.8)

    ax.set_yticks(range(len(heights)))
    ax.set_yticklabels([f"{h:.1f}" for h in heights], fontsize=7)
    ax.set_xlim(0, 360)
    ax.set_xlabel("achievable phase (deg)")
    ax.set_ylabel("pillar height (mm)")
    ax.set_title("Phase coverage per height")
    ax.grid(axis="x", alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    print(f"wrote {out_path}")


# --------------------------------------------------------------------------- #
# 2. Sensitivity versus a
# --------------------------------------------------------------------------- #

def plot_sensitivity(grid: dict, out_path: Path) -> None:
    """
    Offset sensitivity against the tuning variable, for each height.

    The comparison that decides whether steep regions are usable is between
    d(dphi)/da and d(phi_major)/da. If the offset is much flatter than the phase,
    a steep phase region costs gain but preserves polarisation, and can be used.
    """
    if "sens_dphi" not in grid:
        return
    plt = _plt()

    a_values = grid["a_values"]
    h_values = grid["h_values"]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharex=True)

    for key, ax, label in (
        ("d_dphi_da", axes[0], "d(Δφ)/da  (deg/mm)"),
        ("d_phi_da", axes[1], "d(φ_major)/da  (deg/mm)"),
    ):
        field = grid[key]
        for i in range(0, len(h_values), max(1, len(h_values) // 8)):
            profile = np.nanmedian(np.abs(field[i]), axis=1)
            ax.plot(a_values, profile, lw=1, alpha=0.8,
                    label=f"H={h_values[i]:.1f}")

        ax.set_yscale("log")
        ax.set_xlabel("a (mm)")
        ax.set_ylabel(label)
        ax.grid(alpha=0.3)

    axes[0].set_title("Offset sensitivity (breaks polarisation)")
    axes[1].set_title("Phase sensitivity (costs gain only)")
    axes[0].legend(fontsize=6, ncol=2)

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    print(f"wrote {out_path}")


# --------------------------------------------------------------------------- #
# 3. Uncertainty maps
# --------------------------------------------------------------------------- #

def plot_uncertainty(grid: dict, out_path: Path) -> None:
    """
    Ensemble spread against a and ratio, at the median height.

    Large spread marks where the model is extrapolating. That is the map that
    says where additional simulations would buy something, as distinct from
    where the physics simply does not cooperate.
    """
    plt = _plt()

    h_values = grid["h_values"]
    i = len(h_values) // 2

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))

    for ax, key, title in (
        (axes[0], "sigma_dphi", f"σ(Δφ) at H={h_values[i]:.1f} mm (deg)"),
        (axes[1], "sens_dphi", f"systematic offset sens at H={h_values[i]:.1f} mm (deg)"),
    ):
        field = grid[key][i].T   # transpose so ratio is on y
        im = ax.imshow(
            field, origin="lower", aspect="auto",
            extent=[grid["a_values"][0], grid["a_values"][-1],
                    grid["ratio_values"][0], grid["ratio_values"][-1]],
            vmin=0,
        )
        ax.set_xlabel("a (mm)")
        ax.set_ylabel("ratio")
        ax.set_title(title, fontsize=9)
        fig.colorbar(im, ax=ax)

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    print(f"wrote {out_path}")


# --------------------------------------------------------------------------- #
# 4. Lookup quality
# --------------------------------------------------------------------------- #

def plot_lookup(rows: list[dict], out_path: Path) -> None:
    """
    Uncertainty and sensitivity across the phase range.

    If either rises towards the ends, those phases are served by less reliable
    geometries, which is worth knowing before those elements are placed at the
    array edge where the illumination is weakest.
    """
    found = [r for r in rows if r.get("found") == 1]
    if not found:
        return
    plt = _plt()

    phi = np.array([r["phi_target_deg"] for r in found])
    sigma = np.array([r["sigma_dphi_deg"] for r in found])
    sens = np.array([r["sens_dphi_deg"] for r in found])
    ncand = np.array([r["n_candidates"] for r in found])

    fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True)

    axes[0].plot(phi, sigma, ".", ms=3)
    axes[0].set_ylabel("σ(Δφ) (deg)")
    axes[0].axhline(config.SIGMA_DPHI_MAX_DEG, ls="--", c="r", lw=1)

    axes[1].plot(phi, sens, ".", ms=3, color="tab:orange")
    axes[1].set_ylabel("offset sens (deg)")
    axes[1].axhline(config.SENS_DPHI_MAX_DEG, ls="--", c="r", lw=1)

    axes[2].plot(phi, ncand, ".", ms=3, color="tab:green")
    axes[2].set_ylabel("candidates per phase")
    axes[2].set_xlabel("target phase (deg)")

    for ax in axes:
        ax.grid(alpha=0.3)
        ax.set_xlim(0, 360)

    axes[0].set_title("Lookup table quality across the phase range", fontsize=10)

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    print(f"wrote {out_path}")


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=config.DEFAULT_RUN_DIR)
    args = parser.parse_args(argv)

    run_dir = args.dir.resolve()
    grid = load_grid(run_dir)

    coverage = read_csv(run_dir / config.COVERAGE_FILENAME)
    lookup = read_csv(run_dir / config.LOOKUP_FILENAME)

    plot_coverage(coverage, run_dir / "uc_coverage.pdf")
    plot_sensitivity(grid, run_dir / "uc_sensitivity.pdf")
    plot_uncertainty(grid, run_dir / "uc_uncertainty.pdf")

    if lookup:
        plot_lookup(lookup, run_dir / "uc_lookup.pdf")
    else:
        print("note: no lookup table found, skipping uc_lookup.pdf")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
