"""
Process-sensitivity diagnostics.

The question this answers is not whether the model is confident, but how much the
finished element moves when the printer makes it slightly wrong. Two quantities
carry that, and they are separate:

    sens_dphi   change in the inter-axis offset for a systematic bias. This is
                the one that matters: an offset error degrades the axial ratio,
                which is what ruins an LP-to-CP design.
    sens_phi    change in the phase delay. A phase error shifts the beam and
                costs gain, but leaves the polarisation intact.

Both are already computed by sensitivity.py and stored in the grid. This module
reduces them over the ratio axis so the trend with elongation is visible, which
the pooled sensitivity summary cannot show: a single median over the whole grid
hides whether the high-ratio configurations the coverage search depends on are
fragile.

Why ratio, and why b
--------------------
Sensitivity rises with ratio for a structural reason: b = a/ratio shrinks, so a
fixed absolute printer tolerance becomes a larger relative change in the minor
axis. The third panel therefore plots b alongside, so the two can be read
together.

Usage
-----
    python diagnostics.py --dir path/to/run
    python diagnostics.py --dir path/to/run --out my_figure.pdf
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from coverage import filter_stages
from sensitivity import load_grid


# --------------------------------------------------------------------------- #
# Reduction
# --------------------------------------------------------------------------- #

def reduce_over_ratio(
    grid: dict[str, np.ndarray],
    keys: tuple[str, ...],
    only_offset_passing: bool = True,
) -> dict[str, np.ndarray]:
    """
    Collapse the `a` axis, leaving one value per (height, ratio).

    The median is used rather than the mean because sensitivity has a long tail
    near resonance, and a mean would be dominated by a handful of steep points
    the coverage filters reject anyway.

    `only_offset_passing` restricts the reduction to points satisfying the offset
    condition, which is the population the design actually draws from. A median
    over the whole grid would include the low-ratio region where dphi never
    reaches 90 and which is therefore irrelevant to the design.
    """
    h_values = grid["h_values"]
    ratio_values = grid["ratio_values"]

    out = {key: np.full((len(h_values), len(ratio_values)), np.nan)
           for key in keys}

    for i in range(len(h_values)):
        mask = (filter_stages(grid, i)["dphi"] if only_offset_passing
                else np.isfinite(grid["phi_major"][i]))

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


def minor_axis_profile(grid: dict[str, np.ndarray]) -> np.ndarray:
    """
    Typical semi-minor axis b = a/ratio at each ratio, mm.

    Reduced by the median over `a`, matching how the sensitivity fields are
    reduced, so the two panels are directly comparable.
    """
    a_values = grid["a_values"]
    ratio_values = grid["ratio_values"]
    A, R = np.meshgrid(a_values, ratio_values, indexing="ij")
    with np.errstate(divide="ignore", invalid="ignore"):
        b = A / R
    return np.median(b, axis=0)


# --------------------------------------------------------------------------- #
# Plots
# --------------------------------------------------------------------------- #

def plot_sensitivity_vs_ratio(
    grid: dict[str, np.ndarray],
    out_path: Path,
) -> None:
    """
    Sensitivity against elongation, one line per height.

    Three panels sharing the ratio axis: the offset sensitivity that breaks
    polarisation, the phase sensitivity that only costs gain, and the minor axis
    that explains the trend. Each height is a separate line because whether the
    high-ratio end is usable can differ between the heights the coverage search
    selected.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    reduced = reduce_over_ratio(grid, ("sens_dphi", "sens_phi"))
    ratio_values = grid["ratio_values"]
    h_values = grid["h_values"]
    b_mm = minor_axis_profile(grid)

    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharex=True)

    # Thin the height lines so the figure stays readable; the trend is the point.
    step = max(1, len(h_values) // 10)

    for i in range(0, len(h_values), step):
        label = f"H={h_values[i]:.1f}"
        axes[0].plot(ratio_values, reduced["sens_dphi"][i], lw=1, alpha=0.8,
                     label=label)
        axes[1].plot(ratio_values, reduced["sens_phi"][i], lw=1, alpha=0.8)

    axes[0].axhline(config.SENS_DPHI_MAX_DEG, ls="--", c="r", lw=1.2,
                    label=f"limit {config.SENS_DPHI_MAX_DEG:.1f}")
    axes[0].set_ylabel("offset sensitivity (deg)")
    axes[0].set_title("Offset sensitivity vs ratio\n(breaks polarisation)")
    axes[0].legend(fontsize=6, ncol=2)

    axes[1].axhline(config.SENS_PHI_MAX_DEG, ls="--", c="r", lw=1.2,
                    label=f"limit {config.SENS_PHI_MAX_DEG:.1f}")
    axes[1].set_ylabel("phase sensitivity (deg)")
    axes[1].set_title("Phase sensitivity vs ratio\n(costs gain only)")
    axes[1].legend(fontsize=6)

    axes[2].plot(ratio_values, b_mm, lw=1.5, c="k")
    axes[2].axhline(config.B_MIN_MM, ls="--", c="r", lw=1.2,
                    label=f"B_MIN {config.B_MIN_MM:.2f}")
    axes[2].set_ylabel("semi-minor axis b (mm)")
    axes[2].set_title("Minor axis vs ratio\n(explains the trend)")
    axes[2].legend(fontsize=6)

    for ax in axes:
        ax.grid(alpha=0.3)
        ax.set_xlabel("ratio  a/b")
        ax.set_yscale("log")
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


def plot_ratio_utilisation(
    grid: dict[str, np.ndarray],
    out_path: Path,
) -> None:
    """
    Where in the ratio range the surviving candidates come from.

    A survival count alone is ambiguous: a low count at high ratio could mean the
    geometry is rejected, or that few points were ever proposed there. Plotting
    the offset-passing population, the final survivors, and their ratio against
    each other separates those.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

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

    # The fraction surviving is the number that says whether a ratio is being
    # rejected rather than merely under-proposed.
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
# Entry point
# --------------------------------------------------------------------------- #

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--dir", type=Path, default=config.DEFAULT_RUN_DIR)
    parser.add_argument("--out", type=Path, default=None,
                        help="sensitivity figure path; default beside the grid")
    parser.add_argument("--no-utilisation", action="store_true",
                        help="skip the ratio utilisation figure")
    args = parser.parse_args(argv)

    run_dir = args.dir.resolve()
    grid = load_grid(run_dir)

    if "sens_dphi" not in grid:
        print("error: sensitivities missing; run sensitivity.py first")
        return 1

    print(f"grid     : {len(grid['h_values'])} heights, "
          f"{len(grid['a_values'])} a-values, "
          f"{len(grid['ratio_values'])} ratio-values")
    print(f"ratio    : {grid['ratio_values'][0]:.2f} … "
          f"{grid['ratio_values'][-1]:.2f}")
    print(f"bias     : {config.DELTA_A_BIAS_MM * 1000:.0f} um on both semi-axes")
    print(f"limits   : sens_dphi <= {config.SENS_DPHI_MAX_DEG:.1f} deg, "
          f"sens_phi <= {config.SENS_PHI_MAX_DEG:.1f} deg")

    out_path = args.out or (run_dir / "uc_sensitivity_vs_ratio.pdf")
    plot_sensitivity_vs_ratio(grid, out_path)

    if not args.no_utilisation:
        plot_ratio_utilisation(grid, run_dir / "uc_ratio_utilisation.pdf")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

