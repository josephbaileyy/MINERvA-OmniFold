#!/usr/bin/env python3
"""Tests of read_runs.py on made-up runs (40 fine cells, 96 runs, 17 truths). python3 -I -B test_read_runs.py"""
import contextlib
import copy
import io
import json
import math
import shutil
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import read_runs as R  # noqa: E402

ESA, M_REAL, LIST_REAL, OLD_REAL = R.committed()
CELLS, FINE = 16, 40
S_F, S_E = np.linspace(2e-4, 5e-4, CELLS), np.linspace(2e-5, 6e-5, CELLS)


def made(seed=1, f_shift=0.0):
    """m16 and, for each truth, the fine spectra of the runs, of the truth and of F."""
    g = np.random.default_rng(seed)
    m16 = np.zeros((CELLS, FINE))
    for i in range(FINE):
        m16[i % CELLS, i] = 0.5 + (i % 5)
    spec = {}
    for t in R.TRUTHS:
        true = g.uniform(1, 9, FINE)
        bias = g.normal(0, 0.03, FINE)
        spec[t] = {"runs": true * (1 + bias + g.normal(0, 1e-3, (R.N, FINE))), "true": true, "F": true * (1 + bias * (1 - f_shift) + g.normal(0, 1e-3, FINE))}
    return m16, spec


def cells_of(m16, spec):
    return {t: {"runs": d["runs"] @ m16.T, "true": m16 @ d["true"], "F": m16 @ d["F"], "F_true": m16 @ d["true"]} for t, d in spec.items()}


def old_of(b):
    return {"bias": {t: ESA.no_worse(b[t][1], S_E, b[t][2], S_F) for t in R.TRUTHS}, "s_F": S_F.tolist(), "s_E_scaled": S_E.tolist()}


def quiet(f, *a):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        try:
            r = f(*a)
        except R.Failed as e:
            r = e
    return r, said.getvalue()


class TheFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup)
        cls.d = Path(t.name); cls.m16, cls.spec = made()
        cls.blobs = {}
        for t_ in R.TRUTHS:
            d = cls.spec[t_]
            for k in range(1, R.N + 1):
                cls.blobs[R.single(t_, k)] = cls.blob(d["runs"][k - 1], d["true"], t_, k)
            cls.blobs[R.compared(t_)] = cls.blob(d["F"], d["true"], None, None)

    @staticmethod
    def blob(x, xt, t, k, other=None):
        meta = {} if t is None else {"ens1": {"mode": "closure", "truth": t, "k": k, "moved_rows": {"MCgen": 0, "MCreco": 0, "measured": 0, "bkg_reco": 0}, **(other or {})}}
        f = io.BytesIO(); np.savez(f, xsec_flat=x, xtrue_flat=xt, meta=json.dumps(meta))
        return f.getvalue()

    def fetched(self, blobs, listed=None, rc="0\n", cut=None):
        d = Path(tempfile.mkdtemp(dir=self.d)); (d / "s-rc.txt").write_text(rc)
        f = io.BytesIO()
        with tarfile.open(fileobj=f, mode="w") as t:
            for n, b in blobs.items():
                i = tarfile.TarInfo(n); i.size = len(b); t.addfile(i, io.BytesIO(b))
        (d / "s.out").write_bytes(f.getvalue()[:cut])
        return d / "s.out", "".join(f"{R.sha(b)}  {R.ROOT}{n}\n" for n, b in (listed or blobs).items())

    def stops(self, word, *a, **k):
        r, said = quiet(R.read, *self.fetched(*a, **k), self.m16)
        self.assertIsInstance(r, R.Failed); self.assertIn(word, str(r)); self.assertIn("FAILED: " + word, said)

    def test_all_right(self):
        r, said = quiet(R.read, *self.fetched(self.blobs), self.m16)
        self.assertEqual((said.count("passed: "), said.count("FAILED")), (5, 0))
        want = cells_of(self.m16, self.spec)
        for t in R.TRUTHS:
            for key in ("runs", "true", "F", "F_true"):
                np.testing.assert_allclose(r[t][key], want[t][key], rtol=1e-13)

    def test_the_fetch_failed(self):
        self.stops("the fetch ended with 0", self.blobs, rc="124\n")

    def test_a_changed_a_missing_and_a_double_file(self):
        name, word = R.single("q3", 17), "every file is there once"
        x = dict(self.blobs); x[name] = x[R.single("q3", 18)]
        self.stops(word, x, listed=self.blobs)
        x = dict(self.blobs); del x[R.compared("P1r")]
        self.stops(word, x, listed=self.blobs)
        tar, listing = self.fetched(self.blobs)
        with tarfile.open(tar, "a") as t:
            i = tarfile.TarInfo(name); i.size = len(self.blobs[name]); t.addfile(i, io.BytesIO(self.blobs[name]))
        r, _ = quiet(R.read, tar, listing, self.m16)
        self.assertIn(word, str(r))

    def test_a_tar_that_was_cut_off(self):
        self.stops("every file is there once", self.blobs, cut=2_000_000)

    def test_a_short_list(self):
        x = dict(self.blobs); del x[R.single("W1", 96)]
        self.stops("the list names 96 runs", x)

    def test_a_run_with_another_number_or_moved_events(self):
        d = self.spec["W2"]
        for other in ({"k": 6}, {"truth": "W1"}, {"mode": "stability"}, {"moved_rows": {"MCgen": 1, "MCreco": 0, "measured": 0, "bkg_reco": 0}}):
            x = dict(self.blobs); x[R.single("W2", 5)] = self.blob(d["runs"][4], d["true"], "W2", 5, other)
            self.stops("every single run carries its own", x)

    def test_another_true_spectrum(self):
        d = self.spec["P3g"]; true = d["true"].copy(); true[7] = np.nextafter(true[7], 99)
        x = dict(self.blobs); x[R.single("P3g", 40)] = self.blob(d["runs"][39], true, "P3g", 40)
        self.stops("the runs of a truth have one true spectrum", x)

    def test_nothing_of_a_run_is_printed(self):
        tar, listing = self.fetched(self.blobs)
        old = old_of(R.biases(cells_of(self.m16, self.spec)))
        keep = R.committed
        R.committed = lambda: (ESA, self.m16, listing, old)
        self.addCleanup(setattr, R, "committed", keep)
        rc, said = quiet(R.main, [str(tar)])
        self.assertEqual((rc, said.count("passed: "), said.splitlines()[-1]), (0, 6, "all checks passed; no number was computed"))
        base = Path("/tmp/claude-1000"); base = Path(tempfile.mkdtemp(dir=base)); self.addCleanup(base.rmdir)
        out = base / "result"
        rc, said = quiet(R.main, [str(tar), str(out)])
        self.addCleanup(out.rmdir)
        for f in sorted(out.iterdir()):
            self.addCleanup(f.unlink)
            self.assertEqual(f.stat().st_mode & 0o777, 0o600); self.assertIn(R.sha(f.read_bytes()), said)
        self.assertEqual((rc, len(said.splitlines()), sorted(f.name for f in out.iterdir())), (0, 8, ["result.json", "result.txt"]))
        self.assertEqual(quiet(R.main, [str(tar), str(out)])[0], 2)
        self.assertEqual(quiet(R.main, [str(tar), str(self.d / "x")])[0], 2)
        old["bias"]["P2r"]["rms"] *= 1 + 1e-8
        rc, said = quiet(R.main, [str(tar), str(base / "second")])
        self.assertEqual((rc, (base / "second").exists()), (3, False)); self.assertIn("FAILED: November's", said)


class November(unittest.TestCase):
    def setUp(self):
        self.b = R.biases(cells_of(*made(2)))

    def test_comes_out_again(self):
        r, said = quiet(R.november, self.b, old_of(self.b), ESA)
        self.assertIsNone(r); self.assertIn("passed", said)

    def test_a_difference(self):
        for change in (lambda o: o["bias"]["A7_nuwro"].update(delta_max=o["bias"]["A7_nuwro"]["delta_max"] * (1 - 2e-9)), lambda o: o["bias"]["nominal"].update(no_worse=not o["bias"]["nominal"]["no_worse"]),
                       lambda o: o["bias"].pop("P1g"), lambda o: o["bias"]["W3"].pop("max")):
            old = old_of(self.b); change(old)
            self.assertIsInstance(quiet(R.november, self.b, old, ESA)[0], R.Failed)

    def test_e_is_the_mean_of_the_runs(self):
        for runs, e, _ in self.b.values():
            np.testing.assert_allclose(e, runs.mean(axis=0), atol=1e-14)


class TheNumbers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = R.biases(cells_of(*made(3, 0.02))); cls.old = old_of(cls.b); cls.r = R.numbers(cls.b, cls.old, ESA)

    @staticmethod
    def metric(b, m):
        return math.sqrt(sum(x * x for x in b) / 16) if m == "rms" else max(abs(x) for x in b)

    def test_each_number_by_hand(self):
        hit = set()
        for t, (runs, e, f) in self.b.items():
            both = 0
            for k in range(96):
                w = ESA.no_worse(e, S_E, runs[k], S_F)
                if not w["no_worse"]:
                    both += 1; hit.add(k)
            self.assertEqual(self.r["truths"][t]["november_worse_against"]["count"], both)
            for m in R.MEASURES:
                d, v = self.r["truths"][t][m], [self.metric(x, m) for x in runs]
                vf, ve = self.metric(f, m), self.metric(e, m)
                self.assertEqual(d["F_place"], 1 + sum(x < vf for x in v))
                self.assertEqual((d["better_than_F"]["count"], d["better_than_E"]["count"]), (sum(x < vf for x in v), sum(x < ve for x in v)))
                self.assertAlmostEqual(d["F"], vf, 14); self.assertAlmostEqual(d["E"], ve, 14)
                self.assertLessEqual(ve, np.mean(v) + 1e-15)
                self.assertAlmostEqual(d["runs"]["sd"], np.std(v, ddof=1), 14); self.assertAlmostEqual(d["runs"]["mean"], np.mean(v), 14)
                self.assertAlmostEqual(d["runs"]["smallest"], min(v), 14); self.assertAlmostEqual(d["runs"]["largest"], max(v), 14)
                s = sorted(v)
                self.assertAlmostEqual(d["runs"]["p5"], s[4] + 0.75 * (s[5] - s[4]), 14); self.assertAlmostEqual(d["runs"]["p50"], (s[47] + s[48]) / 2, 14)
                self.assertAlmostEqual(d["runs"]["p95"], s[90] + 0.25 * (s[91] - s[90]), 14)
                self.assertEqual(d["sd_assumed_for_F"], ESA.metric_noise(f, S_F)[R.MEASURES.index(m)])
                one = sum((lambda w: w[m] > w[f"{m}_control"] + w[f"delta_{m}"])(ESA.no_worse(e, S_E, x, S_F)) for x in runs)
                self.assertEqual(d["november_worse_in_this_measure"]["count"], one)
        self.assertEqual(self.r["worse_at_one_or_more_of_17"]["count"], len(hit)); self.assertTrue(0 < len(hit) < 96)

    def test_bootstrap(self):
        g = np.random.default_rng(20261226); i = g.integers(0, 96, (10000, 96))
        runs = self.b["q3"][0]
        v = [[self.metric(runs[j].mean(axis=0), m) for m in R.MEASURES] for j in i[:]]
        for n, m in enumerate(R.MEASURES):
            c = np.array(v)[:, n]
            self.assertAlmostEqual(self.r["truths"]["q3"][m]["E_sd_bootstrap"], c.std(ddof=1), 13)
            np.testing.assert_allclose(self.r["truths"]["q3"][m]["E_interval95_bootstrap"], np.percentile(c, [2.5, 97.5]), rtol=1e-10)

    def test_interval(self):
        for k in (0, 1, 4, 50, 95, 96):
            i = binomtest(k, 96).proportion_ci(0.95, "exact")
            np.testing.assert_allclose(R.interval(k, 96), [i.low, i.high], atol=1e-12)

    def test_other_truths_by_hand(self):
        for m in R.MEASURES:
            good, bad = np.zeros(97, int), np.zeros(97, int)
            for t in R.TRUTHS:
                if t != "stage0c_gibuu":
                    v = [self.metric(x, m) for x in [*self.b[t][0], self.b[t][2]]]
                    for j in range(97):
                        p = 1 + sum(x < v[j] for x in v)
                        good[j] += p in (1, 2, 3, 4); bad[j] += p in (94, 95, 96, 97)
            for kind, c in (("good", good), ("bad", bad)):
                d = self.r["other_truths"][f"{m}_{kind}"]
                self.assertEqual((d["F"], d["largest_of_the_96"], d["F_above_all"]), (c[96], c[:96].max(), c[96] > c[:96].max()))
                self.assertEqual(sum(d["runs_with_each_count"]), 96); self.assertEqual(sum(i * n for i, n in enumerate(d["runs_with_each_count"])), c[:96].sum())
        self.assertTrue(self.r["other_truths"]["rms_good"]["F_above_all"])     # F's bias was made 2% smaller

    def test_as_many_as_a_run_is_not_more(self):
        b = {t: (runs.copy(), e, f * 0) for t, (runs, e, f) in self.b.items()}
        for runs, _, _ in b.values():
            runs[5] = 0
        d = R.numbers({t: (runs, e, f + 1e-300) for t, (runs, e, f) in b.items()}, self.old, ESA)["other_truths"]["rms_good"]
        self.assertEqual((d["F"], d["largest_of_the_96"], d["F_above_all"]), (16, 16, False))

    def test_the_sentences(self):
        none = {f"{m}_{k}": {"F_above_all": False} for m in R.MEASURES for k in ("good", "bad")}

        def w(p, s, **above):
            c = copy.deepcopy(none)
            for k in above:
                c[k]["F_above_all"] = True
            return R.wording({"rms": {"F_place": p}, "max": {"F_place": 50}, "november_worse_against": {"share": s}}, c)
        self.assertEqual([w(p, 0.5)["case"] for p in (1, 4, 5, 93, 94, 97)], ["unusually good"] * 2 + ["ordinary"] * 2 + ["unusually bad"] * 2)
        self.assertEqual([w(9, s)["number_4"].split()[0] for s in (0.0, 0.0999, 0.1, 0.9, 0.9001)], ["Against", "Against", "Whether", "Whether", "The"])
        self.assertEqual(w(9, 0)["other_truths"], ["At the other truths, F looks like one of the single runs."])
        self.assertIn("smaller", w(9, 0, max_good=1)["other_truths"][0]); self.assertIn("larger", w(9, 0, rms_bad=1)["other_truths"][0])
        rules = Path("/home/agent/director-tools/hub/estimators-20261223/ens1-single-runs/RULES.md").read_bytes()
        self.assertEqual(R.sha(rules), "779f81fa7deaa30aba0741962e38470a11946d5a2b5ea08e3157e9b13842de47")
        text = rules.decode().replace("smaller (or larger)", "smaller")
        for p in (1, 50, 97):
            for s in (0, 0.5, 1):
                x = w(p, s, rms_good=1)
                for sentence in (x["means"], x["does_not_mean"], x["number_4"], *x["other_truths"], *w(p, s)["other_truths"]):
                    self.assertIn(sentence, text)

    def test_the_page_has_every_truth(self):
        s = R.page(self.r)
        self.assertEqual(sum(s.count(f"  {t} ") for t in R.TRUTHS if t != R.FIRST), 32)
        self.assertLess(s.index("STAGE 0c"), s.index("THE OTHER 16"))


class TheRealInputs(unittest.TestCase):
    def test_a_changed_input_or_program_stops(self):
        with tempfile.TemporaryDirectory() as d:
            here = R.HERE; self.addCleanup(setattr, R, "HERE", here)
            for name in R.PINS:
                shutil.copytree(here, Path(d) / "copy"); R.HERE = Path(d) / "copy"
                with open(R.HERE / name, "a") as f:
                    f.write(" ")
                with self.assertRaisesRegex(R.Failed, "is not the pinned file"):
                    R.committed()
                shutil.rmtree(R.HERE)

    def test_list_order_and_matrix(self):
        self.assertEqual(list(OLD_REAL["bias"]) and set(OLD_REAL["bias"]), set(R.TRUTHS)); self.assertEqual(OLD_REAL["worse"], [R.FIRST])
        self.assertEqual({x.split("  ")[1][len(R.ROOT):] for x in LIST_REAL.splitlines()}, {R.single(t, k) for t in R.TRUTHS for k in range(1, 97)} | {R.compared(t) for t in R.TRUTHS})
        self.assertEqual(M_REAL.shape, (16, 65856)); self.assertTrue((M_REAL.sum(axis=1) > 0).all()); self.assertTrue(((M_REAL > 0).sum(axis=0) <= 1).all())


if __name__ == "__main__":
    unittest.main(verbosity=2)
