"""JOINT205-139's reading program (joint205_139.py) on the muon step's made-up world, with 230 replicas per tune and a second set of variations.

    python3 -B nd-unfolding/tests/test_joint205_139.py

``Numbers`` compares every printed number with a second calculation by plain sums; ``Stops`` changes one input at a time; ``Rules`` needs no files.
"""
from __future__ import annotations

import contextlib
import copy
import csv
import io
import json
import math
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parent))
import test_muon139 as M  # noqa: E402
from test_ll5d139 import bd, digest, fake_pins, ll5d, ll5d_b, sa  # noqa: E402
import class_stat139  # noqa: E402
import joint205_139 as J  # noqa: E402
import v2_f2d_grade  # noqa: E402

v, run, tc = M.v, M.run, M.tc
N_ALL, TOLD = 230, "the values are only in the files"
G = ("first", "own", "new")
READ_MEMBER = J.muon139.read_member


class World(M.Muon):
    test_the_bins_are_a_second_calculations = test_refusals_before_and_after_the_reading = test_a_file_of_another_definition_or_product_refuses = None
    own = False                                                     # which variations ``bins`` gives

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        assert cls("args").go("muon-step") == 0
        for p in (mock.patch.object(J, "N_OLD", M.N_STAT), mock.patch.object(J, "N_ALL", N_ALL), mock.patch.object(J, "N_VECTORS", 20_000), mock.patch.object(J, "N_MATRICES", 5),
                  mock.patch.object(J, "N_ERRORS", 400), mock.patch.object(v, "SPARE_REPLICAS", 10), mock.patch.object(run, "git", lambda *a: ["0" * 40] if a[0] == "rev-parse" else []),
                  mock.patch.object(J.e139, "class_proof", lambda p: {"pass": True}), mock.patch.object(J.e139, "load", lambda p: ({}, {"pass": True})),
                  mock.patch.object(J.e139, "loaded", lambda m: {"pass": True})):
            cls.enterClassContext(p)
        cls.first_class = cls.d / "muon-step-class-verdict.json"
        cls.own_group()
        cls.new_group()
        cls.good = cls("args").step("prepare", "prepared")
        assert cls.good[0] == 0, cls.good[1]

    def args(self):
        """(so that the class can be made before a test runs)"""

    @classmethod
    def own_group(cls):
        """Every variation made again; the other files are the same ones."""
        made, doc = tc.Made(77), json.loads(cls.first_class.read_text())
        for k in ("unfolds", "unions"):
            (cls.d / f"own-{k}").mkdir()
        for n in doc["products"]:
            stem, side = n[:-len(".npz")], n.replace(".npz", ".union.npz")
            if "_block_" not in n:
                os.link(cls.d / "unfolds" / n, cls.d / "own-unfolds" / n)
                if (cls.d / "unions" / side).exists():
                    os.link(cls.d / "unions" / side, cls.d / "own-unions" / side)
                continue
            _, t, _, item = stem.split("_", 3)
            h = cls.hist[f"own:{stem}"] = {"X": made(0.02), "T": made(0.01)}
            two = cls.pair(stem, h, {"schema": "ll5d-b/1", "truth": t, "role": "block", "item": item, "input_npz_sha256": cls.npz139})
            doc["products"][n], doc["unions"][n] = cls.write(cls.d / "own-unfolds" / n, two["product"]), cls.write(cls.d / "own-unions" / side, two["union"])
        cls.own_doc = {**doc, "own_weights": {"old_class_sha256": digest(cls.first_class)}}
        cls.own_class = cls.d / "own-class.json"
        cls.own_class.write_text(json.dumps(cls.own_doc))
        old, cls.own = cls.A, True
        cls.readout()
        cls.A, cls.own_A, cls.own = old, cls.A, False
        cls.own_readout = cls.d / "own-readout.json"
        cls.own_readout.write_text(json.dumps({"schema": M.rd.SCHEMA, "step": "readout", "verdict": "DONE", "class_verdict_sha256": digest(cls.own_class), "A": cls.own_A}))

    @classmethod
    def new_group(cls):
        """The replicas above the old ones. Only their bins are kept in memory."""
        made, cls.kept = tc.Made(99), {}
        doc = {"schema": class_stat139.SCHEMA, "definition": "139", "verdict": "PASS", "failed": [], "main_class_sha256": digest(cls.first_class), "controls_equal": 8, "products": {}, "unions": {}}
        for t in ll5d.TRUTHS:
            for i in range(M.N_STAT + 1, N_ALL + 1):
                n = ll5d_b.product_name(t, "stat", str(i))
                stem = n[:-len(".npz")]
                cls.hist[stem] = {"X": made(0.02)}
                meta = {"schema": "ll5d-b/1", "truth": t, "role": "stat", "item": str(i), "stat_seed": bd.STAT_SEED[t], "bootstrap_seed": i, "jitter_seed": 100 + i, "input_npz_sha256": cls.npz139}
                two = cls.pair(stem, cls.hist[stem], meta)
                doc["products"][n], doc["unions"][n] = cls.write(cls.d / "new-unfolds" / n, two["product"]), cls.write(cls.d / "new-unions" / f"{stem}.union.npz", two["union"])
                cls.kept[stem] = cls.bins(stem, "own")
                del cls.hist[stem]
        cls.new_doc, cls.new_class = doc, cls.d / "new-class.json"
        cls.new_class.write_text(json.dumps(doc))

    @classmethod
    def ll5d_member(cls, made, t, role, item):
        """The old replicas' headers carry their seeds."""
        super().ll5d_member(made, t, role, item)
        if role == "stat":
            n = ll5d_b.product_name(t, role, item)
            two = cls.pair(n[:-len(".npz")], cls.hist[n[:-len(".npz")]], {**J.c139.expected_meta({"truth": t, "role": role, "item": item}), "input_npz_sha256": cls.npz139})
            cls.verdict["products"][n], cls.verdict["unions"][n] = cls.write(cls.d / "unfolds" / n, two["product"]), cls.write(cls.d / "unions" / n.replace(".npz", ".union.npz"), two["union"])

    @classmethod
    def bins(cls, name, where, key="X"):
        if name in getattr(cls, "kept", {}):
            return cls.kept[name]
        return super().bins(f"own:{name}" if cls.own and "_block_" in name else name, where, key)

    def second(self, t, weights, n_stat, where="own"):
        """X, T, the values after the two steps and the covariance, by the muon test's plain sums."""
        with mock.patch.object(type(self), "own", weights == "own"), mock.patch.object(M, "N_STAT", n_stat):
            return self.by_hand(t, where)

    def step(self, step, out, pins=None, **change):
        """The program from its command line. ``change``: another file in place of one of the inputs. Returns the exit code and what was printed."""
        f = {"data-files": self.d / "muon-step-data-files.json", "first-class": self.first_class, "own-class": self.own_class, "new-class": self.new_class}
        if step == "read":
            f |= {"prepared": self.d / "prepared" / "prepare.json", "first-readout": self.d / "muon-step-readout.json", "own-readout": self.own_readout, "first-table": self.d / "muon-step" / "muon-own.tsv"}
        f.update({k.replace("_", "-"): p for k, p in change.items()})
        a = {"producer-repo": self.d, "root": self.d / "root", "assembly": self.asm, "out": self.d / out, "expect-pins-sha256": "0" * 64,
             "first-unfolds": self.d / "unfolds", "first-unions": self.d / "unions", **{f"{g}-{k}": self.d / f"{g}-{k}" for g in G[1:] for k in ("unfolds", "unions")},
             **f, **{f"expect-{k}-sha256": digest(p) for k, p in f.items()}}
        with mock.patch.object(bd, "read_pins", lambda path: {**(pins or self.pins), "sha256": "0" * 64}), contextlib.redirect_stdout(io.StringIO()) as log:
            rc = J.main([step, *(str(x) for k, p in a.items() for x in (f"--{k}", p))])
        return rc, log.getvalue()

    def changed(self, name, doc):
        p = self.d / f"changed-{name}.json"
        p.write_text(json.dumps(doc))
        return p


class Numbers(World):
    def test_every_number_against_a_second_calculation(self):
        rc, log = self.step("read", "read")
        self.assertEqual(rc, 0, log)
        for text in (log, self.good[1]):                            # nothing but checksums on the screen
            self.assertEqual([len(x.split()[0]) for x in text.splitlines()[:-1]], [64] * 3)
            self.assertIn(TOLD, text)
        before, d = (json.loads((self.d / p).read_text()) for p in ("prepared/prepare.json", "read/read.json"))
        record = json.loads((self.d / "prepared" / "record.json").read_text())
        self.assertFalse([k for k in record["inputs_sha256"] if "_toy_" in k])
        self.assertTrue([k for k in json.loads((self.d / "read" / "record.json").read_text())["inputs_sha256"] if "_toy_" in k])
        self.assertEqual({n: digest(self.d / "prepared" / n) for n in ("prepare.json", "covariances.npz")}, record["outputs_sha256"])
        z = np.load(self.d / "prepared" / "covariances.npz")
        with open(self.d / "read" / "single-bins.tsv") as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
        self.assertEqual([int(r["cell"]) for r in rows], self.cells.tolist())
        some = ~np.isin(self.cells, [12, 13, 14, 15, 29, 30, 31])   # section 5, point 2, by hand: pT row 0 with columns 12-15, row 1 with 13-15
        self.assertEqual(some.sum(), 198)
        self.w = J.load(self.space(), bd.modules(), self.p, toys=False)
        for t in ll5d.TRUTHS:
            for g in ("own", "first"):
                X, T, hat, C = self.second(t, g, N_ALL)
                for keep, k in ((np.ones(205, bool), 205), (some, 198)):
                    c, e = C[np.ix_(keep, keep)], (hat - T)[:, keep]
                    name, chi2 = f"{g}-{k}", np.einsum("ij,jk,ik->i", e, np.linalg.inv(c), e)
                    np.testing.assert_allclose(z[f"{t}/{name}"], c, rtol=1e-8, atol=1e-12 * c.max())
                    got, cut = d["counts"][t][name], v.null.chi2_ppf(v.null.P0, k)
                    self.assertEqual((got["covered"], got["of"]), (int((chi2 <= cut).sum()), M.N_TOYS))
                    self.assertAlmostEqual(got["mean_chi2_per_bin"], chi2.mean() / k, delta=1e-6 * chi2.mean() / k)
                    f = (N_ALL - k - 2) / (N_ALL - 1)
                    np.testing.assert_allclose(got["hartlap"]["chi2"], f * chi2, rtol=1e-6)
                    self.assertEqual((got["hartlap"]["factor"], got["hartlap"]["covered"]), (f, int((f * chi2 <= cut).sum())))
                    p, q = before["tunes"][t][name]["target"], got["target"]
                    self.assertEqual((p["seed"], p["vectors"], p["joint"], p["joint_used"]), (J.SEEDS[t, k], 20_000, q, got["target_used"]))
                    self.assertAlmostEqual(p["joint_used"], q - 3 * np.sqrt(q * (1 - q) / 20_000), delta=1e-12)
                    self.assertTrue(0.6 < q < 0.8)
            col = lambda k: np.array([float(r[f"{t}_{k}"]) for r in rows])  # noqa: B023,E731
            for g, n, end in (("own", N_ALL, ""), ("first", M.N_STAT, "_27_december")):
                X, T, hat, C = self.second(t, g, n)
                m = T.mean(axis=0)
                np.testing.assert_allclose(col("sigma" + end), np.sqrt(np.diag(C)) / m, rtol=1e-9)
                np.testing.assert_array_equal(col("covered" + end), (np.abs(hat - T) <= np.sqrt(np.diag(C))).sum(axis=0))
            np.testing.assert_allclose(col("bias"), (X - T).mean(axis=0) / m, rtol=1e-9, atol=1e-14)
            np.testing.assert_allclose(col("spread"), (hat - T).std(axis=0, ddof=1) / m, rtol=1e-9)
            x = d["counts"][t]["own-205"]
            self.assertEqual(d["low"][t], bool(v.null.binom_cdf(x["covered"], 300, x["target_used"]) < 0.025))
            self.noise(t, before["noise"][t], d["beside_no_verdict"]["noise_tail"][t], x["covered"])
        self.assertEqual(d["outcome"], "low" if True in d["low"].values() else "not low")
        self.assertEqual(d["prepared_sha256"], digest(self.d / "prepared" / "prepare.json"))
        self.assertEqual(set(d["controls"]["4"].values()), {"equal to the readout"})
        self.assertEqual(len(d["controls"]["4"]), 4)

    def noise(self, t, frozen, tail, covered):
        """V2-F2D 4.3 written out: child 1 draws the matrices, child 2 the errors."""
        at = J.covariance(t, "own", range(1, N_ALL + 1), "own", np.ones(205, bool), self.w, bd.modules(), v)
        S = at["blocks"]["stat"]
        _, a, b = (np.random.default_rng(c) for c in np.random.SeedSequence(entropy=[J.SEEDS[t, 205], 0, 1]).spawn(3))
        lam, V = np.linalg.eigh(S)
        keep, q = lam > 0, []
        for _ in range(5):
            Y = a.standard_normal((N_ALL, keep.sum())) @ (V[:, keep] * np.sqrt(lam[keep])).T
            Y = Y - Y.mean(axis=0)
            c = at["C"] - S + Y.T @ Y / (N_ALL - 1)
            e = np.asarray(v.null.simulate(at["laws"], at["gauss"], 400, b), float)
            q.append(np.mean(np.einsum("ij,jk,ik->i", e, np.linalg.inv(c), e) <= v.null.chi2_ppf(v.null.P0, 205)))
        np.testing.assert_allclose(frozen["q"], q, atol=1e-12)
        self.assertEqual((frozen["matrices"], frozen["passed_the_conditions"], frozen["vectors_per_matrix"], frozen["replicas"]), (5, 5, 400, N_ALL))
        p = np.array([v.null.binom_cdf(covered, M.N_TOYS, x) for x in q])
        self.assertAlmostEqual(tail["tail"], p.mean(), delta=1e-9)
        self.assertAlmostEqual(tail["se"], p.std(ddof=1) / np.sqrt(5), delta=1e-9)

    def space(self):
        """The arguments as ``load`` takes them, and LL5D's constants bound as in the run."""
        self.p = J.programs()
        self.enterContext(bd.bound("muon", self.pins))
        s = J.argparse.Namespace(root=self.d / "root", assembly=self.asm, data_files=self.d / "muon-step-data-files.json")
        for g, c in zip(G, (self.first_class, self.own_class, self.new_class)):
            for k in ("unfolds", "unions"):
                setattr(s, f"{g}_{k}", self.d / (k if g == "first" else f"{g}-{k}"))
            setattr(s, f"{g}_class", c)
            setattr(s, f"expect_{g}_class_sha256", digest(c))
        s.expect_data_files_sha256 = digest(s.data_files)
        return s


class Stops(World):
    """One input changed at a time. Files that were read before are not read again."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        known = {}

        def once(name, e, files, place, v_, scale=None):
            k = (name, e["product"][1], e["union"][1], json.dumps(e["says"], sort_keys=True))
            if k not in known:
                known[k] = READ_MEMBER(name, e, files, place, v_, scale)
            return known[k]
        cls.enterClassContext(mock.patch.object(J.muon139, "read_member", once))

    def stops(self, why, step="prepare", **kw):
        rc, log = self.step(step, "stopped", **kw)
        self.assertEqual(rc, 3, log)
        self.assertRegex(log, why)
        self.assertEqual(len(log.splitlines()), 1)
        self.assertFalse((self.d / "stopped").exists())

    def test_the_new_replicas(self):
        x = self.new_doc
        self.stops("not a PASS beside this main run", new_class=self.changed("a", {**x, "verdict": "FAIL"}))
        self.stops("not a PASS beside this main run", new_class=self.changed("a", {**x, "failed": ["x"]}))
        self.stops("not a PASS beside this main run", new_class=self.changed("a", {**x, "main_class_sha256": "0" * 64}))
        self.stops("control 2", new_class=self.changed("a", {**x, "controls_equal": 7}))
        for k in ("products", "unions"):
            y = copy.deepcopy(x)
            y[k].pop("ll5d_ar23_stat_40.npz")
            self.stops("control 5", new_class=self.changed("a", y))
        y = copy.deepcopy(x)                                         # one replica twice, under two numbers
        for k in ("products", "unions"):
            y[k]["ll5d_g18_stat_41.npz"] = y[k]["ll5d_g18_stat_40.npz"]
        self.stops("control 1", new_class=self.changed("a", y))
        with mock.patch.dict(bd.STAT_SEED, {"g18": 1}):
            self.stops("ll5d_g18_stat_1: its header has other values of .'stat_seed'")          # the old replicas' seeds are checked too

    def test_the_two_weightings(self):
        first = json.loads(self.first_class.read_text())
        self.stops("not made from this main run", own_class=self.changed("b", {**self.own_doc, "own_weights": {"old_class_sha256": "0" * 64}}))
        both = self.changed("b", {**first, "own_weights": {"old_class_sha256": digest(self.first_class)}})
        with mock.patch.object(J, "group", lambda a, g, f=J.group: SimpleNamespace(**{**vars(f(a, g)), "unfolds": self.d / "unfolds", "unions": self.d / "unions"})):
            self.stops("or don't differ", own_class=both)
            self.stops("not made from this main run", own_class=self.first_class)
        y = copy.deepcopy(self.own_doc)                              # another central's union file beside the same product
        y["unions"]["ll5d_g18_central_T.npz"] = "0" * 64
        self.stops("something else than the variations", own_class=self.changed("b", y))

    def test_the_second_step(self):
        d = json.loads((self.d / "prepared" / "prepare.json").read_text())
        folder = self.d / "other"
        folder.mkdir()

        def put(doc, **matrices):
            z = dict(np.load(self.d / "prepared" / "covariances.npz"))
            z.update({k.replace("__", "/").replace("_", "-"): x for k, x in matrices.items()})
            sha = tc.savez(folder / "covariances.npz", **z)[0]
            (folder / "prepare.json").write_text(json.dumps({**doc, "covariances_sha256": sha}))
            return folder / "prepare.json"
        self.stops("another one's", "read", prepared=put({**d, "step": "read"}))
        self.stops("another one's", "read", prepared=put({**d, "declaration_sha256": "0"}))
        self.stops("another one's", "read", prepared=put({**d, "classes_sha256": {**d["classes_sha256"], "new": "0"}}))
        C = np.load(self.d / "prepared" / "covariances.npz")["ar23/first-198"].copy()
        C[3, 4] += 1e-9 * np.sqrt(C[3, 3] * C[4, 4])
        self.stops("ar23: a covariance is not the prepared one", "read", prepared=put(d, ar23__first_198=C))
        e = copy.deepcopy(d)
        e["noise"]["g18"]["q"][2] += 1e-3
        self.stops("not the frozen ones", "read", prepared=put(e))
        for g, A, c in (("first", self.A, self.first_class), ("own", self.own_A, self.own_class)):
            A = copy.deepcopy(A)
            A["ar23"]["grade"]["counts"][3] += 1
            r = {"schema": M.rd.SCHEMA, "step": "readout", "verdict": "DONE", "class_verdict_sha256": digest(c), "A": A}
            self.stops(f"control 4: ar23: these functions don't give the {g} readout's", "read", **{f"{g}_readout": self.changed("c", r)})
            r["A"]["ar23"]["grade"]["counts"][3] -= 1
            r["A"]["g18"]["grade"]["joint_count"] += 1
            self.stops(f"control 4: g18: these functions don't give the {g} readout's", "read", **{f"{g}_readout": self.changed("c", r)})
            self.stops(f"control 4: the {g} readout is not the finished one", "read", **{f"{g}_readout": self.changed("c", {**r, "class_verdict_sha256": "0"})})
        t = (self.d / "muon-step" / "muon-own.tsv").read_text().splitlines()
        cells = t[5].split("\t")
        cells[t[0].split("\t").index("ar23_covered")] = "99"
        (self.d / "table.tsv").write_text("\n".join([*t[:5], "\t".join(cells), *t[6:]]) + "\n")
        self.stops("ar23: the single bins of 27 December don't come back", "read", first_table=self.d / "table.tsv")

    def test_a_matrix_that_fails_a_condition_has_no_count(self):
        with mock.patch.object(v, "SPARE_REPLICAS", 24):             # 230 - 205 - 2 = 23, and 30 for 198 bins
            rc, log = self.step("prepare", "short")
            self.assertEqual(rc, 0, log)
            d = json.loads((self.d / "short" / "prepare.json").read_text())
            self.assertEqual((d["noise"], d["tunes"]["g18"]["own-205"]["target"]), ({}, None))
            rc, log = self.step("read", "short-read", prepared=self.d / "short" / "prepare.json")
            self.assertEqual(rc, 0, log)
        d = json.loads((self.d / "short-read" / "read.json").read_text())
        self.assertEqual((d["outcome"], d["low"], d["beside_no_verdict"]["noise_tail"]), ("not evaluated", {"g18": None, "ar23": None}, {}))
        self.assertIsNone(d["counts"]["g18"]["own-205"]["covered"])
        self.assertIsNotNone(d["counts"]["g18"]["own-198"]["covered"])

    def test_the_output_is_all_or_nothing(self):
        calls = []
        with mock.patch.object(J, "open", lambda p, m="r", f=open: calls.append(p) or (f(p, m) if len(calls) < 3 else (_ for _ in ()).throw(OSError("full"))), create=True):
            self.stops("OSError")
        self.assertEqual(len(calls), 3)
        rc, log = self.step("prepare", "prepared")
        self.assertEqual(rc, 3)
        self.assertIn("exists", log)

    def test_the_declared_numbers(self):
        self.assertEqual(J.DECLARATION_SHA256, "0bb1f357185b1023174090a7a974bfca2f218a4f1ce985a5434a2c87e0738f50")
        self.assertEqual(J.SEEDS, {("g18", 205): 4851110, ("ar23", 205): 4851210, ("g18", 198): 4851120, ("ar23", 198): 4851220})


class Rules(unittest.TestCase):
    def test_the_defaults_outside_the_made_up_world(self):
        self.assertEqual((J.N_OLD, J.N_ALL, J.N_CONTROLS, J.N_VECTORS, J.N_MATRICES, J.N_ERRORS, J.ALPHA), (50, 2000, 8, 2_000_000, 1000, 20_000, 0.025))
        self.assertEqual((v.SPARE_REPLICAS, v.N_PSEUDO, v.null.SE_MARGIN), (30, 300, 3))
        self.assertEqual((J.SCHEMA_NEW, 2 * len(class_stat139.stat139.CONTROLS)), (class_stat139.SCHEMA, J.N_CONTROLS))

    def test_the_outcome(self):
        for low, says in (((True, False), "low"), ((False, True), "low"), ((False, False), "not low"), ((None, True), "low"), ((None, False), "not evaluated"), ((None, None), "not evaluated")):
            self.assertEqual(J.outcome(dict(zip(("g18", "ar23"), low))), says)

    def test_the_rule_uses_the_lowered_target(self):
        x = {"covered": 190, "target": 0.70, "target_used": 0.68}
        self.assertEqual((J.low_at(x, v), J.low_at({**x, "target_used": 0.70}, v), J.low_at({**x, "covered": None}, v)), (False, True, None))

    def test_the_noise_contents_and_their_tail(self):
        """Six bins and 40 replicas, where the contents lie well between 0 and 1. By hand: child 1 draws the matrices, child 2 the errors."""
        rng, k, n = np.random.default_rng(8), 6, 40
        shift, c = rng.normal(size=k), 5 + rng.random(k)
        laws = [v.null.Discrete.two_point(2 * shift)]
        blocks = {"stat": np.cov(rng.normal(size=(n, k)), rowvar=False), "normalization": 0.1 * np.outer(c, c), "model": 0.3 * np.outer(c[::-1], c[::-1])}
        at = {"blocks": blocks, "laws": laws, "C": sum(blocks.values()) + np.outer(shift, shift), "n_stat": n}
        with mock.patch.object(J, "N_MATRICES", 30), mock.patch.object(J, "N_ERRORS", 500):
            got = J.noise(at, 77, SimpleNamespace(f2d=v2_f2d_grade, v=v))
            for name in blocks:                                       # a part that is missing stops the run
                with self.assertRaises(Exception):
                    J.noise({**at, "blocks": {**blocks, name: 0 * blocks[name]}}, 77, SimpleNamespace(f2d=v2_f2d_grade, v=v))
        _, a, b = (np.random.default_rng(s) for s in np.random.SeedSequence(entropy=[77, 0, 1]).spawn(3))
        lam, V = np.linalg.eigh(blocks["stat"])
        q = []
        for _ in range(30):
            Y = a.standard_normal((n, k)) @ (V * np.sqrt(lam)).T
            C = at["C"] - blocks["stat"] + np.cov(Y, rowvar=False)
            e = v.null.simulate(laws, at["C"] - np.outer(shift, shift), 500, b)
            q.append(np.mean(np.einsum("ij,jk,ik->i", e, np.linalg.inv(C), e) <= v.null.chi2_ppf(v.null.P0, k)))
        np.testing.assert_allclose(got["q"], q, atol=0.0021)          # one vector of 500 may lie on the limit
        self.assertTrue(0.3 < min(q) < max(q) < 0.9 and len(set(q)) > 10)
        q[3] = np.nan
        frozen = {"q": [None if np.isnan(x) else x for x in q], "sha256_of_the_1000_values": J.hashlib.sha256(np.array(q).tobytes()).hexdigest()}
        t = J.noise_tail(frozen, {"covered": 190, "of": 300}, SimpleNamespace(f2d=v2_f2d_grade))
        p = np.array([sum(math.comb(300, i) * x ** i * (1 - x) ** (300 - i) for i in range(191)) for x in q if x == x])
        self.assertAlmostEqual(t["tail"], p.mean(), delta=1e-9)
        self.assertAlmostEqual(t["se"], p.std(ddof=1) / np.sqrt(29), delta=1e-9)
        self.assertEqual((t["matrices"], t["of"]), (29, 30))

    def test_the_limit_and_control_6(self):
        p = v.null.P0
        self.assertEqual([J.is_low(k, p, v) for k in (187, 188, 189)], [True, True, False])
        c = J.control6(v)
        self.assertTrue(172 < c["covered"] < 238 and c["covered_with_a_shift"] < 100)

    def test_the_hartlap_factor(self):
        rng = np.random.default_rng(3)
        x = J.joint_count(rng.normal(size=(300, 205)), np.eye(205), v, 2000)
        self.assertEqual(x["hartlap"]["factor"], 1793 / 1999)
        self.assertGreater(x["hartlap"]["covered"], x["covered"])

    def test_the_same_matrix(self):
        A = np.diag([1.0, 4.0])
        for d, says in ((0, True), (1e-13, True), (1e-11, False), (np.nan, False)):
            self.assertEqual(J.same_matrix(A, A + np.array([[0, d], [d, 0]])), says)
        self.assertFalse(J.same_matrix(A, np.eye(3)))


if __name__ == "__main__":
    unittest.main()
