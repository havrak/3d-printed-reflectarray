"""
Load the trained ensemble and predict on arbitrary geometry.

This is the only module in the designer that imports torch. Everything
downstream works on the numpy arrays produced here, which keeps the expensive
dependency isolated and makes the rest of the pipeline testable without a GPU.

The ensemble is used for two things:

    - the mean prediction, which is the best estimate of the response
    - the spread across members, which is an epistemic uncertainty

The spread is the reason the ensemble exists. It is small where the training
data are dense and large where the model is extrapolating, so it can be used to
reject geometries the model cannot vouch for, which is the whole point of
carrying ten models instead of one.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config

# The network definition is shared with the training package rather than
# duplicated, so the designer cannot drift out of step with what was trained.
_TRAINING_DIR = Path(__file__).resolve().parents[1] / "training"
if str(_TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(_TRAINING_DIR))

# The data processor owns the feature definitions and the effective-medium
# mixing rule; the designer reuses them so the two cannot diverge. Both paths are
# set here, before any import that depends on them.
#
# Note the name collision: both packages have a `config` module, so the
# processor's is loaded under the alias `processor_config` rather than shadowing
# the designer's own.
_PROCESSOR_DIR = Path(__file__).resolve().parents[1] / "data-processor"
if str(_PROCESSOR_DIR) not in sys.path:
    sys.path.insert(0, str(_PROCESSOR_DIR))

import importlib.util as _ilu  # noqa: E402


def _load_processor_config():
    """Load data-processor/config.py under a distinct module name."""
    if "processor_config" in sys.modules:
        return sys.modules["processor_config"]
    path = _PROCESSOR_DIR / "config.py"
    spec = _ilu.spec_from_file_location("processor_config", path)
    module = _ilu.module_from_spec(spec)
    sys.modules["processor_config"] = module
    spec.loader.exec_module(module)
    return module


processor_config = _load_processor_config()

# Keep the designer's own constants consistent with the processor's, so a
# mismatch cannot arise from two independent literals.
LAMBDA0_MM = processor_config.LAMBDA0_MM

import model as net  # noqa: E402


# --------------------------------------------------------------------------- #
# Derived quantities
# --------------------------------------------------------------------------- #

@dataclass
class Prediction:
    """
    Ensemble prediction for a set of geometries.

    All arrays have length n_samples. Phase and magnitude quantities are in
    physical units; the spread arrays are standard deviations over members of
    the corresponding physical quantity, taken per member rather than propagated
    linearly, because the derived quantities are nonlinear in the four
    coefficients.
    """

    phi_major: np.ndarray
    phi_minor: np.ndarray
    dphi: np.ndarray
    mag_major: np.ndarray
    mag_minor: np.ndarray

    sigma_phi_major: np.ndarray
    sigma_dphi: np.ndarray
    sigma_mag_major: np.ndarray

    def __len__(self) -> int:
        return int(self.phi_major.shape[0])


def circular_std_deg(angles_deg: np.ndarray, axis: int = 0) -> np.ndarray:
    """
    Standard deviation of circular quantities, in degrees.

    A plain `np.std` on angles is wrong wherever they straddle the 0/360
    boundary: 2 degrees and 358 degrees are 4 degrees apart physically, but
    their arithmetic standard deviation is about 178. That inflates the spread
    near the wrap, and because the spread is used as a rejection criterion, it
    rejects points where the ensemble actually agrees.

    The circular standard deviation is derived from the mean resultant length:

        R      = |mean(exp(i * theta))|
        sigma  = sqrt(-2 * ln R)

    which is 0 when all angles coincide and grows as they spread, without any
    dependence on where the branch cut falls.

    Returns degrees, in [0, inf).
    """
    angles = np.deg2rad(np.asarray(angles_deg, dtype=np.float64))

    # Mean resultant vector. Its length is 1 when all angles agree and 0 when
    # they are uniformly distributed.
    c = np.mean(np.cos(angles), axis=axis)
    s = np.mean(np.sin(angles), axis=axis)
    r = np.hypot(c, s)

    # Clip so a perfectly aligned set gives zero rather than a tiny positive
    # value from floating-point error, and a fully dispersed set does not take
    # the logarithm of zero.
    r = np.clip(r, 1e-12, 1.0)

    return np.rad2deg(np.sqrt(-2.0 * np.log(r)))


def derive(
    block: np.ndarray,
    y_mean: np.ndarray,
    y_std: np.ndarray,
) -> dict[str, np.ndarray]:
    """
    Turn a block of standardised targets into physical quantities.

    Columns of `block` follow config.TARGET_ORDER:
        0 Re(major), 1 Im(major), 2 Re(minor), 3 Im(minor), 4 dphi_df

    The standardised values are un-scaled first, using the per-column target
    statistics recorded at training time. Phase is then extracted with
    atan2(Im, Re), and the offset is wrapped to [0, 360).
    """
    phys = block[..., :4] * y_std[:4] + y_mean[:4]

    re_maj, im_maj = phys[..., 0], phys[..., 1]
    re_min, im_min = phys[..., 2], phys[..., 3]

    phi_major = np.rad2deg(np.arctan2(im_maj, re_maj))
    phi_minor = np.rad2deg(np.arctan2(im_min, re_min))

    mag_major = np.hypot(re_maj, im_maj)
    mag_minor = np.hypot(re_min, im_min)

    return {
        "phi_major": phi_major,
        "phi_minor": phi_minor,
        "dphi": np.remainder(phi_minor - phi_major, 360.0),
        "mag_major": mag_major,
        "mag_minor": mag_minor,
    }


def resolve_device(requested: str | None) -> str:
    """
    Pick a torch device.

    With no explicit request, use CUDA when a GPU is available and fall back to
    CPU otherwise. An explicit request is validated rather than trusted, so
    asking for `cuda` on a machine without one fails loudly instead of silently
    running on the CPU.
    """
    import torch

    if requested:
        req = requested.lower()
        if req.startswith("cuda") and not torch.cuda.is_available():
            raise RuntimeError(
                f"device {requested!r} requested but torch.cuda.is_available() "
                f"is False (torch {torch.__version__})"
            )
        return requested

    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


# --------------------------------------------------------------------------- #
# The ensemble
# --------------------------------------------------------------------------- #

class Ensemble:
    """
    A trained deep ensemble, ready to predict.

    Loading is separate from construction so a caller can inspect the metadata
    before committing to a device.
    """

    def __init__(self, params: dict, states: list, meta: dict[str, np.ndarray],
                 device: str = "cpu") -> None:
        self.params = params
        self.states = states
        self.meta = meta
        self.device = device

        self.x_mean = meta[config.META_X_MEAN]
        self.x_std = meta[config.META_X_STD]
        self.y_mean = meta[config.META_Y_MEAN]
        self.y_std = meta[config.META_Y_STD]

        self.n_inputs = int(self.x_mean.shape[0])
        self.n_outputs = int(self.y_mean.shape[0])

        self._models = None

    # -- construction ---------------------------------------------------- #

    @classmethod
    def load(cls, run_dir: Path, device: str = "cpu") -> "Ensemble":
        """Load ensemble.pt and ensemble_meta.npz from a run directory."""
        import torch

        model_path = run_dir / config.ENSEMBLE_FILENAME
        meta_path = run_dir / config.ENSEMBLE_META_FILENAME

        if not model_path.is_file():
            raise FileNotFoundError(f"ensemble not found: {model_path}")
        if not meta_path.is_file():
            raise FileNotFoundError(f"ensemble metadata not found: {meta_path}")

        ckpt = torch.load(model_path, map_location="cpu", weights_only=False)
        with np.load(meta_path, allow_pickle=False) as raw:
            meta = {key: raw[key] for key in raw.files}

        return cls(
            params=ckpt["params"],
            states=ckpt["states"],
            meta=meta,
            device=device,
        )

    @property
    def n_members(self) -> int:
        return len(self.states)

    # -- prediction ------------------------------------------------------ #

    def _ensure_models(self) -> list:
        """Build and load each member once, then reuse."""
        if self._models is not None:
            return self._models

        models = []
        for state in self.states:
            m = net.build_mlp(
                n_inputs=self.n_inputs,
                n_outputs=self.n_outputs,
                n_layers=int(self.params["n_layers"]),
                width=int(self.params["width"]),
                activation=str(self.params["activation"]),
            ).to(self.device)
            m.load_state_dict(state)
            m.eval()
            models.append(m)

        self._models = models
        return models

    def predict_raw(self, X_raw: np.ndarray, batch_size: int = 4096) -> np.ndarray:
        """
        Predict in standardised target space for every member.

        Returns an array of shape (n_members, n_samples, n_outputs). Batched so a
        grid of a million points does not need a million-row tensor at once.
        """
        import torch

        models = self._ensure_models()
        X = (X_raw - self.x_mean) / self.x_std

        n = X.shape[0]
        out = np.empty((len(models), n, self.n_outputs), dtype=np.float32)

        with torch.no_grad():
            for start in range(0, n, batch_size):
                chunk = torch.as_tensor(
                    X[start:start + batch_size], dtype=torch.float32,
                    device=self.device,
                )
                for m, model in enumerate(models):
                    out[m, start:start + batch_size] = (
                        model(chunk).cpu().numpy()
                    )

        return out

    def predict(self, X_raw: np.ndarray, batch_size: int = 4096) -> Prediction:
        """
        Predict physical quantities and their ensemble spread.

        The spread is taken over the derived nonlinear quantities, computed per
        member, rather than by propagating the per-component variances. Phase and
        offset are nonlinear in the four coefficients, so linear propagation
        would underestimate the spread, and the offset in particular is a
        difference of two angles.

        Phase quantities use CIRCULAR standard deviation, not the arithmetic one.
        An arithmetic spread on wrapped angles is wrong wherever the members
        straddle the 0/360 boundary — 2 and 358 degrees are 4 apart physically but
        178 apart arithmetically — and since the spread is a rejection criterion,
        that would discard points where the ensemble actually agrees.
        """
        raw = self.predict_raw(X_raw, batch_size=batch_size)

        member_q = [derive(raw[m], self.y_mean, self.y_std)
                    for m in range(raw.shape[0])]

        mean_q = derive(raw.mean(axis=0), self.y_mean, self.y_std)

        def arithmetic_spread(key: str) -> np.ndarray:
            return np.std(np.stack([q[key] for q in member_q], axis=0), axis=0)

        def circular_spread(key: str) -> np.ndarray:
            return circular_std_deg(np.stack([q[key] for q in member_q], axis=0),
                                    axis=0)

        return Prediction(
            phi_major=mean_q["phi_major"],
            phi_minor=mean_q["phi_minor"],
            dphi=mean_q["dphi"],
            mag_major=mean_q["mag_major"],
            mag_minor=mean_q["mag_minor"],
            sigma_phi_major=circular_spread("phi_major"),
            sigma_dphi=circular_spread("dphi"),
            sigma_mag_major=arithmetic_spread("mag_major"),
        )


# --------------------------------------------------------------------------- #
# Feature construction
# --------------------------------------------------------------------------- #

def build_features(
    a_mm: np.ndarray,
    ratio: np.ndarray,
    h_pillar_mm: np.ndarray,
) -> np.ndarray:
    """
    Build the model input matrix from geometry.

    The transform logic is NOT reimplemented here. It is driven from the data
    processor's own `FEATURE_TRANSFORMS` list, calling the same functions on the
    same `RawGeometry` object. That list is the single definition of what the
    model expects, so the designer cannot drift out of step with it: if a feature
    is added, removed or reordered in the processor, this follows automatically.

    Reimplementing the transforms would be silently wrong rather than loudly
    wrong — the model would simply receive columns it was not trained on, and
    nothing would raise.

    The material constants (`epsilon_r`, the base thickness, the cell ratio) are
    design choices rather than per-sample data, so they are broadcast from the
    designer's config. Everything else follows from `a`, `ratio` and the pillar
    height.
    """
    import processor_config as pcfg
    import features as proc_features

    a = np.asarray(a_mm, dtype=float)
    ratio = np.asarray(ratio, dtype=float)
    h_pillar = np.asarray(h_pillar_mm, dtype=float)

    n = a.shape[0]

    geom = proc_features.RawGeometry(
        a_mm=a,
        ratio=ratio,
        p_ratio=np.full(n, config.P_RATIO),
        eps_r=np.full(n, config.EPS_R_TARGET),
        h_pillar_mm=h_pillar,
        h_base_mm=np.full(n, config.H_BASE_MM),
    )

    columns = []
    for name, fn_name in pcfg.FEATURE_TRANSFORMS:
        fn = getattr(proc_features, fn_name, None)
        if fn is None:
            raise AttributeError(
                f"data-processor/features.py has no '{fn_name}' "
                f"(needed for column '{name}')"
            )
        columns.append(np.asarray(fn(geom, pcfg.LAMBDA0_MM), dtype=float))

    X = np.column_stack(columns)

    expected = pcfg.FEATURE_TRANSFORMS
    if X.shape[1] != len(expected):
        raise RuntimeError(
            f"built {X.shape[1]} features but the processor declares "
            f"{len(expected)}; the transform list and this builder disagree"
        )

    return X
