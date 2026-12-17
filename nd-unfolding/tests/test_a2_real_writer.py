#!/usr/bin/env python3
"""LL5D amendment A2 (LL5D-AMENDMENT-A2-STAT2000.md §4, "The override is scoped"): the ensemble wrapper's override
(``ens_ll5d_b.a2_plan`` and ``ens_ll5d_b.a2_override``) against the REAL writer, ``nd-unfolding/ll5d_b.py``.

``test_ens_ll5d_b.py`` tests the wrapper with a stand-in ``ll5d_b``. This file tests the same override with the real
module, so the real check at ``ll5d_b.run_item`` (``if b not in STAT_REPLICAS``) and the real stat path decide.
Only the estimator is a stand-in (``fake_unfold``, as in ``test_ll5d_b.py``). No bound file is edited:
``ll5d_b.py``, ``ll5d.py``, ``fd_1b_mc.py`` and ``s1_assemble.py`` are hashed before and after.

    python3 -B nd-unfolding/tests/test_a2_real_writer.py
"""
from __future__ import annotations

import argparse
import contextlib
import types
import hashlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_T = Path(__file__).resolve().parent
ND = _T.parent
sys.path.insert(1, str(ND))
sys.path.insert(1, str(_T))
sys.path.insert(1, str(ND / "ensemble"))

import ens_ll5d_b as w  # noqa: E402
import ensemble_common as ec  # noqa: E402
import fd_1b_mc as mc  # noqa: E402
import ll5d  # noqa: E402
import ll5d_b as b  # noqa: E402
import s1_assemble as sa  # noqa: E402
import test_ll5d as tl  # noqa: E402  (by module, so RealChain's own tests are not collected here a second time)
import test_ll5d_b as tb  # noqa: E402  (likewise for World)

BOUND = ("ll5d_b.py", "ll5d.py", "fd_1b_mc.py", "s1_assemble.py")
# ll5d_b.py as bound and unchanged since (LL5D-AMENDMENT-A1A1.md:42, LL5D-BINDING-3.md:11); A2 §2 forbids any change.
LL5D_B_BOUND_SHA256 = "24312ca86f9e70ed86699772d634c19d9bcacb2bb87bff5aaa8c9f7c2661f3cb"
SET_A = tuple(range(1, 51))
TRUTHS = ("g18", "ar23")


def bound_digests() -> dict:
    return {f: hashlib.sha256((ND / f).read_bytes()).hexdigest() for f in BOUND}


DIGESTS_AT_IMPORT = bound_digests()
SET_A_OBJECT = b.STAT_REPLICAS                 # the module's own object: restoration is checked by identity and value
REAL = {"run_item": b.run_item, "run_unfold": b.run_unfold, "a2_plan": w.a2_plan, "a2_override": w.a2_override,
        "stat_experiment": mc.stat_experiment}


def assert_set_a_restored(tc: unittest.TestCase, where: str = "") -> None:
    tc.assertIs(b.STAT_REPLICAS, SET_A_OBJECT, where)
    tc.assertEqual(tuple(b.STAT_REPLICAS), SET_A, where)


def assert_real(tc: unittest.TestCase) -> None:
    """The writer, its entry point and the override are the real modules' functions, unpatched at the call."""
    tc.assertIs(b.run_item, REAL["run_item"])
    tc.assertIs(b.run_unfold, REAL["run_unfold"])
    tc.assertIs(w.a2_plan, REAL["a2_plan"])
    tc.assertIs(w.a2_override, REAL["a2_override"])


def plan_for(truth: str, role: str, items: str) -> dict:
    """The wrapper's own plan for a writer argv, with the same tune's id-1 stat argv as the reference (A2 §2)."""
    def argv(its):
        return ["unfold", "--truth", truth, "--role", role, "--items", its, "--out", f"/x/{its}", "--npz", "/x/n"]
    ref = ["unfold", "--truth", truth, "--role", "stat", "--items", "1", "--out", "/x/1", "--npz", "/x/n"]
    a = argparse.Namespace(truth=truth, role=role, items=items, item_list=items.split(","))
    return w.a2_plan(a, argv(items), ref)


class RealModules(unittest.TestCase):
    def test_the_modules_are_the_checkouts_own_files(self):
        self.assertEqual(Path(b.__file__).resolve(), (ND / "ll5d_b.py").resolve())
        self.assertEqual(Path(w.__file__).resolve(), (ND / "ensemble" / "ens_ll5d_b.py").resolve())
        for name, f, mod in (("run_item", b.run_item, "ll5d_b"), ("run_unfold", b.run_unfold, "ll5d_b"),
                             ("a2_plan", w.a2_plan, "ens_ll5d_b")):
            self.assertIsInstance(f, types.FunctionType, name)
            self.assertEqual((f.__module__, Path(f.__code__.co_filename).resolve()),
                             (mod, Path(sys.modules[mod].__file__).resolve()), name)
        self.assertEqual(w.a2_override.__wrapped__.__code__.co_filename, w.__file__)
        assert_real(self)

    def test_ll5d_b_is_byte_equal_to_its_bound_sha256(self):
        self.assertEqual(DIGESTS_AT_IMPORT["ll5d_b.py"], LL5D_B_BOUND_SHA256)


class Constants(unittest.TestCase):
    def test_the_bound_chain_is_set_a_and_the_wrapper_names_it(self):
        assert_set_a_restored(self)
        self.assertEqual(tuple(mc.STAT_REPLICAS), SET_A)
        self.assertEqual(tuple(sa.STAT_REPLICAS), SET_A)
        self.assertEqual(w.LL5D_IDS, SET_A)
        self.assertEqual(w.A2_IDS, tuple(range(1, 2001)))
        self.assertEqual(w.A2_TRUTHS, TRUTHS)
        self.assertEqual(set(TRUTHS), set(ll5d.TRUTHS))
        self.assertNotIn("stat", w.XTRUE_ROLES)                 # stat gets union_xsec only: no truth operand

    def test_the_plan_applies_only_to_stat_ids_above_50_at_a_held_out_tune(self):
        for t in TRUTHS:
            self.assertTrue(plan_for(t, "stat", "51,2000")["override"])
            self.assertFalse(plan_for(t, "stat", "1,50")["override"])
            self.assertFalse(plan_for(t, "toy", "all_x")["override"])
            with self.assertRaisesRegex(ec.Refused, "outside 1..2,000"):
                plan_for(t, "stat", "51,2001")
        with self.assertRaisesRegex(ec.Refused, "declared only at"):
            plan_for("data", "stat", "51")

    def test_the_override_refuses_a_module_not_at_set_a(self):
        mod = argparse.Namespace(STAT_REPLICAS=tuple(range(1, 52)))
        with self.assertRaisesRegex(ec.Refused, "not ids 1..50 before"):
            with w.a2_override(mod, {"override": True}):
                pass
        self.assertEqual(mod.STAT_REPLICAS, tuple(range(1, 52)))


class ItemLevel(tb.World):
    """The real ``ll5d_b.run_item`` with the stand-in estimator, inside and outside the wrapper's override."""

    def item_run(self, role, item, truth="g18", **kw):
        """As ``test_ll5d_b.Unfold.item_run``: the real run_item, only the estimator stood in."""
        with mock.patch.object(mc, "_unfold_s1", tb.fake_unfold), mock.patch.object(mc, "_unfold", tb.fake_unfold), \
                mock.patch.object(mc, "_unfold_one64", tb.fake_unfold), \
                mock.patch.object(mc, "_unfold_one32", tb.fake_unfold):
            return b.run_item(self.ns(truth=truth, **kw), self.world(), role, item)

    def stat(self, item, truth, plan):
        assert_real(self)
        with w.a2_override(b, plan):
            return self.item_run("stat", item, truth=truth)

    def test_ids_51_and_2000_reach_the_estimator_at_both_tunes(self):
        for t in TRUTHS:
            for item in ("51", "2000"):
                seen, real = [], mc.stat_experiment
                with mock.patch.object(mc, "stat_experiment",
                                       lambda i, k, r, seed, b_: seen.append((seed, b_)) or real(i, k, r, seed, b_)):
                    arrays, meta = self.stat(item, t, plan_for(t, "stat", item))
                self.assertEqual(seen, [(ll5d.STAT_SEED[t], int(item))], (t, item))
                self.assertEqual(set(arrays), {"xsec_flat"}, (t, item))          # no xtrue_flat: no truth operand
                self.assertTrue(np.all(np.isfinite(arrays["xsec_flat"])))
                self.assertEqual((meta["stat_seed"], meta["bootstrap_seed"], meta["jitter_seed"]),
                                 (ll5d.STAT_SEED[t], int(item), mc.JITTER_OFFSET + int(item)), (t, item))
                assert_set_a_restored(self, f"{t} {item} after success")

    def test_id_2001_is_refused_by_the_writer_even_inside_the_override(self):
        for t in TRUTHS:
            with self.assertRaisesRegex(b.Refusal, "set A"):
                self.stat("2001", t, {"override": True})
            assert_set_a_restored(self, f"{t} after a refusal")

    def test_without_the_override_the_writer_keeps_set_a(self):
        for t in TRUTHS:
            for item in ("51", "2000"):
                with self.assertRaisesRegex(b.Refusal, "set A"):
                    self.item_run("stat", item, truth=t)
            arrays, meta = self.item_run("stat", "50", truth=t)
            self.assertEqual(meta["bootstrap_seed"], 50)

    def test_a_crash_inside_the_writer_restores_set_a(self):
        def boom(*a, **k):
            raise RuntimeError("estimator crashed")
        with mock.patch.object(mc, "stat_experiment", boom):
            with self.assertRaisesRegex(RuntimeError, "crashed"):
                self.stat("51", "g18", plan_for("g18", "stat", "51"))
        assert_set_a_restored(self, "after a crash")

    def test_a_non_stat_role_runs_with_set_a_untouched(self):
        seen = []
        real = b.run_item

        def spy(*a, **k):
            seen.append(tuple(b.STAT_REPLICAS))
            return real(*a, **k)
        with mock.patch.object(b, "run_item", spy):
            with w.a2_override(b, plan_for("g18", "toy", "all_x")):
                self.item_run("central", "T")
        self.assertEqual(seen, [SET_A])

    def test_the_toy_and_central_paths_are_the_same_inside_and_outside(self):
        """Anything the override could change in another path: none, since the plan is off for every non-stat role."""
        for role, item in (("central", "T"), ("toy", f"all_{tb.G[2]}")):
            a1, m1 = self.item_run(role, item)
            with w.a2_override(b, plan_for("g18", role, item)):
                a2, m2 = self.item_run(role, item)
            tb.same(self, a1, a2, f"{role}.arrays")
            tb.same(self, m1, m2, f"{role}.meta")


class EntryPoint(tl.RealChain):
    """``ll5d_b.run_unfold``, the entry point ``main`` calls, over A1a's real-file world (as ``test_ll5d_b.RealUnfold``):
    ids 51 and 2,000 at both tunes inside the override, with ``items``, ``remade`` and ``products_digest`` (LL5D's
    roster, its rebuild and its digest) made to fail if called. The products are read back."""
    test_truths_r_runs_the_real_truth_weight_after_the_install = None
    test_calib_main_runs_the_real_chain = None
    test_gate_main_runs_the_real_chain = None
    test_the_vi_preflight_over_the_real_chain = None

    def test_run_unfold_makes_ids_51_and_2000_and_touches_no_roster(self):
        def never(name):
            def f(*a, **k):
                raise AssertionError(f"the unfold entry point called ll5d_b.{name}")
            return f
        for t in TRUTHS:
            out = self.tmp / f"a2-{t}"
            a = self.args(truth=t, role="stat", items="51,2000", out=out, threads=1, clip_prep=None,
                          expect_clip_prep_sha256=None)
            assert_real(self)
            with mock.patch.multiple(b, items=never("items"), remade=never("remade"),
                                     products_digest=never("products_digest")), \
                    tl.pristine_s5n(), contextlib.redirect_stdout(io.StringIO()), \
                    w.a2_override(b, plan_for(t, "stat", "51,2000")):
                self.assertEqual(b.run_unfold(a, unfold_fn=tb.fake_unfold), 0, t)
            assert_set_a_restored(self, f"{t} after run_unfold")
            made = sorted(p.name for p in out.glob(f"{b.TAG}_*.npz"))
            self.assertEqual(made, sorted(b.product_name(t, "stat", i) for i in ("51", "2000")), t)
            for i in (51, 2000):
                z = np.load(out / b.product_name(t, "stat", str(i)), allow_pickle=False)
                self.assertEqual(set(z.files), {"xsec_flat", "meta"})          # the written product: no xtrue_flat
                m = json.loads(str(z["meta"]))
                self.assertEqual((m["truth"], m["role"], m["item"]), (t, "stat", str(i)))
                self.assertEqual((m["stat_seed"], m["bootstrap_seed"], m["jitter_seed"]),
                                 (ll5d.STAT_SEED[t], i, mc.JITTER_OFFSET + i))
            mods = argparse.Namespace(STAT_SEED=ll5d.STAT_SEED)
            chk = w.stat_meta_checks(out, argparse.Namespace(truth=t, item_list=["51", "2000"]), mods, mc.JITTER_OFFSET)
            self.assertTrue(chk["pass"], chk)

    def test_run_unfold_refuses_51_without_the_override(self):
        out = self.tmp / "a2-none"
        a = self.args(truth="g18", role="stat", items="51", out=out, threads=1, clip_prep=None,
                      expect_clip_prep_sha256=None)
        with tl.pristine_s5n(), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(b.Refusal, "set A"):
                b.run_unfold(a, unfold_fn=tb.fake_unfold)
        self.assertFalse(list(out.glob(f"{b.TAG}_*.npz")))


class NoBoundFileChanged(unittest.TestCase):
    def test_the_bound_files_are_unchanged_by_the_run(self):
        self.assertEqual(bound_digests(), DIGESTS_AT_IMPORT)
        self.assertEqual(b.code_digests()["ll5d_b.py"], DIGESTS_AT_IMPORT["ll5d_b.py"])


if __name__ == "__main__":
    unittest.main()
