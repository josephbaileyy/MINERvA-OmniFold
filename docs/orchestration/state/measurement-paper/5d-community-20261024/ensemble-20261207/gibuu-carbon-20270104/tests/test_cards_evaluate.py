#!/usr/bin/env python3
"""Tests of cards139.py and evaluate139.py, on the real frozen jobcard and on made-up numbers. No version 2 value is read.
    python3 -B tests/test_cards_evaluate.py [-v]"""
import sys
import unittest
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[8]
sys.path[:0] = [str(PKG), str(REPO / "nd-unfolding")]
import cards139 as K  # noqa: E402
import evaluate139 as E  # noqa: E402
import fd_g_compare as fg  # noqa: E402

FROZEN = (REPO / "3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job").read_text()
CELLS = list(fg.GIBUU_CELLS)
IN = "/tmp/gibuuc-Ab3xYz90/in"


class Cards(unittest.TestCase):
    def test_every_task_differs_only_as_declared(self):
        for t in K.CARBON + K.HYDROGEN:
            a = K.assignments(K.make(FROZEN, t, IN))
            self.assertEqual(K.problems(FROZEN, t, IN, K.make(FROZEN, t, IN)), [])
            self.assertEqual(a[("input", "numtimesteps")], "0")
            self.assertEqual(a[("input", "printparticlevectors")], ".true.")
            self.assertEqual((a[("neutrinoanalysis", "inclusiveanalysis")], a[("insertion", "minimumenergy")]), (".true.", "0.0"))
            self.assertEqual(a[("nl_specificevent", "qep")], ".false.")
            self.assertEqual(a[("neutrinoanalysis", "kineticenergydetectionthreshold_nucleon")], "-1.0")
            self.assertEqual(a[("target", "target_a")], "12" if t < 2100 else "1")
            self.assertEqual(a[("neutrino_induced", "include2p2hqe")], "T" if t < 2100 else "F")

    def test_each_old_settings_task_is_a_hydrogen_task_with_output_settings_back(self):
        self.assertEqual(K.OLD, {2201: 2101, 2202: 2102, 2203: 2103, 2204: 2104})
        for new, old in ((2101, 2201), (2102, 2202), (2103, 2203), (2104, 2204)):
            a, b = (K.assignments(K.make(FROZEN, t, IN)) for t in (new, old))
            self.assertEqual({k: (a[k], b[k]) for k in a if a[k] != b.get(k)}, {
                ("neutrinoanalysis", "inclusiveanalysis"): (".true.", ".false."),
                ("insertion", "minimumenergy"): ("0.0", "0.005"),
                ("nl_specificevent", "qep"): (".false.", ".true."),
                ("neutrinoanalysis", "kineticenergydetectionthreshold_nucleon"): ("-1.0", "0."),
                ("input", "printparticlevectors"): (".true.", ".false."),
            })
            self.assertEqual(set(a), set(b))
            self.assertEqual(K.problems(FROZEN, old, IN, K.make(FROZEN, old, IN)), [])

    def test_the_small_first_run_is_a_carbon_task_with_fewer_ensembles(self):
        a, b = (K.assignments(K.make(FROZEN, t, IN)) for t in (2000, 2001))
        self.assertEqual({k: (a[k], b[k]) for k in a if a[k] != b.get(k)},
                         {("input", "numensembles"): ("400", "4000"), ("initrandom", "seed"): (str(K.seed(2000)), str(K.seed(2001)))})
        self.assertEqual(K.problems(FROZEN, 2000, IN, K.make(FROZEN, 2000, IN)), [])

    def test_the_input_folder(self):
        self.assertEqual(K.assignments(K.make(FROZEN, 2001, IN))[("input", "path_to_input")], f"'{IN}'")
        self.assertTrue(K.problems(FROZEN, 2001, IN, K.make(FROZEN, 2001, "/pscratch/sd/j/josephrb/gbi")))
        for bad in ("/tmp/gibuuc-Ab3xYz90/inputs2", "relative/in", "/tmp/a'b", ""):
            with self.assertRaises(SystemExit):
                K.make(FROZEN, 2001, bad)

    def test_the_seeds_are_new_and_different(self):
        s = [K.seed(t) for t in (K.PROBE, *K.CARBON, *K.HYDROGEN)]
        old = {n * 7919 + 12345 for n in [*range(1, 81), *range(1000, 1081)]}
        self.assertEqual(len(set(s)), 13)
        self.assertFalse(old & set(s))
        with self.assertRaises(SystemExit):
            K.seed(5)

    def test_any_other_difference_is_found(self):
        c = K.make(FROZEN, 2001, IN)
        for old, new in (
            ("numTimeSteps=0", "numTimeSteps=150"),
            ("printParticleVectors=.true.", "printParticleVectors=.false."),
            ("inclusiveAnalysis=.true.", "inclusiveAnalysis=.false."),
            ("minimumEnergy=0.0 ", "minimumEnergy=0.005 "),
            ("QEp=.false.", "QEp=.true."),
            ("kineticEnergyDetectionThreshold_nucleon=-1.0", "kineticEnergyDetectionThreshold_nucleon=0."),
            ("delta_T=0.2", "delta_T=0.1"),
            ("target_A=12", "target_A=13"),
            ("Enu_upper_cut    = 20.0", "Enu_upper_cut    = 30.0"),
            ("SEED=15858264", "SEED=1"),
            ("PARP(91)=0.44", ""),
        ):
            self.assertEqual(c.count(old), 1, old)
            self.assertTrue(K.problems(FROZEN, 2001, IN, c.replace(old, new)), old)
        self.assertTrue(K.problems(FROZEN, 2101, IN, c))

    def test_a_frozen_card_without_the_expected_value_stops(self):
        with self.assertRaises(SystemExit):
            K.make(FROZEN.replace("numTimeSteps=150", "numTimeSteps=120"), 2001, IN)


class Evaluate(unittest.TestCase):
    """Sixteen regions of one fine bin each: U is the identity, so a region's shift is what is put in."""

    def setUp(self):
        self.f = np.linspace(2.0, 5.0, 16)
        self.s = 0.05 * self.f
        self.C = np.diag(self.s ** 2)
        self.g = self.f * 1.02
        self.sg = {"predictions": [{"name": "gibuu", "cells": [f"R{c:02d}" for c in CELLS], "g": self.g[CELLS].tolist(), "f": self.f[CELLS].tolist()}]}
        self.bal = {"controls_pass": True, "carbon_usable": True, "H": {"DIS_odd_baryons_share": 0.985}, "question1": {"answer": "YES", "sentence": "Yes. Not measured: x."}}

    def run_it(self, c1=0.0, c2=0.0, cell=0, C=None, **bal):
        z = {}
        for n, k in (("C0", 0.0), ("C1", c1), ("C2", c2)):
            x = self.g.copy()
            x[cell] += k * self.s[cell]
            z[f"{n}_xsec"], z[f"{n}_sumw2"] = x, np.zeros(16)
        b = {**self.bal, **bal}
        if not b["carbon_usable"]:
            z = {k: v for k, v in z.items() if not k.startswith("C1")}
        return E.evaluate(np.eye(16), self.f, self.C if C is None else C, self.sg, b, z, CELLS, fg.compare)

    def test_the_shift_limit_for_each_case(self):
        for c1, c2, want in ((0.099, -0.099, "NEGLIGIBLE"), (0.101, 0, "NOT NEGLIGIBLE"), (0, -0.101, "NOT NEGLIGIBLE"), (0, 0, "NEGLIGIBLE")):
            self.assertEqual(self.run_it(c1, c2)["question2"], want, (c1, c2))

    def test_the_size_of_shift_and_chi2_change(self):
        r = self.run_it(0.05)["cases"]["C1"]
        self.assertAlmostEqual(r["shift_over_uncertainty"]["R00"], 0.05)
        z0 = 0.02 / 0.05
        self.assertAlmostEqual(r["delta_chi2_total"], (z0 + 0.05) ** 2 - z0 ** 2)

    def test_the_chi2_limit_works_alone(self):
        C = self.C.copy()                      # two strongly correlated regions: a small shift against the correlation costs much
        a, b = CELLS[0], CELLS[1]
        C[a, b] = C[b, a] = 0.9995 * self.s[a] * self.s[b]
        r = self.run_it(0.09, C=C)
        self.assertLess(max(map(abs, r["cases"]["C1"]["shift_over_uncertainty"].values())), 0.1)
        self.assertGreater(abs(r["cases"]["C1"]["delta_chi2_total"]), 2.3)
        self.assertEqual(r["question2"], "NOT NEGLIGIBLE")

    def test_without_the_carbon_control_c2_decides_and_the_answer_says_so(self):
        r = self.run_it(carbon_usable=False)
        self.assertEqual((r["decided_by"], r["question2"]), (["C2"], "NEGLIGIBLE"))
        self.assertIn("hydrogen", r["label"])
        self.assertIn("98.5%", r["label"])
        self.assertEqual([x["hydrogen_DIS_odd_baryons_share"] for x in (r, self.run_it())], [0.985] * 2)
        self.assertEqual(r["question1_sentence"], "Yes. Not measured: x.")

    def test_controls(self):
        with self.assertRaises(E.ControlFailed):
            self.run_it(controls_pass=False)
        self.sg["predictions"][0]["g"][3] *= 1 + 1e-6
        with self.assertRaises(E.ControlFailed):
            self.run_it()

    def test_no_chi2_of_version_2_is_written(self):
        self.assertNotRegex(str(self.run_it(0.05)), r"'chi2'|'p'|'pulls'")


if __name__ == "__main__":
    unittest.main()
