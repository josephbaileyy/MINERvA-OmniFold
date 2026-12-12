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
  path that builds or forwards a replica: s5p_numerics.unfold_one (fd_1b_mc's stat and setA_b1, so LL5D; seeds and
  set A) INSIDE s5c_unfold.completeness_forwarding(), s5n_pseudo.unfold_negweight (toys; with and without permute),
  s5c_pseudo.run_bootstrap, and fd_xcov.replica_external.
* Fail-closed (the identity detector): a replica's w_truth that reaches the completeness without COMP_KEY refuses;
  unfold_one without the swap is that case (s5e_trace.unf_inputs copies a fixed key list; s5e_trace.py is
  byte-frozen, ensemble_data pins it). Non-replica inputs are untouched by the swap and never refuse.
* s5e_trace's own replica path is unfixed and unused (KNOWN_ISSUES 113, D01 log). Its traced_unfold check
  (s5e_trace.py:258, xs == xs_from_push) would refuse THIS fixture's keyed replica, because the two extractions differ
  on it. That is data-dependent (a replica whose results agree, e.g. all zero, passes): not a general guard.
"""
from __future__ import annotations

import contextlib
import gc
import importlib.util
import shutil
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ND))
sys.path.insert(1, str(Path(__file__).resolve().parent))

import fd_1b_mc  # noqa: E402
import fd_1b_toys  # noqa: E402
import fd_xcov  # noqa: E402
import s5c_pseudo  # noqa: E402
import s5c_unfold  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_numerics  # noqa: E402
import s5e_trace  # noqa: E402
from xsec_nd import extract_cross_section_nd  # noqa: E402
from test_fd_1b import World  # noqa: E402


@contextlib.contextmanager
def module_entry(name: str, value):
    """Replace ONE sys.modules entry and restore only that entry (read 3)."""
    missing = object()
    prev = sys.modules.get(name, missing)
    sys.modules[name] = value
    try:
        yield
    finally:
        if prev is missing:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = prev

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
    return xs                                     # raw: the identity asserts its dtype (read 1)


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

    def unf_in(self, exp: dict, swap: bool = True) -> dict:
        args = (exp, self.inputs["measured"], np.ones(len(self.inputs["measured"])))
        if not swap:
            return s5e_trace.unf_inputs(*args)
        # nullcontext where the swap does not exist (the red run on unfixed code), so that run fails on the numbers
        with getattr(s5c_unfold, "completeness_forwarding", contextlib.nullcontext)():
            return s5e_trace.unf_inputs(*args)

    def side(self):
        feat = self.inputs["measured"]
        return mock.patch.object(s5e_trace, "measured_side", lambda *a, **k: (feat, np.ones(len(feat)), {}))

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
        """Every cell, nothing filtered (read 1): the raw xsec_flat is float64 and finite; every live cell (c, c_b > 0)
        equals old * c_b / c at rtol 1e-12, atol 0; every c_b = 0 < c cell and every c = 0 cell is exactly 0."""
        rep = s5n_pseudo.bootstrap_replica(exp, b)
        d, push = self.unf_in(rep), self.push()
        new = run_unfold(d, push)
        self.assertEqual(np.asarray(new).dtype, np.float64)
        old = extract(d, push, np.asarray(rep["w_truth"], float))          # the unfixed product
        pm = np.random.default_rng(b + 10_000_000).poisson(1.0, exp["w_truth"].shape[0]).astype(float)
        c = completeness(d, np.asarray(exp["w_truth"], float)).ravel()
        cb = completeness(d, np.asarray(exp["w_truth"], float) * pm).ravel()
        new, old = np.asarray(new).ravel(), np.asarray(old).ravel()
        self.assertTrue(np.all(np.isfinite(new)) and np.all(np.isfinite(old)))
        live = (c > 0) & (cb > 0)
        self.assertTrue(np.any(old[live] != 0), "no live cell carries a nonzero result: the identity checks nothing")
        want = old[live] * cb[live] / c[live]
        np.testing.assert_allclose(new[live], want, rtol=RTOL_XSEC_FLAT, atol=0)
        nz = want != 0
        rel = np.abs(new[live][nz] / want[nz] - 1)
        cb_zero, c_zero = (cb == 0) & (c > 0), c == 0
        np.testing.assert_array_equal(new[cb_zero | c_zero], 0)
        np.testing.assert_array_equal(old[cb_zero | c_zero], 0)
        return {"max_rel": float(rel.max()), "live_cells": int(live.sum()), "cb_zero_cells": int(cb_zero.sum()),
                "c_zero_cells": int(c_zero.sum())}

    def test_identity_holds_per_cell(self):
        out = [self.check(self.exp, b) for b in (1, 7, 30)]
        self.assertTrue(all(o["max_rel"] <= RTOL_XSEC_FLAT for o in out))

    def test_identity_with_a_cell_whose_c_is_zero(self):
        """Every MC truth row moved out of the last cell of every axis: c = 0 there (and so c_b = 0)."""
        exp = dict(self.exp)
        gen = np.array(exp["MCgen"], copy=True)
        m = np.flatnonzero(np.asarray(exp["pass_truth"], bool))
        gen[m[0]] = [e[-1] - 1e-9 * (e[-1] - e[0]) for e in exp["edges"]]  # make sure the cell was populated
        in_last = np.all([gen[:, i] >= exp["edges"][i][-2] for i in range(gen.shape[1])], axis=0)
        self.assertGreater(int(in_last.sum()), 0)
        gen[in_last] = [e[0] for e in exp["edges"]]
        exp["MCgen"] = gen
        out = self.check(exp, 3)
        self.assertGreaterEqual(out["c_zero_cells"], 1)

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
        """No COMP_KEY: the extraction is the unfixed code's formula, bit for bit (shape, dtype and C-order bytes)."""
        d, push = self.unf_in(self.exp, swap=False), self.push()
        self.assertNotIn("w_truth_comp", d)          # by name, so this test also runs (and passes) on unfixed code
        got, want = np.asarray(run_unfold(d, push)), np.asarray(extract(d, push, np.asarray(d["w_truth"], float)))
        self.assertEqual((got.shape, got.dtype), (want.shape, want.dtype))
        self.assertEqual(np.ascontiguousarray(got).tobytes(), np.ascontiguousarray(want).tobytes())

    def test_swap_is_a_no_op_off_replicas(self):
        args = (self.exp, self.inputs["measured"], np.ones(len(self.inputs["measured"])))
        plain = s5e_trace.unf_inputs(*args)
        with s5c_unfold.completeness_forwarding():
            swapped = s5e_trace.unf_inputs(*args)
        self.assertEqual(set(plain), set(swapped))
        for k in plain:
            self.assertIs(plain[k], swapped[k])
        push = self.push()
        np.testing.assert_array_equal(run_unfold(swapped, push), run_unfold(plain, push))

    def test_xs_from_push_differs_from_the_fixed_unfold_on_a_keyed_replica(self):
        """The two extractions s5e_trace.traced_unfold compares at :258 (it is not called here: it needs a real fit).
        Equal on the central; NOT equal on this fixed replica, so :258 would refuse it. That refusal is data-dependent:
        a replica whose results agree (all zero) would pass. No caller traces a replica (logged, D01)."""
        push = self.push()
        d = self.unf_in(self.exp)
        np.testing.assert_array_equal(s5e_trace.xs_from_push(d, push), run_unfold(d, push))
        d = self.unf_in(s5n_pseudo.bootstrap_replica(self.exp, 4))
        self.assertFalse(np.array_equal(s5e_trace.xs_from_push(d, push), run_unfold(d, push)))


class Detector(Case):
    def builders(self):
        yield "bootstrap_replica", s5n_pseudo.bootstrap_replica(self.exp, 3)
        yield "replica_external", fd_xcov.replica_external(self.exp, *fd_xcov.native_draws(self.exp, 3))
        yield "mc_template_streams", fd_1b_toys.mc_template_streams(self.exp, 3)
        yield "stat_experiment", fd_1b_mc.stat_experiment(self.inputs, self.bkg, None, None, 1)

    def test_every_builder_marks_its_replica(self):
        for name, rep in self.builders():
            with self.subTest(name):
                self.assertTrue(s5c_unfold.is_marked_replica_truth(rep["w_truth"]))
                self.assertIn(s5c_unfold.COMP_KEY, rep)

    def test_a_dropped_key_refuses(self):
        for name, rep in self.builders():
            with self.subTest(name):
                d = self.unf_in(rep, swap=False)
                self.assertNotIn(s5c_unfold.COMP_KEY, d)
                with self.assertRaisesRegex(RuntimeError, "KNOWN_ISSUES 113"):
                    run_unfold(d, self.push())

    def test_unfold_one_refuses_without_the_swap_and_is_fixed_with_it(self):
        rep = fd_1b_mc.stat_experiment(self.inputs, self.bkg, None, None, 1)       # LL5D's stat / setA_b1 replica
        push = self.push()
        fake = lambda unf_in, *a, **k: (run_unfold(unf_in, push), [])  # noqa: E731
        with self.side():
            with self.assertRaisesRegex(RuntimeError, "KNOWN_ISSUES 113"):
                fd_1b_mc._unfold_one64(rep, 1, fake)
            with s5c_unfold.completeness_forwarding():
                xs, _ = fd_1b_mc._unfold_one64(rep, 1, fake)
        d = self.unf_in(rep)
        np.testing.assert_array_equal(xs, extract(d, push, np.asarray(rep[s5c_unfold.COMP_KEY], float)))

    def test_the_swap_restores_unf_inputs_even_on_error(self):
        original = s5e_trace.unf_inputs
        with self.assertRaises(KeyError):
            with s5c_unfold.completeness_forwarding():
                self.assertIsNot(s5e_trace.unf_inputs, original)
                raise KeyError("x")
        self.assertIs(s5e_trace.unf_inputs, original)

    def test_a_dead_replica_leaves_the_registry(self):
        rep = s5n_pseudo.bootstrap_replica(self.exp, 6)
        k = id(rep["w_truth"])
        self.assertIn(k, s5c_unfold._REPLICA_TRUTH)
        del rep
        gc.collect()
        self.assertNotIn(k, s5c_unfold._REPLICA_TRUTH)

    def alias(self, name: str):
        """A separate instance of s5c_unfold, executed from its file under another name and NOT entered in sys.modules;
        the canonical module is untouched."""
        spec = importlib.util.spec_from_file_location(name, ND / "s5c_unfold.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertIsNot(mod, s5c_unfold)
        return mod

    def test_an_alias_import_shares_the_registry(self):
        """Read 1's BLOCKER: a second instance of s5c_unfold sees the same registry and refuses the same array."""
        d = self.unf_in(s5n_pseudo.bootstrap_replica(self.exp, 4), swap=False)
        mod = self.alias("s5c_unfold_alias_ki113")           # outside the assertion: an import error must not pass it
        with self.assertRaisesRegex(RuntimeError, "reached the completeness without"):
            mod.completeness_weights(d)

    def test_a_reloaded_instance_shares_the_registry(self):
        d = self.unf_in(s5n_pseudo.bootstrap_replica(self.exp, 4), swap=False)
        mod = self.alias("s5c_unfold_reload_ki113")
        mod.__spec__.loader.exec_module(mod)          # what importlib.reload does: re-run the module in place
        with self.assertRaisesRegex(RuntimeError, "reached the completeness without"):
            mod.completeness_weights(d)

    def test_a_malformed_state_slot_refuses_at_import(self):
        bad = types.ModuleType(s5c_unfold._STATE_NAME)
        bad.replica_truth, bad.swaps = {}, {}                 # a lookalike with no lock
        spec = importlib.util.spec_from_file_location("s5c_unfold_badstate_ki113", ND / "s5c_unfold.py")
        mod = importlib.util.module_from_spec(spec)
        with module_entry(s5c_unfold._STATE_NAME, bad):
            with self.assertRaisesRegex(RuntimeError, "is not KNOWN_ISSUES 113's state"):
                spec.loader.exec_module(mod)

    def test_an_alias_registers_and_the_canonical_module_observes_and_gc_cleans(self):
        mod = self.alias("s5c_unfold_alias2_ki113")
        rep = mod.mark_replica({"w_truth": np.ones(3) * 2.0}, {"w_truth": np.ones(3)})
        k = id(rep["w_truth"])
        self.assertTrue(s5c_unfold.is_marked_replica_truth(rep["w_truth"]))
        del rep
        gc.collect()
        self.assertNotIn(k, s5c_unfold._REPLICA_TRUTH)

    def test_a_serialized_replica_keeps_its_completeness_and_stays_a_replica(self):
        d = self.unf_in(s5n_pseudo.bootstrap_replica(self.exp, 4))
        src = np.load(self.w.inputs, allow_pickle=True)
        arrays = {k: src[k] for k in src.files}
        arrays.update({k: v for k, v in d.items() if k != "edges"})
        path = self.tmp / "replica_inputs.npz"
        np.savez(path, **arrays)
        back = s5c_unfold.load_inputs(path)
        np.testing.assert_array_equal(back[s5c_unfold.COMP_KEY], d[s5c_unfold.COMP_KEY])
        got, want = np.asarray(run_unfold(back, self.push())), np.asarray(run_unfold(d, self.push()))
        self.assertEqual((got.shape, got.dtype), (want.shape, want.dtype))     # byte identity, not value equality (read 4)
        self.assertEqual(np.ascontiguousarray(got).tobytes(), np.ascontiguousarray(want).tobytes())
        back.pop(s5c_unfold.COMP_KEY)
        with self.assertRaisesRegex(RuntimeError, "reached the completeness without"):
            run_unfold(back, self.push())

    def test_an_interrupted_entry_rolls_back(self):
        original = s5e_trace.unf_inputs
        cm = s5c_unfold.completeness_forwarding()
        with module_entry("s5e_trace", None):                 # the import inside the scope fails
            with self.assertRaises(ImportError):
                cm.__enter__()
        self.assertIs(s5e_trace.unf_inputs, original)
        self.assertEqual(s5c_unfold._K113.swaps, {})

    def test_a_fault_after_installation_restores_the_binding(self):
        """Read 3: the wrapper is installed, then publishing the slot fails; the binding goes back."""
        original, swaps, seen = s5e_trace.unf_inputs, s5c_unfold._K113.swaps, {}

        class Refuses(dict):
            def __setitem__(self, k, v):
                seen["installed"] = s5e_trace.unf_inputs is not original   # the fault lands AFTER installation
                raise RuntimeError("injected")
        s5c_unfold._K113.swaps = Refuses()
        try:
            with self.assertRaisesRegex(RuntimeError, "injected"):
                with s5c_unfold.completeness_forwarding():
                    pass
            after = s5e_trace.unf_inputs
        finally:
            s5c_unfold._K113.swaps = swaps
            s5e_trace.unf_inputs = original                    # no leak into later tests even if rollback regresses
        self.assertTrue(seen.get("installed"))
        self.assertIs(after, original)
        self.assertEqual(s5c_unfold._K113.swaps, {})

    def test_a_replaced_binding_is_not_trusted_or_clobbered(self):
        """Read 3: A is open; the binding is replaced under it (an in-place reload, an interrupted exit). B must not
        join A's stale slot (it forwards), and neither exit clobbers the replacement. Read 4: after B exits, A no longer
        forwards; that ends FAIL-CLOSED (the replica refuses), never in a silent c_b. No code but completeness_forwarding
        rebinds s5e_trace.unf_inputs (git grep, read-4 dispositions), so this needs a party that does not exist."""
        original = s5e_trace.unf_inputs
        replacement = lambda exp, feat, w_ref: original(exp, feat, w_ref)  # noqa: E731
        rep = s5n_pseudo.bootstrap_replica(self.exp, 5)
        args = (rep, self.inputs["measured"], np.ones(len(self.inputs["measured"])))
        a = s5c_unfold.completeness_forwarding()
        a.__enter__()
        try:
            s5e_trace.unf_inputs = replacement
            with s5c_unfold.completeness_forwarding():
                self.assertIn(s5c_unfold.COMP_KEY, s5e_trace.unf_inputs(*args))
            self.assertIs(s5e_trace.unf_inputs, replacement)
            with self.assertRaisesRegex(RuntimeError, "reached the completeness without"):
                s5c_unfold.completeness_weights(s5e_trace.unf_inputs(*args))     # inside A: refuses, not c_b
            a.__exit__(None, None, None)
            a = None
            self.assertIs(s5e_trace.unf_inputs, replacement)
            self.assertEqual(s5c_unfold._K113.swaps, {})
        finally:
            if a is not None:
                a.__exit__(None, None, None)
            s5e_trace.unf_inputs = original

    def test_scopes_on_two_trace_modules_restore_each_its_own(self):
        """Read 2: A enters on trace module A; sys.modules["s5e_trace"] is replaced; B enters on module B; A exits, then
        B: each module gets back its own original."""
        mod_a = s5e_trace
        mod_b = types.ModuleType("s5e_trace")
        orig_a, orig_b = mod_a.unf_inputs, (lambda exp, feat, w_ref: {"b": True})
        mod_b.unf_inputs = orig_b
        a = s5c_unfold.completeness_forwarding()
        a.__enter__()
        try:
            with module_entry("s5e_trace", mod_b):
                b = s5c_unfold.completeness_forwarding()
                b.__enter__()
                try:
                    self.assertIsNot(mod_b.unf_inputs, orig_b)
                    a.__exit__(None, None, None)
                    a = None
                    self.assertIs(mod_a.unf_inputs, orig_a)
                finally:
                    b.__exit__(None, None, None)
                self.assertIs(mod_b.unf_inputs, orig_b)
        finally:
            if a is not None:
                a.__exit__(None, None, None)
        self.assertIs(s5e_trace.unf_inputs, orig_a)
        self.assertEqual(s5c_unfold._K113.swaps, {})

    def test_permute_refuses_a_lost_key_and_keeps_the_permuted_replica_marked(self):
        d = self.unf_in(s5n_pseudo.bootstrap_replica(self.exp, 8), swap=False)
        with self.assertRaisesRegex(RuntimeError, "KNOWN_ISSUES 113"):
            s5c_unfold.permute(d, 11)
        p = s5c_unfold.permute(self.unf_in(s5n_pseudo.bootstrap_replica(self.exp, 8)), 11)
        p.pop(s5c_unfold.COMP_KEY)
        with self.assertRaisesRegex(RuntimeError, "KNOWN_ISSUES 113"):
            run_unfold(p, self.push())
        central = s5c_unfold.permute(self.unf_in(self.exp), 11)
        self.assertFalse(s5c_unfold.is_marked_replica_truth(central["w_truth"]))

    def test_out_of_order_scopes_keep_the_swap_until_the_last_exits(self):
        original = s5e_trace.unf_inputs
        rep = s5n_pseudo.bootstrap_replica(self.exp, 5)
        args = (rep, self.inputs["measured"], np.ones(len(self.inputs["measured"])))
        a = s5c_unfold.completeness_forwarding()
        a.__enter__()
        try:                                           # each scope exits exactly once, even on a failure (read 3)
            b = s5c_unfold.completeness_forwarding()
            b.__enter__()
            try:
                a.__exit__(None, None, None)
                a = None
                self.assertIn(s5c_unfold.COMP_KEY, s5e_trace.unf_inputs(*args))
            finally:
                b.__exit__(None, None, None)
        finally:
            if a is not None:
                a.__exit__(None, None, None)
        self.assertIs(s5e_trace.unf_inputs, original)
        self.assertEqual(s5c_unfold._K113.swaps, {})

    def test_overlapping_threads(self):
        """A enters, B enters, A exits, then B unfolds: B still forwards; after both, the original is back."""
        original = s5e_trace.unf_inputs
        rep = s5n_pseudo.bootstrap_replica(self.exp, 5)
        args = (rep, self.inputs["measured"], np.ones(len(self.inputs["measured"])))
        a_in, b_in, a_out, seen, errors = threading.Event(), threading.Event(), threading.Event(), {}, []

        def guarded(f):
            def run():
                try:
                    f()
                except BaseException as e:            # propagated to the test below (read 2)
                    errors.append(e)
            return run

        def thread_a():
            with s5c_unfold.completeness_forwarding():
                a_in.set()
                seen["b_in"] = b_in.wait(10)
            a_out.set()

        def thread_b():
            seen["a_in"] = a_in.wait(10)             # B enters only after A, so the order is A in, B in, A out
            with s5c_unfold.completeness_forwarding():
                b_in.set()
                seen["a_out"] = a_out.wait(10)
                seen["carries"] = s5c_unfold.COMP_KEY in s5e_trace.unf_inputs(*args)
        ts = [threading.Thread(target=guarded(f), daemon=True) for f in (thread_a, thread_b)]   # never holds the suite (read 4)
        try:
            for th in ts:
                th.start()
            for th in ts:
                th.join(20)
        finally:                                       # release every waiter and reap the workers (read 3)
            for e in (a_in, b_in, a_out):
                e.set()
            for th in ts:
                if th.ident is not None:
                    th.join(20)
        self.assertFalse(any(th.is_alive() for th in ts))
        self.assertEqual(errors, [])
        self.assertEqual({k: seen.get(k) for k in ("a_in", "b_in", "a_out")}, {"a_in": True, "b_in": True, "a_out": True})
        self.assertTrue(seen.get("carries"))
        self.assertIs(s5e_trace.unf_inputs, original)
        self.assertEqual(s5c_unfold._K113.swaps, {})

    def test_a_non_replica_never_refuses(self):
        d = self.unf_in(self.exp, swap=False)
        self.assertFalse(s5c_unfold.is_marked_replica_truth(d["w_truth"]))
        run_unfold(d, self.push())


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
        with self.side(), s5c_unfold.completeness_forwarding():
            self.assert_carries(self.captured(
                lambda f: s5p_numerics.unfold_one(rep, np.float32, 42, 1, 5, unfold_fn=f)))

    def test_toy_path_carries_without_the_swap(self):
        rep = fd_1b_toys.mc_template_streams(self.exp, 3)
        refine = lambda feat, signed, params: (np.abs(signed), np.ones(len(signed)), 0.0)  # noqa: E731
        self.assert_carries(self.captured(
            lambda f: s5n_pseudo.unfold_negweight(rep, 42, 1, 5, refine_fn=refine, unfold_fn=f)))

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
