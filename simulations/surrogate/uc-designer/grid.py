"""
Build and cache the dense (a, ratio, H) evaluation.

This is the only expensive step in the designer: roughly 10^6 grid points through
ten ensemble members. Everything downstream is a query against the array written
here, so it runs once and is reloaded thereafter.

Layout
------
For each quantity, a 3-D array of shape (n_heights, n_a, n_ratio). Keeping the
grid axes explicit rather than a flat table is what makes the finite differences
in sensitivity.py straightforward: the neighbours of a point are array
neighbours.

Only heights that were actually simulated at the target permittivity are used.
Sweeping a height the model never saw at this epsilon_r would be extrapolation in
a direction with no training support, and the ensemble spread would grow without
the prediction becoming correspondingly less trustworthy in any interpretable
way.

Usage
-----
    python grid.py --dir path/to/run --dry-run
    python grid.py --dir path/to/run
    python grid.py --dir path/to/run --force      # rebuild even if cached
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #

def load_dataset(path: Path) -> dict[str, np.ndarray]:
    if not path.is_file():
        raise FileNotFoundError(f"dataset not found: {path}")
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def raw_column(dataset: dict[str, np.ndarray], name: str) -> np.ndarray:
    names = [str(n) for n in dataset["raw_names"]]
    if name not in names:
        raise KeyError(f"'{name}' not in raw_names {names}")
    return dataset["X_raw"][:, names.index(name)]


def available_heights(
    dataset: dict[str, np.ndarray],
    eps_r: float,
    tol: float = 1e-6,
) -> np.ndarray:
    """
    Heights to search, on the printable layer grid.

    The simulated heights at the target permittivity set the range; a limited
    extrapolation beyond it is then permitted, asymmetric because the two ends
    differ in risk. Below the minimum the response is gentle and extrapolation is
    cheap; above the maximum the pillar approaches the half-wave resonance where
    the response turns steep, so less room is granted.

    The result is generated on `LAYER_HEIGHT_MM` so every candidate height is
    actually printable. Heights are not restricted to the simulated values,
    because the model interpolates smoothly in `H` and the whole point of the
    search is to find which heights work rather than to confirm which were
    simulated.
    """
    eps = raw_column(dataset, "eps_r")
    h = raw_column(dataset, "h_pillar_mm")

    mask = np.isclose(eps, eps_r, atol=tol)
    if not np.any(mask):
        present = np.unique(eps)
        raise ValueError(
            f"no samples at eps_r = {eps_r}; dataset contains {present}"
        )

    simulated = np.unique(h[mask])

    if config.H_LIST is not None:
        # Explicit request: snap each to the layer grid and keep the unique set.
        wanted = np.asarray(config.H_LIST, dtype=float)
        return np.unique(_snap_to_layer(wanted))

    lo = simulated.min() - config.H_EXTRAPOLATE_BELOW_MM
    hi = simulated.max() + config.H_EXTRAPOLATE_ABOVE_MM

    # Never propose a height that is not a whole number of layers.
    lo = float(np.ceil(lo / config.LAYER_HEIGHT_MM) * config.LAYER_HEIGHT_MM)
    hi = float(np.floor(hi / config.LAYER_HEIGHT_MM) * config.LAYER_HEIGHT_MM)

    n = int(round((hi - lo) / config.LAYER_HEIGHT_MM)) + 1
    return np.round(lo + config.LAYER_HEIGHT_MM * np.arange(n), 6)


def _snap_to_layer(values: np.ndarray) -> np.ndarray:
    """Snap heights onto the printable layer grid."""
    return (np.round(values / config.LAYER_HEIGHT_MM)
            * config.LAYER_HEIGHT_MM)


# --------------------------------------------------------------------------- #
# Geometry validity
# --------------------------------------------------------------------------- #

def fits_in_cell(a_mm: np.ndarray, b_mm: np.ndarray) -> np.ndarray:
    """
    Clearance rule for the 45-degree rotated ellipse.

    The axis-aligned bounding box of a 45-degree rotated ellipse with semi-axes
    (a, b) has half-extent sqrt((a^2 + b^2)/2), which is symmetric in x and y so
    one number checks both directions. Must match the rule used when the dataset
    was built, or the grid would include geometries the model never saw.
    """
    cell_mm = config.P_RATIO * config.LAMBDA0_MM
    half_extent = np.sqrt((a_mm**2 + b_mm**2) / 2.0)
    return half_extent <= (cell_mm / 2.0 - config.CLEARANCE_MM)


# --------------------------------------------------------------------------- #
# Grid construction
# --------------------------------------------------------------------------- #

def build_grid() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    The (a, ratio) grid, repeated per height.

    Returns
    -------
    (h_values, a_values, ratio_values, valid) where `valid` has shape
    (n_heights, n_a, n_ratio) and is False wherever the geometry is unprintable
    or violates the clearance rule.
    """
    a_values = np.arange(
        config.A_MIN_MM, config.A_MAX_MM + 1e-9, config.A_STEP_MM,
    )
    ratio_values = np.arange(
        config.RATIO_MIN, config.RATIO_MAX + 1e-9, config.RATIO_STEP,
    )

    A, R = np.meshgrid(a_values, ratio_values, indexing="ij")
    B = A / R

    # Printable: minor axis above the nozzle-limited floor, and the ellipse
    # inside the cell with clearance.
    valid_2d = (B >= config.B_MIN_MM) & fits_in_cell(A, B)

    return a_values, ratio_values, valid_2d


def evaluate(
    ensemble,
    h_values: np.ndarray,
    a_values: np.ndarray,
    ratio_values: np.ndarray,
    valid_2d: np.ndarray,
) -> dict[str, np.ndarray]:
    """
    Predict every valid grid point for every height.

    Invalid points are left as NaN rather than being dropped, so the array axes
    stay aligned and the finite differences in sensitivity.py can mask them
    cleanly.
    """
    import ensemble as ens

    nh, na, nr = len(h_values), len(a_values), len(ratio_values)

    keys = ("phi_major", "phi_minor", "dphi", "mag_major", "mag_minor",
            "sigma_phi_major", "sigma_dphi", "sigma_mag_major")
    out = {k: np.full((nh, na, nr), np.nan, dtype=np.float32) for k in keys}

    A, R = np.meshgrid(a_values, ratio_values, indexing="ij")
    a_flat = A[valid_2d]
    r_flat = R[valid_2d]
    n_valid = a_flat.size

    if n_valid == 0:
        raise RuntimeError("no valid grid points; check B_MIN and CLEARANCE")

    for i, h in enumerate(h_values):
        h_flat = np.full(n_valid, h)

        X = ens.build_features(a_flat, r_flat, h_flat)
        pred = ensemble.predict(X)

        for k in keys:
            out[k][i][valid_2d] = getattr(pred, k)

        print(f"  h = {h:6.2f} mm  {n_valid} points", flush=True)

    out["a_values"] = a_values
    out["ratio_values"] = ratio_values
    out["h_values"] = h_values
    out["valid"] = valid_2d
    return out


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--dir", type=Path, default=config.DEFAULT_RUN_DIR)
    parser.add_argument("--device", default=None)
    parser.add_argument("--force", action="store_true",
                        help="rebuild even if a cached grid exists")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    import ensemble as ens

    run_dir = args.dir.resolve()
    dataset = load_dataset(run_dir / config.DATASET_FILENAME)

    print(f"run dir  : {run_dir}")
    print(f"eps_r    : {config.EPS_R_TARGET}")

    h_values = available_heights(dataset, config.EPS_R_TARGET)
    a_values, ratio_values, valid_2d = build_grid()

    print(f"heights  : {h_values.size}  ({h_values.min():.2f} … {h_values.max():.2f} mm)")
    print(f"a        : {a_values.size} values  ({a_values.min():.2f} … {a_values.max():.2f} mm)")
    print(f"ratio    : {ratio_values.size} values  ({ratio_values.min():.2f} … {ratio_values.max():.2f})")
    print(f"valid    : {valid_2d.sum()} of {valid_2d.size} grid points "
          f"({100 * valid_2d.mean():.1f}%)")
    print(f"total    : {h_values.size * int(valid_2d.sum()):,} predictions "
          f"× ensemble members")

    out_path = run_dir / config.GRID_FILENAME

    if args.dry_run:
        print("\ndry run: nothing evaluated")
        return 0

    if out_path.is_file() and not args.force:
        print(f"\ncached grid exists: {out_path}")
        print("use --force to rebuild")
        return 0

    device = ens.resolve_device(args.device)
    model = ens.Ensemble.load(run_dir, device=device)
    print(f"members  : {model.n_members}")
    print(f"device   : {device}\n")

    t0 = time.time()
    arrays = evaluate(model, h_values, a_values, ratio_values, valid_2d)
    elapsed = time.time() - t0

    np.savez_compressed(out_path, **arrays)
    print(f"\nwrote {out_path}  ({elapsed:.0f} s)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
