"""
Figures for the unit-cell design study.

Produces every figure the design decision needs, in one run:

    1. coverage per height        which heights can deliver what, where the gaps are
    2. sensitivity vs a           whether steep regions are usable at all
    3. uncertainty maps           where the model is thin, and what the bias costs
    4. lookup quality             uncertainty and sensitivity across the phase range
    5. sensitivity vs ratio       process tolerance against elongation
    6. ratio utilisation          which elongations actually survive the filters

All six are always written; there is no per-plot switch, because a partial set of
figures is not useful for the design decision and a missing file is easy to
mistake for a failed run.

Saved as PDF so they can go into the thesis directly.

Usage
-----
    python plots.py --dir path/to/run
    python plots.py --dir path/to/run --out figures/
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
    plt = _plt()

    heights = sorted({r["h_mm"] for r in rows}) if rows else []
    if not heights:
        print("  note: no coverage data; skipping uc_coverage.pdf")
        return

    fig, ax = plt.subplots(figsize=(9, 0.28 * len(heights) + 1.5))

    for i, h in enumerate(heights):
        for r in rows:
            if r["h_mm"] != h or r["phi_lo"] == "":
                continue
            ax.barh(i, r["phi_hi"] - r["phi_lo"], left=r["phi_lo"],
                    height=0.7, color="tab:blue", alpha=0.8)

    ax.set_yticks(range(len(heights)))
    ax.set_yticklabels([f"{h:.1f}" for h in heights], fontsize=7)
    ax.set_xlim(left=0)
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
    Process sensitivity against the tuning variable, for each height.

    Plots the actual sensitivity in DEGREES, not the raw derivative. The two are
    related by the printer bias:

        sens = |d(phi)/da| * delta_a + |d(phi)/db| * delta_b

    Plotting the derivative instead was misleading: a derivative of 200 deg/mm
    reads as an alarming number, but at delta = 10 um it corresponds to only 2
    degrees of actual sensitivity, which passes the filter comfortably. The
    threshold lines are in degrees, so they only make sense against the
    sensitivity.

    The comparison that decides whether steep regions are usable is between
    sens_dphi and sens_phi. If the offset is much flatter than the phase, a steep
    phase region costs gain but preserves polarisation, and can be used.
    """
    if "bias_tol" not in grid:
        print("  note: no sensitivities; skipping uc_sensitivity.pdf")
        return
    plt = _plt()

    a_values = grid["a_values"]
    h_values = grid["h_values"]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharex=True)

    # Offset tolerance in um, which reads directly against a measured printer
    # number. Larger is better, so the floor is a lower bound rather than a
    # ceiling.
    field = grid["bias_tol"] * 1000.0
    for i in range(0, len(h_values), max(1, len(h_values) // 8)):
        row = field[i]
        if not np.any(np.isfinite(row)):
            continue
        profile = np.nanmedian(row, axis=1)
        axes[0].plot(a_values, profile, lw=1, alpha=0.8,
                     label=f"H={h_values[i]:.1f}")

    axes[0].axhline(config.BIAS_TOL_MIN_MM * 1000, ls="--", c="r", lw=1.2,
                    label=f"floor {config.BIAS_TOL_MIN_MM * 1000:.0f} um")
    axes[0].set_yscale("log")
    axes[0].set_xlabel("a (mm)")
    axes[0].set_ylabel("tolerated bias (um)")
    axes[0].set_title("Printer tolerance absorbed (higher is better)")
    axes[0].grid(alpha=0.3)
    axes[0].legend(fontsize=6, ncol=2)

    field = grid["sens_phi"]
    for i in range(0, len(h_values), max(1, len(h_values) // 8)):
        row = field[i]
        if not np.any(np.isfinite(row)):
            continue
        profile = np.nanmedian(row, axis=1)
        axes[1].plot(a_values, profile, lw=1, alpha=0.8,
                     label=f"H={h_values[i]:.1f}")

    axes[1].axhline(config.SENS_PHI_MAX_DEG, ls="--", c="r", lw=1.2,
                    label=f"limit {config.SENS_PHI_MAX_DEG:.0f}")
    axes[1].set_xlabel("a (mm)")
    axes[1].set_ylabel("phase sensitivity (deg)")
    axes[1].set_title("Phase sensitivity at the assumed bias")
    axes[1].grid(alpha=0.3)
    axes[1].set_ylim(bottom=0, top=10)
    axes[1].legend(fontsize=6, ncol=2)

    fig.suptitle(
            f"Process tolerance along the tuning variable   "
            f"(assumed bias {config.DELTA_A_BIAS_MM * 1000:.0f} um)",
            fontsize=10,
            )

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    print(f"wrote {out_path}")


# --------------------------------------------------------------------------- #
# 3. Uncertainty maps
# --------------------------------------------------------------------------- #

def plot_uncertainty(grid: dict, out_path: Path) -> None:
    """
    The two error sources against a and ratio, at the median height.

    Left: the ensemble spread on the offset. Large spread marks where the model
    is extrapolating. That is the map that says where additional simulations
    would buy something, as distinct from where the physics simply does not
    cooperate.

    Right: the change in the offset caused by the assumed printer bias, in
    degrees, restricted to cells that actually meet the Δφ = 90 degree
    condition. This is the question the design asks — a cell that does not
    deliver the offset is not a candidate, so its tolerance is irrelevant. The
    colour scale is pinned to the limit, so anything reading near the top of the
    scale fails.

    Both panels are error magnitudes, so bright is bad in both. That is worth
    stating in the caption, because the previous version plotted the tolerated
    bias on the right, where bright meant good.
    """
    from coverage import filter_stages

    if "bias_tol" not in grid:
        print("  note: no sensitivities; skipping uc_uncertainty.pdf")
        return
    plt = _plt()

    h_values = grid["h_values"]
    i = len(h_values) // 2
    stages = filter_stages(grid, i)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))

    panels = (
            (axes[0], grid["sigma_dphi"][i], stages["valid"], None,
             f"model spread σ(Δφ) at H={h_values[i]:.1f} mm (deg)"),
            (axes[1], grid["sens_dphi"][i], stages["dphi"],
             config.SENS_DPHI_MAX_DEG,
             f"Δφ shift at {config.DELTA_A_BIAS_MM * 1000:.0f} um bias, "
             f"Δφ=90 deg cells (deg)"),
            )

    for ax, raw, mask, vmax, title in panels:
        field = np.where(mask, raw, np.nan).T   # transpose so ratio is on y
        im = ax.imshow(
                field, origin="lower", aspect="auto",
                extent=[grid["a_values"][0], grid["a_values"][-1],
                        grid["ratio_values"][0], grid["ratio_values"][-1]],
                vmin=0, vmax=vmax,
                )
        ax.set_xlabel("a (mm)")
        ax.set_ylabel("ratio")
        ax.set_title(title, fontsize=9)
        fig.colorbar(im, ax=ax)

    shown = np.count_nonzero(stages["dphi"])
    print(f"  {shown} of {np.count_nonzero(stages['valid'])} cells meet "
          f"Δφ={config.DPHI_TARGET:.0f} deg at H={h_values[i]:.1f} mm")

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
        print("  note: no lookup data; skipping uc_lookup.pdf")
        return
    plt = _plt()

    phi = np.array([r["phi_target_deg"] for r in found])
    sigma = np.array([r["sigma_dphi_deg"] for r in found])
    sens = np.array([r["bias_tol_um"] for r in found])
    ncand = np.array([r["n_candidates"] for r in found])

    fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True)

    axes[0].plot(phi, sigma, ".", ms=3)
    axes[0].set_ylabel("σ(Δφ) (deg)")
    axes[0].axhline(config.SIGMA_DPHI_MAX_DEG, ls="--", c="r", lw=1)

    axes[1].plot(phi, sens, ".", ms=3, color="tab:orange")
    axes[1].set_ylabel("tolerated bias (um)")
    axes[1].axhline(config.BIAS_TOL_MIN_MM * 1000, ls="--", c="r", lw=1)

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
# 5. Sensitivity versus ratio
# --------------------------------------------------------------------------- #

def plot_sensitivity_vs_ratio(grid: dict, out_path: Path) -> None:
    """
    Process sensitivity against elongation, one line per height.

    Two panels sharing the ratio axis: the offset sensitivity that breaks
    polarisation, and the phase sensitivity that only costs gain.

    Sensitivity rises with ratio because b = a/ratio shrinks, so a fixed absolute
    printer tolerance is a larger relative change in the minor axis. That is the
    mechanism that makes elongated cells fragile, and it is geometric rather than
    a model artefact.
    """
    plt = _plt()

    reduced = reduce_over_ratio(grid, ("bias_tol", "sens_phi"))
    ratio_values = grid["ratio_values"]
    h_values = grid["h_values"]

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharex=True)

    # Thin the height lines so the figure stays readable; the trend is the point.
    step = max(1, len(h_values) // 10)

    for i in range(0, len(h_values), step):
        label = f"H={h_values[i]:.1f}"
        axes[0].plot(ratio_values, reduced["bias_tol"][i] * 1000.0, lw=1,
                     alpha=0.8, label=label)
        axes[1].plot(ratio_values, reduced["sens_phi"][i], lw=1, alpha=0.8)

    axes[0].axhline(config.BIAS_TOL_MIN_MM * 1000, ls="--", c="r", lw=1.2,
                    label=f"floor {config.BIAS_TOL_MIN_MM * 1000:.0f} um")
    axes[0].set_ylabel("tolerated bias (um)")
    axes[0].set_title("Printer tolerance vs ratio\n(higher is better)")
    # axes[0].set_yscale("log")
    axes[0].set_ylim(bottom=0, top=30)
    axes[0].legend(fontsize=6, ncol=2)

    axes[1].axhline(config.SENS_PHI_MAX_DEG, ls="--", c="r", lw=1.2,
                    label=f"limit {config.SENS_PHI_MAX_DEG:.1f}")
    axes[1].set_ylabel("phase sensitivity (deg)")
    axes[1].set_title("Phase sensitivity vs ratio\n(lower is better)")
    axes[1].legend(fontsize=6)
    axes[1].set_ylim(bottom=0, top=15)


    for ax in axes:
        ax.grid(alpha=0.3)
        ax.set_xlabel("ratio  a/b")
        ax.set_xlim(ratio_values[0], ratio_values[-1])

    fig.suptitle(
            f"Process sensitivity across elongation   "
            f"(bias {config.DELTA_A_BIAS_MM * 1000:.0f} um)",
            fontsize=10,
            )

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    print(f"wrote {out_path}")


# --------------------------------------------------------------------------- #
# 6. Ratio utilisation
# --------------------------------------------------------------------------- #

def plot_ratio_utilisation(grid: dict, out_path: Path) -> None:
    """
    Where in the ratio range the surviving candidates come from.

    A survival count alone is ambiguous: a low count at high ratio could mean the
    geometry is rejected, or that few points were ever proposed there. Plotting
    the offset-passing population, the final survivors, and their ratio against
    each other separates those.
    """
    from coverage import filter_stages

    plt = _plt()

    ratio_values = grid["ratio_values"]
    h_values = grid["h_values"]
    a_values = grid["a_values"]

    _, R = np.meshgrid(a_values, ratio_values, indexing="ij")

    n_dphi = np.zeros(len(ratio_values))
    n_final = np.zeros(len(ratio_values))

    for i in range(len(h_values)):
        stages = filter_stages(grid, i)
        for j in range(len(ratio_values)):
            col = np.isclose(R, ratio_values[j])
            n_dphi[j] += np.count_nonzero(stages["dphi"] & col)
            n_final[j] += np.count_nonzero(stages["mag"] & col)

    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    ax.plot(ratio_values, n_dphi, "-", lw=1.6, label="passes dphi = 90")
    ax.plot(ratio_values, n_final, "-", lw=1.6, label="survives all filters")
    ax.set_yscale("log")
    ax.set_xlabel("ratio  a/b")
    ax.set_ylabel("grid points (log)")
    ax.set_title("Ratio utilisation, pooled over all heights")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower right")

    # The fraction surviving says whether a ratio is being rejected rather than
    # merely under-proposed.
    ax2 = ax.twinx()
    with np.errstate(divide="ignore", invalid="ignore"):
        frac = np.where(n_dphi > 0, 100.0 * n_final / n_dphi, np.nan)
    ax2.plot(ratio_values, frac, ":", c="grey", lw=1.4)
    ax2.set_ylabel("survivors / dphi-passing (%)", color="grey")
    ax2.set_ylim(0, 100)

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    print(f"wrote {out_path}")


# --------------------------------------------------------------------------- #
# Reduction helper, shared by the ratio plots
# --------------------------------------------------------------------------- #

def reduce_over_ratio(
        grid: dict[str, np.ndarray],
        keys: tuple[str, ...],
        ) -> dict[str, np.ndarray]:
    """
    Collapse the `a` axis, leaving one value per (height, ratio).

    The median is used rather than the mean because sensitivity has a long tail
    near resonance, and a mean would be dominated by a handful of steep points
    the coverage filters reject anyway.

    Only points satisfying the offset condition are reduced, because that is the
    population the design draws from. A median over the whole grid would include
    the low-ratio region where dphi never reaches 90 and which is therefore
    irrelevant.
    """
    from coverage import filter_stages

    h_values = grid["h_values"]
    ratio_values = grid["ratio_values"]

    out = {key: np.full((len(h_values), len(ratio_values)), np.nan)
           for key in keys}

    for i in range(len(h_values)):
        mask = filter_stages(grid, i)["dphi"]
        if not np.any(mask):
            continue

        for key in keys:
            field = grid[key][i].astype(np.float64)
            field = np.where(mask, field, np.nan)

            for j in range(len(ratio_values)):
                column = field[:, j]
                finite = column[np.isfinite(column)]
                if finite.size:
                    out[key][i, j] = np.median(finite)

    return out


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=config.DEFAULT_RUN_DIR,
                        help="run directory holding the grid and CSVs")
    parser.add_argument("--out", type=Path, default=None,
                        help="output directory for the figures; "
                        "default is the run directory")
    args = parser.parse_args(argv)

    run_dir = args.dir.resolve()
    out_dir = args.out.resolve() if args.out else run_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    grid = load_grid(run_dir)
    coverage = read_csv(run_dir / config.COVERAGE_FILENAME)
    lookup = read_csv(run_dir / config.LOOKUP_FILENAME)

    print(f"run dir  : {run_dir}")
    print(f"out dir  : {out_dir}")

    if "bias_tol" not in grid:
        print("error: sensitivities missing; run sensitivity.py first")
        return 1

    plot_coverage(coverage, out_dir / "uc_coverage.pdf")
    plot_sensitivity(grid, out_dir / "uc_sensitivity.pdf")
    plot_uncertainty(grid, out_dir / "uc_uncertainty.pdf")
    plot_lookup(lookup, out_dir / "uc_lookup.pdf")
    plot_sensitivity_vs_ratio(grid, out_dir / "uc_sensitivity_vs_ratio.pdf")
    plot_ratio_utilisation(grid, out_dir / "uc_ratio_utilisation.pdf")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
