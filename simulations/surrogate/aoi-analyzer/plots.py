"""
Surface plots over the (phi, theta) grid.

Two quantities are worth looking at, and they are the two the design uses:

``phi_major``
    the reflection phase along the major axis -- the delay the cell is chosen
    for.

``delta_phi``
    the phase difference between the two principal axes -- what makes the cell
    birefringent, and the other half of the design pair.

A third, ``dphi_shift``, is the change in ``delta_phi`` relative to the
normal-incidence value. It is the honest way to read the sweep: the absolute
value at theta = 0 is a property of the cell, and what an oblique incidence
does is move it.

The grid is coarse (3 x 4 by default), so the surface is drawn with the sample
points marked. An interpolated surface over four points per axis looks more
authoritative than it is.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

import config

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError as exc:  # pragma: no cover - environment problem
    raise ImportError("matplotlib is required for plotting") from exc


# --------------------------------------------------------------------------- #
# Shaping the grid
# --------------------------------------------------------------------------- #

def grid_arrays(records, value: str = "phi_major_deg"):
    """
    Reshape records into (phi, theta, value) arrays for a surface plot.

    Raises if the points do not form a full rectangular grid, because a surface
    over a hole would be silently interpolated across it and the plot would
    claim a measurement that was never made.
    """
    phis = sorted({r.phi_deg for r in records})
    thetas = sorted({r.theta_deg for r in records})

    values = np.full((len(phis), len(thetas)), np.nan)
    for record in records:
        i = phis.index(record.phi_deg)
        j = thetas.index(record.theta_deg)
        values[i, j] = getattr(record, value)

    if np.isnan(values).any():
        raise ValueError(
            "the records do not cover a full (phi, theta) grid: "
            f"{int(np.isnan(values).sum())} of {values.size} points are missing"
        )

    return np.asarray(phis), np.asarray(thetas), values


def baseline_value(records, value: str = "delta_phi_deg") -> float:
    """
    The (phi, theta) = (0, 0) reading of a quantity.

    The baseline is what the dataset already contains, so this is what an
    oblique incidence has to be compared against.
    """
    for record in records:
        if record.phi_deg == 0.0 and record.theta_deg == 0.0:
            return float(getattr(record, value))

    raise ValueError("no (phi, theta) = (0, 0) record to use as a baseline")


# --------------------------------------------------------------------------- #
# Plotting
# --------------------------------------------------------------------------- #

def resolve_png_path(path: Path | str, filename: str) -> Path:
    """
    Turn whatever the caller passed into the file to write.

    A path that already ends in ``.png`` is taken as the file; anything else is
    a directory to put ``filename`` in. Accepting both saves every caller from
    knowing which convention a plot function wants.

    There is no default. The output directory is a function of the geometry
    (``config.geometry_out_dir``) and this module does not know which cell was
    measured, so a caller that does not say where the plot goes gets an error
    rather than a file in an arbitrary place.
    """
    if path is None:
        raise ValueError(
            "a plot needs an output directory; pass one from "
            "config.geometry_out_dir"
        )

    path = Path(path)
    if path.suffix.lower() == ".png":
        return path
    return path / filename


def _surface(phis, thetas, values, xlabel, ylabel, zlabel, title, path,
             mark_points: bool = True):
    """One surface, with the sample points marked."""
    fig = plt.figure(figsize=(8.0, 5.5))
    ax = fig.add_subplot(111, projection="3d")

    phi_grid, theta_grid = np.meshgrid(phis, thetas, indexing="ij")
    ax.plot_surface(phi_grid, theta_grid, values, cmap="viridis",
                    edgecolor="k", linewidth=0.3, alpha=0.9)

    if mark_points:
        ax.scatter(phi_grid.ravel(), theta_grid.ravel(), values.ravel(),
                   color="k", s=14, depthshade=False)

    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_zlabel(zlabel)
    ax.set_title(title)
    ax.view_init(elev=22, azim=-55)

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def plot_phase_delay(records, path: Path | str | None = None) -> Path:
    """Surface of ``phi_major`` -- the reflection phase along the major axis."""
    phis, thetas, values = grid_arrays(records, "phi_major_deg")
    path = resolve_png_path(path, config.SURFACE_PHI_PNG)
    return _surface(
        phis, thetas, values,
        xlabel="azimuth phi [deg]", ylabel="polar theta [deg]",
        zlabel="phi_major [deg]",
        title="Reflection phase along the major axis",
        path=path,
    )


def plot_delta_phi(records, path: Path | str | None = None) -> Path:
    """Surface of ``delta_phi`` -- the birefringent phase difference."""
    phis, thetas, values = grid_arrays(records, "delta_phi_deg")
    path = resolve_png_path(path, config.SURFACE_DPHI_PNG)
    return _surface(
        phis, thetas, values,
        xlabel="azimuth phi [deg]", ylabel="polar theta [deg]",
        zlabel="delta_phi [deg]",
        title="Phase difference between the principal axes",
        path=path,
    )


def plot_delta_phi_shift(records, path: Path | str | None = None) -> Path:
    """
    Surface of the change in ``delta_phi`` relative to normal incidence.

    This is the plot that answers the question the sweep was run to answer:
    the absolute ``delta_phi`` at theta = 0 is a property of the cell, and this
    shows how much of it an oblique incidence takes away.
    """
    phis, thetas, values = grid_arrays(records, "delta_phi_deg")
    baseline = baseline_value(records, "delta_phi_deg")
    values = values - baseline

    path = resolve_png_path(path, config.SURFACE_SHIFT_PNG)
    return _surface(
        phis, thetas, values,
        xlabel="azimuth phi [deg]", ylabel="polar theta [deg]",
        zlabel="delta_phi shift [deg]",
        title=f"Change in delta_phi from normal incidence "
              f"(baseline {baseline:.2f} deg)",
        path=path,
    )
