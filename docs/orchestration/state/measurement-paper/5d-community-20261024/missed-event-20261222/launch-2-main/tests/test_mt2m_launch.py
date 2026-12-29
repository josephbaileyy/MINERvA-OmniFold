#!/usr/bin/env python3
"""Tests of the login and fetch scripts of the missed-event test's second main job. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_mt2m_launch.py [-v]        (outside the repository: LT_REPO=<a clone with main>)

Each test first runs the dry job's login script on a made-up scratch (its own tests' set-up), writes the receipts that its job would leave, and then runs
this package's script there. A stand-in answers for the job's own first check, which needs the real stage record; one test runs it for real.
"""
import json
import re
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
import mk_mt2m as MM  # noqa: E402
sys.path.insert(1, str(MM.DRY / "tests"))
import test_mt2d_launch as TD  # noqa: E402

TS = TD.TS
PREFLIGHT = "nd-unfolding/missed_event_2/mt2_probe.py preflight"


class Main(TD.Dry):
    def setUp(self):
        super().setUp()
        r = self.sh(TD.Dry.script(self), "submit")
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-800:])
        (self.d / "calls").unlink()
        (self.d / "asked").unlink()
        for n, old, new in (("scontrol", "JobName=mt2_dry", "JobName=mt2_main"), ("scontrol", "${TLIM:-00:45:00}", "${TLIM:-06:45:00}"),
                            ("lfs", "${KIB:-19750558105}", "${KIB:-19754752409}"), ("lfs", "${FILES:-9199500}", "${FILES:-9198700}"),
                            ("python3", 'case "$*" in ', f'case "$*" in *"{PREFLIGHT}"*) if [ -z "${{REALPRE:-}}" ]; then echo "$*" > "$T/pre"; exit "${{PRE:-0}}"; fi ;; esac\ncase "$*" in ')):
            f = self.d / "bin" / n
            t = f.read_text()
            f.write_text(t.replace(old, new, 1) if n == "python3" else TS.subst(t, (old, new)))
        self.pw, = (x for x in self.ps.iterdir() if x.name.startswith("mt2139-"))
        self.run = self.pw / "run"
        self.log = self.run / "log-dry"
        self.log.mkdir()
        self.receipts()
        (self.run / "stage.json").write_text("{}\n")

    def receipts(self, done=None, controls=True, pair=True):
        (self.log / "DONE").write_text(json.dumps({"mode": "dry", "tasks": 8, "ended": 8, "rc": 0, "job": "777", **(done or {})}))
        (self.log / "controls.json").write_text(json.dumps({"pass": controls}))
        (self.log / "pair.json").write_text(json.dumps({"pass": pair}))

    def script(self):
        return TS.subst((PKG / "submit_remote.sh").read_text(), (f"\nP={TS.PS}\n", f"\nP={self.ps}\n"), (f"\nC={self.c} ", f"\nC={self.fake_c} "),
                        ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                        ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0" ', f'\nENV_WANT="{TS.VERS}" '))

    def halts(self, why, cancelled=None, **env):
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)
        r = self.sh(f"echo $$ > {self.d}/pid\n" + self.script(), "submit", **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
            self.assertFalse((self.pw / "main.jobid").exists())
        return r

    def test_a_good_submit_then_the_job_script_and_the_fetch(self):
        r = self.sh(self.script(), "submit", SQ="1 lt_mainA RUNNING\n")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        w, c = self.pw / "code", self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "--exclusive", "-q regular", "-t 06:45:00", "-J mt2_main", f"{w}/nd-unfolding/missed_event_2/sbatch_mt2.sh main {w} {self.fake_c} {self.run}"):
            self.assertIn(x, c[0])
        self.assertIn(f"777|mt2_main|PENDING\nSUBMITTED job=777 PW={self.pw}\n", r.stdout)
        self.assertEqual((self.d / "scratch").read_text(), f"{self.pw}\n")
        self.assertIn(f"preflight --run-dir {self.run} --job main", (self.d / "pre").read_text())
        self.assertEqual((self.pw / "main.jobid").read_text(), "777\n")
        self.assertIn("this step has already run", self.sh(self.script(), "submit").stdout)
        job = (w / "nd-unfolding/missed_event_2/sbatch_mt2.sh").read_text()
        env = {"MT2_SMOKE": "1", "PYTHONDONTWRITEBYTECODE": "1", "REALPRE": "1"}
        j = self.sh(job, "main", str(w), self.fake_c, str(self.run), **env)
        self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
        self.assertRegex(j.stderr, r"refusing: dry-job task \S+ never ended")
        for t in self.ids("dry"):
            (self.log / f"{t}.end").write_text("20.5\n")
        j = self.sh(job, "main", str(w), self.fake_c, str(self.run), **env)
        self.assertIn("[mt2] refusing: the preflight", j.stderr)  # past the receipts, the limit and the fence; the made-up stage record is empty
        self.fetch_checks()

    def ids(self, part):
        return [x.split("\t")[0] for x in (self.run / f"queues/{part}.tsv").read_text().splitlines() if not x.startswith("#")]

    def fetch_checks(self):
        src = TS.subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={TS.PS}\n", f"\nP={self.ps}\n"))
        (self.pw / "logs/job-777.out").write_text("[mt2] done\n")
        (self.pw / "logs/job-777.err").write_text("")
        log = self.run / "log-main"
        (log / "tasks").mkdir(parents=True)
        (log / "DONE").write_text("made-up DONE\n")
        a, b = self.ids("main")[:2]
        for t in (a, b):
            (log / f"{t}.start").write_text("10.5\n")
            (log / f"tasks/{t}.time").write_text("\tMaximum resident set size (kbytes): 1234\n\tExit status: 0\n")
            (log / f"tasks/{t}.log").write_text("".join(f"line {i}\n" for i in range(30)))
        (log / f"{a}.end").write_text("20.5\n")
        (self.run / "runs/x").mkdir(parents=True)
        (self.run / "runs/x/y.npz").write_text("NOT PRINTED\n")
        r = self.sh(src, "fetch", self.pw.name)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        self.assertNotIn("NOT PRINTED", r.stdout)
        self.assertEqual(len(re.findall(r"(?m)^\S+ start=\S+ end=", r.stdout)), 206)
        for x in (f"{a} start=10.5 end=20.5 Maximum resident set size (kbytes)=1234;Exit status=0;\n", f"{b} start=10.5 end=none", "line 29\n", "made-up DONE",
                  "== ABSENT run/log-main/STOP", "== FILE logs/job-777.out", "12 run/runs/x/y.npz"):
            self.assertIn(x, r.stdout)
        self.assertNotIn("line 14\n", r.stdout)
        (self.run / "queues/main.tsv").unlink()
        r = self.sh(src, "fetch", self.pw.name)
        self.assertEqual(r.returncode, 3)
        self.assertIn("FETCH-ERROR no main queue", r.stdout)
        self.assertEqual(self.sh(src, "fetch", "mt2139-x").returncode, 2)

    def test_the_queue_and_the_room(self):
        for name in ("met_dry", "cov2d_x", "mt2_dry"):
            self.halts("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
        self.halts("fenced jobs are queued or running: 6 met_dry", SQ2="6 met_dry PENDING\n")  # it came during the checks
        self.halts("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.halts("iris: 6.75 node-h is above half", USED="10090")
        self.halts("the scratch room is under", FILES="9999000")
        self.halts("with this run, scratch would be above", FILES="9198701")
        self.halts("with this run, scratch would be above", KIB="19754752410")
        self.assertIn("SUBMITTED", self.sh(self.script(), "submit").stdout)  # nothing was left that blocks another try

    def test_the_dry_job_must_be_good(self):
        for bad in ({"done": {"ended": 7}}, {"done": {"mode": "main"}}, {"done": {"rc": 1}}, {"controls": False}, {"pair": False}):
            self.receipts(**bad)
            self.halts("the dry job's receipts don't say")
        self.receipts()
        (self.log / "pair.json").unlink()  # a dry job without the comparison
        self.halts("the dry job's receipts don't say")
        self.receipts()
        for n in ("STOP", "FAILED"):
            (self.log / n).write_text("x\n")
            self.halts("the dry job left a STOP or FAILED")
            (self.log / n).unlink()
        (self.run / "stage.json").write_text("")
        self.halts("the dry job left a STOP or FAILED, or no stage record")
        (self.run / "stage.json").write_text("{}\n")
        other = self.ps / "mt2139-20261228T000000Z/run/log-dry"
        other.mkdir(parents=True)
        (other / "DONE").write_text("{}")
        self.halts("there are 2 finished dry jobs, not one")
        (other / "DONE").unlink()
        (self.log / "DONE").unlink()
        self.halts("there are 0 finished dry jobs, not one")
        self.receipts()
        (self.run / "log-main").mkdir()
        self.halts(f"{self.run}/log-main exists: this step has already run")

    def test_changed_files(self):
        self.halts("the job's own first check", PRE="2")
        self.assertIn("check_stage", self.halts("the job's own first check", REALPRE="1").stderr)  # for real: it ends at the made-up stage record, which is empty
        q = self.run / "queues/main.tsv"
        whole = q.read_text()
        q.write_text("\n".join(whole.splitlines()[:-1]) + "\n")
        self.halts("the main queue is not 206 runs")
        q.write_text(whole)
        f = self.pw / "inputs.txt"
        old = f.read_text()
        f.write_text(old + "\n")
        self.halts("a file that the dry job's step sent has changed")
        f.write_text(old)
        f = self.pw / "code/nd-unfolding/missed_event_2/mt2_probe.py"
        f.write_text(f.read_text() + "\n")
        self.halts("before anything is written: the clone is not clean")

    def test_the_submission(self):
        for why, how, env in (("sbatch printed", "-u josephrb -n mt2_main", {"SBOUT": "error"}), ("job 777 does not show TimeLimit=06:45:00", "777", {"TLIM": "07:00:00"}),
                              ("job 777 is not one held regular CPU node", "777", {"WHY": "Priority"}), ("release 777", "777", {"RELRC": "1"}), ("signal", "777", {"SIG": "1"})):
            self.halts(why, cancelled=f"scancel {how}", **env)
            (self.pw / "main.jobid").unlink(missing_ok=True)

    def test_the_scripts_are_the_dry_jobs_with_the_listed_changes(self):
        for n, b in MM.generate().items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        old, new = ((d / "connect_mt2139.sh").read_text().splitlines() for d in (MM.DRY, PKG))
        self.assertEqual([b[:7] for a, b in zip(old, new) if a != b], ["# The m", "SL=$HER", "SL_SHA=", "SF_SHA="])
        self.assertEqual(len(old), len(new))
        self.assertEqual((MM.DRY / "fence.txt").read_text().split(), re.search(r'\nFENCE="(.*?)"', (PKG / "submit_remote.sh").read_text())[1].split())


for k in dir(TD.Dry):  # only this package's tests run here
    if k.startswith("test_") and k not in Main.__dict__:
        setattr(Main, k, None)
Main.fetch_checks.__test__ = False


if __name__ == "__main__":
    unittest.main()
