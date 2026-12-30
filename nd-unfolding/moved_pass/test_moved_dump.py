#!/usr/bin/env python3
"""moved_dump.cpp with stand-ins for MINERvA's classes (mock/mock.h) and made-up events. The formulas below are written
independently of the program. Needs ROOT and a C++ compiler; without them the tests are skipped.

  python -B test_moved_dump.py [SOURCE]      SOURCE: another moved_dump.cpp, for the planted faults"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "moved_dump.cpp"
N = 6000
LATERAL = [f"Beam_Angle_X_{i}" for i in range(5)] + [f"Muon_Energy_MINOS_{i}" for i in range(5)]
IDS = [1000, 1002, 1004, 1006, 1008, 1001, 1003, 1005, 1007, 1009]  # the bands are written in alphabetical order


def signal(i):
    return i % 7 != 0 and i % 11 != 0


def denom(i, k=0):
    return i % 3 != 0 and i % 5 != (k + 1) % 5 and 1.5 <= 1 + i % 67 <= 60 and i % 50 <= 45


def in_range(i, k=0):
    pt = (i % 50) * 0.1 + (0.25 if k >= 8 else 0.0)
    return 0 <= pt <= 4.5 and 1.5 <= 1 + i % 67 <= 60


def measured(i, k):
    """The closed range of the measured muon."""
    return 0.01 * (i % 500) + 0.1 * k <= 4.5 and 1.5 <= 0.02 * i + k <= 60


def weight(uid, i, truth):
    return 1.0 + 0.001 * uid + 1e-6 * i + (0.5 if truth else 0.0)


def number(name, i):  # the stand-in's made-up value of a branch
    v = 0.0
    for c in name:
        v = v * 1.1 + ord(c)
    return v + i


def tools():
    try:
        import ROOT  # noqa: F401
    except ImportError:
        return None
    cxx = shutil.which("x86_64-conda-linux-gnu-g++") or shutil.which("g++")
    return cxx if cxx and shutil.which("root-config") else None


CXX = tools()


@unittest.skipUnless(CXX, "needs ROOT and a C++ compiler")
class Dump(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import ROOT
        cls.tmp = Path(tempfile.mkdtemp())
        flags = lambda x: subprocess.check_output(["root-config", x], text=True).split()
        r = subprocess.run([CXX, "-O0", *flags("--cflags"), f"-I{HERE / 'mock'}", str(SOURCE), "-o", str(cls.tmp / "dump"), *flags("--libs"),
                            "-lGenVector", f"-Wl,-rpath,{flags('--libdir')[0]}"], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr[-2000:])
        (cls.tmp / "files.txt").write_text("a.root\nb.root\n")
        cls.done = cls.run_dump("full.root")
        cls.t = {}
        if cls.done.returncode == 0:
            for name in ("bkg", "moved", "lat", "sig"):
                cls.t[name] = {k: list(v) for k, v in ROOT.RDataFrame(name, str(cls.tmp / "full.root")).AsNumpy().items()}
        f = ROOT.TFile.Open(str(cls.tmp / "full.root")) if cls.done.returncode == 0 else None
        cls.names = f.Get("lateral_names").GetTitle().split(",") if f else None
        cls.counts = (f.Get("n_entries").GetVal(), f.Get("n_read").GetVal()) if f else None

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    @classmethod
    def run_dump(cls, out, *more, manifest="files.txt", **env):
        return subprocess.run([str(cls.tmp / "dump"), "1L", str(cls.tmp / manifest), str(cls.tmp / out), *more], capture_output=True, text=True,
                              env={**os.environ, **env}, timeout=120)

    def same(self, a, b):
        """Two long lists; assertEqual would spend minutes on their difference."""
        self.assertTrue(a == b, f"{len(a)} and {len(b)} rows, first difference at {next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), 'the end')}")

    def check_rows(self, t, rows, uids):
        """Every saved quantity of a list of entries against the formulas."""
        self.same(t["entry"], rows)
        for n, (i, uid) in enumerate(zip(rows, uids)):
            k = uid - 1000 if uid else 0
            m = i - 300 if i % 600 in (400, 404) else i
            want = {"mc_run": 110000, "mc_subrun": m // 10, "mc_nthEvtInFile": m % 10, "nu_pdg": -14 if i % 7 == 0 else 14, "current": 2 if i % 11 == 0 else 1,
                    "n_cpi": i % 4, "reco_pt": 0.01 * (i % 500) + 0.1 * k, "reco_pz": 0.02 * i + k, "reco_eavail": 11.0 * i / 1000, "reco_q3": (13.0 * i + k) / 1000,
                    "reco_W": (17.0 * i + k) / 1000, "true_pt": (i % 50) * 0.1 + (0.25 if k >= 8 else 0.0), "true_pz": 1.0 + i % 67,
                    "true_eavail": (3.0 * i + 1e5 * k) / 1000, "true_q3": (5.0 * i + 1e5 * k) / 1000, "true_W": (7.0 * i + 1e5 * k) / 1000,
                    "w_reco": weight(uid, i, False), "w_truth": weight(uid, i, True), "theta_true": 0.001 * i, "vtx_x": i, "vtx_y": 2 * i, "vtx_z": 3 * i}
            for name, v in want.items():
                self.assertAlmostEqual(t[name][n], v, delta=1e-12 * max(1, abs(v)), msg=f"{name}, entry {i}, version {uid}")

    def test_runs_and_reads_everything(self):
        self.assertEqual(self.done.returncode, 0, self.done.stderr)
        self.assertEqual(self.counts, (N, N))
        self.assertIn(f"moved_dump 1L entries {N} read {N} selected {N // 2} ", self.done.stdout)

    def test_background_rows(self):
        rows = [i for i in range(0, N, 2) if not (signal(i) and denom(i))]
        self.check_rows(self.t["bkg"], rows, [0] * len(rows))
        self.same([ord(x) if isinstance(x, str) else int(x) for x in self.t["bkg"]["may_move"]], [int(signal(i) and in_range(i)) for i in rows])

    def test_moved_rows(self):
        rows = [i for i in range(0, N, 2) if signal(i) and not denom(i) and in_range(i)]
        t = self.t["moved"]
        self.assertGreater(len(rows), 300)
        self.same(t["entry"], rows)
        for mode in ("w_truth_", "w_reco_"):                      # Rvp1pi, which the library makes too, is left out
            self.assertEqual({k.removeprefix(mode) for k in t if k.startswith(mode)}, {f"Flux_{k}" for k in range(175)})
        for n, i in enumerate(rows):
            for k in (0, 1, 88, 174):
                self.assertAlmostEqual(t[f"w_truth_Flux_{k}"][n], weight(k + 1, i, True), delta=1e-13)
                self.assertAlmostEqual(t[f"w_reco_Flux_{k}"][n], weight(k + 1, i, False), delta=1e-13)

    def test_recoil(self):
        t = self.t["moved"]
        part = "part_response_recoil_allNonMuonClusters_"
        for n, i in enumerate(t["entry"]):
            want = {"q0": number("MasterAnaDev_recoil_E", i), "fuzz": i + 0.5, "blob_all": number("blob_recoil_E_tracker", i) + number("blob_recoil_E_ecal", i)}
            for p in ("proton", "meson", "em", "other", "low_neutron", "mid_neutron", "high_neutron", "xtalk", "muon", "none"):
                want["part_" + p] = number(part + p + "_id", i)  # the "_od" part is negative, so it counts as zero
            for b in ("p", "meson", "em", "other", "xtalk"):
                want["blob_" + b] = number("blob_recoil_E_tracker_" + b, i) + number("blob_recoil_E_ecal_" + b, i)
            for name, v in want.items():
                self.assertAlmostEqual(t[name][n], v, delta=1e-10 * abs(v), msg=f"{name}, entry {i}")

    def test_shifted_versions_select_their_own_events(self):
        self.assertEqual(self.names, LATERAL)
        t = self.t["lat"]
        may = lambda i, k: signal(i) and in_range(i, k)
        rows = [(i, u) for i in range(N) for u, uid in enumerate(IDS) if (k := uid - 1000) + 1 and (i + k) % 2 == 0 and not (signal(i) and denom(i, k)) and (may(i, k) or measured(i, k))]
        self.same(list(zip(t["entry"], t["u"])), rows)
        marks = [ord(x) if isinstance(x, str) else int(x) for x in t["may_move"]]
        self.same(marks, [int(may(i, IDS[u] - 1000)) for i, u in rows])
        self.assertEqual({(m, measured(i, IDS[u] - 1000)) for m, (i, u) in zip(marks, rows)}, {(0, True), (1, True), (1, False)})
        self.assertTrue({i % 2 for i, _ in rows} == {0, 1})  # also events that the central selection rejects
        self.check_rows(t, [i for i, _ in rows], [IDS[u] for _, u in rows])

    def test_background_rows_of_each_shifted_version(self):
        """All that its saved file has: every kind of background, in the closed range of the measured muon."""
        t, n = self.t["lat"], []
        for u, uid in enumerate(IDS):
            want = [i for i in range(N) if (i + uid - 1000) % 2 == 0 and not (signal(i) and denom(i, uid - 1000)) and measured(i, uid - 1000)]
            self.same([i for i, v, pt, pz in zip(t["entry"], t["u"], t["reco_pt"], t["reco_pz"]) if v == u and pt <= 4.5 and 1.5 <= pz <= 60], want)
            n.append(len(want))
        self.assertGreater(len(set(n)), 5)

    def test_signal_sample(self):
        first = lambda i: not (i % 600 == 400 and denom(i - 300) and signal(i - 300))
        rows = [i for i in range(0, N, 100) if signal(i) and denom(i) and first(i)]
        lost = [i for i in range(0, N, 100) if signal(i) and denom(i) and not first(i)]
        self.assertGreater(len(rows), 5)
        self.assertGreater(len(lost), 0)
        self.check_rows(self.t["sig"], rows, [0] * len(rows))

    def test_a_short_run_is_the_beginning(self):
        import ROOT
        r = self.run_dump("short.root", "1000")
        self.assertEqual(r.returncode, 0, r.stderr)
        got = [int(x) for x in ROOT.RDataFrame("bkg", str(self.tmp / "short.root")).AsNumpy(["entry"])["entry"]]
        self.same(got, [i for i in self.t["bkg"]["entry"] if i < 1000])
        f = ROOT.TFile.Open(str(self.tmp / "short.root"))
        self.assertEqual((f.Get("n_entries").GetVal(), f.Get("n_read").GetVal()), (N, 1000))

    def test_a_message_of_root_ends_the_program(self):
        r = self.run_dump("damaged.root", MOCK_ROOT_ERROR="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("a damaged block", r.stderr)

    def test_only_its_own_objects_are_in_the_file(self):
        import ROOT
        f = ROOT.TFile.Open(str(self.tmp / "full.root"))
        names = {k.GetName() for k in f.GetListOfKeys()}
        self.assertTrue({"bkg", "moved", "lat", "sig"} <= names)
        self.assertNotIn("late", names)

    def test_refusals(self):
        (self.tmp / "gap.txt").write_text("a.root\nmissing.root\n")
        (self.tmp / "empty.txt").write_text("")
        (self.tmp / "there.root").write_text("kept")
        self.assertEqual(self.run_dump("x1.root", manifest="gap.txt").returncode, 4)
        self.assertEqual(self.run_dump("x2.root", manifest="empty.txt").returncode, 3)
        self.assertEqual(self.run_dump("x3.root", manifest="none.txt").returncode, 3)
        self.assertEqual(self.run_dump("x4.root", "0").returncode, 2)
        self.assertEqual(self.run_dump("x5.root", MOCK_VERTICAL="174").returncode, 4)
        self.assertEqual(self.run_dump("x6.root", MOCK_RVP="0").returncode, 4)
        self.assertEqual(self.run_dump("x7.root", "10", MOCK_PREFIX="1").returncode, 0)
        self.assertEqual(self.run_dump("there.root").returncode, 5)
        self.assertEqual((self.tmp / "there.root").read_text(), "kept")
        for x in ("x1", "x2", "x3", "x4", "x5", "x6"):
            self.assertFalse((self.tmp / f"{x}.root").exists(), x)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].endswith(".cpp"):
        SOURCE = Path(sys.argv.pop(1)).resolve()
    unittest.main()
