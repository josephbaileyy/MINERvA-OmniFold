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

import ens_capture as cap  # noqa: E402
import ens_ll5d_b as w  # noqa: E402
import ensemble_common as ec  # noqa: E402
import fd_1b_mc as mc  # noqa: E402
import ll5d  # noqa: E402
import ll5d_b as b  # noqa: E402
import s1_assemble as sa  # noqa: E402
import test_ll5d as tl  # noqa: E402  (by module, so RealChain's own tests are not collected here a second time)
import test_ens_capture as tc  # noqa: E402  (by module: only its NORM fixture is used)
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


    def test_a_stat_call_at_the_data_truth_is_refused_by_the_writer_with_set_a_intact(self):
        """A2 §4: a stat call at the data truth, which the writer refuses (``ll5d_b.py:301-302``), leaves set A."""
        plan = plan_for("data", "stat", "50")
        self.assertFalse(plan["override"])
        out = self.tmp / "a2-data"
        a = self.args(truth="data", role="stat", items="50", out=out, threads=1, clip_prep=None,
                      expect_clip_prep_sha256=None)
        assert_set_a_restored(self, "before")
        with tl.pristine_s5n(), contextlib.redirect_stdout(io.StringIO()), w.a2_override(b, plan):
            with self.assertRaisesRegex(b.Refusal, "control role runs on the data"):
                b.run_unfold(a, unfold_fn=tb.fake_unfold)
        assert_set_a_restored(self, "after the data-truth refusal")
        self.assertFalse(list(out.glob(f"{b.TAG}_*.npz")))


class WrapperEntry(tl.RealChain):
    """A2 §4's "tests of the wrapper's actual entry point, with a stub unfold": ``ens_ll5d_b.run`` itself, with the
    real writer modules (the real ``ll5d_b.main``, its argparse and ``run_unfold``) in the ``mods`` dict that
    ``ens_ll5d_b.load_modules`` builds (same keys, same module-identity checks), so
    the wrapper's own plan, ``cap.call_writer``'s ExitStack (override entered before the capture), its swallowing of
    a writer exception, and the run record's ``a2`` and ``stat_replicas_after`` are exercised with the real module.

    Stubbed, as in ``test_ens_ll5d_b.py``: the code guard (``cap.guard_or_refuse``: no code reference here) and the
    ``--npz`` normalization read (``cap.normalization``: the toy npz carries no data_pot). The estimator
    (``fd_1b_mc._unfold_one64``) is ``test_ll5d_b.fake_unfold``. LIMIT: the stand-in estimator never calls
    ``s5c_unfold``, so the capture refuses just after the writer's first product write ("no unfold was captured for
    this product"), AFTER the writer's id check, the estimator call and the product file for that id. The refusal is swallowed by
    ``cap.call_writer`` and the run ends in the wrapper's STOP (rc 9) by design here; so each id runs alone. The side-file PASS path is ``test_ens_ll5d_b.py``'s (stand-in writer); the
    real estimator needs ROOT, which this host does not have.

    ``mods`` is built here, not by ``load_modules``: that function also scans the producer checkout's git state,
    checks module origins against tracked blobs and moves sys.path (tested in ``test_code_guard.py``); it refuses an
    edited or untracked tree, so it cannot run on an uncommitted test or in the mutant runner's archive copy. Without
    ``_producer_dirs`` in ``mods``, ``run`` skips ``origins_after``; nothing else in ``run`` reads those keys."""
    test_truths_r_runs_the_real_truth_weight_after_the_install = None
    test_calib_main_runs_the_real_chain = None
    test_gate_main_runs_the_real_chain = None
    test_the_vi_preflight_over_the_real_chain = None

    def setUp(self):
        super().setUp()
        import s5c_unfold
        import s5e_trace
        import s5n_pseudo
        import s5p_numerics
        # load_modules' identity checks (ens_ll5d_b.py:167-174), then its dict without the producer-origin keys
        for name, mod in (("s5n_pseudo", s5n_pseudo), ("s5p_numerics", s5p_numerics)):
            self.assertIs(mod.s5c_unfold, s5c_unfold, name)
        self.assertIs(b.s5n_pseudo, s5n_pseudo)
        self.assertIs(mc.s5n_pseudo, s5n_pseudo)
        self.assertIs(s5p_numerics.s5e_trace, s5e_trace)
        self.assertIs(s5e_trace.s5n_pseudo, s5n_pseudo)
        self.mods = {"ll5d_b": b, "ll5d": ll5d, "mc": mc, "s5c_unfold": s5c_unfold, "s5n_pseudo": s5n_pseudo,
                     "s5p_numerics": s5p_numerics, "s5e_trace": s5e_trace, "flat_index": s5e_trace.flat_index}
        self.seen_estimator, self.seen_install = [], []
        self.crash = False
        real_installed = cap.UnionCapture.installed

        def installed(capture):
            self.seen_install.append(b.STAT_REPLICAS)
            return real_installed(capture)

        def estimator(exp, threads, *rest):
            self.seen_estimator.append(b.STAT_REPLICAS)
            if self.crash:
                raise RuntimeError("estimator crashed")
            return tb.fake_unfold(exp, threads, *rest)
        self.ps_w = [mock.patch.object(cap, "guard_or_refuse", lambda refs, root: None),
                     mock.patch.object(cap, "normalization", lambda npz, mode: tc.NORM),
                     mock.patch.object(cap.UnionCapture, "installed", installed),
                     mock.patch.object(mc, "_unfold_one64", estimator)]
        for p in self.ps_w:
            p.start()

    def tearDown(self):
        for p in reversed(self.ps_w):
            p.stop()
        super().tearDown()

    def argv(self, truth, role, items, out):
        x = self.args()
        flags = [("--npz", x.npz), ("--bkg", x.bkg), ("--bank", x.bank), ("--detector-dir", x.detector_dir),
                 ("--pins", x.pins), ("--flux-constraint", x.flux_constraint), ("--flux-table", x.flux_table),
                 ("--prep", x.prep), ("--manifest", x.manifest), ("--expect-pins-sha256", x.expect_pins_sha256),
                 ("--expect-flux-table-sha256", x.expect_flux_table_sha256),
                 ("--expect-manifest-sha256", x.expect_manifest_sha256)]
        return ["unfold", *[str(v) for kv in flags for v in kv], "--truth", truth, "--role", role, "--items", items,
                "--out", str(out), "--threads", "1"]

    def run_wrapper(self, truth, items, name, role="stat"):
        out = self.tmp / name
        ref = self.argv(truth, "stat", "1", self.tmp / f"{name}-ref") if truth in TRUTHS else None
        with tl.pristine_s5n(), contextlib.redirect_stdout(io.StringIO()):
            rc = w.run(self.argv(truth, role, items, out), ref, self.mods, definition="135")
        recs = sorted((out / cap.SIDE_DIR).glob("RUN-*.json"))
        self.assertEqual(len(recs), 1, recs)
        return rc, json.loads(recs[0].read_text()), out

    def test_ids_51_and_2000_through_the_wrappers_entry_point(self):
        for item in ("51", "2000"):
            self.seen_estimator.clear()
            self.seen_install.clear()
            assert_set_a_restored(self, f"before {item}")
            rc, rec, out = self.run_wrapper("g18", item, f"w-{item}")
            # (i) the real argparse took the wrapper's argv, and the writer ran this id past its check (ll5d_b.py:255)
            # to the estimator; the only refusal is the capture's, at the product write (class doc)
            self.assertEqual(rec["refused"], f"Refused: {b.product_name('g18', 'stat', item)}: "
                                             "no unfold was captured for this product", item)
            self.assertIsNone(rec["writer_rc"], item)
            self.assertEqual(self.seen_estimator, [w.A2_IDS], item)
            # (ii) the override is in force when the capture installs (ExitStack order)
            self.assertEqual(self.seen_install, [w.A2_IDS], item)
            # (iii) the swallowed refusal still restores set A, by identity and value
            assert_set_a_restored(self, f"after the wrapper, {item}")
            # (iv) the run record
            self.assertEqual(rec["a2"], {"override": True, "ids": [int(item)], "above_50": 1}, item)
            self.assertEqual(rec["stat_replicas_after"], [50], item)
            self.assertEqual(rc, w.RC_STOP, item)
            self.assertEqual(rec["side_files"], [], item)
            # the writer's product, written before the capture's check refused: members and seeds
            self.assertEqual(sorted(p.name for p in out.glob(f"{b.TAG}_*.npz")), [b.product_name("g18", "stat", item)])
            z = np.load(out / b.product_name("g18", "stat", item), allow_pickle=False)
            self.assertEqual(set(z.files), {"xsec_flat", "meta"}, item)
            m = json.loads(str(z["meta"]))
            self.assertEqual((m["stat_seed"], m["bootstrap_seed"], m["jitter_seed"]),
                             (ll5d.STAT_SEED["g18"], int(item), mc.JITTER_OFFSET + int(item)), item)

    def test_without_a_reference_argv_ids_above_50_never_reach_the_writer(self):
        out = self.tmp / "w-noref"
        with self.assertRaisesRegex(ec.Refused, "need --stat-reference-argv"):
            w.run(self.argv("g18", "stat", "51", out), None, self.mods, definition="135")
        self.assertEqual((self.seen_install, self.seen_estimator), ([], []))
        assert_set_a_restored(self, "after the missing-reference refusal")

    def test_a_crash_inside_the_writer_is_swallowed_and_set_a_restored(self):
        self.crash = True
        rc, rec, out = self.run_wrapper("g18", "51", "w-crash")
        self.assertEqual(rc, w.RC_STOP)
        self.assertIsNone(rec["writer_rc"])
        self.assertTrue(rec["refused"].startswith("RuntimeError: estimator crashed"), rec["refused"])
        self.assertEqual(self.seen_estimator, [w.A2_IDS])
        self.assertEqual(rec["stat_replicas_after"], [50])
        assert_set_a_restored(self, "after a swallowed crash")
        self.assertFalse(list(out.glob(f"{b.TAG}_*.npz")))

    def test_id_2001_is_refused_before_the_writer(self):
        out = self.tmp / "w-2001"
        ref = self.argv("g18", "stat", "1", self.tmp / "w-2001-ref")
        with self.assertRaisesRegex(ec.Refused, "outside 1..2,000"):
            w.run(self.argv("g18", "stat", "51,2001", out), ref, self.mods, definition="135")
        self.assertEqual((self.seen_install, self.seen_estimator), ([], []))
        assert_set_a_restored(self, "after the plan's refusal")
        self.assertFalse(out.exists() and list(out.glob(f"{b.TAG}_*.npz")))

    def test_a_data_truth_stat_call_through_the_wrapper_leaves_set_a(self):
        rc, rec, out = self.run_wrapper("data", "50", "w-data")
        self.assertEqual(rec["a2"], {"override": False, "ids": [50]})
        self.assertIn("control role runs on the data", rec["refused"])
        self.assertEqual(rc, w.RC_STOP)
        self.assertEqual(self.seen_install, [SET_A_OBJECT])
        self.assertIs(self.seen_install[0], SET_A_OBJECT)
        assert_set_a_restored(self, "after the data-truth refusal")


class NoBoundFileChanged(unittest.TestCase):
    def test_the_bound_files_are_unchanged_by_the_run(self):
        self.assertEqual(bound_digests(), DIGESTS_AT_IMPORT)
        self.assertEqual(b.code_digests()["ll5d_b.py"], DIGESTS_AT_IMPORT["ll5d_b.py"])


if __name__ == "__main__":
    unittest.main()
