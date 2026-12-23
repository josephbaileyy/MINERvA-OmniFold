"""C4 (S-MLP) stay-positive sample refinement in deterministic float64 PyTorch.

Spec grounding: c4-spec-excerpt.md:L3-L5 (S-MLP: 2-3 hidden layers, 32-128 wide,
SiLU, AdamW, BCE with logits), c4-spec-excerpt.md:L10-L12 (fit weights |signed_w|
for labels signed_w > 0), c4-spec-excerpt.md:L28-L35 (C-REPEAT-DET deterministic
mode and CUBLAS_WORKSPACE_CONFIG).

Objective and normalization:
    Labels are y = (signed_w > 0), global mean-1 weights are
    v = |signed_w| / mean(|signed_w|) over the whole fit set (not per batch), and
    loss per minibatch S is (1/|S|) * SUM_{i in S} v_i * BCEWithLogits_i.
    C4 minimizes (1/N)·SUM v·BCE (batch mean, global mean-1 weights); C2/C3′ minimize SUM with λ = c·N_rows, i.e. the same per-row objective with penalty c. AdamW weight decay is not λ and is reported separately.
    weight decay applies to every parameter including biases (C2/C3′ leave their intercept unpenalized).

Numerical refusal policy:
    inputs whose intermediates overflow float64 (|x| near 1.8e308) refuse.
    Non-finite losses at any optimization step and non-finite evaluation logits
    refuse by raising MLPRefusal.
"""

from __future__ import annotations

import math
import os

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

_VALID_CUBLAS_CONFIGS = frozenset({":4096:8", ":16:8"})
_IMPORT_CUBLAS_WORKSPACE_CONFIG = os.environ.get("CUBLAS_WORKSPACE_CONFIG")
_IMPORT_CUDA_INITIALIZED = bool(torch.cuda.is_initialized())


class MLPRefusal(ValueError):
    """Raised when S-MLP inputs, hyperparameters, environment, or numerics refuse."""


def _validate_int_param(value: object, name: str) -> int:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise MLPRefusal(f"{name} must be a real integer (not bool/float/complex); got {type(value).__name__}.")
    return int(value)


def _validate_float_param(value: object, name: str) -> float:
    if isinstance(value, (bool, np.bool_, complex, np.complexfloating)) or not isinstance(
        value, (int, float, np.integer, np.floating)
    ):
        raise MLPRefusal(f"{name} must be a real finite number (not bool/complex); got {type(value).__name__}.")
    try:
        out = float(value)
    except OverflowError as exc:
        raise MLPRefusal(f"{name} overflows float64.") from exc
    if not math.isfinite(out):
        raise MLPRefusal(f"{name} must be finite; got {value!r}.")
    return out


def _validate_betas(betas: object) -> tuple[float, float]:
    if isinstance(betas, np.ndarray):
        if betas.dtype != np.float64 or betas.ndim != 1 or betas.shape != (2,):
            raise MLPRefusal(
                f"betas ndarray must be 1-D shape (2,) with dtype float64; got shape={betas.shape}, dtype={betas.dtype}."
            )
        b1, b2 = float(betas[0]), float(betas[1])
    elif isinstance(betas, (tuple, list)):
        if len(betas) != 2:
            raise MLPRefusal(f"betas must contain exactly 2 values; got {len(betas)}.")
        b1 = _validate_float_param(betas[0], "betas[0]")
        b2 = _validate_float_param(betas[1], "betas[1]")
    else:
        raise MLPRefusal(f"betas must be a tuple/list of two floats or a float64 ndarray; got {type(betas).__name__}.")
    if not (math.isfinite(b1) and math.isfinite(b2) and 0.0 <= b1 < 1.0 and 0.0 <= b2 < 1.0):
        raise MLPRefusal(f"betas values must be finite and in [0, 1); got ({b1!r}, {b2!r}).")
    return (b1, b2)


def _validate_float64_array(arr: object, name: str) -> np.ndarray:
    if not isinstance(arr, np.ndarray) or arr.dtype != np.float64:
        got = arr.dtype if isinstance(arr, np.ndarray) else type(arr).__name__
        raise MLPRefusal(f"{name} must be a numpy.ndarray with dtype float64; got {got}.")
    if not np.all(np.isfinite(arr)):
        raise MLPRefusal(f"{name} contains non-finite values.")
    return arr


def _validate_cuda_workspace() -> None:
    if _IMPORT_CUDA_INITIALIZED:
        raise MLPRefusal("CUDA was already initialized at import time; workspace configuration cannot be verified.")
    if _IMPORT_CUBLAS_WORKSPACE_CONFIG not in _VALID_CUBLAS_CONFIGS:
        raise MLPRefusal(
            f"CUBLAS_WORKSPACE_CONFIG at import was {_IMPORT_CUBLAS_WORKSPACE_CONFIG!r}; "
            "expected ':4096:8' or ':16:8'."
        )
    cur_ws = os.environ.get("CUBLAS_WORKSPACE_CONFIG")
    if cur_ws is None:
        raise MLPRefusal("CUBLAS_WORKSPACE_CONFIG was removed from environment after import.")
    if cur_ws != _IMPORT_CUBLAS_WORKSPACE_CONFIG:
        raise MLPRefusal(
            f"CUBLAS_WORKSPACE_CONFIG changed after import from {_IMPORT_CUBLAS_WORKSPACE_CONFIG!r} to {cur_ws!r}."
        )
    if cur_ws not in _VALID_CUBLAS_CONFIGS:
        raise MLPRefusal(f"CUBLAS_WORKSPACE_CONFIG at call time is invalid: {cur_ws!r}.")
    if not torch.cuda.is_available():
        raise MLPRefusal("CUDA device requested, but torch.cuda.is_available() is False.")


def _enforce_deterministic_mode() -> None:
    torch.use_deterministic_algorithms(True, warn_only=False)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False

    if not bool(torch.are_deterministic_algorithms_enabled()):
        raise MLPRefusal("Deterministic algorithms failed to stay enabled on readback.")
    if bool(torch.is_deterministic_algorithms_warn_only_enabled()):
        raise MLPRefusal("Deterministic algorithms warn_only remained True on readback.")
    if not bool(torch.backends.cudnn.deterministic):
        raise MLPRefusal("cudnn.deterministic remained False on readback.")
    if bool(torch.backends.cudnn.benchmark):
        raise MLPRefusal("cudnn.benchmark remained True on readback.")
    if bool(torch.backends.cuda.matmul.allow_tf32):
        raise MLPRefusal("cuda.matmul.allow_tf32 remained True on readback.")
    if bool(torch.backends.cudnn.allow_tf32):
        raise MLPRefusal("cudnn.allow_tf32 remained True on readback.")


def _build_mlp(in_features: int, n_hidden: int, width: int, device: str) -> nn.Sequential:
    layers: list[nn.Module] = []
    cur_dim = in_features
    for _ in range(n_hidden):
        layers.append(nn.Linear(cur_dim, width, device=device, dtype=torch.float64))
        layers.append(nn.SiLU())
        cur_dim = width
    layers.append(nn.Linear(cur_dim, 1, device=device, dtype=torch.float64))
    return nn.Sequential(*layers)


def _minibatch_loss(logits: torch.Tensor, targets: torch.Tensor, weights: torch.Tensor) -> torch.Tensor:
    bce = F.binary_cross_entropy_with_logits(logits, targets, reduction="none")
    return (weights * bce).mean()


def _squeeze_logits(raw: torch.Tensor) -> torch.Tensor:
    if raw.ndim == 2 and raw.shape[-1] == 1:
        return raw.squeeze(-1)
    if raw.ndim == 1:
        return raw
    raise MLPRefusal(f"Model output has unexpected shape {tuple(raw.shape)}.")


def refine_stay_positive_mlp(
    feat: np.ndarray,
    signed_w: np.ndarray,
    *,
    mean: np.ndarray,
    sd: np.ndarray,
    n_hidden: int,
    width: int,
    lr: float,
    betas: tuple[float, float] | list[float] | np.ndarray,
    eps: float,
    weight_decay: float,
    epochs: int,
    batch_size: int,
    seed: int,
    device: str,
) -> tuple[np.ndarray, np.ndarray, np.float64]:
    """Train deterministic float64 S-MLP and return (w_refined, g, frac_clipped)."""
    if not isinstance(device, str) or device not in ("cpu", "cuda"):
        raise MLPRefusal(f"device must be 'cpu' or 'cuda'; got {device!r}.")

    n_hidden_i = _validate_int_param(n_hidden, "n_hidden")
    width_i = _validate_int_param(width, "width")
    epochs_i = _validate_int_param(epochs, "epochs")
    batch_size_i = _validate_int_param(batch_size, "batch_size")
    seed_i = _validate_int_param(seed, "seed")
    lr_f = _validate_float_param(lr, "lr")
    betas_t = _validate_betas(betas)
    eps_f = _validate_float_param(eps, "eps")
    wd_f = _validate_float_param(weight_decay, "weight_decay")

    if n_hidden_i not in (2, 3):
        raise MLPRefusal(f"n_hidden must be in {{2, 3}}; got {n_hidden_i}.")
    if not (32 <= width_i <= 128):
        raise MLPRefusal(f"width must be in [32, 128]; got {width_i}.")
    if lr_f <= 0.0:
        raise MLPRefusal(f"lr must be > 0; got {lr_f}.")
    if eps_f <= 0.0:
        raise MLPRefusal(f"eps must be > 0; got {eps_f}.")
    if wd_f < 0.0:
        raise MLPRefusal(f"weight_decay must be >= 0; got {wd_f}.")
    if epochs_i < 1:
        raise MLPRefusal(f"epochs must be >= 1; got {epochs_i}.")
    if batch_size_i < 1:
        raise MLPRefusal(f"batch_size must be >= 1; got {batch_size_i}.")

    feat_np = _validate_float64_array(feat, "feat")
    sw_np = _validate_float64_array(signed_w, "signed_w")
    mean_np = _validate_float64_array(mean, "mean")
    sd_np = _validate_float64_array(sd, "sd")

    if feat_np.ndim != 2 or feat_np.shape[0] < 1 or feat_np.shape[1] < 1:
        raise MLPRefusal(f"feat must be 2-D (n, d) with n >= 1, d >= 1; got shape {feat_np.shape}.")
    n, d = feat_np.shape
    if sw_np.ndim != 1 or sw_np.shape != (n,):
        raise MLPRefusal(f"signed_w must be 1-D with shape ({n},); got {sw_np.shape}.")
    if mean_np.ndim != 1 or mean_np.shape != (d,):
        raise MLPRefusal(f"mean must be 1-D with shape ({d},); got {mean_np.shape}.")
    if sd_np.ndim != 1 or sd_np.shape != (d,):
        raise MLPRefusal(f"sd must be 1-D with shape ({d},); got {sd_np.shape}.")
    if np.any(sd_np <= 0.0):
        raise MLPRefusal("sd must be strictly positive (> 0) for every feature.")

    abs_w = np.abs(sw_np)
    if np.any(abs_w == 0.0):
        raise MLPRefusal("Every row must have |signed_w| > 0; found zero weight.")

    labels = sw_np > 0.0
    with np.errstate(over="ignore", invalid="ignore"):
        mean_abs_w = float(np.mean(abs_w))
        pos_w = float(np.sum(abs_w[labels]))
        neg_w = float(np.sum(abs_w[~labels]))
        v_np = abs_w / mean_abs_w
        z_np = (feat_np - mean_np) / sd_np

    if not (math.isfinite(mean_abs_w) and mean_abs_w > 0.0 and math.isfinite(pos_w) and math.isfinite(neg_w)):
        raise MLPRefusal("Intermediate signed_w totals overflowed float64 or became non-finite.")
    if pos_w <= 0.0 or neg_w <= 0.0:
        raise MLPRefusal("Both classes (signed_w > 0 and signed_w < 0) must have positive total weight.")
    if not np.all(np.isfinite(v_np)):
        raise MLPRefusal("Normalized weights v overflowed float64 or became non-finite.")
    if not np.all(np.isfinite(z_np)):
        raise MLPRefusal("Standardized features z = (feat - mean) / sd overflowed float64 or became non-finite.")

    if device == "cuda":
        _validate_cuda_workspace()
    _enforce_deterministic_mode()

    torch.manual_seed(seed_i)
    model = _build_mlp(d, n_hidden_i, width_i, device)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=lr_f,
        betas=betas_t,
        eps=eps_f,
        weight_decay=wd_f,
        amsgrad=False,
        maximize=False,
        foreach=False,
    )

    z_t = torch.tensor(z_np, dtype=torch.float64, device=device)
    y_t = torch.tensor(labels.astype(np.float64), dtype=torch.float64, device=device)
    v_t = torch.tensor(v_np, dtype=torch.float64, device=device)

    gen = torch.Generator(device="cpu")
    gen.manual_seed(seed_i)

    model.train()
    for _ in range(epochs_i):
        perm = torch.randperm(n, generator=gen, device="cpu")
        perm_dev = perm if device == "cpu" else perm.to(device)
        for start in range(0, n, batch_size_i):
            idx = perm_dev[start : start + batch_size_i]
            optimizer.zero_grad()
            logits = _squeeze_logits(model(z_t[idx]))
            loss = _minibatch_loss(logits, y_t[idx], v_t[idx])
            if not bool(torch.isfinite(loss).item()):
                raise MLPRefusal("Non-finite minibatch loss encountered during training.")
            loss.backward()
            optimizer.step()

    model.eval()
    with torch.no_grad():
        eval_logits = _squeeze_logits(model(z_t))
    if not bool(torch.all(torch.isfinite(eval_logits)).item()):
        raise MLPRefusal("Non-finite evaluation logits encountered.")

    g = np.clip(
        torch.sigmoid(eval_logits).detach().cpu().numpy(),
        1e-6,
        1.0 - 1e-6,
    ).astype(np.float64, copy=False)
    two_g_minus_one = 2.0 * g - 1.0
    w_refined = (abs_w * np.maximum(0.0, two_g_minus_one)).astype(np.float64, copy=False)
    frac_clipped = np.float64(np.mean(two_g_minus_one < 0.0))
    return w_refined, g, frac_clipped
