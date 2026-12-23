#!/usr/bin/env python3
"""Tests for f0_ratio139.py on synthetic 5D predictions (no NERSC, no real npz), plus the committed-record checks.

    python3 -I -B test_f0_ratio139.py [-v]
"""
import contextlib
import copy
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "nd-unfolding"))
import f0_ratio139 as F  # noqa: E402
import s5e_deform  # noqa: E402

EDGES = [np.array([0.0, 0.2, 0.5, 1.0]), np.array([1.5, 4.0, 10.0]), np.array([0.0, 0.1, 0.25, 0.5, 1.0]),
         np.array([0.0, 0.4, 1.2]), np.array([0.0, 1.0, 1.6, 3.0])]
SHAPE = tuple(len(e) - 1 for e in EDGES)
LABEL = ("CVUniverse::GetEAvailableTrue (CVUniverse.h:361-374): gamma +E, pi+- +E-%r, pi0 +E, p +E-%r GeV over "
         "final-state particles")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_pred(path, x, mass=0.135, label=None, edges=EDGES, extra_meta=None, w2=None):
    meta = {"definitions": {"eavail": label if label is not None else LABEL % (mass, 0.93827)}, **(extra_meta or {})}
    np.savez(path, xsec_flat=np.asarray(x, float).reshape(-1),
             sumw2_flat=np.zeros(np.size(x)) if w2 is None else np.asarray(w2, float).reshape(-1),
             **{f"edges_{a}": e for a, e in zip(F.AXES, edges)}, shape=np.asarray([len(e) - 1 for e in edges]),
             meta_json=np.asarray(json.dumps(meta)))
    return Path(path)


def write_grid(path, edges=EDGES):
    np.savez(path, nedges=np.int64(len(edges)), **{f"edges_{i}": e for i, e in enumerate(edges)})
    return Path(path)


def vol5():
    v = np.ones(SHAPE)
    for a in range(5):
        v = v * np.diff(EDGES[a]).reshape([-1 if i == a else 1 for i in range(5)])
    return v


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.d = Path(self.td.name)
        rng = np.random.default_rng(7)
        self.xn = rng.uniform(0.5, 2.0, SHAPE)
        self.xd = rng.uniform(0.5, 2.0, SHAPE)
        self.grid = write_grid(self.d / "grid.npz")
        self._in135 = F.in135
        self.fake135 = {}
        F.in135 = lambda: dict(self.fake135)

    def tearDown(self):
        F.in135 = self._in135
        self.td.cleanup()

    def pair(self, row, mass=0.135, xn=None, xd=None, **kw):
        n = write_pred(self.d / f"n{len(list(self.d.iterdir()))}.npz", self.xn if xn is None else xn, mass, **kw)
        d = write_pred(self.d / f"d{len(list(self.d.iterdir()))}.npz", self.xd if xd is None else xd, mass, **kw)
        self.fake135[F.ROWS[row]["num"]] = sha(n)
        self.fake135[F.ROWS[row]["den"]] = sha(d)
        return n, d

    def run_main(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = F.main(argv)
        return rc, buf.getvalue()

    def build(self, row, n, d, definition="135", receipt=None, out=None):
        out = out or self.d / f"out-{row}-{len(list(self.d.iterdir()))}.json"
        argv = ["build", "--row", row, "--definition", definition, "--numerator", str(n), "--denominator", str(d),
                "--grid-npz", str(self.grid), "--out", str(out)]
        if receipt is not None:
            argv += ["--order3-receipt", str(receipt)]
        rc, text = self.run_main(argv)
        return rc, text, out

    def receipt(self, rows, schema=F.RECEIPT_SCHEMA):
        p = self.d / f"receipt{len(list(self.d.iterdir()))}.json"
        p.write_text(json.dumps({"schema": schema, "tree": "/x/deploy",
                                 "products": [{"path": f"/ps/NEW/{rel}", "sha256": s, "bytes": 1} for rel, s in rows]}))
        return p


class Build(Base):
    def test_the_1d_kind_is_the_normalized_eavail_marginal_ratio(self):
        n, d = self.pair("W1")
        rc, text, out = self.build("W1", n, d)
        self.assertEqual(rc, 0, text)
        r = json.loads(out.read_text())
        mn = (self.xn * vol5()).sum(axis=(0, 1, 3, 4))
        md = (self.xd * vol5()).sum(axis=(0, 1, 3, 4))
        np.testing.assert_allclose(r["frac_numerator"], mn / mn.sum(), rtol=1e-14)
        np.testing.assert_allclose(r["shape_ratio"], (mn / mn.sum()) / (md / md.sum()), rtol=1e-14)
        self.assertEqual(r["schema"], "s5n-eavail-ratio/1")
        self.assertEqual(r["eavail_edges"], EDGES[2].tolist())
        self.assertEqual(r["eavail_definition"], {"name": "135", "mass_pi_pm_gev": 0.135})
        self.assertEqual((r["numerator"]["sha256"], r["denominator"]["sha256"]), (sha(n), sha(d)))
        self.assertIsNone(r["order3_receipt"])
        self.assertEqual(r["row"], "W1")

    def test_the_nd_kinds_go_through_ratio_from_contents(self):
        for row, keep in (("W2", (2, 4)), ("W3", (0, 1, 2))):
            with self.subTest(row=row):
                n, d = self.pair(row)
                rc, text, out = self.build(row, n, d)
                self.assertEqual(rc, 0, text)
                r = json.loads(out.read_text())
                other = tuple(a for a in range(5) if a not in keep)
                mn, md = ((x * vol5()).sum(axis=other) for x in (self.xn, self.xd))
                vk = np.ones(mn.shape)
                for i, a in enumerate(keep):
                    vk = vk * np.diff(EDGES[a]).reshape([-1 if j == i else 1 for j in range(len(keep))])
                rho, stats = s5e_deform.ratio_from_contents(mn / vk, md / vk, vk)
                np.testing.assert_allclose(r["shape_ratio"], rho.ravel(order="C"), rtol=1e-13)
                self.assertEqual(r["stats"], stats)
                self.assertEqual(r["axes"], list(keep))
                self.assertEqual(r["kind"], F.ROWS[row]["kind"])
                self.assertEqual([np.asarray(e) .tolist() for e in r["edges"]], [EDGES[a].tolist() for a in keep])

    def test_a_proportional_pair_gives_ratio_one(self):
        for row in ("W1", "W2", "W3", "GIBUU"):
            with self.subTest(row=row):
                n, d = self.pair(row, xn=3.0 * self.xd)
                rc, text, out = self.build(row, n, d)
                self.assertEqual(rc, 0, text)
                np.testing.assert_allclose(json.loads(out.read_text())["shape_ratio"], 1.0, rtol=1e-13)

    def test_the_consumers_read_the_output_unchanged(self):
        import s5n_pseudo
        gen = np.array([[0.1, 2.0, 0.05, 0.2, 0.5], [0.3, 5.0, 0.3, 1.0, 2.0], [0.9, 9.0, 0.7, 0.5, 1.2],
                        [-9999.0, -9999.0, -9999.0, -9999.0, -9999.0]])
        w = np.ones(len(gen))
        n, d = self.pair("W1")
        rc, text, out = self.build("W1", n, d)
        self.assertEqual(rc, 0, text)
        r = s5n_pseudo.eavail_ratio_weight(gen, EDGES, w, json.loads(out.read_text()), 1.0)
        self.assertEqual(r[3], 1.0)
        self.assertAlmostEqual(float((w[:3] * r[:3]).sum()), 3.0)
        for row in ("W2", "W3"):
            n, d = self.pair(row)
            rc, text, out = self.build(row, n, d)
            self.assertEqual(rc, 0, text)
            r = s5e_deform.ratio_weight(gen, EDGES, w, json.loads(out.read_text()), 1.0)
            self.assertEqual(r[3], 1.0)

    def test_a_non_positive_eavail_bin_stops_and_writes_nothing(self):
        for row in ("W1", "GIBUU"):
            for side in ("xn", "xd"):                      # the numerator alone, then the denominator alone
                with self.subTest(row=row, side=side):
                    x = getattr(self, side).copy()
                    x[:, :, 1, :, :] = 0.0
                    n, d = self.pair(row, **{side: x})
                    rc, text, out = self.build(row, n, d)
                    self.assertEqual(rc, 3, text)
                    self.assertIn("non-positive E_avail bin", text)
                    self.assertFalse(out.exists())

    def test_a_non_finite_marginal_or_ratio_stops_and_writes_nothing(self):
        for row in ("W1", "W2"):
            with self.subTest(row=row):
                xn = self.xn.copy()
                xn[2, 1, 3, 1, 2] = 1.7e308                # finite in the file; its cell volume is 1.68, so it overflows
                n, d = self.pair(row, xn=xn)
                rc, text, out = self.build(row, n, d)
                self.assertEqual(rc, 3, text)
                self.assertIn("a marginal content or its variance is not finite", text)
                self.assertFalse(out.exists())
        w2 = np.zeros(SHAPE)
        w2[2, 1, 3, 1, 2] = 1e308                          # only the variance overflows
        n = write_pred(self.d / "varn.npz", self.xn, w2=w2)
        d = write_pred(self.d / "vard.npz", self.xd)
        self.fake135.update({F.ROWS["W1"]["num"]: sha(n), F.ROWS["W1"]["den"]: sha(d)})
        rc, text, out = self.build("W1", n, d)
        self.assertEqual(rc, 3, text)
        self.assertIn("a marginal content or its variance is not finite", text)
        xn = self.xn * 1e6                                 # a positive E_avail bin whose fraction underflows to 0
        xn[:, :, 1, :, :] = 1e-322
        n, d = self.pair("W1", xn=xn)
        rc, text, out = self.build("W1", n, d)
        self.assertEqual(rc, 3, text)
        self.assertIn("the E_avail ratio is not finite and positive", text)
        xd = self.xd.copy()                                # finite positive marginals, a ratio that overflows
        xd[:, :, 1, :, :] = 1e-320
        n, d = self.pair("W1", xd=xd)
        rc, text, out = self.build("W1", n, d)
        self.assertEqual(rc, 3, text)
        self.assertIn("the E_avail ratio is not finite and positive", text)
        self.assertFalse(out.exists())

    def test_a_bad_sumw2_stops(self):
        for name, w2 in (("negative", -np.ones(SHAPE)), ("nan", np.full(SHAPE, np.nan)), ("inf", np.full(SHAPE, np.inf))):
            with self.subTest(name=name):
                n = write_pred(self.d / f"w2{name}.npz", self.xn, w2=w2)
                d = write_pred(self.d / f"w2d{name}.npz", self.xd)
                self.fake135.update({F.ROWS["W1"]["num"]: sha(n), F.ROWS["W1"]["den"]: sha(d)})
                rc, text, out = self.build("W1", n, d)
                self.assertEqual(rc, 3, text)
                self.assertIn("sumw2", text)
        n = self.d / "now2.npz"
        np.savez(n, xsec_flat=self.xn.reshape(-1), **{f"edges_{a}": e for a, e in zip(F.AXES, EDGES)},
                 shape=np.asarray(SHAPE), meta_json=np.asarray(json.dumps({"definitions": {"eavail": LABEL % (0.135, 0.93827)}})))
        self.fake135[F.ROWS["W1"]["num"]] = sha(n)
        rc, text, _ = self.build("W1", n, d)
        self.assertEqual(rc, 3, text)
        self.assertIn("not a 5D prediction", text)

    def test_the_statistical_relative_error_from_sumw2(self):
        rng = np.random.default_rng(11)
        wn, wd = rng.uniform(0.0, 0.01, SHAPE), rng.uniform(0.0, 0.01, SHAPE)
        for row, keep in (("W1", (2,)), ("W2", (2, 4))):
            with self.subTest(row=row):
                n = write_pred(self.d / f"e{row}n.npz", self.xn, w2=wn)
                d = write_pred(self.d / f"e{row}d.npz", self.xd, w2=wd)
                self.fake135.update({F.ROWS[row]["num"]: sha(n), F.ROWS[row]["den"]: sha(d)})
                rc, text, out = self.build(row, n, d)
                self.assertEqual(rc, 0, text)
                other = tuple(a for a in range(5) if a not in keep)
                v = vol5()
                mn, md = (self.xn * v).sum(axis=other), (self.xd * v).sum(axis=other)
                vn, vd = (wn * v ** 2).sum(axis=other), (wd * v ** 2).sum(axis=other)
                want = np.sqrt(vn / mn ** 2 + vd / md ** 2).ravel()
                got = np.asarray(json.loads(out.read_text())["shape_ratio_rel_err_stat"], float)
                np.testing.assert_allclose(got, want, rtol=1e-12)

    def test_inputs_are_parsed_from_the_bytes_that_are_hashed(self):
        n, d = self.pair("W1", mass=0.13957)
        rec = self.receipt([(F.ROWS["W1"]["num"], sha(n)), (F.ROWS["W1"]["den"], sha(d))])
        loads, reads = [], {}
        real_load, real_read, real_text = np.load, Path.read_bytes, Path.read_text
        def spy_load(f, *a, **k):
            loads.append(hashlib.sha256(f.getvalue()).hexdigest() if isinstance(f, io.BytesIO) else str(f))
            return real_load(f, *a, **k)
        def spy_read(path):
            reads[str(path)] = reads.get(str(path), 0) + 1
            return real_read(path)
        def spy_text(path, *a, **k):
            reads[str(path)] = reads.get(str(path), 0) + 1
            return real_text(path, *a, **k)
        np.load, Path.read_bytes, Path.read_text = spy_load, spy_read, spy_text
        try:
            rc, text, out = self.build("W1", n, d, "139", rec)
        finally:
            np.load, Path.read_bytes, Path.read_text = real_load, real_read, real_text
        self.assertEqual(rc, 0, text)
        r = json.loads(out.read_text())
        # each prediction is parsed from the very bytes whose digest is recorded, read once; the receipt likewise
        self.assertEqual(loads, [r["numerator"]["sha256"], r["denominator"]["sha256"], str(self.grid)])
        self.assertEqual((r["numerator"]["sha256"], r["denominator"]["sha256"]), (sha(n), sha(d)))
        self.assertEqual({k: reads.get(str(k)) for k in (n, d, rec)}, {n: 1, d: 1, rec: 1})
        self.assertEqual(r["order3_receipt"]["sha256"], sha(rec))

    def test_a_grid_that_changes_while_it_is_read_stops(self):
        n, d = self.pair("W1")
        real = np.load
        def spy(f, *a, **k):
            z = real(f, *a, **k)
            if str(f) == str(self.grid):
                with open(self.grid, "ab") as g:
                    g.write(b"x")
            return z
        np.load = spy
        try:
            rc, text, out = self.build("W1", n, d)
        finally:
            np.load = real
        self.assertEqual(rc, 3, text)
        self.assertIn("changed while it was read", text)
        self.assertFalse(out.exists())

    def test_rel_err_survives_extreme_magnitudes_and_clipping(self):
        T = np.array([True])
        for m, v, want in ((1e-170, 1e-320, 1e10),         # the square of 1e-170 underflows
                           (1e160, 1e308, 1e-6)):          # the square of 1e160 overflows
            with self.subTest(m=m):
                got = F.rel_err(np.array([m]), np.array([v]), np.array([1.0]), np.array([0.0]), T)[0]
                self.assertIsNotNone(got)
                self.assertAlmostEqual(got / want, 1.0, places=2)
        self.assertEqual(F.rel_err(np.array([1.0]), np.array([1.0]), np.array([1.0]), np.array([1.0]), np.array([False])),
                         [None])
        xn = self.xn.copy()
        xn[:, :, 0, :, 0] *= 50.0                          # (E_avail 0, W 0) clips to 4 in W2
        n = write_pred(self.d / "clipn.npz", xn, w2=np.full(SHAPE, 1e-4))
        d = write_pred(self.d / "clipd.npz", self.xd, w2=np.full(SHAPE, 1e-4))
        self.fake135.update({F.ROWS["W2"]["num"]: sha(n), F.ROWS["W2"]["den"]: sha(d)})
        rc, text, out = self.build("W2", n, d)
        self.assertEqual(rc, 0, text)
        r = json.loads(out.read_text())
        clipped = [k for k, v in enumerate(r["shape_ratio"]) if v in (0.25, 4.0)]
        self.assertTrue(clipped)
        self.assertEqual([r["shape_ratio_rel_err_stat"][k] for k in clipped], [None] * len(clipped))
        self.assertTrue(all(r["shape_ratio_rel_err_stat"][k] is not None
                            for k in range(len(r["shape_ratio"])) if k not in clipped))

    def test_nd_cells_without_shape_information_get_one_and_are_counted(self):
        xn = self.xn.copy()
        xn[:, :, 0, :, 0] = 0.0                 # (E_avail 0, W 0) is empty in the numerator
        xd = self.xd.copy()
        xd[:, :, 3, :, 2] *= 1e-3               # a denominator cell 1000x low: its ratio is far above the clip
        n, d = self.pair("W2", xn=xn, xd=xd)
        rc, text, out = self.build("W2", n, d)
        self.assertEqual(rc, 0, text)
        r = json.loads(out.read_text())
        rho = np.asarray(r["shape_ratio"]).reshape(4, 3)
        self.assertEqual(rho[0, 0], 1.0)
        self.assertEqual(rho[3, 2], s5e_deform.CLIP[1])
        self.assertEqual((r["stats"]["cells_without_shape_information"], r["stats"]["cells_clipped"]), (1, 1))

    def test_edges_that_differ_stop(self):
        moved = [e.copy() for e in EDGES]
        moved[2] = np.array([0.0, 0.1, 0.3, 0.5, 1.0])
        for which in ("den", "grid"):
            with self.subTest(which=which):
                n, d = self.pair("W1")
                if which == "den":
                    d = write_pred(self.d / "dmoved.npz", self.xd, edges=moved)
                    self.fake135[F.ROWS["W1"]["den"]] = sha(d)
                else:
                    self.grid = write_grid(self.d / "gmoved.npz", moved)
                rc, text, out = self.build("W1", n, d)
                self.assertEqual(rc, 3, text)
                self.assertIn("eavail edges differ", text)
                self.grid = write_grid(self.d / f"g{len(list(self.d.iterdir()))}.npz")

    def test_an_existing_or_linked_out_is_refused(self):
        n, d = self.pair("W1")
        out = self.d / "exists.json"
        out.write_text("{}")
        self.assertEqual(self.build("W1", n, d, out=out)[0], 3)
        self.assertEqual(out.read_text(), "{}")
        link = self.d / "link.json"
        link.symlink_to(self.d / "nowhere.json")
        self.assertEqual(self.build("W1", n, d, out=link)[0], 3)
        self.assertFalse((self.d / "nowhere.json").exists())

    def test_a_malformed_prediction_stops(self):
        n, d = self.pair("W1")
        bad = self.d / "bad.npz"
        np.savez(bad, xsec_flat=np.ones(3))
        self.fake135[F.ROWS["W1"]["num"]] = sha(bad)
        rc, text, _ = self.build("W1", bad, d)
        self.assertEqual(rc, 3, text)
        self.assertIn("not a 5D prediction", text)
        x = self.xn.copy()
        x[0, 0, 0, 0, 0] = np.nan
        n2 = write_pred(self.d / "nan.npz", x)
        self.fake135[F.ROWS["W1"]["num"]] = sha(n2)
        rc, text, _ = self.build("W1", n2, d)
        self.assertEqual(rc, 3, text)
        self.assertIn("not finite", text)


class Definition(Base):
    """C-DEF: the inputs' own pion mass, and at 139 order 3's receipt."""

    def test_a_label_naming_the_other_mass_stops(self):
        n, d = self.pair("W1", mass=0.13957)
        rc, text, _ = self.build("W1", n, d, "135")
        self.assertEqual(rc, 3, text)
        self.assertIn("m_pi = 0.13957 GeV, not DEF 135", text)
        n, d = self.pair("W1", mass=0.135)
        rec = self.receipt([(F.ROWS["W1"]["num"], sha(n)), (F.ROWS["W1"]["den"], sha(d))])
        rc, text, _ = self.build("W1", n, d, "139", rec)
        self.assertEqual(rc, 3, text)
        self.assertIn("m_pi = 0.135 GeV, not DEF 139", text)

    def test_a_missing_or_ambiguous_label_stops(self):
        for label in ("", "gamma +E, pi0 +E", LABEL % (0.135, 0.93827) + " or pi+- +E-0.13957, too"):
            with self.subTest(label=label):
                n, d = self.pair("W1", label=label)
                rc, text, _ = self.build("W1", n, d)
                self.assertEqual(rc, 3, text)
                self.assertIn("pion masses", text)
        n = write_pred(self.d / "nolabel.npz", self.xn, extra_meta={})
        z = dict(np.load(n))
        z["meta_json"] = np.asarray(json.dumps({"definitions": {}}))
        np.savez(n, **z)
        self.fake135[F.ROWS["W1"]["num"]] = sha(n)
        rc, text, _ = self.build("W1", n, self.pair("W1")[1])
        self.assertEqual(rc, 3, text)

    def test_the_builder_and_the_guard_share_one_label_parser(self):
        import ratio_guard139 as G
        good = LABEL % (0.13957, 0.93827)
        self.assertEqual(G.label_masses(good), ["0.13957"])
        for name, label in (("a second clause at the end", good + " or pi+- +E-0.135"),
                            ("a padded mass", good.replace("+E-0.13957,", "+E-0.139570,")),
                            ("a malformed clause", good + " pi+- +E"),
                            ("a clause without its comma", "pi+- +E-0.13957"),
                            ("a clause inside a word", "notpi+- +E-0.13957,")):
            with self.subTest(name=name):
                self.assertNotEqual(G.label_masses(label), ["0.13957"])    # the guard refuses it ...
                n, d = self.pair("W1", mass=0.13957, label=label)
                rec = self.receipt([(F.ROWS["W1"]["num"], sha(n)), (F.ROWS["W1"]["den"], sha(d))])
                rc, text, _ = self.build("W1", n, d, "139", rec)
                self.assertEqual(rc, 3, text)                                # ... and so does the builder, by it
                self.assertRegex(text, "label names (pion masses|m_pi = 0.139570 GeV)")

    def test_a_receipt_with_products_outside_one_new_root_stops(self):
        n, d = self.pair("W1", mass=0.13957)
        rows = [(F.ROWS["W1"]["num"], sha(n)), (F.ROWS["W1"]["den"], sha(d))]
        p = self.d / "roots.json"
        p.write_text(json.dumps({"schema": F.RECEIPT_SCHEMA, "products": [
            {"path": "/ps/OLD/" + rows[0][0], "sha256": rows[0][1]}, {"path": "/ps/NEW/" + rows[1][0], "sha256": rows[1][1]}]}))
        rc, text, _ = self.build("W1", n, d, "139", p)
        self.assertEqual(rc, 3, text)
        self.assertIn("2 roots", text)
        q = self.receipt(rows + [("logs/x.npz", "1" * 64)])
        rc, text, _ = self.build("W1", n, d, "139", q)
        self.assertEqual(rc, 3, text)
        self.assertIn("not in gen5d/ or gen5d_fluxfix/", text)

    def test_a_receipt_naming_two_products_alike_stops(self):
        n, d = self.pair("W1", mass=0.13957)
        rec = self.receipt([(F.ROWS["W1"]["num"], sha(n)), (F.ROWS["W1"]["den"], sha(d)),
                            (F.ROWS["W1"]["num"], "0" * 64)])
        rc, text, _ = self.build("W1", n, d, "139", rec)
        self.assertEqual(rc, 3, text)
        self.assertIn("two products are named gen5d/nuwro_cv_xsec5d.npz", text)

    def test_def_139_needs_the_receipt(self):
        n, d = self.pair("W1", mass=0.13957)
        rc, text, _ = self.build("W1", n, d, "139")
        self.assertEqual(rc, 3, text)
        self.assertIn("needs --order3-receipt", text)

    def test_def_135_takes_no_receipt(self):
        n, d = self.pair("W1")
        rec = self.receipt([(F.ROWS["W1"]["num"], sha(n)), (F.ROWS["W1"]["den"], sha(d))])
        rc, text, _ = self.build("W1", n, d, "135", rec)
        self.assertEqual(rc, 3, text)
        self.assertIn("DEF 135 takes none", text)

    def test_def_139_passes_with_the_receipt_and_records_it(self):
        n, d = self.pair("GIBUU", mass=0.13957)
        rec = self.receipt([(F.ROWS["GIBUU"]["num"], sha(n)), (F.ROWS["GIBUU"]["den"], sha(d)), ("gen5d/x.npz", "f" * 64)])
        self.fake135.clear()                     # 139 never consults the 135 table
        rc, text, out = self.build("GIBUU", n, d, "139", rec)
        self.assertEqual(rc, 0, text)
        r = json.loads(out.read_text())
        self.assertEqual(r["order3_receipt"], {"path": str(rec), "sha256": sha(rec)})
        self.assertEqual(r["eavail_definition"], {"name": "139", "mass_pi_pm_gev": 0.13957})
        self.assertIn("pi+- +E-0.13957,", r["numerator"]["eavail_label"])

    def test_a_receipt_that_does_not_list_the_input_under_its_name_stops(self):
        n, d = self.pair("GIBUU", mass=0.13957)
        cases = (
            ([(F.ROWS["GIBUU"]["num"], sha(n))], "not a product in order 3's receipt"),
            ([(F.ROWS["GIBUU"]["num"], sha(n)), ("gen5d/genie_cv_xsec5d_full.npz", sha(d))],
             "the receipt's gen5d/genie_cv_xsec5d_full.npz, not gen5d_fluxfix/genie_cv_xsec5d_full.npz"),
            ([(F.ROWS["GIBUU"]["num"], sha(n)), (F.ROWS["GIBUU"]["den"], sha(d)), ("gen5d/y.npz", sha(d))],
             "listed twice"),
        )
        for rows, msg in cases:
            with self.subTest(msg=msg):
                rc, text, _ = self.build("GIBUU", n, d, "139", self.receipt(rows))
                self.assertEqual(rc, 3, text)
                self.assertIn(msg, text)
        rc, text, _ = self.build("GIBUU", n, d, "139", self.receipt([], schema="eav139-order3-receipt/1"))
        self.assertEqual(rc, 3, text)
        self.assertIn("schema", text)
        junk = self.d / "junk.json"
        junk.write_text("[1, 2]")
        rc, text, _ = self.build("GIBUU", n, d, "139", junk)
        self.assertEqual(rc, 3, text)
        self.assertIn("not an order 3 receipt", text)

    def test_a_135_input_that_is_not_the_recorded_file_stops(self):
        n, d = self.pair("W2")
        self.fake135[F.ROWS["W2"]["den"]] = "0" * 64
        rc, text, _ = self.build("W2", n, d)
        self.assertEqual(rc, 3, text)
        self.assertIn("is not the 135 gen5d/genie_cv_xsec5d.npz", text)


class Control(Base):
    """C-135 by the gates declared in CONTROLS. control builds the row itself from the recorded 135 inputs."""

    def reference(self, row, built, perturb=None, stats=None):
        ref = {k: v for k, v in built.items() if k in ("schema", "eavail_edges", "shape_ratio", "frac_numerator",
                                                       "frac_denominator", "axes", "edges", "stats")}
        if perturb is not None:
            ref["shape_ratio"] = (np.asarray(ref["shape_ratio"]) * (1.0 + perturb)).tolist()
        if stats is not None:
            ref["stats"] = {**ref["stats"], **stats}
        p = self.d / f"ref-{row}-{len(list(self.d.iterdir()))}.json"
        p.write_text(json.dumps(ref))
        self._rows = getattr(self, "_rows", None) or {k: dict(v) for k, v in F.ROWS.items()}
        F.ROWS[row] = {**F.ROWS[row], "ref": str(p), "ref_sha256": sha(p)}
        return p

    def tearDown(self):
        if getattr(self, "_rows", None):
            F.ROWS.clear()
            F.ROWS.update(self._rows)
        super().tearDown()

    def built(self, row, **kw):
        n, d = self.pair(row, **kw)
        rc, text, out = self.build(row, n, d)
        self.assertEqual(rc, 0, text)
        return (n, d), json.loads(out.read_text())

    def control(self, row, nd):
        out = self.d / f"ctl-{row}-{len(list(self.d.iterdir()))}.json"
        rc, text = self.run_main(["control", "--row", row, "--numerator", str(nd[0]), "--denominator", str(nd[1]),
                                  "--grid-npz", str(self.grid), "--out", str(out)])
        return rc, text, out

    def test_the_declared_gates(self):
        self.assertEqual(F.CONTROLS, {"GIBUU": {"shape_ratio": 1e-12}, "W2": {"shape_ratio": 1e-12, "counts_equal": True},
                                      "W1": {"shape_ratio": 0.02}, "W3": {}})

    def test_a_reproduction_passes_and_one_past_the_gate_fails_with_its_report(self):
        for row, inside, outside in (("GIBUU", 5e-13, 5e-12), ("W2", 5e-13, 5e-12), ("W1", 0.015, 0.025)):
            with self.subTest(row=row):
                nd, b = self.built(row)
                self.reference(row, b, perturb=inside)
                rc, text, out = self.control(row, nd)
                self.assertEqual(rc, 0, text)
                self.assertTrue(json.loads(out.read_text())["pass"])
                self.reference(row, b, perturb=outside)
                rc, text, out = self.control(row, nd)
                self.assertEqual(rc, 3, text)
                rep = json.loads(out.read_text())
                self.assertFalse(rep["pass"])
                self.assertGreater(rep["shape_ratio_max_abs_rel_dev"], F.CONTROLS[row]["shape_ratio"])
                self.assertEqual(rep["built"]["shape_ratio"], b["shape_ratio"])   # the report holds its own build

    def test_w2_needs_equal_counts(self):
        nd, b = self.built("W2")
        self.reference("W2", b, stats={"cells_clipped": b["stats"]["cells_clipped"] + 1})
        rc, text, out = self.control("W2", nd)
        self.assertEqual(rc, 3, text)
        self.assertFalse(json.loads(out.read_text())["pass"])

    def test_w3_reports_and_does_not_gate(self):
        nd, b = self.built("W3")
        self.reference("W3", b, perturb=0.5)
        rc, text, out = self.control("W3", nd)
        self.assertEqual(rc, 0, text)
        rep = json.loads(out.read_text())
        self.assertIsNone(rep["pass"])
        self.assertAlmostEqual(rep["shape_ratio_max_abs_rel_dev"], 1 / 3, places=12)
        self.assertIn("counts", rep)

    def test_w3_reports_the_sumw2_chi2(self):
        rng = np.random.default_rng(5)
        wn, wd = rng.uniform(0.0, 0.01, SHAPE), rng.uniform(0.0, 0.01, SHAPE)
        xn = self.xn.copy()
        xn[0, 0, 0, :, :] = 0.0                            # one (pT, p||, E_avail) cell without shape information
        n = write_pred(self.d / "c3n.npz", xn, w2=wn)
        d = write_pred(self.d / "c3d.npz", self.xd, w2=wd)
        self.fake135.update({F.ROWS["W3"]["num"]: sha(n), F.ROWS["W3"]["den"]: sha(d)})
        rc, text, bp = self.build("W3", n, d)
        self.assertEqual(rc, 0, text)
        b = json.loads(bp.read_text())
        self.reference("W3", b, perturb=0.01)
        rc, text, out = self.control("W3", (n, d))
        self.assertEqual(rc, 0, text)
        rep = json.loads(out.read_text())
        # the expectation is computed here, independently of the build's error vector
        v, other = vol5(), (3, 4)
        mn, md = (xn * v).sum(axis=other), (self.xd * v).sum(axis=other)
        vn, vd = (wn * v ** 2).sum(axis=other), (wd * v ** 2).sum(axis=other)
        r = np.asarray(b["shape_ratio"]).reshape(mn.shape)
        ok = (mn > 0) & (md > 0) & (r > 0.25) & (r < 4.0)
        e = np.sqrt(vn / mn ** 2 + vd / md ** 2)
        want = np.sum(((r[ok] - r[ok] * 1.01) / (r[ok] * e[ok])) ** 2)
        self.assertEqual(int((~ok).sum()) >= 1, True)
        self.assertEqual(rep["chi2_stat"]["ndf"], int(ok.sum()))
        self.assertAlmostEqual(rep["chi2_stat"]["chi2"] / want, 1.0, places=10)
        self.assertIsNone(rep["pass"])

    def test_the_chi2_is_none_without_errors(self):
        nd, b = self.built("W3")                           # sumw2 = 0 everywhere: no cell carries an error
        self.reference("W3", b, perturb=0.01)
        rc, text, out = self.control("W3", nd)
        self.assertEqual(rc, 0, text)
        c = json.loads(out.read_text())["chi2_stat"]
        self.assertEqual((c["chi2"], c["ndf"], c.get("why_none")), (None, 0, "no cell carries an error"))

    def test_the_chi2_is_none_when_it_overflows(self):
        n = write_pred(self.d / "ofn.npz", self.xn, w2=np.full(SHAPE, 1e-315))   # relative errors near 1e-158
        d = write_pred(self.d / "ofd.npz", self.xd, w2=np.full(SHAPE, 1e-315))
        self.fake135.update({F.ROWS["W1"]["num"]: sha(n), F.ROWS["W1"]["den"]: sha(d)})
        rc, text, bp = self.build("W1", n, d)
        self.assertEqual(rc, 0, text)
        self.reference("W1", json.loads(bp.read_text()), perturb=0.01)
        rc, text, out = self.control("W1", (n, d))
        self.assertEqual(rc, 0, text)                      # the gate passes; the report is written
        c = json.loads(out.read_text())["chi2_stat"]
        self.assertEqual((c["chi2"], c.get("why_none")), (None, "chi2 is not finite"))
        self.assertGreater(c["ndf"], 0)

    def test_a_non_finite_comparison_stops(self):
        nd, b = self.built("W1")
        ref = self.reference("W1", b)
        r = json.loads(ref.read_text())
        r["shape_ratio"][0] = 0.0                          # r / r_135 is infinite in that bin
        ref.write_text(json.dumps(r))
        F.ROWS["W1"]["ref_sha256"] = sha(ref)
        rc, text, out = self.control("W1", nd)
        self.assertEqual(rc, 3, text)
        self.assertIn("the result is not finite", text)
        self.assertFalse(out.exists())

    def test_a_reference_not_at_its_committed_sha_stops(self):
        nd, b = self.built("GIBUU")
        p = self.reference("GIBUU", b)
        p.write_text(p.read_text() + " ")
        rc, text, out = self.control("GIBUU", nd)
        self.assertEqual(rc, 3, text)
        self.assertIn("not the committed", text)
        self.assertFalse(out.exists())

    def test_control_builds_from_the_recorded_135_inputs_only(self):
        nd, b = self.built("W1")
        self.reference("W1", b)
        other = write_pred(self.d / "other.npz", self.xn * 1.5)     # a file that is not the recorded 135 numerator
        rc, text, out = self.control("W1", (other, nd[1]))
        self.assertEqual(rc, 3, text)
        self.assertIn("is not the 135 gen5d/nuwro_cv_xsec5d.npz", text)
        self.assertFalse(out.exists())
        n9, d9 = self.pair("W1", mass=0.13957)
        rc, text, _ = self.control("W1", (n9, d9))
        self.assertEqual(rc, 3, text)
        self.assertIn("not DEF 135", text)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):   # no built file is taken
            F.main(["control", "--row", "W1", "--built", str(self.d / "x.json"), "--out", str(self.d / "y.json")])

    def test_edges_or_cells_unlike_the_reference_stop(self):
        nd, b = self.built("W2")
        p = self.reference("W2", b)
        ref = json.loads(p.read_text())
        ref["edges"][0] = [0.0, 0.1, 0.3, 0.5, 1.0]
        p.write_text(json.dumps(ref))
        F.ROWS["W2"]["ref_sha256"] = sha(p)
        rc, text, _ = self.control("W2", nd)
        self.assertEqual(rc, 3, text)
        self.assertIn("edges differ", text)


class CDiff(Base):
    """The scope's C-DIFF: the per-cell 139/135 ratio of one row's two builds."""

    def builds(self, row):
        n5, d5 = self.pair(row)
        rc, text, b135 = self.build(row, n5, d5)
        self.assertEqual(rc, 0, text)
        n9, d9 = self.pair(row, mass=0.13957, xn=self.xn * np.linspace(0.9, 1.1, SHAPE[2]).reshape(1, 1, -1, 1, 1))
        rec = self.receipt([(F.ROWS[row]["num"], sha(n9)), (F.ROWS[row]["den"], sha(d9))])
        rc, text, b139 = self.build(row, n9, d9, "139", rec)
        self.assertEqual(rc, 0, text)
        return b139, b135

    def cdiff(self, row, b139, b135):
        out = self.d / f"cd-{len(list(self.d.iterdir()))}.json"
        rc, text = self.run_main(["cdiff", "--row", row, "--built139", str(b139), "--built135", str(b135), "--out", str(out)])
        return rc, text, out

    def test_the_per_cell_ratio(self):
        for row in ("W1", "W2"):
            with self.subTest(row=row):
                b139, b135 = self.builds(row)
                rc, text, out = self.cdiff(row, b139, b135)
                self.assertEqual(rc, 0, text)
                got = json.loads(out.read_text())
                want = (np.asarray(json.loads(b139.read_text())["shape_ratio_def139"])
                        / np.asarray(json.loads(b135.read_text())["shape_ratio"]))
                np.testing.assert_allclose(got["per_cell_139_over_135"], want, rtol=1e-14)
                self.assertFalse(np.allclose(want, 1.0))
                self.assertAlmostEqual(got["max_abs_dev_from_1"], float(np.max(np.abs(want - 1))), places=14)

    def test_swapped_or_unlike_builds_stop(self):
        b139, b135 = self.builds("W1")
        for a, b in ((b135, b139), (b135, b135), (b139, b139)):
            with self.subTest(a=a.name, b=b.name):
                rc, text, out = self.cdiff("W1", a, b)
                self.assertEqual(rc, 3, text)
                self.assertFalse(out.exists())
        for name, val in (("zero", 0.0), ("infinite", float("inf"))):
            with self.subTest(operand=name):
                r = json.loads(b135.read_text())
                r["shape_ratio"][0] = val
                p = self.d / f"{name}135.json"
                p.write_text(json.dumps(r))
                rc, text, out = self.cdiff("W1", b139, p)
                self.assertEqual(rc, 3, text)
                self.assertIn("not finite and positive in every cell", text)
                self.assertFalse(out.exists())
        r = json.loads(b139.read_text())                   # a /2 file whose label is not 0.13957: the guard refuses it
        r["numerator"] = {**r["numerator"], "eavail_label": LABEL % (0.135, 0.93827)}
        p = self.d / "badlabel139.json"
        p.write_text(json.dumps(r))
        rc, text, _ = self.cdiff("W1", p, b135)
        self.assertEqual(rc, 3, text)
        self.assertIn("pion masses", text)
        rc, text, _ = self.cdiff("GIBUU", b139, b135)
        self.assertEqual(rc, 3, text)
        self.assertIn("not GIBUU", text)
        r = json.loads(b135.read_text())
        r["eavail_edges"] = (np.asarray(r["eavail_edges"]) * 1.1).tolist()
        p = self.d / "edges135.json"
        p.write_text(json.dumps(r))
        rc, text, _ = self.cdiff("W1", b139, p)
        self.assertEqual(rc, 3, text)
        self.assertIn("edges differ", text)
        r = {k: v for k, v in json.loads(b135.read_text()).items() if k != "eavail_definition"}
        p = self.d / "nodecl135.json"
        p.write_text(json.dumps(r))
        rc, text, _ = self.cdiff("W1", b139, p)
        self.assertEqual(rc, 3, text)
        self.assertIn("does not declare DEF 135", text)
        w139, w135 = self.builds("W2")                     # W2 with its axes listed the other way round
        r = json.loads(w135.read_text())
        r["axes"] = r["axes"][::-1]
        p = self.d / "axes135.json"
        p.write_text(json.dumps(r))
        rc, text, _ = self.cdiff("W2", w139, p)
        self.assertEqual(rc, 3, text)
        self.assertIn("axes differ", text)

    def test_malformed_cdiff_inputs_stop(self):
        b139, b135 = self.builds("W2")
        r = {k: v for k, v in json.loads(b139.read_text()).items() if k != "edges"}
        p = self.d / "noedges.json"
        p.write_text(json.dumps(r))
        q = self.d / "trunc.json"
        q.write_text(b139.read_text()[:100])
        for bad in (p, q):
            with self.subTest(bad=bad.name):
                try:
                    rc, text, out = self.cdiff("W2", bad, b135)
                except Exception as e:                     # an escaped exception is a FAIL, not an ERROR
                    self.fail(f"cdiff raised {type(e).__name__} instead of a STOP")
                self.assertEqual(rc, 3, text)
                self.assertIn("not a ratio file", text)
                self.assertFalse(out.exists())


class CommittedRecords(unittest.TestCase):
    """The tables against the committed files (no network)."""

    def test_the_references_are_at_their_recorded_sha(self):
        for row, spec in F.ROWS.items():
            with self.subTest(row=row):
                self.assertEqual(sha(REPO / spec["ref"]), spec["ref_sha256"])
                ref = json.loads((REPO / spec["ref"]).read_text())
                self.assertEqual(ref["schema"], "s5n-eavail-ratio/1" if spec["kind"] == "eavail" else "s5e-shape-ratio/1")
                if spec["kind"] != "eavail":
                    self.assertEqual(ref["kind"], spec["kind"])
                    self.assertEqual(tuple(ref["axes"]), spec["keep"])

    def test_the_135_inputs_agree_with_the_a9_hpss_listing(self):
        h = (REPO / "docs/orchestration/state/v2-20261130/eavail139/scoping-order3/hpss/receipts/hpss-20261206d/"
                    "hpss-stdout.txt").read_text()
        listed = dict((m.group(2), m.group(1)) for m in re.finditer(r"^([0-9a-f]{64})  s5p-20260926/(\S+\.npz)$", h, re.M))
        got = F.in135()
        for rel in sorted({spec[k] for spec in F.ROWS.values() for k in ("num", "den")}):
            with self.subTest(rel=rel):
                self.assertEqual(got[rel], listed[rel])

    def test_the_rows_follow_d1(self):
        # D1 default (the director, 2026-12-12): W1-W3 from the unrepaired gen5d/, GiBUU from Stage 0c's pair
        want = {"W1": ("gen5d/nuwro_cv_xsec5d.npz", "gen5d/genie_cv_xsec5d.npz"),
                "W2": ("gen5d/genie_mec_xsec5d.npz", "gen5d/genie_cv_xsec5d.npz"),
                "W3": ("gen5d/nuwro_cv_xsec5d.npz", "gen5d/genie_cv_xsec5d.npz")}
        for row, pair in want.items():
            self.assertEqual((F.ROWS[row]["num"], F.ROWS[row]["den"]), pair)
        self.assertEqual((F.ROWS["GIBUU"]["num"], F.ROWS["GIBUU"]["den"]),
                         ("gen5d/gibuu_cv_xsec5d.npz", "gen5d_fluxfix/genie_cv_xsec5d_full.npz"))
        self.assertEqual(F.MASS, {"135": 0.135, "139": 0.13957})


class LegacyBase(Base):
    """Fixtures: the real s5n_pseudo / s5e_deform on the committed grids, restored after each test."""

    def setUp(self):
        super().setUp()
        import s5n_pseudo
        import ratio_guard139
        self.sp, self.G = s5n_pseudo, ratio_guard139
        self.saved = (s5n_pseudo.truth_weight, s5n_pseudo.TRUTHS, s5n_pseudo.code_digests, s5n_pseudo.refine_params)
        w2 = json.loads((REPO / F.ROWS["W2"]["ref"]).read_text())
        w3 = json.loads((REPO / F.ROWS["W3"]["ref"]).read_text())
        self.edges = [np.asarray(w3["edges"][0]), np.asarray(w3["edges"][1]), np.asarray(w3["edges"][2]),
                      np.array([0.0, 100.0]), np.asarray(w2["edges"][1])]
        rng = np.random.default_rng(3)
        self.gen = rng.uniform([e[0] for e in self.edges], [e[-1] for e in self.edges], (400, 5))
        self.gen[:7] = -9999.0
        self.inputs = {"MCgen": self.gen, "edges": self.edges, "w_truth": rng.uniform(0.5, 1.5, 400)}

    def tearDown(self):
        (self.sp.truth_weight, self.sp.TRUTHS, self.sp.code_digests, self.sp.refine_params) = self.saved
        super().tearDown()

    def committed(self, row):
        return json.loads((REPO / F.ROWS[row]["ref"]).read_text())

    def ratio139(self, row, fit=True):
        """A DEF 139 file from the builder; fit=True re-grids it onto the real edges with a ratio from 0.8 to 1.3."""
        n, d = self.pair(row, mass=0.13957)
        rec = self.receipt([(F.ROWS[row]["num"], sha(n)), (F.ROWS[row]["den"], sha(d))])
        rc, text, out = self.build(row, n, d, "139", rec)
        self.assertEqual(rc, 0, text)
        r = json.loads(out.read_text())
        if fit:
            if r["schema"] == "s5n-eavail-ratio/2":
                r["eavail_edges"] = self.edges[2].tolist()
                r[self.G.KEY2] = np.linspace(0.8, 1.3, len(self.edges[2]) - 1).tolist()
            else:
                r["edges"] = [self.edges[a].tolist() for a in r["axes"]]
                r[self.G.KEY2] = np.linspace(0.8, 1.3, int(np.prod([len(self.edges[a]) - 1 for a in r["axes"]]))).tolist()
        return r


class Legacy(LegacyBase):
    """Ruling (D) condition 1: the REAL, unmodified loaders refuse a DEF 139 file and are unchanged on a /1 file."""

    def test_the_builder_writes_v2_at_139_and_v1_at_135(self):
        r = self.ratio139("W1", fit=False)
        self.assertEqual(r["schema"], "s5n-eavail-ratio/2")
        self.assertIn("shape_ratio_def139", r)
        self.assertNotIn("shape_ratio", r)
        self.assertEqual(self.ratio139("W3", fit=False)["schema"], "s5e-shape-ratio/2")
        n, d = self.pair("W2")
        rc, text, out = self.build("W2", n, d)
        self.assertEqual(json.loads(out.read_text())["schema"], "s5e-shape-ratio/1")

    def test_legacy_dispatch_refuses_a_def139_file(self):
        s5e_deform.install_ratio_truth(self.sp)            # the unmodified s5e_deform dispatch, no guard
        got = None
        with self.assertRaisesRegex(ValueError, "ratio_nd needs an s5e-shape-ratio/1 file"):
            got = self.sp.truth_weight("ratio_nd", self.inputs, 1.0, self.ratio139("W2"))
        self.assertIsNone(got)

    def test_legacy_eavail_ratio_weight_refuses_a_def139_file(self):
        got = None
        with self.assertRaises(KeyError):
            got = self.sp.eavail_ratio_weight(self.gen, self.edges, self.inputs["w_truth"], self.ratio139("W1"), 1.0)
        self.assertIsNone(got)
        s5e_deform.install_ratio_truth(self.sp)            # and through the dispatch's eavail_shape fallthrough
        with self.assertRaises(KeyError):
            got = self.sp.truth_weight("eavail_shape", self.inputs, 1.0, self.ratio139("W1"))
        self.assertIsNone(got)

    def test_legacy_v1_file_is_byte_identical_through_both(self):
        w1, w2 = self.committed("W1"), self.committed("W2")
        w1_0, w2_0 = copy.deepcopy(w1), copy.deepcopy(w2)
        want1 = self.sp.eavail_ratio_weight(self.gen, self.edges, self.inputs["w_truth"], w1, 1.0)
        want2 = s5e_deform.ratio_weight(self.gen, self.edges, self.inputs["w_truth"], w2, 1.0)
        s5e_deform.install_ratio_truth(self.sp)
        self.assertEqual(self.sp.truth_weight("eavail_shape", self.inputs, 1.0, w1).tobytes(), want1.tobytes())
        self.assertEqual(self.sp.truth_weight("ratio_nd", self.inputs, 1.0, w2).tobytes(), want2.tobytes())
        self.G.install(self.sp, "135")                     # the guard at 135 passes a /1 file through unchanged
        self.assertEqual(self.sp.truth_weight("eavail_shape", self.inputs, 1.0, w1).tobytes(), want1.tobytes())
        self.assertEqual(self.sp.truth_weight("ratio_nd", self.inputs, 1.0, w2).tobytes(), want2.tobytes())
        self.assertIs(self.G.check_ratio_definition(w1, "135"), w1)
        self.assertEqual((w1, w2), (w1_0, w2_0))          # and leaves the file's dict untouched

    def test_the_guard_at_139_feeds_the_consumers_the_translated_values(self):
        r1, r2 = self.ratio139("W1"), self.ratio139("W2")
        want1 = self.sp.eavail_ratio_weight(self.gen, self.edges, self.inputs["w_truth"],
                                            {"eavail_edges": r1["eavail_edges"], "shape_ratio": r1[self.G.KEY2]}, 1.0)
        want2 = s5e_deform.ratio_weight(self.gen, self.edges, self.inputs["w_truth"],
                                        {"axes": r2["axes"], "edges": r2["edges"], "shape_ratio": r2[self.G.KEY2]}, 1.0)
        s5e_deform.install_ratio_truth(self.sp)
        self.G.install(self.sp, "139")
        self.assertEqual(self.sp.truth_weight("eavail_shape", self.inputs, 1.0, r1).tobytes(), want1.tobytes())
        self.assertEqual(self.sp.truth_weight("ratio_nd", self.inputs, 1.0, r2).tobytes(), want2.tobytes())
        self.assertFalse(np.allclose(want1, 1.0))           # the values really moved the weights


class Guard(LegacyBase):
    """Ruling (D) condition 2: the guard's STOP cases."""

    def refused(self, r, definition, msg=None):
        with self.assertRaisesRegex(ValueError, msg or ""):
            self.G.check_ratio_definition(r, definition)

    def test_139_refuses_a_v1_file(self):
        self.refused(self.committed("W1"), "139", "not a DEF 139 ratio")
        self.refused(self.committed("W2"), "139", "not a DEF 139 ratio")

    def test_139_refuses_a_wrong_or_partial_file(self):
        good = self.ratio139("W1")
        self.G.check_ratio_definition(good, "139")          # the control: the good file passes
        K = self.G.KEY2
        cases = {
            "label not 0.13957": ({**good, "numerator": {**good["numerator"], "eavail_label": LABEL % (0.135, 0.93827)}}, "pion masses"),
            "one label missing": ({**good, "denominator": {k: v for k, v in good["denominator"].items() if k != "eavail_label"}}, "pion masses"),
            "two masses in a label": ({**good, "numerator": {**good["numerator"], "eavail_label": good["numerator"]["eavail_label"] + " pi+- +E-0.135, again"}}, "pion masses"),
            "no order3_receipt": ({k: v for k, v in good.items() if k != "order3_receipt"}, "receipt"),
            "a receipt with no sha256": ({**good, "order3_receipt": {"path": "/x"}}, "receipt"),
            "a non-hex receipt digest": ({**good, "order3_receipt": {"path": "/x", "sha256": "z" * 64}}, "receipt"),
            "a short receipt digest": ({**good, "order3_receipt": {"path": "/x", "sha256": "a" * 63}}, "receipt"),
            "an integer receipt digest": ({**good, "order3_receipt": {"path": "/x", "sha256": int("1" * 64)}}, "receipt"),
            "a second clause at the end of a label": ({**good, "numerator": {**good["numerator"], "eavail_label": good["numerator"]["eavail_label"] + " or pi+- +E-0.135"}}, "pion masses"),
            "a padded mass": ({**good, "numerator": {**good["numerator"], "eavail_label": good["numerator"]["eavail_label"].replace("+E-0.13957,", "+E-0.139570,")}}, "pion masses"),
            "a clause without its comma": ({**good, "denominator": {**good["denominator"], "eavail_label": "pi+- +E-0.13957"}}, "pion masses"),
            "a clause inside a word": ({**good, "denominator": {**good["denominator"], "eavail_label": "notpi+- +E-0.13957,"}}, "pion masses"),
            "a malformed clause": ({**good, "denominator": {**good["denominator"], "eavail_label": good["denominator"]["eavail_label"] + " pi+- +E"}}, "pion masses"),
            "a 135 declaration": ({**good, "eavail_definition": {"name": "135", "mass_pi_pm_gev": 0.135}}, "declares"),
            "no declaration": ({k: v for k, v in good.items() if k != "eavail_definition"}, "declares"),
            "both keys": ({**good, "shape_ratio": good[K]}, "only"),
            "no values": ({k: v for k, v in good.items() if k != K}, "only"),
        }
        for name, (r, msg) in cases.items():
            with self.subTest(name=name):
                self.refused(r, "139", msg)

    def test_an_unknown_definition_is_refused(self):
        for bad in ("140", "", "DEF139", 139, None):
            with self.subTest(bad=bad):
                with self.assertRaises(Exception) as cm:          # any other exception type is a FAIL, not an ERROR
                    self.G.check_ratio_definition(self.committed("W1"), bad)
                self.assertIsInstance(cm.exception, ValueError)
                self.assertIn("unknown E_avail definition", str(cm.exception))
                with self.assertRaisesRegex(ValueError, "unknown E_avail definition"):
                    self.G.install(self.sp, bad)

    def test_135_refuses_a_def139_file(self):
        self.refused(self.ratio139("W1"), "135", "in a DEF 135 run")
        self.refused(self.ratio139("W2"), "135", "in a DEF 135 run")
        self.refused({**self.committed("W1"), "eavail_definition": {"name": "139", "mass_pi_pm_gev": 0.13957}}, "135",
                     "this run is DEF 135")
        w1 = self.committed("W1")
        self.refused({**w1, self.G.KEY2: w1["shape_ratio"]}, "135", "in a DEF 135 run")   # a /1 file with the 139 key
        for bad in ("s5n-eavail-ratio/3", None, "s5e-shape-ratio/1x"):
            with self.subTest(schema=bad):
                self.refused({**w1, "schema": bad}, "135", "not a DEF 135 ratio")

    def test_a_translation_fed_back_is_refused_under_every_definition(self):
        t = self.G.check_ratio_definition(self.ratio139("W1"), "139")
        self.assertEqual(t["schema"], "s5n-eavail-ratio/1")
        for definition in (None, "135", "139"):
            with self.subTest(definition=definition):
                self.refused(t, definition)
        # only the guard's mark catches a translation stripped of its declaration and fed back at 135
        stripped = {k: v for k, v in t.items() if k != "eavail_definition"}
        self.refused(stripped, "135", "already translated")

    def test_install_is_idempotent_and_refuses_a_second_definition(self):
        s5e_deform.install_ratio_truth(self.sp)
        self.G.install(self.sp, "139")
        once = self.sp.truth_weight
        self.G.install(self.sp, "139")
        self.assertIs(self.sp.truth_weight, once)
        with self.assertRaisesRegex(ValueError, "installed for DEF 139"):
            self.G.install(self.sp, "135")

    def test_the_guard_refuses_to_install_before_the_dispatch(self):
        with self.assertRaisesRegex(ValueError, "install s5e_deform.install_ratio_truth first"):
            self.G.install(self.sp, "139")
        self.assertIs(self.sp.truth_weight, self.saved[0])   # nothing was installed

    def test_a_dispatch_reinstalled_after_the_guard_leaves_it_outermost(self):
        s5e_deform.install_ratio_truth(self.sp)
        self.G.install(self.sp, "139")
        guarded = self.sp.truth_weight
        import s5e_candidate                               # a candidate install after the guard (it calls the dispatch)
        s5e_candidate.install("B0")
        self.assertIs(self.sp.truth_weight, guarded)
        with self.assertRaisesRegex(ValueError, "not a DEF 139 ratio"):
            self.sp.truth_weight("ratio_nd", self.inputs, 1.0, self.committed("W2"))
        with self.assertRaisesRegex(ValueError, "installed for DEF 139"):
            self.G.install(self.sp, "135")

    def test_a_ratio_free_truth_is_untouched(self):
        s5e_deform.install_ratio_truth(self.sp)
        want = self.sp.truth_weight("nominal", self.inputs, 0.0, None)
        self.G.install(self.sp, "139")
        self.assertEqual(self.sp.truth_weight("nominal", self.inputs, 0.0, None).tobytes(), want.tobytes())


class Entry139(LegacyBase):
    """s5e_candidate139.py: the candidate install, then the guard at 139."""

    def setUp(self):
        super().setUp()
        import s5e_candidate139
        self.E = s5e_candidate139

    def test_the_139_entry_refuses_a_legacy_file_and_takes_a_def139_file(self):
        self.E.install("R")
        with self.assertRaisesRegex(ValueError, "not a DEF 139 ratio"):
            self.sp.truth_weight("eavail_shape", self.inputs, 1.0, self.committed("W1"))
        with self.assertRaisesRegex(ValueError, "not a DEF 139 ratio"):
            self.sp.truth_weight("ratio_nd", self.inputs, 1.0, self.committed("W2"))
        self.sp.truth_weight("ratio_nd", self.inputs, 1.0, self.ratio139("W2"))
        d = self.sp.code_digests()
        self.assertEqual(d["eavail_definition"], "139")
        self.assertEqual(d["ratio_guard139.py"], sha(HERE / "ratio_guard139.py"))
        self.assertEqual(d["s5e_candidate139.py"], sha(HERE / "s5e_candidate139.py"))
        self.assertEqual(d["candidate"], "R")

    def test_the_argv(self):
        calls = []
        saved = (self.E.install, self.E.s5n_pseudo.main)
        self.E.install = lambda c: calls.append(("install", c)) or {}
        self.E.s5n_pseudo.main = lambda argv: calls.append(("main", list(argv))) or 0
        try:
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(self.E.main(["--candidate", "B0", "--", "--npz", "x"]), 0)
                self.assertEqual(calls, [("install", "B0"), ("main", ["--npz", "x"])])
                calls.clear()
                for bad in (["--candidate", "Q", "--", "x"], ["--candidate", "R", "x"], ["--candidate", "R"]):
                    self.assertEqual(self.E.main(bad), 2)
                self.assertEqual(calls, [])
        finally:
            self.E.install, self.E.s5n_pseudo.main = saved

    def test_no_pinned_module_is_edited(self):
        import subprocess
        git = lambda *a: subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, check=True).stdout  # noqa: E731
        base = git("merge-base", "HEAD", "origin/main").decode().strip()      # this branch's base, not a moving main
        for rel in ("nd-unfolding/s5e_deform.py", "nd-unfolding/s5e_candidate.py", "nd-unfolding/s5n_pseudo.py"):
            with self.subTest(rel=rel):
                head = git("show", f"{base}:{rel}")
                self.assertEqual(hashlib.sha256(head).hexdigest(), sha(REPO / rel))

if __name__ == "__main__":
    unittest.main()
