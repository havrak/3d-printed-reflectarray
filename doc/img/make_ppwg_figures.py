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

# Geometry (all lengths in mm)
P = 8.0          # cell period: 0.4 lambda0 at 15 GHz
A = 4.0          # ellipse semi-major axis
B = 1.8          # ellipse semi-minor axis
N_PERIODS = 2

D = P / math.sqrt(2.0)
WALL_PERIOD = P * math.sqrt(2.0)
LONG = N_PERIODS * WALL_PERIOD

# Figure layout controls
FIG_SIZE_IN = (7.0, 6.9)                  # figure size in inches
SAMPLE_HALF_EXTENT = (LONG / 2 + D / 2) / math.sqrt(2)
VIEW_MARGIN = 0.9 * P
AXIS_HALF = SAMPLE_HALF_EXTENT + VIEW_MARGIN
GRID_HALF_EXTENT = AXIS_HALF + P          # cell centres drawn within this radius
# Annotation sizes were designed for a 4 mm cell; scale them with P.
SCALE = P / 4.0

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
    fig, ax = plt.subplots(figsize=FIG_SIZE_IN)
    ax.set_aspect("equal")
    ax.set_xlim(-AXIS_HALF, AXIS_HALF)
    ax.set_ylim(-AXIS_HALF, AXIS_HALF)
    ax.axis("off")

    # ---- lattice ---------------------------------------------------------
    if mode == "major":
        dx, dy = -P / 4.0, -P / 4.0
    else:
        dx, dy = -P / 4.0, P / 4.0

    centers = []
    max_index = int(math.ceil((GRID_HALF_EXTENT + abs(dx)) / P)) + 2
    for m in range(-max_index, max_index + 1):
        for n in range(-max_index, max_index + 1):
            cx, cy = m * P + dx, n * P + dy
            if abs(cx) > GRID_HALF_EXTENT or abs(cy) > GRID_HALF_EXTENT:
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
    overhang = 0.6 * SCALE
    if mode == "major":
        wall_lines = []
        for sign in (-1, 1):
            u = sign * D / 2
            p0 = rot_uv_to_xy(u, -LONG / 2 - overhang)
            p1 = rot_uv_to_xy(u, LONG / 2 + overhang)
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
            p0 = rot_uv_to_xy(-LONG / 2 - overhang, v)
            p1 = rot_uv_to_xy(LONG / 2 + overhang, v)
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
    arrow_half = 2.7 * SCALE
    ax.annotate(
        "",
        xy=(arrow_half * e_dir[0], arrow_half * e_dir[1]),
        xytext=(-arrow_half * e_dir[0], -arrow_half * e_dir[1]),
        arrowprops=dict(arrowstyle="<->", color=RED, lw=2.0, shrinkA=0, shrinkB=0),
        zorder=10,
    )
    ax.text(
        3.1 * SCALE * e_dir[0],
        3.1 * SCALE * e_dir[1],
        r"$\mathbf{E}_{\rm TEM}$",
        color=RED,
        fontsize=11,
        ha="center",
        va="center",
        zorder=11,
    )

    # half-pillar callout: use a cell centre that lies on a wall
    if mode == "major":
        target = (dx, dy)  # cell centre on u=-d/2, v=0
        text_xy = (-0.60 * AXIS_HALF, -0.65 * AXIS_HALF)
    else:
        target = (dx, dy)  # cell centre on v=-d/2, u=0
        text_xy = (-0.60 * AXIS_HALF, 0.65 * AXIS_HALF)
    ax.annotate(
        "half-pillar at wall;\nPEC wall completes it",
        xy=target,
        xytext=text_xy,
        fontsize=8.0,
        color=DARK_BLUE,
        ha="center",
        va="center",
        arrowprops=dict(arrowstyle="->", color=DARK_BLUE, lw=0.8, shrinkA=2, shrinkB=2),
        zorder=12,
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#9bb7d4", alpha=0.9, lw=0.6),
    )

    # open-side callout
    if mode == "major":
        open_tip = rot_uv_to_xy(0, LONG / 2)
        open_text = (0.65 * AXIS_HALF, -0.75 * AXIS_HALF)
    else:
        open_tip = rot_uv_to_xy(LONG / 2, 0)
        open_text = (0.65 * AXIS_HALF, 0.75 * AXIS_HALF)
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
    subtitle = (
        f"$P={P:g}$ mm,  $d=P/\\sqrt{{2}}={D:.2f}$ mm,  "
        f"wall period $P\\sqrt{{2}}={WALL_PERIOD:.2f}$ mm,  $N={N_PERIODS}$"
    )
    ax.set_title(f"{title}\n{subtitle}", fontsize=12.0, pad=8)

    # legend below the axes
    handles = [
        Patch(facecolor=BLUE, edgecolor=DARK_BLUE, alpha=0.88, label="pillar in DUT"),
        Patch(facecolor=GHOST, edgecolor=GHOST, alpha=0.35, label="array outside DUT"),
        Line2D([0], [0], color="black", lw=2.2, label="PEC wall / mirror plane"),
        Patch(facecolor=FILL, edgecolor="none", alpha=0.25, label="DUT strip"),
        Line2D([0], [0], color=ORANGE, lw=1.2, ls="--", label="open side"),
        Line2D([0], [0], color=RED, lw=1.8, label=r"TEM $\mathbf{E}$"),
    ]
    fig.legend(
        handles=handles,
        loc="lower center",
        ncol=3,
        fontsize=11.0,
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
