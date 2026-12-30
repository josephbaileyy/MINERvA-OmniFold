#!/usr/bin/env python3
"""The loop tests' two networks for all three fits of the loop, on a processor or on a GPU.

THE NETWORK IS NOT RE-IMPLEMENTED. ``loop_tests/net_estimator.NetEstimator`` makes every fit. ``on_device`` only moves its model
and its arrays to the GPU and collects an epoch's losses there, so that no step waits for the processor. On a processor the
result is the unchanged class's, bit for bit (test_nr_net.py).

``NetRole`` stands in for one of the loop's three estimators. The loop (``omnifold_nn_core.omnifold_loop``) and the extraction
(``s5c_unfold.unfold``) stay as they are. LightGBM's settings, which ``s5c_unfold.unfold`` sets and checks, are kept and not used.
"""
from __future__ import annotations

import hashlib
import math
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parents[1]
for _p in (_ND, _ND / "loop_tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import lp_design  # noqa: E402
import net_estimator as NE  # noqa: E402

UNDEFINED = -9999.0  # a true value that doesn't exist, as in loop_tests/lp_arms.py
MIN_WEIGHT = 1e-6  # the smallest answer of the missed-event fit, as in lp_arms.py: a network can go below zero
ROLES = ("step1", "step2", "reg")
CUBLAS = ":4096:8"


def defined(X: np.ndarray) -> np.ndarray:
    """``lp_arms.defined``: an undefined value becomes its column's smallest defined one.

    The shift moves the undefined value as well (-9999 becomes -9999.0004), so it is looked for in float32, where it is back. Left
    in, it would reach the network as a number: every shifted run would then differ from the unshifted one, and not by rounding."""
    X = np.array(X, copy=True)
    for c in range(X.shape[1]):
        bad = X[:, c].astype(np.float32) == UNDEFINED
        if bad.any():
            if bad.all():
                raise ValueError(f"column {c} has no defined value")
            X[bad, c] = X[~bad, c].min()
        if X[:, c].min() < 0.9 * UNDEFINED:
            raise ValueError(f"column {c} still has an undefined value")
    return X


def repeatable(device: str):
    """PyTorch's repeatable mode. Has to be called before the first use of the GPU."""
    if device != "cpu":
        if os.environ.get("CUBLAS_WORKSPACE_CONFIG") != CUBLAS:
            raise RuntimeError(f"CUBLAS_WORKSPACE_CONFIG has to be {CUBLAS} before the program starts")
    import torch
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    if device != "cpu" and not torch.cuda.is_available():
        raise RuntimeError("no GPU")
    return torch


@contextmanager
def on_device(device: str):
    """For one fit: the class's own model maker and epoch, with the arrays on ``device``."""
    make, epoch = NE._make_model, NE._run_epoch
    kept: dict = {}

    def make_model(torch, *a):
        return make(torch, *a).to(device)

    def run_epoch(torch, model, X, y, weights, rows, batch_size, loss_fn, optimizer=None):
        if not kept:
            kept.update(X=X.to(device), y=y.to(device), w=weights.to(device), of=(id(X), id(y), id(weights)))
        if kept["of"] != (id(X), id(y), id(weights)):
            raise RuntimeError("the arrays changed within a fit")
        training = optimizer is not None
        model.train(training)
        order = torch.tensor(rows, device=device)
        starts = range(0, len(rows), batch_size)
        losses = torch.empty(len(starts), dtype=torch.float32, device=device)
        with torch.set_grad_enabled(training):
            for i, start in enumerate(starts):
                batch = order[start:start + batch_size]
                logits = model(kept["X"][batch]).flatten()
                loss = (loss_fn(logits, kept["y"][batch], reduction="none") * kept["w"][batch]).mean()
                losses[i] = loss.detach()
                if training:
                    optimizer.zero_grad(set_to_none=True)
                    loss.backward()
                    optimizer.step()
        total = 0.0
        for start, value in zip(starts, losses.cpu().tolist(), strict=True):
            if not math.isfinite(value):
                raise FloatingPointError(f"non-finite {'training' if training else 'validation'} loss")
            total += value * min(batch_size, len(rows) - start)
        return total / len(rows)

    NE._make_model, NE._run_epoch = make_model, run_epoch
    try:
        yield
    finally:
        NE._make_model, NE._run_epoch = make, epoch
        kept.clear()


class DeviceNet(NE.NetEstimator):
    """The loop tests' class, fitted and asked on ``device``."""

    device = "cpu"

    def fit(self, X, y, sample_weight=None):
        with on_device(self.device):
            return super().fit(X, y, sample_weight)

    def _raw_prediction(self, X):
        model = self._model
        if model is None or self.device == "cpu":
            return super()._raw_prediction(X)
        self._model = lambda features: model(features.to(self.device)).cpu()
        try:
            return super()._raw_prediction(X)
        finally:
            self._model = model


def make(name: str, seed: int, regression: bool, device: str, threads: int) -> DeviceNet:
    """A new network with the loop tests' declared settings (``lp_probe.net_maker``)."""
    n, c = lp_design.NETS[name], lp_design.NET_COMMON
    net = DeviceNet(regression=regression, layer_sizes=n["layers"], activation=c["activation"], epochs=n["epochs"],
                    batch_size=c["batch_size"], lr=n["learning_rate"], final_lr=n["final_learning_rate"],
                    validation_fraction=c["validation_share"], patience=n["patience"], seed=seed, num_threads=threads)
    net.device = device
    return net


def reached(X: np.ndarray, scaling) -> int:
    """How many of the numbers that a network really gets differ from those of the unshifted inputs.

    A shift is at most half a unit in the last float32 digit, so rounding ``X`` to float32 gives the unshifted input back. The
    network's own scaling of that input is not rebuilt: the same scaling is used for both, so this counts the shift of the event
    itself and leaves out the (much smaller) change of the scaling."""
    changed = 0
    for i in range(0, len(X), NE._FEATURE_CHUNK):
        x = np.asarray(X[i:i + NE._FEATURE_CHUNK])
        changed += int(np.sum(NE._scale_chunk(x, scaling) != NE._scale_chunk(x.astype(np.float32), scaling)))
    return changed


class NetRole:
    """One of the loop's three estimators, fitted by a network."""

    def __init__(self, role: str, name: str, seed: int, device: str, threads: int, log: list):
        self.role, self.name, self.seed, self.device, self.threads, self.log = role, name, seed, device, threads, log
        self.unused = {}
        self.net = None

    def get_params(self, deep: bool = True) -> dict:
        return dict(self.unused)

    def set_params(self, **kw):
        self.unused.update(kw)
        return self

    def fit(self, X, y, sample_weight=None):
        X = defined(X)
        self.net = make(self.name, self.seed, self.role == "reg", self.device, self.threads)
        self.net.fit(X, y, sample_weight)
        n = self.net
        self.log.append({
            "role": self.role, "rows": int(len(X)), "settings": n.get_params(), "epochs": n.n_epochs_, "best_epoch": n.best_epoch_,
            "parameters": n.n_parameters_, "seconds": round(n.seconds_, 3), "device": next(n._model.parameters()).device.type,
            "reached": reached(X, n._scaling), "input_sha256": hashlib.sha256(np.ascontiguousarray(X)).hexdigest(),
            "model_sha256": model_sha256(n._model), "last_loss": [n.train_loss_[-1], n.validation_loss_[-1]]})
        return self

    def predict_proba(self, X):
        return self.net.predict_proba(defined(X))

    def predict(self, X):
        out = self.net.predict(defined(X))
        self.log[-1]["below_min_weight"] = int(np.sum(out < MIN_WEIGHT))
        return np.maximum(out, MIN_WEIGHT)


def model_sha256(model) -> str:
    """Of all fitted numbers, so that two runs can be compared fit by fit."""
    h = hashlib.sha256()
    for name, value in model.state_dict().items():
        h.update(name.encode())
        h.update(value.cpu().numpy().tobytes())
    return h.hexdigest()


def factory(name: str, net_seed: int, device: str, threads: int, log: list):
    """Takes the place of ``omnifold_nn_core.make_estimators``. The loop's own seed belongs to the trees and isn't used."""
    def make_estimators(kind, nvars, seed=None):
        return tuple(NetRole(r, name, net_seed, device, threads, log) for r in ROLES)
    return make_estimators
