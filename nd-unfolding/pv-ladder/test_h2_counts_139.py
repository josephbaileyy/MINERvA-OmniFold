#!/usr/bin/env python3
"""Tests of h2_counts_139.py: python3 -B pv-ladder/test_h2_counts_139.py. No event file is needed; the 135 MeV files are the committed ones."""
import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import h2_counts_139 as P

h2, s1 = P.h2, P.s1
DATA = ("measured", "measured_weights", "measured_pass_reco", "bkg_reco")
SCAN, READOUT = P.committed()


def rows(seed=3, n=60000):
    """(simulated arrays at 135, the same with other true available energies): made up, with every box and cell filled."""
    g = np.random.default_rng(seed)
    top = np.array([s1.FINE[a][-1] for a in s1.AXES])
    mid = np.array([s1.H2_EDGES[a][1] for a in s1.AXES])
    upper = g.random((n, 5)) < 0.5
    low = np.array([s1.FINE[a][0] for a in s1.AXES])
    gen = np.where(upper, mid + g.random((n, 5)) * (np.minimum(top, 3 * mid) - mid), low + g.random((n, 5)) * (mid - low))
    reco = gen * (1 + 0.3 * g.normal(size=(n, 5)))
    d = {"MCgen": gen.astype(np.float32), "MCreco": reco.astype(np.float32), "pass_reco": g.random(n) < 0.7, "pass_truth": g.random(n) < 0.9,
         "w_truth": g.uniform(1, 3, n), "w_reco": g.uniform(1, 3, n)}
    new = dict(d, MCgen=d["MCgen"].copy())
    new["MCgen"][:, 2] = np.maximum(0, new["MCgen"][:, 2] - 0.1 * g.random(n))
    return d, new


def as_scan(d):
    st = h2.stats_from_rows(d)
    b = [st.of([c]) for c in range(32)]
    s = {k: [x[k] for x in b] for k in (*P.FIGURES, "reported")}
    return s | {"n_reported": sum(s["reported"])}, READOUT | {"reporting_cells": [{"id": c["id"], "h2_cells": c["h2_cells"]} | st.of(c["h2_cells"])
                                                                                 for c in READOUT["reporting_cells"]]}


def box(x):
    """The H2 box of each row, or -1: counted without the fine grid."""
    c, ok = np.zeros(len(x), int), np.ones(len(x), bool)
    for k, a in enumerate(s1.AXES):
        lo, mid, hi = s1.H2_EDGES[a]
        v = x[:, k].astype(float)
        ok &= (v >= lo) & (v <= hi)
        c = 2 * c + (v >= mid)
    return np.where(ok, c, -1)


class Control(unittest.TestCase):
    def test_the_committed_files_pass(self):
        P.control(SCAN, READOUT)
        self.assertEqual((sum(SCAN["reported"]), len(READOUT["reporting_cells"])), (27, 16))

    def test_every_committed_number_it_uses_is_checked(self):
        def fails(scan, readout, text):
            with self.assertRaisesRegex(P.Stop, text):
                P.control(scan, readout)
        for key in P.FIGURES:
            for i in range(16):
                r = copy.deepcopy(READOUT)
                if key == "mc_neff_truth" and len(r["reporting_cells"][i]["h2_cells"]) > 1:
                    continue                                                   # of a merged cell: not in the committed scan
                r["reporting_cells"][i][key] *= 1 + 1e-8
                fails(SCAN, r, f"R{i:02d}")
        s = copy.deepcopy(SCAN)
        s["reported"][17] = True
        fails(s, READOUT, "support rule")
        for key in ("expected_reco_signal", "truth_selected"):
            s = copy.deepcopy(SCAN)
            s[key][25] = 999.0
            fails(s, READOUT, "support rule")
        fails(SCAN | {"n_reported": 26}, READOUT, "support rule")
        r = copy.deepcopy(READOUT)
        r["reporting_cells"][2]["h2_cells"], r["reporting_cells"][3]["h2_cells"] = [5], [4]
        fails(SCAN, r, "committed map")
        r = copy.deepcopy(READOUT)
        r["reporting_cells"][0]["id"] = 1
        fails(SCAN, r, "committed map")
        r = copy.deepcopy(READOUT)
        r["unreported_boxes"] = [[2], [6], [10]]
        fails(SCAN, r, "committed map")
        r = copy.deepcopy(READOUT)
        r["reporting_cells"][9]["h2_cells"].remove(17)
        r["unreported_boxes"].append([17])
        fails(SCAN, r, "committed map")

    def test_a_merged_cell_must_hold_at_least_its_boxes_own_signal(self):
        r = copy.deepcopy(READOUT)
        for k in ("purity", "stability"):
            r["reporting_cells"][13][k] *= 0.5                                 # still fits the third check, but loses signal
        with self.assertRaisesRegex(P.Stop, "R13: its bin purity"):
            P.control(SCAN, r)

    def test_a_changed_file_is_refused(self):
        for p in P.PINS:
            with mock.patch.dict(P.PINS, {p: "0" * 64}), self.assertRaisesRegex(P.Stop, p.name):
                P.committed()


class Count(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old, cls.new = rows()
        cls.scan, cls.readout = as_scan(cls.old)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.npz = cls.dir / "events.npz"
        # every array with data events, and any other: written so that it can't be read
        broken = {k: np.array([object], dtype=object) for k in (*DATA, "something_else")}
        with mock.patch("pickle.dump", lambda a, f, **k: f.write(b"no data here")):
            np.savez(cls.npz, **cls.new, **broken)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_make(self, name, npz=None, scan=None):
        out, text = self.dir / name, io.StringIO()
        npz = npz or self.npz
        with mock.patch.object(P, "committed", lambda: (scan or self.scan, self.readout)), mock.patch.object(P, "EVENTS_SHA", P.file_sha(self.npz)), \
                contextlib.redirect_stdout(text):
            rc = P.main(["make", "--npz", str(npz), "--out", str(out)])
        return rc, out, text.getvalue()

    def test_it_works_when_no_data_array_can_be_read(self):
        z = np.load(self.npz, allow_pickle=False)
        for k in DATA:
            with self.assertRaises(ValueError):
                z[k]
        rc, out, text = self.run_make("a.json")
        self.assertEqual(rc, 0, text)
        r = json.loads(out.read_text())
        self.assertEqual(sorted(r["arrays_opened"]), sorted(h2.MC_KEYS))
        self.assertEqual(text, f"control 135: PASS\nwritten: a.json {P.file_sha(out)}\n")       # no number is printed

    def test_other_arrays_are_refused(self):
        sim = P.Simulation(self.npz)
        for k in (*DATA, "something_else", "edges_0"):
            with self.assertRaises(PermissionError):
                sim[k]
        self.assertEqual(sim.opened, [])

    def test_the_numbers_against_a_second_count(self):
        r = P.count(self.new, self.scan, self.readout)
        for d, m in ((self.old, "135"), (self.new, "139")):
            t, x = box(d["MCgen"]), box(d["MCreco"])
            pt, pr, wt, wr = (d[k] for k in ("pass_truth", "pass_reco", "w_truth", "w_reco"))
            for c in r["cells"]:
                gen, rec = np.isin(t, c["h2_cells"]) & pt, np.isin(x, c["h2_cells"]) & pr
                inside, all_reco, made = wr[gen & rec].sum(), wr[rec].sum(), wr[gen & pr].sum()
                for k, want in (("purity", inside / all_reco), ("stability", inside / made), ("expected_reco_signal", all_reco), ("truth_selected", wt[gen].sum()),
                                ("mc_neff_truth", wt[gen].sum() ** 2 / (wt[gen] ** 2).sum())):
                    self.assertAlmostEqual(c[f"{k}_{m}"] / want, 1, places=11)
            for b in r["boxes"]:
                a, s = wr[(x == b["box"]) & pr].sum(), wt[(t == b["box"]) & pt].sum()
                self.assertAlmostEqual(b[f"expected_reco_signal_{m}"] / a, 1, places=11)
                self.assertAlmostEqual(b[f"truth_selected_{m}"] / s, 1, places=11)
                self.assertEqual(b[f"reported_{m}"], bool(a >= 1000 and s >= 1000))
        self.assertGreater(max(abs(c["stability_139"] - c["stability_135"]) for c in r["cells"]), 1e-3)
        self.assertLess(r["largest_change_of_truth_selected_summed_over_available_energy"], 1e-6)
        for m, mass in (("135", "135"), ("139", "139.57")):
            kept = [c[f"stability_{m}"] for c in r["cells"]]
            self.assertEqual(r["summary"][mass]["own_signal_kept_R02_R06_R10_R15"], [min(kept[i] for i in P.WEAK), max(kept[i] for i in P.WEAK)])
            self.assertEqual(r["summary"][mass]["boxes_supported"], sum(b[f"reported_{m}"] for b in r["boxes"]))

    def test_a_cell_that_loses_support_and_a_changed_true_weight_are_shown(self):
        light = dict(self.new, w_truth=np.where(box(self.new["MCgen"]) == 4, 1e-3, self.new["w_truth"]))
        r = P.count(light, self.scan, self.readout)
        self.assertEqual([c["cell"] for c in r["cells"] if not c["supported_139"]], ["R02"])
        self.assertEqual(sorted(set(r["summary"]["139.57"]["boxes_not_supported"]) - set(r["summary"]["135"]["boxes_not_supported"])), [4])
        self.assertGreater(r["largest_change_of_truth_selected_summed_over_available_energy"], 1000)

    def test_other_reconstructed_events_are_refused(self):
        s = copy.deepcopy(self.scan)
        s["expected_reco_signal"][31] *= 1 + 1e-8
        with mock.patch.object(P, "control", lambda *a: None):
            rc, out, text = self.run_make("b.json", scan=s)
        self.assertEqual((rc, out.exists()), (1, False))
        self.assertIn("nothing is written", text)

    def test_a_failed_control_stops_before_the_events_are_opened(self):
        s = copy.deepcopy(self.scan)
        s["purity"][4] *= 1.01
        with mock.patch.object(P, "Simulation", side_effect=AssertionError("opened")):
            rc, out, text = self.run_make("c.json", scan=s)
        self.assertEqual((rc, out.exists()), (1, False))
        self.assertIn("CONTROL FAILED: R02", text)

    def test_another_file_and_an_old_output_are_refused(self):
        other = self.dir / "other.npz"
        np.savez(other, **self.old)
        rc, out, text = self.run_make("d.json", npz=other)
        self.assertEqual((rc, out.exists()), (1, False))
        self.assertIn("is not the 139.57 MeV event file", text)
        (self.dir / "e.json").write_text("x")
        rc, out, text = self.run_make("e.json")
        self.assertEqual((rc, out.read_text()), (1, "x"))


class Summary(unittest.TestCase):
    def test_the_135_side_gives_the_notes_numbers(self):
        s = P.side(READOUT["reporting_cells"], SCAN)
        self.assertEqual((s["boxes_supported"], s["boxes_not_supported"]), (27, [2, 6, 10, 14, 17]))
        self.assertEqual((s["four_cells_with_least_own_signal_kept"], s["cells_with_bin_purity_below_tau"]), ([2, 6, 10, 15], []))
        self.assertEqual([f"{x:.2f}" for x in s["own_signal_kept_R02_R06_R10_R15"] + s["own_signal_kept_other_twelve"]], ["0.16", "0.25", "0.26", "0.81"])
        self.assertEqual(s["bin_purity_range"], [READOUT["reporting_cells"][3]["purity"], READOUT["reporting_cells"][4]["purity"]])

    def test_another_weak_cell_and_a_low_purity_are_shown(self):
        c = copy.deepcopy(READOUT["reporting_cells"])
        c[11]["stability"], c[3]["purity"] = 0.2, 0.09
        s = P.side(c, SCAN)
        self.assertEqual((s["four_cells_with_least_own_signal_kept"], s["cells_with_bin_purity_below_tau"]), ([2, 6, 10, 11], [3]))
        self.assertEqual(s["own_signal_kept_other_twelve"][0], 0.2)            # the note's four stay the first group
        self.assertEqual(f"{s['own_signal_kept_R02_R06_R10_R15'][1]:.2f}", "0.25")


if __name__ == "__main__":
    unittest.main()
