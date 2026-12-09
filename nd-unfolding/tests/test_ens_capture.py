#!/usr/bin/env python3
"""Tests of ens_capture with stand-in writer modules (no lightgbm, no inputs). Each refusal has a mutant that must
FAIL; the happy path must PASS. Run: python3 -B test_ens_capture.py"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import textwrap
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_ENS = Path(__file__).resolve().parents[1] / "ensemble"
sys.path.insert(0, str(_ENS))
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402


def flat_index(coords, edges):
    """s5e_trace.flat_index, verbatim (s5e_trace.py:75-89 @ main 371679058)."""
    shape = tuple(len(e) - 1 for e in edges)
    ok = np.ones(coords.shape[0], bool)
    parts = []
    for k, e in enumerate(edges):
        e = np.asarray(e, float)
        x = np.asarray(coords[:, k], float)
        i = np.searchsorted(e, x, side="right") - 1
        i[x == e[-1]] = len(e) - 2
        ok &= (i >= 0) & (i < len(e) - 1)
        parts.append(np.clip(i, 0, len(e) - 2))
    flat = np.ravel_multi_index(parts, shape)
    flat[~ok] = -1
    return flat


EDGES = [np.asarray(ec.OUR_PT, float), np.array([1.5, 3.0, 6.0, 20.0]), np.array([0.0, 0.5, 2.0]),
         np.array([0.0, 1.0, 3.0]), np.array([0.8, 1.5, 4.0])]


def make_inputs(n=40_000, seed=0):
    rng = np.random.default_rng(seed)
    lo = np.array([e[0] for e in EDGES])
    hi = np.array([e[-1] for e in EDGES])
    gen = (lo + (hi - lo) * rng.random((n, 5)) * 1.02).astype(np.float32)     # ~2% of rows outside
    gen[:50, 0] = np.float32(0.33)                                            # rows on a fine pT edge
    return {"MCgen": gen, "pass_truth": rng.random(n) < 0.9, "w_truth": rng.uniform(0.5, 1.5, n), "edges": EDGES,
            "denom": rng.uniform(0.6, 0.9, tuple(len(e) - 1 for e in EDGES))}


def stand_ins(push_scale=1.0):
    """Stand-ins for s5c_unfold (with .onc) and s5n_pseudo, shaped like the real call paths."""
    onc = types.SimpleNamespace()

    def omnifold_loop(gen, w):
        rng = np.random.default_rng(7)
        return None, push_scale * rng.uniform(0.8, 1.2, gen.shape[0])
    onc.omnifold_loop = omnifold_loop

    def unfold(unf_in, config, seed, threads, iters):
        m = unf_in["pass_truth"]
        _, push = s5c.onc.omnifold_loop(unf_in["MCgen"][m], unf_in["w_truth"][m])
        unf, _ = np.histogramdd(unf_in["MCgen"][m], bins=unf_in["edges"], weights=push * unf_in["w_truth"][m])
        return unf / unf_in["denom"], [{"p": 1}]
    s5c = types.SimpleNamespace(onc=onc, unfold=unfold)

    def true_xsec(inputs, is_b, r):
        sel = is_b & inputs["pass_truth"]
        h, _ = np.histogramdd(inputs["MCgen"][sel], bins=inputs["edges"], weights=2.0 * inputs["w_truth"][sel] * r[sel])
        return h / inputs["denom"]

    def write_product(out, arrays, meta):
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + f".partial-{os.getpid()}.npz")
        np.savez_compressed(tmp, **arrays, meta=json.dumps(meta, default=str))
        if out.exists():
            tmp.unlink()
            return 3
        os.replace(tmp, out)
        return 0
    s5n = types.SimpleNamespace(true_xsec=true_xsec, write_product=write_product)
    return s5c, s5n


# The stand-in --npz's normalization (reproduction mode: each side binds it to the product's recorded digest).
NPZ_SHA = ec.sha256_bytes(b"the stand-in --npz")
NORM = ec.normalization_of({"flux": np.linspace(1.0, 2.0, 4), "data_pot": 1.25e20, "n_nucleons": 3.5e30})


def complete(*args, **kwargs):
    """cap.complete with the run's normalization, as every wrapper passes it."""
    kwargs.setdefault("normalization", NORM)
    return cap.complete(*args, **kwargs)


def writer(s5c, s5n, out: Path, name: str, inputs, truth=True, n_unfolds=1, tamper_xs=None, tamper_xt=None,
           meta_extra=None):
    """A stand-in writer: true_xsec, unfold(s), write_product (the ll5d_b / s5n_pseudo order)."""
    r = np.random.default_rng(3).uniform(0.9, 1.1, inputs["MCgen"].shape[0])
    is_b = np.arange(inputs["MCgen"].shape[0]) % 3 != 0     # mixed, so the truth rows are not the result's rows
    x_true = s5n.true_xsec(dict(inputs, w_truth=0.5 * inputs["w_truth"]), is_b, r) if truth else None
    for _ in range(n_unfolds):
        xs, _ = s5c.unfold(inputs, "deterministic", 42, 1, 5)
    arrays = {"xsec_flat": np.asarray(xs, float).ravel(order="C")}
    if tamper_xs is not None:
        arrays["xsec_flat"] = tamper_xs(arrays["xsec_flat"])
    if truth:
        arrays["xtrue_flat"] = np.asarray(x_true, float).ravel(order="C")
        if tamper_xt is not None:
            arrays["xtrue_flat"] = tamper_xt(arrays["xtrue_flat"])
    meta = {"schema": "stand-in/1", "threads": 1, "numpy_version": np.__version__, "seconds_unfold": 1.0,
            "input_npz_sha256": NPZ_SHA, **(meta_extra or {})}
    return s5n.write_product(out / name, arrays, meta)


class Capture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "out"
        self.inputs = make_inputs()

    def tearDown(self):
        self.tmp.cleanup()

    def run_one(self, flat=flat_index, definition="135", **kw):
        s5c, s5n = stand_ins()
        c = cap.UnionCapture(s5c, s5n, flat, "stand-in", normalization=NORM, definition=definition)
        with c.installed():
            rc = writer(s5c, s5n, self.out, "p_g18_toy_1.npz", self.inputs, **kw)
        return c, s5c, s5n, rc

    def test_happy_path(self):
        c, s5c, s5n, rc = self.run_one()
        self.assertEqual(rc, 0)
        p = self.out / "p_g18_toy_1.npz"
        s = cap.side_path(p)
        self.assertTrue(s.exists())
        _, side = ec.read_npz_hashed(s)
        meta = json.loads(str(side["meta"]))
        _, prod_arrays = ec.read_npz_hashed(p)
        self.assertEqual(meta["product_identity_sha256"], ec.product_identity_sha256(prod_arrays))
        self.assertEqual(meta["definition"], "135")
        self.assertEqual(set(meta), {"schema", "writer", "product", "definition", "product_identity_sha256",
                                     "union_edges_sha256", "fine_edges_sha256", "code_sha256",
                                     "input_npz_sha256", "normalization"})  # nothing per-run
        self.assertEqual(c.written[0]["product_sha256"], ec.sha256_file(p))   # the raw sha: the run record only
        self.assertTrue(c.written[0]["controls"]["link"]["pass"])
        for k in ("result_idx", "result_union_a", "result_union_b", "truth_idx", "truth_union_a", "truth_union_b"):
            self.assertTrue(c.written[0]["controls"][k]["pass"], k)          # verdicts: the run record
            self.assertIn(k, c.written[0]["controls"])
        self.assertEqual(side["union_xsec"].shape, (17, 3, 2, 2, 2))
        # the published-grid projection of the result is finite and the union re-sums to the fine grid
        _, prod = ec.read_npz_hashed(p)
        chk = ec.check_union(side["union_xsec"], [side[f"union_edges_{k}"] for k in range(5)], prod["xsec_flat"], EDGES)
        self.assertTrue(chk["pass"])
        self.assertTrue(complete(self.out, ["p_g18_toy_1.npz"], {"p_g18_toy_1.npz": True}, "135",
                                     written=c.written)["pass"])
        # with no run record, nothing is complete (the director, 2026-12-09: the record's digests are the authority)
        self.assertFalse(complete(self.out, ["p_g18_toy_1.npz"], {"p_g18_toy_1.npz": True}, "135")["pass"])

    def test_complete_refuses_replaced_product(self):
        c, *_ = self.run_one()
        p = self.out / "p_g18_toy_1.npz"
        _, prod = ec.read_npz_hashed(p)
        p.unlink()
        np.savez_compressed(p, **{k: v for k, v in prod.items() if k != "meta"}, meta=json.dumps({"other": 1}))
        res = complete(self.out, ["p_g18_toy_1.npz"], {"p_g18_toy_1.npz": True}, "135", written=c.written)
        self.assertFalse(res["pass"])
        self.assertFalse(res["rows"][0]["link_matches"])
        self.assertFalse(res["rows"][0]["product_bytes_recorded"])

    def test_complete_refuses_other_definition_and_raw_sha(self):
        c, *_ = self.run_one()
        name = "p_g18_toy_1.npz"
        other = complete(self.out, [name], {name: True}, "139", written=c.written)
        self.assertFalse(other["rows"][0]["definition_matches"])
        self.assertTrue(other["rows"][0]["link_matches"])          # only the definition differs ...
        self.assertFalse(other["pass"])                            # ... and that alone fails C-COMPLETE
        s = cap.side_path(self.out / name)
        _, side = ec.read_npz_hashed(s)
        meta = json.loads(str(side["meta"]))
        meta["product_sha256"] = ec.sha256_file(self.out / name)
        s.unlink()
        np.savez(s, **{k: v for k, v in side.items() if k != "meta"}, meta=np.array(json.dumps(meta, sort_keys=True)))
        row = complete(self.out, [name], {name: True}, "135", written=c.written)["rows"][0]
        self.assertTrue(row["link_matches"])
        self.assertFalse(row["no_raw_sha"])
        self.assertFalse(row["side_bytes_recorded"])           # the side file changed after its record
        self.assertFalse(row["pass"])

    def test_identity_ignores_exactly_the_per_run_fields(self):
        """C-REPEAT / C-LINK (declaration rev 4): products that differ ONLY in per-run fields (slurm_job, timing) have
        byte-identical side files; a product differing in any other meta field links to another identity."""
        self.run_one(meta_extra={"slurm_job": "111", "seconds_load": 1.0})
        first = cap.side_path(self.out / "p_g18_toy_1.npz").read_bytes()
        self.assertNotEqual(ec.sha256_file(self.out / "p_g18_toy_1.npz"), "")
        raw_first = ec.sha256_file(self.out / "p_g18_toy_1.npz")
        self.out = Path(self.tmp.name) / "out2"
        self.run_one(meta_extra={"slurm_job": "222", "seconds_load": 9.0})
        self.assertNotEqual(ec.sha256_file(self.out / "p_g18_toy_1.npz"), raw_first)   # the raw bytes differ
        self.assertEqual(cap.side_path(self.out / "p_g18_toy_1.npz").read_bytes(), first)
        self.out = Path(self.tmp.name) / "out3"
        self.run_one(meta_extra={"slurm_job": "111", "seconds_load": 1.0, "threads_note": "x"})
        self.assertNotEqual(cap.side_path(self.out / "p_g18_toy_1.npz").read_bytes(), first)

    def test_product_definition_disagrees_stops(self):
        c, _, _, rc = None, None, None, None
        with self.assertRaises(ec.Refused):
            self.run_one(meta_extra={"definition": "139"})
        self.assertFalse(cap.side_path(self.out / "p_g18_toy_1.npz").exists())
        self.assertTrue(cap.stop_path(self.out / "p_g18_toy_1.npz").exists())

    def test_stop_file_names_the_attempts_node(self):
        """C-REPEAT ("on ANOTHER node") and V2-F2D section 3.4 (2026-12-08): a STOP file names the attempt's Slurm node
        and host, under ensemble_data's two keys; off Slurm `node` is present and null."""
        with mock.patch.dict(os.environ, {"SLURMD_NODENAME": "nid001234"}):
            with self.assertRaises(ec.Refused):
                self.run_one(meta_extra={"definition": "139"})
        stop = json.loads(cap.stop_path(self.out / "p_g18_toy_1.npz").read_text())
        self.assertEqual((stop["node"], stop["hostname"]), ("nid001234", socket.gethostname()))
        with mock.patch.dict(os.environ):
            os.environ.pop("SLURMD_NODENAME", None)
            self.assertEqual(cap.attempt_node(), {"node": None, "hostname": socket.gethostname()})

    def test_unknown_definition_refused(self):
        s5c, s5n = stand_ins()
        for bad in ("136", 135, None, ""):
            with self.assertRaises(ec.Refused, msg=repr(bad)):
                cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition=bad)

    def test_link_refused_when_the_product_changes_during_the_write(self):
        s5c, s5n = stand_ins()
        c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition="135")
        real = ec.read_npz_hashed
        calls = {"n": 0}

        def swapped(path):
            calls["n"] += 1
            sha, arr = real(path)
            if Path(path).name == "p_g18_toy_1.npz" and calls["n"] > 1:    # the C-LINK re-read of the product
                arr = dict(arr, meta=np.array(json.dumps({"schema": "other"})))
            return sha, arr
        ec.read_npz_hashed = swapped
        try:
            with c.installed(), self.assertRaises(ec.Refused):
                writer(s5c, s5n, self.out, "p_g18_toy_1.npz", self.inputs)
        finally:
            ec.read_npz_hashed = real

    def test_product_bytes_changed_after_hashing_refused(self):
        """The product is re-hashed after its side file is written: a product whose bytes changed in between (even
        with the same arrays, as here) is refused, so the run record's raw sha256 is the product's on disk."""
        s5c, s5n = stand_ins()
        c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition="135")
        real = ec.read_npz_hashed
        calls = {"n": 0}

        def rehashed(path):
            sha, arr = real(path)
            if Path(path).name == "p_g18_toy_1.npz":
                calls["n"] += 1
                if calls["n"] > 1:                                       # the re-read after the side file
                    sha = "0" * 64
            return sha, arr
        ec.read_npz_hashed = rehashed
        try:
            with c.installed(), self.assertRaises(ec.Refused):
                writer(s5c, s5n, self.out, "p_g18_toy_1.npz", self.inputs)
        finally:
            ec.read_npz_hashed = real
        self.assertGreater(calls["n"], 1)
        self.assertEqual(c.written, [])

    def test_repeat_gives_identical_side_file(self):
        """C-REPEAT's shape: the same product in a separate run, another job id, a later time, another out
        directory: the side file's bytes are equal (np.savez fixes the zip date_time on this numpy)."""
        import time
        self.run_one()
        first = cap.side_path(self.out / "p_g18_toy_1.npz").read_bytes()
        self.out = Path(self.tmp.name) / "out2"
        os.environ["SLURM_JOB_ID"] = "999"
        try:
            time.sleep(2.1)
            self.run_one()
        finally:
            del os.environ["SLURM_JOB_ID"]
        self.assertEqual(cap.side_path(self.out / "p_g18_toy_1.npz").read_bytes(), first)

    def test_input_npz_sha_carried(self):
        s5c, s5n = stand_ins()
        c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition="135")
        with c.installed():
            writer(s5c, s5n, self.out, "q.npz", self.inputs, meta_extra={"input_npz_sha256": "07fccc1a" * 8})
        _, side = ec.read_npz_hashed(cap.side_path(self.out / "q.npz"))
        self.assertEqual(json.loads(str(side["meta"]))["input_npz_sha256"], "07fccc1a" * 8)

    def test_union_values_independent(self):
        """The union histograms against an independent formula. In the stand-in, x_f = sum_{rows in f} w / denom_f,
        so phi_f = vol_f / denom_f and the union density is sum_{rows in u} w_r vol_{f(r)} / (denom_{f(r)} vol_u):
        a direct np.histogramdd on the union edges. This checks the per-row weights themselves (wpush, r), which
        C-UNION (a) cannot see (phi_f makes (a) hold for ANY row weights)."""
        c, s5c, s5n, rc = self.run_one()
        _, side = ec.read_npz_hashed(cap.side_path(self.out / "p_g18_toy_1.npz"))
        ue = [side[f"union_edges_{k}"] for k in range(5)]
        inp = self.inputs
        vol_f = ec.volume(EDGES).ravel()
        vol_u = ec.volume(ue)
        dn = inp["denom"].ravel()

        def expect(gen, w):
            fi = flat_index(gen, EDGES)
            ok = fi >= 0
            ww = np.zeros(len(w))
            ww[ok] = w[ok] * vol_f[fi[ok]] / dn[fi[ok]]
            h, _ = np.histogramdd(gen, bins=ue, weights=ww)
            return h / vol_u
        m = inp["pass_truth"]
        push = np.random.default_rng(7).uniform(0.8, 1.2, int(m.sum()))            # the stand-in loop's push
        res = expect(inp["MCgen"][m], push * inp["w_truth"][m])
        r = np.random.default_rng(3).uniform(0.9, 1.1, inp["MCgen"].shape[0])       # the stand-in writer's r
        t = m & (np.arange(inp["MCgen"].shape[0]) % 3 != 0)                         # the stand-in writer's is_b
        tru = expect(inp["MCgen"][t], 2.0 * 0.5 * inp["w_truth"][t] * r[t])
        for got, want in ((side["union_xsec"], res), (side["union_xtrue"], tru)):
            nz = want != 0
            self.assertTrue(np.all(got[~nz] == 0))
            self.assertLess(float(np.max(np.abs(got[nz] / want[nz] - 1))), 1e-12)

    def test_originals_restored(self):
        s5c, s5n = stand_ins()
        orig = (s5c.unfold, s5n.true_xsec, s5n.write_product)
        c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition="135")
        with self.assertRaises(RuntimeError):
            with c.installed():
                raise RuntimeError("the writer crashed")
        self.assertEqual((s5c.unfold, s5n.true_xsec, s5n.write_product), orig)

    def test_side_not_matched_by_product_glob(self):
        self.run_one()
        self.assertEqual(sorted(x.name for x in self.out.glob("p_g18_toy_*.npz")), ["p_g18_toy_1.npz"])

    def test_no_xtrue_no_union_xtrue(self):
        self.run_one(truth=False)
        _, side = ec.read_npz_hashed(cap.side_path(self.out / "p_g18_toy_1.npz"))
        self.assertNotIn("union_xtrue", side)
        self.assertFalse(complete(self.out, ["p_g18_toy_1.npz"], {"p_g18_toy_1.npz": True}, "135")["pass"])

    # ------------------------------------------------------------------------- mutants: each must refuse

    def assert_stopped(self, **kw):
        with self.assertRaises(ec.Refused):
            self.run_one(**kw)
        p = self.out / "p_g18_toy_1.npz"
        self.assertFalse(cap.side_path(p).exists())
        self.assertTrue(cap.stop_path(p).exists())
        self.assertFalse(complete(self.out, ["p_g18_toy_1.npz"], {"p_g18_toy_1.npz": True}, "135")["pass"])

    def test_mutant_xs_one_ulp(self):
        self.assert_stopped(tamper_xs=lambda x: np.where(x != 0, np.nextafter(x, np.inf), x))

    def test_mutant_xtrue_one_ulp(self):
        self.assert_stopped(tamper_xt=lambda x: np.where(x != 0, np.nextafter(x, np.inf), x))

    def test_mutant_two_unfolds(self):
        self.assert_stopped(n_unfolds=2)

    def test_mutant_shifted_index(self):
        def bad(coords, edges):
            f = flat_index(coords, edges)
            k = np.flatnonzero(f >= 0)[:5]
            f[k] = (f[k] + 1) % int(np.prod([len(e) - 1 for e in edges]))
            return f
        self.assert_stopped(flat=bad)
        why = json.loads(cap.stop_path(self.out / "p_g18_toy_1.npz").read_text())["why"]
        self.assertIn("C-IDX fails", why)               # refused by C-IDX itself, not only by a later control

    def test_mutant_existing_side(self):
        s = cap.side_path(self.out / "p_g18_toy_1.npz")
        s.parent.mkdir(parents=True)
        s.write_bytes(b"old")
        with self.assertRaises(ec.Refused):
            self.run_one()
        self.assertEqual(s.read_bytes(), b"old")                     # the existing file is never overwritten
        self.assertTrue(cap.stop_path(self.out / "p_g18_toy_1.npz").exists())
        self.assertEqual(list(s.parent.glob("*.partial-*")), [])     # no partial left behind

    def test_require_new_out(self):
        cap.require_new_out(self.out)               # absent: fine
        self.out.mkdir()
        cap.require_new_out(self.out)               # empty: fine
        (self.out / "x").write_text("")
        with self.assertRaises(ec.Refused):
            cap.require_new_out(self.out)


def sliver_pair(ue):
    """Two union pT bins inside ONE fine pT bin, on either side of a published pT edge (a sliver pair)."""
    m = ec.union_to_fine_pt(ue, EDGES)
    pub = set(np.round(ec.PUB_PT, 12))
    for i in range(len(m) - 1):
        if m[i] == m[i + 1] and round(float(ue[0][i + 1]), 12) in pub:
            return i, i + 1
    raise AssertionError("no sliver pair in the union grid")


def move_within_sliver_pair(H, ue):
    """Move half of one union cell's integrated content to its sliver partner: the sum over the pair (C-UNION (a))
    is unchanged, the two published bins are not (C-UNION (b))."""
    i, j = sliver_pair(ue)
    vol = ec.volume(ue)
    U = np.asarray(H, np.float64) * vol
    k = tuple(int(x) for x in np.argwhere(U[i] > 0)[0])
    d = 0.5 * U[(i, *k)]
    H = np.array(H, np.float64, copy=True)
    H[(i, *k)] -= d / vol[(i, *k)]
    H[(j, *k)] += d / vol[(j, *k)]
    return H


def published_pair(ue):
    """Two union pT bins inside ONE published pT bin, on either side of one of OUR fine pT edges (the mirror of a
    sliver pair)."""
    m = ec.union_to_fine_pt(ue, EDGES)
    pub = set(np.round(ec.PUB_PT, 12))
    for i in range(len(m) - 1):
        if m[i] != m[i + 1] and round(float(ue[0][i + 1]), 12) not in pub:
            return i, i + 1
    raise AssertionError("no published pair in the union grid")


def move_within_published_pair(H, ue):
    """Move half of one union cell's integrated content across a fine pT edge inside one published bin: the
    published bins (C-UNION (b)) are unchanged, the fine sums (C-UNION (a)) are not."""
    i, j = published_pair(ue)
    vol = ec.volume(ue)
    U = np.asarray(H, np.float64) * vol
    k = tuple(int(x) for x in np.argwhere((U[i] > 0) & (U[j] > 0))[0])
    d = 0.5 * U[(i, *k)]
    H = np.array(H, np.float64, copy=True)
    H[(i, *k)] -= d / vol[(i, *k)]
    H[(j, *k)] += d / vol[(j, *k)]
    return H


class UnionB(unittest.TestCase):
    """C-UNION (b) in the production run path (ENSEMBLE §5, §6; the director's decision (A), 2026-12-09)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "out"
        self.inputs = make_inputs()

    def tearDown(self):
        self.tmp.cleanup()

    def run_one(self, truth=True):
        s5c, s5n = stand_ins()
        c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition="135")
        with c.installed():
            rc = writer(s5c, s5n, self.out, "p_g18_toy_1.npz", self.inputs, truth=truth)
        return c, rc

    def test_both_controls_pass_and_are_recorded(self):
        c, rc = self.run_one()
        self.assertEqual(rc, 0)
        ctl = c.written[0]["controls"]
        for k in ("result_union_b", "truth_union_b"):
            self.assertTrue(ctl[k]["pass"], k)
            self.assertLessEqual(ctl[k]["max_rel"], ec.UNION_RTOL)
            self.assertEqual(ctl[k]["rtol"], ec.UNION_RTOL)
        p = self.out / "p_g18_toy_1.npz"                     # the side file and nothing else: no partial left
        self.assertEqual(sorted(x.name for x in cap.side_path(p).parent.iterdir()), [cap.side_path(p).name])

    def test_the_call_is_made_for_the_result_and_the_truth(self):
        """Fails if the C-UNION (b) call is removed from side(): one call per union histogram, on the captured rows."""
        real, calls = cap.check_union_published, []

        def spy(union, union_edges, coords, weights, fine_index, xsec_flat, fine_edges):
            calls.append((np.shape(union), len(coords), len(weights), len(fine_index), np.asarray(xsec_flat).size))
            return real(union, union_edges, coords, weights, fine_index, xsec_flat, fine_edges)
        with mock.patch.object(cap, "check_union_published", spy):
            c, rc = self.run_one(truth=True)
        self.assertEqual(rc, 0)
        self.assertEqual(len(calls), 2)                                # the result, then the truth
        n_result = c.written[0]["n_result_rows"]
        n_truth = c.written[0]["n_truth_rows"]
        self.assertEqual([x[1] for x in calls], [n_result, n_truth])
        self.assertTrue(all(x[1] == x[2] == x[3] for x in calls))
        self.out = Path(self.tmp.name) / "out2"
        calls.clear()
        with mock.patch.object(cap, "check_union_published", spy):
            c, rc = self.run_one(truth=False)
        self.assertEqual((rc, len(calls)), (0, 1))                     # no truth: the result only
        self.assertNotIn("truth_union_b", c.written[0]["controls"])

    def test_a_failing_verdict_stops_with_no_side_file(self):
        for which in (0, 1):                                           # the result's call, then the truth's
            with self.subTest(which=which):
                self.out = Path(self.tmp.name) / f"out-fail-{which}"
                real, n = cap.check_union_published, {"k": 0}

                def failing(*args):
                    res = real(*args)
                    n["k"] += 1
                    return dict(res, **{"pass": False}) if n["k"] == which + 1 else res
                with mock.patch.object(cap, "check_union_published", failing), self.assertRaises(ec.Refused) as cm:
                    self.run_one()
                self.assertIn("C-UNION (b)", str(cm.exception))
                p = self.out / "p_g18_toy_1.npz"
                self.assertFalse(cap.side_path(p).exists())
                self.assertIn("C-UNION (b)", json.loads(cap.stop_path(p).read_text())["why"])

    def test_a_delta_moved_between_slivers_fails_b_not_a(self):
        """The defect C-UNION (b) exists for: mass moved between two slivers of one fine pT bin. C-UNION (a) still
        passes on the tampered histogram; C-UNION (b) refuses it, for the result and for the truth."""
        for which in ("result", "truth"):
            with self.subTest(which=which):
                self.out = Path(self.tmp.name) / f"out-{which}"
                real, n, seen = ec.union_histogram, {"k": 0}, {}

                def tampered(coords, w, fi, xs, edges, flat, good_flat=None):
                    H, ue = real(coords, w, fi, xs, edges, flat, good_flat=good_flat)
                    n["k"] += 1
                    if n["k"] == (1 if which == "result" else 2):
                        H = move_within_sliver_pair(H, ue)
                        seen["a"] = ec.check_union(H, ue, xs, edges)
                    return H, ue
                with mock.patch.object(ec, "union_histogram", tampered), self.assertRaises(ec.Refused) as cm:
                    self.run_one()
                self.assertTrue(seen["a"]["pass"])                     # C-UNION (a) cannot see it ...
                self.assertIn(f"C-UNION (b) fails for the {which}", str(cm.exception))   # ... (b) refuses it
                p = self.out / "p_g18_toy_1.npz"
                self.assertFalse(cap.side_path(p).exists())
                self.assertTrue(cap.stop_path(p).exists())

    def test_a_sliver_move_in_the_saved_side_file_is_refused(self):
        """C-UNION (a) and (b) run on the side file as read back, not on the in-memory histogram: a write that moves
        content between two slivers of one fine pT bin is refused, and neither the side file nor its partial stays."""
        for key, which in (("union_xsec", "result"), ("union_xtrue", "truth")):
            with self.subTest(which=which):
                self.out = Path(self.tmp.name) / f"saved-{which}"
                real = ec.write_npz_x

                def tampered(path, arrays):
                    if key in arrays:
                        ue = [arrays[f"union_edges_{k}"] for k in range(len(EDGES))]
                        arrays = dict(arrays, **{key: move_within_sliver_pair(arrays[key], ue)})
                    return real(path, arrays)
                with mock.patch.object(ec, "write_npz_x", tampered), self.assertRaises(ec.Refused) as cm:
                    self.run_one()
                self.assertIn(f"C-UNION (b) fails for the {which}", str(cm.exception))
                p = self.out / "p_g18_toy_1.npz"
                self.assertEqual(sorted(x.name for x in cap.side_path(p).parent.iterdir()), [cap.stop_path(p).name])

    def test_a_move_across_a_fine_edge_in_the_saved_file_fails_a_not_b(self):
        """The mirror of the sliver move: content moved between two union cells of ONE published bin but two fine
        bins keeps C-UNION (b) and fails C-UNION (a), on the saved side file, for the result and the truth."""
        for key, which in (("union_xsec", "result"), ("union_xtrue", "truth")):
            with self.subTest(which=which):
                self.out = Path(self.tmp.name) / f"pub-{which}"
                real, seen = ec.write_npz_x, {}

                def tampered(path, arrays):
                    if key in arrays:
                        ue = [arrays[f"union_edges_{k}"] for k in range(len(EDGES))]
                        arrays = dict(arrays, **{key: move_within_published_pair(arrays[key], ue)})
                        seen["ue"], seen["H"] = ue, arrays[key]
                    return real(path, arrays)
                with mock.patch.object(ec, "write_npz_x", tampered), self.assertRaises(ec.Refused) as cm:
                    self.run_one()
                self.assertIn(f"C-UNION (a) fails for the {which}", str(cm.exception))
                p = self.out / "p_g18_toy_1.npz"
                self.assertEqual(sorted(x.name for x in cap.side_path(p).parent.iterdir()), [cap.stop_path(p).name])

    def side_dir_is_only_stop(self):
        p = self.out / "p_g18_toy_1.npz"
        self.assertEqual(sorted(x.name for x in cap.side_path(p).parent.iterdir()), [cap.stop_path(p).name])

    def test_a_partial_changed_after_its_readback_is_not_published(self):
        """Read 2, finding 1: bytes changed between the readback and the rename are refused, and the published file
        is removed."""
        real = os.replace

        def tamper(src, dst):
            if cap.SIDE_SUFFIX + ".partial-" in str(src):
                with open(src, "ab") as fh:
                    fh.write(b"x")
            return real(src, dst)
        with mock.patch.object(cap.os, "replace", tamper), self.assertRaises(ec.Refused) as cm:
            self.run_one()
        self.assertIn("not the bytes the controls checked", str(cm.exception))
        self.side_dir_is_only_stop()

    def test_a_failed_rename_leaves_no_partial(self):
        real = os.replace

        def fail(src, dst):
            if cap.SIDE_SUFFIX + ".partial-" in str(src):
                raise OSError("rename failed")
            return real(src, dst)
        with mock.patch.object(cap.os, "replace", fail), self.assertRaises(OSError):
            self.run_one()
        self.side_dir_is_only_stop()

    def test_a_hash_of_the_published_file_that_raises_removes_it(self):
        """Read 3, finding 2: the re-hash after the rename is inside its own cleanup; a hash that raises leaves no
        published side file, and the error is the one raised."""
        real = ec.sha256_file

        def boom(p):
            if Path(p).name.endswith(cap.SIDE_SUFFIX):
                raise PermissionError("unreadable")
            return real(p)
        with mock.patch.object(ec, "sha256_file", boom), self.assertRaises(PermissionError):
            self.run_one()
        self.side_dir_is_only_stop()

    def test_an_unlink_failure_does_not_mask_the_refusal(self):
        """Read 3, finding 2: with the published bytes changed and their removal failing, the refusal is still
        raised, and the STOP marker is written (complete() then fails the product)."""
        real_replace, real_unlink = os.replace, Path.unlink

        def tamper(src, dst):
            if cap.SIDE_SUFFIX + ".partial-" in str(src):
                with open(src, "ab") as fh:
                    fh.write(b"x")
            return real_replace(src, dst)

        def no_unlink(self_, *a, **k):
            if self_.name.endswith(cap.SIDE_SUFFIX):
                raise PermissionError("cannot remove")
            return real_unlink(self_, *a, **k)
        with mock.patch.object(cap.os, "replace", tamper), mock.patch.object(Path, "unlink", no_unlink), \
                self.assertRaises(ec.Refused) as cm:
            self.run_one()
        self.assertIn("not the bytes the controls checked", str(cm.exception))
        p = self.out / "p_g18_toy_1.npz"
        self.assertTrue(cap.stop_path(p).exists())
        self.assertFalse(complete(self.out, [p.name], {p.name: True}, "135")["pass"])

    def test_a_write_that_fails_after_creating_the_partial_leaves_none(self):
        """Read 3, finding 4: the partial write is inside the cleanup (a disk-full error after the exclusive create
        removes the partial)."""
        real = np.savez

        def full(fh, **arrays):
            if "union_xsec" in arrays:
                fh.write(b"PK")
                raise OSError(28, "No space left on device")
            return real(fh, **arrays)
        with mock.patch.object(ec.np, "savez", full), self.assertRaises(OSError):
            self.run_one()
        self.side_dir_is_only_stop()

    def test_an_existing_partial_is_refused_and_kept(self):
        """An existing partial of the same name is not this call's: the write refuses and does not remove it."""
        p = self.out / "p_g18_toy_1.npz"
        tmp = cap.side_path(p).with_name(cap.side_path(p).name + f".partial-{os.getpid()}")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(b"someone else's")
        with self.assertRaises(FileExistsError):
            self.run_one()
        self.assertEqual(tmp.read_bytes(), b"someone else's")
        self.assertFalse(cap.side_path(p).exists())

    def test_saved_meta_must_be_the_meta_written(self):
        """Read 2, finding 2: a write that changes the side file's meta (and returns its true digest) is refused."""
        real = ec.write_npz_x

        def tampered(path, arrays):
            m = json.loads(str(arrays["meta"]))
            m["definition"] = "139"
            return real(path, dict(arrays, meta=np.array(json.dumps(m, sort_keys=True))))
        with mock.patch.object(ec, "write_npz_x", tampered), self.assertRaises(ec.Refused) as cm:
            self.run_one()
        self.assertIn("meta read back is not the meta written", str(cm.exception))
        self.side_dir_is_only_stop()

    def test_saved_union_edges_are_the_ones_checked(self):
        """The union controls take the union edges from the side file as read back: a write that shifts one saved
        edge is refused (C-UNION (b)'s grid check), with no side file left."""
        real = ec.write_npz_x

        def tampered(path, arrays):
            e = np.array(arrays["union_edges_1"], copy=True)
            e[1] = 0.5 * (e[0] + e[1])
            return real(path, dict(arrays, union_edges_1=e))
        with mock.patch.object(ec, "write_npz_x", tampered), self.assertRaises(ec.Refused):
            self.run_one()
        p = self.out / "p_g18_toy_1.npz"
        self.assertEqual(sorted(x.name for x in cap.side_path(p).parent.iterdir()), [cap.stop_path(p).name])

    def test_a_partial_whose_bytes_are_not_the_written_ones_is_refused(self):
        real = ec.write_npz_x
        with mock.patch.object(ec, "write_npz_x", lambda path, arrays: real(path, arrays) and "0" * 64), \
                self.assertRaises(ec.Refused) as cm:
            self.run_one()
        self.assertIn("not the bytes written", str(cm.exception))
        p = self.out / "p_g18_toy_1.npz"
        self.assertEqual(sorted(x.name for x in cap.side_path(p).parent.iterdir()), [cap.stop_path(p).name])

    def test_a_late_link_failure_leaves_no_side_file(self):
        """C-LINK runs before the rename: a link failure leaves the STOP file and nothing else in the side directory."""
        with mock.patch.object(ec, "check_product_link", side_effect=ec.Refused("link")), \
                self.assertRaises(ec.Refused):
            self.run_one()
        p = self.out / "p_g18_toy_1.npz"
        self.assertEqual(sorted(x.name for x in cap.side_path(p).parent.iterdir()), [cap.stop_path(p).name])

    def test_the_checked_files_are_in_the_code_digests(self):
        d = cap.code_digests()
        self.assertEqual(set(d), {"ens_capture.py", "ensemble_common.py", "ensemble_data.py", "evw5d.py",
                                  "ess_capture.py"})
        root = Path(cap.__file__).resolve().parents[1]
        for k, f in (("ensemble_data.py", "ensemble/ensemble_data.py"), ("evw5d.py", "evw5d/evw5d.py"),
                     ("ess_capture.py", "ess_e/ess_capture.py")):
            self.assertEqual(d[k], ec.sha256_file(root / f), k)

    def test_a_cold_import_leaves_sys_modules_and_sys_path_as_they_were(self):
        """In a fresh interpreter: importing ens_capture leaves no wrapper-checkout module of ensemble_data's import
        registered (ensemble_data, evw5d, ess_capture), puts back an ess_capture entry it replaced, restores sys.path,
        and the checker still runs."""
        code = textwrap.dedent(f"""
            import json, sys, types
            sys.path.insert(0, {str(Path(cap.__file__).resolve().parent)!r})
            sentinel = types.ModuleType("ess_capture")
            sys.modules["ess_capture"] = sentinel
            before = list(sys.path)
            import ens_capture as cap
            out = {{"path_same": sys.path == before, "sentinel_back": sys.modules.get("ess_capture") is sentinel,
                   "left": sorted(n for n in ("ensemble_data", "evw5d") if n in sys.modules),
                   "callable": callable(cap.check_union_published),
                   "evw_ess_loaded": hasattr(cap._ensemble_data.evw, "ESS_PATH")}}
            print(json.dumps(out))
        """)
        r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout.strip().splitlines()[-1]),
                         {"path_same": True, "sentinel_back": True, "left": [], "callable": True,
                          "evw_ess_loaded": True})

    def two_products(self, key=None, metas=({}, {})):
        """One truth call, then two products with its xtrue_flat (the second's truth hook skipped: identical fine
        truth totals by construction)."""
        s5c, s5n = stand_ins()
        c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition="135", truth_reuse_key=key)
        r = np.random.default_rng(3).uniform(0.9, 1.1, self.inputs["MCgen"].shape[0])
        rcs = []
        with c.installed():
            x_true = s5n.true_xsec(dict(self.inputs, w_truth=0.5 * self.inputs["w_truth"]),
                                   np.arange(r.size) % 3 != 0, r)
            for i, m in enumerate(metas):
                xs, _ = s5c.unfold(self.inputs, "deterministic", 42, 1, 5)
                rcs.append(s5n.write_product(self.out / f"p{i}.npz", {"xsec_flat": np.asarray(xs, float).ravel(),
                                             "xtrue_flat": np.asarray(x_true, float).ravel()},
                                             {"schema": "s", "input_npz_sha256": NPZ_SHA, **m}))
        return c, rcs

    def test_a_second_product_with_the_truth_hook_skipped_stops(self):
        """Finding 4 (codex-school read 1): a truth capture serves one product; a second product with no truth call
        in between, with identical fine truth totals, STOPs with no side file."""
        with self.assertRaises(ec.Refused) as cm:
            self.two_products()
        self.assertIn("no truth call since the last product", str(cm.exception))
        self.assertTrue(cap.side_path(self.out / "p0.npz").exists())
        self.assertFalse(cap.side_path(self.out / "p1.npz").exists())
        self.assertTrue(cap.stop_path(self.out / "p1.npz").exists())

    def test_a_declared_reuse_key_admits_compute_once_write_many(self):
        key = lambda m: {"seed": m.get("seed")}  # noqa: E731
        c, rcs = self.two_products(key, ({"seed": 1, "b": 1}, {"seed": 1, "b": 2}))
        self.assertEqual(rcs, [0, 0])
        self.assertEqual([w["controls"]["truth_capture"]["use"] for w in c.written], [1, 2])
        self.out = Path(self.tmp.name) / "other"
        with self.assertRaises(ec.Refused) as cm:
            self.two_products(key, ({"seed": 1}, {"seed": 2}))
        self.assertIn("reuses the last truth capture", str(cm.exception))
        self.assertFalse(cap.side_path(self.out / "p1.npz").exists())

    def test_a_truth_left_unbound_by_a_product_cannot_be_claimed_later(self):
        """Read 2, finding 4: a truth computed for a product written WITHOUT xtrue_flat (or with a nonzero writer
        status) is consumed by that write; a later product claiming it with no truth call STOPs."""
        for first_rc in (0, 3):
            with self.subTest(first_rc=first_rc):
                self.out = Path(self.tmp.name) / f"unbound-{first_rc}"
                s5c, s5n = stand_ins()
                c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition="135")
                r = np.random.default_rng(3).uniform(0.9, 1.1, self.inputs["MCgen"].shape[0])
                with c.installed(), self.assertRaises(ec.Refused) as cm:
                    x_true = s5n.true_xsec(dict(self.inputs, w_truth=0.5 * self.inputs["w_truth"]),
                                           np.arange(r.size) % 3 != 0, r)
                    xs, _ = s5c.unfold(self.inputs, "deterministic", 42, 1, 5)
                    if first_rc == 0:                              # a product with no truth
                        s5n.write_product(self.out / "p0.npz", {"xsec_flat": np.asarray(xs, float).ravel()},
                                          {"input_npz_sha256": NPZ_SHA})
                    else:                                          # a writer status != 0: no side file
                        (self.out).mkdir(parents=True)
                        (self.out / "p0.npz").write_bytes(b"x")
                        self.assertEqual(s5n.write_product(self.out / "p0.npz", {"xsec_flat": xs.ravel()}, {}), 3)
                    xs, _ = s5c.unfold(self.inputs, "deterministic", 42, 1, 5)
                    s5n.write_product(self.out / "p1.npz", {"xsec_flat": np.asarray(xs, float).ravel(),
                                                            "xtrue_flat": np.asarray(x_true, float).ravel()},
                                      {"input_npz_sha256": NPZ_SHA})
                self.assertIn("no truth call since the last product write", str(cm.exception))
                self.assertFalse(cap.side_path(self.out / "p1.npz").exists())

    def test_a_new_truth_call_starts_a_new_capture(self):
        c, rc = self.run_one()                         # one truth call, one product
        self.assertEqual(c.written[0]["controls"]["truth_capture"], {"use": 1, "reuse_key": None, "pass": True})

    def test_a_cached_module_of_the_same_name_from_elsewhere_is_refused(self):
        """Read 2, finding 3: an ensemble_data (or evw5d) already in sys.modules from another path is not used."""
        for name in ("ensemble_data", "evw5d"):
            with self.subTest(name=name):
                here = Path(cap.__file__).resolve().parent
                real = {"ensemble_data": here / "ensemble_data.py", "evw5d": here.parent / "evw5d" / "evw5d.py"}[name]
                code = textwrap.dedent(f"""
                    import importlib.util, sys
                    sys.path[:0] = [{str(here)!r}, {str(here.parent / "evw5d")!r}]
                    spec = importlib.util.spec_from_file_location({name!r}, {str(real)!r})
                    mod = importlib.util.module_from_spec(spec); sys.modules[{name!r}] = mod
                    spec.loader.exec_module(mod)
                    mod.__file__ = "/elsewhere/{name}.py"          # the same module, cached from another path
                    sys.path[:] = [q for q in sys.path if q != {str(here.parent / "evw5d")!r}]
                    import ens_capture
                """)
                r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=120)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(f"{name} was loaded from /elsewhere/{name}.py", r.stderr)

    def test_the_import_leaves_sys_path_as_it_was(self):
        """Importing ensemble_data for C-UNION (b) does not leave the wrapper checkout's directories first on
        sys.path (the producer-first deploy rule)."""
        import importlib
        before = list(sys.path)
        sys.modules.pop("ensemble_data", None)
        importlib.reload(cap)
        try:
            self.assertEqual(sys.path, before)
        finally:
            sys.path[:] = before


class Rerun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.inputs = make_inputs()

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, sub, **kw):
        s5c, s5n = stand_ins(kw.pop("push_scale", 1.0))
        writer(s5c, s5n, self.root / sub, "p.npz", self.inputs, **kw)
        return self.root / sub / "p.npz"

    def test_identical_and_per_run(self):
        # per-run VALUES differ; the keys are on both sides (A3 §6: a per-run key may not appear on one side only)
        a = self.make("a", meta_extra={"seconds_unfold": 1.0, "slurm_job": "0"})
        b = self.make("b", meta_extra={"seconds_unfold": 99.0, "slurm_job": "1"})
        self.assertTrue(cap.rerun_check(b, a, ec.sha256_file(a))["pass"])

    def test_threads_differ_fails(self):
        a, b = self.make("a"), self.make("b", meta_extra={"threads": 32})
        self.assertFalse(cap.rerun_check(b, a, ec.sha256_file(a))["pass"])

    def test_array_differs_fails(self):
        a, b = self.make("a"), self.make("b", push_scale=1.0 + 1e-12)
        self.assertFalse(cap.rerun_check(b, a, ec.sha256_file(a))["pass"])

    PF = (("hypothesis.path", "hypothesis.sha256"), ("alternative.path", "alternative.sha256"))

    def hyp(self, path, sha, alt=None):
        return {"hypothesis": {"path": path, "label": "sJ", "sha256": sha}, "alternative": alt}

    def test_path_moved_same_content_passes(self):
        a = self.make("a", meta_extra=self.hyp("/pscratch/sd/j/josephrb/s5p-20260926/ratios/h.json", "ab"))
        b = self.make("b", meta_extra=self.hyp("/global/cfs/restore/ratios/h.json", "ab"))
        self.assertFalse(cap.rerun_check(b, a, ec.sha256_file(a))["pass"])           # strict without the ruling
        res = cap.rerun_check(b, a, ec.sha256_file(a), self.PF)
        self.assertTrue(res["pass"])
        self.assertEqual(res["path_content"]["hypothesis.path"]["remade_path"], "/global/cfs/restore/ratios/h.json")

    def test_path_moved_other_content_fails(self):
        a = self.make("a", meta_extra=self.hyp("/old/h.json", "ab"))
        b = self.make("b", meta_extra=self.hyp("/new/h.json", "cd"))
        self.assertFalse(cap.rerun_check(b, a, ec.sha256_file(a), self.PF)["pass"])

    def test_reference_without_sha_keeps_path_strict(self):      # §5 C-BIND (ii): excluded ONLY beside a sha
        a = self.make("a", meta_extra=self.hyp("/old/h.json", None))
        self.assertFalse(cap.rerun_check(self.make("b", meta_extra=self.hyp("/new/h.json", None)), a,
                                         ec.sha256_file(a), self.PF)["pass"])                      # path moved
        self.assertFalse(cap.rerun_check(self.make("c", meta_extra=self.hyp("/new/h.json", "ab")), a,
                                         ec.sha256_file(a), self.PF)["pass"])                      # sha only in rerun
        self.assertTrue(cap.rerun_check(self.make("d", meta_extra=self.hyp("/old/h.json", None)), a,
                                        ec.sha256_file(a), self.PF)["pass"])                       # same path

    def test_other_meta_still_strict_under_path_rule(self):
        a = self.make("a", meta_extra=self.hyp("/old/h.json", "ab"))
        b = self.make("b", meta_extra={**self.hyp("/new/h.json", "ab"), "threads": 32})
        self.assertFalse(cap.rerun_check(b, a, ec.sha256_file(a), self.PF)["pass"])

    def test_alternative_present_in_one_only_fails(self):
        a = self.make("a", meta_extra=self.hyp("/old/h.json", "ab"))
        b = self.make("b", meta_extra=self.hyp("/old/h.json", "ab", alt={"path": "/x", "sha256": "ee"}))
        self.assertFalse(cap.rerun_check(b, a, ec.sha256_file(a), self.PF)["pass"])

    OLD, NEW = "5adcd576eb46f443fe4133b05044cd315c0eeb0f281e21acee5f2318b4bab248", "1" * 64

    def test_a3_per_run_key_on_one_side_fails(self):
        # A3 rev 4.1 §6: a per-run key present on either side must be present on both (grader compare_rerun)
        for i, extra in enumerate(({"slurm_job": "1"}, {"refinement": {"seconds": 1.0, "n": 3}})):
            a = self.make("a%d" % i, meta_extra=extra)
            base = {"refinement": {"n": 3}} if "refinement" in extra else {}
            b = self.make("b%d" % i, meta_extra=base)
            res = cap.rerun_check(b, a, ec.sha256_file(a), per_run_symmetric=True)
            self.assertFalse(res["pass"], extra)
            self.assertEqual(res["a3"]["per_run_symmetric"]["one_sided"],
                             ["slurm_job"] if "slurm_job" in extra else ["refinement.seconds"])
        a = self.make("c", meta_extra={"slurm_job": "1", "refinement": {"seconds": 1.0}})
        b = self.make("d", meta_extra={"slurm_job": "2", "refinement": {"seconds": 9.0}})
        self.assertTrue(cap.rerun_check(b, a, ec.sha256_file(a), per_run_symmetric=True)["pass"])   # both: values free

    def test_a3_pins_pair(self):
        a = self.make("a", meta_extra={"pins_sha256": self.OLD})
        b = self.make("b", meta_extra={"pins_sha256": self.NEW})
        sa = ec.sha256_file(a)
        self.assertFalse(cap.rerun_check(b, a, sa)["pass"])                                 # strict without the pair
        res = cap.rerun_check(b, a, sa, pins_pair=(self.OLD, self.NEW), relocation_verdict="PASS")
        self.assertTrue(res["pass"])
        self.assertEqual((res["a3"]["pins_pair"]["saved"], res["a3"]["pins_pair"]["remade"]), (self.OLD, self.NEW))
        for v in (None, "FAIL", "pass"):                                                    # only the verdict PASS
            self.assertFalse(cap.rerun_check(b, a, sa, pins_pair=(self.OLD, self.NEW), relocation_verdict=v)["pass"])
        c = self.make("c", meta_extra={"pins_sha256": "2" * 64})                            # another new sha
        self.assertFalse(cap.rerun_check(c, a, sa, pins_pair=(self.OLD, self.NEW), relocation_verdict="PASS")["pass"])
        d = self.make("d", meta_extra={"pins_sha256": self.NEW})                            # saved is not the old
        self.assertFalse(cap.rerun_check(b, d, ec.sha256_file(d), pins_pair=(self.OLD, self.NEW),
                                         relocation_verdict="PASS")["pass"])
        e = self.make("e")                                                                  # pins missing in rerun
        self.assertFalse(cap.rerun_check(e, a, sa, pins_pair=(self.OLD, self.NEW), relocation_verdict="PASS")["pass"])
        f = self.make("f", meta_extra={"pins_sha256": self.NEW, "threads": 32})            # other meta still strict
        self.assertFalse(cap.rerun_check(f, a, sa, pins_pair=(self.OLD, self.NEW), relocation_verdict="PASS")["pass"])
        for bad in ((self.OLD, self.OLD), (self.OLD, "abc"), (self.OLD.upper(), self.NEW)):
            with self.assertRaises(ec.Refused):
                cap.rerun_check(b, a, sa, pins_pair=bad, relocation_verdict="PASS")

    def test_wrong_manifest_sha_refused(self):
        a, b = self.make("a"), self.make("b")
        with self.assertRaises(ec.Refused):
            cap.rerun_check(b, a, "0" * 64)


class Normalization(unittest.TestCase):
    """The --npz's normalization in every side file (LR's spec, the director, 2026-12-09)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "out"
        self.inputs = make_inputs()

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_values_and_the_flux_digest_are_the_npz_s(self):
        """Distinct values, so a member read from another key is caught; the flux digest is over the little-endian
        C-order bytes of the array AS STORED (a float32 flux is not hashed as float64), whatever its byte order."""
        import hashlib
        flux = np.array([[1.0, 2.5], [3.25, 4.0]], dtype=">f4")
        got = ec.normalization_of({"flux": flux, "data_pot": np.float64(1.75e20), "n_nucleons": np.float64(2.5e30)},
                                  "ab" * 32)
        want = hashlib.sha256(np.array([1.0, 2.5, 3.25, 4.0], dtype="<f4").tobytes()).hexdigest()
        self.assertEqual(got, {"source": "--npz", "input_npz_sha256": "ab" * 32, "data_pot": 1.75e20,
                               "n_nucleons": 2.5e30, "flux_cv_sha256": want, "flux_cv_dtype": "<f4", "flux_cv_shape": [2, 2], "extraction": ec.NPZ_EXTRACTION})
        self.assertNotEqual(want, hashlib.sha256(flux.astype("<f8").tobytes()).hexdigest())
        self.assertEqual(ec.normalization_of({"flux": np.asfortranarray(flux.astype("<f4")), "data_pot": 1.75e20,
                                              "n_nucleons": 2.5e30})["flux_cv_sha256"], want)
        npz = Path(self.tmp.name) / "in.npz"
        np.savez(npz, flux=flux, data_pot=np.float64(1.75e20), n_nucleons=np.float64(2.5e30), MCgen=np.zeros(3))
        self.assertEqual(ec.normalization_of_npz(npz, "ab" * 32), got)
        for bad in ({"flux": flux, "data_pot": 1.0}, {"flux": np.array(["x"], object), "data_pot": 1.0, "n_nucleons": 1.0}):
            with self.assertRaisesRegex(ec.Refused, "normalization"):
                ec.normalization_of(bad)
        with self.assertRaisesRegex(ec.Refused, "is not a sha256"):
            ec.normalization_of({"flux": flux, "data_pot": 1.0, "n_nucleons": 1.0}, "07fccc1a")

    def test_every_side_carries_it_bound_to_the_product_s_digest(self):
        s5c, s5n = stand_ins()
        c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition="135")
        with c.installed():
            self.assertEqual(writer(s5c, s5n, self.out, "p.npz", self.inputs), 0)
        _, side = ec.read_npz_hashed(cap.side_path(self.out / "p.npz"))
        self.assertEqual(json.loads(str(side["meta"]))["normalization"], {**NORM, "input_npz_sha256": NPZ_SHA})
        self.assertTrue(complete(self.out, ["p.npz"], {"p.npz": True}, "135", written=c.written)["pass"])
        other = {**NORM, "data_pot": 2 * NORM["data_pot"]}
        row = complete(self.out, ["p.npz"], {"p.npz": True}, "135", written=c.written, normalization=other)["rows"][0]
        self.assertEqual((row["normalization_matches"], row["pass"], row["link_matches"]), (False, False, True))

    def test_a_capture_without_one_or_a_product_without_a_digest_refuses(self):
        s5c, s5n = stand_ins()
        for bad in (None, {}, {**NORM, "extra": 1}, {k: v for k, v in NORM.items() if k != "flux_cv_sha256"}):
            with self.subTest(bad=bad), self.assertRaisesRegex(ec.Refused, "needs the --npz's normalization"):
                cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=bad, definition="135")
        for meta, needle in (({"input_npz_sha256": None}, "does not bind"), ({"input_npz_sha256": "07fccc1a"}, "does not bind")):
            out = self.out / str(len(needle)) / ("n" if meta["input_npz_sha256"] is None else "s")
            c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition="135")
            with self.subTest(meta=meta), c.installed(), self.assertRaisesRegex(ec.Refused, needle):
                writer(s5c, s5n, out, "p.npz", self.inputs, meta_extra=meta)
            self.assertFalse(cap.side_path(out / "p.npz").exists())
        pinned = {**NORM, "input_npz_sha256": "cd" * 32}                   # reference-free: the C-INPUT pin
        c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=pinned, definition="135")
        with c.installed(), self.assertRaisesRegex(ec.Refused, "does not bind"):
            writer(s5c, s5n, self.out / "pin", "p.npz", self.inputs)          # the product records NPZ_SHA

    def test_the_extraction_is_derived_from_the_product_meta(self):
        """LR's settlement (the director, 2026-12-09): which flux and denominator a product's extraction used."""
        d = {"flux_table_sha256": "f1" * 32, "pins_sha256": "e2" * 32}
        ex = cap.extraction_of
        self.assertEqual(ex("s5n_pseudo", {"role": "toy", "universes": ["Flux_7"]}), ec.NPZ_EXTRACTION)
        for meta, universes, flux in (({"role": "toy", "universes": ["GEANT_Pion_1", "Flux_7"]}, ["GEANT_Pion_1", "Flux_7"], "Flux_7"),
                                      ({"role": "block", "item": "MaRES_0"}, ["MaRES_0"], None),
                                      ({"role": "block", "item": "Flux_12"}, ["Flux_12"], "Flux_12"),
                                      ({"role": "control", "item": "GEANT_Pion_0"}, ["GEANT_Pion_0"], None),
                                      ({"role": "control", "item": "setA_b1"}, [], None),
                                      ({"role": "stat", "item": "7"}, [], None),
                                      ({"role": "central", "item": "T"}, [], None),
                                      ({"role": "clipmean", "item": "T"}, [], None),
                                      # a tag that only starts with "Flux" is not a Flux universe (the producer's rule)
                                      ({"role": "toy", "universes": ["FluxFoo_1", "Flux_3"]}, ["FluxFoo_1", "Flux_3"], "Flux_3")):
            with self.subTest(meta=meta):
                got = ex("ll5d_b", {**meta, **d})
                self.assertEqual(got, {"source": "product-meta", "universes": universes, "flux_universe": flux,
                                       **(d if universes else {"flux_table_sha256": None, "pins_sha256": None})})
        for meta, needle in (({"role": "toy", "universes": ["Flux_1", "Flux_2"]}, "2 Flux universes"),
                             ({"item": "T"}, "role None"), ({"role": "capture", "item": "T"}, "role 'capture'"),
                             ({"role": "toy"}, "not a list of tags"),
                             ({"role": "block", "item": "MaRES_0", "flux_table_sha256": None, "pins_sha256": "e2" * 32},
                              "missing or malformed")):
            with self.subTest(meta=meta), self.assertRaisesRegex(ec.Refused, needle):
                ex("ll5d_b", {**d, **meta})

    def test_flux_is_the_producers_flux_tag(self):
        """ens_capture.FLUX is a copy (no producer import before the scan); it must be s1_assemble.FLUX."""
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        try:
            import s1_assemble
        finally:
            sys.path.pop(0)
        self.assertEqual(cap.FLUX, s1_assemble.FLUX)

    def test_a_side_whose_extraction_is_not_its_product_s_fails_complete(self):
        """A side whose extraction names another universe than its product's meta fails its row."""
        s5c, s5n = stand_ins()
        c = cap.UnionCapture(s5c, s5n, flat_index, "ll5d_b", normalization=NORM, definition="135")
        meta = {"role": "toy", "item": "all_1", "universes": ["Flux_7", "GEANT_Pion_1"],
                "flux_table_sha256": "f1" * 32, "pins_sha256": "e2" * 32}
        with c.installed():
            writer(s5c, s5n, self.out, "p.npz", self.inputs, meta_extra=meta)
        args = (self.out, ["p.npz"], {"p.npz": True}, "135")
        self.assertTrue(complete(*args, written=c.written, writer="ll5d_b")["pass"])
        row = complete(*args, written=c.written, writer="s5n_pseudo")["rows"][0]          # another wrapper's side
        self.assertFalse(row["normalization_matches"])
        s = cap.side_path(self.out / "p.npz")
        _, side = ec.read_npz_hashed(s)
        smeta = json.loads(str(side["meta"]))
        smeta["normalization"]["extraction"].update(universes=["Flux_8", "GEANT_Pion_1"], flux_universe="Flux_8")
        s.unlink()
        digest = ec.write_npz_x(s, {**side, "meta": np.array(json.dumps(smeta, sort_keys=True))})
        row = complete(*args, written=[{**c.written[0], "side_sha256": digest}], writer="ll5d_b")["rows"][0]
        self.assertEqual((row["normalization_matches"], row["side_bytes_recorded"], row["link_matches"]),
                         (False, True, True))

    def test_a_side_without_it_fails_complete(self):
        s5c, s5n = stand_ins()
        c = cap.UnionCapture(s5c, s5n, flat_index, "stand-in", normalization=NORM, definition="135")
        with c.installed():
            writer(s5c, s5n, self.out, "p.npz", self.inputs)
        s = cap.side_path(self.out / "p.npz")
        _, side = ec.read_npz_hashed(s)
        meta = json.loads(str(side["meta"]))
        del meta["normalization"]
        side = {**side, "meta": np.array(json.dumps(meta, sort_keys=True))}
        s.unlink()
        digest = ec.write_npz_x(s, side)
        written = [{**c.written[0], "side_sha256": digest}]
        row = complete(self.out, ["p.npz"], {"p.npz": True}, "135", written=written)["rows"][0]
        self.assertEqual((row["normalization_matches"], row["side_bytes_recorded"], row["pass"]), (False, True, False))
        self.assertFalse(cap.complete(self.out, ["p.npz"], {"p.npz": True}, "135", written=c.written)["pass"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
