#!/usr/bin/env python3
"""JOINT-139, control 5: a made-up event that crosses an E_avail edge when the pion mass changes lands in the right bin on each path.

    python3 -B nd-unfolding/joint139/test_edge139.py [-v]

The event has two charged pions, one proton, a photon and a neutral pion. Its E_avail is 0.205 GeV with 135 MeV per charged pion and 0.19586 GeV with
139.57 MeV, so it moves from [0.2, 0.4) to [0.1, 0.2). Each path computes E_avail with the lines of its own source file, cut out and run here:

* the event file, its truth denominator, the universe bank and the detector universes: eavail139_patch.shifted32, from the 135 MeV value and the
  number of charged pions;
* the generator grids: GENIE's and NuWro's C++ (compiled here) and GiBUU's array code, all read by gen_to_xsec5d.py. NuWro's converter is compiled whole,
  with small stand-ins for ROOT, so what is tested is the value that it stores.

Then every binning routine of the joint tests must put the event into the lower bin. The background file holds reconstructed E_avail only, which has no
pion mass in it, so its rows are the same in both definitions.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
sys.path[:0] = [str(HERE), str(ND)]
import eavail139_patch as patch  # noqa: E402
import project_cov_nd  # noqa: E402
import s5c_partition  # noqa: E402
import s5e_trace  # noqa: E402
import s5p_truths  # noqa: E402

GEN = REPO / "3d-unfolding/genie"
EDGES = [np.asarray(project_cov_nd.AXIS_EDGES[a], float) for a in s5p_truths.AXES]
MP, V1, V2 = 0.93827, 0.135, 0.13957
# (pdg, total energy in GeV): what is left above the masses is 0.205 at 135 MeV per charged pion. The other values lie inside one bin.
EVENT = [(211, V1 + 0.02), (-211, V1 + 0.03), (2212, MP + 0.015), (22, 0.0), (111, 0.14), (2112, 1.1)]
ROOT = """#pragma once
#include <cmath>
#include <cstdio>
#include <map>
#include <string>
#include <vector>
typedef long long Long64_t;
struct Sys { const char* Getenv(const char*) { return ""; } int Load(const char*) { return 0; } } theSystem, *gSystem = &theSystem;
template <class... A> const char* Form(const char*, A...) { return ""; }
struct particle { int pdg; double x, y, z, t; };
struct event { struct { bool cc; } flag; double weight; int dyn; std::vector<particle> in, post; };
event planted();
struct TTree {
  event** at = nullptr; std::map<std::string, const double*> stored;
  TTree() {} TTree(const char*, const char*) {}
  void SetBranchAddress(const char*, event** e) { at = e; }
  void Branch(const char* name, int*, const char*) {}
  void Branch(const char* name, double* p, const char*) { stored[name] = p; }
  Long64_t GetEntries() { return 1; }
  void GetEntry(Long64_t) { **at = planted(); }
  void Fill() { for (const char* n : {"eavail", "pt", "pz"}) std::printf("%s %.17g\\n", n, *stored.at(n)); }
  void Write() {}
};
struct TFile { TTree t; TFile(const char*, const char* = "") {} void* Get(const char*) { return &t; } void Close() {} };
template <class T> struct TParameter { TParameter(const char*, T) {} void Write() {} };
"""
BEFORE, AFTER = 0.205, 0.205 - 2 * (V2 - V1)
OTHERS = {"pt": 0.5, "pz": 5.5, "q3": 0.5, "W": 1.2}


def source(name):
    return (GEN / name).read_text()


def constant(text, name):
    return float(re.search(rf"\b{name}\b[^=\n]*= *([0-9.]+)", text)[1])


def bins(ea):
    """The E_avail bin from every routine that bins a true value in the joint tests."""
    x = np.array([[OTHERS["pt"], OTHERS["pz"], ea, OTHERS["q3"], OTHERS["W"]]])
    shape = [len(e) - 1 for e in EDGES]
    h, _ = np.histogramdd(x, bins=EDGES)
    return {int(np.argwhere(h)[0][2]), int(s5p_truths.cell_of(x, EDGES)[1][2][0]), int(np.unravel_index(s5c_partition.cell_index(x, EDGES)[0], shape)[2]),
            int(np.unravel_index(s5e_trace.flat_index(x, EDGES)[0], shape)[2])}


class Edge(unittest.TestCase):
    def lands(self, got, name):
        self.assertAlmostEqual(got, AFTER, places=7, msg=name)
        self.assertEqual(bins(got), {1}, name)

    def test_the_event_crosses(self):
        self.assertEqual((bins(BEFORE), bins(AFTER)), ({2}, {1}))
        self.assertAlmostEqual(sum(E - (V1 if abs(p) == 211 else MP if p == 2212 else 0) for p, E in EVENT if p != 2112), BEFORE)

    def test_the_simulation(self):
        """Event file, truth denominator, bank and detector universes all go through this one function."""
        out, _ = patch.shifted32([BEFORE, -9999.0, BEFORE], [2, 0, 0], "row")
        self.lands(float(np.float32(out[0])), "simulation")
        self.assertEqual((out[1], out[2]), (-9999.0, BEFORE))
        body = (ND / "eavail139_patch.py").read_text()
        used = re.findall(r"= shifted32\((.*)\)\n", body)
        self.assertEqual([u.rsplit(",", 1)[1].strip(' "') for u in used], ["MCgen", "truth_denom", "truth_denom", "cv MCgen", "cv td_ea"])

    def compiled(self, body, feed):
        gxx = shutil.which("g++") or shutil.which("c++")
        self.assertIsNotNone(gxx, "this control needs a C++ compiler")
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "event1.h").write_text(ROOT)
            (Path(td) / "a.cpp").write_text(f"#include <cmath>\n#include <cstdlib>\n#include <cstdio>\n#include <vector>\n{body}\nint main() {{ {feed} }}\n")
            subprocess.run([gxx, "-O0", "-o", f"{td}/a", f"{td}/a.cpp"], check=True, capture_output=True)
            return subprocess.run([f"{td}/a"], check=True, capture_output=True, text=True).stdout

    def test_genie(self):
        g3d = source("genie_to_xsec3d.py")
        masses = constant(g3d, "MASS_PI_PM"), constant(g3d, "MASS_P")
        code = re.search(r'EAVAIL_CPP = """(.*?)""" % \(g3d\.MASS_PI_PM, g3d\.MASS_P\)', source("gen_to_xsec5d.py"), re.S)[1] % masses
        got = self.compiled(f"double f(int nf, std::vector<int> pdgf, std::vector<double> Ef) {{ {code} }}",
                            'printf("%%.17g", f(%d, {%s}, {%s}));' % (len(EVENT), ",".join(str(p) for p, _ in EVENT), ",".join(repr(E) for _, E in EVENT)))
        self.lands(float(got), "GENIE")
        space = {"MASS_PI_PM": masses[0], "MASS_P": masses[1]}
        exec(re.search(r"^def eavail_true\(fs\):.*?^    return r$", g3d, re.S | re.M)[0], space)      # the Python form that the builder compares with
        self.lands(space["eavail_true"]([(p, E, 0, 0, 0) for p, E in EVENT]), "GENIE, Python")

    def stored(self, text):
        """What the whole converter writes for the event, with a muon of its own."""
        rows = ",".join(f"{{{p}, 0, 0, 0, {E * 1000!r}}}" for p, E in EVENT)
        body = (f"{text}\nevent planted() {{ event e; e.flag.cc = true; e.weight = 1; e.dyn = 0; e.in = {{{{14, 0, 0, 7000, 7000}}, {{2112, 0, 0, 0, 939.565}}}};\n"
                f"  e.post = {{{{13, 500, 0, 5500, 5523.7}}, {rows}}}; return e; }}")
        said = self.compiled(body, 'nuwro_to_flat_5d("in", "out");')
        return {k: float(v) for k, v in (ln.split() for ln in said.splitlines() if ln.split()[0] in ("eavail", "pt", "pz"))}

    def test_nuwro(self):
        c = source("nuwro_to_flat_5d.C")
        got = self.stored(c)
        self.assertEqual((got["pt"], got["pz"]), (0.5, 5.5))
        self.lands(got["eavail"], "NuWro")
        self.assertIn('"eavail": d["eavail"]', source("gen_to_xsec5d.py"))        # the grid builder takes the stored value
        for old, new in (("MPI = 0.13957", "MPI = 0.135"), ("    o->Fill();", "    eavail += 2 * (MPI - 0.135);\n    o->Fill();")):
            self.assertEqual(c.count(old), 1)                                     # the old mass, or the old value stored after a right calculation
            self.assertEqual(bins(self.stored(c.replace(old, new))["eavail"]), {2}, old)

    def test_gibuu(self):
        self.assertIn("MASS_PI, MASS_P = gib3d.MASS_PI, gib3d.MASS_P", source("gen_to_xsec5d.py"))
        pi, p = map(float, re.search(r"^MASS_PI, MASS_P = ([0-9.]+), ([0-9.]+)", source("gibuu_to_xsec3d.py"), re.M).groups())
        lines = re.search(r"^        had = \(pw != 0\).*?np\.add\.at\(ea_e, inv, econ\)$", source("gen_to_xsec5d.py"), re.S | re.M)[0]
        code = {211: (101, 1), -211: (101, -1), 111: (101, 0), 2212: (1, 1), 2112: (1, 0), 22: (999, 0)}
        n = len(EVENT)
        space = {"np": np, "MASS_PI": pi, "MASS_P": p, "d": np.zeros((n, 1)), "pw": np.ones(n), "lep": np.zeros(n, bool), "nev": 1, "inv": np.zeros(n, int),
                 "pid": np.array([code[q][0] for q, _ in EVENT]), "ch": np.array([code[q][1] for q, _ in EVENT]), "E": np.array([E for _, E in EVENT])}
        exec("\n".join(ln[8:] for ln in lines.splitlines()), space)
        self.lands(float(space["ea_e"][0]), "GiBUU")


if __name__ == "__main__":
    unittest.main()
