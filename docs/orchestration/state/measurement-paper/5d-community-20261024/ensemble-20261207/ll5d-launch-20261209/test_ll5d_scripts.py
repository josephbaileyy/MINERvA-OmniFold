"""Tests of the ll5d_b launch package's shell side (local; no NERSC): the job script, the login, the launcher, the
fetch, the reference fetcher and the pins. Run: python3 -B test_ll5d_scripts.py [-v]

Each director's rule of 2026-12-09 is a test that fails if the rule is skipped:
- the job script refuses ENS_DRY_RUN in its environment on EVERY pass, debug included, before anything runs, and again
  after the environment's setup script; the login refuses it too (sbatch exports the submitter's environment);
- the smoke is the SAME job script bytes, under QOS debug, TL at most 30 min, pass debug, in a fresh ensemble-debug-*
  PW holding ENS-DEBUG-PW.json; the submit passes the smoke's receipt as --debug-receipt, never through the plan;
- squeue --start runs right after sbatch, into the OUT, and its failure is reported, not a STOP;
- the class table is regenerated at the login and refused unless it is tables/SHA256SUMS.
"""
import hashlib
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

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(HERE))
import fill_ll5d_pins as fill  # noqa: E402
import ll5d_refs  # noqa: E402

PKG = HERE.relative_to(REPO).as_posix()
M = "c" * 40
COMMIT = "bd11b5940010bf7bc1c9d5e40b4b389e8db229df"
PRODUCER = "a08982dab5109e8f8037c9dd3319235bf46a6f1c"
TS_RE = r"[0-9]{8}T[0-9]{6}Z"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fake_bin(d: Path, name: str, body: str) -> None:
    (d / "bin").mkdir(exist_ok=True)
    p = d / "bin" / name
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


# --------------------------------------------------------------------------------------------------- the pins

class Pins(unittest.TestCase):
    def test_fill_check_is_clean(self):
        r = subprocess.run([sys.executable, "-B", str(HERE / "fill_ll5d_pins.py"), "--check"], capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_bound_block_is_the_files_and_covers_the_job(self):
        text = (HERE / "ll5d_login.sh").read_text()
        rows = dict(reversed(l.split("  ", 1)) for l in
                    text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines())
        for rel in (f"{PKG}/sbatch_ll5d.sh", f"{PKG}/run_ll5d_launch.py", f"{PKG}/ll5d_step.py", f"{PKG}/plan.json",
                    f"{PKG}/tables/SHA256SUMS", f"{PKG}/ll5d_refs.py", "nd-unfolding/ensemble/ens_ll5d_b.py",
                    "nd-unfolding/ensemble/ens_capture.py", "setup_salloc_env.sh"):
            self.assertIn(rel, rows)
        for rel, digest in rows.items():
            self.assertEqual(sha((REPO / rel).read_bytes()), digest, rel)

    def test_the_launcher_pins_the_login_and_the_fetch(self):
        c = (HERE / "connect_ll5d.sh").read_text()
        self.assertIn(f"SL_SHA={sha((HERE / 'll5d_login.sh').read_bytes())}\n", c)
        self.assertIn(f"SF_SHA={sha((HERE / 'll5d_fetch.sh').read_bytes())}\n", c)

    def test_the_login_names_the_readme_commits(self):
        text, readme = (HERE / "ll5d_login.sh").read_text(), (HERE / "README.md").read_text()
        self.assertIn(f"\nCOMMIT={COMMIT} ", text)
        self.assertIn(f"\nPRODUCER={PRODUCER} ", text)
        self.assertIn(f"--commit {COMMIT}", readme)
        self.assertIn(f"--producer {PRODUCER}", readme)

    def test_the_launcher_differs_from_the_repilot_launcher_only_where_named(self):
        """Every gate, the snapshot and the ssh step are the re-pilot launcher's lines, unchanged."""
        a = (HERE.parent / "repilot-lr-20261209/connect_repilot.sh").read_text().splitlines()
        b = (HERE / "connect_ll5d.sh").read_text().splitlines()
        tail_a, tail_b = a[a.index("set -u"):], b[b.index("set -u"):]
        import difflib
        changed = [l[1:] for l in difflib.unified_diff(tail_a, tail_b, lineterm="", n=0)
                   if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        allowed = re.compile(r"^(OUTROOT=|SL=|SF=|SL_SHA=|SF_SHA=|PS=|case \"\$MODE\" in|  debug\)|  submit\)|  fetch\)|"
                             r"  \*\)|esac|\s+M=|\s+PWN=|\s+FLAG=|\s+\[\[ \"\$(M|SET|REC|PWN)\"|\s+\|\| \{ echo \"REFUSED: the receipt|"
                             r"\s+RCMD=|\s+\[ \"\$#\"|if \[ \"\$MODE\" (!=|=) |  ROOT=|\s+on && |"
                             r"  \[ -n \"\$rows\" \]|  echo \"blinding: )")
        bad = [l for l in changed if not allowed.match(l)]
        self.assertEqual(bad, [])


# ------------------------------------------------------------------------------------------------ the job script

class JobScript(unittest.TestCase):
    """sbatch_ll5d.sh with a fake deploy, git, scontrol and analysis python."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="ll5d-job-")).resolve()
        self.log = self.d / "calls.log"
        self.prod_pw = self.make_pw("ensemble-ll5d-rerun-20261209T120000Z")
        self.dbg_pw = self.make_pw("ensemble-debug-ll5d-rerun-20261209T120000Z", marker=True)
        fake_bin(self.d, "git", f'''echo "git $*" >> {self.log}
case "$3" in rev-parse) if [[ $2 == */wrapper ]]; then echo {M}; else basename "$2" | sed s/producer-//; fi ;; status) ;; esac''')
        fake_bin(self.d, "scontrol", f'echo "scontrol $*" >> {self.log}; [ "$1" = show ] && echo "JobId=$3 ExcNodeList=nid1"; exit 0')
        fake_bin(self.d, "hostname", "echo nid1")
        fake_bin(self.d, "python3", f'''if [ "$1" = -V ]; then echo "Python ${{T_PYV:-3.11.7}}"; exit 0; fi
echo "driver $*" >> {self.log}; echo "dry=${{ENS_DRY_RUN-unset}}" >> {self.log}; exit ${{T_DRV:-0}}''')

    def make_pw(self, name, marker=False):
        pw = self.d / name
        w = pw / "deploy" / "wrapper"
        (pw / "deploy" / f"producer-{PRODUCER}").mkdir(parents=True)
        w.mkdir(parents=True)
        (pw / "logs").mkdir()
        (w / "setup_salloc_env.sh").write_text('[ -n "${T_SETUP_DRY:-}" ] && export ENS_DRY_RUN=1\n:\n')
        (pw / "bound.sha256").write_text(f"{sha((w / 'setup_salloc_env.sh').read_bytes())}  setup_salloc_env.sh\n")
        (pw / "repeat.jobid").write_text("777\n")
        if marker:
            (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        return pw

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, pw, *args, **env):
        e = {k: v for k, v in os.environ.items() if k != "ENS_DRY_RUN"}
        e.update(PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", SLURMD_NODENAME="nid1", SLURM_JOB_ID="55", **env)
        return subprocess.run(["bash", str(HERE / "sbatch_ll5d.sh"), str(pw), *args], capture_output=True, text=True,
                              env=e, timeout=60)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def prod_args(self, which):
        return (M, "rerun", which, "T:" + "1" * 64, "P:" + "2" * 64, "R:" + "3" * 64)

    def test_refuses_ENS_DRY_RUN_on_every_pass_before_anything_runs(self):
        for v in ("1", "", "0"):
            for pw, args in ((self.dbg_pw, (M, "rerun", "debug", "T:" + "1" * 64)),
                             *((self.prod_pw, self.prod_args(p)) for p in ("first", "main", "repeat"))):
                with self.subTest(v=v, which=args[2]):
                    r = self.go(pw, *args, ENS_DRY_RUN=v)
                    self.assertEqual(r.returncode, 2)
                    self.assertIn("STOP ENS_DRY_RUN is set in the job's environment", r.stdout)
                    self.assertEqual(self.calls(), "")             # no git, no scontrol, no driver

    def test_refuses_ENS_DRY_RUN_set_by_the_setup_script(self):
        r = self.go(self.dbg_pw, M, "rerun", "debug", "T:" + "1" * 64, T_SETUP_DRY="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP ENS_DRY_RUN is set after the environment's setup script", r.stdout)
        self.assertNotIn("driver", self.calls())

    def test_the_debug_pass_runs_the_driver_without_plan_or_receipt(self):
        r = self.go(self.dbg_pw, M, "rerun", "debug", "T:" + "1" * 64)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        drv = [l for l in self.calls().splitlines() if l.startswith("driver")]
        self.assertEqual(len(drv), 1)
        want = (f"driver -I -B {self.dbg_pw}/deploy/wrapper/{PKG}/run_ll5d_launch.py --pass debug --set rerun "
                f"--pw {self.dbg_pw} --wrapper {self.dbg_pw}/deploy/wrapper --producer "
                f"{self.dbg_pw}/deploy/producer-{PRODUCER} --refs {self.dbg_pw}/refs --table T:{'1' * 64}")
        self.assertEqual(drv[0], want)
        self.assertIn("dry=unset", self.calls())                    # the script never sets it: the driver does

    def test_a_production_pass_passes_plan_and_receipt(self):
        r = self.go(self.prod_pw, *self.prod_args("first"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        drv = [l for l in self.calls().splitlines() if l.startswith("driver")][0]
        self.assertTrue(drv.endswith(f"--table T:{'1' * 64} --plan P:{'2' * 64} --debug-receipt R:{'3' * 64}"), drv)

    def test_the_main_pass_excludes_its_node_from_the_same_repeat_element(self):
        r = self.go(self.prod_pw, *self.prod_args("main"), SLURM_ARRAY_TASK_ID="4")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("scontrol update JobId=777_4 ExcNodeList=nid1", self.calls())
        self.assertNotIn("--task", self.calls())                   # the driver reads SLURM_ARRAY_TASK_ID itself
        r = self.go(self.prod_pw, *self.prod_args("main"))          # not an array element
        self.assertEqual(r.returncode, 2)
        (self.prod_pw / "repeat.jobid").unlink()
        r = self.go(self.prod_pw, *self.prod_args("main"), SLURM_ARRAY_TASK_ID="4")
        self.assertIn("STOP no repeat array id", r.stdout)

    def test_refusals(self):
        cases = {
            "M": (self.prod_pw, ("abc", "rerun", "first", "T:x", "P:x", "R:x")),
            "set": (self.prod_pw, (M, "other", "first", "T:x", "P:x", "R:x")),
            "pass": (self.prod_pw, (M, "rerun", "preflight", "T:x", "P:x", "R:x")),
            "debug with a plan": (self.dbg_pw, (M, "rerun", "debug", "T:x", "P:x")),
            "production without the receipt": (self.prod_pw, (M, "rerun", "first", "T:x", "P:x")),
            "debug in a production PW": (self.prod_pw, (M, "rerun", "debug", "T:x")),
            "production in a debug PW": (self.dbg_pw, self.prod_args("first")),
        }
        for what, (pw, args) in cases.items():
            with self.subTest(what=what):
                r = self.go(pw, *args)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertNotIn("driver", self.calls())
        (self.dbg_pw / "ENS-DEBUG-PW.json").unlink()                # the name alone is not a debug PW
        self.assertIn("runs only in an ensemble-debug-*", self.go(self.dbg_pw, M, "rerun", "debug", "T:x").stdout)
        marked = self.make_pw("ensemble-ll5d-new-20261209T120001Z", marker=True)   # nor is a marker in a prod name
        self.assertIn("is a debug PW", self.go(marked, *self.prod_args("first")).stdout)

    def test_the_deploy_gates(self):
        (self.prod_pw / "deploy/wrapper/setup_salloc_env.sh").write_text("changed\n")
        self.assertIn("STOP bound blobs differ", self.go(self.prod_pw, *self.prod_args("first")).stdout)
        (self.dbg_pw / f"deploy/producer-{'e' * 40}").mkdir()
        self.assertIn("not exactly one producer worktree", self.go(self.dbg_pw, M, "rerun", "debug", "T:x").stdout)
        r = self.go(self.make_pw("ensemble-ll5d-new-20261209T120002Z"), M, "new", "first", "T:x", "P:x", "R:x",
                    T_PYV="3.9.1")
        self.assertIn("environment did not activate", r.stdout)
        self.assertNotIn("driver", self.calls())


# ----------------------------------------------------------------------------------------------------- the login

class Login(unittest.TestCase):
    """ll5d_login.sh with fake git, Slurm, iris, lfs, hsi-free fetcher and table generator."""

    @classmethod
    def setUpClass(cls):
        cls.tables = Path(tempfile.mkdtemp(prefix="ll5d-tables-"))
        r = subprocess.run([sys.executable, "-I", str(HERE / "make_launch_tables.py"), "--repo", str(REPO), "--commit",
                            COMMIT, "--producer", PRODUCER, "--out", str(cls.tables / "t")], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tables)

    PF = {"preflight": "PASS", "n_tasks": 42, "reserved_node_h": 90.5, "time_limit": "01:00:00",
          "first_time_limit": "00:20:00", "array_max_concurrent": 8, "scratch_need_kib": 1000}

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="ll5d-login-")).resolve()
        src = (HERE / "ll5d_login.sh").read_text()
        for old, new in (("P=/pscratch/sd/j/josephrb\n", f"P={self.d}/ps\n"),
                         ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={self.d}/bin/fakepy")):
            self.assertEqual(src.count(old), 1)
            src = src.replace(old, new)
        self.script = self.d / "login.sh"
        self.script.write_text(src)
        (self.d / "ps").mkdir()
        log = self.log = self.d / "calls.log"
        fake_bin(self.d, "git", f'''echo "git $*" >> {log}
if [ "$1" = clone ]; then mkdir -p "$4"; (cd {REPO} && tar cf - $(sed -n "s/^[0-9a-f]\\{{64\\}}  //p" "{self.script}")) | (cd "$4" && tar xf -); exit 0; fi
dir=$2; shift 2
case "$1" in
  checkout) echo "$4" > "$dir/.head" ;;
  rev-parse) if [ -f "$dir/.head" ]; then cat "$dir/.head"; else basename "$dir" | sed s/producer-//; fi ;;
  status) ;;
  worktree) mkdir -p "$5" ;;
esac''')
        fake_bin(self.d, "squeue", f'''echo "squeue $*" >> {log}
case "$*" in *--start*) echo "1 PENDING Priority 2026-12-10T00:00:00"; exit ${{T_SQS_RC:-0}} ;; esac
[ -n "${{T_QUEUED:-}}" ] && echo "1 $T_QUEUED R 1:00 1"; exit ${{T_SQ_RC:-0}}''')
        fake_bin(self.d, "sacct", f'echo "sacct $*" >> {log}; [ -n "${{T_COV:-}}" ] && echo "9|cov2d_x|RUNNING"; exit 0')
        fake_bin(self.d, "iris", 'echo "m3246_g x y ${T_USED:-100} ${T_ALLOC:-1000}"')
        fake_bin(self.d, "lfs", 'echo "/pscratch ${T_KB:-1000} ${T_QUOTA:-21474836480} 32212254720 - 1 0 0 -"')
        fake_bin(self.d, "sbatch", f'''echo "sbatch $*" >> {log}
case "$*" in *_first*) echo 101;; *_main*) echo 102;; *_repeat*) [ -n "${{T_REPFAIL:-}}" ] && exit 1; echo 103;; *dbg_*) echo 201;; esac''')
        fake_bin(self.d, "scontrol", f'''echo "scontrol $*" >> {log}
[ "$1" = show ] && echo "JobId=$3 TimeLimit=${{T_TL:-$(cat {self.d}/tl.$3 2>/dev/null)}} JobState=PENDING"; exit 0''')
        fake_bin(self.d, "scancel", f'echo "scancel $*" >> {log}')
        fake_bin(self.d, "hostname", "echo login01")
        fake_bin(self.d, "fakepy", f'''case "$*" in
  *make_launch_tables.py*) echo "tables $*" >> {log}; out=${{@: -1}}; mkdir -p "$out"; cp {self.tables}/t/* "$out"/
                           [ -n "${{T_TABLE_DRIFT:-}}" ] && echo " " >> "$out/ll5d-launch.json"; exit ${{T_GEN:-0}} ;;
  *run_ll5d_launch.py*) echo "preflight $*" >> {log}; printf '%s\\n' "gates: ok" "$T_PF"; exit ${{T_PREFLIGHT:-0}} ;;
  *ll5d_refs.py*) echo "refs $*" >> {log}; exit ${{T_REFS:-0}} ;;
esac
exec {sys.executable} "$@"''')
        for j, tl in (("101", "00:20:00"), ("102", "01:00:00"), ("103", "01:00:00"), ("201", "00:30:00")):
            (self.d / f"tl.{j}").write_text(tl)

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = {k: v for k, v in os.environ.items() if k != "ENS_DRY_RUN"}
        e.update(PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", T_PF=json.dumps(self.PF))
        e.update(env)
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=e, timeout=120)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def clear(self):
        """Remove every PW and the call log: a PW is named by the UTC second, so two runs in one second collide
        (a correct STOP, but not the one a test means)."""
        for p in (self.d / "ps").iterdir():
            shutil.rmtree(p)
        if self.log.exists():
            self.log.unlink()

    def pws(self, prefix):
        return sorted(p for p in (self.d / "ps").iterdir() if re.fullmatch(rf"{prefix}{TS_RE}", p.name))

    def receipt(self, which="rerun"):
        return f"{self.d}/ps/ensemble-debug-ll5d-{which}-20261209T120000Z/debug/debug-run.json:{'4' * 64}"

    def test_debug_submits_one_job_under_the_debug_qos(self):
        r = self.go(M, "debug", "rerun")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [pw] = self.pws("ensemble-debug-ll5d-rerun-")
        self.assertEqual(json.loads((pw / "ENS-DEBUG-PW.json").read_text())["schema"], "ensemble-debug-pw/1")
        sb = [l for l in self.calls().splitlines() if l.startswith("sbatch")]
        self.assertEqual(len(sb), 1)
        self.assertIn("-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -q debug -t 00:30:00 "
                      "-J ensll5ddbg_rerun", sb[0])
        tsha = sha((self.tables / "t/ll5d-launch.json").read_bytes())
        self.assertTrue(sb[0].endswith(f"{pw}/job/sbatch_ll5d.sh {pw} {M} rerun debug {pw}/tables/ll5d-launch.json:{tsha}"),
                        sb[0])
        self.assertEqual((pw / "job/sbatch_ll5d.sh").read_bytes(), (HERE / "sbatch_ll5d.sh").read_bytes())
        calls = self.calls()
        self.assertNotIn("preflight", calls)                     # the plan binds the receipt's sha: no plan pass here
        self.assertLess(calls.index("tables"), calls.index("refs"))
        self.assertLess(calls.index("refs"), calls.index("sbatch"))
        self.assertIn("--set rerun --dest", calls)
        self.assertIn("squeue -j 201 --start -o %i %T %r %S", calls)
        self.assertIn(f"SUBMITTED debug=201 PW={pw} receipt={pw}/debug/debug-run.json", r.stdout)
        self.assertEqual((pw / "debug.jobid").read_text(), "201\n")

    def test_submit_runs_the_preflight_then_first_main_and_repeat(self):
        rec = self.receipt()
        r = self.go(M, "submit", "rerun", rec)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [pw] = self.pws("ensemble-ll5d-rerun-")
        self.assertFalse((pw / "ENS-DEBUG-PW.json").exists())
        calls = self.calls()
        pf = [l for l in calls.splitlines() if l.startswith("preflight")][0]
        psha = sha((HERE / "plan.json").read_bytes())
        self.assertIn(f"--plan {pw}/deploy/wrapper/{PKG}/plan.json:{psha} --debug-receipt {rec}", pf)
        sb = [l for l in calls.splitlines() if l.startswith("sbatch")]
        self.assertEqual(len(sb), 3)
        self.assertIn("--hold", sb[0])
        self.assertIn("-q regular -t 00:20:00 -J ensll5d_rerun_first", sb[0])
        self.assertIn("-q regular -t 01:00:00 --array=0-41%8 --dependency=afterok:101 --kill-on-invalid-dep=yes "
                      "-J ensll5d_rerun_main", sb[1])
        self.assertIn("--array=0-41%8 --dependency=aftercorr:102 --kill-on-invalid-dep=yes -J ensll5d_rerun_repeat", sb[2])
        for s, which in zip(sb, ("first", "main", "repeat")):
            self.assertIn(f" rerun {which} {pw}/tables/ll5d-launch.json:", s)
            self.assertTrue(s.endswith(f"plan.json:{psha} {rec}"), s)
        self.assertIn("scontrol release 101", calls)
        self.assertLess(calls.index("preflight"), calls.index("refs"))
        self.assertLess(calls.index("scontrol release 101"), calls.index("--start"))
        self.assertIn("squeue -j 101,102,103 --start", calls)
        for k, v in (("first", "101"), ("main", "102"), ("repeat", "103")):
            self.assertEqual((pw / f"{k}.jobid").read_text(), v + "\n")
        self.assertIn("balance_node_h=900.0 this=90.5", r.stdout)

    def test_a_failed_start_estimate_is_reported_not_a_stop(self):
        r = self.go(M, "debug", "new", T_SQS_RC="1")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("squeue-start rc=1", r.stdout)
        self.assertIn("SUBMITTED debug=201", r.stdout)

    def test_gates_before_sbatch(self):
        rec = self.receipt()
        cases = {
            "M": ('STOP M is not 40 hex', (("abc", "debug", "rerun")), {}),
            "mode": ('STOP mode must be debug or submit', (M, "fetch", "rerun"), {}),
            "set": ('STOP set must be rerun or new', (M, "debug", "both"), {}),
            "debug with a receipt": ('STOP usage: <M> debug <set>', (M, "debug", "rerun", rec), {}),
            "submit without one": ('STOP usage: <M> submit', (M, "submit", "rerun"), {}),
            "a receipt of the other set": ('STOP the receipt is not', (M, "submit", "new", rec), {}),
            "a receipt outside a debug PW": ('STOP the receipt is not', (M, "submit", "rerun", rec.replace("ensemble-debug-ll5d", "ensemble-ll5d")), {}),
            "a receipt not debug-run.json": ('STOP the receipt is not', (M, "submit", "rerun", rec.replace("debug-run.json", "x.json")), {}),
            "ENS_DRY_RUN in the login": ('STOP ENS_DRY_RUN is set in the login environment', (M, "debug", "rerun"), {"ENS_DRY_RUN": "1"}),
            "a queued ensll5d job": ('job is queued or running', (M, "debug", "rerun"), {"T_QUEUED": "ensll5d_new_main"}),
            "a queued smoke": ('job is queued or running', (M, "submit", "rerun", rec), {"T_QUEUED": "ensll5ddbg_rerun"}),
            "squeue failed": ('STOP squeue failed', (M, "debug", "rerun"), {"T_SQ_RC": "1"}),
            "an unended cov2d job": ('a cov2d job is unended', (M, "debug", "rerun"), {"T_COV": "1"}),
            "the generator failed": ("the class table's regeneration", (M, "debug", "rerun"), {"T_GEN": "1"}),
            "other table bytes": ('the regenerated tables are not tables/SHA256SUMS', (M, "debug", "rerun"), {"T_TABLE_DRIFT": "1"}),
            "the preflight": ('STOP the preflight', (M, "submit", "rerun", rec), {"T_PREFLIGHT": "2"}),
            "no preflight line": ("could not read the preflight's plan values", (M, "submit", "rerun", rec), {"T_PF": "{}"}),
            "a malformed plan value": ("could not read the preflight's plan values", (M, "submit", "rerun", rec),
                                       {"T_PF": json.dumps({**self.PF, "array_max_concurrent": "8; rm -rf /"})}),
            "zero tasks": ("could not read the preflight's plan values", (M, "submit", "rerun", rec), {"T_PF": json.dumps({**self.PF, "n_tasks": 0})}),
            "a fractional concurrency": ("could not read the preflight's plan values", (M, "submit", "rerun", rec),
                                         {"T_PF": json.dumps({**self.PF, "array_max_concurrent": 2.5})}),
            "iris": ('above half the balance', (M, "debug", "rerun"), {"T_USED": "999.9"}),
            "the reservation above half": ('above half the balance', (M, "submit", "rerun", rec), {"T_ALLOC": "280"}),
            "lfs": ('pscratch headroom', (M, "debug", "rerun"), {"T_KB": "21474836000"}),
            "the plan's scratch need": ('pscratch headroom', (M, "submit", "rerun", rec),
                                        {"T_PF": json.dumps({**self.PF, "scratch_need_kib": 21474836480})}),
            "the references": ('the tape references', (M, "debug", "rerun"), {"T_REFS": "2"}),
        }
        self.assertEqual(len(cases), 25)                         # every case names the STOP it must hit
        for what, (why, args, env) in cases.items():
            with self.subTest(what=what):
                self.clear()                                       # no earlier case's PW can collide by name
                r = self.go(*args, **env)
                self.assertEqual(r.returncode, 2, what + r.stdout)
                self.assertIn(why, r.stdout)
                self.assertNotIn("sbatch", self.calls())

    def test_the_login_refuses_before_squeue_when_the_switch_is_set(self):
        r = self.go(M, "debug", "rerun", ENS_DRY_RUN="")
        self.assertIn("STOP ENS_DRY_RUN is set in the login environment", r.stdout)
        self.assertEqual(self.calls(), "")

    def test_a_late_failure_cancels_every_job(self):
        r = self.go(M, "submit", "rerun", self.receipt(), T_REPFAIL="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP sbatch repeat", r.stdout)
        self.assertIn("scancel 101 102", self.calls())
        self.assertNotIn("scontrol release", self.calls())
        self.clear()
        (self.d / "tl.102").write_text("02:00:00")                 # a main array that is not the plan's limit
        r = self.go(M, "submit", "rerun", self.receipt())
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP job 102's time limit", r.stdout)
        self.assertIn("scancel 101 102 103", self.calls())
        self.assertNotIn("scontrol release", self.calls())
        self.clear()
        r = self.go(M, "debug", "rerun", T_TL="01:00:00")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP job 201's time limit", r.stdout)
        self.assertIn("scancel 201", self.calls())

    def test_the_debug_time_limit_cannot_exceed_30_min(self):
        src = self.script.read_text()
        self.script.write_text(src.replace("DEBUG_TL=00:30:00;", "DEBUG_TL=00:30:01;", 1))
        r = self.go(M, "debug", "rerun")
        self.assertEqual(r.returncode, 2)
        self.assertIn("above 30 min", r.stdout)
        self.assertNotIn("sbatch", self.calls())

    def test_a_changed_bound_blob_refuses_before_sbatch(self):
        src = (self.d / "bin/git").read_text().replace(
            "exit 0; fi", f'echo "# changed" >> "$4/{PKG}/sbatch_ll5d.sh"; exit 0; fi', 1)
        (self.d / "bin/git").write_text(src)
        r = self.go(M, "debug", "rerun")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("bound blobs differ", r.stdout)
        self.assertNotIn("sbatch", self.calls())

    def test_each_run_gets_a_fresh_pw(self):
        self.assertEqual(self.go(M, "debug", "rerun").returncode, 0)
        time.sleep(1.1)
        self.assertEqual(self.go(M, "debug", "rerun").returncode, 0)
        self.assertEqual(len(self.pws("ensemble-debug-ll5d-rerun-")), 2)


# -------------------------------------------------------------------------------------------------- the launcher

class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="ll5d-conn-")).resolve()
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("ll5d_login.sh", "ll5d_fetch.sh"):
            shutil.copy(HERE / f, self.pkg / f)
        src = (HERE / "connect_ll5d.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / "connect_ll5d.sh").write_text(src[:b0] + blk + src[b1:])
        (self.d / "priv").mkdir(mode=0o700)
        text = (HERE / "ll5d_login.sh").read_text()
        self.rows = [l.split("  ", 1)[1] for l in
                     text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()]
        for rel in self.rows:
            if rel.startswith(PKG + "/"):
                (self.d / "repo" / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / rel, self.d / "repo" / rel)
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; exit ${{T_RC:-0}}')
        self.sha = sha((self.pkg / "connect_ll5d.sh").read_bytes())
        self.rec = f"/pscratch/sd/j/josephrb/ensemble-debug-ll5d-rerun-20261209T120000Z/debug/debug-run.json:{'4' * 64}"

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"], **env)
        return subprocess.run(["bash", str(self.pkg / "connect_ll5d.sh"), *args], capture_output=True, text=True,
                              env=e, timeout=60)

    def test_gates(self):
        t = "ACK-COV2D-T1"
        self.assertEqual(self.go("0" * 64, t, "debug", M, "rerun").returncode, 3)
        self.assertEqual(self.go(self.sha, "nope", "debug", M, "rerun").returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T2", "debug", M, "rerun").returncode, 3)
        for bad in (("debug", "abc", "rerun"), ("debug", M, "both"), ("debug", M), ("submit", M, "rerun"),
                    ("submit", M, "new", self.rec), ("submit", M, "rerun", self.rec.replace("-debug", "")),
                    ("submit", M, "rerun", self.rec + "; rm -rf ~"), ("fetch", "ensemble-ll5d-rerun-x"),
                    ("fetch", "../etc"), ("other",)):
            with self.subTest(args=bad):
                self.assertEqual(self.go(self.sha, t, *bad).returncode, 2)
        self.assertEqual(self.go(self.sha, t, "debug", M, "rerun", T_CERT="1000").returncode, 4)
        r = self.go(self.sha, t, "debug", M, "rerun", "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, t, "submit", M, "rerun", self.rec, "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "fetch", "ensemble-ll5d-new-20261209T120000Z", "--check-only").returncode, 0)
        self.assertFalse((self.d / "ssh.log").exists())
        with open(self.pkg / "ll5d_login.sh", "a") as fh:
            fh.write("\n")
        self.assertEqual(self.go(self.sha, t, "debug", M, "rerun", "--check-only").returncode, 3)

    def test_blinding(self):
        t = "ACK-COV2D-T1"
        r = self.go(self.sha, t, "debug", M, "rerun", "--check-only")
        n = int(re.search(r"blinding: (\d+) bound package files", r.stdout).group(1))
        self.assertEqual(n, len([x for x in self.rows if x.startswith(PKG + "/")]))
        f = self.d / "repo" / PKG / "plan.json"
        f.write_bytes(f.read_bytes() + b"\n")
        r = self.go(self.sha, t, "debug", M, "rerun", "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        self.assertIn("not the bound", r.stdout)

    def test_sends_the_pinned_scripts_with_the_pinned_commands(self):
        t = "ACK-COV2D-T1"
        for args, tail, script in (
                (("debug", M, "new"), f"exec timeout -k 10 3000 nice -n 19 bash -s {M} debug new", "ll5d_login.sh"),
                (("submit", M, "rerun", self.rec), f"exec timeout -k 10 3000 nice -n 19 bash -s {M} submit rerun {self.rec}",
                 "ll5d_login.sh"),
                (("fetch", "ensemble-debug-ll5d-new-20261209T120000Z"),
                 "exec timeout -k 10 900 nice -n 19 bash -s fetch ensemble-debug-ll5d-new-20261209T120000Z", "ll5d_fetch.sh")):
            with self.subTest(mode=args[0]):
                r = self.go(self.sha, t, *args)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                line = (self.d / "ssh.log").read_text().splitlines()[-1]
                self.assertTrue(line.startswith("-F /dev/null "), line)
                self.assertTrue(line.endswith("saul.nersc.gov " + tail), line)
                self.assertEqual((self.d / "stdin").read_bytes(), (HERE / script).read_bytes())
                time.sleep(1.1)                    # OUT is <mode>-<UTC seconds>


# ----------------------------------------------------------------------------------------------------- the fetch

FIND_SHIM = r'''import os, sys
# GNU find, only as ll5d_fetch.sh calls it: find PW -path PW/deploy -prune -o -type f -printf '%P\t%s\n'
a = sys.argv[1:]
root, skip = a[0], a[2]
for d, dirs, files in os.walk(root):
    if d == skip:
        dirs[:] = []; continue
    dirs[:] = [x for x in dirs if os.path.join(d, x) != skip]
    for f in files:
        p = os.path.join(d, f)
        print(f"{os.path.relpath(p, root)}\t{os.path.getsize(p)}")
'''


class Fetch(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="ll5d-fetch-")).resolve()
        src = (HERE / "ll5d_fetch.sh").read_text()
        for old, new in (("PS=/pscratch/sd/j/josephrb\n", f"PS={self.d}/ps\n"),
                         ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={sys.executable}")):
            self.assertEqual(src.count(old), 1)
            src = src.replace(old, new)
        self.script = self.d / "fetch.sh"
        self.script.write_text(src)
        (self.d / "find.py").write_text(FIND_SHIM)
        fake_bin(self.d, "find", f'exec {sys.executable} {self.d}/find.py "$@"')
        fake_bin(self.d, "stat", '[ "$1" = -c ] && [ "$2" = %s ] && exec /usr/bin/stat -f %z "$3"; exit 1')
        fake_bin(self.d, "sacct", 'echo "sacct $*"')
        fake_bin(self.d, "hostname", "echo login01")

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin")
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=e, timeout=60)

    def test_refusals(self):
        for args in ((), ("fetch",), ("fetch", "../x"), ("fetch", "ensemble-ll5d-rerun-20261209T120000Z"),
                     ("submit", "ensemble-ll5d-rerun-20261209T120000Z")):
            with self.subTest(args=args):
                self.assertEqual(self.go(*args).returncode, 2)

    def test_an_existing_pw_of_another_package_is_refused(self):
        (self.d / "ps/ensemble-repilot-lr-20261209").mkdir(parents=True)
        r = self.go("fetch", "ensemble-repilot-lr-20261209")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP not an ll5d PW name", r.stdout)

    def test_a_smoke_pw(self):
        pw = self.d / "ps/ensemble-debug-ll5d-rerun-20261209T120000Z"
        (pw / "debug/logs").mkdir(parents=True)
        (pw / "deploy/wrapper").mkdir(parents=True)
        (pw / "deploy/wrapper/secret.txt").write_text("deploy file")
        (pw / "debug.jobid").write_text("201\n")
        (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        (pw / "debug/debug-run.json").write_text(json.dumps({"attempts": {"m1": {"verdict": "PASS"}}}))
        (pw / "debug/logs/m1.out").write_text("DRY-RUN PASS reached-estimator ...\n")
        (pw / "debug/m1").mkdir()
        (pw / "debug/m1/x.npz").write_bytes(b"NPZBYTES")
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("sacct -j 201 -P", r.stdout)
        self.assertIn("== FILE debug/debug-run.json sha256=", r.stdout)
        self.assertIn("== TAIL debug/logs/m1.out", r.stdout)
        self.assertIn(f"{sha(b'NPZBYTES')}\t8\tdebug/m1/x.npz", r.stdout)
        self.assertNotIn("NPZBYTES", r.stdout)
        self.assertNotIn("secret.txt", r.stdout)
        self.assertNotIn("deploy file", r.stdout)


# ---------------------------------------------------------------------------------------- the reference fetcher

class Refs(unittest.TestCase):
    REF_DIR = "pscratch/sd/j/josephrb/ll5d-unfolds-r2"

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="ll5d-refs-")).resolve()
        self.files = {f"{self.REF_DIR}/ll5d_g18_{n}.npz": f"bytes of {n}".encode() for n in
                      ("seed_T", "toy_all_1", "toy_all_2", "stat_1")}
        self.tars = {}
        for tar, names in (("a.tar", ["seed_T", "stat_1"]), ("b.tar", ["toy_all_1", "toy_all_2"])):
            src = self.d / "hpss" / tar
            src.parent.mkdir(exist_ok=True)
            with tarfile.open(src, "w") as tf:
                for n in names:
                    p = self.d / "stage" / self.REF_DIR / f"ll5d_g18_{n}.npz"
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(self.files[f"{self.REF_DIR}/ll5d_g18_{n}.npz"])
                    tf.add(p, arcname=f"{self.REF_DIR}/ll5d_g18_{n}.npz")
            self.tars[tar] = src
        fake_bin(self.d, "hsi", f'''echo "hsi $*" >> {self.d}/hsi.log
set -- $2; [ "$1 $3" = "get :" ] || exit 9; cp "$4" "$2"''')

    def tearDown(self):
        shutil.rmtree(self.d)

    def ref(self, n, tar):
        rel = f"{self.REF_DIR}/ll5d_g18_{n}.npz"
        return {"hpss_tar": str(self.tars[tar]), "member": rel, "sha256": sha(self.files[rel]),
                "bytes": len(self.files[rel])}

    def doc(self, **edit):
        members = [
            {"name": "ll5d_g18_seed_T", "set": "rerun", "product": "ll5d_g18_seed_T.npz",
             "code_reference": f"{self.REF_DIR}/ll5d_g18_seed_T.npz", "reference_tape": self.ref("seed_T", "a.tar")},
            {"name": "ll5d_g18_toy_all_2", "set": "rerun", "product": "ll5d_g18_toy_all_2.npz",
             "code_reference": f"{self.REF_DIR}/ll5d_g18_toy_all_1.npz", "reference_tape": self.ref("toy_all_2", "b.tar")},
            {"name": "ll5d_g18_toy_all_1", "set": "rerun", "product": "ll5d_g18_toy_all_1.npz",
             "code_reference": f"{self.REF_DIR}/ll5d_g18_toy_all_1.npz", "reference_tape": self.ref("toy_all_1", "b.tar")},
            {"name": "ll5d_g18_stat_1", "set": "rerun", "product": "ll5d_g18_stat_1.npz",
             "code_reference": f"{self.REF_DIR}/ll5d_g18_stat_1.npz", "reference_tape": self.ref("stat_1", "a.tar")},
            {"name": "ll5d_g18_stat_51", "set": "new", "product": "ll5d_g18_stat_51.npz",
             "code_reference": f"{self.REF_DIR}/ll5d_g18_stat_1.npz", "stat_reference": "ll5d_g18_stat_1"}]
        doc = {"schema": "ensemble-ll5d-launch/1", "ref_dir": self.REF_DIR, "members": members}
        for f in edit.values():
            f(doc)
        return doc

    def table(self, **edit):
        raw = json.dumps(self.doc(**edit)).encode()
        p = self.d / f"table-{sha(raw)[:8]}.json"
        p.write_bytes(raw)
        return f"{p}:{sha(raw)}"

    def go(self, spec, which, tag="x"):
        return ll5d_refs.main(["--table", spec, "--set", which, "--dest", str(self.d / tag / "refs"),
                               "--work", str(self.d / tag / "refs-tar"), "--hsi", str(self.d / "bin/hsi")])

    def test_the_rerun_set_fetches_each_tar_once_and_every_reference(self):
        self.assertEqual(self.go(self.table(), "rerun"), 0)
        self.assertEqual(len((self.d / "hsi.log").read_text().splitlines()), 2)
        for rel, raw in self.files.items():
            self.assertEqual((self.d / "x/refs" / rel).read_bytes(), raw)
        doc = json.loads((self.d / "x/refs.json").read_text())
        self.assertEqual((doc["set"], doc["n"]), ("rerun", 4))

    def test_the_new_set_fetches_only_its_code_references(self):
        self.assertEqual(self.go(self.table(), "new"), 0)
        self.assertEqual(sorted(p.name for p in (self.d / "x/refs" / self.REF_DIR).iterdir()), ["ll5d_g18_stat_1.npz"])
        self.assertEqual(len((self.d / "hsi.log").read_text().splitlines()), 1)

    def test_refusals(self):
        def setref(i, **kw):
            return lambda d: d["members"][i]["reference_tape"].update(kw)
        bad = {
            "a wrong digest": setref(0, sha256="0" * 64),
            "a wrong size": setref(0, bytes=3),
            "an unsafe member": setref(0, member="../x.npz"),
            "outside ref_dir": setref(0, member="pscratch/other/ll5d_g18_seed_T.npz"),
            "bytes not an int": setref(0, bytes=True),
            "a code reference with no tape entry": lambda d: d["members"][4].update(code_reference=f"{self.REF_DIR}/nope.npz"),
            "a rerun member with no tape entry": lambda d: d["members"][0].pop("reference_tape"),
            "two entries, other bytes": lambda d: d["members"].append({**d["members"][3], "name": "dup", "set": "x",
                                                                       "reference_tape": {**d["members"][3]["reference_tape"],
                                                                                          "sha256": "9" * 64}}),
        }
        why = {"an unsafe member": "unsafe member path", "outside ref_dir": "is not under the table's ref_dir",
               "bytes not an int": "bytes must be a positive integer",
               "a code reference with no tape entry": "needed references are no table entry's tape member",
               "a rerun member with no tape entry": "rerun members without a tape reference",
               "two entries, other bytes": "two entries name different bytes"}
        for i, (what, edit) in enumerate(bad.items()):
            with self.subTest(what=what):
                which = "new" if what.startswith("a code reference") else "rerun"     # member 4 is set new's
                self.assertEqual(self.go(self.table(e=edit), which, tag=f"b{i}"), 2)
                if what in why:                       # refused by THIS rule, before any fetch
                    with self.assertRaisesRegex(ll5d_refs.Refused, why[what]):
                        ll5d_refs.needed(self.doc(e=edit), which)
        spec = self.table()
        path, digest = spec.rsplit(":", 1)
        self.assertEqual(self.go(f"{path}:{'0' * 64}", "rerun", tag="c"), 2)
        self.assertEqual(self.go(spec, "rerun", tag="d"), 0)
        self.assertEqual(self.go(spec, "rerun", tag="d"), 2)          # nothing is ever overwritten


class Shell(unittest.TestCase):
    def test_syntax(self):
        for f in ("sbatch_ll5d.sh", "ll5d_login.sh", "ll5d_fetch.sh", "connect_ll5d.sh"):
            r = subprocess.run(["bash", "-n", str(HERE / f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f + r.stderr)


if __name__ == "__main__":
    unittest.main()
