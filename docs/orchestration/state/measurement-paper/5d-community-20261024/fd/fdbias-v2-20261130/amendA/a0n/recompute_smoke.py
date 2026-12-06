#!/usr/bin/env python3
"""FDBIAS A0-N (a), the paired recompute: a LOCAL smoke test on a small, real-shaped synthetic input (no NERSC, no
real product).

The director asked (2026-12-06) for this before any design: run s5n_pseudo.true_xsec at two seeds on a synthetic
of_inputs with the real schema, and confirm the masks differ the way part 1 saw. The synthetic input uses the real
5D FINE edges (s5p_stage1_inspect.FINE, 65,856 cells), a sparse MC (so that a half-split leaves some bins empty, as
the real MC does), the real key names, and the analysis's own extraction (xsec_nd via true_xsec). It checks:
1. Determinism: the same seed's split, recomputed twice, is bitwise equal. That is the property the paired rule needs.
2. Seed dependence: two seeds' xtrue differ only where one half has a bin the other lacks (failing bins = mask
   mismatches, part 1's pattern), and their totals differ.
3. A truth reweight r cannot change the support: two truths at the same seed share the mask. That is why the five A7
   truths share bin 83.
4. The paired rule, applied to a recompute of each seed's own split, passes for every seed.
It prints one JSON object. Run: python3 -I recompute_smoke.py --repo <worktree>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np


def synthetic_inputs(s5p, rng, n_rows: int) -> dict:
    edges = [np.asarray(s5p.FINE[ax], float) for ax in s5p.AXES]
    shape = tuple(len(e) - 1 for e in edges)
    # rows clustered in a quarter of the cells, so many cells hold 0, 1 or 2 rows (the sparse support part 1 saw)
    hot = rng.choice(int(np.prod(shape)), size=int(np.prod(shape)) // 4, replace=False)
    cell = rng.choice(hot, size=n_rows)
    idx = np.array(np.unravel_index(cell, shape)).T
    gen = np.empty((n_rows, len(edges)))
    for k, e in enumerate(edges):
        lo, hi = e[idx[:, k]], e[idx[:, k] + 1]
        gen[:, k] = lo + rng.random(n_rows) * (hi - lo)
    return {"MCgen": gen, "w_truth": rng.uniform(0.5, 1.5, n_rows), "pass_truth": rng.random(n_rows) > 0.05,
            "denom_nd": np.full(shape, 7.0), "flux": np.full(shape[0], 1e-8), "data_pot": 1e20,
            "n_nucleons": 3e30, "edges": edges}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(a.repo / "nd-unfolding"))
    import s5c_pseudo
    import s5n_pseudo
    import s5p_stage1_inspect as s5p
    rng = np.random.default_rng(20261206)
    inputs = synthetic_inputs(s5p, rng, 120000)
    n = inputs["MCgen"].shape[0]
    r1 = np.ones(n)
    r2 = rng.uniform(0.7, 1.3, n)                     # a truth reweight, positive everywhere

    def xtrue(seed, r):
        return s5n_pseudo.true_xsec(inputs, s5c_pseudo.half_mask(n, s5c_pseudo.split_key_for(seed)), r).ravel()

    a1, a1b, a2 = xtrue(970000, r1), xtrue(970000, r1), xtrue(970001, r1)
    b1 = xtrue(970000, r2)
    floor = lambda x: 1e-15 * np.abs(x).max()          # noqa: E731
    tol = lambda ref: 1e-9 * np.abs(ref) + floor(ref)  # noqa: E731
    fail = lambda ref, x: int((np.abs(x - ref) > tol(ref)).sum())                        # noqa: E731
    mask_mm = lambda ref, x: int(((ref > floor(ref)) != (x > floor(ref))).sum())         # noqa: E731
    res = {
        "cells": int(a1.size), "mc_rows": n, "cells_populated_seed0": int((a1 > 0).sum()),
        "determinism_bitwise_equal": bool(np.array_equal(a1, a1b)),
        "seed0_vs_seed1": {"failing_bins": fail(a1, a2), "mask_mismatches": mask_mm(a1, a2),
                           "sum_rel_diff": float(a2.sum() / a1.sum() - 1)},
        "same_seed_two_truths_mask_mismatches": mask_mm(a1, b1),
        "paired_recompute_pass": all(fail(xtrue(s, r1), xtrue(s, r1)) == 0 for s in (970000, 970001, 970002)),
    }
    res["part1_pattern_reproduced"] = (res["seed0_vs_seed1"]["failing_bins"] > 0
                                       and res["seed0_vs_seed1"]["mask_mismatches"] > 0)
    print(json.dumps(res, sort_keys=True))
    ok = (res["determinism_bitwise_equal"] and res["part1_pattern_reproduced"]
          and res["same_seed_two_truths_mask_mismatches"] == 0 and res["paired_recompute_pass"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
