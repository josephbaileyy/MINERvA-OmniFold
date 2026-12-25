"""LL5D-139's launch scripts against stand-ins for Slurm, ssh and the allocation tools. The login script runs whole: it makes its real sparse checkouts, of
a throwaway commit in which made-up pins and a made-up world file are filled in, and builds the real table there. Nothing connects anywhere.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223/tests/test_scripts139.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
C = Path("nd-unfolding/ensemble/ll5d139")
REL = PKG.relative_to(REPO)
sys.path[:0] = [str(REPO / "docs/orchestration/fleet-power"), str(REPO / "nd-unfolding/tests"), str(REPO / C)]
import fleet_test_support as fts  # noqa: E402
import test_launch139 as tl  # noqa: E402

P = "/pscratch/sd/j/josephrb"
PRODUCER = tl.bd.MPRIME
TOKEN = "ACK-COV2D-T1"
SLURM = r'''
import json, os, re, sys
from pathlib import Path
T, name, a = Path(os.environ["T_DIR"]), Path(sys.argv[0]).name, sys.argv[1:]
log = T / "calls"
def opt(x):
    return a[a.index(x) + 1] if x in a else next((y.split("=", 1)[1] for y in a if y.startswith(x + "=")), "")
with log.open("a") as f:
    f.write(json.dumps([name, *a]) + "\n")
if name == "sbatch":
    if not re.fullmatch("[a-z0-9_]+", opt("-J")):                 # Slurm takes more; cov2d's guard and job register don't (2026-12-23)
        sys.exit(1)
    if opt("-J") == os.environ.get("T_FAIL"):
        sys.exit(1)
    i = 1000 + sum('"sbatch"' in x for x in log.read_text().splitlines())
    # Slurm's own spellings, from committed logs: 31:00:00 reads back as 1-07:00:00, a CPU job in regular as regular_1, a GPU job as gpu_<qos>
    h, rest = opt("-t").split(":", 1)
    tl = opt("-t") if int(h) < 24 else "%d-%02d:%s" % (int(h) // 24, int(h) % 24, rest)
    qos = "gpu_" + opt("-q") if opt("-C") == "gpu" else {"regular": "regular_1"}.get(opt("-q"), opt("-q"))
    ex = sorted(x for x in opt("--exclude").split(",") if x)
    ex = ex[:-1] if os.environ.get("T_EXC") else ex
    named = ex[0] if len(ex) == 1 else "nid[" + ",".join(x[3:] for x in ex) + "]" if ex else "(null)"
    (T / f"job{i}").write_text(" ".join(["JobId=%d" % i, "JobName=" + opt("-J"), "Account=" + opt("-A"), "TimeLimit=" + tl, "QOS=" + os.environ.get("T_QOS", qos),
                                         "JobState=PENDING", "ExcNodeList=" + named, "x"]))
    if os.environ.get("T_LOST"):                                  # Slurm took the job, and sbatch says that it failed
        sys.exit(1)
    print(i)
elif name == "scontrol" and a[:2] == ["show", "hostnames"]:
    pre, _, inner = a[2].partition("[")
    print("\n".join(pre + x for x in inner.rstrip("]").split(",")) if inner else a[2])
elif name == "scontrol" and a[0] == "show":
    print((T / f"job{a[2]}").read_text())
'''


def fake(d: Path, name: str, body: str, shebang="#!/bin/bash") -> None:
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text(f"{shebang}\n{body}\n")
    (d / "bin" / name).chmod(0o755)


def git(root, *a) -> str:
    return subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True, text=True).stdout.strip()


class Login(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tl.World.setUpClass()                                                 # made-up inputs, pins and world file
        cls.d = Path(tempfile.mkdtemp(prefix="l139-scripts-")).resolve()
        cls.src = cls.d / "src"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(cls.src)], check=True, capture_output=True)
        old = PKG.parent / "ll5d-launch-20261209"                              # the file set of the real deploy, by the package's own lists
        rows = [("/" if n != "paths" and not x.startswith("/") else "") + x for n in ("paths", "required", "wrapper")
                for x in (old / f"sparse-{n}.txt").read_text().splitlines() if x and not x.startswith("#")]
        git(cls.src, "sparse-checkout", "set", "--no-cone", *rows, f"/{REL}/")
        git(cls.src, "checkout", "-q", "--detach", git(REPO, "rev-parse", "HEAD"))
        for rel in (C, REL):                                                   # this working tree's files, committed or not
            shutil.copytree(REPO / rel, cls.src / rel, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        made = cls.src / "made"
        shutil.copytree(tl.World.repo / "made", made)
        shutil.copy(tl.World.world, cls.src / C / "world139.json")
        shutil.copy(tl.World.pins, cls.src / C / "pins139.json")
        with (cls.src / REL / "sparse139.txt").open("a") as f:
            f.write("made/pins.json\nmade/manifest.json\nmade/inputs.json\n")
        (cls.src / "setup_salloc_env.sh").write_text(f"export CONDA_PREFIX={sys.prefix} PATH={sys.prefix}/bin:$PATH\n[ -z \"$T_NOENV\" ]\n")
        git(cls.src, "add", "--sparse", ".")
        git(cls.src, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "made up")
        cls.M = git(cls.src, "rev-parse", "HEAD")
        r = subprocess.run([sys.executable, "-I", "-B", str(cls.src / C / "table139.py"), "--producer-repo", str(REPO), "--out", str(cls.d / "tables")],
                           capture_output=True, text=True, cwd=cls.src)
        if r.returncode:
            raise AssertionError(r.stdout + r.stderr)
        cls.t_sha = json.loads(r.stdout)["table_sha256"]
        cls.t = json.loads((cls.d / "tables/table139.json").read_text())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d)
        tl.World.tearDownClass()

    def setUp(self):
        self.w = Path(tempfile.mkdtemp(dir=self.d))
        self.ps = self.w / "ps"
        self.ps.mkdir()
        for n in ("sbatch", "scontrol", "scancel"):
            fake(self.w, n, SLURM, f"#!{sys.executable}")
        fake(self.w, "squeue", 'printf "%s" "$T_SQ"')
        fake(self.w, "sacct", 'printf "%s" "$T_SA"')
        fake(self.w, "iris", 'echo "m3246_g x y 10.0 ${T_BAL:-1000.0}"; echo "m3246 x y 1000.0 1000.0"; echo "m5425 x y 401.9 10100.0"')
        fake(self.w, "showquota", """
b=+-------------+------------+-------------+----------------+------------+-------------+----------------+
echo "$b"; echo '| File system | Space used | Space quota | Space used (%) | Inode used | Inode quota | Inode used (%) |'; echo "$b"
echo "| pscratch | ${T_TIB:-17.00}TiB | ${T_TIBQ:-20.00}TiB | ${T_TIBP:-85.0%} | ${T_INO:-9.10}M | ${T_INOQ:-10.00}M | ${T_INOP:-91.0%} |"; echo "$b" """)
        real = shutil.which("git")
        fake(self.w, "git", f'if [ "$1" = clone ]; then exec {real} clone -q --shared --no-checkout {self.src} "${{@: -1}}"; fi; exec {real} "$@"')

    def bash(self, name: str, *args, **env):
        src = (PKG / name).read_text()
        for a, b in ((f"P={P}\n", f"P={self.ps}\n"), (f"P={P};", f"P={self.ps};"), ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={sys.executable}"),
                     ("PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PY={sys.prefix}/bin/python3")):
            src = src.replace(a, b)
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *args], input=src, capture_output=True, text=True, timeout=200,
                              env={**clean, "PATH": f"{self.w}/bin:{os.environ['PATH']}", "T_DIR": str(self.w), **env})

    def calls(self, name="sbatch"):
        f = self.w / "calls"
        return [c[1:] for c in map(json.loads, f.read_text().splitlines()) if c[0] == name] if f.exists() else []

    def folder(self, r) -> Path:
        return Path(re.search(r"^SUBMITTED mode=\S+ jobs=.* PW=(\S+)$", r.stdout, re.M).group(1))

    def record(self, pw: Path, kind: str, i: int, node: str, job: str, **edit):
        d = pw / kind / (f"job-{i}" if kind == "repeat" else f"task-{i}" if kind in ("main", "pilot") else "")
        d.mkdir(parents=True, exist_ok=True)
        rec = {"schema": "ll5d139-run/1", "pass": kind, "index": i, "table_sha256": self.t_sha, "verdict": "PASS", "node": node, "slurm_job": job, **edit}
        (d / "launch-run.json").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
        return d / "launch-run.json"

    def debugged(self, **edit) -> str:
        pw = self.ps / "ensemble-debug-ll5d139-20270101T000000Z"
        f = self.record(pw, "debug", 0, "n", "1", **{"deploy": {"wrapper_head": self.M}, **edit})
        return f"{pw.name}:{tl.ec.sha256_file(f)}"

    def test_debug_and_a_step(self):
        r = self.bash("login139.sh", "debug", self.M, self.t_sha)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-2000:])
        pw = self.folder(r)
        self.assertEqual(tl.cap.debug_pw(pw), pw)
        (a,) = self.calls()
        for w in (["-A", "m3246_g"], ["-q", "debug"], ["-t", "00:30:00"]):
            self.assertEqual(a[a.index(w[0]) + 1], w[1])
        self.assertIn("--hold", a)
        self.assertEqual(a[-5:], [str(pw), self.M, "debug", "0", f"{pw}/tables/table139.json:{self.t_sha}"])
        self.assertEqual(self.calls("scontrol")[-1], ["release", "1001"])
        self.assertEqual(self.calls("scancel"), [])
        cal = f"{self.ps}/x/calib.json:{'1' * 64}:{'2' * 64}"
        r = self.bash("login139.sh", "step", self.M, "gate-g18", cal)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-2000:])
        a = self.calls()[-1]
        self.assertEqual(a[a.index("-J") + 1], "ll5d139_gate_g18")
        self.assertEqual((a[a.index("-A") + 1], a[a.index("-t") + 1], a[-4:]), ("m5425", "31:00:00", ["0", "-", "gate-g18", cal]))
        self.assertEqual((a.count("--exclusive"), a[a.index("-N") + 1], a[a.index("-C") + 1]), (1, "1", "cpu"))
        self.assertEqual(tl.t139.STEP_SECONDS["gate-g18"], 31 * 3600)
        step, n = self.folder(r), len(self.calls())
        busy = {"T_SQ": "1003 ll5d139_gate_g18 RUNNING\n"}
        for args in (("step", self.M, "gate-g18", cal), ("debug", self.M, self.t_sha)):               # the same gate twice, or any other pass beside a gate
            r = self.bash("login139.sh", *args, **busy)
            self.assertEqual((r.returncode, "is queued or running" in r.stdout, len(self.calls())), (2, True, n), r.stdout[-800:])
        r = self.bash("login139.sh", "step", self.M, "gate-ar23", cal, **busy)                        # the two gates run side by side
        self.assertEqual((r.returncode, len(self.calls())), (0, n + 1), r.stdout[-3000:] + r.stderr[-2000:])
        self.assertEqual(self.calls("scancel"), [])
        self.first_and_step_jobs(step, pw)

    def first_and_step_jobs(self, step: Path, dbg: Path):
        """The job script on what the login made: both checkouts pass the driver's own checks, and the driver's exit code comes back."""
        env = {"SLURMD_NODENAME": "n1", "SLURM_JOB_ID": "5"}
        table = f"{dbg}/tables/table139.json:{self.t_sha}"
        r = self.bash("job139.sh", str(dbg), self.M, "first", "0", table, **env)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)                 # production never runs in a debug folder
        self.assertIn("never runs in a debug folder", r.stdout)
        pw = self.ps / "ll5d139-main-20270101T000000Z"
        dbg.rename(pw)
        (pw / "ENS-DEBUG-PW.json").unlink()
        git(pw / "deploy/wrapper", "worktree", "repair", str(pw / f"deploy/producer-{PRODUCER}"))
        table = f"{pw}/tables/table139.json:{self.t_sha}"
        r = self.bash("job139.sh", str(pw), self.M, "first", "0", table, **env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rec = json.loads((pw / "first/launch-run.json").read_text())
        self.assertEqual((rec["verdict"], rec["deploy"]["wrapper_head"], rec["deploy"]["proof"]["producer_commit"]), ("PASS", self.M, PRODUCER))
        self.assertEqual(self.bash("job139.sh", str(pw), self.M, "main", "array", table, SLURM_ARRAY_TASK_ID="265", **env).returncode, 2)
        self.assertEqual(self.bash("job139.sh", str(pw), self.M, "first", "0", table, T_NOENV="1", **env).returncode, 2)
        r = self.bash("job139.sh", str(step), self.M, "step", "0", "-", "calib", **env)      # the made-up pins are no LL5D pins: the step runs and refuses
        rec = json.loads((step / "step/calib/launch-run.json").read_text())
        self.assertEqual((r.returncode, rec["verdict"]), (1, "FAIL"), r.stdout + r.stderr)
        self.assertNotEqual(rec["rc"], 0)
        (pw / "deploy/wrapper/setup_salloc_env.sh").write_text("true\n")
        r = self.bash("job139.sh", str(pw), self.M, "first", "0", table, **env)
        self.assertEqual((r.returncode, "is not clean at" in r.stdout), (2, True))

    def test_the_pilot_then_the_main_run(self):
        dbg = self.debugged()
        r = self.bash("login139.sh", "pilot", self.M, self.t_sha, dbg)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-2000:])
        first, arr = self.calls()
        self.assertIn("--array=0-2%64", arr)
        self.assertIn("--dependency=afterok:1001", arr)
        pilot = self.folder(r)
        r = self.bash("login139.sh", "main", self.M, self.t_sha, dbg, pilot.name)
        self.assertEqual(r.returncode, 2)                                      # the pilot has not run
        self.assertIn("STOP the pilot", r.stdout)
        for k in range(3):
            self.record(pilot, "pilot", k, "n", "2", deploy={"wrapper_head": "0" * 40})
        r = self.bash("login139.sh", "main", self.M, self.t_sha, dbg, pilot.name)
        self.assertEqual((r.returncode, "the pilot was at another commit" in r.stdout), (2, True), r.stdout[-800:])
        for k in range(3):
            self.record(pilot, "pilot", k, "n", "2", deploy={"wrapper_head": self.M})
        r = self.bash("login139.sh", "main", self.M, self.t_sha, dbg, pilot.name)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-2000:])
        self.assertIn("--array=0-264%64", self.calls()[-1])
        for a in self.calls():                                                 # a node to itself for every job, 45 minutes for the unfolds, 30 for the census
            self.assertEqual((a.count("--exclusive"), a[a.index("-N") + 1], a[a.index("-C") + 1], a[a.index("-q") + 1]), (1, "1", "gpu", "regular"))
            self.assertEqual(a[a.index("-t") + 1], "00:30:00" if a[a.index("-J") + 1].endswith("_first") else "00:45:00")
        self.assertEqual(self.calls("scontrol")[-1], ["release", "1003", "1004"])

    def test_repeats_and_redo(self):
        dbg = self.debugged()
        r = self.bash("login139.sh", "pilot", self.M, self.t_sha, dbg)          # its deploy and table serve as the main folder's
        main = self.ps / "ll5d139-main-20270101T000000Z"
        old = self.folder(r)
        old.rename(main)
        git(main / "deploy/wrapper", "worktree", "repair", str(main / f"deploy/producer-{PRODUCER}"))
        n0 = len(self.calls())
        for k in range(265):
            if k != 7:
                self.record(main, "main", k, f"nid{k:03d}", str(5000 + k))
        r = self.bash("login139.sh", "repeat", self.M, self.t_sha, main.name)
        self.assertEqual((r.returncode, len(self.calls())), (2, n0), r.stdout[-800:])      # task 7 has no record: not one job
        r = self.bash("login139.sh", "repeat", self.M, self.t_sha, main.name, "jobs=60")       # nor for a job whose own originals all passed
        self.assertNotIn(7, self.t["repeats"][60])
        self.assertEqual((r.returncode, len(self.calls())), (2, n0), r.stdout[-800:])
        self.record(main, "main", 7, "nid007", "5007", verdict="FAIL")
        r = self.bash("login139.sh", "redo", self.M, self.t_sha, main.name, "tasks=6,7")
        self.assertEqual((r.returncode, len(self.calls())), (2, n0))                       # task 6 passed, so nothing moves
        self.assertTrue((main / "main/task-7").exists())
        r = self.bash("login139.sh", "redo", self.M, self.t_sha, main.name, "tasks=7")
        self.assertEqual((r.returncode, len(self.calls()), "census job did not pass" in r.stdout), (2, n0, True), r.stdout[-800:])
        self.record(main, "first", 0, "n", "4999")
        r = self.bash("login139.sh", "redo", self.M, self.t_sha, main.name, "tasks=7")
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        self.assertIn("--array=7%64", self.calls()[-1])
        self.assertEqual([p.name[:11] for p in (main / "set-aside").iterdir()], ["main-task-7"])
        self.record(main, "main", 7, "nid700", "6000")
        r = self.bash("login139.sh", "repeat", self.M, self.t_sha, main.name)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        jobs = self.calls()[n0 + 1:]
        self.assertEqual({(a.count("--exclusive"), a[a.index("-N") + 1], a[a.index("-t") + 1]) for a in jobs}, {(1, "1", "00:45:00")})
        r = self.bash("login139.sh", "main", self.M, self.t_sha, dbg, old.name)                # production tasks ran once already
        self.assertEqual((r.returncode, "already ran production tasks" in r.stdout, len(self.calls())), (2, True, n0 + 69), r.stdout[-800:])
        r = self.bash("login139.sh", "repeat", self.M, self.t_sha, main.name, "jobs=2", T_EXC="1")   # Slurm shows three of the four nodes
        self.assertEqual((r.returncode, "excludes [" in r.stdout, self.calls("scancel")[-1]), (2, True, [str(1000 + n0 + 70)]), r.stdout[-800:])
        self.assertEqual(len(jobs), 68)
        for j, a in enumerate(jobs):
            want = sorted("nid700" if k == 7 else f"nid{k:03d}" for k in self.t["repeats"][j])
            self.assertIn("--exclude=" + ",".join(want), a)
            self.assertEqual(a[-3:-1], ["repeat", str(j)])
        self.record(main, "repeat", 3, "z", "7", verdict="FAIL", members={"x": {"equal_to_the_original": False}})
        self.record(main, "repeat", 4, "z", "7", verdict="FAIL", members={"x": {"verdict": "FAIL"}})
        n1 = len(self.calls())
        self.assertEqual(self.bash("login139.sh", "redo", self.M, self.t_sha, main.name, "jobs=3").returncode, 2)       # a real difference: a STOP
        self.assertEqual(self.bash("login139.sh", "redo", self.M, self.t_sha, main.name, f"tasks={self.t['repeats'][4][0]}").returncode, 2)
        self.assertEqual(len(self.calls()), n1)
        self.assertEqual(self.bash("login139.sh", "redo", self.M, self.t_sha, main.name, "jobs=4").returncode, 0)
        self.assertEqual((len(self.calls()), self.calls()[-1][-2]), (n1 + 1, "4"))

    def test_refusals_before_a_folder_is_made(self):
        dbg = self.debugged()
        before = sorted(self.ps.iterdir())
        for args in ((), ("debug", self.M), ("debug", "x", self.t_sha), ("step", self.M, "readout"), ("step", self.M, "gate-g18"), ("pilot", self.M, self.t_sha),
                     ("main", self.M, self.t_sha, dbg), ("repeat", self.M, self.t_sha, "../x"), ("redo", self.M, self.t_sha, "ll5d139-main-20270101T000000Z", "tasks=a")):
            with self.subTest(args=args):
                self.assertEqual(self.bash("login139.sh", *args).returncode, 2)
        for env in ({"T_SQ": "1 ll5d139_main RUNNING\n"}, {"T_SA": "1|cov2d_x|RUNNING\n"}, {"T_BAL": "10.5"}, {"T_INO": "9.17", "T_INOP": "91.7%"}, {"T_TIB": "18.40", "T_TIBP": "92.0%"},
                    {"T_INOQ": "9.90", "T_INOP": "91.9%"}, {"T_TIBQ": "19.00", "T_TIBP": "89.5%"}, {"T_INOP": "50.0%"}, {"SBATCH_QOS": "x"}, {"ENS_DRY_RUN": "1"}):
            with self.subTest(env=env):
                r = self.bash("login139.sh", "debug", self.M, self.t_sha, **env)
                self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual((sorted(self.ps.iterdir()), self.calls()), (before, []))

    def test_a_wrong_table_debug_run_or_job_submits_nothing_or_cancels(self):
        r = self.bash("login139.sh", "debug", self.M, "0" * 64)
        self.assertEqual((r.returncode, self.calls()), (2, []))
        self.assertIn("not the GO's", r.stdout)
        r = self.bash("login139.sh", "pilot", self.M, self.t_sha, self.debugged(deploy={"wrapper_head": "0" * 40}))
        self.assertEqual((r.returncode, self.calls()), (2, []))
        r = self.bash("login139.sh", "pilot", self.M, self.t_sha, self.debugged(), T_FAIL="ll5d139_pilot")
        self.assertEqual((r.returncode, self.calls("scancel")), (2, [["1001"], ["-u", "josephrb", "-n", "ll5d139_pilot"]]))
        self.assertNotIn("release", [c[0] for c in self.calls("scontrol")])

    def test_a_job_that_reads_back_wrong_or_is_not_reported_is_cancelled(self):
        for env, why, gone in (({"T_QOS": "regular"}, "is not in debug", ["1001"]), ({"T_QOS": "gpu_debug_1"}, "is not in debug", ["1002"]),
                               ({"T_LOST": "1"}, "sbatch ll5d139_debug", ["-u", "josephrb", "-n", "ll5d139_debug"])):
            with self.subTest(env=env):
                r = self.bash("login139.sh", "debug", self.M, self.t_sha, **env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls("scancel")[-1]), (2, True, gone), r.stdout[-800:])
        self.assertNotIn("release", [c[0] for c in self.calls("scontrol")])

    def test_the_fetch(self):
        pw = self.ps / "ll5d139-pilot-20270101T000000Z"
        go = lambda what: self.bash("fetch139.sh", what, pw.name)  # noqa: E731
        for k in range(3):
            self.record(pw, "pilot", k, "n", "2")
            (pw / f"pilot/task-{k}/m").mkdir()
            (pw / f"pilot/task-{k}/m/x.npz").write_bytes(b"PRODUCT")
        (pw / "logs").mkdir()
        (pw / "logs/a.out").write_text("a job log\n")
        (pw / "jobs.txt").write_text("1001 a\n1002 b\n")
        r = go("logs")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue("a job log" in r.stdout and "pilot/task-2/launch-run.json" in r.stdout and "PRODUCT" not in r.stdout)
        out = self.w / "t.tar"
        out.write_bytes(self.raw(pw.name))
        with tarfile.open(out) as t:
            self.assertEqual(sum(n.endswith("x.npz") for n in t.getnames()), 3)
        (pw / "pilot/task-1/link").symlink_to("/etc/hostname")
        self.assertEqual((go("products").returncode, go("products").stdout), (3, ""))
        (pw / "pilot/task-1/link").unlink()
        self.record(pw, "pilot", 1, "n", "2", verdict="FAIL", members={"ll5d_g18_toy_all_1": {"verdict": "FAIL", "why": "x"}, "ll5d_g18_toy_all_2": {"verdict": "PASS"}})
        (pw / "pilot/task-1/logs").mkdir()
        for m in (1, 2):
            (pw / f"pilot/task-1/logs/ll5d_g18_toy_all_{m}.err").write_text(f"error of {m}\n")
        self.assertEqual((go("products").returncode, go("products").stdout), (3, ""))
        r = go("logs")
        self.assertTrue("error of 1" in r.stdout and "error of 2" not in r.stdout, r.stdout[-1500:])
        for bad in ((), ("logs",), ("logs", "../x"), ("products", "ensemble-x"), ("rm", pw.name)):
            self.assertEqual(self.bash("fetch139.sh", *bad).returncode, 2)

    def raw(self, name) -> bytes:
        src = (PKG / "fetch139.sh").read_text().replace(f"P={P};", f"P={self.ps};").encode()
        return subprocess.run(["bash", "-s", "products", name], input=src, capture_output=True, check=True).stdout


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("ll5d139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("login139.sh", "fetch139.sh"):
            shutil.copy(PKG / f, self.pkg)
        base = dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                    SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP")
        for name, block in (("connect139.sh", base), ("connect_closed139.sh", {**base, "CLOSEDROOT": f"{self.d}/closed"})):
            src = (PKG / name).read_text()
            b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
            blk = src[b0:b1]
            for k, v in block.items():
                blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
                assert n == 1, k
            (self.pkg / name).write_text(src[:b0] + blk + src[b1:])
        self.shut_sha = tl.ec.sha256_file(self.pkg / "connect_closed139.sh")
        self.sha = tl.ec.sha256_file(self.pkg / "connect139.sh")
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def go(self, *args, launcher="connect139.sh", **env):
        return subprocess.run(["bash", str(self.pkg / launcher), *args], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                              env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        a = ("login", "debug", "1" * 40, "2" * 64)
        for rc, *args in ((3, "0" * 64, TOKEN, *a), (2, self.sha, "nope", *a), (3, self.sha, "ACK-COV2D-T2", *a), (0, self.sha, TOKEN, *a, "--check-only"),
                          (0, self.sha, TOKEN, "fetch", "logs", "x", "--check-only"), (2, self.sha, TOKEN, "login"), (2, self.sha, TOKEN, "submit", "x", "y"),
                          (2, self.sha, TOKEN, "fetch", "logs", "x;y"), (2, self.sha, TOKEN, "login", "a", "$(b)"), (2, self.sha, TOKEN, "fetch", "logs", "x y")):
            with self.subTest(args=args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, *a, T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").touch()
        r = self.go(self.sha, TOKEN, *a)
        self.assertEqual((r.returncode, "no new NERSC step" in r.stdout), (3, True))
        (self.d / "NERSC-STOP").unlink()
        (self.pkg / "login139.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, *a).returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for args, f in ((("login", "step", "1" * 40, "calib"), "login139.sh"), (("fetch", "logs", "x"), "fetch139.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *args, T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith("bash -s " + " ".join(args[1:]))), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f).read_bytes())

    def test_a_gates_products_go_into_the_closed_folder_only(self):
        go = lambda *x, **env: self.go(self.shut_sha, TOKEN, *x, launcher="connect_closed139.sh", **env)  # noqa: E731
        gate, shut = ("fetch", "products", "ll5d139-gate-g18-20261223T160519Z"), self.d / "closed"
        for make in (lambda: None, lambda: shut.mkdir(mode=0o750), lambda: (shut.rmdir(), shut.symlink_to(self.d / "priv"))):
            make()
            for more in ((), ("--check-only",)):
                r = go(*gate, *more)
                self.assertEqual((r.returncode, "the closed folder" in r.stdout), (3, True), r.stdout + r.stderr)
        shut.unlink()
        shut.mkdir(mode=0o700)
        for bad in (("fetch", "logs", gate[2]), ("fetch", "products", "ll5d139-pilot-20261227T010203Z"), ("fetch", "products", gate[2] + "x"), ("fetch", "products", "ll5d139-gate-g18"),
                    ("fetch", "products"), (*gate, "x"), (*gate, "--check-only", "x"), ("login", "debug", "1" * 40, "2" * 64), ("stage",), ("fetch", "products", gate[2] + "\nx")):
            with self.subTest(bad=bad):
                r = go(*bad)
                self.assertEqual((r.returncode, "usage" in r.stdout), (2, True), r.stdout + r.stderr)
        self.assertEqual(go(*gate, "--check-only").returncode, 0)
        self.assertEqual(go(*gate, T_CERT="1000").returncode, 4)
        self.assertEqual(self.go(self.sha, TOKEN, *gate, launcher="connect_closed139.sh").returncode, 3, "at another launcher's sha256")
        (self.d / "NERSC-STOP").touch()
        self.assertEqual(go(*gate).returncode, 3)
        (self.d / "NERSC-STOP").unlink()
        self.assertFalse((self.d / "ssh.log").exists() or (self.d / "out").exists() or list(shut.iterdir()), "it connected, or wrote something")
        for rc in ("0", "3"):
            r = go(*gate, T_RC=rc)
            self.assertEqual(r.returncode, int(rc), r.stdout + r.stderr)
            time.sleep(1.1)
        self.assertTrue(all(x.endswith("bash -s products " + gate[2]) for x in (self.d / "ssh.log").read_text().splitlines()))
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "fetch139.sh").read_bytes())
        got, log = ({p.name: p for p in x.iterdir()} for x in (shut, self.d / "out"))
        self.assertEqual((len(got), set(got)), (2, set(log)))
        for k, p in got.items():
            self.assertEqual(([x.name for x in p.iterdir()], (p / "s.out").read_text(), p.stat().st_mode & 0o777), (["s.out"], "remote\n", 0o700))
            self.assertEqual({x.name for x in log[k].iterdir()}, {"s.err", "s-rc.txt", "script-sha256.txt", "launcher-sha256.txt", "remote-commands.txt", "window.txt", "utc.txt"})


class Committed(unittest.TestCase):
    def test_the_reserved_files_cover_the_drivers_caps(self):
        import drive139 as d
        src = (PKG / "login139.sh").read_text()
        need = lambda mode: int(re.search(rf"^  {mode}\).*NEED_I=([0-9]+)", src, re.M).group(1))  # noqa: E731
        deploy, default, one = (int(re.search(p, src).group(1)) for p in (r"\nDEPLOY_CAP=([0-9]+)", r"NEED_B=5368709120; NEED_I=([0-9]+)", r"NEED_I=\$\(\(([0-9]+) \*"))
        job = d.FILES_BASE + d.FILES_PER_MEMBER * 4 + 1 + 2                                     # its cap, its own folder, Slurm's log and the environment's
        first = d.FILES_OTHER + 1 + 2
        call = 3                                                                               # the pass's folder (main/, repeat/, set-aside/), the job script, jobs.txt or this call's log
        self.assertGreaterEqual(need("main"), deploy + 265 * job + first + call)
        self.assertGreaterEqual(need("repeat"), 68 * job + call)
        self.assertGreaterEqual(default, deploy + 3 * job + first + call)                      # the pilot; debug and the steps write less
        self.assertGreaterEqual(one, job + 2 * call)

    def test_the_launcher_is_the_generators(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_launch139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_sparse_list_has_the_worlds_files(self):
        w = json.loads((REPO / C / "world139.json").read_text())
        rows = [x for x in (PKG / "sparse139.txt").read_text().splitlines() if x and not x.startswith("#")]
        for x in rows:
            self.assertTrue((REPO / x).is_file(), x)
        for k in ("pins", "manifest", "inputs"):
            self.assertTrue(w[k]["path"] is None or w[k]["path"] in rows, k)

    def test_nothing_is_deleted(self):
        for f in ("login139.sh", "job139.sh", "fetch139.sh"):
            self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|unlink)\b", (PKG / f).read_text()), f)


if __name__ == "__main__":
    unittest.main()
