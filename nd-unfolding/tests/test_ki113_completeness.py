"""KNOWN_ISSUES 113: an MC-bootstrap replica's completeness is the central value's (ofin from the UN-resampled
w_truth over the never-resampled denom_nd), not its own c_b = sum(pm * w) / sum(w).

The tests, on the synthetic world of test_fd_1b (no real data; the unfold's training is replaced by a fixed push, as
test_fd_1b_mc does, so only the extraction is exercised):

* RED before the fix, GREEN after: a replica's xsec equals the extraction with the CENTRAL completeness.
* The validation identity every lane uses (the director, 2026-12-12): per fine cell, xs_fixed = xs_old * c_b / c,
  to RTOL[dtype] on cells with c_b > 0, and exactly 0 where c_b = 0 < c or c = 0. c and c_b are recomputed here
  on CPU from the input and the replica's MC stream.
* Non-replica inputs (no COMP_KEY) take the code path they took before, bit for bit.
* permute keeps COMP_KEY row-aligned with w_truth; and the key reaches s5c_unfold.unfold through every production
  path that builds or forwards a replica: s5p_numerics.unfold_one (so fd_1b_mc and fd_1b_toys), s5n_pseudo
  .unfold_negweight (with and without permute), s5c_pseudo.run_bootstrap, and fd_xcov.replica_external.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ND))
sys.path.insert(1, str(Path(__file__).resolve().parent))

import fd_xcov  # noqa: E402
import s5c_pseudo  # noqa: E402
import s5c_unfold  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_numerics  # noqa: E402
import s5e_trace  # noqa: E402
from xsec_nd import extract_cross_section_nd  # noqa: E402
from test_fd_1b import World  # noqa: E402

# The declared tolerance table (KI-113 fix PR; the director, 2026-12-12). Every unfold's xsec_flat is float64 (the
# histograms are np.histogramdd / bincount, and xsec_nd divides in float64), whatever the training dtype; f rebuilt
# from an ensemble column uses ensemble_common.F_RTOL of the column's dtype (1e-6 float32, 1e-12 float64).
RTOL_XSEC_FLAT = 1e-12


class _no_factory:
    def __init__(self, extra, record):
        self.record = record

    def __enter__(self):
        self.record.append([])
        return None

    def __exit__(self, *a):
        return False


def extract(d: dict, wpush: np.ndarray, w_comp: np.ndarray) -> np.ndarray:
    """s5c_unfold.unfold's extraction with the completeness's truth weights given explicitly."""
    m = d["pass_truth"]
    samp = np.column_stack([d["MCgen"][m, i] for i in range(d["MCgen"].shape[1])])
    unf, _ = np.histogramdd(samp, bins=d["edges"], weights=wpush * d["w_truth"][m])
    ofin, _ = np.histogramdd(samp, bins=d["edges"], weights=w_comp[m])
    dn = d["denom_nd"]
    comp = np.zeros_like(ofin)
    comp[dn > 0] = ofin[dn > 0] / dn[dn > 0]
    xs, _ = extract_cross_section_nd(unf, comp, d["flux"], float(d["data_pot"]), float(d["n_nucleons"]), d["edges"])
    return xs


def completeness(d: dict, w: np.ndarray) -> np.ndarray:
    m = d["pass_truth"]
    samp = np.column_stack([d["MCgen"][m, i] for i in range(d["MCgen"].shape[1])])
    ofin, _ = np.histogramdd(samp, bins=d["edges"], weights=w[m])
    c = np.zeros_like(ofin)
    dn = d["denom_nd"]
    c[dn > 0] = ofin[dn > 0] / dn[dn > 0]
    return c


def run_unfold(d: dict, push: np.ndarray) -> np.ndarray:
    with mock.patch.object(s5c_unfold.onc, "omnifold_loop", lambda *a, **k: (None, push)), \
            mock.patch.object(s5c_unfold, "estimator_config", _no_factory):
        xs, _ = s5c_unfold.unfold(d, "deterministic", 42, 1, 5)
    return np.asarray(xs, float)


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="ki113-"))
        cls.w = World(cls.tmp)
        cls.inputs = s5c_unfold.load_inputs(cls.w.inputs)
        bz = np.load(cls.w.bkg, allow_pickle=True)
        cls.bkg = {"bkg_reco": bz["bkg_reco"], "bkg_w": bz["bkg_w"], "bkg_nd": bz["bkg_nd"]}
        cls.exp = s5n_pseudo.build_data(cls.inputs, cls.bkg)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def unf_in(self, exp: dict) -> dict:
        d = s5e_trace.unf_inputs(exp, self.inputs["measured"], np.ones(len(self.inputs["measured"])))
        return d

    def push(self) -> np.ndarray:
        m = np.asarray(self.exp["pass_truth"], bool)
        return np.random.default_rng(6).uniform(0.7, 1.3, int(m.sum()))


class Regression(Case):
    def test_replica_uses_the_central_completeness(self):
        """RED before the fix (the replica divided by its own c_b), GREEN after."""
        rep = s5n_pseudo.bootstrap_replica(self.exp, 3)
        d, push = self.unf_in(rep), self.push()
        got = run_unfold(d, push)
        want = extract(d, push, np.asarray(self.exp["w_truth"], float))
        np.testing.assert_array_equal(got, want)
        own = extract(d, push, np.asarray(rep["w_truth"], float))
        self.assertFalse(np.array_equal(got, own), "the replica still divides by its own c_b")

    def test_training_inputs_and_streams_unchanged(self):
        """Only COMP_KEY is added: every other array is what the unfixed replica held, byte for byte."""
        b = 5
        rep = s5n_pseudo.bootstrap_replica(self.exp, b)
        pm = np.random.default_rng(b + 10_000_000).poisson(1.0, self.exp["w_truth"].shape[0]).astype(float)
        np.testing.assert_array_equal(rep["w_truth"], self.exp["w_truth"] * pm)
        np.testing.assert_array_equal(rep["w_reco"], self.exp["w_reco"] * pm)
        np.testing.assert_array_equal(rep["obs_counts"], np.random.default_rng(b).poisson(self.exp["obs_counts"]))
        t = np.random.default_rng(b + 20_000_000).poisson(1.0, self.exp["tmpl_w"].shape[0])
        np.testing.assert_array_equal(rep["tmpl_w"], self.exp["tmpl_w"] * t)
        self.assertIs(rep[s5c_unfold.COMP_KEY], self.exp["w_truth"])
        self.assertEqual(set(rep) - set(self.exp), {s5c_unfold.COMP_KEY})

    def test_a_replica_of_a_replica_keeps_the_original_weights(self):
        rep2 = s5n_pseudo.bootstrap_replica(s5n_pseudo.bootstrap_replica(self.exp, 2), 9)
        self.assertIs(rep2[s5c_unfold.COMP_KEY], self.exp["w_truth"])


class Identity(Case):
    def check(self, exp: dict, b: int) -> dict:
        rep = s5n_pseudo.bootstrap_replica(exp, b)
        d, push = self.unf_in(rep), self.push()
        new = run_unfold(d, push)
        old = extract(d, push, np.asarray(rep["w_truth"], float))          # the unfixed product
        pm = np.random.default_rng(b + 10_000_000).poisson(1.0, exp["w_truth"].shape[0]).astype(float)
        c = completeness(d, np.asarray(exp["w_truth"], float)).ravel()
        cb = completeness(d, np.asarray(exp["w_truth"], float) * pm).ravel()
        new, old = new.ravel(), old.ravel()
        live = (c > 0) & (cb > 0)
        rel = np.abs(new[live] / (old[live] * cb[live] / c[live]) - 1) if np.any(old[live] != 0) else np.zeros(0)
        rel = rel[np.isfinite(rel)]
        self.assertTrue(np.all(rel <= RTOL_XSEC_FLAT), f"max_rel {rel.max() if rel.size else 0}")
        zero = ((cb == 0) & (c > 0)) | (c == 0)
        self.assertTrue(np.all(new[zero] == 0) and np.all(old[zero] == 0))
        return {"max_rel": float(rel.max()) if rel.size else 0.0, "cb_zero_cells": int(((cb == 0) & (c > 0)).sum())}

    def test_identity_holds_per_cell(self):
        out = [self.check(self.exp, b) for b in (1, 7, 30)]
        self.assertTrue(all(o["max_rel"] <= RTOL_XSEC_FLAT for o in out))

    def test_identity_with_a_cell_whose_cb_is_zero(self):
        """One cell holding a single MC truth row, at a b whose MC draw removes that row: c_b = 0 < c there."""
        exp = dict(self.exp)
        m = np.flatnonzero(np.asarray(exp["pass_truth"], bool))
        gen = np.array(exp["MCgen"], copy=True)
        lone = m[0]
        gen[lone] = [e[-1] - 1e-9 * (e[-1] - e[0]) for e in exp["edges"]]   # the last cell of every axis
        others = np.setdiff1d(m, [lone])
        in_last = np.all([gen[others, i] >= exp["edges"][i][-2] for i in range(gen.shape[1])], axis=0)
        gen[others[in_last]] = [e[0] for e in exp["edges"]]                  # nobody else in that cell
        exp["MCgen"] = gen
        b = next(b for b in range(1, 1000)
                 if np.random.default_rng(b + 10_000_000).poisson(1.0, exp["w_truth"].shape[0])[lone] == 0)
        out = self.check(exp, b)
        self.assertGreaterEqual(out["cb_zero_cells"], 1)


class NonReplica(Case):
    def test_central_is_bit_identical(self):
        """No COMP_KEY: the extraction is the unfixed code's, bit for bit."""
        d, push = self.unf_in(self.exp), self.push()
        self.assertNotIn("w_truth_comp", d)          # by name, so this test also runs (and passes) on unfixed code
        np.testing.assert_array_equal(run_unfold(d, push), extract(d, push, np.asarray(d["w_truth"], float)))

    def test_xs_from_push_matches_unfold(self):
        rep = s5n_pseudo.bootstrap_replica(self.exp, 4)
        for e in (self.exp, rep):
            d, push = self.unf_in(e), self.push()
            np.testing.assert_array_equal(s5e_trace.xs_from_push(d, push), run_unfold(d, push))


class Paths(Case):
    def captured(self, call) -> dict:
        seen = {}

        def capture(unf_in, *a, **k):
            seen["unf_in"] = unf_in
            raise StopIteration
        with mock.patch.object(s5c_unfold, "unfold", capture):
            with self.assertRaises(StopIteration):
                call(capture)
        return seen["unf_in"]

    def assert_carries(self, unf_in: dict):
        self.assertIn(s5c_unfold.COMP_KEY, unf_in)
        pt = np.asarray(unf_in["pass_truth"], bool)
        self.assertEqual(unf_in[s5c_unfold.COMP_KEY].shape, unf_in["w_truth"].shape)
        self.assertTrue(np.any(unf_in[s5c_unfold.COMP_KEY][pt] != unf_in["w_truth"][pt]))

    def test_permute_keeps_rows_aligned(self):
        d = self.unf_in(s5n_pseudo.bootstrap_replica(self.exp, 8))
        p = s5c_unfold.permute(d, 11)
        pm = np.random.default_rng(8 + 10_000_000).poisson(1.0, self.exp["w_truth"].shape[0]).astype(float)
        order = np.random.default_rng(11).permutation(d["MCgen"].shape[0])
        np.testing.assert_array_equal(p[s5c_unfold.COMP_KEY] * pm[order], p["w_truth"])

    def test_unfold_one(self):
        rep = s5n_pseudo.bootstrap_replica(self.exp, 3)
        feat = self.inputs["measured"]
        with mock.patch.object(s5e_trace, "measured_side", lambda *a, **k: (feat, np.ones(len(feat)), {})):
            self.assert_carries(self.captured(
                lambda f: s5p_numerics.unfold_one(rep, np.float32, 42, 1, 5, unfold_fn=f)))

    def test_unfold_negweight_with_and_without_permute(self):
        rep = s5n_pseudo.bootstrap_replica(self.exp, 3)
        refine = lambda feat, signed, params: (np.abs(signed), np.ones(len(signed)), 0.0)  # noqa: E731  (w_ref, g, frac)
        for ps in (None, 17):
            self.assert_carries(self.captured(
                lambda f: s5n_pseudo.unfold_negweight(rep, 42, 1, 5, permute_seed=ps, refine_fn=refine, unfold_fn=f)))

    def test_run_bootstrap(self):
        a = types.SimpleNamespace(bootstrap_seeds="2:2", out=self.tmp / "rb", truth="nominal", amplitude=0.0,
                                  split_key=None, pseudo_seed=1, config="deterministic", estimator_seed=42,
                                  threads=1, iters=5)
        exp_inputs = dict(self.unf_in(self.exp))
        with mock.patch.object(s5c_pseudo, "build_experiment", lambda *a, **k: (exp_inputs, None, {})):
            self.assert_carries(self.captured(lambda f: s5c_pseudo.run_bootstrap(a, self.inputs, self.bkg, "x", "y")))

    def test_replica_external_matches_bootstrap_replica(self):
        rep = s5n_pseudo.bootstrap_replica(self.exp, 3)
        ext = fd_xcov.replica_external(self.exp, *fd_xcov.native_draws(self.exp, 3))
        self.assertIs(ext[s5c_unfold.COMP_KEY], rep[s5c_unfold.COMP_KEY])


if __name__ == "__main__":
    unittest.main()
