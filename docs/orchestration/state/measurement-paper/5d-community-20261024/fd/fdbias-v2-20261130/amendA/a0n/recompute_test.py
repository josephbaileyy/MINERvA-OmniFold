#!/usr/bin/env python3
"""A local test of recompute.py on the REAL input schema at 2M rows (director, 2026-12-06). No NERSC, no real product.

A synthetic of_inputs npz with s5c_unfold.load_inputs' keys and the real FINE edges is written to a temporary
directory and read back through the producer's loader. "Products" are made by the PRODUCER paths:
- nominal and W1 (eavail_shape, the committed s5n/eavail-ratio-nuwro-over-genie.json) through
  s5n_pseudo.build_pseudo;
- A7_mnvtune through s5p_nullexp's sequence: hypothesis_weight from the committed nullsJ/null-mnvtune_v1-J.json, then
  build_pseudo with truth "hypothesis" and truth_weight returning r_h.
recompute.py must reproduce each with PASS under §7's rule. Four planted mismatches must not pass:
- one bin bumped by 1e-6 relative (FAIL, first_failing_bin = that bin);
- the wrong seed (FAIL);
- the wrong r, here W1's ratio at amplitude 0.5 (FAIL);
- a recorded split_key that is not split_key_for(seed) (Refusal).
Prints one JSON object; exit 0 only if every expectation holds.
Run: python3 -I recompute_test.py --repo <worktree> [--rows 2000000]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def synthetic_npz(path: Path, s5p, rows: int, rng) -> None:
    edges = [np.asarray(s5p.FINE[ax], float) for ax in s5p.AXES]
    shape = tuple(len(e) - 1 for e in edges)
    gen = np.empty((rows, 5), np.float32)
    for k, e in enumerate(edges):
        hi = min(e[-1], e[-2] + (e[-2] - e[-3]))
        gen[:, k] = rng.uniform(e[0], hi, rows).astype(np.float32)
    gen[:500] = -9999.0                                   # gen sentinels, as in the real sample
    reco = gen + rng.normal(0, 0.05, gen.shape).astype(np.float32)
    arrays = {"MCgen": gen, "MCreco": reco, "measured": reco[:1000], "pass_reco": rng.random(rows) > 0.2,
              "pass_truth": rng.random(rows) > 0.05, "w_truth": rng.uniform(0.5, 1.5, rows).astype(np.float32),
              "w_reco": rng.uniform(0.5, 1.5, rows).astype(np.float32), "measured_weights": np.ones(1000),
              "denom_nd": np.full(shape, 7.0), "flux": np.full(shape[0], 1e-8), "data_pot": np.float64(1e20),
              "n_nucleons": np.float64(3e30), "nedges": np.int64(len(edges))}
    for i, e in enumerate(edges):
        arrays[f"edges_{i}"] = e
    np.savez(path, **arrays)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--rows", type=int, default=2_000_000)
    a = ap.parse_args(argv)
    repo = a.repo.resolve()
    spec = importlib.util.spec_from_file_location("recompute", HERE / "recompute.py")
    RC = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RC)
    spec = importlib.util.spec_from_file_location("a0n_truth", HERE / "a0n_truth.py")
    T = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(T)
    P = RC.producers(repo)
    import s5p_stage1_inspect as s5p
    s5n = P["s5n_pseudo"]
    fmap = list(np.frombuffer((HERE / "fine_map_int32le.bin").read_bytes(), "<i4"))
    vol = list(np.frombuffer((HERE / "fine_volume_f64le.bin").read_bytes(), "<f8"))
    rng = np.random.default_rng(20261206)
    ratio_w1 = json.loads((repo / "docs/orchestration/state/s5n/eavail-ratio-nuwro-over-genie.json").read_text())
    hyp = json.loads((repo / "docs/orchestration/state/s5p/ratios/nullsJ/null-mnvtune_v1-J.json").read_text())
    with tempfile.TemporaryDirectory() as t:
        npz = Path(t) / "of_inputs_synthetic.npz"
        synthetic_npz(npz, s5p, a.rows, rng)
        inputs = P["s5c_unfold"].load_inputs(npz)
    nb = 20000
    bkg = {"bkg_reco": inputs["MCreco"][:nb].astype(float), "bkg_w": np.full(nb, 0.1), "bkg_nd": np.zeros(1)}
    sk = P["s5c_pseudo"].split_key_for
    out = {"rows": a.rows, "cases": {}}

    def producer_s5n(truth, amp, ratio, seed):
        return s5n.build_pseudo(inputs, bkg, truth, amp, sk(seed), seed, ratio)[1].ravel()

    def producer_a7(seed):
        r_h = P["s5p_truths"].hypothesis_weight(inputs["MCgen"], inputs["edges"], inputs["w_truth"], hyp, 1.0)
        orig = s5n.truth_weight
        s5n.truth_weight = lambda name, inp, amp, rr: r_h          # s5p_nullexp's own patch (s5p_nullexp.py:336-339)
        try:
            return s5n.build_pseudo(inputs, bkg, "hypothesis", 1.0, sk(seed), seed, None)[1].ravel()
        finally:
            s5n.truth_weight = orig

    cases = {
        "nominal": (producer_s5n("nominal", 0.0, None, 800000), "s5n", {"truth": "nominal", "amplitude": 0.0}, 800000),
        "W1": (producer_s5n("eavail_shape", 1.0, ratio_w1, 803000), "s5n",
               {"truth": "eavail_shape", "amplitude": 1.0, "ratio": ratio_w1}, 803000),
        "A7_mnvtune": (producer_a7(970000), "hypothesis", {"hypothesis": hyp}, 970000),
    }
    ok = True
    for name, (prod, kind, spec_, seed) in cases.items():
        again = RC.recompute(P, inputs, seed, sk(seed), RC.r_for(P, inputs, kind, spec_))
        det = RC.paired(T, prod, again, fmap, vol)
        out["cases"][name] = {"verdict": det["verdict"], "bins": det["bins_out_of_tolerance"],
                              "bitwise_equal": bool(np.array_equal(prod, again))}
        ok &= det["verdict"] == "PASS"
    prod, kind, spec_, seed = cases["W1"]
    good_r = RC.r_for(P, inputs, kind, spec_)
    plant = int(np.flatnonzero(prod > 0)[100])
    bumped = prod.copy()
    bumped[plant] *= 1 + 1e-6
    d1 = RC.paired(T, bumped, RC.recompute(P, inputs, seed, sk(seed), good_r), fmap, vol)
    d2 = RC.paired(T, prod, RC.recompute(P, inputs, seed + 1, sk(seed + 1), good_r), fmap, vol)
    bad_r = RC.r_for(P, inputs, "s5n", dict(spec_, amplitude=0.5))
    d3 = RC.paired(T, prod, RC.recompute(P, inputs, seed, sk(seed), bad_r), fmap, vol)
    try:
        RC.recompute(P, inputs, seed, sk(seed) + 1, good_r)
        refused = False
    except RC.Refusal:
        refused = True
    out["planted"] = {
        "bumped_bin": {"verdict": d1["verdict"], "bins": d1["bins_out_of_tolerance"],
                       "first_failing_bin": d1["first_failing_bin"], "planted_at": plant},
        "wrong_seed": {"verdict": d2["verdict"], "bins": d2["bins_out_of_tolerance"],
                       "mask_mismatches": d2["mask_mismatches"]},
        "wrong_r": {"verdict": d3["verdict"], "bins": d3["bins_out_of_tolerance"]},
        "split_key_mismatch_refused": refused,
    }
    ok &= (d1["verdict"] == "FAIL" and d1["first_failing_bin"] == plant and d2["verdict"] == "FAIL"
           and d3["verdict"] == "FAIL" and refused)
    out["numpy"], out["python"] = np.__version__, sys.version.split()[0]
    out["all_expectations_hold"] = bool(ok)
    print(json.dumps(out, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
