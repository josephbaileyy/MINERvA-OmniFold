#!/usr/bin/env python3
"""Tests of the pion variations: the sums, the readout, and the job with stand-ins for GENIE.   python3 -I -B test_pionfsi.py

Where PyROOT is there (at NERSC, before the submit), the reading of the event and weight files is tested too, and must not be skipped."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pion_sums as S  # noqa: E402
import readout as R  # noqa: E402

try:
    import ROOT
except ImportError:
    ROOT = None
GEN = "code/3d-unfolding/genie"
STAND = {
    "git": 'case "$*" in *rev-parse*) echo "${HEAD:-abc}" ;; esac',
    "squeue": 'echo "${JOBSAYS:-pionfsi 30:00}"',
    "gevgen": 'echo "gevgen $*" >> "$T/calls"; for ((k=1;k<=$#;k++)); do [ "${!k}" = --seed ] && { j=$((k+1)); s=${!j}; }; done; [ "$s" != "${BADSEED:-x}" ] || exit 9; '
              '[ "$s" != "${HANG:-x}" ] || sleep 60; echo x > "gntp.$s.ghep.root"',
    "gntpc": '[ -f "$2" ] || exit 8; echo x > flat.root',
    "grwght1p": 'echo "grwght1p $*" >> "$T/calls"; [ -f "$2" ] || exit 8; [ -n "${NOWEIGHTS:-}" ] || echo x > "$4.root"',
    "python3": 'case "$*" in *" flux "*) echo x > "${@: -1}"; exit "${FLUXRC:-0}" ;; *" sums "*) [ -f flat.root ] && [ -f FrInel_pi.root ] && [ -f FrAbs_pi.root ] || exit 5; echo "{}" > "${@: -1}" ;; esac',
}
SETUP = 'export GENIE=$T/genie GENIE_SPLINES=$(dirname "${BASH_SOURCE[0]}")/gxspl_CH.xml.gz; [ -s "$GENIE_SPLINES" ] && [ -L "$GENIE_COMPAT/libssl.so.10" ] || return 1\n'


def made(n, rng):
    """Made-up events and weights."""
    npi = rng.integers(0, 4, n)
    e = {"cc": rng.random(n) < 0.7, "pt": rng.uniform(0, 3, n), "pz": rng.uniform(1, 30, n), "npi": npi, "eav0": rng.exponential(0.8, n) + 0.14 * npi}
    a = np.clip(rng.normal(0, 0.1, n), -0.4, 0.4)
    return e, {d: np.column_stack([1 - f * a, np.ones(n), 1 + f * a]) for d, f in zip(S.DIALS, (1, 2))}


class Sums(unittest.TestCase):
    def test_event_by_event(self):
        e, w = made(3000, np.random.default_rng(1))
        got = S.sums(e, w)
        for d in S.DIALS:
            for m, mass in S.MASS.items():
                want, total = np.zeros((3, 7)), np.zeros(3)
                for i in range(3000):
                    if not e["cc"][i]:
                        continue
                    total += w[d][i]
                    if np.arctan2(e["pt"][i], e["pz"][i]) < np.pi / 9 and e["pz"][i] >= 1.5:
                        want[:, np.searchsorted(S.EDGES, e["eav0"][i] - e["npi"][i] * mass, side="right") - 1] += w[d][i]
                np.testing.assert_allclose(got["bins"][f"{d}/{m}"], want, rtol=1e-12)
                np.testing.assert_allclose(got["all_cc"][d], total, rtol=1e-12)
        self.assertEqual(got["outside_the_bins"], {"139.57": 0, "135": 0})
        self.assertNotEqual(got["bins"]["FrAbs_pi/139.57"], got["bins"]["FrAbs_pi/135"])

    def test_the_mass_moves_an_event_across_an_edge(self):
        e = {"cc": np.ones(1, bool), "pt": np.array([0.1]), "pz": np.array([5.0]), "npi": np.array([1]), "eav0": np.array([0.237])}      # 0.1020 or 0.0974
        got = S.sums(e, {d: np.ones((1, 3)) for d in S.DIALS})["bins"]
        self.assertEqual((np.argmax(got["FrAbs_pi/135"][1]), np.argmax(got["FrAbs_pi/139.57"][1])), (1, 0))

    def test_the_phase_space(self):
        pt, pz = np.array([0, 4.5, 4.51, 0.1, 0.1, 0.1, 0.1, 1.0, 1.0]), np.array([1.5, 60, 60, 1.49, 60, 60.1, 3, 2.70, 2.80])
        self.assertEqual(S.in_phase_space(pt, pz).tolist(), [True, True, False, False, True, False, True, False, True])

    def test_what_must_stop(self):
        e, w = made(50, np.random.default_rng(2))
        for change in (lambda x: x.__setitem__((3, 1), 1.01), lambda x: x.__setitem__((3, 0), -0.1), lambda x: x.__setitem__((3, 2), np.nan)):
            bad = {d: w[d].copy() for d in w}
            change(bad["FrAbs_pi"])
            with self.assertRaises(SystemExit):
                S.sums(e, bad)
        for k in ("pt", "pz", "eav0"):
            bad = {**e, k: e[k].copy()}
            bad[k][7] = np.nan
            with self.assertRaises(SystemExit):
                S.sums(bad, w)
        np.testing.assert_array_equal(S.align([2, 0, 1], np.arange(9).reshape(3, 3), 3)[:, 0], [3, 6, 0])
        for numbers in ([0, 0, 1], [1, 2, 3], [0, 1]):
            with self.assertRaises(SystemExit):
                S.align(numbers, np.zeros((len(numbers), 3)), 3)


class Readout(unittest.TestCase):
    def rows(self, scale=1.0, n=400, seed=3):
        rng, out = np.random.default_rng(seed), []
        for k in range(R.PROCESSES):
            e, w = made(n, rng)
            out.append({"process": k, **S.sums(e, {d: 1 + scale * (x - 1) for d, x in w.items()})})
        return out

    def test_the_shift_and_its_error(self):
        rows = self.rows()
        o = R.readout(rows)
        B, A = (np.sum([r[k] for r in x], 0) for k, x in (("b", [{"b": r["bins"]["FrInel_pi/139.57"]} for r in rows]), ("a", [{"a": r["all_cc"]["FrInel_pi"]} for r in rows])))
        s = o["shifts"]["FrInel_pi/139.57"]
        for j, k in ((0, 0), (1, 2)):
            np.testing.assert_allclose(s["bins"][j], (B[k] / A[k]) / (B[1] / A[1]) - 1, rtol=1e-9)
            self.assertAlmostEqual(s["total"][j], (B[k].sum() / A[k]) / (B[1].sum() / A[1]) - 1, 12)
        # the error against the scatter of many independent samples
        many = np.array([R.readout(self.rows(n=100, seed=100 + i))["shifts"]["FrAbs_pi/139.57"]["bins"] for i in range(60)])
        said = np.array(R.readout(self.rows(n=100, seed=99))["shifts"]["FrAbs_pi/139.57"]["bins_error"])
        ratio = said / many.std(0, ddof=1)
        self.assertTrue((abs(ratio[:, :6] - 1) < 0.45).all(), ratio)

    def test_the_rule(self):
        o = R.readout(self.rows(scale=1e-3))
        self.assertTrue(o["less_than_1_percent_in_every_bin"])
        self.assertFalse(R.readout(self.rows(scale=1))["less_than_1_percent_in_every_bin"])
        rows = self.rows(scale=1e-3)                                      # only the 135 MeV shift is large: it decides nothing
        for r in rows:
            r["bins"]["FrAbs_pi/135"][2][3] *= 1.05
        o = R.readout(rows)
        self.assertGreater(o["largest_shift"]["FrAbs_pi/135"], 0.04)
        self.assertTrue(o["less_than_1_percent_in_every_bin"])
        for j, k in ((0, 0), (2, 6)):                                     # one bin, one side of one variation is enough to fail
            rows = self.rows(scale=1e-3)
            for r in rows:
                r["bins"]["FrInel_pi/139.57"][j][k] *= 1.02
            self.assertFalse(R.readout(rows)["less_than_1_percent_in_every_bin"])

    def test_the_command_line_and_missing_processes(self):
        rows = self.rows(n=200)
        with tempfile.TemporaryDirectory() as d:
            p, out = Path(d) / "sums.jsonl", Path(d) / "out.json"
            p.write_text("".join(json.dumps(r) + "\n" for r in rows))
            r = subprocess.run([sys.executable, "-B", str(HERE / "readout.py"), str(p), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("DOES NOT HOLD", r.stdout)
            self.assertEqual(json.loads(out.read_text())["events"], 24000)
        dead = {}
        for j in (0, 2):                                                  # one variation without effect, at one sigma, in one process
            dead[j] = json.loads(json.dumps(rows))
            dead[j][5]["bins"]["FrAbs_pi/139.57"][j] = dead[j][5]["bins"]["FrAbs_pi/139.57"][1]
        for bad in (rows[:-1], rows + rows[:1], dead[0], dead[2]):
            with self.assertRaises(SystemExit):
                R.readout(bad)


class Files(unittest.TestCase):
    @unittest.skipUnless(ROOT, "no PyROOT here")
    def test_the_event_and_weight_files(self):
        """Files as gntpc and grwght1p write them, made here; every number from the file against the same number from Python."""
        import array
        n, rng, d = 200, np.random.default_rng(5), tempfile.mkdtemp()
        f = ROOT.TFile.Open(f"{d}/flat.root", "RECREATE")
        t = ROOT.TTree("gst", "")
        iev, neu, nf, pdgf = (array.array("i", [0] * k) for k in (1, 1, 1, 250))
        cc = array.array("b", [0])
        px, py, pz, ef, wght = (array.array("d", [1.0] * k) for k in (1, 1, 1, 250, 1))
        for name, a, kind in (("iev", iev, "iev/I"), ("neu", neu, "neu/I"), ("cc", cc, "cc/O"), ("wght", wght, "wght/D"), ("pxl", px, "pxl/D"), ("pyl", py, "pyl/D"), ("pzl", pz, "pzl/D"),
                              ("nf", nf, "nf/I"), ("pdgf", pdgf, "pdgf[nf]/I"), ("Ef", ef, "Ef[nf]/D")):
            t.Branch(name, a, kind)
        want = []
        for i in range(n):
            iev[0], neu[0], nf[0], cc[0] = i, 14, int(rng.integers(0, 8)), int(rng.random() < 0.7)
            px[0], py[0], pz[0] = rng.normal(0, 0.5), rng.normal(0, 0.5), rng.uniform(1, 20)
            e0 = npi = 0
            for j in range(nf[0]):
                pdgf[j], ef[j] = int(rng.choice([211, -211, 111, 22, 2212, 2112, 321, 13])), rng.uniform(1, 3)
                e0 += ef[j] if abs(pdgf[j]) in (211, 111, 22) else ef[j] - 0.93827 if pdgf[j] == 2212 else 0
                npi += abs(pdgf[j]) == 211
            want.append((bool(cc[0]), np.hypot(px[0], py[0]), pz[0], e0, npi))
            t.Fill()
        t.Write()
        f.Close()
        got = S.read_events(ROOT, f"{d}/flat.root", n)
        for k, x in zip(("cc", "pt", "pz", "eav0", "npi"), zip(*want)):
            np.testing.assert_allclose(got[k], x, rtol=1e-12, err_msg=k)
        with self.assertRaises(SystemExit):
            S.read_events(ROOT, f"{d}/flat.root", n + 1)
        f = ROOT.TFile.Open(f"{d}/w.root", "RECREATE")
        t = ROOT.TTree("FrInel_pi", "")
        num, w, twk = array.array("i", [0]), ROOT.TArrayF(3), ROOT.TArrayF(3)
        t.Branch("eventnum", num, "eventnum/I")
        t.Branch("weights", w)
        t.Branch("twkdials", twk)
        for i in reversed(range(n)):
            num[0] = i
            for k in range(3):
                twk[k], w[k] = k - 1, 1 + (k - 1) * i / 1024
            t.Fill()
        t.Write()
        f.Close()
        np.testing.assert_array_equal(S.read_weights(ROOT, f"{d}/w.root", "FrInel_pi", n)[:, 2], 1 + np.arange(n) / 1024)
        for dial, m in (("FrAbs_pi", n), ("FrInel_pi", n - 1)):
            with self.assertRaises(SystemExit):
                S.read_weights(ROOT, f"{d}/w.root", dial, m)
        subprocess.run(["rm", "-r", d])


class Job(unittest.TestCase):
    def go(self, **env):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(subprocess.run, ["rm", "-r", str(d)])
        for x in ("bin", GEN, "g", "genie/config", "shm", "out"):
            (d / x).mkdir(parents=True)
        for n, b in STAND.items():
            (d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (d / "bin" / n).chmod(0o755)
        spl = d / "g/gxspl_CH.xml.gz"
        if not env.pop("NOSPLINES", None):
            spl.write_text(env.pop("SPLINES_ARE", "x"))
            os.utime(spl, (1e9, 1.1e9))
        (d / GEN / "setup_genie.sh").write_text("return 1\n" if env.pop("NOGENIE", None) else SETUP)
        (d / "code/setup_salloc_env.sh").write_text("")
        for x in ("usr/lib64/libpcreposix.so.0", "usr/lib64/libpcreposix.so.0.0.0", "lib64/libpcre.so.0", "lib64/libpcre.so.0.0.1", "usr/lib64/libssl.so.10", "usr/lib64/libcrypto.so.10"):
            (d / "old" / x).parent.mkdir(parents=True, exist_ok=True)
            (d / "old" / x).write_text("")
        src = (HERE / "sbatch_pionfsi.sh").read_text()
        for a, b in ((r"\nSPLINES=\S+ ", f"\nSPLINES={spl} "), (r"\nSPLINES_SHA=[0-9a-f]{64}\n", f"\nSPLINES_SHA={hashlib.sha256(b'x').hexdigest()}\n"), (r"\nSHM=/dev/shm\n", f"\nSHM={d}/shm\n"), (r"\nOLD_LIBS=\S+ ", f"\nOLD_LIBS={d}/old "),
                     (r"\nLAST=1440; END=1620 ", f"\n{env.pop('LIMITS', 'LAST=1440; END=1620')} ")):
            src, n = re.subn(a, b, src)
            self.assertEqual(n, 1, a)
        r = subprocess.run(["bash", "-s", str(d / "code"), "abc", str(d / "out")], input=src, text=True, capture_output=True, timeout=200,
                           env={**os.environ, "PATH": f"{d}/bin:{os.environ['PATH']}", "T": str(d), "SLURM_JOB_ID": "7", **env})
        self.assertEqual(list((d / "shm").iterdir()), [])
        return d, r

    def test_all_processes(self):
        d, r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-1500:])
        self.assertIn("rows=600 of 600; failed=0; sums=120 of 120", r.stdout)
        self.assertTrue((d / "out/log/DONE").exists())
        self.assertEqual((d / "g/gxspl_CH.xml.gz").stat().st_atime, 1e9)
        calls = (d / "calls").read_text().splitlines()
        gen = [c for c in calls if c.startswith("gevgen")]
        self.assertEqual({int(re.search(r"--seed (\d+) -r \1 ", c)[1]) for c in gen}, set(range(7300000, 7300120)))
        self.assertTrue(all(re.search(r"-n 40000 -e 0,50 -p 14 .*/flux\.root,flux_numu ", c) for c in gen))
        self.assertEqual(sum(bool(re.search(r"-s Fr(Inel|Abs)_pi -t 3 --min-tweak -1 --max-tweak 1 -p 14 ", c)) for c in calls), 240)
        self.assertLess(len(list((d / "out/log").iterdir())), 12)
        self.assertEqual(subprocess.run(["bash", str(HERE / "sbatch_pionfsi.sh"), str(d / "code"), "abc", str(d / "out")], capture_output=True).returncode, 2)

    def test_a_failure_is_not_hidden(self):
        for env, why in (({"BADSEED": "7300007"}, "rows=600 of 600; failed=5; sums=119 of 120"), ({"NOWEIGHTS": "1"}, "failed=360; sums=0 of 120"),
                         ({"HANG": "7300003", "LIMITS": "LAST=12; END=60"}, "failed=5; sums=119 of 120")):
            d, r = self.go(**env)
            self.assertEqual(r.returncode, 2, env)
            self.assertIn(why, r.stdout)
            self.assertFalse((d / "out/log/DONE").exists())
            self.assertTrue((d / "out/log/table.tsv").exists())
        self.assertIn("== process 3, generate.log", (d / "out/log/logs-one-process.txt").read_text())
        for env, why in (({"FLUXRC": "1"}, "the flux file"), ({"NOSPLINES": "1"}, "the cross-section table\n"), ({"SPLINES_ARE": "y"}, "the cross-section table has another sum"), ({"NOGENIE": "1"}, "GENIE's set-up")):
            d, r = self.go(**env)
            self.assertIn(f"STOP {why}", r.stdout)
        for env, why in (({"HEAD": "abd"}, "the clone is at abd"), ({"JOBSAYS": "pionfsi 1:00:00"}, "this job is [pionfsi 1:00:00]")):
            d, r = self.go(**env)
            self.assertIn(f"STOP {why}", r.stdout)
            self.assertFalse((d / "out/log").exists())


if __name__ == "__main__":
    unittest.main()
