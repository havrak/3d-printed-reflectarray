"""
Finite-difference sensitivities over the cached grid.

Two distinct quantities are computed, and they must not be conflated:

    systematic  the change in dphi for the measured printer BIAS. A bias does
                not average over an array, so this is the number that constrains
                the design.
    random      the scatter in the sensitivity itself, from differencing each
                ensemble member separately. Used for the yield estimate.

Both are computed on the OFFSET, not on the major-axis phase. A manufacturing
error that shifts both axes equally leaves the offset intact and only costs gain;
what damages polarisation is the DIFFERENTIAL shift. Differencing dphi therefore
answers the question that matters, while differencing phi_major would overstate
the problem.

Differencing is done in (a, b) space rather than (a, ratio) space. The printer
produces semi-axes, not aspect ratios, so a tolerance on `ratio` would mix the
tolerances on the two axes with weights that depend on the operating point. In
(a, b) space each derivative multiplies the tolerance it actually corresponds to.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config


# --------------------------------------------------------------------------- #
# Grid helpers
# --------------------------------------------------------------------------- #

def load_grid(run_dir: Path) -> dict[str, np.ndarray]:
    path = run_dir / config.GRID_FILENAME
    if not path.is_file():
        raise FileNotFoundError(
            f"grid not found: {path}\nrun grid.py first"
        )
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def wrap_deg(delta: np.ndarray) -> np.ndarray:
    """Wrap an angular difference to (-180, 180]."""
    return np.remainder(delta + 180.0, 360.0) - 180.0


def _central_difference(
    field: np.ndarray,
    axis: int,
    step_cells: int,
) -> np.ndarray:
    """
    Central difference along one grid axis, in units of grid cells.

    `field` is (n_h, n_a, n_ratio). The step is a multiple of the grid spacing
    because one cell amplifies float32 noise from the network, while a large step
    smooths over the resonance curvature the measurement is meant to detect.
    """
    n = field.shape[axis]
    out = np.full_like(field, np.nan, dtype=np.float64)

    lo = [slice(None)] * field.ndim
    hi = [slice(None)] * field.ndim
    mid = [slice(None)] * field.ndim

    lo[axis] = slice(0, n - 2 * step_cells)
    hi[axis] = slice(2 * step_cells, n)
    mid[axis] = slice(step_cells, n - step_cells)

    out[tuple(mid)] = (
        field[tuple(hi)].astype(np.float64)
        - field[tuple(lo)].astype(np.float64)
    )
    return out


def unwrap_masked(
    field: np.ndarray,
    axis: int,
    valid: np.ndarray,
) -> np.ndarray:
    """
    Unwrap a phase field along one axis, skipping invalid points.

    `np.unwrap` cannot be used directly here. It is implemented with a cumulative
    sum over the phase differences, so a single NaN makes every subsequent
    element of that row NaN as well. Invalid-geometry points are NaN and are
    scattered through the grid, so a plain `np.unwrap` poisons essentially every
    row and column — which then propagates into the finite differences and makes
    the sensitivities NaN almost everywhere, silently.

    This version unwraps each row independently over its valid runs, so a gap
    breaks the run rather than destroying the rest of the row.

    Parameters
    ----------
    field  : (n_h, n_a, n_ratio) phase in degrees
    axis   : axis along which to unwrap
    valid  : boolean array of the same shape, True where the field is finite

    Returns
    -------
    Unwrapped phase, NaN wherever the input was invalid.
    """
    field = np.asarray(field, dtype=np.float64)
    valid = np.asarray(valid, dtype=bool) & np.isfinite(field)

    # Move the working axis last so a single reshape handles the rest.
    moved = np.moveaxis(field, axis, -1)
    moved_valid = np.moveaxis(valid, axis, -1)

    shape = moved.shape
    flat = moved.reshape(-1, shape[-1])
    flat_valid = moved_valid.reshape(-1, shape[-1])

    out = np.full_like(flat, np.nan)

    for row in range(flat.shape[0]):
        ok = flat_valid[row]
        if not np.any(ok):
            continue

        # Unwrap each contiguous run of valid samples separately. Runs are short
        # (the invalid region is a boundary, not a checkerboard), so this is
        # cheap, and it means a gap cannot corrupt the rest of the row.
        idx = np.flatnonzero(ok)
        breaks = np.flatnonzero(np.diff(idx) > 1)
        starts = np.concatenate(([0], breaks + 1))
        ends = np.concatenate((breaks, [idx.size - 1]))

        for s, e in zip(starts, ends):
            sel = idx[s:e + 1]
            out[row, sel] = np.rad2deg(
                np.unwrap(np.deg2rad(flat[row, sel]))
            )

    return np.moveaxis(out.reshape(shape), -1, axis)


def local_slope_da(
    phi_major: np.ndarray,
    a_values: np.ndarray,
    step_cells: int = config.SENSITIVITY_STEP_CELLS,
) -> np.ndarray:
    """
    Local phase slope along `a`, degrees per mm.

    Used as a resonance guard: a cell whose phase moves hundreds of degrees per
    millimetre cannot be printed repeatably, and a near-vertical segment is the
    signature of a resonance that the magnitude floor may not have caught.

    The phase is unwrapped along `a` first, so a legitimate 350-degree excursion
    is not mistaken for a wrap. The unwrap skips invalid points rather than
    letting them poison the row.
    """
    valid = np.isfinite(phi_major)
    unwrapped = unwrap_masked(phi_major, axis=1, valid=valid)

    diff = _central_difference(unwrapped, axis=1, step_cells=step_cells)
    da = 2 * step_cells * float(a_values[1] - a_values[0])
    return diff / da


# --------------------------------------------------------------------------- #
# Sensitivities
# --------------------------------------------------------------------------- #

def systematic_sensitivity(
    grid: dict[str, np.ndarray],
    delta_a_mm: float,
    delta_b_mm: float,
    step_cells: int = config.SENSITIVITY_STEP_CELLS,
) -> dict[str, np.ndarray]:
    """
    Change in each of the two design quantities for a systematic bias in the two
    semi-axes.

    Two quantities matter and they have different consequences:

        phi_major   the phase delay the element delivers. An error here shifts
                    the beam and costs gain, but does not by itself break the
                    polarisation.
        dphi        the inter-axis offset. An error here degrades the axial
                    ratio, which is what actually ruins an LP-to-CP design.

    Both are computed, with the partial derivatives kept so the two contributions
    can be inspected separately. The `*_da` fields are per mm of `a`, the `*_db`
    fields per mm of `b`.

    `b` varies along the `ratio` axis at fixed `a` (b = a/ratio), so the
    derivative with respect to `b` follows from the `ratio` derivative by the
    chain rule:

        db/dratio = -a / ratio^2      =>      d/db = d/dratio * (-ratio^2 / a)

    Returns a dict of fields:

        d_phi_da, d_phi_db        deg per mm
        d_dphi_da, d_dphi_db      deg per mm
        sens_phi                  |d_phi_da|*da + |d_phi_db|*db, deg
        sens_dphi                 |d_dphi_da|*da + |d_dphi_db|*db, deg
    """
    a_values = grid["a_values"].astype(np.float64)
    ratio_values = grid["ratio_values"].astype(np.float64)

    # The two derivatives need DIFFERENT unwraps, and sharing one corrupts both.
    #
    # Unwrapping along the ratio axis adds a multiple of 360 to whole columns in
    # order to make adjacent ratios continuous. That multiple depends on `a`, so
    # the resulting field has artificial 360-degree steps along `a` wherever the
    # added multiple changes. Differencing that field along `a` then reports a
    # near-vertical spike at the step, which is a property of the unwrap and not
    # of the structure.
    #
    # Each derivative is therefore taken from a field unwrapped along its own
    # axis only. The masked version is essential either way: np.unwrap is a
    # cumulative sum over the phase differences, so one NaN makes every later
    # element of that row NaN, and invalid-geometry points are scattered through
    # the grid.
    def unwrap_along(field: np.ndarray, axis: int) -> np.ndarray:
        return unwrap_masked(field, axis=axis, valid=np.isfinite(field))

    phi_da = unwrap_along(grid["phi_major"], axis=1)
    phi_dr = unwrap_along(grid["phi_major"], axis=2)
    dphi_da_field = unwrap_along(grid["dphi"], axis=1)
    dphi_dr_field = unwrap_along(grid["dphi"], axis=2)

    da = 2 * step_cells * float(a_values[1] - a_values[0])
    dr = 2 * step_cells * float(ratio_values[1] - ratio_values[0])

    # Chain rule from ratio to b, evaluated on the grid.
    A, R = np.meshgrid(a_values, ratio_values, indexing="ij")
    with np.errstate(divide="ignore", invalid="ignore"):
        db_from_dr = -(R**2) / A

    def pair(field_da: np.ndarray, field_dr: np.ndarray,
             prefix: str) -> dict[str, np.ndarray]:
        d_da = _central_difference(field_da, axis=1, step_cells=step_cells) / da
        d_dr = _central_difference(field_dr, axis=2, step_cells=step_cells) / dr
        d_db = d_dr * db_from_dr

        # Total gradient magnitude for a common bias on both semi-axes. This is
        # the quantity that matters when the printer is uniformly off: the
        # change per mm of simultaneous a and b shift.
        gradient = np.abs(d_da) + np.abs(d_db)

        return {
            f"d_{prefix}_da": d_da,
            f"d_{prefix}_db": d_db,
            f"grad_{prefix}": gradient,
            f"sens_{prefix}": gradient * delta_a_mm,
        }

    out: dict[str, np.ndarray] = {}
    out.update(pair(phi_da, phi_dr, "phi"))
    out.update(pair(dphi_da_field, dphi_dr_field, "dphi"))
    return out


def bias_tolerance(
    grid: dict[str, np.ndarray],
    limit_dphi: float = config.SENS_DPHI_MAX_DEG,
    limit_phi: float = config.SENS_PHI_MAX_DEG,
) -> np.ndarray:
    """
    Largest common bias each grid point tolerates, in mm.

    Sensitivity is linear in the bias, so computing it for several bias values
    would produce the same information scaled — the useful quantity is the
    inverse: how much error this point can absorb before it breaches the limits.

        bias_tol = limit / (|d(quantity)/da| + |d(quantity)/db|)

    evaluated for both quantities and reduced to the tighter of the two. A large
    value means a robust point; a small value means the geometry is fragile and
    would need a better printer to be usable.

    Storing this rather than a sensitivity at one assumed bias lets the coverage
    stage ask a question the single-bias version could not: how much phase can be
    covered at a given tolerance, and where does the design have to fall back to
    a better printer.

    Returns mm, NaN where the gradient is unusable.
    """
    with np.errstate(divide="ignore", invalid="ignore"):
        tol_dphi = limit_dphi / grid["grad_dphi"]
        tol_phi = limit_phi / grid["grad_phi"]

    tol = np.fmin(tol_dphi, tol_phi)
    tol[~np.isfinite(tol)] = np.nan
    return tol


def random_sensitivity(
    grid: dict[str, np.ndarray],
    step_cells: int = config.SENSITIVITY_STEP_CELLS,
) -> np.ndarray:
    """
    Scatter of the systematic sensitivity, from the ensemble spread.

    The grid stores only the ensemble MEAN of each quantity, so the per-member
    derivatives are not available here. The scatter is instead estimated from the
    stored spread by first-order propagation:

        sigma(dphi/da) ~ sqrt(2) * sigma_dphi / (2 * step * da)

    which treats the two endpoint spreads as independent. That overestimates
    slightly when neighbouring points are correlated, which is the safe direction
    for a manufacturability check.

    Returns the scatter in degrees per mm.
    """
    sigma = grid["sigma_dphi"].astype(np.float64)
    a_values = grid["a_values"].astype(np.float64)

    da = 2 * step_cells * float(a_values[1] - a_values[0])
    return np.sqrt(2.0) * sigma / da


def add_sensitivities(
    grid: dict[str, np.ndarray],
    delta_a_bias: float = config.DELTA_A_BIAS_MM,
    delta_b_bias: float = config.DELTA_B_BIAS_MM,
    step_cells: int = config.SENSITIVITY_STEP_CELLS,
) -> dict[str, np.ndarray]:
    """
    Attach all derived sensitivity fields to a grid dict, in place, and return it.

    Added keys, with units stated because they are easy to confuse:

        slope_da                        deg/mm   local slope of phi_major along a
        d_phi_da, d_phi_db              deg/mm   phase delay per mm of each semi-axis
        d_dphi_da, d_dphi_db            deg/mm   offset per mm of each semi-axis
        grad_phi, grad_dphi             deg/mm   |d/da| + |d/db|, for a common bias
        sens_phi                        deg      phase error at the assumed bias
        sens_dphi                       deg      offset error at the assumed bias
        bias_tol                        mm       largest bias this point tolerates
        sens_rand                       deg/mm   scatter of the slope estimate

    `sens_phi` and `sens_dphi` are the two numbers the coverage filters act on.
    They are separate because their consequences differ: a phase error shifts the
    beam and costs gain, whereas an offset error degrades the axial ratio and is
    what actually ruins an LP-to-CP design.

    `bias_tol` is the inverse view of the same information and is the more useful
    one for design: sensitivity is linear in the bias, so a run at one bias
    carries no information a run at another would add. What varies between points
    is how much error each can absorb, and that is what `bias_tol` states
    directly.
    """
    grid["slope_da"] = local_slope_da(
        grid["phi_major"], grid["a_values"], step_cells,
    )

    sys_fields = systematic_sensitivity(
        grid, delta_a_bias, delta_b_bias, step_cells,
    )
    grid.update(sys_fields)

    grid["bias_tol"] = bias_tolerance(grid)
    grid["sens_rand"] = random_sensitivity(grid, step_cells)
    return grid

def report_convergence(
    grid: dict[str, np.ndarray],
    bias_a: float,
    bias_b: float,
    steps: tuple[int, ...] = (1, 2, 3, 5, 8, 12),
) -> int:
    """
    Report the sensitivities at several stencil widths.

    A derivative computed by finite difference is only meaningful if the stencil
    is narrow compared with the feature it is measuring. Near a resonance the
    phase can swing through a full cycle over a fraction of a millimetre, so a
    stencil wider than the resonance averages across it and understates the true
    slope; a stencil narrower than the resonance resolves it and gives the large
    value.

    Comparing step sizes therefore distinguishes two cases that look identical in
    a single run:

        the value is stable with step   -> the feature is resolved, trust it
        the value falls with step      -> the feature is narrower than the
                                          stencil, and the number is a lower bound

    Median and p95 are reported rather than the mean, because the distribution is
    heavy-tailed by construction: most of the grid is far from resonance.
    """
    print(f"bias: a={bias_a:.3f} mm  b={bias_b:.3f} mm")
    print(f"grid: {len(grid['h_values'])} heights, "
          f"{len(grid['a_values'])} a-values, "
          f"{len(grid['ratio_values'])} ratio-values")
    print(f"da per cell: {config.A_STEP_MM:.3f} mm\n")

    print(f"{'cells':>6} {'da (mm)':>9} "
          f"{'phi med':>9} {'phi p95':>9} {'phi max':>10} "
          f"{'dphi med':>9} {'dphi p95':>9} {'dphi max':>10}")
    print("-" * 84)

    for step in steps:
        work = {k: v for k, v in grid.items()
                if k not in ("sens_phi", "sens_dphi", "d_phi_da", "d_phi_db",
                             "d_dphi_da", "d_dphi_db", "slope_da", "sens_rand")}
        add_sensitivities(work, bias_a, bias_b, step_cells=step)

        def stats(key: str) -> tuple[float, float, float]:
            v = work[key][np.isfinite(work[key])]
            if not v.size:
                return float("nan"), float("nan"), float("nan")
            return (float(np.median(v)), float(np.quantile(v, 0.95)),
                    float(v.max()))

        pm, pp, px = stats("sens_phi")
        dm, dp, dx = stats("sens_dphi")

        print(f"{step:6d} {step * config.A_STEP_MM:9.3f} "
              f"{pm:9.2f} {pp:9.2f} {px:10.1f} "
              f"{dm:9.2f} {dp:9.2f} {dx:10.1f}")

    print("\nHow to read this:")
    print("  median and p95 stable with step -> the bulk is resolved")
    print("  max stable with step            -> the extreme is a real feature")
    print("  max falling as 1/step           -> a 360-degree unwrap artefact")
    print("  max falling faster than 1/step  -> a resonance narrower than the")
    print("                                     stencil, so the value is a bound")

    return 0


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=config.DEFAULT_RUN_DIR)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--bias-a", type=float, default=config.DELTA_A_BIAS_MM,
                        help="systematic bias along the semi-major axis, mm")
    parser.add_argument("--bias-b", type=float, default=config.DELTA_B_BIAS_MM,
                        help="systematic bias along the semi-minor axis, mm")
    parser.add_argument("--step", type=int, default=config.SENSITIVITY_STEP_CELLS,
                        help="stencil half-width in grid cells; larger smooths "
                             "over narrow resonances")
    parser.add_argument("--convergence", action="store_true",
                        help="report the derivative at several step sizes "
                             "instead of writing, to check the stencil is fine "
                             "enough")
    args = parser.parse_args(argv)

    run_dir = args.dir.resolve()
    grid = load_grid(run_dir)

    if args.convergence:
        return report_convergence(grid, args.bias_a, args.bias_b)

    out_path = run_dir / config.GRID_FILENAME
    if "bias_tol" in grid and not args.force:
        print(f"sensitivities already present in {out_path}; use --force")
        return 0

    print(f"step  : {args.step} cells "
          f"({args.step * config.A_STEP_MM:.2f} mm in a)")
    print(f"bias  : a={args.bias_a:.3f} mm  b={args.bias_b:.3f} mm")

    add_sensitivities(grid, args.bias_a, args.bias_b, step_cells=args.step)

    # Report each quantity with its units, and use absolute values for the
    # percentiles of signed fields so the numbers are comparable to the limits.
    print("\n=== sensitivities (all heights, finite points) ===")
    print(f"{'field':<14} {'units':<8} {'NaN%':>7} {'median':>10} "
          f"{'p95':>10} {'max':>10}")
    print("-" * 64)

    for key, units, absolute, scale in (
        ("slope_da", "deg/mm", True, 1.0),
        ("sens_phi", "deg", False, 1.0),
        ("bias_tol", "um", False, 1000.0),
        ("sens_rand", "deg/mm", False, 1.0),
    ):
        if key not in grid:
            continue
        v = grid[key] * scale
        total = v.size
        n_nan = int(np.count_nonzero(~np.isfinite(v)))

        v = np.abs(v) if absolute else v
        finite = v[np.isfinite(v)]
        if not finite.size:
            print(f"{key:<14} {units:<8} {100 * n_nan / total:6.1f}%  "
                  f"(all NaN)")
            continue
        print(f"{key:<14} {units:<8} {100 * n_nan / total:6.1f}% "
              f"{np.median(finite):10.2f} "
              f"{np.quantile(finite, 0.95):10.2f} {finite.max():10.2f}")

    print(f"\nlimits: sens_phi <= {config.SENS_PHI_MAX_DEG:.1f} deg, "
          f"bias_tol >= {config.BIAS_TOL_MIN_MM * 1000:.0f} um, "
          f"|slope| <= {config.SLOPE_MAX_DEG_PER_MM:.0f} deg/mm")

    # The fraction that clears each limit, which is what says whether a
    # criterion is the binding one.
    for key, limit, comparison in (
        ("sens_phi", config.SENS_PHI_MAX_DEG, "le"),
        ("bias_tol", config.BIAS_TOL_MIN_MM, "ge"),
    ):
        if key not in grid:
            continue
        v = grid[key][np.isfinite(grid[key])]
        if not v.size:
            continue
        passes = v <= limit if comparison == "le" else v >= limit
        print(f"  {key:<10} passes at {100 * passes.mean():5.1f}% "
              f"of finite points")

    np.savez_compressed(out_path, **grid)
    print(f"\nwrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
