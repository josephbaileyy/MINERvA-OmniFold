#!/usr/bin/env python3
"""Tests of ens_s5p_nullexp and ens_pvl_unfold with stand-in writers shaped like the real call paths.
Run: python3 -B test_ens_s5p_nullexp_pvl.py"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import tempfile
import types
import unittest
from unittest import mock
from pathlib import Path

import numpy as np

_T = Path(__file__).resolve().parent
sys.path.insert(0, str(_T))
sys.path.insert(0, str(_T.parent / "ensemble"))
import ens_capture as cap  # noqa: E402
import ens_pvl_unfold as wp  # noqa: E402
import ens_s5p_nullexp as wn  # noqa: E402
import ensemble_common as ec  # noqa: E402
import test_ens_capture as tc  # noqa: E402


# The binding (code guard, C-SAMECODE) is tested in test_code_guard.py and test_ens_capture_refree.py. These capture
# tests run the reproduction mode with no --code-reference, which the guard refuses since the delta read's BLOCKER 4
# (the director's ruling, 2026-12-09): it is stubbed here only, for this module's capture tests.
_UNBOUND = mock.patch.object(cap, "guard_or_refuse", lambda refs, root: None)
# The wrappers read the --npz's normalization before the writer; these suites' --npz paths are argv strings, not
# files. The read itself, and its binding, are tested in test_ens_capture and test_ens_capture_refree.
_NO_NPZ = mock.patch.object(cap, "normalization", lambda npz, mode: tc.NORM)


def setUpModule():
    _UNBOUND.start()
    _NO_NPZ.start()


def tearDownModule():
    _UNBOUND.stop()
    _NO_NPZ.stop()


# ---------------------------------------------------------------------------------------------- s5p_nullexp


def nullexp_mods(displace_true_xsec=False):
    s5c, s5n = tc.stand_ins()
    s5n.truth_weight = lambda name, inp, amp, rr: np.ones(inp["MCgen"].shape[0])
    inputs = tc.make_inputs(n=8_000)

    def main(argv):
        p = argparse.ArgumentParser()
        for k in ("--out", "--tag", "--pseudo-seeds", "--hypothesis"):
            p.add_argument(k)
        p.add_argument("--expectation", action="store_true")
        p.add_argument("--no-nuisance", action="store_true")
        a, _ = p.parse_known_args(argv)
        s5n.truth_weight = lambda name, inp, amp, rr: np.ones(inp["MCgen"].shape[0])   # s5p_truths.install's kind
        if displace_true_xsec:                                                         # a writer that would
            s5n.true_xsec = lambda inputs_, is_b, r: np.zeros(tc.make_inputs(10)["denom"].shape)  # bypass the hook
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        first, last = (int(v) for v in a.pseudo_seeds.split(":"))
        st = 0
        for seed in range(first, last + 1):
            t = out / f"{a.tag}_s{seed}.npz"
            if t.exists():
                continue
            r = np.random.default_rng(seed).uniform(0.9, 1.1, inputs["MCgen"].shape[0])
            x_true = s5n.true_xsec(inputs, np.ones(r.size, bool), r)                     # via build_pseudo
            xs, _ = s5c.unfold(inputs, "deterministic", 42, 1, 5)                        # via unfold_one
            st |= s5n.write_product(t, {"xsec_flat": np.asarray(xs).ravel(), "xtrue_flat": np.asarray(x_true).ravel()},
                                    {"schema": "s5p-null-experiment/1", "alternative": None, "input_npz_sha256": tc.NPZ_SHA,
                                     "hypothesis": {"path": a.hypothesis, "sha256": "ab"}})
        return st
    return {"writer": types.SimpleNamespace(main=main), "s5n_pseudo": s5n, "s5c_unfold": s5c,
            "flat_index": tc.flat_index}


def nargv(out, *extra):
    return ["--npz", "/x.npz", "--bank", "/b", "--hypothesis", "docs/orchestration/state/s5p/ratios/nullsJ/h.json",
            "--tag", "cal_sJ", "--pseudo-seeds", "100:102", "--out", str(out), *extra]


class NullExp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_pass_and_flags_recorded(self):
        out = self.root / "cal"
        self.assertEqual(wn.run(nargv(out, "--expectation", "--no-nuisance"), nullexp_mods(), definition="135"), 0)
        sides = sorted(p.name for p in (out / cap.SIDE_DIR).glob("*.union.npz"))
        self.assertEqual(sides, [f"cal_sJ_s{s}.union.npz" for s in (100, 101, 102)])
        rec = json.loads(next((out / cap.SIDE_DIR).glob("RUN-*.json")).read_text())
        self.assertEqual(rec["development_flags"], ["--expectation", "--no-nuisance"])
        self.assertEqual(rec["hostname"], socket.gethostname())       # C-REPEAT's node (null off Slurm)
        self.assertIn("node", rec)
        _, side = ec.read_npz_hashed(out / cap.SIDE_DIR / "cal_sJ_s100.union.npz")
        self.assertIn("union_xtrue", side)

    def test_nullexp_origins_after_gets_the_explicit_producer_root(self):
        """The pilot-c re-smoke (2026-12-10): run() hands origins_after the wrapper's recorded ``_producer_root``,
        never a root derived from the directories."""
        mods = nullexp_mods()
        root = self.root / "the-explicit-producer-root"
        mods["_producer_dirs"] = [self.root / "pv" / "nested", self.root / "pv"]
        mods["_producer_root"] = root
        seen = {}

        def fake(dirs, pinned=None, **kw):
            seen.update(kw, dirs=list(dirs))
            return {"pass": True}
        with mock.patch.object(cap, "origins_after", fake):
            wn.run(nargv(self.root / "n"), mods, definition="135")
        self.assertEqual(seen.get("dirs"), mods["_producer_dirs"])
        self.assertEqual(seen.get("root"), root)

    def test_lazy_import_from_outside_the_producer_stops(self):
        """module_origins_after: a module the writer imports lazily from outside --producer-repo STOPs the run."""
        import types
        prod = self.root / "producer"
        prod.mkdir()
        (prod / "lrlazy_probe.py").write_text("X = 1\n")
        mods = nullexp_mods()
        mods["_producer_dirs"] = [prod]
        mods["_producer_root"] = prod
        real_main = mods["writer"].main

        def main(argv):
            stray = types.ModuleType("lrlazy_probe")
            stray.__file__ = str(self.root / "elsewhere" / "lrlazy_probe.py")
            sys.modules["lrlazy_probe"] = stray                  # imported lazily from another checkout
            return real_main(argv)
        mods["writer"].main = main
        try:
            self.assertEqual(wn.run(nargv(self.root / "lazy"), mods, definition="135"), wn.RC_STOP)
        finally:
            sys.modules.pop("lrlazy_probe", None)
        rec = json.loads(next((self.root / "lazy" / cap.SIDE_DIR).glob("RUN-*.json")).read_text())
        self.assertFalse(rec["module_origins_after"]["pass"])
        self.assertTrue(rec["complete"]["pass"])                 # the products themselves are complete

    def test_writer_displacing_the_truth_hook_stops(self):
        out = self.root / "cal"
        self.assertEqual(wn.run(nargv(out), nullexp_mods(displace_true_xsec=True), definition="135"), wn.RC_STOP)
        self.assertTrue(cap.stop_path(out / "cal_sJ_s100.npz").exists())

    def test_nonempty_out_refused(self):
        out = self.root / "cal"
        out.mkdir()
        (out / "cal_sJ_s100.npz").write_bytes(b"old")
        with self.assertRaises(ec.Refused):
            wn.run(nargv(out), nullexp_mods(), definition="135")

    def test_rerun_check_moved_hypothesis(self):
        saved, remade = self.root / "saved", self.root / "remade"
        self.assertEqual(wn.run(nargv(saved), nullexp_mods(), definition="135"), 0)
        moved = nargv(remade)
        moved[moved.index("--hypothesis") + 1] = "/global/cfs/restore/h.json"
        self.assertEqual(wn.run(moved, nullexp_mods(), definition="135"), 0)
        man = self.root / "m.tsv"
        man.write_text("".join(f"{p.name}\t{ec.sha256_file(p)}\n" for p in sorted(saved.glob("*.npz"))))
        res = wn.rerun_check_dir(remade, saved, man)
        self.assertTrue(res["pass"])
        self.assertEqual(res["n_checked"], 3)
        self.assertEqual(res["member_set"], {"missing": [], "extra": []})

    def test_rerun_check_needs_exactly_the_manifests_products(self):
        """A3 §6: the remade directory holds exactly the manifest's products. One missing, one extra, or both,
        fails, even though every product that IS in both passes."""
        saved, remade = self.root / "saved", self.root / "remade"
        self.assertEqual(wn.run(nargv(saved), nullexp_mods(), definition="135"), 0)
        self.assertEqual(wn.run(nargv(remade), nullexp_mods(), definition="135"), 0)
        rows = [f"{p.name}\t{ec.sha256_file(p)}\n" for p in sorted(saved.glob("*.npz"))]
        names = [r.split("\t")[0] for r in rows]
        man = self.root / "m.tsv"
        man.write_text("".join(rows[:2]))                                     # the remade dir holds one more
        res = wn.rerun_check_dir(remade, saved, man)
        self.assertEqual((res["pass"], res["n_checked"], res["member_set"]),
                         (False, 2, {"missing": [], "extra": [names[2]]}))
        man.write_text("".join(rows))
        (remade / names[0]).unlink()                                          # one missing
        res = wn.rerun_check_dir(remade, saved, man)
        self.assertEqual((res["pass"], res["member_set"]), (False, {"missing": [names[0]], "extra": []}))
        (remade / "cal_sJ_s999.npz").write_bytes(b"x")                        # and one extra
        res = wn.rerun_check_dir(remade, saved, man)
        self.assertEqual((res["pass"], res["member_set"]),
                         (False, {"missing": [names[0]], "extra": ["cal_sJ_s999.npz"]}))

    def test_flags_parsed_with_equals(self):
        a = wn.parse_writer_argv(nargv(self.root / "o", "--mc-fraction=quarter"))
        self.assertEqual(a.flags, ["--mc-fraction"])


# ------------------------------------------------------------------------------------------------ pvl_unfold


def pvl_mods(two_loops=False):
    s5c, s5n = tc.stand_ins()          # s5c is not used by pvl_unfold's own unfold; s5n gives write_product
    inputs = tc.make_inputs(n=8_000)
    onc = types.SimpleNamespace(omnifold_loop=lambda gen, w: (None, np.random.default_rng(5).uniform(0.8, 1.2, gen.shape[0])))
    w = types.SimpleNamespace(onc=onc)

    def unfold(d, cols, seed, threads, iters):          # pvl_unfold.unfold's shape
        m = d["pass_truth"]
        _, push = w.onc.omnifold_loop(d["MCgen"][m], d["w_truth"][m])
        if two_loops:
            w.onc.omnifold_loop(d["MCgen"][m], d["w_truth"][m])
        unf, _ = np.histogramdd(d["MCgen"][m], bins=d["edges"], weights=push * d["w_truth"][m])
        return unf / d["denom"], [{}]
    w.unfold = unfold

    def closure_inputs(inputs_, r):                     # pvl_lib.closure_inputs's shape and numerator
        m = inputs_["pass_truth"]
        unf, _ = np.histogramdd(inputs_["MCgen"][m], bins=inputs_["edges"], weights=inputs_["w_truth"][m] * r[m])
        return dict(inputs_), unf / inputs_["denom"]
    L = types.SimpleNamespace(closure_inputs=closure_inputs)

    def main(argv):
        p = argparse.ArgumentParser()
        p.add_argument("--out")
        p.add_argument("--ratio")
        p.add_argument("--closure", action="store_true")
        a, _ = p.parse_known_args(argv)
        r = np.random.default_rng(9).uniform(0.9, 1.1, inputs["MCgen"].shape[0])
        x_true = None
        if a.closure:
            _, x_true = L.closure_inputs(inputs, r)
        xs, _ = w.unfold(dict(inputs, w_truth=inputs["w_truth"] * r), None, 42, 1, 5)
        arrays = {"xsec_flat": np.asarray(xs).ravel(), "shape": np.array(xs.shape)}
        if x_true is not None:
            arrays["xtrue_flat"] = np.asarray(x_true).ravel()
        return s5n.write_product(Path(a.out), arrays, {"schema": "pvl-unfold/1", "ratio_file": a.ratio, "input_npz_sha256": tc.NPZ_SHA,
                                                       "ratio_sha256": "cd"})
    w.main = main
    return {"writer": w, "pvl_lib": L, "s5n_pseudo": s5n, "s5c_unfold": s5c, "flat_index": tc.flat_index}


def pargv(out, *extra):
    return ["--rung", "L-5D", "--arm", "e", "--features", "all", "--ratio", "ratios/nuwro.json", "--out", str(out), *extra]


class Pvl(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_pvl_origins_after_gets_the_explicit_producer_root(self):
        """The pilot-c re-smoke (2026-12-10): run() hands origins_after the wrapper's recorded ``_producer_root``,
        never a root derived from the directories."""
        mods = pvl_mods()
        root = self.root / "the-explicit-producer-root"
        mods["_producer_dirs"] = [self.root / "pv" / "nested", self.root / "pv"]
        mods["_producer_root"] = root
        seen = {}

        def fake(dirs, pinned=None, **kw):
            seen.update(kw, dirs=list(dirs))
            return {"pass": True}
        with mock.patch.object(cap, "origins_after", fake):
            wp.run(pargv(self.root / "p" / "x.npz", "--closure"), mods, definition="135")
        self.assertEqual(seen.get("dirs"), mods["_producer_dirs"])
        self.assertEqual(seen.get("root"), root)

    def test_closure_has_union_xtrue(self):
        out = self.root / "products" / "L-5D-PV_e_closure_nuwro.npz"
        self.assertEqual(wp.run(pargv(out, "--closure"), pvl_mods(), definition="135"), 0)
        _, side = ec.read_npz_hashed(cap.side_path(out))
        self.assertIn("union_xtrue", side)

    def test_data_unfold_no_union_xtrue(self):
        out = self.root / "products" / "L-5D-PV_e_nuwro.npz"
        self.assertEqual(wp.run(pargv(out), pvl_mods(), definition="135"), 0)
        _, side = ec.read_npz_hashed(cap.side_path(out))
        self.assertNotIn("union_xtrue", side)

    def test_hooks_restored(self):
        mods = pvl_mods()
        before = (mods["writer"].unfold, mods["pvl_lib"].closure_inputs, mods["s5n_pseudo"].write_product,
                  mods["writer"].onc.omnifold_loop)
        wp.run(pargv(self.root / "p" / "x.npz", "--closure"), mods, definition="135")
        self.assertEqual((mods["writer"].unfold, mods["pvl_lib"].closure_inputs, mods["s5n_pseudo"].write_product,
                          mods["writer"].onc.omnifold_loop), before)

    def test_two_loops_in_one_unfold_stop(self):
        out = self.root / "p" / "x.npz"
        self.assertEqual(wp.run(pargv(out), pvl_mods(two_loops=True), definition="135"), wp.RC_STOP)

    def test_writer_argparse_exit_recorded(self):
        mods = pvl_mods()

        def bad_main(argv_):
            argparse.ArgumentParser().parse_args(["--no-such-flag"])     # SystemExit(2), as a real writer's ap.error
        mods["writer"].main = bad_main
        out = self.root / "p" / "x.npz"
        self.assertEqual(wp.run(pargv(out), mods, definition="135"), wp.RC_STOP)
        rec = json.loads(next((out.parent / cap.SIDE_DIR).glob("RUN-*.json")).read_text())
        self.assertEqual(rec["refused"], "SystemExit(2)")
        self.assertEqual(rec["hostname"], socket.gethostname())       # C-REPEAT's node, on a STOPped attempt too
        self.assertIn("node", rec)

    def test_rerun_check_moved_ratio(self):
        a_out, b_out = self.root / "saved" / "x.npz", self.root / "remade" / "x.npz"
        self.assertEqual(wp.run(pargv(a_out), pvl_mods(), definition="135"), 0)
        moved = pargv(b_out)
        moved[moved.index("--ratio") + 1] = "/restore/ratios/nuwro.json"
        self.assertEqual(wp.run(moved, pvl_mods(), definition="135"), 0)
        man = self.root / "m.tsv"
        man.write_text(f"x.npz\t{ec.sha256_file(a_out)}\n")
        self.assertTrue(wp.rerun_check_dir(b_out.parent, a_out.parent, man)["pass"])
        (b_out.parent / "y.npz").write_bytes(b"x")                           # an extra product: fails
        res = wp.rerun_check_dir(b_out.parent, a_out.parent, man)
        self.assertEqual((res["pass"], res["member_set"]), (False, {"missing": [], "extra": ["y.npz"]}))
        (b_out.parent / "y.npz").unlink()
        (b_out.parent / "d.npz").mkdir()                                     # not a regular file: refused
        with self.assertRaises(ec.Refused):
            wp.rerun_check_dir(b_out.parent, a_out.parent, man)
        (b_out.parent / "d.npz").rmdir()
        man.write_text(f"x.npz\t{ec.sha256_file(a_out)}\nz.npz\t{'0' * 64}\n")   # a missing one: fails
        res = wp.rerun_check_dir(b_out.parent, a_out.parent, man)
        self.assertEqual((res["pass"], res["member_set"]), (False, {"missing": ["z.npz"], "extra": []}))

    def test_existing_out_refused(self):
        out = self.root / "p" / "x.npz"
        out.parent.mkdir()
        out.write_bytes(b"old")
        with self.assertRaises(ec.Refused):
            wp.run(pargv(out), pvl_mods(), definition="135")


if __name__ == "__main__":
    unittest.main(verbosity=2)
