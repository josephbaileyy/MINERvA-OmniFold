"""The 2D run's rule for simulated events without a true q3 or W when another generator changes the starting shape.

Decided by the director on 26 December 2026. It is an ASSUMPTION, and the record and the text call it one.

A generator changes each event's weight by a ratio for its cell in five variables. An event without a true q3 or W has no
such cell, so version 2 leaves its ratio at 1, whatever the generator says about its pT and p_parallel. In the 2D run
it gets the average ratio of the other events in its bin of true pT and p_parallel:

    r = sum(w r) / sum(w)   over the truth-passing events of that bin that have all their true values, inside the grid,

with w the simulation's own truth weight, in the bins of the unfolding (the file's edges). If a bin has no other event,
the ratio stays 1; those events are counted and printed.

An event with all its true values, but outside the file's grid in one of the other variables, has no cell either: its
ratio is 1 (``pvl_lib.row_weight``). It keeps that 1 and is left out of the average, which it would pull towards 1. These
events are counted and printed, with their share of the truth weight.

``fill(inputs, r)`` returns the ratios with these filled in, and the counts. ``filled(lib)`` puts that right before
``pvl_lib.prior_inputs``, for one run in pT and p_parallel. No other run may use it: with all five variables the result
of version 2 would change.
"""
import contextlib
import json

import numpy as np

MUON = ("pt", "pz")


def fill(inputs: dict, r: np.ndarray) -> tuple[np.ndarray, dict]:
    gen, passed = np.asarray(inputs["MCgen"]), np.asarray(inputs["pass_truth"], bool)
    w, r = np.asarray(inputs["w_truth"], float), np.asarray(r, float)
    if gen.shape[1] < 3 or not len(gen) == len(passed) == len(w) == len(r):
        raise ValueError("needs the file with all its variables and one ratio per event")
    without = np.any(gen[:, 2:] < -9000, axis=1)
    if np.any(r[without] != 1):
        raise ValueError("an event without a true value already has a ratio")
    if not (np.isfinite(r).all() and (r > 0).all()):
        raise ValueError("a ratio is not a positive number")
    edges = [np.asarray(e, float) for e in inputs["edges"]]
    if len(edges) != gen.shape[1]:
        raise ValueError("not one list of edges per variable")
    at = [np.searchsorted(e, gen[:, k].astype(float), "right") - 1 for k, e in enumerate(edges)]
    for k, e in enumerate(edges):
        at[k][gen[:, k] == e[-1]] = len(e) - 2                     # the last bin holds its upper edge, as in numpy's histograms
    covered = [(i >= 0) & (i < len(e) - 1) for i, e in zip(at, edges)]
    inside, grid = covered[0] & covered[1] & passed, np.logical_and.reduce(covered[2:])
    if np.any(r[inside & ~grid] != 1):
        raise ValueError("an event outside the grid already has a ratio")
    n = (len(edges[0]) - 1) * (len(edges[1]) - 1)
    bin_ = at[0] * (len(edges[1]) - 1) + at[1]
    others, these, beyond = inside & grid, inside & without, inside & ~without & ~grid
    total = np.bincount(bin_[others], w[others], n)
    mean = np.divide(np.bincount(bin_[others], (w * r)[others], n), total, out=np.ones(n), where=total > 0)
    out = r.copy()
    out[these] = mean[bin_[these]]
    return out, {"rule": "assumption: average ratio of the other events in the same pT-p_parallel bin",
                 "events without a true value": int(without.sum()), "given the average": int((total[bin_[these]] > 0).sum()),
                 "no other event in the bin, ratio 1": int((total[bin_[these]] <= 0).sum()),
                 "outside the bins or not truth-passing, ratio 1": int((without & ~inside).sum()),
                 "outside the grid in another variable, ratio 1, not in the average": int(beyond.sum()),
                 "their share of the bins' truth weight": float(w[beyond].sum() / w[inside].sum()) if beyond.any() else 0.0}


@contextlib.contextmanager
def filled(lib, variables):
    """``lib`` is pvl_lib. Yields a list that receives the counts. The rule must have been used exactly once."""
    if tuple(variables) != MUON:
        raise ValueError(f"the rule is for {MUON} only, not {tuple(variables)}")
    own, facts = lib.prior_inputs, []

    def prior_inputs(inputs, r, *a, **k):
        r, f = fill(inputs, r)
        facts.append(f)
        print(json.dumps({"generator ratio": f}), flush=True)
        return own(inputs, r, *a, **k)

    lib.prior_inputs = prior_inputs
    try:
        yield facts
    finally:
        lib.prior_inputs = own
    if len(facts) != 1:
        raise RuntimeError(f"the rule was used {len(facts)} times, not once")
