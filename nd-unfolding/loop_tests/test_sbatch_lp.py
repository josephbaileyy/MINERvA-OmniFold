"""Tests of sbatch_lp.sh, run locally (LP_SMOKE) in the made-up deploy of test_lp_probe.py: its refusals, and a first job that
fails once and is repeated, with the networks' job after it.

Run: python3 -B nd-unfolding/loop_tests/test_sbatch_lp.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_lp_probe as TL
import lp_design as D

HERE = Path(__file__).resolve().parent
LINES = [*TL.ALLOWED, re.compile(r"\[lp\] mode=(first|nets) job= host=\S+ pin=[0-9a-f]{40} limit=1:[03]0:00 start=[0-9TZ:-]+"),
         re.compile(r"\[lp\] (first|nets) queue rc=[0-9]+ end=[0-9TZ:-]+"), re.compile(r"\[lp\] done")]


class Base(unittest.TestCase):
    """The job script in the made-up deploy; test_lp_repair.py uses it too."""
    @classmethod
    def setUpClass(cls):
        cls.d = TL.deploy()
        cls.pin = cls.d.commit()

    def setUp(self):
        t = tempfile.TemporaryDirectory(dir=TL.ROOT)
        self.addCleanup(t.cleanup)
        self.out, self.bin = Path(t.name).resolve() / "out", Path(t.name).resolve() / "bin"
        self.out.mkdir()
        self.bin.mkdir()
        self.failing = self.bin / "fail"  # a run named in it fails once
        self.slow = self.bin / "slow"  # a run named in it is still going when the other one fails, and ends two seconds later
        self.tool("python3", f'exec {sys.executable} -B "$@"')
        self.tool("time", f'id=$(basename "$3" .time)\nif [ "$id" = "$(cat {self.failing} 2>/dev/null)" ]; then\n'
                          f'  while [ -e {self.slow} ] && [ ! -e {self.slow}.on ]; do sleep 0.05; done; rm {self.failing}; exit $(cat {self.bin}/rc)\nfi\n'
                          f'if [ "$id" = "$(cat {self.slow} 2>/dev/null)" ]; then touch {self.slow}.on; while [ -e {self.failing} ]; do sleep 0.05; done; sleep 2; fi\n'
                          f'case "$id" in lp_net*) [ "$MKL_DYNAMIC" = FALSE ] && [[ $PYTHONPATH == {self.bin}/torch:* ]] || exit 9 ;; '
                          '*) [ -z "$MKL_DYNAMIC" ] || exit 9 ;; esac\n'
                          'echo "Maximum resident set size (kbytes): 1000" > "$3"; shift 3; exec "$@"')
        (self.bin / "rc").write_text("137")  # killed by a signal
        self.squeue("")

    def tool(self, name, body):
        (self.bin / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.bin / name).chmod(0o755)

    def squeue(self, lines, rc=0):
        self.tool("squeue", f"printf '%s' '{lines}'\nexit {rc}")

    def sh(self, mode, *more, pin=None, **env):
        e = {**os.environ, "LP_SMOKE": "1", "LP_LANES": "2", "LP_TIME_BIN": str(self.bin / "time"), "LP_TORCH": f"{self.bin}/torch",
             "PYTHONPATH": str(TL.SMOKE), "PATH": f"{self.bin}:{os.environ['PATH']}", **env}
        for k in ("SLURM_JOB_ID", "MKL_DYNAMIC"):
            e.pop(k, None)
        if not e["LP_SMOKE"]:
            del e["LP_SMOKE"]
        before = sorted(self.out.rglob("*"))
        p = subprocess.run(["bash", str(HERE / "sbatch_lp.sh"), mode, str(self.d.deploy), pin or self.pin, str(self.out), *more],
                           capture_output=True, text=True, env=e, timeout=100)
        if p.returncode == 2:  # a refusal writes nothing
            self.assertEqual(sorted(self.out.rglob("*")), before)
        return p

    def refused(self, mode, why, *more, **kw):
        p = self.sh(mode, *more, **kw)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn(why, p.stderr)

    def ready(self):
        self.d.call("manifest", "--run-dir", self.out)
        self.d.call("tasks", "--run-dir", self.out, "--job", "first")
        (self.out / "fence.txt").write_text("other_\n")

    def queue(self):
        """The runs in the order in which the job starts them."""
        return [x.split("\t")[0] for x in (self.out / "queues/first.tsv").read_text().splitlines() if x.startswith("lp_")]


class JobScript(Base):
    def test_the_script_is_the_declared_one(self):
        text = (HERE / "sbatch_lp.sh").read_text()
        self.assertIn("#SBATCH --account=m5425\n#SBATCH --constraint=cpu\n", text)
        self.assertIn(f"DECL={D.DECLARATION_SHA256}\n", text)
        for word in ("ssh", "sbatch", "srun", "salloc", "scancel", "rm"):
            self.assertEqual(re.findall(rf"(?<![\w/]){word}(?![\w.])", text), [], word)
        self.assertEqual({j: self.d.call("limit", j)[1].strip() for j in D.JOBS}, {"first": "1:00:00", "trees": "1:30:00", "nets": "2:00:00"})
        self.assertIn('case "$MODE" in trees) OF=nets ;; nets) OF=trees ;; *) OF=first ;; esac\n', text)  # the two later jobs swap theirs

    def test_refusals_before_the_run_folder_is_ready(self):
        self.refused("first", "deploy HEAD", pin="0" * 40)
        self.refused("all", "mode all")
        self.refused("first", "fifth argument", "twice")
        self.refused("first", "only trees may run again", "again")
        self.refused("first", "not inside a Slurm job", LP_SMOKE="")
        self.refused("first", "job name", LP_NAME="loop_trees")
        self.refused("first", "exceeds", LP_TIMELIMIT="1:00:01")
        self.refused("first", "could not read", LP_TIMELIMIT="abc")
        self.refused("first", "naming the fenced job-name prefixes")

    def test_refusals_after_it(self):
        self.ready()
        self.squeue("other_x|PENDING|1")
        self.refused("first", "fenced jobs")
        self.squeue("loop_first|RUNNING|7")
        self.refused("first", "another loop_first job")
        self.squeue("", rc=1)
        self.refused("first", "squeue failed")
        self.squeue("loop_firsts|RUNNING|7")
        self.refused("first", "there is no first first job", "repeat")
        for m in ("trees", "nets"):
            self.refused(m, "no first job whose controls passed")
        q = self.out / "queues/first.tsv"
        text = q.read_text()
        q.write_text(text.replace("lp_opS", "lp_opC"))
        self.refused("first", "the first queue is not the declared one")
        q.write_text(text)
        many = self.out / "many"
        many.mkdir()
        for i in range(2950):
            (many / str(i)).touch()
        self.refused("first", "could pass the limit of 3000")

    def test_a_check_inside_a_run_is_no_technical_failure(self):
        self.ready()
        (self.bin / "rc").write_text("2")
        self.failing.write_text("lp_net2s1_gibuu_s997000")  # the longest, so the first
        self.assertEqual(self.sh("first").returncode, 1)
        self.assertIn("stopped at a check or a fault in the code (rc=2)", (self.out / "log-first/STOP").read_text())
        self.refused("first", "stopped at a check: ask the director", "repeat")

    def test_another_cluster_file_stops_test_d_alone(self):
        self.ready()
        old = self.d.clouds.read_bytes()
        self.addCleanup(self.d.clouds.write_bytes, old)
        self.d.clouds.write_bytes(old + b"x")
        p = self.sh("first")
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        why = (self.out / "prep/NO-D").read_text().strip()
        self.assertIn("not the recorded one", why)
        self.assertIn(f"[lp] test D stopped at control 3, the other tests go on: {why}", p.stdout)
        done = json.loads((self.out / "log-first/DONE").read_text())
        self.assertEqual((done["tasks"], done["ended"], done["controls_pass"], done["tests_stopped"]), (8, 8, True, ["D"]))
        got = json.loads((self.out / "log-first/controls.json").read_text())
        self.assertEqual((got["stopped"], got["pass"], got["controls"]["same-events"]["pass"]), ({"D": why}, True, False))
        self.refused("nets", "no " + str(self.out / "queues/nets.tsv"))  # past the first job's receipt

    def test_a_preparation_that_fails_stops_the_job(self):
        """Exit code 2: the event file, not the cluster file, is wrong. No run starts, and there is no word of test D."""
        self.ready()
        self.tool("python3", f'case " $* " in *" prepare "*) exit 2 ;; esac\nexec {sys.executable} -B "$@"')
        p = self.sh("first")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        log = self.out / "log-first"
        self.assertEqual((log / "STOP").read_text(), "the cluster summaries were not made (rc=2)\n")
        self.assertEqual((list((log / "tasks").iterdir()), list(log.glob("*.start")), (self.out / "runs").exists()), ([], [], False))
        self.assertFalse((log / "DONE").exists() or (self.out / "prep/NO-D").exists())

    def test_the_gate_counts_with_a_shorter_limit(self):
        self.ready()
        self.assertEqual(self.sh("first", LP_TIMELIMIT="30:00").returncode, 1)  # network 2 alone needs 37 minutes
        self.assertIn("limit 0.5 h", (self.out / "log-first/STOP").read_text())

    def test_after_a_failure_nothing_starts_and_what_is_going_ends(self):
        self.ready()
        ids = self.queue()
        self.failing.write_text(ids[0])
        self.slow.write_text(ids[1])
        self.assertEqual(self.sh("first").returncode, 1)
        log = self.out / "log-first"
        self.assertEqual((log / "ABORT").read_text(), f"{ids[0]}: rc=137\n")
        self.assertEqual((log / "FAILED").read_text(), f"rc=123 ended=1 of {len(ids)}; first: {ids[0]}: rc=137\n")
        self.assertEqual((sorted(f.stem for f in log.glob("*.start")), [f.stem for f in log.glob("*.end")]), (sorted(ids[:2]), [ids[1]]))
        self.assertFalse((log / "STOP").exists() or (log / "DONE").exists())

    def test_a_first_job_that_fails_and_is_repeated_then_the_networks(self):
        self.ready()
        a = "lp_opS_gibuu_s997000"  # the shortest, so the last
        self.assertEqual(self.queue()[-1], a)
        self.failing.write_text(a)
        self.slow.write_text(self.queue()[-2])  # the job must wait for it, although nothing is left to start
        p = self.sh("first")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        log = self.out / "log-first"
        self.assertEqual((log / "FAILED").read_text(), f"rc=123 ended=8 of 9; first: {a}: rc=137\n")
        self.refused("first", "exists")
        half = self.out / "runs/opS/gibuu"
        half.mkdir(parents=True, exist_ok=True)
        (half / f"{a}.npz.partial-77").write_text("x")
        p = self.sh("first", "repeat")
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        self.assertTrue((self.out / "log-first-first/leftovers" / f"{a}.npz.partial-77").exists())
        self.assertEqual(len(list((log / "tasks").glob("*.log"))), 1)  # only the failed run was run again
        done = json.loads((log / "DONE").read_text())
        self.assertEqual((done["job"], done["tasks"], done["ended"], done["controls_pass"], done["tests_stopped"]), ("first", 9, 9, True, []))
        self.assertEqual(len((log / "SHA256SUMS").read_text().splitlines()), 9)
        self.refused("first", "the first job finished", "repeat")
        self.assertEqual(json.loads((self.out / "rates.json").read_text())["net_seeds"], 3)
        self.d.call("tasks", "--run-dir", self.out, "--job", "nets")
        q = self.sh("nets")
        self.assertEqual((q.returncode, q.stderr), (0, ""), q.stdout)
        for line in (p.stdout + q.stdout).splitlines():
            self.assertTrue(any(x.fullmatch(line) for x in LINES), line)
        self.assertIn(" limit=1:30:00 ", q.stdout)
        self.assertEqual(json.loads((self.out / "log-nets/controls.json").read_text())["tasks"], 25)


if __name__ == "__main__":
    unittest.main()
