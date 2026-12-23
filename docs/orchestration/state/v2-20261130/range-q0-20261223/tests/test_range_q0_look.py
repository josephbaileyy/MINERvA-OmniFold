"""range_q0_look.py on made-up files, and its launcher against a stand-in for ssh. Nothing connects anywhere.

    python3 -B docs/orchestration/state/v2-20261130/range-q0-20261223/tests/test_range_q0_look.py
"""
import contextlib
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[4]
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402
sys.path.insert(0, str(PKG))
try:
    import uproot
    import range_q0_look as L  # noqa: E402
    NO_UPROOT = None
except ImportError as e:                    # a hosted runner has no uproot; the launcher's tests still run there
    NO_UPROOT = f"SKIPPED, run them where uproot is installed: {e}"

TOKEN = "ACK-COV2D-T1"
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


PRECHARGE = REPO / "docs/orchestration/state/precharge-20261125/inputs/events"


def F(x):                                   # a bent line like MINERvA's
    return np.interp(x, [0, 509, 1500, 1e5], [0, 763.27, 2300, 1.5e5])


def muons(rng, n, scale_range, scale_curv):
    """In MINERvA's units: q/p in 1/GeV, the stored curvature momentum in GeV, the other momenta in MeV (test_real_muons holds that against real rows)."""
    p = rng.uniform(300, 20000, n)
    uc = (p > 5000).astype(np.int32)
    raw = np.where(uc == 1, 1 / p, 1 / (p * (1 + rng.normal(0, .1, n))))
    out = np.where(uc == 1, p * scale_curv, p * scale_range)
    return dict(p=out, pr=np.where(uc == 1, 0., p), pc=np.where(uc == 1, p, 0.) / 1000, qp=-raw * 1000, ur=1 - uc, uc=uc)


def anatuple(path, rng, n, sr, sc, bend=1., od=1., drop=None, far=0., off=0.):
    """One file. A quarter of the events fail a cut, and most of those lie off the q0 curve, as in the first look; off: the share off the curve among the selected."""
    m = muons(rng, n, sr, sc)
    M = L.M
    d = {M + "minos_trk_p": m["p"], M + "minos_trk_p_range": m["pr"], M + "minos_trk_p_curvature": m["pc"], M + "minos_trk_qp": m["qp"],
         M + "minos_used_range": m["ur"] == 1, M + "minos_used_curvature": m["uc"] == 1, M + "minos_trk_is_ok": np.ones(n, bool)}
    fail = np.where(np.arange(n) % 4 == 0, np.arange(n) // 4 % 5, -1)
    vtx = np.column_stack([rng.uniform(-300, 300, n), rng.uniform(-300, 300, n), rng.uniform(6000, 8400, n), np.zeros(n)])
    vtx[fail == 0, 2] = 5000.
    vtx[fail == 1, 0] = 900.
    d["vtx"] = vtx
    d[M + "muon_theta"] = np.where(fail == 2, .4, .1)
    d["isMinosMatchTrack"] = np.where(fail == 3, 0, 1).astype(np.int32)
    d["phys_n_dead_discr_pair_upstream_prim_track_proj"] = np.where(fail == 4, 1, 0).astype(np.int32)
    parts = rng.exponential(300, (n, 5))
    for i, c in enumerate(L.PARTS):
        d[c] = parts[:, i]
    s = parts @ np.array([1, 1, 1, od, 1.])
    d["blob_recoil_E"] = s
    x, y = s.copy(), F(s) * np.where(s > 509, bend, 1.)
    y[(fail >= 0) | (rng.random(n) < off)] *= 1.2
    k = int(far * n)
    x[:k], y[:k] = 1e6, 3e6
    d[M + "recoil_passivecorrected"], d[M + "recoil_E"] = x, y
    if drop:
        del d[drop]
    with uproot.recreate(path) as f:
        f["MasterAnaDev"] = d


@unittest.skipIf(NO_UPROOT, NO_UPROOT or '')
class Program(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup); self.d = self.t.name + "/"
        self.keep = (L.BASE, L.NOV, L.NOV_ROWS, L.TUPLES, L.STEP); self.addCleanup(self.back)
        L.missing.clear()
    def back(self): L.BASE, L.NOV, L.NOV_ROWS, L.TUPLES, L.STEP = self.keep
    def make(self, sr=1.036, bend=1., od=1., nov=True, wrong=0, drop=None, far=0., off=0.):
        rng = np.random.default_rng(1); n = 20000; L.BASE = self.d; T = {}
        for pl in ("1A", "1B"):
            anatuple(self.d + pl + "d.root", rng, n, sr, 1.036, bend, od, far=far); anatuple(self.d + pl + "s.root", rng, 3 * n, 1., 1., drop=drop if pl == "1A" else None, off=off)
            T[pl] = (pl + "d.root", os.path.getsize(self.d + pl + "d.root") + wrong, pl + "s.root", os.path.getsize(self.d + pl + "s.root"))
        L.TUPLES = T; L.NOV = self.d + "nov.root"; L.STEP = 5000
        L.NOV_ROWS = {"data": 40000, "mc_background": 30000, "mc_signal_reco": 90000}
        if nov:
            with uproot.recreate(L.NOV) as f:
                for k, m in L.NOV_ROWS.items():
                    s = (sr, 1.036) if k == "data" else (1., 1.); a = muons(rng, m, *s)
                    b = {"mu_trk_p": a["p"], "mu_trk_p_range": a["pr"], "mu_trk_p_curv": a["pc"], "mu_trk_qp": a["qp"], "mu_used_range": a["ur"], "mu_used_curv": a["uc"]}
                    if k == "mc_signal_reco":
                        for c in b: b[c][::3] = -9999          # misses
                    f[k] = b
    def run_it(self):
        o = io.StringIO()
        with contextlib.redirect_stdout(o): rc = L.main()
        return rc, o.getvalue()
    def ratio(self, out, c, where="November"):
        return float(re.search(r"RESULT A %s.* %s: ratio ([\d.]+)" % (where, c), out).group(1))
    def above(self, out): return [int(x) for x in re.findall(r"RESULT B .*above 0.1%: (\d+)", out)]
    def test_scale_everywhere(self):
        self.make(); rc, out = self.run_it(); self.assertEqual(rc, 0, out)
        for w in ("November", "playlist 1A", "playlist 1B"):
            self.assertAlmostEqual(self.ratio(out, "range", w), 1.036, delta=.01); self.assertAlmostEqual(self.ratio(out, "curvature", w), 1.036, delta=.002)
        self.assertTrue(all(x <= 10 for x in self.above(out)), out)
        self.assertEqual(out.count("times and size during the read: unchanged"), 5)
        self.assertIn("1.000000 blob_recoil_E_od", out)
        self.assertNotIn("nan", out)
    def test_real_muons(self):
        """Real MINERvA muons above 20 GeV (November, committed): the units and the 3.6%. A program with a wrong unit puts none of them into the histogram."""
        m = {}
        for name in ("Data", "MC"):
            a = np.concatenate([np.genfromtxt(PRECHARGE / f"{pl}_{name}.csv.gz", delimiter=",", skip_header=1, usecols=(0, 1, 2, 4)) for pl in ("1A", "1B")])
            pt, pz, qp, uc = a[a[:, 2] < 0].T
            self.assertGreater(len(pt), 10000)
            p = 1000 * np.hypot(pt, pz)                                          # the whole muon momentum: the MINOS part isn't in these rows
            m[name] = L.Muons()
            m[name].add(p, p * 0, 1 / np.abs(qp), qp, 1 - uc, uc)
            self.assertGreater(m[name].inside("curvature"), .99)
        o = io.StringIO()
        with contextlib.redirect_stdout(o):
            L.show_muons("real", m["Data"], m["MC"])
        self.assertAlmostEqual(self.ratio(o.getvalue(), "curvature", "real"), 1.036, delta=.01)
    def test_a_wrong_unit_is_not_read(self):
        self.make(); keep = L.GEV; self.addCleanup(setattr, L, "GEV", keep); L.GEV = 1.
        rc, out = self.run_it(); self.assertEqual(out.count("NOT READ, under 95%"), 6, out); self.assertNotIn("ratio", out)
    def test_the_selection_is_the_earlier_one(self):
        """The same lines as in the earlier check, character for character apart from the names of the two dictionaries."""
        import inspect
        old = (REPO / "measurement-paper/phase1/mp1/s0_inspect_q0_g2.py").read_bytes(); self.assertIn(sha(old), inspect.getsource(L.selected))
        norm = lambda x: re.sub(r"\s+", "", re.sub(r"\b[ajf]\[", "D[", x))  # noqa: E731
        new = norm("".join(inspect.getsource(L.selected).splitlines(True)[2:])).replace("return(", "sel=(")
        self.assertEqual(new, norm("\n".join(old.decode().splitlines()[118:127])))
    def test_a_failing_control_shows(self):
        self.make(off=.05); rc, out = self.run_it(); n = [int(x) for x in re.findall(r"control, simulation against itself: .*above 0.1%: (\d+)", out)]
        self.assertEqual(len(n), 2); self.assertTrue(all(x > 1000 for x in n), out)
    def test_scale_missing_for_range(self):
        self.make(sr=1.); rc, out = self.run_it()
        self.assertAlmostEqual(self.ratio(out, "range"), 1., delta=.01); self.assertAlmostEqual(self.ratio(out, "curvature"), 1.036, delta=.002)
    def test_q0_differs(self):
        self.make(bend=1.003); rc, out = self.run_it(); self.assertTrue(all(x > 5000 for x in self.above(out)), out)
    def test_sum_differs(self):
        self.make(od=1.05); rc, out = self.run_it()
        for a, b in re.findall(r"blob_recoil_E = .*\n +simulation .*0.1% (\d+)\n +data .*0.1% (\d+)", out): self.assertEqual(int(a), 0); self.assertGreater(int(b), 10000)
        self.assertIn("blob_recoil_E = ", out)
    def test_november_gone(self):
        self.make(nov=False); rc, out = self.run_it(); self.assertEqual(rc, 4); self.assertIn("MISSING " + L.NOV, out); self.assertEqual(out.count("RESULT B"), 2)
    def test_one_open_and_always_noatime(self):
        src = (PKG / "range_q0_look.py").read_text()
        self.assertEqual(re.findall(r"os\.open\([^)]*\)", src), ["os.open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)"])
        self.assertEqual(re.findall(r"uproot\.open\([^)]*\)", src), ["uproot.open(q.f)", "uproot.open(q.f)"])
        for word in ("subprocess", "os.system", "O_WRONLY", "O_CREAT", "os.write", ".write(", "recreate", "np.save"):
            self.assertNotIn(word, src)

    def test_a_missing_column_ends_its_part_only(self):
        for drop, parts in (("vtx", ["B 1A", "B 1A against 1B"]), ("blob_recoil_E_od", ["C blob_recoil_E 1A"]),
                            (L.M + "minos_used_range", ["A 1A"]), (L.M + "recoil_E", ["B 1A", "B 1A against 1B"])):
            with self.subTest(drop=drop):
                L.missing.clear(); self.make(drop=drop, nov=False); rc, out = self.run_it()
                self.assertEqual((rc, L.missing), (4, [L.NOV] + parts), out); self.assertIn("no column " + drop, out); self.assertNotIn("nan", out)
                self.assertEqual(out.count("RESULT B"), 2 - ("B 1A" in parts)); self.assertEqual(len(re.findall("RESULT A playlist", out)), 4 - 2 * ("A 1A" in parts))
    def test_left_out_is_shown_as_a_share(self):
        self.make(far=.4); rc, out = self.run_it(); shares = [float(x) for x in re.findall(r"RESULT B .*left out \d+ \(([\d.]+)%\)", out)]
        self.assertEqual(len(shares), 2); self.assertTrue(all(39 < x < 42 for x in shares), out)
        self.make(); L.missing.clear(); rc, out = self.run_it(); self.assertTrue(all(float(x) < 1 for x in re.findall(r"left out \d+ \(([\d.]+)%\)", out)), out)
    def test_other_file(self):
        self.make(wrong=1); rc, out = self.run_it(); self.assertEqual(rc, 4); self.assertIn("not the recorded file", out); self.assertNotIn("RESULT B", out)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("rangeq0-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "range_q0_look.py", self.pkg)
        src = (PKG / "connect_range_q0.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.con = self.pkg / "connect_range_q0.sh"
        self.con.write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.con.read_bytes())
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        self.fake("pmset", "echo \"Now drawing from 'AC Power'\"")
        self.fake("ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        self.fake("ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def fake(self, name, body):
        (self.d / "bin").mkdir(exist_ok=True)
        (self.d / "bin" / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.d / "bin" / name).chmod(0o755)

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.con), *args], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                              env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        for rc, *args in ((3, "0" * 64, TOKEN, "look"), (2, self.sha, "nope", "look"), (3, self.sha, "ACK-COV2D-T2", "look"), (2, self.sha, TOKEN), (2, self.sha, TOKEN, "login"),
                          (2, self.sha, TOKEN, "look", "/x"), (2, self.sha, TOKEN, "look", "--check-only", "x"), (0, self.sha, TOKEN, "look", "--check-only")):
            with self.subTest(args=args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertIn("check-only: no connect made", r.stdout)
        self.assertEqual(self.go(self.sha, TOKEN, "look", T_CERT="2090").returncode, 4)
        (self.d / "NERSC-STOP").touch()
        r = self.go(self.sha, TOKEN, "look")
        self.assertEqual((r.returncode, "no new NERSC step" in r.stdout), (3, True))
        (self.d / "NERSC-STOP").unlink()
        (self.d / "window.lock").unlink()
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        (self.pkg / "range_q0_look.py").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_one_connection_with_the_fixed_command(self):
        for rc in (0, 3):
            (self.d / "ssh.log").unlink(missing_ok=True)
            shutil.rmtree(self.d / "out", ignore_errors=True)
            r = self.go(self.sha, TOKEN, "look", T_RC=str(rc))
            self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
            (line,) = (self.d / "ssh.log").read_text().splitlines()
            self.assertTrue(line.endswith(" saul.nersc.gov ulimit -v 4000000 && exec timeout -k 30 900 nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 "
                                          "/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python -I -B -"), line)
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "range_q0_look.py").read_bytes())
            self.assertNotIn("remote", r.stdout.replace("remote-commands", ""))                 # its output is kept, not shown
            (out,) = (self.d / "out").iterdir()
            self.assertEqual((out / "s.out").read_text(), "remote\n")


class Committed(unittest.TestCase):
    def test_the_launcher_is_the_generators(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_connect.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
