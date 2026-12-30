"""Tests of the launch scripts of pions and protons, step 1 (local; no NERSC, no real event).   python3 -B test_launch.py [-v]

The submit script runs for real on a fake pscratch with stub Slurm commands, and the job then runs from the files it wrote, with the
stand-ins of test_job.py for the two environments and the three programs. Launcher as in proton-next-20261224."""
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parent
REPO = PKG.parents[5]
sys.path[:0] = [str(PKG), str(REPO / "docs/orchestration/fleet-power")]
import fleet_test_support as fts  # noqa: E402
from test_job import STUB  # noqa: E402

spec = importlib.util.spec_from_file_location("mk_pions", PKG / "mk_pions.py")
MK = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MK)
P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
BUILT = MK.build()
SENT = {"job.sh", "pp_lists.py", "pp_read.py", "pp_fit.py", "g0_produce.py", "manifests/1B_MC.txt", "s1_npz_sha256.txt", "carried/bins.tsv", "carried/omnifold_nn_core.py",
        "carried/s5c_unfold.py", "carried/s5p_stage1_inspect.py", "carried/xsec_nd.py"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Package(unittest.TestCase):
    def test_nothing_deletes_and_the_limits_agree(self):
        job, fetch, sub = (PKG / "job.sh").read_text(), (PKG / "fetch_remote.sh").read_text(), BUILT["submit_remote.sh"].decode()
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod|git|unlink)\b", job + fetch))
        self.assertIn("\nTL=00:30:00; NODE_H=0.5; ", sub)
        num = {k: int(v) for k, v in re.findall(r"(?m)^(LIMIT|LISTS|READ|RESERVE|MINFIT)=(\d+)", job)}
        self.assertEqual((num["LIMIT"], len(num)), (1800, 5))
        self.assertGreaterEqual(num["LIMIT"], num["LISTS"] + num["READ"] + num["MINFIT"] + num["RESERVE"])

    def test_paths_and_sums_are_those_of_runs_before(self):
        old = (REPO / "docs/orchestration/state/measurement-paper/v21-design/proton-next-20261224/job.sh").read_text()
        job = (PKG / "job.sh").read_text()
        for k in ("PY", "ENVF", "CONDA", "SELSET"):
            self.assertEqual(re.search(rf"(?m)^{k}=(\S+)", job)[1], re.search(rf"(?m)^{k}=(\S+)", old)[1], k)
        rows = BUILT["INPUTS-PIONS.sha256"].decode().splitlines()
        self.assertEqual(rows[0], "9a16331f1c02103e3b5de5e6c00139aa39393ee11eb34881bea0b9a890344e2f  " + re.search(r"(?m)^SELSET=(\S+)", job)[1])
        folder = re.search(r"(?m)^S1=(\S+)", job)[1]
        listed = (REPO / "docs/orchestration/state/measurement-paper/phase1/mp2/s1_npz_sha256.txt").read_text().splitlines()
        self.assertEqual(rows[1:], [x.replace("  ", f"  {folder}/") for x in listed])
        self.assertEqual(len(rows), 13)

    def test_a_file_with_another_sum_is_not_sent(self):
        for name, (path, _) in MK.CARRIED.items():
            with mock.patch.dict(MK.CARRIED, {name: (path, "0" * 64)}), self.assertRaisesRegex(SystemExit, "is not the pinned file"):
                MK.build()
        for name in MK.GOOD_OLD:
            with mock.patch.dict(MK.GOOD_OLD, {name: "0" * 64}), self.assertRaisesRegex(SystemExit, "is not the pinned file"):
                MK.build()

    def test_what_a_heredoc_cannot_carry(self):
        files = MK.sent()
        for raw in (b"no end of line", b"a\n@@END-OF-SENT-FILE@@\n", b"a\0b\n"):
            with self.assertRaisesRegex(SystemExit, "heredoc"):
                MK.submit(b"x\n", files | {"job.sh": raw})

    def test_the_paths_stand_once_in_the_job(self):
        files = MK.sent()
        with mock.patch.object(MK, "HERE", Path(tempfile.mkdtemp())) as d:
            self.addCleanup(shutil.rmtree, d)
            (d / "job.sh").write_text("SELSET=/a\nSELSET=/b\nS1=/c\n")
            with self.assertRaisesRegex(SystemExit, "no single SELSET"):
                MK.inputs(files)
            (d / "job.sh").write_text("SELSET=/a\nS1=/c\n")
            with self.assertRaisesRegex(SystemExit, "12 input files instead of 13"):
                MK.inputs(files | {"s1_npz_sha256.txt": b"".join(files["s1_npz_sha256.txt"].splitlines(True)[1:])})

    def test_nothing_is_written_without_the_bound_rule(self):
        before = sorted(PKG.iterdir())
        for rule in ("", "0" * 64):
            for argv in (["x"], ["x", "--check"]):
                with mock.patch.object(MK, "RULE", rule), mock.patch.object(sys, "argv", argv), self.assertRaisesRegex(SystemExit, "isn't the bound rule"):
                    MK.main()
        self.assertEqual(sorted(PKG.iterdir()), before)
        with mock.patch.object(sys, "argv", ["x", "--chekc"]), self.assertRaisesRegex(SystemExit, "usage"):
            MK.main()

    def test_write_and_check(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        for p in PKG.iterdir():
            if p.is_file():
                shutil.copy(p, d)
        with mock.patch.object(MK, "HERE", d), mock.patch.object(MK, "RULE", sha(d / "RULE.md")), mock.patch("builtins.print"):
            with mock.patch.object(sys, "argv", ["x"]):
                self.assertEqual(MK.main(), 0)
            for name, body in BUILT.items():
                self.assertEqual((d / name).read_bytes(), body)
            with mock.patch.object(sys, "argv", ["x", "--check"]):
                self.assertEqual(MK.main(), 0)
                for name in BUILT:
                    (d / name).write_bytes(BUILT[name] + b"#\n")
                    self.assertEqual(MK.main(), 1, name)
                    (d / name).write_bytes(BUILT[name])
                (d / name).unlink()
                self.assertEqual(MK.main(), 1)

    @unittest.skipUnless(MK.RULE, "the rule isn't bound yet")
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_pions.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Remote(unittest.TestCase):
    """submit, job and fetch on a fake pscratch"""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.inputs, self.hold = self.d / "ps", self.d / "inputs", self.d / "hold"
        for x in (self.ps, self.inputs, self.hold):
            x.mkdir()
        self.names = [r.split("  ")[1] for r in BUILT["INPUTS-PIONS.sha256"].decode().splitlines()]
        for n in self.names:
            (self.inputs / Path(n).name).write_text("x")
        for n, b in {"squeue": 'echo "$T_SQ"', "sacct": 'echo "$T_SA"', "iris": 'echo "m3246_g x y ${T_USED:-10.0} 100.0"', "lfs": 'echo "/pscratch ${T_DISK:-5} 900000000 0"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "${T_JOB:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": 'echo "JobId=777 JobName=${T_NAME:-pions} Account=${ACC:-m3246_g} TimeLimit=${T_TL:-00:30:00} QOS=${Q:-gpu_debug} NumNodes=${T_N:-1} JobState=PENDING x"'}.items():
            fake_bin(self.d, n, b)

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=100, env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "T_SQ": "", "T_SA": "", **env})

    def submit(self, *argv, **env):
        src = BUILT["submit_remote.sh"].decode()
        a, b = src.index("\nput "), src.rindex("@@END-OF-SENT-FILE@@")
        head, tail = src[:a].replace(f"P={P}\n", f"P={self.ps}\n"), src[b:].replace("  n=$((n + 1)); [ -f", f'  p={self.inputs}/${{p##*/}}\n  n=$((n + 1)); [ -f')
        self.assertTrue(head != src[:a] and tail != src[b:])
        return self.sh(head + src[a:b] + tail, *(argv or ("submit",)), **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^pions-\d{8}T\d{6}Z$")
        return got

    def test_submits_one_debug_job(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-1500:])
        self.assertIn("pinned inputs: 13 listed, 0 missing", r.stdout)
        self.assertIn(f"777|pions|PENDING\nSUBMITTED job=777 PW={self.pw()}\n", r.stdout)
        pw = self.pw()
        self.assertEqual(len(self.calls()), 1)
        for w in ("-A m3246_g", "-q debug", "-N 1", "-t 00:30:00", "--no-requeue", "-J pions", f"{pw}/job.sh {pw}"):
            self.assertIn(w, self.calls()[0])
        self.assertEqual({p.relative_to(pw).as_posix() for p in pw.rglob("*") if p.is_file()}, SENT | {"INPUTS-PIONS.sha256", "sent.sha256", "job.jobid"})
        for f in ("job.sh", "pp_lists.py", "pp_read.py", "pp_fit.py"):
            self.assertEqual((pw / f).read_bytes(), (PKG / f).read_bytes())
        self.assertEqual(sum(p.stat().st_size for p in pw.rglob("*") if p.is_file()) < 1_000_000, True)

    def test_what_stops_the_submit(self):
        for env in ({"ACC": "m3246"}, {"Q": "gpu_regular"}, {"T_TL": "02:00:00"}, {"T_N": "2"}, {"T_NAME": "other"}):
            with self.subTest(env):
                self.assertEqual(self.submit(**env).returncode, 2)
                self.assertEqual(self.calls()[-1], "scancel 777")
                shutil.rmtree(self.pw())
        (self.d / "calls").unlink()
        for env in ({"T_SQ": "5 pions PENDING"}, {"T_SA": "5|cov2d_x|RUNNING"}, {"T_USED": "99.5"}, {"T_DISK": "899000000"}, {"SBATCH_QOS": "x"}):
            with self.subTest(env):
                self.assertEqual((self.submit(**env).returncode, self.calls(), list(self.ps.iterdir())), (2, [], []))
        for argv in (("fetch",), ("submit", "x")):
            self.assertEqual((self.submit(*argv).returncode, self.calls()), (2, []))
        for n in (self.names[0], self.names[7]):
            (self.inputs / Path(n).name).unlink()
            self.assertEqual((self.submit().returncode, self.calls()), (2, []))
            shutil.rmtree(self.pw())
            (self.inputs / Path(n).name).write_text("x")

    def test_from_submit_to_the_fetch(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        for p in ("python", "fit/python3"):
            (self.d / p).parent.mkdir(exist_ok=True)
            (self.d / p).write_text(STUB)
            (self.d / p).chmod(0o755)
        fake_bin(self.d, "conda", f"echo 'conda() {{ PATH={self.d}/fit:$PATH; }}'")
        fake_bin(self.d, "time", 'shift; shift; echo t > "$1"; shift; exec "$@"')
        job = (PKG / "job.sh").read_text()
        for a, b in ((r"\^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), (r"(?m)^PY=.*$", f"PY={self.d}/python"), (r"(?m)^ENVF=.*$", "ENVF=/env"), (r"(?m)^CONDA=.*$", f"CONDA={self.d}/bin/conda"),
                     (r"(?m)^TIME_BIN=.*$", f"TIME_BIN={self.d}/bin/time")):
            job, n = re.subn(a, lambda _: b, job)
            self.assertEqual(n, 1, a)
        r = self.sh(job, str(pw), HOLD=str(self.hold), PREFIX="/env")
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        self.assertIn("PIONS OK\nPIONS rc=0 end=", r.stdout)
        first = (self.hold / "calls").read_text().splitlines()
        for flag, name in (("--sums", "s1_npz_sha256.txt"), ("--g0", "."), ("--carried", "carried"), ("--manifests", "manifests")):  # what the programs ask for has been sent
            row = next(x for x in first if flag in x).split()
            self.assertEqual(row[row.index(flag) + 1], name)
            self.assertTrue((pw / name).exists())
        src = (PKG / "fetch_remote.sh").read_text().replace(f"P={P}\n", f"P={self.ps}\n")
        self.assertEqual(self.sh(src, "fetch", pw.name).returncode, 3)                      # Slurm's two logs are missing
        for e in ("out", "err"):
            (pw / f"logs/job-777.{e}").write_text(f"text of {e}\n")
        f = self.sh(src, "fetch", pw.name)
        self.assertEqual((f.returncode, f.stderr), (0, ""), f.stdout[-800:])
        for w in ("text of out\n", "text of err\n", "pp_lists.py\n", "pp_read.py\n", "pp_fit.py\n", "== FILE sent.sha256", "== FILE out/lists.txt", "== FILE out/read.txt", "== FILE out/fit.txt", "== FILE out/read.time"):
            self.assertIn(w, f.stdout)
        self.assertRegex(f.stdout, r"(?m)^\d+ events\.npz$")
        self.assertNotIn("== FILE events.npz", f.stdout)
        (pw / "out/fit.txt").write_text("x" * 1000001)
        f = self.sh(src, "fetch", pw.name)
        self.assertEqual((f.returncode, "FETCH-ERROR out/fit.txt: only its first" in f.stdout), (3, True))
        for bad in (("fetch",), ("fetch", "../x"), ("fetch", "pnext" + pw.name[5:]), ("submit", pw.name)):
            f = self.sh(src, *bad)
            self.assertEqual((f.returncode, "STOP usage" in f.stdout), (2, True), bad)


class Launcher(unittest.TestCase):
    NAME = "connect_pions.sh"
    PWN = "pions-20270126T010203Z"

    def setUp(self):
        self.d = Path(fts.mkdtemp("pions-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        (self.pkg / "submit_remote.sh").write_bytes(BUILT["submit_remote.sh"])
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = BUILT[self.NAME].decode()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"), (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", self.PWN, "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "pnext" + self.PWN[5:]), ("debug",)))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), (f"fetch {self.PWN}", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (self.pkg / f).read_bytes())
            self.assertIn("(output not shown: commit OUT first)" if mode == "submit" else "(output not shown: first commit the sha256 and size of s.out, but not s.out itself)", r.stdout)
            self.assertEqual(r.stdout.count("output not shown"), 1)
            self.assertNotIn("remote\n", r.stdout)


if __name__ == "__main__":
    unittest.main()
