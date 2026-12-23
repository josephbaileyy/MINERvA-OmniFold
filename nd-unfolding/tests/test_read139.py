"""LL5D-139's null and final reading (read139.py) over made-up products: 1,060 small files on a toy grid, no real input, no unfold.

    python3 -B nd-unfolding/tests/test_read139.py
"""
from __future__ import annotations

import contextlib
import copy
import functools
import hashlib
import io
import json
import re
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(Path(__file__).resolve().parent))
import test_ll5d139 as t1  # noqa: E402
from test_ll5d139 import bd, digest, fs, ll5d, ll5d_b, mc, run139, sa, tb  # noqa: E402
import read139 as rd  # noqa: E402

fn = ll5d_b.fn
N_SMALL = 20_000


def class_verdict(path: Path, unfolds: Path, **change) -> tuple[str, str]:
    prod = {p.name: digest(p) for p in sorted(unfolds.glob("ll5d_*.npz"))}
    path.write_text(json.dumps({"schema": rd.SCHEMA_CLASS, "definition": "139", "verdict": "PASS", "failed": [], "products": prod,
                                "unions": dict(prod), **change}))
    return str(path), digest(path)


class Reading(t1.Chain139):
    """null for each tune, then the one readout, through run139's own dispatch."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.unf = cls.d139 / "unfolds"
        cls.unf.mkdir()
        cls.done: dict = {}
        (cls.d139 / "definition.json").write_text("{}")                # the map itself is the toy world's
        cls.groups = t1.toys.interaction_groups(cls.w.bank)
        cls.flux_p = np.random.default_rng(6).uniform(0.5, 1.5, 100)
        cls.flux_p /= cls.flux_p.sum()

    def setUp(self):
        super().setUp()
        small = mock.patch.object(fn, "null_contents", functools.partial(fn.null_contents, n_mc=N_SMALL))
        small.start()
        self.ps.append(small)
        if not self.done:
            self.make()

    def make(self):
        d = self.done
        with bd.bound("walls", self.pins139):
            for k, t in enumerate(ll5d.TRUTHS):
                tb.synthetic_products(self, self.unf, t, seed=k, toy_bias=0.01 * k)
                shutil.copy(self.unf / ll5d_b.product_name(t, "central", "T"), self.unf / ll5d_b.product_name(t, "clipmean", "all"))
            for c in ll5d_b.CONTROLS:
                shutil.copy(self.unf / ll5d_b.product_name("g18", "central", "T"), self.unf / ll5d_b.product_name("data", "control", c))
        d["class"] = class_verdict(self.d139 / "class.json", self.unf)
        z = np.zeros(16)
        d["clip"] = self.d139 / "clipcheck.json"
        d["clip"].write_text(json.dumps({"evaluations": {e: {"unfold_shift": z.tolist(), "truth_shift": z.tolist()} for e in bd.EVALUATIONS}}))
        for t in ll5d.TRUTHS:
            d[f"gate_{t}"] = self.d139 / f"gate-{t}.json"
            d[f"gate_{t}"].write_text(json.dumps({"schema": "x", "step": "ll5d-gate", "truth": t, "verdict": "PASS", "record": {"b": {
                f"{t}/all": {"variance_ratio": {"option_1_clipped": [1.0] * 16}}}}}))
            d[f"null_{t}"] = self.d139 / f"null-{t}.json"
            self.assertEqual(self.run_step("null", self.null_args(t, d[f"null_{t}"])), 0)
        d["out"] = self.d139 / "readout.json"
        self.assertEqual(self.run_step("readout", self.read_args(d["out"])), 0)

    def world(self, out, cls=None):
        c = cls or self.done["class"]
        return ["--unfolds", str(self.unf), "--staged", str(self.d139), "--definition", str(self.d139 / "definition.json"), "--cmodel-json",
                str(self.cmodel), "--flux-constraint", str(self.w.constraint), "--out", str(out), "--class-verdict", c[0],
                "--expect-class-verdict-sha256", c[1]]

    def null_args(self, t, out, **kw):
        return ["--truth", t, *self.world(out, **kw)]

    def read_args(self, out, swap=None, **kw):
        f = {"clipcheck": self.done["clip"], **{f"{k}-{t}": self.done[f"{k}_{t}"] for k in ("null", "gate") for t in ll5d.TRUTHS}, **(swap or {})}
        return [*self.world(out, **kw), *(x for k, p in f.items() for x in (f"--{k}", str(p), f"--expect-{k}-sha256", digest(p)))]

    def run_step(self, step, args, pins=None):
        with bd.bound(step, pins or self.pins139, cresp=self.cresp) as rec, contextlib.redirect_stdout(io.StringIO()) as o:
            rc = run139.dispatch(step, args, rec["pins"])
        self.assertNotRegex(o.getvalue(), r"\d\.\d")
        return rc

    def record(self):
        return json.loads(self.done["out"].read_text())

    def by_hand(self, t):
        """A's and B's covariances and errors, written out again from the products."""
        x = lambda r, i, k="xsec_flat": self.U @ np.load(self.unf / f"ll5d_{t}_{r}_{i}.npz")[k]  # noqa: E731
        X_T, a = x("central", "T"), self.asm_doc
        w = sa.flux_weights(self.w.constraint)
        C, predicted = np.zeros((16, 16)), np.zeros(16)
        for band, n in sa.EXPECT.items():
            X, p = np.array([x("block", f"{band}_{i}") for i in range(n)]), (w / w.sum() if band == sa.FLUX else np.full(n, 1 / n))
            D = X - p @ X
            predicted -= p @ X - X_T
            C += (D * p[:, None]).T @ D
        drawn = C + np.cov(np.array([x("stat", i) for i in range(1, 51)]), rowvar=False)
        lat = {}
        for b in sa.LATERAL_BANDS:
            B = a["blocks"][f"lat:{b}"]
            k = int(np.argmax(np.diag(B)))
            lat[b] = B[:, k] / np.sqrt(B[k, k]) * X_T / a["f"]
        C_e = drawn + sum(np.outer(v, v) for v in lat.values()) + np.outer(0.014 * X_T, 0.014 * X_T)
        C_m = sum(np.outer(s * X_T, s * X_T) for s in a["S"].values())
        raw, E = [], []
        for s in bd.TOY_SEEDS[t]:
            z = np.load(self.unf / f"ll5d_{t}_toy_all_{s}.npz")
            d, X, T = json.loads(str(z["meta"]))["draw"], self.U @ z["xsec_flat"], self.U @ z["xtrue_flat"]
            raw.append(X - T)
            E.append((X + sum(d["lateral_s"][b] * lat[b] for b in lat)) * (1 + 0.014 * d["normalization_z"]) - T)
        lam, V = np.linalg.eigh(C_e)
        phi = np.repeat(rd.CARRIED, (4, 4, 8))[::-1]                          # eigh is ascending
        C_B = (V * lam * phi) @ V.T + C_m
        return {"C_T": C_e + C_m, "C_B": C_B, "E": np.array(E), "raw": np.array(raw), "drawn": drawn, "predicted": predicted}

    def test_the_counts_are_a_second_calculations(self):
        rec = self.record()
        for t in ll5d.TRUTHS:
            h = self.by_hand(t)
            for C, got in ((h["C_T"], rec["A"][t]["grade"]), (h["C_B"], rec["B"][t])):
                self.assertEqual(got["counts"], (np.abs(h["E"]) <= np.sqrt(np.diag(C))).sum(axis=0).tolist())
                chi2 = np.einsum("ij,jk,ik->i", h["E"], np.linalg.inv(C), h["E"])
                self.assertEqual(got["joint_count"], int((chi2 <= fn.chi2_ppf(fn.P0, 16)).sum()))
            m = h["E"].mean(axis=0)
            off = rec["beside_no_verdict"][t]["mean_offset"]
            np.testing.assert_allclose(off["per_cell"], m, rtol=1e-9)
            np.testing.assert_allclose(off["different_from_zero"]["value"], 300 * m @ np.linalg.inv(np.cov(h["E"], rowvar=False)) @ m, rtol=1e-8)
            np.testing.assert_allclose(off["size"]["value"], m @ np.linalg.inv(h["C_T"]) @ m, rtol=1e-8)
            np.testing.assert_allclose(off["size"]["from_the_noise_of_the_mean_alone"], np.trace(np.linalg.inv(h["C_T"]) @ np.cov(h["E"], rowvar=False)) / 300, rtol=1e-8)
            np.testing.assert_allclose(off["predicted_per_cell"], h["predicted"], atol=1e-10)

    def test_the_factors_are_a_second_calculations(self):
        rows, per = self.record()["C"]["rows"], {}
        for t in ll5d.TRUTHS:
            h = self.by_hand(t)
            lam, V = np.linalg.eigh(h["drawn"])
            v = (((h["raw"] - h["raw"].mean(axis=0)) @ V) ** 2).sum(axis=0) / 299 / lam
            per[t] = [v[::-1][s].mean() for s in (slice(0, 4), slice(4, 8), slice(8, 16))]
        for r, row in enumerate(rows):
            np.testing.assert_allclose([row["per_tune"][t] for t in ll5d.TRUTHS], [per[t][r] for t in ll5d.TRUTHS], rtol=1e-8)
            self.assertAlmostEqual(row["new"], (per["g18"][r] + per["ar23"][r]) / 2, places=8)
            self.assertEqual((row["status"], row["carried"]), ("measured", rd.CARRIED[r]))
            self.assertEqual(row["too_small"], row["new"] - rd.CARRIED[r] > 3 * row["se"])

    def test_b_has_no_rule_and_its_own_expectation(self):
        rec = self.record()
        for t in ll5d.TRUTHS:
            nl = json.loads(self.done[f"null_{t}"].read_text())["nulls"]
            self.assertEqual({k: nl[k]["seed"] for k in nl}, {"C_T": bd.NULL_SEED[f"{t}/all"], "C_T_minus_mec": bd.NULL_SEED[f"{t}/all"],
                                                             "B": bd.NULL_SEED_B[f"{t}/all"]})
            self.assertTrue(all(nl[k]["match_rel"] <= 1e-12 for k in nl))
            self.assertNotIn("thresholds", nl["B"])
            b = rec["B"][t]
            self.assertEqual((b["rule"], b["status"], b["expected_cell"]), (None, rd.CIRCULAR, nl["B"]["p_cell"]))
            self.assertFalse(re.search("flag|verdict|k_cell|k_joint", json.dumps(b)))
            self.assertNotEqual(b["expected_cell"], nl["C_T"]["p_cell"])

    def test_the_record_says_which_rows_apply(self):
        rec = self.record()
        self.assertEqual([r["row"] for r in rec["section_5"]], list(rd.ROWS))
        h = [r["holds"] for r in rec["section_5"]]
        self.assertNotEqual(h[0], h[1])
        self.assertNotEqual(h[2], h[3])
        for t in ll5d.TRUTHS:
            old = rec["beside_no_verdict"][t]["at_135"]
            self.assertEqual((len(old["counts"]), old["sha256"]), (16, rd.READOUT_135[t][1]))

    def refuses(self, step, args, why, pins=None):
        with self.assertRaisesRegex(Exception, why):
            self.run_step(step, args, pins)

    def test_nothing_is_read_before_the_class_verdict_passes(self):
        out = self.d139 / "no.json"
        good = json.loads(Path(self.done["class"][0]).read_text())
        name = ll5d_b.product_name("g18", "stat", "1")
        for k, edit in enumerate(({"verdict": "FAIL"}, {"failed": ["x"]}, {"schema": "ensemble-ll5d-class/1"}, {"definition": "135"},
                                  {"products": {n: v for n, v in good["products"].items() if n != name}}, {"unions": {}},
                                  {"products": {**good["products"], name: "0" * 64}})):
            c = class_verdict(self.d139 / f"class-{k}.json", self.unf, **edit)
            with mock.patch.object(ll5d_b, "setup", side_effect=AssertionError("read")):
                self.refuses("null", self.null_args("g18", out, cls=c), "not a PASS|declared members|class verdict's sha256")
                self.refuses("readout", self.read_args(out, cls=c), "not a PASS|declared members|class verdict's sha256")
        self.refuses("null", self.null_args("g18", out, cls=(self.done["class"][0], "0" * 64)), "not at the sha256")
        toy = self.unf / ll5d_b.product_name("ar23", "toy", f"all_{bd.TOY_SEEDS['ar23'][7]}")
        away = self.d139 / "away.npz"
        toy.rename(away)
        try:
            self.refuses("null", self.null_args("g18", out), "1 members are missing")
        finally:
            away.rename(toy)
        extra = self.unf / "ll5d_g18_toy_all_1.npz"
        extra.write_bytes(b"x")
        try:
            self.refuses("readout", self.read_args(out), "1 files are extra")
        finally:
            extra.unlink()
        self.assertFalse(out.exists())

    def test_the_readout_refuses_another_null_and_a_second_record(self):
        out, d = self.d139 / "no2.json", self.done
        self.refuses("readout", self.read_args(out, swap={"null-g18": d["null_ar23"]}), "g18: not a passing null")
        for k, edit in enumerate((lambda n: n.update(class_verdict_sha256="0"), lambda n: n.update(products_sha256="0"), lambda n: n.update(factors=[1, 1, 1]),
                                  lambda n: n["made_from"].update(U_sha256="0"), lambda n: n["nulls"]["C_T"].update(seed=1), lambda n: n["nulls"]["B"].update(seed=1))):
            n = json.loads(d["null_g18"].read_text())
            edit(n)
            p = self.d139 / f"bad-null-{k}.json"
            p.write_text(json.dumps(n))
            self.refuses("readout", self.read_args(out, swap={"null-g18": p}), "made from other files|another seed")
        pins = copy.deepcopy(self.pins139)
        pins["pins"]["cmodel_json"]["sha256"] = "1" * 64
        self.refuses("readout", self.read_args(out), "C_model file", pins)
        self.assertFalse(out.exists())
        self.refuses("readout", self.read_args(d["out"]), "exists")

    def test_a_covariance_that_fails_the_cholesky_rule_is_invalid_with_no_row(self):
        out = self.d139 / "invalid.json"
        with mock.patch.object(ll5d_b, "reading_rule", lambda chk: {"passes": False, "why": "x"}):
            self.assertEqual(self.run_step("readout", self.read_args(out)), rd.RC_INVALID)
        rec = json.loads(out.read_text())
        self.assertEqual(rec["verdict"], "INVALID")
        self.assertFalse({"B", "C", "section_5", "beside_no_verdict"} & set(rec))
        self.assertNotIn("grade", rec["A"]["g18"])


class Factors(unittest.TestCase):
    """The declaration's rule on made-up errors with a known spread."""

    def setUp(self):
        self.b5d = rd.load_b5d()

    def ens(self, scale, w=None, n=300, seed=1):
        w = np.logspace(0, -6, 16) if w is None else w
        Z = np.random.default_rng(seed).normal(size=(n, 16))
        Z = (Z - Z.mean(axis=0)) / Z.std(axis=0, ddof=1)                      # each mode's variance is exactly 1
        return 5 + Z * np.sqrt(np.where(w > 0, w, 0) * np.repeat(scale, (4, 4, 8))), w, np.eye(16)

    def rows(self, a, b):
        return rd.factors({"g18": a, "ar23": b}, self.b5d)["rows"]

    def test_the_value_is_the_variance_ratio_and_the_mean_does_not_enter(self):
        r = self.rows(self.ens((1.0, 2.0, 3.0)), self.ens((1.2, 2.2, 3.2), seed=2))
        np.testing.assert_allclose([x["new"] for x in r], [1.1, 2.1, 3.1], rtol=1e-10)
        self.assertEqual([x["too_small"] for x in r], [False, True, False])

    def test_the_line_is_three_standard_errors_of_the_new_factor(self):
        with mock.patch.object(self.b5d, "bootstrap_se", lambda e, k: {0: 0.1, 1: 0.1, 2: 0.1}):
            for d, want in ((0.2999, False), (0.3001, True), (-1.0, False)):
                e = self.ens([c + d for c in rd.CARRIED])
                self.assertEqual([x["too_small"] for x in self.rows(e, e)], [want] * 3, d)

    def test_a_group_with_too_few_modes_is_named_or_not_measured(self):
        w = np.logspace(0, -6, 16)
        w[11:] = 0.0                                                          # three modes left in ranks 9-16
        r = self.rows(self.ens((1, 1, 9), w), self.ens((1, 1, 9)))
        self.assertEqual([x["status"] for x in r], ["measured", "measured", "measured at ar23 only"])
        self.assertAlmostEqual(r[2]["new"], 9.0)
        self.assertTrue(r[2]["too_small"])
        self.assertIsNone(r[2]["per_tune"]["g18"])
        r = self.rows(self.ens((1, 1, 9), w), self.ens((1, 1, 9), w))
        self.assertEqual((r[2]["status"], r[2]["new"], r[2]["too_small"]), ("not measured", None, None))


class Declared(unittest.TestCase):
    def test_the_words_and_numbers_are_the_declarations(self):
        text = t1.DECL.read_text()
        table = text.split("## 5. What follows")[1]
        for row in rd.ROWS:
            self.assertEqual(table.count(f"| {row} |"), 1, row)
        for f, name in zip(rd.CARRIED, ("ranks 1–4", "5–8", "9–16")):
            self.assertIn(f"{f} ({name})", text)
        for t in rd.AT_135:
            self.assertIn(f"| {t.upper()} | " + " | ".join(f"{x:.3f}" for x in rd.AT_135[t]) + " |", text)
        self.assertIn(rd.CIRCULAR, text)

    def test_which_rows_apply(self):
        A = lambda j, c: {t: {"grade": {"joint_flag": j and t == "ar23", "cell_flag": [c and i == 3 for i in range(16)], "counts": [200] * 16}}  # noqa: E731
                          for t in ("g18", "ar23")}
        C = lambda *s: {"rows": [{"ranks": r, "too_small": x, "status": "not measured" if x is None else "measured"} for r, x in zip(rd.RANKS, s)]}  # noqa: E731
        holds = lambda a, c: [r["holds"] for r in rd.rows_of_section_5(a, c)]  # noqa: E731
        self.assertEqual(holds(A(True, False), C(False, True, False)), [True, False, False, True, True, False])
        self.assertEqual(holds(A(False, True), C(False, False, None)), [False, True, True, False, False, True])
        self.assertEqual(holds(A(False, False), C(None, None, None)), [False, True, False, True, False, False])
        r = rd.rows_of_section_5(A(True, True), C(True, None, False))
        self.assertEqual((r[0]["tunes"], r[2]["cells"]["g18"], r[2]["lowest_fraction"]["g18"]), (["ar23"], ["R03"], 200 / 300))
        self.assertEqual((r[4]["factors"], r[4]["not_at_both"]), (["ranks 1-4"], {"ranks 5-8": "not measured"}))

    def test_the_reference_of_the_mean_offset(self):
        from scipy.stats import f
        self.assertAlmostEqual(rd.T2_MEAN, 16 * 299 / 282, places=2)
        self.assertAlmostEqual(rd.T2_95, 16 * 299 / 284 * f.ppf(0.95, 16, 284), places=1)

    def test_b_at_unit_factors_is_a(self):
        rng = np.random.default_rng(0)
        X = rng.normal(size=(8, 16))
        law = fn.Discrete.centred(X, np.full(8, 1 / 8))
        G = np.eye(16) * 0.3
        rm = {"laws": [("x", law, X)], "blocks": {"stat": G, "normalization": 0 * G}, "C_e": law.cov() + G, "C_model_abs": 0.1 * np.eye(16)}
        b5d = rd.load_b5d()
        with mock.patch.object(rd, "CARRIED", (1.0, 1.0, 1.0)):
            C, L = rd.scaled(rm, b5d, sa)
        np.testing.assert_allclose(C, rm["C_e"] + rm["C_model_abs"], atol=1e-14)
        C, L = rd.scaled(rm, b5d, sa)
        laws, gauss = rd.scaled_laws(rm, L, fn)
        self.assertLessEqual(fn.check_matched(laws, gauss, C), 1e-12)
        E = fn.simulate(laws, gauss, 200_000, np.random.default_rng(1))
        np.testing.assert_allclose(np.cov(E, rowvar=False), C, atol=0.05 * np.abs(C).max())


if __name__ == "__main__":
    unittest.main()
