#!/usr/bin/env python3
"""One scalar-5D OmniFold unfold for the s5c campaign, from the ROOT-free npz inputs.

Authority: docs/orchestration/AUTHORIZATION-20260924-scalar5d-campaign-activation.md (plan §§2, 6).
The loop is the production ``omnifold_nn_core.omnifold_loop`` and the cross-section extraction is
``xsec_nd.extract_cross_section_nd``, exactly as ``bootstrap_nd.py`` calls them; only the LightGBM
parameters differ between configurations, and nothing in the production modules is edited.

Estimator configurations (candidate families of the s5c contract):

``production``
    ``omnifold_nn_core.make_estimators`` unchanged: ``random_state=seed`` and LightGBM defaults
    otherwise.  With no bagging or feature subsampling, the seed's main reach is LightGBM's random
    ``bin_construct_sample_cnt`` (default 200,000) row sample that sets the histogram bin edges.
``full_binning``
    ``production`` plus ``bin_construct_sample_cnt`` above any row count, so bin edges come from
    every row and not from a seed-chosen sample.
``deterministic``
    ``full_binning`` plus ``deterministic=True``, ``force_row_wise=True`` and a fixed
    ``num_threads`` (the knobs of ``z_reproducibility.Z_REPRO_KNOBS``, with the thread count set to
    the allocation's instead of 1, which is unaffordable on 32.85M rows).

``--permute-seed`` permutes the row order of the MC and data arrays consistently.  In exact
arithmetic the result is invariant, so any movement measures sensitivity to an irrelevant choice.

The factory patch is PROVEN to reach the loop: every estimator the loop builds is recorded and the
run refuses to write its product unless exactly one factory call happened and each of its three
estimators carries the configuration's parameters.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import threading
import time
import types
import weakref
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_ND = str(Path(__file__).resolve().parent)
if _ND not in sys.path:
    sys.path.insert(0, _ND)
import omnifold_nn_core as onc  # noqa: E402
from xsec_nd import extract_cross_section_nd, total_xsec  # noqa: E402

CONFIGS = ("production", "full_binning", "deterministic")
ALL_ROWS = 2**31 - 1  # LightGBM uses min(bin_construct_sample_cnt, num_data)


def config_params(config: str, threads: int) -> dict:
    if config == "production":
        return {}
    extra = {"bin_construct_sample_cnt": ALL_ROWS}
    if config == "deterministic":
        extra.update(deterministic=True, force_row_wise=True, num_threads=int(threads))
    return extra


@contextmanager
def estimator_config(extra: dict, record: list):
    """Rebind ``omnifold_nn_core.make_estimators`` for the duration of one loop.

    ``omnifold_loop`` resolves ``make_estimators`` in its module's globals at call time, so the
    rebinding is what it calls; ``record`` receives every estimator's parameters as evidence.
    """
    original = onc.make_estimators

    def factory(kind, nvars, seed=None):
        estimators = original(kind, nvars, seed=seed)
        for est in estimators:
            if extra:
                est.set_params(**extra)
        record.append([est.get_params() for est in estimators])
        return estimators

    onc.make_estimators = factory
    try:
        yield
    finally:
        onc.make_estimators = original


def sha256_path(path: Path, chunk: int = 1 << 24) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                return h.hexdigest()
            h.update(block)


def load_inputs(npz_path: Path) -> dict:
    d = np.load(npz_path, allow_pickle=True)
    keys = ("MCgen", "MCreco", "measured", "pass_reco", "pass_truth", "w_truth", "w_reco",
            "measured_weights", "denom_nd", "flux", "data_pot", "n_nucleons", "nedges")
    out = {k: d[k] for k in keys}
    if COMP_KEY in d.files:                       # KNOWN_ISSUES 113: a serialized replica keeps its completeness (read 2)
        out[COMP_KEY] = d[COMP_KEY]
        _register(out["w_truth"])                 # and stays a replica: dropping the key later refuses (read 3)
    out["edges"] = [np.asarray(d[f"edges_{i}"], float) for i in range(int(d["nedges"]))]
    return out


# The variables of an unfolding, in the order of an input file's columns: the muon pair, then the file's ``axes``.
VARIABLES = ("pt", "pz", "eavail", "q3", "W")
MUON = ("pt", "pz")


def file_variables(npz_path: Path) -> tuple:
    """The variables of an input file, from its own ``axes``."""
    with np.load(npz_path, allow_pickle=True) as d:
        return MUON + tuple(str(x) for x in d["axes"])


def select_variables(inputs: dict, bkg: dict, variables, names=VARIABLES) -> tuple[dict, dict]:
    """``inputs`` and ``bkg`` with only ``variables``; everything after this call unfolds in those alone.

    THE SETTING that makes this program unfold in two to five variables. Call it LAST before
    ``s5n_pseudo.build_data``: after a universe's weights are in place, before any replica is drawn. ``names`` are the
    columns of ``inputs`` (``file_variables``). With all of them, in order, both mappings come back unchanged.
    The variables must include pT (the flux axis) and p_parallel (the window) and keep the file's order.

    Events keep their rows, flags and weights. The window then cuts in the chosen variables only.
    THE TRUTH DENOMINATOR is remade from the truth-passing rows. It cannot be summed out of ``denom_nd``: an event
    without a true value in a dropped variable lies outside every one of its cells, yet belongs to the smaller
    result. That is allowed only if the file's rows ARE its denominator, which is checked in the file's own cells
    (completeness 1 to 1e-6 wherever either is filled) and refused otherwise. Not tighter: a detector universe's
    event weights are stored in single precision, its ``denom_nd`` was summed from doubles (s5p_input_dumps).
    ``measured_weights`` (a purity binned in all of the file's variables) is dropped: the refined path never reads it."""
    names, variables = tuple(names), tuple(variables)
    if len(set(names)) != len(names) or len(set(variables)) != len(variables):
        raise ValueError("a variable is named twice")
    if len(names) != inputs["MCgen"].shape[1] or len(names) != len(inputs["edges"]):
        raise ValueError(f"{len(names)} names for {inputs['MCgen'].shape[1]} columns and {len(inputs['edges'])} axes")
    if [n for n in names if n in variables] != list(variables):
        raise ValueError(f"variables {variables} are not a selection of {names} in their order")
    if variables[:2] != MUON:
        raise ValueError(f"variables {variables} do not start with {MUON}")
    if variables == names:
        return inputs, bkg
    cols = [names.index(v) for v in variables]
    m = np.asarray(inputs["pass_truth"], bool)
    w = completeness_weights(inputs)[m]
    gen = inputs["MCgen"][m]

    def hist(c, edges):
        return np.histogramdd(np.column_stack([gen[:, k] for k in c]), bins=edges, weights=w)[0]

    full, dn = hist(range(len(names)), inputs["edges"]), np.asarray(inputs["denom_nd"], float)
    if dn.shape != full.shape or not np.allclose(full, dn, rtol=1e-6, atol=0.0):
        raise RuntimeError("the truth-passing rows are not the file's truth denominator: its smaller-dimensional "
                           "denominator cannot be made from them")
    out = {k: v for k, v in inputs.items() if k != "measured_weights"}
    for key in ("MCgen", "MCreco", "measured"):
        out[key] = inputs[key][:, cols]
    out["edges"] = [inputs["edges"][k] for k in cols]
    out["denom_nd"] = hist(cols, out["edges"])
    small = {k: v for k, v in bkg.items() if k != "bkg_nd"}
    small["bkg_reco"] = bkg["bkg_reco"][:, cols]
    return out, small


# KNOWN_ISSUES 113. The completeness the extraction divides by is ofin / denom_nd, and denom_nd is never resampled.
# A replica's resampled w_truth would give it its own c_b = sum(pm*w)/sum(w) per cell, which the central value does
# not carry. So a replica keeps the UN-resampled truth weights under COMP_KEY, and every completeness takes ofin from
# them: the central value's c, bit for bit. Training inputs, and every Poisson stream, are unchanged. RE-2's KI-84 fix
# (re2_driver.py, "completeness uses the un-resampled MC truth weights") is the same rule in 2D.
COMP_KEY = "w_truth_comp"


_STATE_NAME = "minerva_omnifold_known_issues_113_state"


def _new_state() -> types.ModuleType:
    s = types.ModuleType(_STATE_NAME)
    s.replica_truth = {}            # id -> weakref of a replica's resampled w_truth, registered by mark_replica
    s.lock = threading.RLock()      # guards swaps
    s.swaps = {}                    # id(trace module) -> {"module", "depth", "original", "wrapper"}
    return s


# ONE registry and swap state per process, shared by every instance of this module: a reload or a second import
# under another name (importlib by path, a different sys.path entry) must not start an empty registry (read 1).
_K113 = sys.modules.setdefault(_STATE_NAME, _new_state())
if not (isinstance(getattr(_K113, "replica_truth", None), dict) and isinstance(getattr(_K113, "swaps", None), dict)
        and callable(getattr(getattr(_K113, "lock", None), "acquire", None))):
    raise RuntimeError(f"sys.modules[{_STATE_NAME!r}] is not KNOWN_ISSUES 113's state (read 2)")
_REPLICA_TRUTH = _K113.replica_truth


def _register(w) -> None:
    k, reg = id(w), _REPLICA_TRUTH      # the callback cleans the dictionary it registered into (read 2)
    reg[k] = weakref.ref(w, lambda r, k=k, reg=reg: reg.pop(k) if reg.get(k) is r else None)


def mark_replica(rep: dict, source: dict) -> dict:
    """A replica built from ``source`` keeps its source's un-resampled truth weights under COMP_KEY, and its resampled
    ``w_truth`` array is registered, so a completeness that receives that array WITHOUT COMP_KEY refuses (a caller
    copied a fixed key list and dropped it) instead of dividing by the replica's own c_b. Call after rep["w_truth"].
    Not detected: a caller that COPIES w_truth (a cast or a fancy index) and drops COMP_KEY (KNOWN_ISSUES 113)."""
    rep[COMP_KEY] = completeness_weights(source)
    _register(rep["w_truth"])
    return rep


def is_marked_replica_truth(w) -> bool:
    r = _REPLICA_TRUTH.get(id(w))
    return r is not None and r() is w


def completeness_weights(d: dict) -> np.ndarray:
    """The truth weights a completeness's numerator uses: the un-resampled ones a replica carries, else w_truth.
    Refuses a registered replica's w_truth that arrives without them (KNOWN_ISSUES 113)."""
    if COMP_KEY in d:
        return d[COMP_KEY]
    if is_marked_replica_truth(d["w_truth"]):
        raise RuntimeError("KNOWN_ISSUES 113: a bootstrap replica reached the completeness without its un-resampled "
                           f"truth weights ({COMP_KEY}); run its unfold inside s5c_unfold.completeness_forwarding()")
    return d["w_truth"]


def forward_completeness(exp: dict, unf_in: dict) -> dict:
    """Carry a replica's COMP_KEY from its experiment into the unfold inputs built from it."""
    if COMP_KEY in exp:
        unf_in[COMP_KEY] = exp[COMP_KEY]
    return unf_in


@contextmanager
def completeness_forwarding():
    """For the duration, ``s5e_trace.unf_inputs`` (a fixed key list, byte-frozen: ensemble_data pins it) forwards
    COMP_KEY. Every s5p_numerics.unfold_one replica path needs it: seeds and set A (ensemble_data's writer),
    LL5D stat (ll5d_b -> fd_1b_mc.stat_experiment -> unfold_one), fd_xcov's mapped replica.
    Scopes are counted per trace MODULE OBJECT, not nested by saving the binding: the swap is installed on the module
    the scope resolved when the first open scope on it enters, and removed when the last one exits, so overlapping
    scopes (threads, or exits out of order) neither drop it while one is open nor leave it installed (read 1). Each
    scope pins its state, its module and its slot at entry, and an interrupted entry rolls back (read 2).
    The wrapper object is the ownership token (read 3): a scope joins the live slot only if the module's binding IS that
    slot's wrapper, else (the binding was replaced: an in-place reload, an interrupted exit) it installs a fresh one;
    and a scope restores the binding only if it still IS its own wrapper, so it never clobbers another binding."""
    import s5e_trace
    state, mod, slot, counted = _K113, s5e_trace, None, False
    try:
        with state.lock:
            live = state.swaps.get(id(mod))
            if live is not None and live["module"] is mod and mod.unf_inputs is live["wrapper"]:
                slot = live
            else:
                original = mod.unf_inputs

                def unf_inputs(exp, feat, w_ref):
                    return forward_completeness(exp, original(exp, feat, w_ref))
                slot = {"module": mod, "depth": 0, "original": original, "wrapper": unf_inputs}
                mod.unf_inputs = unf_inputs
                state.swaps[id(mod)] = slot
            slot["depth"] += 1
            counted = True
        yield
    finally:
        with state.lock:
            if slot is not None:
                if counted:
                    slot["depth"] -= 1
                if slot["depth"] <= 0:
                    if mod.unf_inputs is slot["wrapper"]:
                        mod.unf_inputs = slot["original"]
                    if state.swaps.get(id(mod)) is slot:
                        del state.swaps[id(mod)]


def permute(inputs: dict, seed: int) -> dict:
    completeness_weights(inputs)          # KNOWN_ISSUES 113: refuses a registered replica that lost COMP_KEY
    rng = np.random.default_rng(seed)
    n_mc = inputs["MCgen"].shape[0]
    n_data = inputs["measured"].shape[0]
    pm, pd = rng.permutation(n_mc), rng.permutation(n_data)
    out = dict(inputs)
    for key in ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco"):
        out[key] = inputs[key][pm]
    if COMP_KEY in inputs:                                               # KNOWN_ISSUES 113: per MC row, like w_truth
        out[COMP_KEY] = inputs[COMP_KEY][pm]
        _register(out["w_truth"])                                        # the permuted replica is still a replica
    for key in ("measured", "measured_weights"):
        out[key] = inputs[key][pd]
    return out


def unfold(inputs: dict, config: str, seed: int, threads: int, iters: int) -> tuple[np.ndarray, list]:
    record: list = []
    extra = config_params(config, threads)
    d = inputs
    with estimator_config(extra, record):
        _, wpush = onc.omnifold_loop(
            d["MCgen"], d["MCreco"], d["measured"], d["pass_reco"], d["pass_truth"],
            np.ones(len(d["measured"]), bool), iters, kind="lgbm",
            MCgen_weights=d["w_truth"], MCreco_weights=d["w_reco"],
            measured_weights=d["measured_weights"], seed=seed, verbose=False)
    if len(record) != 1:
        raise RuntimeError(f"expected one estimator-factory call, saw {len(record)}")
    for params in record[0]:
        for key, value in extra.items():
            if params.get(key) != value:
                raise RuntimeError(f"estimator parameter {key}={params.get(key)!r}, wanted {value!r}")
    m = d["pass_truth"]
    edges = d["edges"]
    samp = np.column_stack([d["MCgen"][m, i] for i in range(d["MCgen"].shape[1])])
    unf, _ = np.histogramdd(samp, bins=edges, weights=wpush * d["w_truth"][m])
    ofin, _ = np.histogramdd(samp, bins=edges, weights=completeness_weights(d)[m])   # KNOWN_ISSUES 113
    dn = d["denom_nd"]
    comp = np.zeros_like(ofin)
    nz = dn > 0
    comp[nz] = ofin[nz] / dn[nz]
    xs, _ = extract_cross_section_nd(unf, comp, d["flux"], float(d["data_pot"]),
                                     float(d["n_nucleons"]), edges)
    return xs, record[0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--npz", type=Path, required=True)
    ap.add_argument("--config", choices=CONFIGS, required=True)
    ap.add_argument("--estimator-seed", type=int, required=True)
    ap.add_argument("--permute-seed", type=int, default=None)
    ap.add_argument("--threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--iters", type=int, default=5)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--expect-npz-sha256", default=None)
    a = ap.parse_args(argv)

    if a.out.exists():
        print(f"refusing to overwrite {a.out}", file=sys.stderr)
        return 3
    t0 = time.time()
    npz_sha = sha256_path(a.npz)
    if a.expect_npz_sha256 and npz_sha != a.expect_npz_sha256:
        print(f"input {a.npz} sha256 {npz_sha} != expected {a.expect_npz_sha256}", file=sys.stderr)
        return 4
    inputs = load_inputs(a.npz)
    if a.permute_seed is not None:
        inputs = permute(inputs, a.permute_seed)
    t1 = time.time()
    xs, params = unfold(inputs, a.config, a.estimator_seed, a.threads, a.iters)
    t2 = time.time()
    import lightgbm

    meta = {
        "schema": "s5c-unfold/1",
        "config": a.config,
        "estimator_seed": a.estimator_seed,
        "permute_seed": a.permute_seed,
        "threads": a.threads,
        "iters": a.iters,
        "extra_params": config_params(a.config, a.threads),
        "estimator_params": params,
        "input_npz": str(a.npz),
        "input_npz_sha256": npz_sha,
        "code_sha256": {
            "s5c_unfold.py": sha256_path(Path(__file__).resolve()),
            "omnifold_nn_core.py": sha256_path(Path(onc.__file__).resolve()),
        },
        "lightgbm": lightgbm.__version__,
        "numpy": np.__version__,
        "host": platform.node(),
        "slurm_job": os.environ.get("SLURM_JOB_ID"),
        "slurm_array_task": os.environ.get("SLURM_ARRAY_TASK_ID"),
        "seconds_load": round(t1 - t0, 3),
        "seconds_unfold": round(t2 - t1, 3),
        "total_xsec": float(total_xsec(xs, inputs["edges"])),
    }
    tmp = a.out.with_name(a.out.name + ".partial.npz")
    np.savez_compressed(tmp, xsec_flat=xs.ravel(order="C"), shape=np.array(xs.shape),
                        meta=json.dumps(meta, default=str))
    os.replace(tmp, a.out)
    print(json.dumps({k: meta[k] for k in ("config", "estimator_seed", "permute_seed",
                                            "seconds_unfold", "total_xsec")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
