"""Tests of sr_read.py: the verdicts on both sides of each limit, on made-up errors, and the whole read of both made-up jobs.

Run: python3 -B test_sr_read.py    What is expected is typed here, not read from the code.
"""
import contextlib
import copy
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sr_probe as TP  # noqa: E402  (its stand-ins must be on the path first)
import sr_read as Y  # noqa: E402

SETS = ("cells", "E_avail,W", "E_avail,q3")
TRUTHS = ("q3", "gibuu", "nuwro", "protons", "neutrons")
SPLITS = (997000, 997001)
N = {"cells": 16, "E_avail,W": 42, "E_avail,q3": 34}


def table(ratio=1.0, today=1.0, bad=None, bad_ref=None, **special):
    """Errors as lp_rules.errors gives them: ``today`` for the reference, times ``ratio``, or ``special[truth]`` = {set: ratio} or {(set, split): ratio}."""
    out = {s: {t: {} for t in TRUTHS} for s in SPLITS}
    for s in SPLITS:
        for t in TRUTHS:
            for k in SETS:
                x = special.get(t, {})
                f = x.get((k, s), x.get(k, ratio)) if isinstance(x, dict) else x
                hit, hit_ref = bad == (t, k, s), bad_ref == (t, k, s)
                out[s][t][k] = {"new": None if hit else today * f, "ref": today, "bad_new": int(hit), "bad_ref": int(hit_ref)}
    return out


class Verdicts(unittest.TestCase):
    def test_the_gain_on_both_sides(self):
        for g, want, ninety in ((.8999, "stays in", True), (.9001, "stays in", False), (.9999, "stays in", False), (1.0001, "ruled out", False)):
            r = Y.judge(table(g))
            self.assertEqual((r["verdict"], r["at_most_0.90"]), (want, ninety), g)
            self.assertAlmostEqual(r["G"], g)
        self.assertEqual(Y.judge(table(1.0))["verdict"], "stays in")
        self.assertEqual(Y.judge(table(1.0001))["why"], ["G is above 1.00"])

    def test_harder_neutrons_never_count_in_g(self):
        r = Y.judge(table(.8, neutrons={k: 1.09 for k in SETS}))
        self.assertAlmostEqual(r["G"], .8)
        self.assertEqual(r["verdict"], "stays in")

    def test_the_loss_at_the_two_truths(self):
        for t, name in (("protons", "more protons"), ("neutrons", "harder neutrons")):
            for k in SETS:
                self.assertEqual(Y.judge(table(.5, **{t: {k: 1.0999}}))["verdict"], "stays in")
                r = Y.judge(table(.5, **{t: {k: 1.1001}}))
                self.assertEqual((r["verdict"], r["why"]), ("ruled out", [f"at {name} the error grows by more than 10% in {k}"]))
        a, b = SPLITS  # the mean of both splits counts
        self.assertEqual(Y.judge(table(.5, protons={("cells", a): 1.3, ("cells", b): .9}))["verdict"], "stays in")
        self.assertEqual(Y.judge(table(.5, protons={("cells", a): 1.4, ("cells", b): .9}))["verdict"], "ruled out")
        self.assertEqual(Y.judge(table(.5, q3={"cells": 1.5}))["verdict"], "stays in")  # no limit of its own at the tilt

    def test_small_errors_count_as_a_fifth(self):
        r = Y.judge(table(.5, today=.3))
        self.assertAlmostEqual(r["G"], .2 / .3)
        self.assertEqual(Y.judge(table(.5, today=.15, neutrons={k: 1.3 for k in SETS}))["verdict"], "stays in")

    def test_a_bin_without_a_value(self):
        for t in TRUTHS:
            r = Y.judge(table(.5, bad=(t, "cells", SPLITS[1])))
            self.assertEqual((r["verdict"], r["bins_without_a_value"]), ("ruled out", {t: 1}))
        r = Y.judge(table(.5, bad_ref=("nuwro", "cells", SPLITS[0])))
        self.assertEqual((r["verdict"], r["reference_bins_without_a_value"]), ("stays in", {"nuwro": 1}))


CELLS = {k: np.full(16, v) for k, v in (("C_total", .05), ("minus_gibuu", .05), ("minus_nuwro", .05))}
SPECTRA = {s: {"cells": list(range(42)) if s == "E_avail,W" else [i for i in range(49) if i % 7 or i < 28][:34], "rel_sigma": [.05] * n} for s, n in N.items() if s != "cells"}


class Read(unittest.TestCase):
    """Both made-up jobs, read by the copy's own modules."""

    @classmethod
    def setUpClass(cls):
        cls.d, cls.out, _ = TP.both()
        TP.finish(cls.out, "test0"), TP.finish(cls.out, "methods")
        cls.to = Path(TP.ROOT / "read")
        cls.to.mkdir()
        cls.files = {}
        # the made-up events fill few bins of the grid: every fine cell gets a little, so that each bin has a value
        cls.said = {j: cls.read(j, cls.to / j) for j in ("test0", "methods")}

    @classmethod
    def read(cls, job, to, run=None, test_d=None):
        said, M = io.StringIO(), cls.d.M
        load, stored = Y.Products.load, M.stored
        fill = np.linspace(1, 2, 65856)

        def filled(p):
            for n, f in (("xsec_flat", 1e-3), ("xtrue_flat", 1e-3), ("wm", 1), ("wr", 1), ("w", 1), ("first_wm", 2), ("first_wr", 2)):
                if n in p:
                    p[n] = p[n] + f * fill * (np.max(p[n]) if n.startswith("x") else 1)
            return p
        same = {}

        def level(p, key):  # one truth, one sum: the filling may not tell two runs of one truth apart
            for n in ("xtrue_flat",):
                if n in p:
                    p[n] = same.setdefault(key, p[n])
            return p

        def loaded(self, t):
            return level(filled(load(self, t)), (t.truth, t.seed))
        with mock.patch.object(Y, "Q", M), mock.patch.object(Y, "Refused", M.Refused), mock.patch.object(Y.Products, "load", loaded), \
                mock.patch.object(M, "stored", lambda *a: (lambda p, m: (level(filled(p), a[:2]) if len(a) == 3 and cls.reading else p, m))(*stored(*a))), \
                mock.patch.object(Y.LT, "read_uncertainty", lambda p: CELLS), mock.patch.object(Y.LT, "read_spectra_sigma", lambda: SPECTRA), \
                mock.patch.object(Y, "controls", cls.controls_first), contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            cls.reading = False
            rc = Y.main([job, "--run-dir", str(run or cls.out), "--test-d", str(test_d or cls.d.d_out), "--uncertainty", "x", "--out", str(to)])
        return rc, said.getvalue()

    reading = False
    real_controls = staticmethod(Y.controls)

    @classmethod
    def controls_first(cls, *a):
        out = cls.real_controls(*a)
        cls.reading = True
        return out

    def result(self, job):
        return json.loads((self.to / job / "result.json").read_text()), (self.to / job / "result.txt").read_text()

    def test_both_are_read_once(self):
        for j in ("test0", "methods"):
            self.assertEqual(self.said[j], (0, f"read: {self.to / j}/result.txt\n"))
            rc, text = self.read(j, self.to / j)
            self.assertEqual(rc, 2)
            self.assertIn("there is one read", text)

    def test_test_0(self):
        r, page = self.result("test0")
        self.assertEqual(sorted(r["compared"]), ["five / first", "five15 / shuffled13", "five15 / shuffled15"])
        self.assertEqual((r["controls_checked"]["product"], len(r["product_sha256"]), len(r["trees"])), (58, 58, 50))
        self.assertEqual(len(r["share_of_the_gain"]), 8)
        self.assertIn("Nothing here is a limit on what an unfolding can recover", page)
        self.assertIn("The learner is", page)

    def test_the_methods(self):
        r, page = self.result("methods")
        self.assertEqual((sorted(r["methods"]), r["case"]), (["1", "1 + 3", "3"], "all"))
        for m in r["methods"].values():
            self.assertIn(m["verdict"], ("ruled out", "stays in"))
            self.assertEqual(sorted(m["each_truth"]), sorted(TRUTHS))
        self.assertEqual(sorted(r["printed"]), ["1 + 3 against 1", "m1x: the fifteen shuffled, against today"])
        self.assertEqual(r["share_of_events_with_twelve_particles"], 0)
        self.assertIn('"Stays in" means that the method stays in the round.', page)

    def test_the_errors_by_hand(self):
        """Method 3 at the tilt, second split, sixteen cells: from the two products themselves."""
        r, _ = self.result("methods")
        M, L = self.d.M, TP.TL.L
        a, b = (M.M.load_product(f)[0] for f in (self.out / "runs/m3/q3/sr_m3_q3_s997001.npz", self.d.d_out / "runs/plain/q3/lp_plain_q3_s997001.npz"))
        fill, M16 = np.linspace(1, 2, 65856) * 1e-3, L.T._cell_matrix()
        true = M16 @ (a["xtrue_flat"] + fill * a["xtrue_flat"].max())
        for p, k in ((a, "new"), (b, "ref")):
            e = np.log((M16 @ (p["xsec_flat"] + fill * p["xsec_flat"].max())) / true) / .05
            self.assertAlmostEqual(r["methods"]["3"]["errors"]["997001"]["q3"]["cells"][k], float(np.sqrt(np.mean(e ** 2))), places=9)

    def test_refusals(self):
        run = TP.ROOT / "copy"
        shutil.copytree(self.out, run, ignore=shutil.ignore_patterns("stage", "columns.npz"))
        n = iter(range(99))

        def why(change=None, back=None, job="methods", **kw):
            if change:
                change()
            rc, text = self.read(job, self.to / f"no{next(n)}", run, **kw)
            if back:
                back()
            self.assertEqual(rc, 2, text)
            return text

        def swap(rel, a, b):
            f = run / rel
            keep = f.read_text()
            self.assertIn(a, keep)
            return lambda: f.write_text(keep.replace(a, b, 1)), lambda: f.write_text(keep)
        self.assertEqual(self.read("methods", self.to / "copy", run)[0], 0)  # without the 1 GB of columns: the home copy
        self.assertIn("controls did not pass", why(*swap("log-methods/DONE", "true", "false")))
        self.assertIn("has not finished", why(*swap("log-methods/DONE", "{", "")))
        self.assertIn("missing from the job's list", why(*swap("log-methods/SHA256SUMS", (run / "log-methods/SHA256SUMS").read_text().splitlines()[3] + "\n", "")))
        self.assertIn("not one of its products", why(*swap("log-methods/SHA256SUMS", "runs/m1/", "runs/m9/")))
        self.assertIn("not the one that its job listed", why(*swap("log-methods/SHA256SUMS", (run / "log-methods/SHA256SUMS").read_text()[:64], "0" * 64)))
        self.assertIn("the manifest is not", why(*swap("manifest.json", '"sr_read.py": "', '"sr_read.py": "0')))
        f = run / "runs/m1/q3/sr_m1_q3_s997000.npz"
        keep = f.read_bytes()
        self.assertIn("not the one that its job listed", why(lambda: f.write_bytes(b"x"), lambda: f.write_bytes(keep)))
        real = self.d.M.settings_problem
        with mock.patch.object(self.d.M, "settings_problem", lambda meta, t: "x" if t.tid == "sr_m1_q3_s997000" else real(meta, t)):
            self.assertIn("failed controls settings", why())
        self.assertIn("FileNotFoundError", why(test_d=TP.ROOT / "nowhere"))

    def test_a_method_that_did_not_run(self):
        M = self.d.M
        with mock.patch.object(M, "stopped", lambda run: {"four": "fewer than 98% of the missed events have a stored particle"}):
            P = mock.Mock(run=self.out, tasks=M.todo(self.out, "methods"))
            with mock.patch.object(Y, "Q", M), mock.patch.object(Y.Errors, "table", lambda *a: table(.8)), mock.patch.object(Y.Errors, "pair", lambda *a: {}):
                r = Y.read_methods(P, CELLS, SPECTRA, self.d.d_out)
        self.assertEqual({m: v["verdict"] for m, v in r["methods"].items()}, {"1": "stays in", "3": "not run", "1 + 3": "not run"})
        self.assertIn("method 3: NOT RUN (fewer than 98%", Y.text("methods", r))


class OwnProcess(unittest.TestCase):
    def test_it_starts_alone(self):
        """As the job's reader is started: nothing else has put a folder on the path."""
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        got = subprocess.run([sys.executable, "-B", str(HERE / "sr_read.py"), "--help"], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(got.returncode, 0, got.stderr[-500:])
        self.assertIn("test0", got.stdout)


if __name__ == "__main__":
    unittest.main()
