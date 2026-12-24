"""Tests of ibu_limits.py on made-up events. No event file is opened. The made-up files hold a trap in place of every array that must not be read."""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ibu_limits as M  # noqa: E402

REPO = M.REPO


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, REPO / path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def events(n=60_000, seed=1):
    g = np.random.default_rng(seed)
    gen = np.column_stack([g.gamma(3, 0.2, n) % 4.4, 1.6 + g.gamma(2, 2.5, n) % 58, g.exponential(0.5, n), g.exponential(0.7, n), 0.9 + g.gamma(2, 0.4, n)]).astype(np.float32)
    reco = (gen * g.normal(1.02, 0.12, gen.shape)).astype(np.float32)
    w = g.uniform(0.5, 1.5, n)
    return {"MCgen": gen, "MCreco": reco, "pass_reco": g.random(n) < 0.3 + 0.5 * np.exp(-gen[:, 0]), "pass_truth": np.ones(n, bool), "w_truth": w, "w_reco": w * g.uniform(0.9, 1.1, n)}


def save(folder, a):
    p = Path(folder) / "events.npz"
    np.savez(p, measured=np.array([{"real": "data"}], object), flux=np.array([None]), **a)       # reading a trap raises ValueError
    return p


class Bins(unittest.TestCase):
    def test_edges(self):
        e = [[0, 1, 2], [0.0, 10, 20, 30]]
        x = np.array([[0, 0], [1, 10], [2, 30], [1.999, 29.9], [-0.1, 5], [0.5, 30.1], [np.nan, 5]])
        self.assertEqual(M.bins(x, e).tolist(), [0, 4, 5, 5, -1, -1, -1])

    def test_against_histogramdd(self):
        x, e = events()["MCgen"].astype(float), M.W.EDGES
        f = M.bins(x, e)
        n = [len(k) - 1 for k in e]
        self.assertEqual(int(np.prod(n)), 65_856)
        np.testing.assert_array_equal(np.bincount(f[f >= 0], minlength=65_856).reshape(n), np.histogramdd(x, e)[0])


class Unfold(unittest.TestCase):
    def setUp(self):
        a, e = events(), M.W.EDGES[:2]
        self.t, self.r, self.seen, self.wt, self.wr = M.bins(a["MCgen"], e), M.bins(a["MCreco"], e), a["pass_reco"], a["w_truth"], a["w_reco"]
        self.f = 1 + 0.3 * np.exp(-((a["MCgen"][:, 0] - 0.5) / 0.2) ** 2)

    def ibu(self, t=None, wr=None):
        return M.IBU(self.t if t is None else t, self.r, self.seen, self.wt, self.wr if wr is None else wr, 224)

    def test_same_as_the_two_committed_ibus(self):
        c2 = module("ref_c2c1", "2d-unfolding/ref_c2c1/ref_c2c1.py")
        did = module("did", "docs/orchestration/state/next-preparation-20261009/d-id/did.py")
        x, on = self.ibu(), self.t >= 0
        y, got = x.counts(self.wr * self.f), x.unfold(x.counts(self.wr * self.f))
        np.testing.assert_allclose(x.prior, np.bincount(self.t[on], self.wt[on], 224))
        old = c2.dagostini(x.m.toarray(), x.prior, y, [5, 10])
        for k in (5, 10):
            np.testing.assert_allclose(got[k][x.eff > 0], old[k][x.eff > 0], rtol=1e-11)
            np.testing.assert_allclose(got[k], did.ibu(x.res, y, x.fixed, x.prior, k).final, rtol=1e-11)
        self.assertGreater(np.abs(got[5] - got[10]).max() / got[5].max(), 1e-6)
        self.assertGreater(np.abs(got[5][x.prior > 0] / x.prior[x.prior > 0] - 1).max(), 0.02)
        self.assertEqual(x.info["events_outside_the_true_bins"], int((~on & self.seen & (self.r >= 0)).sum()))

    def test_unchanged_pseudo_data_give_the_truth_back(self):
        self.assertLess(self.ibu().identity(self.wr), 1e-12)
        self.assertGreater(self.ibu().identity(self.wr * self.f), 0.02)

    def test_events_outside_the_true_bins_are_a_known_term(self):
        t = self.t.copy()
        t[:3000] = -1
        x = self.ibu(t)
        self.assertGreater(x.info["events_outside_the_true_bins"], 500)
        self.assertLess(x.identity(self.wr), 1e-12)

    def test_a_true_bin_never_seen_keeps_the_simulation(self):
        empty = np.bincount(self.t[self.t >= 0], minlength=224).argmax()
        self.seen = self.seen & (self.t != empty)
        x = self.ibu()
        u = x.unfold(x.counts(self.wr * self.f))[5]
        self.assertEqual(u[empty], x.prior[empty])
        self.assertAlmostEqual(x.info["truth_share_without_reconstructed_events"], x.prior[x.eff == 0].sum() / x.prior.sum())
        self.assertGreater(x.info["truth_share_without_reconstructed_events"], 0.01)

    def test_a_negative_response_stops(self):
        with self.assertRaises(M.Stop):
            self.ibu(wr=-self.wr)


class Numbers(unittest.TestCase):
    def test_percent_uses_the_peak_column(self):
        cells = [[1, 0.9 + k / 100, 2, 1, 1, 1] for k in range(7)]
        p = M.percent({"W": [1, 0.95, 3, 1, 1, 1], "cells": cells})
        self.assertAlmostEqual(p["W_peak_bin"], -5)
        self.assertAlmostEqual(p["cells_lowest"], -10)
        self.assertAlmostEqual(p["cells_highest"], -4)
        self.assertEqual(len(p["cells"]), 7)

    def test_residual_is_the_median_over_filled_bins(self):
        self.assertAlmostEqual(M.residual(np.array([1.1, 1.8, 3, 7]), np.array([1, 2, 3, 0.0])), 10)

    def test_same_measure_as_the_old_test(self):
        """closure_hidden_var.py's own lines, on made-up numbers."""
        g = np.random.default_rng(3)
        ref, x = np.where(g.random(224) < 0.9, g.random(224), 0), g.random(224)
        rel = np.abs((x[ref > 0] - ref[ref > 0]) / ref[ref > 0])
        self.assertAlmostEqual(M.residual(x, ref), 100 * np.median(rel), places=10)


class Runs(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)

    def go(self, *a):
        with contextlib.redirect_stdout(io.StringIO()) as s:
            rc = M.main([str(x) for x in a])
        return rc, s.getvalue()

    def b(self, a, **old):
        p, out = save(self.d, a), self.d / "b.json"
        s = M.W.Sample(p)
        u = s.untrained()
        ref, nom = s.spectrum(s.w_truth * s.f), s.spectrum(s.w_truth)
        rec = json.loads(M.OLD_B.read_text())
        rec["secondary_eavail_w"]["injected_map"] = (np.divide(ref, nom, out=np.ones((7, 6)), where=nom > 0) + old.get("map", 0)).tolist()
        (self.d / "old.json").write_text(json.dumps(rec))
        control = {"rows": u["rows"], "pseudo_data_rows": u["pseudo_data_rows"], "mean_factor": round(u["mean_factor"], 4), "feature": round(u["feature"] + old.get("feature", 0), 6), "feature_bins": u["feature_bins"]}
        with mock.patch.object(M, "SHA_B", M.W.file_sha(p)), mock.patch.object(M, "OLD_B", self.d / "old.json"), mock.patch.object(M.W, "CONTROL", control):
            rc, s = self.go("b", "--npz", p, "--out", out)
        return rc, s, json.loads(out.read_text())

    def test_b(self):
        a = events(400_000)
        rc, text, r = self.b(a)
        self.assertEqual((rc, r["pass"], r["true_bins"]), (0, True, 65_856), text)
        self.assertEqual(text.strip(), "b: PASS")                              # no result on the screen
        self.assertEqual(sorted(r["results"]), ["10", "5"])
        self.assertEqual(r["printed_iterations"], 5)
        # by hand: the same IBU, summed over p_T, p_parallel and q3
        g, f = a["MCgen"].astype(float), 1 + 0.3 * np.exp(-((a["MCgen"][:, 4].astype(float) - 1.23) / 0.15) ** 2)
        t = M.bins(a["MCgen"], M.W.EDGES)
        x = M.IBU(t, M.bins(a["MCreco"], M.W.EDGES), a["pass_reco"], a["w_truth"], a["w_reco"], 65_856)
        u = x.unfold(x.counts(a["w_reco"] * f))[5].reshape(14, 16, 7, 7, 6).sum((0, 1, 3))
        true = np.histogramdd(g, M.W.EDGES, weights=a["w_truth"] * f)[0].sum((0, 1, 3))
        np.testing.assert_allclose(r["results"]["5"]["cells"], u / true, rtol=1e-9)
        np.testing.assert_allclose(r["results"]["5"]["W"], u.sum(0) / true.sum(0), rtol=1e-9)
        self.assertAlmostEqual(r["results"]["5"]["percent"]["W_peak_bin"], 100 * (u.sum(0)[1] / true.sum(0)[1] - 1), places=7)

    def test_b_stops_without_a_result_if_the_feature_is_not_the_recorded_one(self):
        for old in ({"feature": 2e-6}, {"map": 2e-3}):
            with self.subTest(old):
                (self.d / "b.json").unlink(missing_ok=True)
                rc, _, r = self.b(events(200_000), **old)
                self.assertEqual((rc, r["pass"], "results" in r), (3, False, False))

    def b139(self, a, **over):
        """b139 on a made-up file. OmniFold's record is made up too, with the keys that w_injection_139.py writes."""
        p, out = save(self.d, a), self.d / "b139.json"
        out.unlink(missing_ok=True)
        sha = M.W.file_sha(p)
        cells = [[None, 0.9 + k / 100, 1, 1, 1, 1] for k in range(7)]
        rec = {"events_sha256": {"135": "0", "139.57": sha}, "untrained": M.W.Sample(p).untrained(),
               "fits": [{"seed": 42, "unfolded_over_reference_W": [1, 0.95, 1, 1, 1, 1], "unfolded_over_reference_eavail_W": cells}, {"seed": 52}]}
        for path, v in over.items():
            node, *keys = rec, *path.split("__")
            for k in keys[:-1]:
                node = node[int(k) if k.isdigit() else k]
            node[keys[-1]] = v(node[keys[-1]])
        (self.d / "old139.json").write_text(json.dumps(rec))
        (self.d / "note.json").write_text(json.dumps({"omnifold_percent": [-5.0, -10.0, -4.0]}))
        with mock.patch.object(M, "SHA_B139", sha), mock.patch.object(M, "OLD_B139", self.d / "old139.json"), mock.patch.object(M, "NOTE_B139", self.d / "note.json"):
            rc, s = self.go("b139", "--npz", p, "--out", out)
        return rc, s, json.loads(out.read_text())

    def test_b139_is_run_b_on_the_other_file(self):
        a = events(200_000)
        a["MCgen"][:500, 3:] = -9999                                           # no true q3 or W: left out, as in OmniFold's test
        rc, text, r = self.b139(a)
        self.assertEqual((rc, text, r["pass"], r["printed_iterations"]), (0, "b139: PASS\n", True, 5))
        self.assertEqual(r["untrained"]["rows_dropped"], 500)
        rc, _, b = self.b(a)
        self.assertEqual((rc, r["results"], r["ibu"]), (0, b["results"], b["ibu"]))
        self.assertEqual(sorted(r["results"]), ["10", "5"])

    def test_b139_stops_without_a_result_if_the_record_is_another(self):
        a = events(50_000)
        more = lambda v: v + 1  # noqa: E731
        cases = [{f"untrained__{k}": more} for k in ("rows", "rows_with_truth", "rows_dropped", "pseudo_data_rows")]
        cases += [{f"untrained__{k}": lambda v: v * (1 + 1e-8)} for k in ("mean_factor", "feature")]
        cases += [{"untrained__feature_bins": lambda v: [2]}, {"untrained__injected_minus_1_W": lambda v: [v[0], v[1] + 1e-8, *v[2:]]}, {"events_sha256__139.57": lambda v: "0"},
                  {"fits__0__seed": lambda v: 52}, {"fits__0__unfolded_over_reference_W": lambda v: [1, 0.96, 1, 1, 1, 1]}]
        for over in cases:
            with self.subTest(next(iter(over))):
                rc, _, r = self.b139(a, **over)
                self.assertEqual((rc, r["pass"], "results" in r), (3, False, False))

    def c(self, a, scale=1.0):
        """c-check and c on a made-up file whose own numbers, times ``scale``, are the recorded ones."""
        p = save(self.d, a)
        m = M.Muon(p)
        got = M.compare_c(m)
        with mock.patch.object(M, "SHA_C", M.W.file_sha(p)), mock.patch.object(M, "OLD_C", {k: v * scale for k, v in got["got"].items()}), mock.patch.object(M, "BINS_C", got["bins"]):
            check = self.go("c-check", "--npz", p, "--out", self.d / "check.json")
            run = self.go("c", "--npz", p, "--check", self.d / "check.json", "--out", self.d / "c.json")
        return m, check, run

    def test_c(self):
        a = events(200_000)
        a["MCgen"][:50, 3:] = -9999                                            # no true q3 or W: stays in, the muon is known
        a["pass_truth"][100:200] = False
        m, check, run = self.c(a)
        self.assertEqual((check, run), ((0, "c-check: PASS\n"), (0, "c: PASS\n")))
        r = json.loads((self.d / "c.json").read_text())
        self.assertEqual(r["printed_iterations"], 10)
        self.assertEqual(set(r["results"]["10"]), {"dpt_0.05", "dpt_0.10", "dpt_0.30", "gauss_pt", "tilt_pz"})
        g, q, ok = a["MCgen"].astype(float), a["MCreco"].astype(float), a["pass_truth"]
        x = M.IBU(np.where(ok, M.bins(g[:, :2], M.W.EDGES[:2]), -1), M.bins(q[:, :2], M.W.EDGES[:2]), a["pass_reco"] & ok, a["w_truth"], a["w_reco"], 224)
        f = {"dpt_0.30": 1 + 0.3 * np.exp(-((q[:, 0] - g[:, 0] - 0.1) / 0.05) ** 2), "gauss_pt": 1 + 0.2 * np.exp(-((g[:, 0] - 0.4) / 0.1) ** 2), "tilt_pz": (g[:, 1] / 5) ** 0.1}
        for name, k in f.items():
            true = np.histogramdd(g[ok, :2], M.W.EDGES[:2], weights=(a["w_truth"] * (1 if name.startswith("dpt") else k))[ok])[0].ravel()
            u = x.unfold(x.counts(a["w_reco"] * k))[10]
            self.assertAlmostEqual(r["results"]["10"][name], 100 * np.median(np.abs(u[true > 0] / true[true > 0] - 1)), places=8)

    def test_c_check_sums_by_hand(self):
        a = events(50_000)
        got = M.compare_c(M.Muon(save(self.d, a)))["got"]
        g, q, s = a["MCgen"].astype(float), a["MCreco"].astype(float), a["pass_reco"]
        h = lambda x, w: np.histogramdd(x[:, :2], M.W.EDGES[:2], weights=w)[0]  # noqa: E731
        d = 1 + 0.3 * np.exp(-((q[:, 0] - g[:, 0] - 0.1) / 0.05) ** 2)
        self.assertAlmostEqual(got["pseudo_data"], h(q[s], a["w_reco"][s]).sum(), places=6)
        self.assertAlmostEqual(got["pseudo_data_dpt030"], h(q[s], (a["w_reco"] * d)[s]).sum(), places=6)
        self.assertAlmostEqual(got["truth_gauss_pt"], h(g, a["w_truth"] * (1 + 0.2 * np.exp(-((g[:, 0] - 0.4) / 0.1) ** 2))).sum(), places=6)
        width = np.outer(np.diff(M.W.EDGES[0]), np.diff(M.W.EDGES[1]))
        self.assertAlmostEqual(got["tilt_over_plain_xsec"], (h(g, a["w_truth"] * (g[:, 1] / 5) ** 0.1) / width).sum() / (h(g, a["w_truth"]) / width).sum(), places=10)
        self.assertEqual((got["rows"], got["pass_reco"]), (50_000, int(s.sum())))

    def test_c_does_not_run_after_a_failed_check(self):
        _, check, run = self.c(events(50_000), scale=1.001)
        self.assertEqual((check[0], run[0]), (3, 3))
        self.assertFalse(json.loads((self.d / "check.json").read_text())["pass"])
        self.assertFalse((self.d / "c.json").exists())

    def test_c_wants_the_check_of_this_file_by_this_program(self):
        p, good = save(self.d, events(1000)), {"what": "c-check", "pass": True, "events_sha256": None, "code_sha256": M.code()}
        good["events_sha256"] = M.W.file_sha(p)
        with mock.patch.object(M, "SHA_C", good["events_sha256"]), mock.patch.object(M, "Muon"), mock.patch.object(M, "run_c", return_value={"wrong": [], "pass": True}):
            for change, rc in (({}, 0), ({"what": "c"}, 3), ({"pass": False}, 3), ({"events_sha256": "0"}, 3), ({"code_sha256": {}}, 3)):
                (self.d / "k.json").write_text(json.dumps(good | change))
                (self.d / "o.json").unlink(missing_ok=True)
                self.assertEqual(self.go("c", "--npz", p, "--check", self.d / "k.json", "--out", self.d / "o.json")[0], rc, change)

    def test_each_limit_of_the_check_holds(self):
        m = M.Muon(save(self.d, events(50_000)))
        got = M.compare_c(m)
        for k, lim in M.WITHIN_C.items():
            for step, ok in ((0.5, True), (2, False)):
                with mock.patch.object(M, "OLD_C", got["got"] | {k: got["got"][k] / (1 + step * lim)}), mock.patch.object(M, "BINS_C", got["bins"]):
                    self.assertEqual(M.compare_c(m)["pass"], ok, (k, step))
        with mock.patch.object(M, "OLD_C", got["got"]), mock.patch.object(M, "BINS_C", got["bins"] - 1):
            self.assertFalse(M.compare_c(m)["pass"])

    def test_wrong_file_or_second_run_stops_before_reading(self):
        p = save(self.d, events(1000))
        with mock.patch.object(M.W, "Sample", side_effect=AssertionError), mock.patch.object(M, "Muon", side_effect=AssertionError):
            for what in ("b", "b139", "c-check", "c"):
                self.assertEqual(self.go(what, "--npz", p, "--out", self.d / "x.json")[0], 3)
            self.assertFalse((self.d / "x.json").exists())
            with mock.patch.object(M, "SHA_B", M.W.file_sha(p)):
                self.assertEqual(self.go("b", "--npz", p, "--out", p)[0], 3)

    def test_only_the_six_arrays_are_read(self):
        """The trap itself: reading ``measured`` or ``flux`` raises, and the two loaders ask for exactly the six."""
        p, asked = save(self.d, events(5000)), []
        with np.load(p, allow_pickle=False) as z, self.assertRaises(ValueError):
            z["measured"]
        real = np.lib.npyio.NpzFile.__getitem__
        for load in (M.W.Sample, M.Muon):
            asked.clear()
            with mock.patch.object(np.lib.npyio.NpzFile, "__getitem__", lambda z, k: (asked.append(k), real(z, k))[1]):
                load(p)
            self.assertEqual(sorted(asked), sorted(["MCgen", "MCreco", "pass_reco", "pass_truth", "w_reco", "w_truth"]))


class Constants(unittest.TestCase):
    def test_the_old_tests_settings(self):
        """The factors are the old driver's, by its own function."""
        src = (REPO / "2d-unfolding/unfold_2d_omnifold_unbinned.py").read_text()
        body = src[src.index("def closure_reweight_factor("):]
        ns = {"np": np}
        exec(body[:body.index("\ndef ", 5)], ns)
        m = M.Muon.__new__(M.Muon)
        m.gen, m.reco = np.random.default_rng(0).uniform(0.1, 20, (500, 2)), np.random.default_rng(0).uniform(0.1, 20, (500, 2))
        np.testing.assert_allclose(m.gauss_pt(), ns["closure_reweight_factor"]("gauss_pt", m.gen[:, 0], m.gen[:, 1]))
        np.testing.assert_allclose(m.tilt_pz(), ns["closure_reweight_factor"]("tilt_pz", m.gen[:, 0], m.gen[:, 1]))
        hidden = (REPO / "2d-unfolding/uq/closure/closure_hidden_var.py").read_text()
        for line in ('"--center", type=float, default=0.1', '"--sigma", type=float, default=0.05'):
            self.assertIn(line, hidden)

    def test_what_is_printed(self):
        self.assertEqual((M.PRINTED, M.KS, M.PEAK, M.W.EDGES[4][1:3]), ({"b": 5, "b139": 5, "c": 10}, (5, 10), 1, [1.1, 1.4]))
        self.assertEqual(M.SHA_B, "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f")
        self.assertEqual(M.SHA_B139, "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f")
        self.assertEqual(M.NOTE_B, [-4.2, -9.4, -2.2])
        self.assertTrue(M.OLD_B139.is_file())
        self.assertEqual(len(json.loads(M.NOTE_B139.read_text())["omnifold_percent"]), 3)


if __name__ == "__main__":
    unittest.main()
