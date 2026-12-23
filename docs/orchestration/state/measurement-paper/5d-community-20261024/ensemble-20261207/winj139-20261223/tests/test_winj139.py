"""Tests of winj139-20261223 (local; no NERSC, no real event).
    python3 -B tests/test_winj139.py [-v]

The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository, with two made-up event files. The
job then runs from the files it wrote; only the program itself is replaced, which has its own tests in nd-unfolding/winj139."""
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

PKG = Path(__file__).resolve().parents[1]


def load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_winj139", PKG / "mk_winj139.py")
REPO = MK.S.REPO
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
HEAD = subprocess.run([GIT, "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
OLD = 10 ** 18
NAMES = ["control_135", *(f"fit_139_s{s}" for s in (42, 52, 62, 72, 82)), "result_139"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.root = self.d / "ps", self.d / "root"
        self.ps.mkdir(), self.root.mkdir()
        show = ('echo "JobId=777 JobName=winj139 Account=${T_ACC:-m5425} TimeLimit=02:25:00 QOS=${T_QOS:-shared} NumNodes=1 NumCPUs=${T_CPU:-52} MinMemoryNode=${T_MEM:-96G} '
                'JobState=PENDING Reason=JobHeldUser x"')
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {show}',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"',
                     "python3": 'case "$*" in *w_injection_139.py*) echo "program $*" >> "$T/calls"; while [ "$1" != --out ]; do shift; done; mkdir "$2"; '
                                f'for n in ${{MADE:-{" ".join(NAMES)}}}; do echo "{{\\"$n\\": 1}}" > "$2/$n.json"; done; echo "seed 42: ratio"; exit "${{PRC:-0}}" ;; '
                                f'*"numpy, lightgbm"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 lightgbm 4.6.0}}"; exit ;; esac; exec {sys.executable} "$@"'}.items():
            fake_bin(self.d, n, b)
        self.files = [self.root / "a.npz", self.root / "b.npz"]
        for f in self.files:
            f.write_text(f.name)
            os.utime(f, ns=(OLD, f.stat().st_mtime_ns))
        self.inputs = "".join(f"{hashlib.sha256(f.name.encode()).hexdigest()}  {f}\n" for f in self.files).encode()

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300, env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, edit=(), **env):
        src = MK.submit(HEAD, self.inputs).decode()
        return self.sh(subst(src, (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"),
                             ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={sys.executable}\n"), *edit), "submit", **env)

    def job(self, pw, **env):
        src = subst((pw / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                    ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"))
        return self.sh(src, str(pw), SLURM_JOB_ID="777", **env)

    def fetch(self, pw):
        return self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", pw.name)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^winj139-\d{8}T\d{6}Z$")
        return got

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        (self.d / "calls").unlink(missing_ok=True)

    def moved(self):
        return [f.name for f in self.files if f.stat().st_atime_ns != OLD]

    def test_submit_job_and_fetch(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw, c = self.pw(), self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        self.assertEqual(c[0], f"sbatch --parsable --hold -A m5425 -C cpu -N 1 -n 1 -c 52 --mem=96G --no-requeue --licenses=scratch -q shared -t 02:25:00 -J winj139 --chdir {pw} "
                               f"-o {pw}/logs/job-%j.out -e {pw}/logs/job-%j.err {pw}/job.sh {pw}")
        self.assertIn("777|winj139|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual((r.stdout.count(": OK\n"), self.moved()), (2, []))
        self.assertLess(int(re.search(r"clone files=(\d+)", r.stdout).group(1)), 1200)
        self.assertTrue((pw / "code/nd-unfolding/winj139/w_injection_139.py").is_file() and (pw / "code/2d-unfolding/uq/bottom_line_test.py").is_file())
        r = self.job(pw)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2000:])
        self.assertEqual(self.calls()[2:], [f"program -B {pw}/code/nd-unfolding/winj139/w_injection_139.py --npz135 {self.files[0]} --npz139 {self.files[1]} --out {pw}/out"])
        (pw / "logs/job-777.out").write_text(r.stdout)
        (pw / "logs/job-777.err").write_text("")
        r = self.fetch(pw)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-800:])
        for n in NAMES:
            self.assertRegex(r.stdout, rf'== FILE out/{n}\.json sha256=[0-9a-f]{{64}} bytes=\d+\n{{"{n}": 1}}\n')
        self.assertNotIn("NO FILE", r.stdout)
        r = self.submit()                                # the job has started, so its folder stops a second one
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, 3), r.stdout[-600:])
        self.assertEqual(self.job(pw).returncode, 2)     # and the job itself never runs twice

    def test_a_control_that_stops_is_shown(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        r = self.job(pw, PRC="3", MADE="control_135")
        self.assertEqual((r.returncode, "WINJ139 rc=3 " in r.stdout), (3, True))
        for x in ("out", "err"):
            (pw / f"logs/job-777.{x}").write_text("")
        r = self.fetch(pw)
        self.assertEqual((r.returncode, r.stdout.count("== NO FILE out/"), "== FILE out/control_135.json" in r.stdout), (0, 6, True), r.stdout[-600:])

    def test_the_finished_fits_of_a_job_that_was_cut_off_are_shown(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        self.assertEqual(self.job(pw, MADE="control_135 fit_139_s42 fit_139_s52").returncode, 0)
        (pw / "products.sha256").unlink()                # what a node failure or the time limit leaves
        for x in ("out", "err"):
            (pw / f"logs/job-777.{x}").write_text("")
        r = self.fetch(pw)
        self.assertEqual((r.returncode, r.stderr, r.stdout.count("== NO FILE out/"), r.stdout.count("== FILE out/"), "== NO products.sha256" in r.stdout), (0, "", 4, 3, True), r.stdout[-800:])
        self.assertIn('{"fit_139_s52": 1}', r.stdout)

    def test_what_the_job_refuses(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        for env in ({"NOCONDA": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 lightgbm 4.7.0"}):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, "STOP" in r.stdout, len(self.calls())), (2, True, 2), r.stdout)
            (pw / "tmp").rmdir()
        with (pw / "code/nd-unfolding/omnifold_nn_core.py").open("a") as f:
            f.write("#\n")
        self.assertIn("not clean", self.job(pw).stdout)
        (pw / "tmp").rmdir()
        with (pw / "inputs.sha256").open("a") as f:
            f.write("x\n")
        self.assertIn("a sent file changed", self.job(pw).stdout)
        self.assertEqual(len(self.calls()), 2)

    def test_each_refusal_comes_before_any_job(self):
        for env, why in (({"SQ": "5 winj139 PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"), ({"USED": "10099.5"}, "half the m5425 balance"),
                         ({"FILES": "9999000"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")):
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_wrong_event_file_or_a_large_clone_stops_before_any_job(self):
        def stops(why, **k):
            r = self.submit(**k)
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        stops("over 100", edit=[("INODE_CAP=1200 ", "INODE_CAP=100 ")])
        self.files[1].write_text("c")
        stops(f"{self.files[0]}: OK\n{self.files[1]}: ANOTHER FILE ")
        self.files[1].unlink()
        stops(f"{self.files[1]}: UNREADABLE No such file")
        self.inputs = self.inputs.splitlines(True)[0]
        stops("STOP an event file")

    def test_a_job_that_reads_back_wrong_is_cancelled(self):
        for env, last in (({"T_ACC": "m3246"}, "777"), ({"T_QOS": "regular_1"}, "777"), ({"T_CPU": "56"}, "777"), ({"T_MEM": "110G"}, "777"), ({"REL": "1"}, "777"),
                          ({"SBFAIL": "1"}, "-u josephrb -n winj139"), ({"SBOUT": "x"}, "-u josephrb -n winj139")):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, f"scancel {last}", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "winj139-20261222T010203Z"), ("fetch", "small139-20261222T010203Z")):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Generated(unittest.TestCase):
    def test_nothing_is_generated_without_a_commit(self):
        if not MK.C:
            self.assertRaisesRegex(SystemExit, "not filled in", MK.generate)
        self.assertEqual(set(MK.generate(HEAD)), {"inputs.sha256", "submit_remote.sh", "connect_winj139.sh"})

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_winj139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_inputs(self):
        """The declaration's two files, by their full sums, and neither at a protected place."""
        text = (REPO / "docs/orchestration/state/v2-20261130/w-injection-139-20261223/DECLARATION.md").read_text()
        for mass, h in MK.expected().items():
            self.assertRegex(text, rf"\({h[:8]}…, {re.escape(mass)} MeV")
        self.assertEqual(list(MK.PATHS.values()), [f"{P}/ensemble-stage-20261208/inputs/of_inputs_5d.npz", f"{P}/eav139-b1-run2/out/of_inputs_5d_v2.npz"])

    def test_the_charge_is_under_the_limit(self):
        head = MK.submit(HEAD, b"x\n").decode()
        (h, m), = re.findall(r"(?m)^TL=(\d\d):(\d\d):00; CPUS=52; MEM=96G; NODE_H=0\.5 ", head)
        self.assertLess((int(h) + int(m) / 60) * 52 / 256, 0.5)
        self.assertLessEqual(96 * 1024, 52 * 1952)       # MB; no more memory than 52 CPUs' share, or Slurm charges for more CPUs

    def test_nothing_deletes(self):
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "submit_tail.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))


class Launcher(unittest.TestCase):
    NAME = "connect_winj139.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("winj139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        gen = MK.generate(MK.C or HEAD)
        (self.pkg / "submit_remote.sh").write_bytes(gen["submit_remote.sh"])
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = gen[self.NAME].decode()
        self.assertNotIn("small139", src)
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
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
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        pw = "winj139-20261222T010203Z"
        for rc, *args in [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                          (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                          *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "small139" + pw[7:]), ("debug",)))]:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), ("fetch winj139-20261222T010203Z", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (self.pkg / f).read_bytes())


if __name__ == "__main__":
    unittest.main()
