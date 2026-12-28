"""The count of single muon bins on V2-COVCMP's made-up world and a made-up set of 139.57 MeV members. No real result is opened."""
import json
import unittest
from unittest import mock

import numpy as np
from scipy import stats

import test_v2_covcmp_run as C
import test_v2_muon_joint_run as W
import v2_covcmp as v
import v2_muon_joint as J
import v2_muon_joint_run as N
import v2_muon_single as S

R, sha = N.R, N.R.sha
FEW = 8                                                        # the made-up world has 8 pseudo-experiments per tune; with 300 the rule would name every bin


class Arithmetic(unittest.TestCase):
    def test_the_rule_is_the_old_one(self):
        self.assertEqual((v.N_PSEUDO, v.N_JUDGED, v.ALPHA_BINS, R.N_VECTORS), (300, 198, 0.025 / 198, 2_000_000))
        self.assertEqual({t: v.SEEDS[t, "own"] for t in v.TUNES}, {"g18": 4_850_110, "ar23": 4_850_210})

    def test_the_control_on_made_up_numbers(self):
        self.assertEqual(S.control()["planted"], [40, 120])
        real = v.counts
        with mock.patch.object(v, "counts", lambda E, C, joint: real(E, 100 * C, joint)), self.assertRaisesRegex(v.Stop, "planted"):
            S.control()
        with mock.patch.object(S, "larger", lambda at, terms: at), self.assertRaisesRegex(v.Stop, "with the term"):
            S.control()

    def test_the_terms_widen_both_the_uncertainty_and_the_target(self):
        at = {"C": 2 * np.eye(3), "gauss": np.eye(3), "laws": [], "blocks": {}}
        a, b = np.diag([1.0, 2, 3]), np.full((3, 3), 0.5)
        out = S.larger(at, {"a": a, "b": b})
        np.testing.assert_allclose(out["C"] - at["C"], a + b)
        np.testing.assert_allclose(out["gauss"] - at["gauss"], a + b)
        np.testing.assert_array_equal(at["C"], 2 * np.eye(3))
        for bad in (np.diag([1.0, -1, 1]), np.full((3, 3), np.nan), np.eye(2)):
            with self.assertRaisesRegex(v.Stop, "the a term is not a finite covariance"):
                S.larger(at, {"a": bad})

    def test_what_the_sentence_needs(self):
        cells, may = np.arange(100, 105), np.array([True, True, True, True, False])
        x = lambda low, c: {"low": np.isin(np.arange(5), low), "covered": {"g18": np.array(c), "ar23": np.array(c) + 6}}  # noqa: E731
        old = x([1, 2], [200, 150, 160, 200, 10])
        for low, same in (([1, 2], True), ([1], False), ([1, 3], False), ([], False)):
            r = S.says(x(low, [200, 153, 170, 171, 10]), old, cells, may)
            self.assertEqual((r["short"], r["judged"], r["which"], r["same_list"]), (len(low), 4, [100 + i for i in low], same))
            self.assertEqual(r["lowest_fraction"], 0.51 if low else None)
            self.assertEqual(r["without_the_scaling_and_these_terms"], {"short": 2, "which": [101, 102], "lowest_fraction": 0.5})

    def test_the_old_count_must_come_back(self):
        old = {"covered": {t: np.array([200, 150]) for t in v.TUNES}, "target": {t: np.array([0.68, 0.7]) for t in v.TUNES}, "low": np.array([False, True])}
        rows = [{"coverage": w, **{f"{t}_{k}": str(x) for t in v.TUNES for k, x in (("covered", c), ("target", p))}} for w, c, p in (("not low", 200, 0.68), ("low", 150, 0.7))]
        self.assertEqual(S.comes_back(old, rows, 2_000_000), 0)
        for i, k, x, why in ((0, "ar23_covered", "201", "another covered count at ar23"), (1, "g18_target", "0.703", "another coverage target at g18"),
                             (1, "coverage", "not judged", "another list"), (0, "coverage", "low", "another list")):
            changed = [dict(r) for r in rows]
            changed[i][k] = x
            with self.assertRaisesRegex(v.Stop, why):
                S.comes_back(old, changed, 2_000_000)


class Run(W.Run):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(mock.patch.object(v, "N_PSEUDO", FEW))
        cls.enterClassContext(mock.patch.object(v, "ALPHA_BINS", 0.15))              # so that some made-up bins fall short, and fewer with the terms
        cls.enterClassContext(mock.patch.object(v, "control5", lambda may: []))      # made for 300
        super().setUpClass()

    def go(self, *a, **k):
        with mock.patch.object(N, "main", S.main), mock.patch.object(S, "control", lambda: {"pass": True}):
            return super().go(*a, **k)

    def target(self, t, muon, shift, M, n=20000):
        """The chance that each bin's error is within its uncertainty: the discrete draws by name, and a Gaussian with all the variance that they leave."""
        rng, E, left, w = np.random.default_rng(5), 0, np.diag(M).copy(), v.s1.flux_weights(v.REPO / R.PINS["flux_constraint"][0])
        for b, k in C.BANDS.items():
            X, p = np.array([muon(f"ll5d_{t}_block_{b}_{i}") for i in range(k)]), (w / w.sum() if b == v.s1.FLUX else np.full(k, 1 / k))
            X = X - p @ X
            E, left = E + X[rng.choice(k, n, p=p)], left - p @ X ** 2
        for x in shift.values():
            E, left = E + rng.choice([-1, 1], n)[:, None] * x, left - x ** 2
        return (np.abs(E + rng.normal(size=(n, left.size)) * np.sqrt(left)) <= np.sqrt(np.diag(M))).mean(0)

    def test_the_whole_run(self):
        rc, log = self.go("single", jobs=2)
        self.assertEqual(rc, 0, log)
        out = {p.name: p.read_text() for p in (self.d / "single").iterdir()}
        self.assertEqual(sorted(out), ["bins.tsv", "controls.json", "readout.json"])
        for name, text in out.items():
            self.assertIn(f"{sha(text.encode())}  {name}", log)
        self.assertEqual(len(log.splitlines()), 5)              # one line of controls, three sums, one last line: no count
        c, r, rows = json.loads(out["controls.json"]), json.loads(out["readout.json"]), R.rows_of(out["bins.tsv"].encode())
        self.assertTrue(all(x["pass"] for k, x in c["controls"].items() if k != "classes"))
        self.assertIn("nd-unfolding/v2_muon_single.py", c["code_sha256"])
        self.assertIn(f"files read at their sha256: {len(c['inputs_sha256'])}\n", log)

        cells, fm = self.cells, v.s1.fine_map(v.REPO / R.PINS["h2_definition"][0]).reshape(224, 7, 7, 6)
        short = np.zeros(205, bool)
        for t in v.TUNES:                                       # everything again by plain sums over the made-up histograms
            def scaled(name, key="X"):
                x = self.content(name, key)
                return x if name not in self.scale else x * np.repeat(self.scale[name], 16)[:, None, None, None]
            muon = lambda n, key="X": scaled(n, key).sum((1, 2, 3))[cells]  # noqa: E731
            box = lambda n, key="X": np.array([scaled(n, key)[fm == i].sum() for i in range(16)])  # noqa: E731
            central = scaled(f"ll5d_{t}_central_T")
            share = np.array([(central * (fm == i)).sum((1, 2, 3)) / central[fm == i].sum() for i in range(16)]).T[cells]
            C16 = self.drawn(t, box) + self.rest(t, box)[0]
            lam, U = np.linalg.eigh(C16 / np.abs(C16).max())
            phi = np.concatenate([np.full(8, J.PHI[2][1]), np.full(4, J.PHI[1][1]), np.full(4, J.PHI[0][1])])
            D = (U * lam * (phi - 1)) @ U.T * np.abs(C16).max()
            lat, model, shift = self.rest(t, muon)
            V0, X_T = self.drawn(t, muon) + lat + model, muon(f"ll5d_{t}_central_T")
            _, response, periods = self.m.terms(v.FINE[0], cells)
            wide = V0 + share @ D @ share.T + (response + periods) * np.outer(X_T, X_T)
            E = []
            for s in W.TOYS[t]:
                d = self.draws[f"ll5d_{t}_toy_all_{s}"]
                x = muon(f"ll5d_{t}_toy_all_{s}") + sum(d["lateral_s"][b] * shift[b] for b in shift)
                E.append(x * (1 + 0.014 * d["normalization_z"]) - muon(f"ll5d_{t}_toy_all_{s}", "T"))
            for w, M in (("", wide), ("_without", V0)):
                n = (np.abs(E) <= np.sqrt(np.diag(M))).sum(0)
                self.assertEqual([int(q[f"{t}_covered{w}"]) for q in rows], n.tolist())
                np.testing.assert_allclose([float(q[f"{t}_sigma{w}"]) for q in rows], np.sqrt(np.diag(M)) / X_T, rtol=1e-7)
                p = np.array([float(q[f"{t}_target_used{w}"]) for q in rows])
                q = self.target(t, muon, shift, M)
                self.assertTrue((np.abs(p + 3 * np.sqrt(q * (1 - q) / 3000) - q) < 5 * np.sqrt(q * (1 - q) * (1 / 3000 + 1 / 20000)) + 1e-3).all())
                chance = stats.binom.cdf(n, FEW, p)
                np.testing.assert_allclose([float(x[f"{t}_chance{w}"]) for x in rows], chance, rtol=1e-9)
                if not w:
                    short |= chance < 0.15
        short &= v.judged(cells)
        self.assertEqual([q["short"] == "yes" for q in rows], short.tolist())
        self.assertEqual((r["short"], r["judged"], r["which"]), (int(short.sum()), 198, cells[short].tolist()))
        self.assertEqual(sum(q["judged"] == "no" for q in rows), 7)
        first = R.rows_of((self.d / "covcmp/bins-own.tsv").read_bytes())
        self.assertEqual([q["short_without"] == "yes" for q in rows], [q["coverage"] == "low" for q in first])
        was = [int(q["cell"]) for q in first if q["coverage"] == "low"]
        self.assertEqual(r["without_the_scaling_and_these_terms"]["which"], was)
        self.assertTrue(0 < r["short"] < len(was) and not r["same_list"], "the made-up world doesn't tell the two counts apart")
        self.assertIn("same pseudo-experiments", r["note"])

    def test_what_stops_it(self):
        def rows(column, change):
            head, *body = (self.d / "covcmp/bins-own.tsv").read_text().splitlines()
            at, line = head.split("\t").index(column), body[7].split("\t")
            line[at] = change(line[at])
            p = self.d / f"single-{column}.tsv"
            p.write_text("\n".join([head, *body[:7], "\t".join(line), *body[8:]]) + "\n")
            return {"bins": self.pin(p)}
        real = J.shares
        for why, k in (("control 2: another bias at g18", {"pins": rows("g18_bias", lambda x: repr(float(x) * (1 + 1e-6)))}),
                       ("another covered count at ar23", {"pins": rows("ar23_covered", lambda x: str(int(x) + 1))}),
                       ("another coverage target at g18", {"pins": rows("g18_target", lambda x: repr(float(x) + 0.2))}),
                       ("another list of bins", {"pins": rows("coverage", lambda x: "low" if x == "not low" else "not low")}),
                       ("cannot be read", {"central139": self.d / "nowhere"})):
            with self.subTest(why):
                rc, log = self.go("no", **k)
                self.assertEqual((rc, log.count("\n")), (3, 1), log)
                self.assertRegex(log, "^STOP .*" + why)
                self.assertFalse((self.d / "no").exists())
        with mock.patch.object(J, "shares", lambda a, b: real(a, b) * (1 + 1e-9)):
            self.assertRegex(self.go("no")[1], "^STOP control 4")
        with mock.patch.object(S, "count", side_effect=ZeroDivisionError("a value 123")):
            log = self.go("no")[1]
            self.assertRegex(log, "^STOP ZeroDivisionError at ")
            self.assertNotIn("123", log)


if __name__ == "__main__":
    unittest.main()
