#!/usr/bin/env python3
"""Tests of ens_s5n_pseudo with a stand-in s5n_pseudo.main (the real one's output layout: one file for --data or
--pseudo-seed, boot_b<b>.npz for bootstraps, <truth>_a<amp:g>_s<seed>.npz for --pseudo-seeds; the truth computed
once per experiment and reused by its bootstraps). Run: python3 -B test_ens_s5n_pseudo.py"""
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
import ens_s5n_pseudo as w  # noqa: E402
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


def make_mods(**mods_state):
    s5c, s5n = tc.stand_ins()
    inputs = tc.make_inputs(n=8_000)

    def experiment(seed):
        r = np.random.default_rng(seed).uniform(0.9, 1.1, inputs["MCgen"].shape[0])
        x_true = s5n.true_xsec(dict(inputs, w_truth=0.5 * inputs["w_truth"]), np.ones(r.size, bool), r)
        return x_true

    def one(x_true, out, extra=None):
        xs, _ = s5c.unfold(inputs, "deterministic", 42, 1, 5)
        arrays = {"xsec_flat": np.asarray(xs, float).ravel(), "shape": np.array(xs.shape)}
        if x_true is not None:
            arrays["xtrue_flat"] = np.asarray(x_true, float).ravel()
        return s5n.write_product(out, arrays, {"schema": "s5n-unfold/1", "input_npz_sha256": tc.NPZ_SHA, **(extra or {})})

    def truth_meta(a, seed):                      # s5n_pseudo.main's truth_meta, pseudo_seed, split_key, experiment
        return {"truth": a.truth, "amplitude": a.amplitude, "no_background": False, "prior_matches_truth": False,
                "permute_seed": None, "pseudo_seed": seed, "split_key": int(a.pseudo_seed) + 1000,
                "experiment": {"n": 1}}      # split_key from --pseudo-seed: a replica differs in pseudo_seed ONLY

    def main(argv):
        p = argparse.ArgumentParser()
        for k in ("--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--bkg-mode", "--out",
                  "--pseudo-seed", "--pseudo-seeds", "--bootstrap-seeds", "--eavail-ratio"):
            p.add_argument(k, default=None)
        p.add_argument("--truth", default="nominal")
        p.add_argument("--amplitude", type=float, default=0.0)
        p.add_argument("--data", action="store_true")
        a = p.parse_args(argv)
        out = Path(a.out)
        if a.pseudo_seeds:
            first, last = (int(v) for v in a.pseudo_seeds.split(":"))
            out.mkdir(parents=True, exist_ok=True)
            st = 0
            for s in range(first, last + 1):
                t = out / f"{a.truth}_a{a.amplitude:g}_s{s}.npz"
                if t.exists():
                    continue
                st |= one(experiment(s), t)
            return st
        x_true = None if a.data else experiment(int(a.pseudo_seed))
        if a.bootstrap_seeds:
            first, last = (int(v) for v in a.bootstrap_seeds.split(":"))
            out.mkdir(parents=True, exist_ok=True)
            seeds = {b: int(a.pseudo_seed) for b in range(first, last + 1)}
            seeds.update(mods_state.get("boot_seed_override", {}))    # a replica naming another experiment
            return max([one(x_true, out / f"boot_b{b}.npz", dict(truth_meta(a, seeds[b]), bootstrap_seed=b))
                        for b in range(first, last + 1)])
        return one(x_true, out)
    s5n.main = main

    def candidate_main(argv_):                    # s5e_candidate.main's shape: install, then s5n_pseudo.main
        if len(argv_) < 3 or argv_[0] != "--candidate" or argv_[2] != "--":
            return 2
        s5n.installed = argv_[1]
        return s5n.main(argv_[3:])
    cand = types.SimpleNamespace(main=candidate_main)
    return {"s5e_candidate": cand, "s5n_pseudo": s5n, "s5c_unfold": s5c, "flat_index": tc.flat_index}


def argv(out, *extra, mode="negweight-refined"):
    return ["--candidate", "R", "--", "--npz", "/x/of_inputs_5d.npz", "--bkg", "/x/bkg_dump.npz", "--expect-npz-sha256", "a" * 64,
            "--expect-bkg-sha256", "b" * 64, "--bkg-mode", mode, "--out", str(out), *extra]


class Wrapper(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def sides(self, where):
        return sorted(p.name for p in (where / cap.SIDE_DIR).glob("*" + cap.SIDE_SUFFIX))

    def test_origins_after_gets_the_explicit_producer_root(self):
        """The pilot-c re-smoke (2026-12-10): run() hands origins_after the wrapper's recorded ``_producer_root``,
        never a root derived from the directories."""
        mods = make_mods()
        root = self.root / "the-explicit-producer-root"
        mods["_producer_dirs"] = [self.root / "pv" / "nested", self.root / "pv"]
        mods["_producer_root"] = root
        seen = {}

        def fake(dirs, pinned=None, **kw):
            seen.update(kw, dirs=list(dirs))
            return {"pass": True}
        with mock.patch.object(cap, "origins_after", fake):
            w.run(argv(self.root / "d" / "one.npz", "--pseudo-seed", "11"), mods, definition="135")
        self.assertEqual(seen.get("dirs"), mods["_producer_dirs"])
        self.assertEqual(seen.get("root"), root)

    def test_pseudo_seeds(self):
        out = self.root / "assess"
        self.assertEqual(w.run(argv(out, "--truth", "nominal", "--pseudo-seeds", "5:7"), make_mods(), definition="135"), 0)
        self.assertEqual(self.sides(out), [f"nominal_a0_s{s}.union.npz" for s in (5, 6, 7)])
        _, side = ec.read_npz_hashed(out / cap.SIDE_DIR / "nominal_a0_s5.union.npz")
        self.assertIn("union_xtrue", side)

    def test_runs_through_the_candidate_entry(self):
        mods = make_mods()
        self.assertEqual(w.run(argv(self.root / "d" / "one.npz", "--pseudo-seed", "11"), mods, definition="135"), 0)
        self.assertEqual(mods["s5n_pseudo"].installed, "R")

    def test_bare_s5n_argv_refused(self):
        with self.assertRaises(ec.Refused):
            w.run(argv(self.root / "d" / "one.npz", "--pseudo-seed", "11")[3:], make_mods(), definition="135")

    def test_bootstraps_reuse_one_truth(self):
        out = self.root / "boots"
        self.assertEqual(w.run(argv(out, "--pseudo-seed", "11", "--bootstrap-seeds", "1:3"), make_mods(), definition="135"), 0)
        self.assertEqual(len(self.sides(out)), 3)

    def test_a_bootstrap_naming_another_experiment_is_refused(self):
        """A replica whose meta names another experiment cannot reuse the one truth capture (finding 4)."""
        out = self.root / "boots2"
        self.assertNotEqual(w.run(argv(out, "--pseudo-seed", "11", "--bootstrap-seeds", "1:3"),
                                  make_mods(boot_seed_override={2: 12}), definition="135"), 0)
        self.assertEqual(self.sides(out), ["boot_b1.union.npz"])
        stop = json.loads((out / cap.SIDE_DIR / "STOP-boot_b2.npz.json").read_text())
        self.assertIn("reuses the last truth capture", stop["why"])

    def test_bootstrap_truth_key_needs_its_fields(self):
        with self.assertRaises(ec.Refused):
            w.bootstrap_truth_key({"truth": "nominal"})
        self.assertEqual(set(w.bootstrap_truth_key({k: 1 for k in w.BOOTSTRAP_TRUTH_FIELDS} | {"bootstrap_seed": 3})),
                         set(w.BOOTSTRAP_TRUTH_FIELDS))

    def test_rerun_check_needs_exactly_the_manifests_products(self):
        """A3 §6: exactly the manifest's products. All three present passes; one missing, one extra, or both fails."""
        saved, remade = self.root / "rs", self.root / "rr"
        for d in (saved, remade):
            self.assertEqual(w.run(argv(d, "--pseudo-seeds", "5:7"), make_mods(), definition="135"), 0)
        rows = [f"{p.name}\t{ec.sha256_file(p)}\n" for p in sorted(saved.glob("*.npz"))]
        names = [r.split("\t")[0] for r in rows]
        man = self.root / "m.tsv"
        man.write_text("".join(rows))
        res = w.rerun_check_dir(remade, saved, man)
        self.assertEqual((res["pass"], res["n_checked"], res["member_set"]), (True, 3, {"missing": [], "extra": []}))
        man.write_text("".join(rows[1:]))
        res = w.rerun_check_dir(remade, saved, man)
        self.assertEqual((res["pass"], res["n_checked"], res["member_set"]),
                         (False, 2, {"missing": [], "extra": [names[0]]}))
        man.write_text("".join(rows))
        (remade / names[1]).unlink()
        (remade / "nominal_a0_s99.npz").write_bytes(b"x")
        res = w.rerun_check_dir(remade, saved, man)
        self.assertEqual((res["pass"], res["member_set"]),
                         (False, {"missing": [names[1]], "extra": ["nominal_a0_s99.npz"]}))

    def test_single_pseudo_seed_file(self):
        out = self.root / "d" / "one.npz"
        self.assertEqual(w.run(argv(out, "--pseudo-seed", "11"), make_mods(), definition="135"), 0)
        self.assertEqual(self.sides(out.parent), ["one.union.npz"])

    def test_data_no_xtrue(self):
        out = self.root / "d" / "data.npz"
        self.assertEqual(w.run(argv(out, "--data"), make_mods(), definition="135"), 0)
        _, side = ec.read_npz_hashed(out.parent / cap.SIDE_DIR / "data.union.npz")
        self.assertNotIn("union_xtrue", side)

    # ------------------------------------------------------------------------------------- refusals

    def test_purity_refused(self):
        with self.assertRaises(ec.Refused):
            w.run(argv(self.root / "o.npz", "--pseudo-seed", "1", "--split-key", "3", mode="purity"), make_mods(), definition="135")

    def test_dev_flags_refused(self):
        for f in (["--no-background"], ["--prior-matches-truth"], ["--permute-seed", "4"], ["--permute-seed=4"]):
            with self.assertRaises(ec.Refused, msg=f):
                w.run(argv(self.root / "o.npz", "--pseudo-seed", "1", *f), make_mods(), definition="135")

    def test_nonempty_dir_refused(self):
        out = self.root / "assess"
        out.mkdir()
        (out / "nominal_a0_s5.npz").write_bytes(b"old")
        with self.assertRaises(ec.Refused):
            w.run(argv(out, "--pseudo-seeds", "5:7"), make_mods(), definition="135")

    def test_existing_side_for_file_refused(self):
        out = self.root / "d" / "one.npz"
        s = cap.side_path(out)
        s.parent.mkdir(parents=True)
        s.write_bytes(b"old")
        with self.assertRaises(ec.Refused):
            w.run(argv(out, "--pseudo-seed", "11"), make_mods(), definition="135")

    def test_two_modes_refused(self):
        with self.assertRaises(ec.Refused):
            w.run(argv(self.root / "o", "--data", "--pseudo-seed", "1"), make_mods(), definition="135")

    def test_tampered_writer_stops(self):
        mods = make_mods()
        real = mods["s5n_pseudo"].write_product

        def tamper(out, arrays, meta):
            arrays = dict(arrays, xsec_flat=arrays["xsec_flat"] * (1 + 1e-15))
            return real(out, arrays, meta)
        mods["s5n_pseudo"].write_product = tamper          # the capture wraps whatever is installed
        out = self.root / "assess"
        self.assertEqual(w.run(argv(out, "--pseudo-seeds", "5:6"), mods, definition="135"), w.RC_STOP)
        rec = json.loads(next((out / cap.SIDE_DIR).glob("RUN-*.json")).read_text())
        self.assertFalse(rec["complete"]["pass"])
        self.assertEqual(rec["hostname"], socket.gethostname())       # C-REPEAT's node (null off Slurm)
        self.assertIn("node", rec)
        self.assertTrue(cap.stop_path(out / "nominal_a0_s5.npz").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
