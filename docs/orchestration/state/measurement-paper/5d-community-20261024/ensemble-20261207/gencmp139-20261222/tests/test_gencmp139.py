#!/usr/bin/env python3
"""Tests of gencmp139-20261222 (local; no NERSC, no ROOT; needs numpy).   python3 -B tests/test_gencmp139.py [-v]

The submit script runs for real on a fake pscratch with stub Slurm commands. The rebuild then runs on the files that script
wrote, with a stub ROOT and synthetic GiBUU events (gibuu_C12 is the one sample that reads no ROOT file), through its own
bit-for-bit control. The GENIE and NuWro paths need ROOT: only the job's own B0 tests those."""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = PKG.parents[6]
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

TOKEN = "ACK-COV2D-T1"
PW_RE = r"gencmp139-\d{8}T\d{6}Z"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


def load(path):
    spec = importlib.util.spec_from_file_location("rebuild139", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Case(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps = self.d / "ps"
        self.ps.mkdir()
        self.log = self.d / "calls"
        for n, b in {"squeue": 'cat "$T/sq" 2>/dev/null; true', "sacct": 'cat "$T/sa" 2>/dev/null; true',
                     "iris": 'echo "m3246_g x y ${IRIS:-10.0 100.0}"', "lfs": 'echo "/pscratch 5 ${LFS:-900000000} 0"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo ${SB:-777}', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": 'echo "JobId=777 JobName=gencmp139 Account=${ACC:-m3246_g} TimeLimit=00:30:00 QOS=gpu_debug NumNodes=1 x"'}.items():
            fake_bin(self.d, n, b)
        for ln in (PKG / "INPUTS-139.sha256").read_text().splitlines():
            p = ln.split()[1]
            if p.startswith("/pscratch/sd/j/josephrb/"):
                f = self.ps / p[len("/pscratch/sd/j/josephrb/"):]
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("x")
        (self.d / "flux.dat").write_text("x")

    def submit(self, edit=None, argv=("submit",), **env):
        src = (PKG / "submit_remote.sh").read_text()
        head, rest = src.split("\nput ", 1)
        head = head.replace("P=/pscratch/sd/j/josephrb\n", f"P={self.ps}\n")
        assert str(self.ps) in head
        i = rest.rindex("@@END-OF-SENT-FILE@@")
        tail = rest[i:].replace('  n=$((n + 1)); [ -f', f'  p=${{p/#\\/pscratch\\/sd\\/j\\/josephrb/{self.ps}}}; case "$p" in /cvmfs/*) p={self.d}/flux.dat ;; esac\n  n=$((n + 1)); [ -f')
        assert tail != rest[i:]
        src = head + "\nput " + rest[:i] + tail
        if edit:
            assert src.count(edit[0]) == 1, edit[0]
            src = src.replace(*edit)
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=120,
                              env={**{k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_"))},
                                   "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def pw(self):
        got = [p for p in self.ps.iterdir() if re.fullmatch(PW_RE, p.name)]
        self.assertEqual(len(got), 1)
        return got[0]

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


class Submit(Case):
    def test_writes_every_file_and_submits_one_debug_job(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        pw = self.pw()
        self.assertIn("pinned inputs: 124 listed, 0 missing", r.stdout)
        self.assertRegex(r.stdout, rf"(?m)^SUBMITTED job=777 PW={re.escape(str(pw))}$")
        c = self.calls()
        self.assertEqual(len(c), 1)
        for w in ("-A m3246_g", "-q debug", "-N 1", "-t 00:30:00", f"{pw}/job.sh {pw}"):
            self.assertIn(w, c[0])
        rows = [ln.split("  ") for ln in (pw / "sent.sha256").read_text().splitlines()]
        self.assertEqual({p for _, p in rows}, {str(f.relative_to(pw)) for f in pw.rglob("*") if f.is_file()} - {"sent.sha256", "job.jobid"})
        for h, p in rows:
            self.assertEqual(sha((pw / p).read_bytes()), h)
            if p.startswith(("code/", "tree139/")):
                self.assertEqual((pw / p).read_bytes(), (REPO / p.split("/", 1)[1]).read_bytes())
        self.assertEqual((pw / "job.jobid").read_text(), "777\n")

    def test_refusals_submit_nothing(self):
        for name, kw in {"usage": dict(argv=("submit", "x")), "slurm env": dict(SBATCH_X="1"), "iris": dict(IRIS="99.5 100.0"),
                         "iris text": dict(IRIS="a b"), "quota": dict(LFS="100")}.items():
            with self.subTest(name):
                self.assertEqual(self.submit(**kw).returncode, 2)
        for f, row in (("sq", "5 gencmp139 RUNNING"), ("sa", "9|cov2d-x|RUNNING")):
            (self.d / f).write_text(row + "\n")
            with self.subTest(row):
                self.assertEqual(self.submit().returncode, 2)
            (self.d / f).unlink()
        self.assertEqual([p for p in self.ps.iterdir() if re.fullmatch(PW_RE, p.name)], [])
        self.assertEqual(self.calls(), [])

    def test_a_missing_input_or_a_changed_file_stops(self):
        r = self.submit(edit=("MASS = 0.13957\n", "MASS = 0.13500\n"))
        self.assertIn("STOP rebuild139.py is ", r.stdout)
        shutil.rmtree(self.pw())
        next(self.ps.rglob("pool_b3.npy")).unlink()
        r = self.submit()
        self.assertEqual(r.returncode, 2)
        self.assertRegex(r.stdout, r"(?m)^MISSING \S+/pool_b3\.npy$")
        self.assertEqual(self.calls(), [])

    def test_a_job_that_is_not_the_declared_one_is_cancelled(self):
        self.assertEqual(self.submit(ACC="m3246").returncode, 2)
        self.assertEqual(self.calls()[-1], "scancel 777")

    def test_an_unreadable_job_id_cancels_by_name(self):
        self.assertEqual(self.submit(SB="what").returncode, 2)
        self.assertEqual(self.calls()[-1], "scancel -u josephrb -n gencmp139")


RUN = r'''
import hashlib, io, json, sys
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
pw, o3, mode, tests = sys.argv[1:]
import numpy as np
root = mock.MagicMock(name="ROOT")
sys.modules["ROOT"] = root
sys.path.insert(0, pw)
import rebuild139 as W
sys.path.insert(0, pw + "/code/nd-unfolding")
import fd_gencmp_rebuild as R
W.ORDER3, W.POOL = o3, o3 + "/pool"
W.redirect.__defaults__ = (o3,)
root.gROOT.GetVersion.return_value = "stub"
R.install_memroot = lambda *a: []
if mode == "real":
    flux = R.gfr.DEFAULTS["gibuu_flux"]
    rn, rp = R.read_noatime, o3 + "/flux.dat"
    R.read_noatime = lambda p: (lambda b, r: (b, dict(r, path=p)))(*rn(rp if str(p) == flux else p))
keep = {}
b0 = R.Run.b0
def grab(self, name, parts, refs, checks, cols_of, counts, target, tgt, x, v, n):
    keep.update(x=x, v=v)
    return b0(self, name, parts, refs, checks, cols_of, counts, target, tgt, x, v, n)
R.Run.b0 = grab
rc = W.main(pw, nproc=2, samples="gibuu_C12")
if keep:
    np.savez(pw + "/seen.npz", xsec_flat=keep["x"], sumw2_flat=keep["v"], meta_json=np.asarray("{}"))
sys.exit(rc)
'''


class Rebuild(Case):
    """The rebuild on the files the submit script wrote."""

    def world(self):
        import numpy as np
        sys.path.insert(0, str(REPO / "nd-unfolding/tests"))
        import test_fd_gencmp_rebuild as T
        self.assertEqual(self.submit().returncode, 0)
        pw, o3 = self.pw(), self.ps / "eav139-order3-20261215"
        for i, f in enumerate(sorted(o3.rglob("FinalEvents.dat"))):
            f.write_text(T.gibuu_text(n_ev=40, seed=i))
        e = np.arange(0.0, 100.5, 0.5)
        dens = np.exp(-e[:-1] / 5)
        np.savez(o3 / "gen5d_fluxfix/phi_t.npz", edges=e, phi_t_density=dens, Phi_t=float((dens * 0.5).sum()))
        E = np.arange(0.025, 20.0, 0.05)
        np.savetxt(o3 / "flux.dat", np.column_stack([E, np.exp(-E / 5)]))
        (o3 / "pool").mkdir()
        for b, P in enumerate(T.synthetic_pools()):
            np.save(o3 / f"pool/pool_b{b}.npy", P)
        np.savez(o3 / "gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz", xsec_flat=np.zeros(65856), sumw2_flat=np.zeros(65856), meta_json=np.asarray("{}"))
        self.repin(pw, o3)
        return pw, o3

    def repin(self, pw, o3):
        """the synthetic files' own digests, at this fake root"""
        out = []
        for ln in (PKG / "INPUTS-139.sha256").read_text().splitlines():
            h, p = ln.split()
            q = p.replace("/pscratch/sd/j/josephrb/eav139-order3-20261215", str(o3)).replace("/pscratch/sd/j/josephrb/measurement-paper/phase1/mp5/run/pool", f"{o3}/pool")
            real = o3 / "flux.dat" if p.startswith("/cvmfs/") else Path(q.replace("@PW@", str(pw)))
            out.append(f"{sha(real.read_bytes())}  {q}\n")
        (pw / "INPUTS-139.sha256").write_text("".join(out))
        for n in ("INPUTS-139.filled.sha256", "seen.npz"):
            (pw / n).unlink(missing_ok=True)
        shutil.rmtree(pw / "out", ignore_errors=True)

    def run_it(self, pw, o3):
        r = subprocess.run([sys.executable, "-B", "-c", RUN, str(pw), str(o3), "real", ""], capture_output=True, text=True, timeout=300, cwd=pw)
        return r, json.loads((pw / "out/rebuild.json").read_text())

    def test_gibuu_end_to_end(self):
        pw, o3 = self.world()
        r, rec = self.run_it(pw, o3)                      # order 3's product (zeros here) differs: B0 fails, nothing is written
        self.assertEqual(r.returncode, 3, r.stdout[-3000:] + r.stderr[-3000:])
        self.assertFalse(rec["status"]["gibuu_C12"]["B0"])
        self.assertEqual(list((pw / "out").glob("*.npz")), [])
        shutil.copy(pw / "seen.npz", o3 / "gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz")
        self.repin(pw, o3)
        r, rec = self.run_it(pw, o3)                      # and it passes when that product is this rebuild's
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
        self.assertTrue(rec["status"]["gibuu_C12"]["complete"])
        self.assertEqual(len(list((pw / "out").glob("gibuu_C12_*.npz"))), 9)
        self.assertIn("DEF 139: charged-pion mass 0.13957", r.stdout)
        for x in rec["inputs_read"]:
            self.assertTrue(x["path"].startswith((str(o3), str(pw), "/cvmfs/")), x["path"])

    def test_a_135_converter_refuses_even_if_pinned(self):
        for name, old in (("gibuu_to_xsec3d.py", "MASS_PI, MASS_P = 0.13957"), ("genie_to_xsec3d.py", "MASS_PI_PM = 0.13957")):
            with self.subTest(name):
                shutil.rmtree(self.ps / "eav139-order3-20261215/pool", ignore_errors=True)
                for p in self.ps.glob("gencmp139-*"):
                    shutil.rmtree(p)
                pw, o3 = self.world()
                f = pw / "tree139/3d-unfolding/genie" / name
                s = f.read_text()
                self.assertEqual(s.count(old), 1)
                f.write_text(s.replace(old, old.replace("0.13957", "0.135")))
                self.repin(pw, o3)
                r, rec = self.run_it(pw, o3)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("charged-pion masses", rec["error"])

    def test_redirect_refuses_a_path_left_at_its_135_place(self):
        W = load(PKG / "rebuild139.py")
        sys.path.insert(0, str(REPO / "nd-unfolding"))
        import fd_gencmp_rebuild as R
        saved = (dict(R.gfr.DEFAULTS), dict(vars(R.sup)), R.TARGETS, R.gfr.S5P, R.gfr.REPO)
        try:
            W.redirect(R.gfr, R.sup, R, "/pscratch/sd/j/josephrb/gencmp139-20261222T000000Z")
            pins = {ln.split()[1].replace("@PW@", "/pscratch/sd/j/josephrb/gencmp139-20261222T000000Z") for ln in (PKG / "INPUTS-139.sha256").read_text().splitlines()}
            inp = type("I", (), {"pins": dict.fromkeys(pins)})
            for s in W.SAMPLES.split(","):
                files = R.sample_files(type("C", (), {"inputs": inp}), s)
                self.assertLessEqual({*files["main"], *files.get("supp", []), R.TARGETS[s][0]}, pins)
            self.assertLessEqual({R.gfr.DEFAULTS["gibuu_flux"], R.gfr.DEFAULTS["gibuu_jobcard"], R.sup.FLUX_SUPP, R.sup.GRAPHS_100, f"{R.sup.OUT}/phi_t.npz",
                                  *(f"{R.gfr.DEFAULTS['genie_dir']}/{n}.root" for n in ("xsec_graphs", "flux_mefhc_numu", "flux_mefhc_numu_nuwro")),
                                  *(f"{W.POOL}/pool_b{b}.npy" for b in range(6))}, pins)
            R.gfr.DEFAULTS["gibuu_flux"] = "/pscratch/sd/j/josephrb/s5p-20260926/x"
            with self.assertRaises(SystemExit):
                W.redirect(R.gfr, R.sup, R, "/pscratch/sd/j/josephrb/gencmp139-20261222T000000Z")
        finally:
            R.gfr.DEFAULTS.clear(); R.gfr.DEFAULTS.update(saved[0]); vars(R.sup).update(saved[1])  # noqa: E702
            R.TARGETS, R.gfr.S5P, R.gfr.REPO = saved[2:]


class Fetch(Case):
    def test_prints_the_record_and_no_npz(self):
        self.submit()
        pw = self.pw()
        src = (PKG / "fetch_remote.sh").read_text().replace("P=/pscratch/sd/j/josephrb\n", f"P={self.ps}\n")
        go = lambda *a: subprocess.run(["bash", "-s", *a], input=src, capture_output=True, text=True, timeout=60,  # noqa: E731
                                       env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d)})
        self.assertEqual(go("fetch", pw.name).returncode, 3)              # no logs or outputs yet
        (pw / "out").mkdir()
        (pw / "out/a.npz").write_text("NPZBODY")
        for f in ("logs/job-777.out", "logs/job-777.err", "out.sha256", "out/rebuild.json"):
            (pw / f).write_text(f"text of {f}\n")
        r = go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("text of out/rebuild.json", r.stdout)
        self.assertIn("7 out/a.npz", r.stdout)
        self.assertNotIn("NPZBODY", r.stdout)
        for bad in (("fetch",), ("fetch", "../x"), ("submit", pw.name)):
            self.assertEqual(go(*bad).returncode, 2)


class Job(Case):
    """job.sh itself, with its fixed paths moved to this fake root and stubs for conda and python3."""

    def job(self, name="gencmp139-20261222T010203Z", make=True, **env):
        pw = self.ps / name
        if make:
            (pw / "out").mkdir(parents=True)
            (pw / "code.py").write_text("sent\n")
            (pw / "sent.sha256").write_text(f"{sha(b'sent' + bytes([10]))}  code.py\n")
        fake_bin(self.d, "conda", "[ -z \"$NOCONDA\" ] || exit 1; echo 'conda() { :; }'")
        fake_bin(self.d, "python3", """case "$*" in *sys.prefix*) echo "${PREFIX:-$T/env}"; exit 0 ;; esac
echo ran >> "$T/calls"
[ -n "$NONE" ] || { echo a > out/a.npz; echo r > out/rebuild.json; }
[ -z "$TOUCH" ] || echo changed > code.py
exit ${RB:-0}""")
        src = (PKG / "job.sh").read_text()
        for old, new, n in (("/pscratch/sd/j/josephrb", str(self.ps), 1), ("ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28", f"ENVP={self.d}/env", 1),
                            ("CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda", f"CONDA={self.d}/bin/conda", 1)):
            self.assertEqual(src.count(old), n, old)
            src = src.replace(old, new)
        (self.d / "job.sh").write_text(src)
        self.log.unlink(missing_ok=True)
        r = subprocess.run(["bash", str(self.d / "job.sh"), str(pw)], capture_output=True, text=True, timeout=60, cwd=self.d,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})
        return r, pw

    def test_a_good_run_hashes_its_outputs(self):
        r, pw = self.job()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        self.assertEqual((pw / "out.sha256").read_text(), f"{sha(b'a' + bytes([10]))}  a.npz\n{sha(b'r' + bytes([10]))}  rebuild.json\n")
        self.assertRegex(r.stdout, r"(?m)^REBUILD139 rc=0 end=")

    def test_a_guard_stops_before_the_rebuild(self):
        for i, (text, kw) in enumerate({"STOP conda": dict(NOCONDA="1"), "STOP python3 is not": dict(PREFIX="/usr")}.items()):
            with self.subTest(text):
                r, _ = self.job(f"gencmp139-20261222T01020{i}Z", **kw)
                self.assertEqual(r.returncode, 2)
                self.assertIn(text, r.stdout)
                self.assertEqual(self.calls(), [])
        r, pw = self.job("gencmp139-20261222T010205Z")
        r, _ = self.job(pw.name, make=False)                       # its tmp exists: a second run refuses
        self.assertEqual((r.returncode, self.calls()), (2, []))
        self.assertIn(f"STOP {pw}/tmp", r.stdout)
        shutil.rmtree(pw / "tmp")
        (pw / "code.py").write_text("other\n")
        r, _ = self.job(pw.name, make=False)
        self.assertEqual((r.returncode, self.calls()), (2, []))
        self.assertIn("STOP a sent file changed", r.stdout)
        for bad in ("gencmp139-x", "other"):
            r, _ = self.job(bad)
            self.assertEqual((r.returncode, self.calls()), (2, []))
            self.assertIn("STOP bad PW", r.stdout)

    def test_a_failure_in_the_rebuild_is_the_jobs_exit_code(self):
        for i, (kw, want) in enumerate(((dict(RB="3"), 3), (dict(TOUCH="1"), 9), (dict(NONE="1"), 9), (dict(NONE="1", RB="2"), 2))):
            with self.subTest(kw):
                r, _ = self.job(f"gencmp139-20261222T01021{i}Z", **kw)
                self.assertEqual(r.returncode, want, r.stdout)
                self.assertIn(f"REBUILD139 rc={want} ", r.stdout)


class Generated(unittest.TestCase):
    """Apart from Launcher, whose setUp skips on hosted CI: this check must run there."""

    def test_generated_files_match_and_the_job_writes_only_in_its_pw(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "mk_gencmp139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = "".join((PKG / f).read_text() for f in ("job.sh", "submit_head.sh", "submit_tail.sh", "fetch_remote.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod|git)\b", own))


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("gencmp139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("submit_remote.sh", "fetch_remote.sh"):
            shutil.copy(PKG / f, self.pkg)
        src = (PKG / "connect_gencmp139.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.head, self.tail = src[:b0] + blk, src[b1:]
        self.install()
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def install(self, tail=None):
        (self.pkg / "connect_gencmp139.sh").write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / "connect_gencmp139.sh").read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / "connect_gencmp139.sh"), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        pw = "gencmp139-20261222T010203Z"
        self.refused(3, "0" * 64, TOKEN, "submit")
        self.refused(2, self.sha, "nope", "submit")
        self.refused(3, self.sha, "ACK-COV2D-T2", "submit")
        self.refused(4, self.sha, TOKEN, "submit", T_CERT="1000")
        for bad in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", pw + ";ls"), ("debug",)):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        self.refused(0, self.sha, TOKEN, "submit", "--check-only")
        self.refused(0, self.sha, TOKEN, "fetch", pw, "--check-only")

    def test_a_changed_script_or_a_tape_path_refuses(self):
        p = self.pkg / "submit_remote.sh"
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, "submit")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "submit")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), ("fetch gencmp139-20261222T010203Z", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual(len(log), 1)
            self.assertTrue(log[0].endswith(f"bash -s {mode}"), log[0])
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f).read_bytes())
            self.assertNotIn("\nremote\n", r.stdout)


if __name__ == "__main__":
    unittest.main()
