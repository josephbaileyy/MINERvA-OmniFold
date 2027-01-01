"""Tests of pp_read.py on small ROOT files written with uproot. python3 -B -m unittest test_pp_read     (numpy, awkward, uproot)"""
import os
import shutil
import tempfile
import unittest
from unittest import mock

import awkward as ak
import numpy as np
import uproot

import pp_fit as F
import pp_lists as L
import pp_read as R

HERE = os.path.dirname(os.path.abspath(R.__file__))
G = R.load_g0(HERE)
ID = G.IDENTITY["mc"]
MU, P200, P50, PIP, PIM, PI0, K0, G50, LAM = ((13, 5e3), (2212, L.M_P + 200), (2212, L.M_P + 50), (211, 400.), (-211, 300.), (111, 300.), (130, 900.), (22, 50.), (3122, 1300.))
LISTS = "== PP-LISTS v1\nT\tx\nDEFINITION %s\n== PP-LISTS-END rc=0\n"
RUNS = (111000, 111001)


class Vectors:
    """uproot writes plain lists; this gives the two particle lists the type name that the real file has"""
    NAMES = {"part_gen_E": "std::vector<double>", "part_gen_pdg": "std::vector<int32_t>"}

    def __init__(self, obj, name=None):
        self.obj, self.name = obj, name

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.obj.close()

    def __contains__(self, k):
        return k in self.obj

    def __getitem__(self, k):
        return Vectors(self.obj[k], k)

    def __getattr__(self, k):
        return self.NAMES[self.name] if k == "typename" and self.name in self.NAMES else getattr(self.obj, k)


def lists(x, t):
    return ak.unflatten(np.array([v for l in x for v in l], t), [len(l) for l in x])


def write(path, tree_columns):
    with uproot.recreate(path) as f:
        for tree, c in tree_columns.items():
            types = {k: v.dtype if isinstance(v, np.ndarray) and v.ndim == 1 else (v.dtype, v.shape[1:]) if isinstance(v, np.ndarray)
                     else str(ak.type(v)).split(" * ", 1)[1] for k, v in c.items()}
            f.mktree(tree, types, counter_name=lambda b: b + "_sz")
            f[tree].extend(c)


class Base(unittest.TestCase):
    """24 signal events in two runs (one line per event), 4 background events, and events of another period around them"""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        content = [[P200], [PIP], [PI0], [PIM], [PIP, PIM, P200], [P50], [K0], [G50, P200, P200], [LAM], [PI0, PIM], [PIP, PI0], [P50, P50]]
        self.ev = [dict(run=r, sub=1, n=i, passed=(i + j) % 3 != 0, fs=c, w=1 + .01 * i, wr=2 + .01 * i, pt=.4, pz=5., ea=.15 + .01 * i, q3=.5, W=1.2,
                        spt=.41, spz=5.1, sea=.2 + .01 * i, sq3=.6, sW=1.3) for j, r in enumerate(RUNS) for i, c in enumerate(content)]
        self.bkg = [(r, 1, i) for r in RUNS for i in (20, 21)]
        rng = np.random.default_rng(5)
        self.ana = {}
        for r in RUNS:                                       # 30 rows a file, in another order than the selected events
            n = np.arange(30)[::-1]
            self.ana[r] = {"mc_run": np.full(30, r, np.int32), "mc_subrun": np.full(30, 1, np.int32), "mc_nthEvtInFile": n.astype(np.int32),
                           "improved_nmichel": (n % 3).astype(np.int32), "MasterAnaDev_pion_score1": np.where(n % 4, rng.random(30), -9999.),
                           "n_nonvtx_iso_blobs": (n % 5).astype(np.int32), "nonvtx_iso_blobs_energy": np.where(n % 5, n * 10., 0.),
                           "MasterAnaDev_proton_score1": np.where(n % 2, rng.random(30), -1.),
                           "matched_michel_fitPass": lists([[1] * (k % 3) + [0] * (k % 2) for k in n], np.int32),
                           "FittedMichel_michel_fitPass": lists([[0, 1, 1][:k % 4] for k in n], np.int32),
                           "MasterAnaDev_hadron_piFit_score1": np.stack([[.1 * (k % 7), -9999., .05 * (k % 11)] for k in n]),
                           "MasterAnaDev_sec_protons_proton_scores1": lists([[-9999., .01 * k, np.nan][:k % 4] for k in n], np.float64)}
        self.n = {"n_expected": None, "n_phase_space": 24}
        self.letter = "A"

    def files(self):
        rows = [dict(self.ev[0], run=99, n=i) for i in range(3)] + self.ev + [dict(self.ev[0], run=200000, n=i) for i in range(2)]
        c = {"mc_run": "run", "mc_subrun": "sub", "mc_nthEvtInFile": "n"}
        sig = {k: np.array([e[v] for e in rows], np.int32) for k, v in c.items()}
        sig.update({k: np.array([e[v] for e in rows], float) for k, v in dict(zip(R.TRUE5 + R.SIM5 + ("w_truth", "w_reco"),
                    ("pt", "pz", "ea", "q3", "W", "spt", "spz", "sea", "sq3", "sW", "w", "wr"))).items()})
        sig["sim_pass"] = np.array([e["passed"] for e in rows], np.uint8)
        count = lambda e, f: sum(1 for p in e["fs"] if f(p))
        sig["MC_nproton"] = np.array([e.get("np", count(e, lambda p: p[0] == 2212 and p[1] - L.M_P > 110)) for e in rows], np.int32)
        sig["MC_npip"] = np.array([e.get("npi", count(e, lambda p: abs(p[0]) == 211 and p[1] - L.M_PI > 0)) for e in rows], np.int32)
        sig["part_gen_E"] = lists([[p[1] for p in e["fs"]] for e in rows], np.float64)
        sig["part_gen_pdg"] = lists([[p[0] for p in e["fs"]] for e in rows], np.int32)
        b = np.array(self.bkg + [(200000, 1, 9)], np.int32)
        self.selset = self.d + "/sel.root"
        write(self.selset, {"mc_signal_reco": sig, "mc_background": {k: b[:, i] for i, k in enumerate(ID)}})
        paths = []
        for r, col in self.ana.items():
            paths.append("%s/mc_run%08d_x.root" % (self.d, r))
            write(paths[-1], {G.TREE: col})
        open(self.d + "/1B_MC.txt", "w").write("".join(p + "\n" for p in paths))
        open(self.d + "/lists.txt", "w").write(LISTS % self.letter)

    def go(self, write_files=True, **kw):
        if write_files:
            self.files()
        for f in ("out.txt", "ev.npz"):
            if os.path.exists(self.d + "/" + f):
                os.remove(self.d + "/" + f)
        n = dict(self.n, **kw)
        n["n_expected"] = n["n_expected"] or sum(e["passed"] for e in self.ev) + len(self.bkg)
        rc = R.run(self.d + "/out.txt", self.d + "/ev.npz", self.d + "/lists.txt", self.d, self.selset, G, lambda p: Vectors(uproot.open(p)),
                   selset_sha=n.pop("sha", None) or G.sha256_file(self.selset), **n)
        self.text = open(self.d + "/out.txt").read()
        self.assertTrue(self.text.endswith("== PP-READ-END rc=%d\n" % rc))
        return rc

    def good(self, **kw):
        self.assertEqual(self.go(**kw), 0, self.text)
        with np.load(self.d + "/ev.npz") as z:
            return {k: z[k] for k in z.files}

    def stops(self, words, **kw):
        self.assertEqual(self.go(**kw), 1, self.text)
        self.assertIn(words, self.text)
        self.assertFalse(os.path.exists(self.d + "/ev.npz"))


class Good(Base):
    def test_every_column(self):
        ev = self.good()
        self.assertEqual(list(zip(ev["mc_run"], ev["mc_nthEvtInFile"])), [(e["run"], e["n"]) for e in self.ev])
        self.assertEqual(ev["detected"].tolist(), [e["passed"] for e in self.ev])
        self.assertEqual(ev["pion"].tolist(), [False, True, True, True, True, False, False, False, False, True, True, False] * 2)
        self.assertEqual(ev["proton"].tolist(), [True, False, False, False, True, False, False, True, False, False, False, False] * 2)
        self.assertEqual(np.flatnonzero(ev["neutral_only"][:12]).tolist(), [2])
        self.assertEqual(np.flatnonzero(ev["positive"][:12]).tolist(), [1, 4, 10])
        self.assertEqual(np.flatnonzero(ev["negative_only"][:12]).tolist(), [3, 9])
        n = np.array([0, 1, 0, 1, 2, 0, 0, 0, 0, 1, 1, 0] * 2)
        want = np.array([[e[k] for k in ("pt", "pz", "ea", "q3", "W")] for e in self.ev])
        want[:, 2] -= .00457 * n
        np.testing.assert_allclose(ev["true"], want, rtol=1e-6)
        self.assertEqual(ev["true"].dtype, np.float32)
        ok = ev["detected"]
        np.testing.assert_allclose(ev["measured"][ok], np.array([[e[k] for k in ("spt", "spz", "sea", "sq3", "sW")] for e in self.ev])[ok], rtol=1e-6)
        self.assertTrue((ev["measured"][~ok] == -9999).all())
        np.testing.assert_allclose(ev["w_truth"], [e["w"] for e in self.ev])
        np.testing.assert_allclose(ev["w_reco"], np.where(ok, [e["wr"] for e in self.ev], 0))
        for i in np.flatnonzero(ok):                          # every event has its own signs
            k = int(ev["mc_nthEvtInFile"][i])
            a = self.ana[int(ev["mc_run"][i])]
            at = 29 - k
            f = lambda x: x if x >= 0 else -1
            want = {"improved_nmichel": k % 3, "n_matched_michel": k % 3, "n_fitted_michel": [0, 0, 1, 2][k % 4], "pion_score": f(a["MasterAnaDev_pion_score1"][at]),
                    "largest_pion_fit_score": max(.1 * (k % 7), .05 * (k % 11)), "n_blobs": k % 5, "blob_energy": k * 10. if k % 5 else 0,
                    "proton_score": f(a["MasterAnaDev_proton_score1"][at]), "largest_second_proton_score": .01 * k if k % 4 > 1 else -1}
            for name, v in want.items():
                self.assertAlmostEqual(ev[name][i], v, 12, name)
        for name in R.SIGNS:
            self.assertTrue((ev[name][~ok] == -1).all(), name)
        self.assertEqual(ev["signs_pion"].tolist(), ["improved_nmichel", "n_matched_michel", "n_fitted_michel", "pion_score", "largest_pion_fit_score", "n_blobs", "blob_energy"])
        self.assertEqual(ev["signs_proton"].tolist(), ["proton_score", "largest_second_proton_score"])
        self.assertIn("MasterAnaDev_hadron_piFit_score1=fixed:3", self.text)
        self.assertIn("DEFINITION A\n", self.text)
        self.assertIn("used=24\tdetected=16\tdetected_outside=0", self.text)

    def test_definition_B(self):
        self.letter = "B"
        ev = self.good()
        self.assertEqual(ev["pion"].tolist(), [False, True, True, True, True, False, True, True, True, True, True, False] * 2)
        self.assertEqual(np.flatnonzero(ev["neutral_only"][:12]).tolist(), [2])
        self.assertEqual(str(ev["definition"]), "B")

    def test_the_fit_can_use_it(self):
        ev, tools = self.good(), F.Tools(HERE + "/carried", 1)
        with mock.patch.object(F, "MIN_BLOCKS", 1):
            sample = F.Sample(tools, ev)
        self.assertEqual(sample.signs("pion", "both sets").shape, (24, 9))
        self.assertTrue({t for t in F.SCORES} <= set(R.SIGNS))
        self.assertEqual({t: [n for g in F.SIGN_GROUPS[t].values() for n in g] for t in F.TARGETS}, {t: [n for n, x in R.SIGNS.items() if x[2] == t] for t in F.TARGETS})
        self.assertEqual(set(sample.part), set(F.PARTS))

    def test_same_result_with_a_list_of_variable_length(self):
        a = self.good()
        for c in self.ana.values():
            c["MasterAnaDev_hadron_piFit_score1"] = lists([list(x) for x in c["MasterAnaDev_hadron_piFit_score1"]], np.float64)
        b = self.good()
        self.assertTrue((a["largest_pion_fit_score"] == b["largest_pion_fit_score"]).all())
        self.assertIn("piFit_score1=var:", self.text)

    def test_the_grid_and_the_angle(self):
        """an event at a large angle, one below 1.5 GeV, one without W: the first two aren't in the phase space, the last is in no bin"""
        self.ev[1].update(pt=1.1, pz=3.)
        self.ev[2].update(pz=1.4)
        self.ev[4].update(W=float("nan"))
        ev = self.good(n_phase_space=22)
        self.assertEqual(ev["mc_nthEvtInFile"][:9].tolist(), [0, 3, 5, 6, 7, 8, 9, 10, 11])
        for i in np.flatnonzero(ev["detected"]):              # the match still finds each event's own numbers
            self.assertEqual(ev["n_blobs"][i], ev["mc_nthEvtInFile"][i] % 5)
        self.stops("22 events in the phase space, not 24")
        self.ev[1].update(pt=1.09, pz=3.)                    # 19.97 degrees
        self.good(n_phase_space=23)

    def test_detected_as_in_the_project(self):
        """detected, but p_T or p_parallel outside, or no measured W: a missed event; a measured E_avail outside the grid changes nothing"""
        i = [k for k, e in enumerate(self.ev) if e["passed"]]
        self.ev[i[0]].update(spt=4.6)
        self.ev[i[1]].update(spz=1.4)
        self.ev[i[2]].update(sW=float("nan"))
        self.ev[i[3]].update(sea=-.2)
        self.ev[i[4]].update(spz=61., wr=float("nan"))
        ev = self.good()
        self.assertEqual(np.flatnonzero(ev["detected"]).tolist(), [i[3]] + i[5:])
        self.assertTrue((ev["n_blobs"][[i[0], i[1], i[2], i[4]]] == -1).all())
        self.assertIn("detected=12\tdetected_outside=4", self.text)

    def test_the_moved_eavail_decides(self):
        self.ev[1].update(ea=.004)                           # with a charged pion: below 0 after the move, so in no bin
        self.ev[2].update(ea=.004)
        ev = self.good()
        self.assertEqual(ev["mc_nthEvtInFile"][:3].tolist(), [0, 2, 3])

    def test_empty_lists(self):
        self.ev[0].update(fs=[], np=3)
        self.stops("1 of 24 events have an empty list")
        self.ev += [dict(self.ev[5], n=100 + i, passed=False) for i in range(1000)]
        ev = self.good(n_phase_space=1024)
        self.assertEqual((ev["detected"].size, ev["mc_nthEvtInFile"][0]), (1023, 1))

    def test_a_dead_sign_is_left_out(self):
        for c in self.ana.values():
            c["n_nonvtx_iso_blobs"][:] = -7
            c["MasterAnaDev_proton_score1"][:] = -9999.
            c["MasterAnaDev_sec_protons_proton_scores1"] = lists([[]] * 30, np.float64)
        ev = self.good()
        self.assertNotIn("n_blobs", ev["signs_pion"].tolist())
        self.assertEqual((ev["signs_pion"].size, ev["signs_proton"].size), (6, 0))
        self.assertIn("proton\tEMPTY: no verdict", self.text)

    def test_near_the_limit(self):
        self.ev[5].update(fs=[(2212, L.M_P + 110.005)], np=0)
        self.ev[6].update(fs=[(2212, L.M_P + 109.995)], np=1)
        self.ev[7].update(fs=[(211, L.M_PI + .005)], npi=0)
        self.good()
        self.assertIn("MC_nproton\tcompared=22\tnear_the_limit=2\tdiffer=0", self.text)
        self.assertIn("MC_npip\tcompared=23\tnear_the_limit=1\tdiffer=0", self.text)
        self.ev[5].update(fs=[(2212, L.M_P + 110.02)], np=0)
        self.stops("control 2: MC_nproton differs in 1")


class Stops(Base):
    def test_counts(self):
        for k, v, words in (("np", 2, "MC_nproton differs in 1"), ("npi", 2, "MC_npip differs in 1")):
            old = dict(self.ev[1])
            self.ev[1][k] = v
            self.stops("control 2: " + words)
            self.ev[1] = old

    def test_counts_that_are_zero_everywhere(self):
        for e in self.ev:
            e["fs"] = [P50, PIP]
        self.stops("MC_nproton is 0 everywhere")

    def test_first_program(self):
        self.files()
        for text in (LISTS % "C", LISTS.replace("rc=0", "rc=1") % "A", (LISTS % "A").replace("END rc=0\n", ""), LISTS % "A\nDEFINITION B", "", (LISTS % "A").replace("v1", "v2")):
            open(self.d + "/lists.txt", "w").write(text)
            self.stops("didn't finish with one definition", write_files=False)

    def test_another_event_file(self):
        self.stops("another sha256", sha="0" * 64)

    def test_match(self):
        self.stops("events expected", n_expected=21)
        c = self.ana[RUNS[0]]
        old = c["mc_nthEvtInFile"].copy()
        c["mc_nthEvtInFile"][29 - 1] = 500
        self.stops("none unmatched")
        c["mc_nthEvtInFile"][:] = old
        c["mc_nthEvtInFile"][0] = 28
        self.stops("twice_in_the_anatuples=1")
        c["mc_nthEvtInFile"][:] = old
        self.ev.append(dict(self.ev[1]))
        self.stops("twice=1", n_phase_space=25)

    def test_shapes(self):
        old = self.ana[RUNS[0]]
        for b, v in (("improved_nmichel", np.zeros((30, 2), np.int32)), ("matched_michel_fitPass", np.zeros((30, 2), np.int32)), ("MasterAnaDev_hadron_piFit_score1", np.zeros(30)),
                     ("MasterAnaDev_sec_protons_proton_scores1", None)):
            self.ana[RUNS[0]] = {k: x for k, x in old.items() if k != b}
            if v is not None:
                self.ana[RUNS[0]][b] = v
            self.stops("another shape than expected")
            self.assertIn("\t%s\tgot=" % b, self.text)

    def test_a_list_of_lists(self):
        real = R.shape
        with mock.patch.object(R, "shape", lambda g, b: "var:n*2" if b.name == R.FREE else real(g, b)):
            self.stops("another shape than expected")

    def test_weights(self):
        i = next(k for k, e in enumerate(self.ev) if e["passed"])
        for k in ("w", "wr"):
            for v in (float("nan"), -1., 1e4):
                old = self.ev[i][k]
                self.ev[i][k] = v
                self.stops("w_truth isn't" if k == "w" else "w_reco isn't")
                self.ev[i][k] = old

    def test_energies(self):
        for fs, words in (([(211, 139.)], "at or below 139.57"), ([(2212, float("nan"))], "isn't finite"), ([(22, float("nan"))], "isn't finite")):
            self.ev[0]["fs"] = fs
            self.stops(words)

    def test_files(self):
        self.files()
        p = self.d + "/1B_MC.txt"
        s = open(p).read()
        open(p, "w").write(s + s.splitlines()[0] + "\n")
        self.stops("stands twice", write_files=False)
        self.ana[RUNS[0]] = {k: v[:0] for k, v in self.ana[RUNS[0]].items()}
        self.stops("no event in mc_run00111000_x.root")

    def test_never_over_an_existing_file(self):
        self.good()
        with self.assertRaises(FileExistsError):
            R.run(self.d + "/out.txt", self.d + "/ev2.npz", self.d + "/lists.txt", self.d, self.selset, G, uproot.open)

    def test_usage(self):
        self.assertEqual(R.main(["--out", "x"]), 2)


if __name__ == "__main__":
    unittest.main()
