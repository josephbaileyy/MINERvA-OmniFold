#!/usr/bin/env python3
"""Tests of read-test-launch (local; no NERSC, nothing from MINERvA).   python3 -B tests/test_newread_launch.py

The login step runs for real on a fake scratch, with stand-ins for Slurm's commands and a real sparse clone of this repository at M.  The fetch reads made-up
files in the places where the job writes them.  The job itself is tested in ../read-test/tests."""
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
REPO = Path(__file__).resolve().parents[8]
P = "/pscratch/sd/j/josephrb"
GIT = shutil.which("git")
TOKEN = "ACK-COV2D-T1"
SECRET = "SECRET-VALUE"


def load(name):
    spec = importlib.util.spec_from_file_location(name, PKG / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_connect")
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.bin = self.d / "ps", self.d / "bin"
        self.ps.mkdir()
        self.bin.mkdir()
        self.w, self.stage, self.code = (self.ps / f"newread-p2{x}" for x in ("", "-stage", "-code"))
        sc = 'echo "JobId=777 JobName=newread Account=${T_ACC:-m5425} TimeLimit=${T_TL:-02:00:00} QOS=${T_QOS:-shared} NumNodes=${T_NN:-1-1} NumCPUs=${T_CPU:-$(cat "$T/cpus")} MinMemoryNode=${T_MEM:-$(cat "$T/mem")} JobState=PENDING Reason=${T_WHY:-JobHeldUser} x"'
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; '
                               # the shared queue gives at most 1,905 MB for each CPU: a job that wants more memory gets more CPUs, in pairs (one core is two)
                               'f=${@: -3:1}; c=$(sed -n "s/^#SBATCH --cpus-per-task=//p" "$f"); m=${T_ASK:-$(sed -n "s/^#SBATCH --mem=//p" "$f")}; n=$(( (${m%G} * 1024 + 1904) / 1905 )); '
                               '[ $n -gt $c ] && c=$(( (n + 1) / 2 * 2 )); echo $c > "$T/cpus"; echo $m > "$T/mem"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {sc}',
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"'}.items():
            (self.bin / n).write_text("#!/bin/bash\n" + b + "\n")
            (self.bin / n).chmod(0o755)

    def sh(self, name, arg, **env):
        ed = [(f"\nP={P}\n", f"\nP={self.ps}\n")]
        if name == "submit_remote.sh":
            ed += [("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n")]
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        src = subst((PKG / name).read_text(), *ed)
        return subprocess.run(["bash", "-s", arg], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.bin}:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, **env):
        return self.sh("submit_remote.sh", "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def fetch(self, **env):
        return self.sh("fetch_remote.sh", "fetch", **env)


class Run(Base):
    M = re.search(r"^M=(\w+)$", (PKG / "submit_remote.sh").read_text(), re.M).group(1)

    def test_submit_then_fetch(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        self.assertRegex(c[0], rf"^sbatch --parsable --hold --licenses=scratch --chdir {self.stage} {self.code}/docs/\S+/new-event-files-20270101/read-test/job\.sh {self.code} {self.M}$")
        self.assertIn("job 777 newread shared 02:00:00 array=- -\n777|newread|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual((list(self.w.iterdir()), [p.name for p in self.stage.iterdir()]), ([], ["job.jobid"]))
        print("\nMEASURED", re.search(r"clone files=\d+", r.stdout).group(0))
        job = next(self.code.rglob("read-test/job.sh"))
        head = dict(re.findall(r"^#SBATCH --([\w-]+)=(\S+)$", job.read_text(), re.M))       # what the read-back asks for is what the job script says
        self.assertEqual(head, {"job-name": "newread", "account": "m5425", "constraint": "cpu", "qos": "shared", "nodes": "1", "ntasks": "1", "cpus-per-task": "64", "mem": "116G",
                                "time": "02:00:00", "signal": "B:TERM@180"})
        self.assertIn("\nW=$P/newread-p2\n", job.read_text())
        for f in re.findall(r"\$OCT/(\S+?\.json)", job.read_text()):
            self.assertTrue(list(self.code.rglob(f)), f)
        again = self.submit()
        self.assertEqual((again.returncode, "exists" in again.stdout, len(self.calls())), (2, True, 2))

        names = ("result.json", "times.json", "columns.json", "look-data.json", "look-mc0.json")
        for n in names:
            (self.w / n).write_text(f"text of {n}\n")
        (self.w / "evlogs").mkdir()
        (self.w / "evlogs/whole-central.log").write_text(SECRET)
        (self.stage / "slurm-777.out").write_text("log line\nNEWREAD rc=0 DONE\n")
        ok = {"SA": "777|newread|m5425|shared|COMPLETED|0:0|x\n777.batch|batch|m5425||COMPLETED|0:0|x\n"}
        before = sorted((p, p.stat().st_mtime_ns) for p in self.ps.rglob("*") if p.is_file() and ".git" not in p.parts)
        r = self.fetch(**ok)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        for n in names:
            self.assertIn(f"/{n} sha256={sha(self.w / n)}\ntext of {n}\n", r.stdout)
        self.assertIn("NEWREAD rc=0 DONE\n", r.stdout)
        self.assertIn(f"evlogs/whole-central.log {len(SECRET)} bytes\n", r.stdout)
        self.assertNotIn(SECRET, r.stdout)
        self.assertEqual(before, sorted((p, p.stat().st_mtime_ns) for p in self.ps.rglob("*") if p.is_file() and ".git" not in p.parts))
        r = self.fetch(SQ="777\n", **ok)
        self.assertEqual((r.returncode, "has not ended" in r.stdout, "log line" in r.stdout), (2, True, False))
        r = self.fetch(SA="777|newread|m5425|shared|FAILED|4:0|x\n")
        self.assertEqual((r.returncode, "JOB NOT GOOD: Slurm says [FAILED 4:0]" in r.stdout, "log line" in r.stdout), (3, True, True))
        (self.w / "result.json").unlink()
        r = self.fetch(**ok)
        self.assertEqual((r.returncode, "MISSING" in r.stdout, "text of times.json" in r.stdout), (3, True, True))
        (self.w / "result.json").symlink_to("/etc/hosts")
        self.assertEqual(self.fetch(**ok).returncode, 3)
        (self.w / "result.json").unlink()
        (self.w / "result.json").write_text("x" * 99 + "\n" + "y\n" * 1000001)
        r = self.fetch(**ok)
        self.assertEqual((r.returncode, "TOO LONG" in r.stdout, len(r.stdout) < 10000), (3, True, True))

    def test_what_stops_the_submit(self):
        for why, env in (("is queued or running", {"SQ": "5 newread PENDING\n"}), ("already started", {"SA": "5|newread|FAILED|12\n"}), ("cov2d job is unended", {"SA": "5|cov2d_x|RUNNING|12\n"}),
                         ("half the m5425", {"USED": "10099.5"}), ("scratch room", {"FILES": "9999000"}), ("Slurm input variable", {"SBATCH_QOS": "debug"})):
            with self.subTest(why, env=env):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_wrong_job_is_cancelled(self):
        for env, call in (*(({k: v}, "scancel 777") for k, v in (("T_ACC", "m3246"), ("T_TL", "04:00:00"), ("T_QOS", "regular_1"), ("T_NN", "2-2"), ("T_CPU", "256"), ("T_MEM", "480G"), ("T_ASK", "120G"), ("T_WHY", "Priority"), ("REL", "1"))),
                          ({"SBFAIL": "1"}, "scancel -u josephrb -n newread"), ({"SBOUT": "what"}, "scancel -u josephrb -n newread")):
            with self.subTest(env):
                r = self.submit(**env)
                self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, call, False), r.stdout[-600:])
                if "T_ASK" in env:                                        # what happened on 1 January 2027
                    self.assertRegex(r.stdout, r"(?m)^read back: JobName=newread Account=m5425 TimeLimit=02:00:00 QOS=shared NumNodes=1-1 NumCPUs=66 MinMemoryNode=120G JobState=PENDING Reason=JobHeldUser\ncancelled 777\nSTOP job 777 does not show NumCPUs=64$")
                (self.d / "calls").unlink()
                for x in list(self.ps.iterdir()):
                    shutil.rmtree(x)


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Launcher(unittest.TestCase):
    NAME = "connect_newread.sh"

    def test_it_is_what_the_generator_makes(self):
        self.assertEqual((PKG / self.NAME).read_text(), MK.make())

    def setUp(self):
        self.d = Path(fts.mkdtemp("newread-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        shutil.copy(PKG / "submit_remote.sh", self.pkg)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; echo log >&2; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch", "../x"), ("fetch", "--check-only", "x"), ("debug",)))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").symlink_to("nowhere")
        for m in (("submit",), ("fetch",)):
            r = self.go(self.sha, TOKEN, *m)
            self.assertEqual((r.returncode, "NERSC-STOP exists" in r.stdout), (3, True))
        (self.d / "NERSC-STOP").unlink()
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode in ("submit", "fetch"):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, mode, T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f"{mode}_remote.sh").read_bytes())
            out, = (self.d / "out").glob(mode + "-*")
            self.assertEqual(((out / "s.out").read_text(), (out / "s.err").read_text(), (out / "s-rc.txt").read_text()), ("remote\n", "log\n", "2\n"))


if __name__ == "__main__":
    unittest.main()
