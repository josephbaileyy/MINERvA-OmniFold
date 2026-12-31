#!/usr/bin/env python3
"""Tests of pseudo_ibu.py on made-up events: the 2D coverage test's draws, and a textbook unfolding of them written without ibu2.py (test_ibu2.py).
    python3 -B test_pseudo_ibu.py"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "few_vars")]
import pseudo_ibu as p  # noqa: E402
import test_ibu2 as tb  # noqa: E402
import test_pseudo_2d as t2  # noqa: E402

p2d, ibu2, lb = p.p2d, p.ibu2, p.lb
EDGES = [t2.EDGES[0], tb.PZ, *t2.EDGES[2:]]
TOY = f"{lb.READINGS[0]}_{p2d.ll5d.TOY_SEEDS['g18'][0]}"


def setUpModule():
    """The made-up events of test_pseudo_2d.py, in the 16 real bins of p-parallel; some of them where the rounding step matters."""
    x = mock.patch.object(t2, "EDGES", EDGES)
    unittest.addModuleCleanup(x.stop)
    x.start()
    i, b, r, f = t2.made_up()
    for k in ("MCgen", "MCreco"):
        i[k][:300, 0] = np.where(i[k][:300, 0] > 0, np.repeat(np.float32([.075, .325, .475]), 100), i[k][:300, 0])
    b["bkg_reco"][:90, 0] = np.repeat(np.float32([.075, .325, .475]), 30)
    i["denom_nd"] = t2.five_sums(i, i["w_truth"])
    own = i["w_truth"] * f
    ui, ub = dict(i, w_truth=own, w_reco=i["w_reco"] * f, denom_nd=t2.five_sums(i, own)), dict(b, bkg_w=b["bkg_w"] * 1.1)
    x = mock.patch.multiple(t2, INPUTS=i, BKG=b, R=r, FACTOR=f, OWN=own, UI=ui, UB=ub)
    unittest.addModuleCleanup(x.stop)
    x.start()


def by_hand(e):
    """The textbook's result for one experiment, ten iterations, background subtracted. A bin in which every simulated event drew a zero is 0 / 0 there, and nothing here."""
    a = {k: np.asarray(e[k]) for k in ("MCgen", "MCreco", "pass_truth", "pass_reco")} | {"measured": e["obs"], "true_counts": e["denom_nd"], "flux": e["flux"], "n_nucleons": e["n_nucleons"], "data_pot": e["data_pot"]}
    with np.errstate(invalid="ignore"):
        return np.nan_to_num(tb.textbook(a, {"bkg_reco": e["tmpl"]}, e["w_truth"], e["w_reco"], e["obs_counts"], e["tmpl_w"], np.asarray(p2d.driver.completeness_weights(e)))["subtracted", 10], nan=0.)


class Items(t2.Items):
    """test_pseudo_2d.py's own way through ll5d_b.run_item, with IBU."""

    def ibu(self, role, item, truth="g18", made=None):
        with mock.patch.object(p2d, "two_variables", p.binned):
            return self.item(role, item, truth, made)

    def test_every_item(self):
        """Result: the textbook's. Truth and draws: those of the 2D test's own product."""
        first, seen = p2d.ll5d.layout("all")[2][0], []
        real = ibu2.unfold
        with mock.patch.object(ibu2, "unfold", lambda e, b: seen.append(e) or real(e, b)):
            for role, item, made in (("central", "T", {}), ("block", first, {}), ("block", "GEANT_Pion_0", {("GEANT_Pion_0", "wt"): None}), ("stat", "7", {}), ("toy", TOY, {}), ("clipmean", "all", {})):
                with self.subTest(role=role, item=item):
                    arrays, meta = self.ibu(role, item, made=made)
                    np.testing.assert_allclose(arrays["side_xsec"], by_hand(seen[-1]), rtol=1e-9)
                    with contextlib.ExitStack() as s:
                        for x in self.stand_ins():
                            s.enter_context(x)
                        a2, m2 = self.item(role, item, made=made)
                    self.assertEqual(set(arrays), set(a2) - {"xsec_flat"})
                    for k in {"xtrue_flat", "side_xtrue"} & set(a2):
                        np.testing.assert_array_equal(arrays[k], a2[k])
                    self.assertEqual("side_xtrue" in arrays, role != "stat")
                    one, two = meta["two_variables"], dict(m2["two_variables"])
                    two.pop("w_sha256")
                    self.assertEqual(one, two)
                    self.assertEqual((meta["iters"], meta["estimator_seed"], meta["config"]), (10, None, p.SETTINGS["config"]))
                    self.assertEqual("rounding" in meta["ibu"], role == "stat")
                    self.assertEqual((meta["ibu"]["xsec_sha256"], len(meta["ibu"]["checks"]), set(meta["ibu"]["programs"])), (p2d.digest(arrays["side_xsec"]), 3, {"pseudo_ibu.py", "ibu2.py", "did.py"}))
                    json.dumps(meta["ibu"])

    def test_the_control(self):
        """The real data's place: what ibu2.py gives for the file's own events."""
        arrays, meta = self.ibu("control", "central2d", "data")
        e = p2d.sp.build_data(*p2d.chosen(t2.INPUTS, t2.BKG))
        out = ibu2.unfold(e, ibu2.Bins(e))[0]
        np.testing.assert_array_equal(arrays["side_xsec"], out["xsec"][0, 1])
        self.assertEqual((meta["ibu"]["unfolded_sha256"], meta["ibu"]["xsec_sha256"], set(arrays)), (ibu2.sha(out["unfolded"]), ibu2.sha(out["xsec"][0, -1]), {"side_xsec"}))

    def test_refusals(self):
        self.stops("no training", self.ibu, "seed", "T")
        self.stops("the only control", self.ibu, "control", "setA_b1", "data")
        self.stops("only for a detector variation", self.ibu, "central", "T", made={("GEANT_Pion_0", "wt"): None})
        self.stops("compared with the 2D test's products", p.binned, {}, None, {}, True)
        real = ibu2.unfold

        def bad(e, b):
            out, checks, facts = real(e, b)
            return out, checks | {"finite": {"pass": False}}, facts
        with mock.patch.object(ibu2, "unfold", bad):
            self.stops("ibu2.py's checks.*finite", self.ibu, "central", "T")

        def another(e, b):
            real(e, b)
            return p2d.toys.build_full(*p2d.chosen(t2.INPUTS, t2.BKG), t2.R, np.ones(t2.N), np.ones(t2.NB), 5, expectation=False) and real(e, b)
        with mock.patch.object(ibu2, "unfold", another):
            self.stops("isn't the one", self.ibu, "toy", TOY)

    test_the_side_grid_by_hand = test_a_wrong_product_is_refused = test_the_comparison_belongs_to_draws = test_with_the_real_unfolding = None


class Rounding(unittest.TestCase):
    def test_events_on_an_edge(self):
        x = np.float32([.075, .325, .475, .07, .33, .5, .0750001])
        up, down = x.astype(float) + 1e-10, x.astype(float) - np.spacing(x) * .49
        self.assertEqual(p.over_edges(x, x), {"can": 3, "moved": 0})
        self.assertEqual(p.over_edges(x, up), {"can": 3, "moved": 0})
        want = sum((float(v) >= e) != (float(d) >= e) for v, d, e in zip(x, down, (.075, .325, .475)))
        self.assertGreater(want, 0)
        self.assertEqual(p.over_edges(x, down), {"can": 3, "moved": want})
        with self.assertRaises(p2d.Stop):
            p.over_edges(x, up[1:])

    def test_a_replica(self):
        """Counted by comparing the bins of every event before and after."""
        run = p2d.Run({"universes": {}}, None, {})
        with p2d.replaced(run):
            e = p2d.mc.stat_experiment(t2.INPUTS, t2.BKG, t2.R, t2.STAT, 7)
        got = p.rounding({"inputs": t2.INPUTS, "bkg": t2.BKG}, e)
        i, small = t2.INPUTS, p2d.inside(t2.BKG["bkg_reco"], EDGES)[1]
        b = lambda x: np.searchsorted(ibu2.PUB, np.asarray(x, float), side="right")  # noqa: E731
        for name, old, new in (("true", i["MCgen"][i["pass_truth"], 0], e["MCgen"][i["pass_truth"], 0]), ("reconstructed", i["MCreco"][i["pass_reco"], 0], e["MCreco"][i["pass_reco"], 0]),
                               ("background", t2.BKG["bkg_reco"][small, 0], e["tmpl"][:, 0])):
            self.assertEqual(got[name]["moved"], int(np.sum(b(old) != b(new))))
            self.assertEqual(got[name]["can"], int(np.isin(old, np.float32([.075, .325, .475])).sum()))
            self.assertGreater(got[name]["moved"], 0)


class Command(unittest.TestCase):
    def test_the_command(self):
        said, seen = io.StringIO(), []
        old = {k: getattr(p2d, k) for k in (*p.OURS, "two_variables")}

        def ll5d_main(rest):
            seen.append((lb.TAG, lb.SCHEMA, lb.run_item.__qualname__))
            return 0
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said), tempfile.TemporaryDirectory() as d:
            for argv in ([], ["--variables", "pt,pz,eavail,q3,W", "--", "unfold"], ["--", "unfold", "--variables", "pt,pz"]):
                self.assertEqual(p.main(argv), 2)
            m = {"map": {"sha256": "x"}}
            some = ("--variables", "pt,pz", "--own", "a", "--expect-own-sha256", "h", "--map", "m")
            new = ("--detector-2d", "d", "--detector-2d-list", "l", "--expect-detector-2d-list-sha256", "h")
            with mock.patch.object(lb, "main", ll5d_main), mock.patch.object(p2d.own139, "read_list", lambda *a: m), mock.patch.object(p2d.own139, "read_map", lambda *a: None), \
                    mock.patch.object(p2d.own139, "bytes_of", lambda f: b""), mock.patch.object(p2d, "detector_list", lambda *a: {"some": "files"}):
                for more, rc in (((), 0), (new, 0), (("--compare-draws",), 1)):
                    self.assertEqual(p.main([*some, *more, "--", "unfold", "--role", "block", "--out", d + "/new"]), rc, said.getvalue())
        self.assertEqual(seen, [("pibu", "pibu/1", "binned.<locals>.run_item"), ("pibuv2", "pibu/1", "binned.<locals>.run_item")])
        self.assertIn("compared with the 2D test's products", said.getvalue())
        self.assertEqual({k: getattr(p2d, k) for k in old}, old)


if __name__ == "__main__":
    unittest.main()
