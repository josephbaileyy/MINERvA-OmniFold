#!/usr/bin/env python3
"""Tests for neut_to_flat_5d.py on SYNTHETIC NuHepMC files (no NEUT output is used or committed).

Expected values are worked by hand in closed form (see each test), not by calling the reader's own formulas.
Run: python3 -I 3d-unfolding/genie/test_neut_to_flat_5d.py
"""
import importlib.util
import math
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("n2f", os.path.join(HERE, "neut_to_flat_5d.py"))
n2f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(n2f)

STATUS = {1: "UndecayedPhysical", 2: "DecayedPhysical", 3: "DocumentationLine", 4: "IncomingBeam",
          20: "TargetParticle", 21: "StruckNucleon", 31: "PauliBlocked", 41: "UnderwentFSI"}


def header(fatx="0.5", statuses=STATUS):
    h = ["HepMC::Version 3.03.01", "HepMC::Asciiv3-START_EVENT_LISTING", "W CV",
         "A NuHepMC.ParticleStatusIDs " + " ".join(str(s) for s in statuses)]
    h += [f"A NuHepMC.ParticleStatusInfo[{s}].Name {n}" for s, n in statuses.items()]
    if fatx is not None:
        h.append(f"A NuHepMC.FluxAveragedTotalCrossSection {fatx}")
    return h


def event(n, mode, parts):
    """parts: (pdg, px, py, pz, e, status) in MeV."""
    out = [f"E {n} 1 {len(parts)}", "U MEV CM", "W 1.0", f"A 0 NEUT.Mode {mode}"]
    for i, (pdg, px, py, pz, e, st) in enumerate(parts, 1):
        out.append(f"P {i} 0 {pdg} {px} {py} {pz} {e} 0.0 {st}")
    return out


BEAM = (14, 0.0, 0.0, 6000.0, 6000.0, 4)
TGT_C = (1000060120, 0.0, 0.0, 0.0, 11177.9, 20)
STRUCK_N = (2112, 100.0, 0.0, 0.0, 939.0, 21)


class Base(unittest.TestCase):
    def write(self, lines):
        fd, p = tempfile.mkstemp(suffix=".hepmc3")
        with os.fdopen(fd, "w") as f:
            f.write("\n".join(lines + ["HepMC::Asciiv3-END_EVENT_LISTING"]) + "\n")
        self.addCleanup(os.remove, p)
        return p


class Observables(Base):
    def test_a_cc_event_gives_every_branch_by_hand(self):
        # muon p = (0.3, 0.4, 1.2) GeV, E = 1.304 GeV; beam 6 GeV along +z
        parts = [BEAM, TGT_C, STRUCK_N,
                 (13, 300.0, 400.0, 1200.0, 1304.0, 1),
                 (2212, 0.0, 0.0, 300.0, 1000.0, 1),     # +1.0 - 0.93827 = 0.06173
                 (211, 0.0, 0.0, 400.0, 500.0, 1),       # +0.5 - 0.13957 = 0.36043
                 (111, 0.0, 0.0, 200.0, 300.0, 1),       # +0.3
                 (22, 0.0, 0.0, 10.0, 10.0, 1),          # +0.01
                 (2112, 0.0, 0.0, 500.0, 1200.0, 1)]     # 0
        d = n2f.convert(self.write(header() + event(0, 1, parts)))
        self.assertEqual(int(d["cc"][0]), 1)
        self.assertAlmostEqual(d["pt"][0], 0.5, places=12)
        self.assertAlmostEqual(d["pz"][0], 1.2, places=12)
        self.assertAlmostEqual(d["eavail"][0], 0.06173 + 0.36043 + 0.3 + 0.01, places=12)
        self.assertAlmostEqual(d["Enu"][0], 6.0, places=12)
        # q0 = 6 - 1.304; |k - p|^2 = 0.3^2 + 0.4^2 + 4.8^2 = 23.29
        q0 = 4.696
        self.assertAlmostEqual(d["q0"][0], q0, places=12)
        self.assertAlmostEqual(d["Q2"][0], 23.29 - q0 * q0, places=10)
        self.assertAlmostEqual(d["q3"][0], math.sqrt(23.29), places=10)
        # sin^2(theta/2) = (1 - cos)/2 with cos = 1.2/1.3
        q2w = 4 * 6.0 * 1.304 * (1 - 12 / 13) / 2
        self.assertAlmostEqual(d["W"][0], math.sqrt(0.939565 ** 2 + 2 * q0 * 0.939565 - q2w), places=10)
        self.assertAlmostEqual(d["weight"][0], 0.5e-36, delta=1e-50)
        self.assertEqual(int(d["dyn"][0]), 1)
        self.assertEqual(int(d["hitnuc"][0]), 2112)
        self.assertEqual(float(d["nTotal"]), 1.0)
        self.assertEqual(float(d["fatx_pb_per_nucleon"]), 0.5)

    def test_the_last_final_muon_wins_and_non_final_particles_are_ignored(self):
        parts = [BEAM, TGT_C, STRUCK_N,
                 (13, 0.0, 0.0, 9000.0, 9000.0, 3),       # documentation copy: ignored
                 (13, 100.0, 0.0, 1000.0, 1010.0, 1),
                 (-13, 0.0, 200.0, 2000.0, 2015.0, 1),    # last final mu: wins
                 (2212, 0.0, 0.0, 0.0, 5000.0, 41),       # underwent FSI: ignored
                 (211, 0.0, 0.0, 0.0, 5000.0, 2)]         # decayed: ignored
        d = n2f.convert(self.write(header() + event(0, -1, parts)))
        self.assertAlmostEqual(d["pt"][0], 0.2, places=12)
        self.assertAlmostEqual(d["pz"][0], 2.0, places=12)
        self.assertEqual(d["eavail"][0], 0.0)
        self.assertEqual(int(d["cc"][0]), 1)                # |Mode| = 1
        self.assertEqual(int(d["dyn"][0]), -1)

    def test_an_nc_event_without_a_muon_keeps_the_sentinels(self):
        parts = [BEAM, TGT_C, STRUCK_N, (14, 0.0, 0.0, 3000.0, 3000.0, 1), (2212, 0.0, 0.0, 0.0, 1000.0, 1)]
        d = n2f.convert(self.write(header() + event(0, 31, parts)))
        self.assertEqual(int(d["cc"][0]), 0)
        for k in ("pt", "pz", "W", "Q2", "q0", "q3"):
            self.assertEqual(d[k][0], -9999.0, k)
        self.assertAlmostEqual(d["eavail"][0], 1.0 - 0.93827, places=12)

    def test_mode_boundaries(self):
        lines = header()
        for i, m in enumerate((29, 30, -29, 31, 0)):
            lines += event(i, m, [BEAM, TGT_C, STRUCK_N])
        d = n2f.convert(self.write(lines))
        self.assertEqual([int(x) for x in d["cc"]], [1, 0, 1, 0, 0])

    def test_free_proton_target_gives_hitnuc_2212_and_no_nucleon_gives_0(self):
        free = (n2f.FREE_PROTON, 0.0, 0.0, 0.0, 938.272, 20)
        lines = header() + event(0, 1, [BEAM, free]) + event(1, 16, [BEAM, TGT_C])
        d = n2f.convert(self.write(lines))
        self.assertEqual([int(x) for x in d["hitnuc"]], [2212, 0])

    def test_q2_uses_the_full_beam_vector_and_w_the_angle_to_plus_z(self):
        beam = (14, 600.0, 0.0, 5969.9246, 6000.0, 4)   # tilted beam, |k| = 6 GeV (to 1e-7)
        mu = (13, 0.0, 0.0, 2000.0, 2002.79, 1)          # along +z: theta = 0, so Q2w = 0
        d = n2f.convert(self.write(header() + event(0, 1, [beam, TGT_C, STRUCK_N, mu])))
        q0 = 6.0 - 2.00279
        self.assertAlmostEqual(d["W"][0], math.sqrt(0.939565 ** 2 + 2 * q0 * 0.939565), places=10)
        dsq = 0.6 ** 2 + (5.9699246 - 2.0) ** 2
        self.assertAlmostEqual(d["Q2"][0], dsq - q0 * q0, places=9)

    def test_w_is_zero_when_w2_is_not_positive(self):
        mu = (13, 0.0, 5900.0, -1000.0, 5985.0, 1)       # backward, nearly all the energy
        d = n2f.convert(self.write(header() + event(0, 1, [BEAM, TGT_C, STRUCK_N, mu])))
        self.assertEqual(d["W"][0], 0.0)

    def test_a_pauli_blocked_cc_event_is_counted_but_has_no_muon(self):
        blocked = [BEAM, TGT_C, STRUCK_N, (13, 300.0, 0.0, 5000.0, 5010.0, 31), (2212, 0.0, 0.0, 0.0, 1000.0, 31),
                   (2009900000, 0.0, 0.0, 0.0, 0.0, 1)]                    # only the remnant placeholder is final
        lines = header() + event(0, 12, blocked) + event(1, 1, [BEAM, TGT_C, STRUCK_N, (13, 0.0, 0.0, 1000.0, 1005.0, 1)])
        d = n2f.convert(self.write(lines))
        self.assertEqual([int(x) for x in d["cc"]], [1, 1])
        self.assertEqual([int(x) for x in d["blocked"]], [1, 0])
        self.assertEqual(d["pt"][0], -9999.0)
        self.assertEqual(d["eavail"][0], 0.0)
        self.assertEqual(float(d["nTotal"]), 2.0)

    def test_coherent_struck_nucleus_gives_its_pdg_and_is_not_blocked(self):
        # coherent: the outgoing nucleus is status 31, but the muon and pion are final
        coh = [BEAM, TGT_C, (1000060120, 0.0, 0.0, 0.0, 11177.9, 21), (1000060120, 0.0, 0.0, 0.0, 11177.9, 31),
               (2009900000, 0.0, 0.0, 0.0, 0.0, 1), (13, 0.0, 0.0, 3000.0, 3002.0, 1), (211, 0.0, 0.0, 500.0, 520.0, 1)]
        d = n2f.convert(self.write(header() + event(0, 16, coh)))
        self.assertEqual(int(d["hitnuc"][0]), 1000060120)
        self.assertEqual(int(d["blocked"][0]), 0)
        self.assertAlmostEqual(d["pz"][0], 3.0, places=12)

    def test_several_events_and_ntotal(self):
        lines = header()
        for i in range(5):
            lines += event(i, 1, [BEAM, TGT_C, STRUCK_N, (13, 0.0, 0.0, 1000.0, 1005.0, 1)])
        d = n2f.convert(self.write(lines))
        self.assertEqual(float(d["nTotal"]), 5.0)
        self.assertEqual(len(d["cc"]), 5)
        self.assertEqual(d["cc"].dtype, np.int32)
        self.assertEqual(d["pt"].dtype, np.float64)


class Refusals(Base):
    def test_a_missing_or_renamed_status_refuses(self):
        for bad in ({k: v for k, v in STATUS.items() if k != 21}, {**STATUS, 1: "Final"}):
            with self.subTest(bad=bad), self.assertRaises(n2f.Refused):
                n2f.convert(self.write(header(statuses=bad) + event(0, 1, [BEAM])))

    def test_a_missing_zero_or_bad_cross_section_refuses(self):
        for fatx in (None, "0", "-1", "nan", "x"):
            with self.subTest(fatx=fatx), self.assertRaises(n2f.Refused):
                n2f.convert(self.write(header(fatx=fatx) + event(0, 1, [BEAM])))

    def test_no_event_refuses(self):
        with self.assertRaises(n2f.Refused):
            n2f.convert(self.write(header()))

    def test_main_refuses_an_existing_output_and_writes_a_new_one(self):
        src = self.write(header() + event(0, 1, [BEAM, TGT_C, STRUCK_N]))
        d = tempfile.mkdtemp()
        out = os.path.join(d, "o.npz")
        self.assertEqual(n2f.main(["x", src, out]), 0)
        self.assertEqual(sorted(np.load(out).files), sorted(list(n2f.BRANCHES) + ["nTotal", "fatx_pb_per_nucleon"]))
        with self.assertRaises(FileExistsError):
            n2f.main(["x", src, out])
        os.remove(out)
        os.rmdir(d)

    def test_main_returns_2_on_a_refusal(self):
        src = self.write(header(fatx=None) + event(0, 1, [BEAM]))
        self.assertEqual(n2f.main(["x", src, os.path.join(tempfile.gettempdir(), "never.npz")]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
