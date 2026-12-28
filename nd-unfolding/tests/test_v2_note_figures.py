#!/usr/bin/env python3
"""Tests of v2_note_figures.py on a MADE-UP readout of realistic size, written in OUTPUT-FORMAT.md's layout."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import v2_note_figures as F  # noqa: E402

GRID = (14, 16, 7, 7, 6)
BLANK = [21, 28, 29, 30, 35, 36, 37, 38, 39, 42, 43, 44, 45, 46, 47]                 # the real (E_avail, q3) bins without a simulated event
RUN139 = F.REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-projection-20261222/run-139"


def write_readout(root: Path, seed: int = 1, definition: str = "139") -> Path:
    """Our result is MINERvA's times about 1.02; the hadronic views are about 1.1 times a made-up prior."""
    r, M = np.random.default_rng(seed), F.minerva({})
    rep = np.flatnonzero(M["f"] > 0)[1:]                                            # one reported bin left blank
    m205 = M["f"][rep] * r.normal(1.02, 0.03, rep.size)
    grid, tune = np.zeros(224), np.zeros(224)
    grid[rep], tune[rep] = m205, M["tune"][rep]
    grid, tune = grid.reshape(14, 16), tune.reshape(14, 16)
    total = grid.sum()

    def view(f, prior, cells):
        s = 0.06 * f
        return {"cells": [int(c) for c in cells], "f_B": f.tolist(), "sigma": s.tolist(), "prior_tune_v1": prior.tolist(),
                "ratio_to_prior": (f / prior).tolist(), "ratio_to_prior_sigma": (s / prior).tolist()}
    q3 = r.uniform(0.3, 1, (7, 7))
    q3.flat[BLANK] = 0
    q3 *= total / q3.sum()
    eav_true = np.array([0.075, 0.062, 0.115, 0.17, 0.18, 0.20, 0.198]) * total
    q3 *= (eav_true / q3.sum(1))[:, None]
    w = r.uniform(0.2, 1, (7, 6))
    w *= (eav_true / w.sum(1))[:, None]
    up3, upw = r.normal(1.1, 0.1, (7, 7)), r.normal(1.1, 0.1, (7, 6))
    c3 = np.flatnonzero(q3 > 0)
    views = {"M205": view(m205, M["tune"][rep], rep), "P-pT": view(grid.sum(1), tune.sum(1), range(14)), "P-pz": view(grid.sum(0), tune.sum(0), range(16)),
             "J-Eav-q3": view(q3.ravel()[c3], (q3 / up3).ravel()[c3], c3), "J-Eav-W": view(w.ravel(), (w / upw).ravel(), range(42)),
             "P-q3": view(q3.sum(0), (q3 / up3).sum(0), range(7)), "P-Eav": view(q3.sum(1), (q3 / up3).sum(1), range(7))}
    each = (m205 - M["f"][rep]) / np.sqrt(np.diag(M["V"]))[rep]
    status = "MADE-UP NUMBERS"
    for d in ("projection", "comparison"):
        (root / d).mkdir(parents=True)
    raw = json.dumps({"status": status, "definition": definition, "views": views}).encode()
    (root / "projection/projection.json").write_bytes(raw)
    controls = json.dumps({"status": status, "pass": True, "failed": [], "outputs_sha256": {"projection.json": hashlib.sha256(raw).hexdigest()}}).encode()
    (root / "projection/controls.json").write_bytes(controls)
    (root / "comparison/comparison.json").write_text(json.dumps({"status": status, "controls_sha256": hashlib.sha256(controls).hexdigest(), "with_minerva_M205": {"difference_over_minerva_sigma": {
        "mean": float(each.mean()), "spread": float(each.std(ddof=1)), "each": each.tolist()}}}))
    return root


def write_genie(root: Path) -> dict:
    """Five files per sample; the sample without 2p2h is lower below 0.4 GeV."""
    root.mkdir()
    pins, r = {}, np.random.default_rng(2)
    share = np.array([0.065, 0.045, 0.095, 0.165, 0.18, 0.2, 0.2]) * 2.9e-38
    for s, more in (("genie_cv", 0.0), ("genie_mec", 1.0)):
        pins[s] = {}
        want = share + more * np.array([2e-40, 2.5e-40, 5e-40, 2e-40, 0, 0, 0])
        for k in range(5):
            x = want * (1 + 1e-4 * r.normal(size=7))
            one = np.zeros(GRID)
            vol = np.diff(F.OUR_PT)[3] * np.diff(F.PZ)[2] * np.diff(F.EAV) * np.diff(F.Q3)[1] * np.diff(F.W)[0]
            one[3, 2, :, 1, 0] = x / vol
            p = root / f"{s}_{k}.npz"
            np.savez(p, xsec_flat=one.ravel())
            pins[s][p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
    return pins


class Projected(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.readout, cls.pins = write_readout(cls.root / "readout"), write_genie(cls.root / "genie")
        with mock.patch.object(F, "GENIE", cls.pins):
            cls.rc = F.main(["projected", "--readout", str(cls.readout), "--genie", str(cls.root / "genie"), "--out", str(cls.root / "out")])
        cls.rec = json.loads((cls.root / "out/figures.json").read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_file_the_note_uses(self):
        self.assertEqual(self.rc, 0)
        self.assertEqual({p.stem for p in (self.root / "out").glob("*.pdf")},
                         {"MEFHC_5iter_xsec_proj_legend", "MEFHC_5iter_xsec_proj_pt", "MEFHC_5iter_xsec_proj_pz", "MEFHC_5iter_pull_full",
                          "q3_excess_projection", "paper_fig2_joint", "mode_decomp_mec_eavail_central"})

    def test_muon_spectra_are_densities(self):
        P = json.loads((self.readout / "projection/projection.json").read_text())["views"]
        for v, e in (("P-pT", F.PT), ("P-pz", F.PZ)):
            got = self.rec["muon_projections"][v]
            np.testing.assert_allclose(np.array(got["ours"]) * np.diff(e), P[v]["f_B"], rtol=1e-14)
            np.testing.assert_allclose(np.sum(np.array(got["minerva"]) * np.diff(e)), F.minerva({})["f"].sum(), rtol=1e-12)

    def test_blank_cells_stay_blank(self):
        z = np.array(self.rec["q3"]["map_rows_are_E_avail"], float)
        self.assertEqual(int(np.isnan(z).sum()), self.rec["q3"]["blank_cells"])
        self.assertEqual(self.rec["q3"]["blank_cells"], 15)
        self.assertTrue(np.isnan(z[6, 0]) and np.isfinite(z[0, 6]))                  # rows are E_avail, columns q3

    def patches(self, figure, few):
        """The hatched rectangles that a figure draws, by panel: the lower left corners (column, row)."""
        P = json.loads((self.readout / "projection/projection.json").read_text())["views"]
        with tempfile.TemporaryDirectory() as t, mock.patch.object(F, "FEW", few), mock.patch.object(F.plt, "close"):
            figure(P, Path(t), "MADE-UP NUMBERS")
            fig = F.plt.gcf()
        try:
            return [[p.get_xy() for p in ax.patches if p.get_hatch()] for ax in fig.axes if any(p.get_hatch() for p in ax.patches)]
        finally:
            F.plt.close(fig)

    def test_bins_with_few_events_are_hatched(self):
        # E_avail 0.2 to 0.4 with q3 0 to 0.2; 0.4 to 0.8 with 0.2 to 0.4; 0.8 to 1.5 with 0.6 to 0.8
        want = [(F.Q3.tolist().index(q), F.EAV.tolist().index(e)) for e, q in ((0.2, 0), (0.4, 0.2), (0.8, 0.6))]
        self.assertEqual(self.patches(F.q3_figure, F.FEW), [want])
        self.assertEqual(self.rec["q3"]["hatched_bins_simulated_events"], {"14": 39, "22": 87, "31": 36})
        self.assertEqual(self.patches(F.joint_figure, F.FEW), [])
        self.assertEqual(self.patches(F.joint_figure, {**F.FEW, "J-Eav-W": {8: 12}}), [[(2, 1)], [(2, 1)]])  # both panels

    def scales(self, figure, view, cell, ratio, few):
        """Each colour bar's (limits, pointed ends) when the bin ``cell`` of ``view`` has this ratio to the prior."""
        P = json.loads((self.readout / "projection/projection.json").read_text())["views"]
        i, prior = P[view]["cells"].index(cell), P[view]["prior_tune_v1"]
        P[view]["ratio_to_prior"][i], P[view]["f_B"][i] = ratio, ratio * prior[i]
        got, real = [], F.plt.Figure.colorbar
        def note(fig, im, **kw):
            got.append((im.get_clim(), kw["extend"]))
            return real(fig, im, **kw)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(F, "FEW", {**F.FEW, view: few}), mock.patch.object(F.plt.Figure, "colorbar", note):
            figure(P, Path(t), "MADE-UP NUMBERS")
        return got

    def test_hatched_bins_do_not_set_the_colour_scale(self):
        for figure, view, cell in ((F.q3_figure, "J-Eav-q3", 22), (F.joint_figure, "J-Eav-W", 8)):
            mild, high, low = (self.scales(figure, view, cell, x, {cell: 9}) for x in (1.0, 40.0, -40.0))
            self.assertEqual([[lim for lim, _ in s] for s in (high, low)], [[lim for lim, _ in mild]] * 2)
            self.assertEqual([{end for _, end in s} for s in (mild, high, low)], [{"neither"}, {"max"}, {"min"}])
            plain = self.scales(figure, view, cell, 40.0, {})                        # the same bin, not hatched, does set it
            self.assertTrue(all(a[1] > 2 * b[1] and end == "neither" for (a, end), (b, _) in zip(plain, mild)))
        z = np.array([[-9.0, 1.1, 9.0]])
        self.assertEqual(F.beyond(z, F.centred(z, 1.0, 0.1, {0: 1, 2: 1})), "both")

    def test_a_blank_bin_cannot_be_hatched(self):
        with self.assertRaisesRegex(F.Stop, "blank in the readout"):
            self.patches(F.q3_figure, {**F.FEW, "J-Eav-q3": {21: 5}})

    @unittest.skipUnless((RUN139 / "bin-counts.json").exists(), "ens-build's counts are not in this checkout")
    def test_the_hatched_bins_are_the_counted_ones(self):
        views = json.loads((RUN139 / "bin-counts.json").read_text())["views"]
        drawn = ("M205", "P-pT", "P-pz", "J-Eav-q3", "J-Eav-W", "P-q3", "P-Eav")
        few = {v: {int(k): n for k, n in views[v]["events"].items() if 0 < n < 100} for v in drawn}
        self.assertEqual({v: b for v, b in few.items() if b}, {v: b for v, b in F.FEW.items() if b})
        self.assertEqual([int(k) for k, n in views["J-Eav-q3"]["events"].items() if n == 0], BLANK)
        self.assertEqual((views["M205"]["edges"]["pt"], views["M205"]["edges"]["pz"]), (F.PT.tolist(), F.PZ.tolist()))

    def difference(self, value, few):
        """The difference map when bin 216's difference is ``value``: colour limits, pointed ends, hatched corners, the histogram's total."""
        P, C = (json.loads((self.readout / n).read_text()) for n in ("projection/projection.json", "comparison/comparison.json"))
        C["with_minerva_M205"]["difference_over_minerva_sigma"]["each"][P["views"]["M205"]["cells"].index(216)] = value
        with tempfile.TemporaryDirectory() as t, mock.patch.object(F, "FEW", {**F.FEW, "M205": few}), mock.patch.object(F.plt, "close"):
            F.difference_map(P["views"], C, Path(t), "MADE-UP NUMBERS")
            fig = F.plt.gcf()
        try:
            a, b, bar = fig.axes
            return (a.collections[0].get_clim(), bar._colorbar.extend, [p.get_xy() for p in a.patches if p.get_hatch()],
                    sum(p.get_height() for p in b.patches), a.collections[0].get_array().reshape(16, 14)[8, 13])
        finally:
            F.plt.close(fig)

    def test_the_difference_map(self):
        filled = len(json.loads((self.readout / "projection/projection.json").read_text())["views"]["M205"]["cells"])
        corner = (F.PT.tolist().index(2.5), F.PZ.tolist().index(6))
        for value, end in ((0.5, "neither"), (50.0, "max"), (-50.0, "min")):
            clim, extend, corners, total, there = self.difference(value, F.FEW["M205"])
            self.assertEqual((extend, corners, total, there), (end, [corner], filled, value))     # the histogram keeps every bin
            self.assertLess(clim[1], 10)
        self.assertEqual(self.difference(50.0, {})[:3], ((-50.0, 50.0), "neither", []))

    def test_2p2h_numbers(self):
        r = self.rec["two_p_two_h"]
        f, cv, mec = (np.array(r[k]) for k in ("ours", "genie", "genie_mec"))
        b = r["below_0.4_GeV"]
        share = 100 * sum(mec[:3] - cv[:3]) / sum(f[:3] - cv[:3])
        self.assertAlmostEqual(b["share_closed_percent"], share, places=9)
        self.assertGreater(abs(share - b["share_closed_percent_NOT_FOR_THE_NOTE_sum_of_dsigma_dE"]), 0.1)
        e = [100 * (f[i] / cv[i] - 1) for i in range(3)]
        self.assertEqual((b["smallest_excess_percent"], b["largest_excess_percent"]), (min(e), max(e)))
        left = [100 * (f[i] / mec[i] - 1) for i in range(3)]
        k = left.index(max(left))
        self.assertEqual(b["largest_remaining_gap"], {"bin_edges_GeV": F.EAV[k:k + 2].tolist(), "percent": left[k]})
        self.assertAlmostEqual(r["share_of_ours_in_3_to_100_GeV_percent"], 100 * f[6] / sum(f), places=9)
        self.assertEqual((b["sentences_hold"], b["why_not"]), (True, []))
        np.testing.assert_allclose(cv[:3], np.array([0.065, 0.045, 0.095]) * 2.9e-38, rtol=1e-3)

    def test_2p2h_from_the_binned_numbers(self):
        """An earlier run's figures.json in place of the event files: every picture and every number the same; another readout's numbers are refused."""
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            first = self.root / "out/figures.json"
            with mock.patch("builtins.print"):
                self.assertEqual(F.main(["projected", "--readout", str(self.readout), "--genie", str(first), "--out", str(t / "out")]), 0)
            names = sorted(p.name for p in (self.root / "out").glob("*.pdf"))
            self.assertIn("mode_decomp_mec_eavail_central.pdf", names)
            for n in names:
                self.assertEqual((t / "out" / n).read_bytes(), (self.root / "out" / n).read_bytes(), n)
            again = json.loads((t / "out/figures.json").read_text())
            self.assertEqual({k: v for k, v in again.items() if k != "inputs_sha256"}, {k: v for k, v in self.rec.items() if k != "inputs_sha256"})
            self.assertEqual(again["inputs_sha256"]["figures.json"], hashlib.sha256(first.read_bytes()).hexdigest())
            for key, value, why in (("ours", [2 * x for x in self.rec["two_p_two_h"]["ours"]], "another readout"), ("genie", [1.0], "malformed")):
                bad = json.loads(first.read_text())
                bad["two_p_two_h"][key] = value
                (t / "bad.json").write_text(json.dumps(bad))
                with self.assertRaises(F.Stop) as e:
                    F.projected(self.readout, t / "bad.json", t)
                self.assertIn(why, str(e.exception))
            (t / "bad.json").write_text(json.dumps(self.rec | {"status": "PRELIMINARY"}))
            with self.assertRaises(F.Stop):
                F.projected(self.readout, t / "bad.json", t)

    def test_2p2h_sentences_that_do_not_hold(self):
        P = json.loads((self.readout / "projection/projection.json").read_text())["views"]
        def numbers(scale):
            v = {**P["P-Eav"], "f_B": (np.array(P["P-Eav"]["f_B"]) * scale).tolist()}
            with tempfile.TemporaryDirectory() as t, mock.patch.object(F, "GENIE", self.pins):
                return F.mec_figure({"P-Eav": v}, self.root / "genie", {}, Path(t), "MADE-UP NUMBERS")["below_0.4_GeV"]
        one = numbers(np.array([1, 0.6, 1, 1, 1, 1, 1]))                                # the second bin falls below GENIE
        self.assertFalse(one["sentences_hold"])
        self.assertIn("not above GENIE", one["why_not"][0])
        cv, mec = (np.array(self.rec["two_p_two_h"][k]) for k in ("genie", "genie_mec"))
        close = numbers((cv + 0.5 * (mec - cv)) / np.array(P["P-Eav"]["f_B"]))       # ours above GENIE, but 2p2h overshoots
        self.assertEqual(close["why_not"], ["the share closed is not between 0 and 100%"])
        self.assertAlmostEqual(close["share_closed_percent"], 200, places=6)

    def stop(self, change) -> str:
        """The message of a run on a changed copy of the readout."""
        with tempfile.TemporaryDirectory() as t:
            root = write_readout(Path(t) / "r")
            change(root)
            with mock.patch.object(F, "GENIE", self.pins), self.assertRaises(F.Stop) as e:
                F.projected(root, self.root / "genie", Path(t))
            return str(e.exception)

    def test_refusals(self):
        def edit(name, **kw):
            def f(root):
                d = json.loads((root / name).read_text())
                (root / name).write_text(json.dumps({**d, **kw}))
            return f
        self.assertIn("controls did not pass", self.stop(edit("projection/controls.json", **{"pass": False})))
        self.assertIn("controls did not pass", self.stop(edit("projection/controls.json", failed=["control 3"])))
        self.assertIn("not the one its controls", self.stop(edit("projection/projection.json", extra=1)))
        self.assertIn("different statuses", self.stop(edit("comparison/comparison.json", status="PRELIMINARY")))

    def test_a_comparison_from_another_projection_is_refused(self):
        def swap(root):
            other = write_readout(root / "other", seed=2)                            # valid by itself, and with the same status
            (root / "comparison/comparison.json").write_bytes((other / "comparison/comparison.json").read_bytes())
        self.assertIn("made from another projection", self.stop(swap))

        def drop(root):
            p = root / "comparison/comparison.json"
            p.write_text(json.dumps({k: v for k, v in json.loads(p.read_text()).items() if k != "controls_sha256"}))
        self.assertIn("made from another projection", self.stop(drop))

    def test_another_definition_is_refused(self):
        def swap(root):                                                              # consistent in every other way
            other = write_readout(root / "other", definition="135")
            for n in ("projection/projection.json", "projection/controls.json", "comparison/comparison.json"):
                (root / n).write_bytes((other / n).read_bytes())
        self.assertIn("definition is '135'", self.stop(swap))

    def test_a_changed_genie_file_is_refused(self):
        bad = {s: dict.fromkeys(v, "0" * 64) for s, v in self.pins.items()}
        with mock.patch.object(F, "GENIE", bad), self.assertRaises(F.Stop):
            F.genie_eavail(self.root / "genie", "genie_cv", {})


class Separate2D(unittest.TestCase):
    def test_numbers(self):
        with tempfile.TemporaryDirectory() as t:
            rec = F.main(["separate2d", "--out", t + "/o"]), json.loads(Path(t, "o/figures.json").read_text())
        self.assertEqual(rec[0], 0)
        with np.load(F.REPO / F.Q2D[0]) as z:
            cells, x, Q = z["cells"], z["x"], z["Q"]
        got = rec[1]["muon_separate_2d"]
        for name, edges, other, pick in (("pT", F.OUR_PT, F.PZ, cells // 16), ("p_parallel", F.PZ, F.OUR_PT, cells % 16)):
            wide = np.diff(other)[cells % 16 if name == "pT" else cells // 16]
            for k in range(edges.size - 1):
                on = np.flatnonzero(pick == k)
                self.assertAlmostEqual(got[name]["value"][k] / sum(x[i] * wide[i] for i in on), 1, places=12)
                var = sum(wide[i] * Q[i, j] * wide[j] for i in on for j in on)
                self.assertAlmostEqual(got[name]["sigma"][k] ** 2 / var, 1, places=9)


class Outline(unittest.TestCase):
    """The black line around the bins of a list: --outline."""
    Z = np.arange(6.0).reshape(2, 3)

    def edges(self, places, z=None):
        """The black unit segments drawn, each as its two sorted corners; the white ones must be the same, wider and below."""
        fig, ax = F.plt.subplots()
        F.outline(ax, self.Z if z is None else z, places)
        got = {c: sorted(tuple(sorted(zip(map(int, line.get_xdata()), map(int, line.get_ydata())))) for line in ax.lines if line.get_color() == c) for c in ("black", "white")}
        width, order = ({line.get_color(): f(line) for line in ax.lines} for f in (lambda x: x.get_linewidth(), lambda x: x.get_zorder()))
        F.plt.close(fig)
        self.assertEqual(got["black"], got["white"])
        if got["black"]:
            self.assertGreater(width["white"], width["black"])
            self.assertLess(order["white"], order["black"])
        return got["black"]

    def test_one_cell_has_four_sides(self):
        self.assertEqual(self.edges([(1, 2)]), [((2, 1), (2, 2)), ((2, 1), (3, 1)), ((2, 2), (3, 2)), ((3, 1), (3, 2))])
        self.assertEqual(self.edges([]), [])

    def test_neighbours_share_one_line_around_both(self):
        both = self.edges([(0, 2), (1, 2)])
        self.assertEqual(len(both), 6)
        self.assertNotIn(((2, 1), (3, 1)), both)                                    # the side between them
        self.assertEqual(len(self.edges([(0, 0), (1, 1)])), 8)                      # touching at a corner: two outlines

    def test_wrong_bins_are_refused(self):
        blank = self.Z.copy()
        blank[1, 2] = np.nan
        for places, z in (([(1, 2)], blank), ([(2, 0)], None), ([(0, 3)], None), ([(-1, 0)], None), ([(0, 1), (0, 1)], None)):
            with self.assertRaises(F.Stop):
                self.edges(places, z)

    def test_the_list(self):
        with tempfile.TemporaryDirectory() as t:
            p, used = Path(t) / "marks.json", {}
            self.assertEqual(F.bins_to_outline(None, used), {"J-Eav-W": [], "J-Eav-q3": []})
            self.assertEqual(used, {})
            p.write_text('{"rule": "text", "J-Eav-W": [5, 11], "J-Eav-q3": [12]}')
            self.assertEqual(F.bins_to_outline(p, used), {"J-Eav-W": [5, 11], "J-Eav-q3": [12]})
            self.assertEqual(used, {"marks.json": hashlib.sha256(p.read_bytes()).hexdigest()})
            for bad in ('{"J-Eav-W": [5], "J-Eav-q3": []}', '{"J-Eav-W": [5.0], "J-Eav-q3": [12]}', '{"J-Eav-W": ["5"], "J-Eav-q3": [12]}'):
                p.write_text(bad)
                with self.assertRaises(F.Stop):
                    F.bins_to_outline(p, {})

    def test_the_right_bins_of_the_two_figures(self):
        with tempfile.TemporaryDirectory() as t:
            P = json.loads((write_readout(Path(t) / "r") / "projection/projection.json").read_text())["views"]
            for figure, marked, want in ((F.q3_figure, [12], [[(1, 5)]]), (F.joint_figure, [5, 11, 17], [[(0, 5), (1, 5), (2, 5)]] * 2)):
                with mock.patch.object(F, "outline") as drawn, mock.patch.object(F, "save"):
                    rec = figure(P, Path(t), "MADE-UP NUMBERS", marked)
                self.assertEqual([c.args[2] for c in drawn.call_args_list], want)
                self.assertEqual(rec["outlined_bins"], marked)
                with mock.patch.object(F, "save"):
                    self.assertNotIn("outlined_bins", figure(P, Path(t), "MADE-UP NUMBERS"))
            F.plt.close("all")


class Printing(unittest.TestCase):
    def test_number(self):
        self.assertEqual([F.number(v, ".1f") for v in (-0.04, -0.06, 0.0, 2.0)], ["0.0", "\u22120.1", "0.0", "2.0"])


if __name__ == "__main__":
    unittest.main()
