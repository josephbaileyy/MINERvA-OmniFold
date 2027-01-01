"""The runs, on made-up events: whole small unfoldings with networks (needs PyTorch) or trees (needs LightGBM)."""
import contextlib
import importlib.util
import io
import json
import os
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import nr_fake
import nr_design as D
import nr_run as R

HAS = {m: importlib.util.find_spec(m) is not None for m in ("torch", "lightgbm", "sklearn")}
ITERS = 2


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.events, cls.bkg = nr_fake.files(cls.dir)
        cls.pins = (R.sha(cls.events), R.sha(cls.bkg))
        cls.inputs, cls.back = R.load(cls.events, cls.bkg, cls.pins)
        cls.patches = [mock.patch.object(R.s5n_pseudo, "refine", nr_fake.plain_refine), mock.patch.object(D, "ITERS", ITERS),
                       mock.patch.object(D, "TREE_THREADS", 1), mock.patch.object(D, "NET_THREADS", 1),
                       mock.patch.dict(R.lp_design.NETS["net1"], epochs=2, layers=(8, 8)),
                       mock.patch.dict(R.lp_design.NETS["net2"], epochs=2, layers=(8, 8, 8)),
                       mock.patch.object(R.s5e_candidate, "install", lambda _: None)]
        for p in cls.patches:
            p.start()

    @classmethod
    def tearDownClass(cls):
        for p in cls.patches:
            p.stop()
        cls.tmp.cleanup()

    def out(self):
        d = Path(tempfile.mkdtemp(dir=self.dir))
        R.make_background(self.inputs, self.back, d)
        return d

    def kept(self, d):
        with np.load(d / "fixed.npz") as z:
            return {k: z[k] for k in ("weights", "signed")}


class Inputs(Base):
    def test_measured_events_are_never_read(self):
        with np.load(self.events, allow_pickle=True) as z:
            self.assertNotIn("measured", z.files)  # so ``load`` can't have asked for them
        self.assertEqual(len(self.inputs["measured"]), 0)

    def test_wrong_files_refuse(self):
        with self.assertRaises(R.Refused):
            R.load(self.events, self.bkg)
        with self.assertRaises(R.Refused):
            R.load(self.events, self.events, self.pins)

    def test_copy(self):
        d = Path(tempfile.mkdtemp(dir=self.dir))
        flags, real = [], os.open
        with mock.patch.object(R.os, "open", lambda p, f, *a, **k: flags.append(f) or real(p, f, *a, **k)):
            R.copy_checked(self.events, d / "a", self.pins[0])
        self.assertTrue(flags[0] & os.O_NOATIME)
        self.assertEqual(R.sha(d / "a"), self.pins[0])
        with self.assertRaisesRegex(R.Refused, "pinned"):
            R.copy_checked(self.events, d / "b", self.pins[1])
        with mock.patch.object(R.os, "open", side_effect=PermissionError), self.assertRaises(PermissionError):
            R.copy_checked(self.events, d / "b", self.pins[0])  # no way round it
        self.assertFalse((d / "b").exists())
        with mock.patch.multiple(D, EVENTS_SHA256=self.pins[0], BKG_SHA256=self.pins[1]):
            n = d / "node"
            n.mkdir()
            self.assertEqual(R.main(["copy", "--events", str(self.events), "--bkg", str(self.bkg), "--node", str(n)]), 0)
        self.assertEqual((R.sha(n / "events.npz"), R.sha(n / "bkg.npz")), self.pins)

    def test_access_time_stays(self):
        src = Path(tempfile.mkdtemp(dir=self.dir)) / "src"
        src.write_bytes(b"x" * 100)
        os.utime(src, (1e9, 1.5e9))
        R.copy_checked(src, src.with_name("a"), R.hashlib.sha256(b"x" * 100).hexdigest())
        self.assertEqual(src.stat().st_atime, 1e9)
        src.read_bytes()
        if src.stat().st_atime == 1e9:
            self.skipTest("this file system doesn't record a normal read")

    def test_shift(self):
        a, _, ta = R.experiment(self.inputs, self.back, None)
        b, _, tb = R.experiment(self.inputs, self.back, 3)
        self.assertEqual((ta, tb), (np.float32, np.float64))
        for k in ("obs", "tmpl", "MCgen", "MCreco"):
            self.assertEqual(a[k].shape, b[k].shape)
            self.assertTrue(np.array_equal(np.asarray(b[k]).astype(np.float32), np.asarray(a[k]).astype(np.float32)))
            self.assertGreater(np.mean(np.asarray(b[k]) != np.asarray(a[k])), 0.5)
        self.assertTrue(np.array_equal(a["obs_counts"], b["obs_counts"]))

    def test_a_shift_across_an_edge_refuses(self):
        def far(inputs, bkg, seed):
            i = dict(inputs, MCgen=inputs["MCgen"] + 0.3, MCreco=inputs["MCreco"], measured=inputs["measured"])
            return i, bkg
        with mock.patch.object(R.P, "jittered", far), self.assertRaisesRegex(R.Refused, "another cell"):
            R.experiment(self.inputs, self.back, 1)

    def test_fixed_background(self):
        d = self.out()
        kept = self.kept(d)
        exp, _, t = R.experiment(self.inputs, self.back, 2)
        feat, w = R.fixed_side(exp, t, kept)
        self.assertIs(w, kept["weights"])
        self.assertGreater(np.mean(feat != feat.astype(np.float32)), 0.5)  # the shift is still in the measured side
        self.assertEqual(len(feat), len(w))
        again = nr_fake.plain_refine(feat, kept["signed"], 0, 1)[0]
        self.assertFalse(np.array_equal(w, again))  # a repeated fit would have moved
        with self.assertRaisesRegex(R.Refused, "aren't those"):
            R.fixed_side(exp, t, dict(kept, signed=kept["signed"][::-1]))
        with self.assertRaisesRegex(R.Refused, "exists"):
            R.make_background(self.inputs, self.back, d)

    def test_what_isnt_defined_refuses(self):
        for r in (D.Run("smooth", "fixed", 1, None), D.Run("net1", "simulation", 1, None), D.Run("net1", "refit", 1, None)):
            exp, _, t = R.experiment(self.inputs, self.back, None)
            with self.assertRaises(R.Refused):
                R.unfold(r, exp, t, self.kept(self.out()))


class Jobs(Base):
    def made(self, d, runs, **machine):
        """Products as a job would leave them, without an unfolding."""
        for r in runs:
            m = {"numpy": "2", "lightgbm": "4", "torch": "2", "gpu": "A", "cuda": "1", "cudnn": 9, "peak_gb": 7.0, **machine}
            fits = [{"role": x, "settings": R.settings(r.method, r.seed, x == "reg"), "reached": 0 if r.shift is None else 5, "model_sha256": "m"}
                    for x in ("step1", "reg", "step2") * ITERS] if r.method in D.NETS else []
            trees = [{"random_state": 42, "n_estimators": 100, "num_leaves": 8, **R.s5c_unfold.config_params("deterministic", 1)}] * 3
            meta = {"rid": r.rid, "run": r._asdict(), "plan_sha256": D.PLAN_SHA256, "coordinates": "float32" if r.shift is None else "float64",
                    "machine": m, "seconds": 5.0, "fits": fits, "trees": trees}
            R.product(d, r).parent.mkdir(exist_ok=True)
            np.savez(R.product(d, r), xsec_flat=np.ones(3), meta=json.dumps(meta))

    def test_one_job_after_the_other(self):
        d = Path(tempfile.mkdtemp(dir=self.dir))
        jobs = D.jobs()
        self.assertIsNone(R.ready(d, "first"))
        self.made(d, jobs["first"])
        self.assertIn("already", R.ready(d, "first"))
        self.assertIn("first job's runs", R.ready(d, "main"))  # no background fit
        (d / "fixed.npz").touch()
        self.assertIsNone(R.ready(d, "main"))
        self.assertIn("main job's runs", R.ready(d, "more", "net1"))
        self.made(d, jobs["main"][1:])
        self.assertIsNone(R.ready(d, "main"))
        self.assertIn("main job's runs", R.ready(d, "more", "net1"))
        self.made(d, jobs["main"][:1])
        self.assertIn("nothing is left", R.ready(d, "main"))
        self.assertIsNone(R.ready(d, "more", "net1"))
        self.assertTrue(R.check(d, "main")["passed"])
        self.assertEqual(R.check(d, "main")["peak_gb"]["net1 fixed"], 7.0)
        self.made(d, jobs["main"][:1], gpu="B", lightgbm="5")
        self.assertIn("one GPU model", R.check(d, "main")["problems"]["all"])
        (d / "STOP").touch()
        self.assertIn("STOP", R.ready(d, "main"))

    def test_memory_decides_whether_the_trees_run_beside_the_networks(self):
        d = Path(tempfile.mkdtemp(dir=self.dir))
        self.assertFalse(R.together(d, "first"))
        nets, trees = ([r for r in D.jobs()["first"] if (r.method == "trees") is x] for x in (False, True))
        for a, b, want in ((40.0, 40.0, True), (40.0, 40.1, False), (30.0, 90.0, False)):
            self.made(d, nets, peak_gb=a)
            self.made(d, nets[-1:], peak_gb=1.0)
            self.made(d, trees, peak_gb=b)
            self.assertEqual(R.together(d, "main"), want)

    def test_set_aside(self):
        d = Path(tempfile.mkdtemp(dir=self.dir))
        a, b = D.jobs()["first"][:2]
        self.assertEqual(R.set_aside(d), 0)
        self.assertTrue(R.claim(d, a) and R.claim(d, b))
        self.made(d, [a])
        self.assertEqual(R.set_aside(d), 1)
        self.assertEqual((R.claim(d, a), R.claim(d, b)), (False, True))

    def test_time_limits(self):
        for t, s in (("30", 1800), ("30:00", 1800), ("0:29:30", 1770), ("5:30:00", 19800), ("1-2", 93600), ("1-2:03:04", 93784)):
            self.assertEqual(R.seconds(t), s)
        for t in ("", "abc", "1:2:3:4", "x-1", "UNLIMITED"):
            with self.assertRaises(R.Refused):
                R.seconds(t)
        self.assertEqual(R.stop_at("first", "1:00:00", 100.0), 100 + 3600 - D.RESERVE_S)
        for j, t in (("first", "1:00:01"), ("main", "5:30:01"), ("first", "4:00")):
            with self.assertRaises(R.Refused):
                R.stop_at(j, t, 0.0)


class Workers(Base):
    def go(self, d, kind, job, **kw):
        a = types.SimpleNamespace(**{"out": d, "kind": kind, "job": job, "method": None, "device": "cpu", "stop_at": float("inf"), **kw})
        with contextlib.redirect_stdout(io.StringIO()) as s:
            rc = R.worker(a, self.inputs, self.back)
        return rc, s.getvalue()

    @unittest.skipUnless(HAS["torch"], "no PyTorch")
    def test_networks(self):
        d = self.out()
        rc, text = self.go(d, "nets", "first")
        self.assertEqual(rc, 0)
        self.assertEqual({tuple(sorted(json.loads(x))) for x in text.splitlines()}, {("run", "seconds")})
        self.assertEqual(self.go(d, "nets", "first")[1], "")  # everything is claimed
        runs = [r for r in D.jobs()["first"] if r.method == "net1"]
        (a, ma), (b, mb) = (R.read(d, r) for r in runs)
        self.assertTrue(np.array_equal(a, b))
        self.assertGreater(a.sum(), 0)
        for r in D.jobs()["first"]:
            if r.method in D.NETS:
                self.assertIsNone(R.fit_problem(r, R.read(d, r)[1]))
        r = D.Run("net1", "fixed", 1, 4)
        self.assertEqual(R.do_run(r, self.inputs, self.back, d, self.kept(d), "cpu:0", {}) > 0, True)
        c, mc = R.read(d, r)
        self.assertIsNone(R.fit_problem(r, mc))
        self.assertFalse(np.array_equal(a, c))
        # two epochs can't make much of a shift: more would be a fault of the program, as when -9999 was shifted and not found
        self.assertLess(np.max(np.abs(c - a)) / a.max(), 1e-5)
        s2 = R.do_run(D.Run("net1", "fixed", 2, None), self.inputs, self.back, d, self.kept(d), "cpu", {})
        self.assertGreater(s2, 0)
        self.assertFalse(np.array_equal(a, R.read(d, D.Run("net1", "fixed", 2, None))[0]))
        # every kind of wrong product is named
        def bad(change):
            m = json.loads(json.dumps(ma))
            change(m)
            return R.fit_problem(runs[0], m)
        self.assertIn("settings", bad(lambda m: m["fits"][3]["settings"].update(seed=9)))
        self.assertIn("settings", bad(lambda m: m["fits"][0]["settings"].update(epochs=3)))
        self.assertIn("three fits", bad(lambda m: m["fits"].pop()))
        self.assertIn("where there is none", bad(lambda m: m["fits"][1].update(reached=5)))
        self.assertIn("not this run", bad(lambda m: m.update(plan_sha256="0")))
        self.assertIn("number type", bad(lambda m: m.update(coordinates="float64")))
        mc["fits"][2]["reached"] = 0
        self.assertIn("didn't reach", R.fit_problem(r, mc))
        with self.assertRaisesRegex(R.Refused, "exists"):
            R.do_run(runs[0], self.inputs, self.back, d, self.kept(d), "cpu", {})

    @unittest.skipUnless(HAS["torch"], "no PyTorch")
    def test_time_and_claims(self):
        d = self.out()
        self.assertEqual(self.go(d, "nets", "first", stop_at=time.time() - 1)[0], 3)
        self.assertFalse((d / "claims").exists())
        r = D.jobs()["first"][0]
        self.assertTrue(R.claim(d, r))
        self.assertFalse(R.claim(d, r))
        with mock.patch.object(R, "do_run", lambda r, *a: 1000.0):
            rc, text = self.go(d, "nets", "main", stop_at=time.time() + 1100)
        self.assertEqual((rc, text.count("seconds")), (3, 1))
        (d / "STOP").touch()
        self.assertEqual(self.go(d, "nets", "main"), (4, "another worker stopped\n"))

    @unittest.skipUnless(HAS["lightgbm"] and HAS["sklearn"], "no LightGBM with scikit-learn")
    def test_trees(self):
        d = self.out()
        self.assertEqual(self.go(d, "trees", "first")[0], 0)
        a, b = D.Run("trees", "fixed", 42, None), D.Run("trees", "refit", 42, None, True)
        (xa, ma), (xb, mb) = R.read(d, a), R.read(d, b)
        self.assertTrue(np.array_equal(xa, xb))  # the unchanged program, background fit included
        self.assertIsNone(R.fit_problem(a, ma))
        self.assertIsNone(R.fit_problem(b, mb))
        ma["trees"][1]["num_leaves"] = 9
        self.assertIn("trees", R.fit_problem(a, ma))
        for back in ("fixed", "refit"):
            R.do_run(D.Run("trees", back, 42, 3), self.inputs, self.back, d, self.kept(d), "cpu", {})
        f, g = (R.read(d, D.Run("trees", x, 42, 3))[0] for x in ("fixed", "refit"))
        self.assertFalse(np.array_equal(f, g))
        # a worker keeps the experiment only as long as the shift stays the same
        seen, e = {}, self.out()
        for j in (None, 3):
            R.do_run(D.Run("trees", "fixed", 42, j), self.inputs, self.back, e, self.kept(e), "cpu", seen)
        self.assertEqual(R.read(e, D.Run("trees", "fixed", 42, 3))[1]["coordinates"], "float64")
        self.assertTrue(np.array_equal(R.read(e, D.Run("trees", "fixed", 42, 3))[0], f))
        with mock.patch.object(D, "METHODS", ("trees",)), mock.patch.object(D, "jobs", lambda: {"first": [a, b]}):
            c = R.check(d, "first")
            self.assertEqual((c["passed"], c["repeat_identical"]), (True, {"trees": True}))
            np.savez(R.product(d, b), xsec_flat=xb * (1 + 1e-15), meta=json.dumps(mb))
            self.assertFalse(R.check(d, "first")["passed"])
            R.product(d, b).unlink()
            c = R.check(d, "first")
            self.assertEqual((c["passed"], c["missing"]), (False, 1))


if __name__ == "__main__":
    unittest.main()
