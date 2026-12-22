#!/usr/bin/env python3
"""Generate schematic PPWG diagonal-supercell cutout figures for the thesis."""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Ellipse, Patch, Polygon, Rectangle

OUT_DIR = Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)

P = 4.0          # mm, 0.4 lambda0 at 30 GHz
A = 1.5          # semi-major axis, mm (representative geometry)
B = 0.75         # semi-minor axis, mm
D = P / math.sqrt(2.0)
WALL_PERIOD = P * math.sqrt(2.0)
N_PERIODS = 2
LONG = N_PERIODS * WALL_PERIOD

BLUE = "#4C78A8"
DARK_BLUE = "#1f3b57"
GHOST = "#b8c4d0"
GRID = "#d9dee4"
ORANGE = "#E76F51"
FILL = "#F4A261"
RED = "#c0392b"


def rot_uv_to_xy(u: float, v: float) -> tuple[float, float]:
    return ((u + v) / math.sqrt(2.0), (u - v) / math.sqrt(2.0))


def add_ellipse(ax, center, *, ghost=False, clip=None, zorder=3):
    e = Ellipse(
        center,
        width=2 * A,
        height=2 * B,
        angle=45,
        facecolor=(GHOST if ghost else BLUE),
        edgecolor=(GHOST if ghost else DARK_BLUE),
        lw=(0.45 if ghost else 0.7),
        alpha=(0.35 if ghost else 0.88),
        zorder=zorder,
    )
    ax.add_patch(e)
    if clip is not None:
        e.set_clip_path(clip)
    return e


def draw_figure(mode: str) -> None:
    assert mode in {"major", "minor"}
    fig, ax = plt.subplots(figsize=(7.0, 6.9))
    ax.set_aspect("equal")
    ax.set_xlim(-8.2, 8.2)
    ax.set_ylim(-8.2, 8.2)
    ax.axis("off")

    # ---- lattice ---------------------------------------------------------
    if mode == "major":
        dx, dy = -P / 4.0, -P / 4.0
    else:
        dx, dy = -P / 4.0, P / 4.0

    centers = []
    for m in range(-4, 5):
        for n in range(-4, 5):
            cx, cy = m * P + dx, n * P + dy
            if abs(cx) > 8.6 or abs(cy) > 8.6:
                continue
            centers.append((cx, cy))
            ax.add_patch(
                Rectangle(
                    (cx - P / 2, cy - P / 2),
                    P,
                    P,
                    fill=False,
                    edgecolor=GRID,
                    lw=0.6,
                    zorder=1,
                )
            )

    # ---- sample strip ----------------------------------------------------
    if mode == "major":
        # strip between u = -d/2 and u = +d/2, finite along v
        corners_uv = [
            (-D / 2, -LONG / 2),
            (D / 2, -LONG / 2),
            (D / 2, LONG / 2),
            (-D / 2, LONG / 2),
        ]
        e_dir = (1.0 / math.sqrt(2.0), 1.0 / math.sqrt(2.0))  # u
        wall_dir = (1.0 / math.sqrt(2.0), -1.0 / math.sqrt(2.0))  # v
    else:
        # strip between v = -d/2 and v = +d/2, finite along u
        corners_uv = [
            (-LONG / 2, -D / 2),
            (LONG / 2, -D / 2),
            (LONG / 2, D / 2),
            (-LONG / 2, D / 2),
        ]
        e_dir = (1.0 / math.sqrt(2.0), -1.0 / math.sqrt(2.0))  # v
        wall_dir = (1.0 / math.sqrt(2.0), 1.0 / math.sqrt(2.0))  # u

    corners_xy = [rot_uv_to_xy(u, v) for u, v in corners_uv]
    sample_poly = Polygon(
        corners_xy,
        closed=True,
        facecolor=FILL,
        edgecolor="none",
        alpha=0.16,
        zorder=2,
    )
    ax.add_patch(sample_poly)
    sample_clip = Polygon(corners_xy, closed=True, facecolor="none", edgecolor="none")
    ax.add_patch(sample_clip)

    # ghost pillars everywhere, then solid clipped pillars inside the coupon
    for cx, cy in centers:
        add_ellipse(ax, (cx, cy), ghost=True, zorder=2.5)
    for cx, cy in centers:
        add_ellipse(ax, (cx, cy), clip=sample_clip, zorder=4)

    # walls: the two sides of the strip parallel to the wall direction
    if mode == "major":
        wall_lines = []
        for sign in (-1, 1):
            u = sign * D / 2
            p0 = rot_uv_to_xy(u, -LONG / 2 - 0.6)
            p1 = rot_uv_to_xy(u, LONG / 2 + 0.6)
            wall_lines.append((p0, p1))
        open_lines = []
        for sign in (-1, 1):
            v = sign * LONG / 2
            p0 = rot_uv_to_xy(-D / 2, v)
            p1 = rot_uv_to_xy(D / 2, v)
            open_lines.append((p0, p1))
    else:
        wall_lines = []
        for sign in (-1, 1):
            v = sign * D / 2
            p0 = rot_uv_to_xy(-LONG / 2 - 0.6, v)
            p1 = rot_uv_to_xy(LONG / 2 + 0.6, v)
            wall_lines.append((p0, p1))
        open_lines = []
        for sign in (-1, 1):
            u = sign * LONG / 2
            p0 = rot_uv_to_xy(u, -D / 2)
            p1 = rot_uv_to_xy(u, D / 2)
            open_lines.append((p0, p1))

    for p0, p1 in wall_lines:
        ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color="black", lw=2.2, zorder=6)
    for p0, p1 in open_lines:
        ax.plot(
            [p0[0], p1[0]],
            [p0[1], p1[1]],
            color=ORANGE,
            lw=1.2,
            ls=(0, (4, 3)),
            zorder=6,
        )

    # ---- E arrow ---------------------------------------------------------
    ax.annotate(
        "",
        xy=(2.7 * e_dir[0], 2.7 * e_dir[1]),
        xytext=(-2.7 * e_dir[0], -2.7 * e_dir[1]),
        arrowprops=dict(arrowstyle="<->", color=RED, lw=2.0, shrinkA=0, shrinkB=0),
        zorder=10,
    )
    ax.text(
        3.1 * e_dir[0],
        3.1 * e_dir[1],
        r"$\mathbf{E}_{\rm TEM}$",
        color=RED,
        fontsize=11,
        ha="center",
        va="center",
        zorder=11,
    )

    # half-pillar callout: use a cell centre that lies on a wall
    if mode == "major":
        target = (-1.0, -1.0)  # u=-d/2, v=0
        text_xy = (1.9, -4.8)
    else:
        target = (-1.0, 1.0)  # v=-d/2, u=0
        text_xy = (1.9, 4.8)
    ax.annotate(
        "half-pillar at wall;\nPEC wall completes it",
        xy=target,
        xytext=text_xy,
        fontsize=8.0,
        color=DARK_BLUE,
        ha="left" if mode == "major" else "left",
        va="center",
        arrowprops=dict(arrowstyle="->", color=DARK_BLUE, lw=0.8, shrinkA=2, shrinkB=2),
        zorder=12,
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#9bb7d4", alpha=0.9, lw=0.6),
    )

    # open-side callout
    if mode == "major":
        open_tip = rot_uv_to_xy(0, LONG / 2)
        open_text = (5.8, -6.6)
    else:
        open_tip = rot_uv_to_xy(LONG / 2, 0)
        open_text = (5.8, 6.6)
    ax.annotate(
        "open side\n(not a mirror)",
        xy=open_tip,
        xytext=open_text,
        fontsize=8.0,
        color=ORANGE,
        ha="center",
        va="center",
        arrowprops=dict(arrowstyle="->", color=ORANGE, lw=0.8, shrinkA=2, shrinkB=2),
        zorder=12,
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=ORANGE, alpha=0.9, lw=0.6),
    )

    # title / parameter box
    if mode == "major":
        title = r"Major-axis mode (top view): $\mathbf{E}\parallel u$, PEC walls $\parallel v$"
    else:
        title = r"Minor-axis mode (top view): $\mathbf{E}\parallel v$, PEC walls $\parallel u$"
    ax.set_title(title, fontsize=10.5, pad=8)
    ax.text(
        -7.9,
        7.6,
        f"$P={P:g}$ mm,  $d=P/\\sqrt{{2}}={D:.2f}$ mm\n"
        f"wall period $P\\sqrt{{2}}={WALL_PERIOD:.2f}$ mm,  $N={N_PERIODS}$\n"
        "wave along $z$ (out of page)",
        fontsize=7.6,
        ha="left",
        va="top",
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="0.7", alpha=0.92, lw=0.5),
        zorder=13,
    )

    # legend below the axes
    handles = [
        Patch(facecolor=BLUE, edgecolor=DARK_BLUE, alpha=0.88, label="pillar in coupon"),
        Patch(facecolor=GHOST, edgecolor=GHOST, alpha=0.35, label="array outside coupon"),
        Line2D([0], [0], color="black", lw=2.2, label="PEC wall / mirror plane"),
        Patch(facecolor=FILL, edgecolor="none", alpha=0.25, label="coupon strip"),
        Line2D([0], [0], color=ORANGE, lw=1.2, ls="--", label="open side"),
        Line2D([0], [0], color=RED, lw=1.8, label=r"TEM $\mathbf{E}$"),
    ]
    fig.legend(
        handles=handles,
        loc="lower center",
        ncol=3,
        fontsize=7.0,
        frameon=False,
        bbox_to_anchor=(0.5, 0.015),
        handlelength=1.5,
        columnspacing=1.2,
    )
    fig.subplots_adjust(left=0.02, right=0.98, top=0.93, bottom=0.16)

    svg = OUT_DIR / f"ppwg_cutout_{mode}.svg"
    png = OUT_DIR / f"ppwg_cutout_{mode}.png"
    fig.savefig(svg, bbox_inches="tight")
    fig.savefig(png, dpi=220, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {svg} and {png}")


if __name__ == "__main__":
    for mode in ("major", "minor"):
        draw_figure(mode)
