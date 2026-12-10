#!/usr/bin/env python3
"""Tests of ens_ll5d_b with a stand-in ll5d_b (same argv, same module-level STAT_REPLICAS check at call time, same
skip-existing and atime-rc behaviour) over ens_capture's stand-in s5c/s5n. Run: python3 -B test_ens_ll5d_b.py"""
from __future__ import annotations

import argparse
import ast
import json
import os
import socket
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_T = Path(__file__).resolve().parent
sys.path.insert(0, str(_T))
sys.path.insert(0, str(_T.parent / "ensemble"))
import ens_capture as cap  # noqa: E402
import ens_ll5d_b as w  # noqa: E402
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

REPO = Path(os.environ.get("LR_REPO") or subprocess.run(
    ["git", "-C", str(_T), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())


def ll5d_stat_seed(path):
    """ll5d.STAT_SEED as the module assigns it, read by AST from the checkout's ll5d.py. It is not imported, because
    ll5d pulls in the FD stack, and not restated, because LL5D's seed range is LL5D's alone (test_ll5d Seeds)."""
    for node in ast.parse(Path(path).read_text()).body:
        if isinstance(node, ast.Assign) and [getattr(t, "id", None) for t in node.targets] == ["STAT_SEED"]:
            return ast.literal_eval(node.value)
    raise AssertionError(f"{path} assigns no STAT_SEED")


STAT_SEED = ll5d_stat_seed(REPO / "nd-unfolding" / "ll5d.py")
JITTER_OFFSET = 100
ATIME_RC = 8


FLUX_TABLE_SHA, PINS_SHA = "f1" * 32, "e2" * 32
TOY_UNIVERSES = ("Flux_7", "GEANT_Pion_1")


def make_mods(atime=False, bad_jitter=False):
    s5c, s5n = tc.stand_ins()
    inputs = tc.make_inputs(n=8_000)
    seen = []
    ll5d = types.SimpleNamespace(STAT_SEED=STAT_SEED, ATIME_RC=ATIME_RC)
    mc = types.SimpleNamespace(JITTER_OFFSET=JITTER_OFFSET)
    mod = types.SimpleNamespace(STAT_REPLICAS=tuple(range(1, 51)))

    def main(argv):
        p = argparse.ArgumentParser()
        p.add_argument("cmd")
        for k in ("--truth", "--role", "--items", "--out"):
            p.add_argument(k, required=True)
        p.add_argument("--threads", default="1")
        p.add_argument("--npz", default=None)
        a = p.parse_args(argv)
        seen.append(tuple(mod.STAT_REPLICAS))
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        for it in a.items.split(","):
            name = f"ll5d_{a.truth}_{a.role}_{it}.npz"
            if (out / name).exists():
                continue                                   # ll5d_b.py:310-311
            extra = {"truth": a.truth, "role": a.role, "item": it, "code_sha256": {"ll5d_b.py": "x"},
                     "flux_table_sha256": FLUX_TABLE_SHA, "pins_sha256": PINS_SHA}   # ll5d_b.py:317
            if a.role == "toy":                            # the draw's universes (ll5d_b.py:271): one Flux universe
                extra["universes"] = list(TOY_UNIVERSES)
            if a.role == "stat":
                b = int(it)
                if b not in mod.STAT_REPLICAS:             # ll5d_b.py:255, read at call time
                    raise RuntimeError(f"stat replica {b} is not one of set A's")
                extra.update(stat_seed=STAT_SEED[a.truth], bootstrap_seed=b,
                             jitter_seed=JITTER_OFFSET + b + (1 if bad_jitter else 0))
            tc.writer(s5c, s5n, out, name, inputs, truth=a.role in w.XTRUE_ROLES, meta_extra=extra)
        return ATIME_RC if atime else 0
    mod.main = main
    return {"ll5d_b": mod, "ll5d": ll5d, "mc": mc, "s5c_unfold": s5c, "s5n_pseudo": s5n,
            "flat_index": tc.flat_index}, seen


def argv(out, truth="g18", role="toy", items="all_3620000,minus2_3620000", extra=()):
    return ["unfold", "--npz", "/x/of_inputs_5d.npz", "--truth", truth, "--role", role, "--items", items,
            "--out", str(out), "--threads", "32", *extra]


class Wrapper(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def record(self, out):
        recs = list((out / cap.SIDE_DIR).glob("RUN-*.json"))
        self.assertEqual(len(recs), 1)
        return json.loads(recs[0].read_text())

    def test_origins_after_gets_the_explicit_producer_root(self):
        """The pilot-c re-smoke (2026-12-10): run() hands origins_after the wrapper's recorded ``_producer_root``,
        never a root derived from the directories."""
        mods, _ = make_mods()
        root = self.root / "the-explicit-producer-root"
        mods["_producer_dirs"] = [self.root / "pv" / "nested", self.root / "pv"]
        mods["_producer_root"] = root
        seen = {}

        def fake(dirs, pinned=None, **kw):
            seen.update(kw, dirs=list(dirs))
            return {"pass": True}
        with mock.patch.object(cap, "origins_after", fake):
            w.run(argv(self.root / "u"), None, mods, definition="135")
        self.assertEqual(seen.get("dirs"), mods["_producer_dirs"])
        self.assertEqual(seen.get("root"), root)

    def test_toys_pass(self):
        mods, seen = make_mods()
        out = self.root / "u"
        with mock.patch.dict(os.environ, {"SLURMD_NODENAME": "nid001234"}):
            self.assertEqual(w.run(argv(out), None, mods, definition="135"), 0)
        rec = self.record(out)
        self.assertEqual((rec["node"], rec["hostname"]), ("nid001234", socket.gethostname()))   # C-REPEAT's node
        self.assertTrue(rec["complete"]["pass"])
        self.assertEqual(len(rec["side_files"]), 2)
        self.assertEqual(seen, [tuple(range(1, 51))])     # no override for a non-stat role
        # LR's settlement (2026-12-09): a toy's side records the flux its extraction used, from the product's meta
        for entry in rec["side_files"]:
            _, side = cap.ec.read_npz_hashed(out / cap.SIDE_DIR / entry["side"])
            ex = json.loads(str(side["meta"]))["normalization"]["extraction"]
            self.assertEqual(ex, {"source": "product-meta", "universes": list(TOY_UNIVERSES), "flux_universe": "Flux_7",
                                  "flux_table_sha256": FLUX_TABLE_SHA, "pins_sha256": PINS_SHA})

    def test_stat_le_50_no_override(self):
        mods, seen = make_mods()
        out = self.root / "u"
        self.assertEqual(w.run(argv(out, role="stat", items="1,2,50"), None, mods, definition="135"), 0)
        self.assertEqual(seen, [tuple(range(1, 51))])
        rec = self.record(out)
        self.assertTrue(rec["stat_meta"]["pass"])
        _, side = ec.read_npz_hashed(cap.side_path(out / "ll5d_g18_stat_1.npz"))
        self.assertNotIn("union_xtrue", side)

    def test_a2_ids_above_50(self):
        mods, seen = make_mods()
        out = self.root / "u"
        ref = argv(self.root / "ref", role="stat", items="1")
        self.assertEqual(w.run(argv(out, role="stat", items="51,2000"), ref, mods, definition="135"), 0)
        self.assertEqual(seen, [tuple(range(1, 2001))])
        self.assertEqual(mods["ll5d_b"].STAT_REPLICAS, tuple(range(1, 51)))   # restored
        self.assertTrue(self.record(out)["a2"]["override"])

    def test_a2_restored_after_crash(self):
        mods, _ = make_mods()
        ref = argv(self.root / "ref", role="stat", items="1")

        def boom(argv_):
            raise ec.Refused("crash inside the writer")
        mods["ll5d_b"].main = boom
        self.assertEqual(w.run(argv(self.root / "u", role="stat", items="51"), ref, mods, definition="135"), w.RC_STOP)
        self.assertEqual(mods["ll5d_b"].STAT_REPLICAS, tuple(range(1, 51)))

    # ------------------------------------------------------------------------------------- refusals

    def test_above_50_needs_reference(self):
        mods, seen = make_mods()
        with self.assertRaises(ec.Refused):
            w.run(argv(self.root / "u", role="stat", items="51"), None, mods, definition="135")
        self.assertEqual(seen, [])                         # the writer never ran

    def test_reference_differs_beyond_items_out(self):
        mods, seen = make_mods()
        ref = argv(self.root / "ref", role="stat", items="1")
        ref[ref.index("--threads") + 1] = "16"
        with self.assertRaises(ec.Refused):
            w.run(argv(self.root / "u", role="stat", items="51"), ref, mods, definition="135")
        self.assertEqual(seen, [])

    def test_reference_not_id1(self):
        mods, _ = make_mods()
        ref = argv(self.root / "ref", role="stat", items="2")
        with self.assertRaises(ec.Refused):
            w.run(argv(self.root / "u", role="stat", items="51"), ref, mods, definition="135")

    def test_above_50_at_data_refused(self):
        mods, _ = make_mods()
        ref = argv(self.root / "ref", truth="data", role="stat", items="1")
        with self.assertRaises(ec.Refused):
            w.run(argv(self.root / "u", truth="data", role="stat", items="51"), ref, mods, definition="135")

    def test_above_2000_refused(self):
        mods, _ = make_mods()
        ref = argv(self.root / "ref", role="stat", items="1")
        with self.assertRaises(ec.Refused):
            w.run(argv(self.root / "u", role="stat", items="51,2001"), ref, mods, definition="135")

    def test_nonempty_out_refused(self):
        mods, seen = make_mods()
        out = self.root / "u"
        out.mkdir()
        (out / "ll5d_g18_toy_all_3620000.npz").write_bytes(b"old")
        with self.assertRaises(ec.Refused):
            w.run(argv(out), None, mods, definition="135")
        self.assertEqual(seen, [])

    def test_atime_rc_with_good_products(self):
        mods, _ = make_mods(atime=True)
        out = self.root / "u"
        self.assertEqual(w.run(argv(out), None, mods, definition="135"), ATIME_RC)
        rec = self.record(out)
        self.assertTrue(rec["atime_moved"])
        self.assertTrue(rec["complete"]["pass"])

    def test_bad_jitter_seed_stops(self):
        mods, _ = make_mods(bad_jitter=True)
        self.assertEqual(w.run(argv(self.root / "u", role="stat", items="1,2"), None, mods, definition="135"), w.RC_STOP)

    def test_writer_own_refusal_stops(self):
        mods, _ = make_mods()

        def refusal(argv_):
            raise RuntimeError("ll5d_b.Refusal: r_T > 0 fails")       # ll5d_b.Refusal is a RuntimeError
        mods["ll5d_b"].main = refusal
        out = self.root / "u"
        self.assertEqual(w.run(argv(out), None, mods, definition="135"), w.RC_STOP)
        self.assertIn("RuntimeError", self.record(out)["refused"])

    def test_strip_values_forms(self):
        self.assertEqual(w.strip_values(["a", "--items", "1", "--out=x", "b"]), ["a", "b"])


class RerunA3(unittest.TestCase):
    """ll5d_b's rerun-check turns on A3 rev 4.1 §6's two comparator rules (tier3-design, 2026-12-08)."""
    OLD, NEW = tc.Rerun.OLD, tc.Rerun.NEW

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.inputs = tc.make_inputs()
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def product(self, sub, meta_extra):
        s5c, s5n = tc.stand_ins(1.0)
        tc.writer(s5c, s5n, sub, "ll5d_x.npz", self.inputs, meta_extra=meta_extra)
        return sub / "ll5d_x.npz"

    def check(self, saved_extra, remade_extra, verdict="PASS"):
        self.n += 1
        d = self.root / ("case%d" % self.n)
        a = self.product(d / "saved", saved_extra)
        self.product(d / "remade", remade_extra)
        man = d / "man.tsv"
        man.write_text("ll5d_x.npz\t%s\n" % ec.sha256_file(a))
        return w.rerun_check_dir(d / "remade", d / "saved", man, (self.OLD, self.NEW), verdict)

    def test_pins_pair_and_symmetric_per_run(self):
        ok = self.check({"pins_sha256": self.OLD}, {"pins_sha256": self.NEW})
        self.assertTrue(ok["pass"], ok)
        self.assertEqual(ok["n_checked"], 1)
        self.assertFalse(self.check({"pins_sha256": self.OLD}, {"pins_sha256": self.NEW}, verdict="FAIL")["pass"])
        self.assertFalse(self.check({"pins_sha256": self.OLD}, {"pins_sha256": self.OLD})["pass"])
        self.assertFalse(self.check({"pins_sha256": self.OLD, "slurm_job": "7"}, {"pins_sha256": self.NEW})["pass"])

    def test_member_set_missing_extra_and_both(self):
        """The rerun-check's member set, as the other three wrappers' (LR, #1900 read 1): every manifest product
        remade, and nothing else; each row keeps the remade product's digest."""
        pins = ({"pins_sha256": self.OLD}, {"pins_sha256": self.NEW})
        ok = self.check(*pins)
        self.assertEqual(ok["member_set"], {"missing": [], "extra": []})
        d = self.root / ("case%d" % self.n)
        self.assertEqual(ok["rows"][0]["remade_sha256"], ec.sha256_file(d / "remade" / "ll5d_x.npz"))
        man = d / "man.tsv"
        good = man.read_text()

        def again():
            return w.rerun_check_dir(d / "remade", d / "saved", man, (self.OLD, self.NEW), "PASS")
        man.write_text(good + "ll5d_gone.npz\t%s\n" % ("e" * 64))                 # missing
        res = again()
        self.assertEqual((res["pass"], res["member_set"]), (False, {"missing": ["ll5d_gone.npz"], "extra": []}))
        man.write_text(good)
        (d / "remade" / "ll5d_more.npz").write_bytes((d / "remade" / "ll5d_x.npz").read_bytes())   # extra
        res = again()
        self.assertEqual((res["pass"], res["member_set"]), (False, {"missing": [], "extra": ["ll5d_more.npz"]}))
        man.write_text(good + "ll5d_gone.npz\t%s\n" % ("e" * 64))                 # both
        res = again()
        self.assertEqual((res["pass"], res["member_set"]),
                         (False, {"missing": ["ll5d_gone.npz"], "extra": ["ll5d_more.npz"]}))

    def test_cli_requires_the_pair_and_verdict(self):
        base = ["rerun-check", "--remade", str(self.root), "--saved", str(self.root), "--manifest",
                str(self.root / "m"), "--out", str(self.root / "o.json")]
        given = (("--pins-old", self.OLD), ("--pins-new", self.NEW), ("--relocation-verdict", "PASS"))
        for drop in ("--pins-old", "--pins-new", "--relocation-verdict"):
            extra = [x for k, v in given if k != drop for x in (k, v)]
            with self.assertRaises(SystemExit) as cm:
                w.main(base + extra)
            self.assertEqual(cm.exception.code, 2, drop)


if __name__ == "__main__":
    unittest.main(verbosity=2)
