#!/usr/bin/env python3
"""FDBIAS A0-N (a): the paired, deterministic recompute of one product's truth (DRAFT; NOT RUN, NOT BOUND).

The director ruled option (a) on 2026-12-06. Each product's xtrue_flat is recomputed from the pinned MC inputs and that
product's own seed, through the PRODUCER'S functions. It is then compared with the product under §7's tolerances via
the accepted a0n_truth.compare (per bin, mask, norm, 16 integrals; X_T finite and positive).
- inputs: s5c_unfold.load_inputs(npz), the loader both producers use (s5n_pseudo.py:404; s5p_nullexp.py:295);
- the half: is_b = s5c_pseudo.half_mask(n, split_key). The product's recorded split_key must equal
  s5c_pseudo.split_key_for(seed) (s5c_pseudo.py:278-281);
- r, rebuilt as the producer built it:
  - s5e and Stage 0c (s5n_pseudo batch): s5n_pseudo.truth_weight(truth, inputs, amplitude, ratio) (s5n_pseudo.py:94-99),
    with the committed E_avail ratio for eavail_shape;
  - A7 f4 (s5p_nullexp): s5p_truths.hypothesis_weight(MCgen, edges, w_truth, hypothesis, 1.0) (s5p_nullexp.py:298),
    from the committed hypothesis file. A fine hypothesis also reads its pinned rho npz (s5p_truths.load_fine_rho);
- the truth: s5n_pseudo.true_xsec(inputs, is_b, r) (s5n_pseudo.py:170-186), the function the producers call.
Arrays never leave this module. Callers get counts, first indices and verdicts.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np


class Refusal(Exception):
    pass


def producers(repo: Path):
    """The producer modules, imported from the repository's nd-unfolding (s5p_truths installed, as s5p_nullexp does)."""
    sys.path.insert(0, str(repo / "nd-unfolding"))
    import s5c_pseudo
    import s5c_unfold
    import s5n_pseudo
    import s5p_truths
    s5p_truths.install(s5n_pseudo)
    return {"s5c_pseudo": s5c_pseudo, "s5c_unfold": s5c_unfold, "s5n_pseudo": s5n_pseudo, "s5p_truths": s5p_truths}


def r_for(P: dict, inputs: dict, kind: str, spec: dict) -> np.ndarray:
    """kind 's5n': spec {truth, amplitude, ratio (dict or None)}; kind 'hypothesis': spec {hypothesis (dict)}."""
    if kind == "s5n":
        return np.asarray(P["s5n_pseudo"].truth_weight(spec["truth"], inputs, float(spec["amplitude"]),
                                                       spec.get("ratio")), float)
    if kind == "hypothesis":
        return np.asarray(P["s5p_truths"].hypothesis_weight(inputs["MCgen"], inputs["edges"], inputs["w_truth"],
                                                            spec["hypothesis"], 1.0), float)
    raise Refusal(f"unknown producer kind {kind}")


def recompute(P: dict, inputs: dict, seed: int, split_key: int, r: np.ndarray) -> np.ndarray:
    if int(split_key) != P["s5c_pseudo"].split_key_for(int(seed)):
        raise Refusal(f"split_key {split_key} is not split_key_for({seed})")
    n = inputs["MCgen"].shape[0]
    if r.shape != (n,):
        raise Refusal(f"r has shape {r.shape}, expected ({n},)")
    is_b = P["s5c_pseudo"].half_mask(n, int(split_key))
    return np.asarray(P["s5n_pseudo"].true_xsec(inputs, is_b, r), float).ravel(order="C")


def paired(T, xtrue: np.ndarray, again: np.ndarray, fmap, vol) -> dict:
    """§7's rule between the product (a) and its recompute (ref), via the accepted a0n_truth module T."""
    a, ref = list(map(float, xtrue)), list(map(float, again))
    Xa, Xr = T.integrals(a, fmap, vol), T.integrals(ref, fmap, vol)
    ok, det = T.compare(ref, a, Xr, Xa)
    xt_ok = all(np.isfinite(v) and v > 0 for v in Xa)
    det = dict(det, x_t_finite_positive=bool(xt_ok))
    det["verdict"] = "PASS" if (ok and xt_ok) else "FAIL"
    return det
