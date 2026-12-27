#!/usr/bin/env python3
"""Tests of the login and fetch scripts for main job A and the rule's check. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_ltm_launch.py [-v]        (outside the repository: LT_REPO=<a clone with main>)

Each test first runs the dry job's login script on a made-up scratch (../launch-lt-dry/tests), writes the receipts that its job would leave, and
then runs this package's script there. Only the scratch path, C, the Python's folder and its versions are changed.
"""
import json
import re
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
sys.path.insert(1, str(PKG.parent / "launch-lt-dry/tests"))
import mk_ltm as MM  # noqa: E402
import test_ltd_launch as TD  # noqa: E402

TS = TD.TS
SCONTROL = '''if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; [ "${RELFAIL:-}" != "$2" ]; exit; fi
[ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"
case "$3" in 777) n=lt_mainA; l=02:30:00 ;; 778) n=lt_rule; l=${TLIM:-02:00:00} ;; esac
echo "JobId=$3 JobName=$n Account=m5425 TimeLimit=$l QOS=${QOS:-regular_1} NumNodes=1-1 JobState=PENDING Reason=${WHY:-JobHeldUser} x"'''
SBATCH = '''echo "sbatch $*" >> "$T/calls"; echo "$SCRATCH" > "$T/scratch"; k=$(grep -c ^sbatch "$T/calls")
[ "$k" != "${SBFAIL:-}" ] || { echo " "; exit 1; }
echo $((776 + k))'''
BOTH = ["scancel -u josephrb -n lt_mainA", "scancel -u josephrb -n lt_rule"]


class Main(TD.Dry):
    def setUp(self):
        super().setUp()
        r = self.sh(TD.Dry.script(self), "submit")
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-800:])
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)
        for n, b in (("scontrol", SCONTROL), ("sbatch", SBATCH)):
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
        for n, old, new in (("python3", "*) n=37 ;;", "*rule_probe) n=23 ;; *) n=37 ;;"), ("lfs", "${KIB:-19750558105}", "${KIB:-19751606681}"),
                            ("lfs", "${FILES:-9199600}", "${FILES:-9198900}")):
            f = self.d / "bin" / n
            f.write_text(TS.subst(f.read_text(), (old, new)))
        self.pw, = self.ps.iterdir()
        self.run, self.rule = self.pw / "run", self.pw / "rule"
        self.done = {"job": "dry2", "tasks": 14, "ended": 14, "controls_pass": True, "slurm_job": "777"}
        (self.run / "log-dry2").mkdir()
        self.receipt()
        (self.run / "rates.json").write_text(json.dumps({"seconds": {"B0uS": 60.0, "B0S": 100.0, "B0L": 200.0}}))
        (self.run / "stage.json").write_text("{}")

    def receipt(self, **new):
        (self.run / "log-dry2/DONE").write_text(json.dumps({**self.done, **new}))

    def script(self):
        return TS.subst((PKG / "submit_remote.sh").read_text(), (f"\nP={TS.PS}\n", f"\nP={self.ps}\n"), (f"\nC={self.c} ", f"\nC={self.fake_c} "),
                        ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                        ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0" ', f'\nENV_WANT="{TS.VERS}" '), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"))

    def halts(self, why, cancelled=False, **env):
        """It stops with this reason. Before the first sbatch nothing is left that would block another try; after it both names are cancelled."""
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)
        r = self.sh(f"echo $$ > {self.d}/pid\n" + env.pop("src", self.script()), "submit", **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if c.startswith("scancel")], BOTH if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
            self.assertFalse(self.rule.exists())
        self.assertEqual(list(self.shm.iterdir()), [])
        return r

    def reset(self):
        for x in (self.rule, self.pw / "main.jobid"):
            if x.exists():
                x.rename(self.d / f"old-{x.name}-{len(list(self.d.iterdir()))}")

    def test_a_good_submit_then_both_job_scripts_and_the_fetch(self):
        r = self.sh(self.script(), "submit", REAL="1", SQ="1 other_job RUNNING\n")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertRegex(r.stdout, r"TEST test_rule_probe rc=0 seconds=\d+: Ran 23 tests in \S+ OK\n")
        w = self.pw / "code"
        c = self.calls()
        self.assertEqual((len(c), c[2:]), (4, ["release 777", "release 778"]))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "--exclusive", "-q regular", "-t 02:30:00", "-J lt_mainA", f"{w}/nd-unfolding/larger_trees/sbatch_lt.sh mainA {w} {self.fake_c} {self.run}"):
            self.assertIn(x, c[0])
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "--exclusive", "-q regular", "-t 02:00:00", "-J lt_rule", f"{w}/nd-unfolding/larger_trees/sbatch_rule.sh {w} {self.fake_c} {self.rule}"):
            self.assertIn(x, c[1])
        self.assertIn(f"777|lt_mainA|PENDING\n778|lt_rule|PENDING\nSUBMITTED jobs=777,778 PW={self.pw}\n", r.stdout)
        self.assertEqual((self.d / "scratch").read_text(), f"{self.pw}\n")
        self.assertEqual({str(x.relative_to(self.rule)) for x in self.rule.rglob("*") if x.is_file()}, {"fence.txt", "manifest.json", "rates.json", "queues/check.tsv"})
        self.assertEqual((self.rule / "rates.json").read_bytes(), (self.run / "rates.json").read_bytes())
        q = (self.rule / "queues/check.tsv").read_text()
        self.assertEqual(q.count(f"--stage\t{self.rule}/stage.json"), 80)
        self.assertNotIn(f"{self.run}/", q)  # the check reads and writes nothing in step 1's run folder
        env = {"LT_SMOKE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        job = (w / "nd-unfolding/larger_trees/sbatch_rule.sh").read_text()
        j = self.sh(job, str(w), self.fake_c, str(self.rule), SQ="lt_mainA|RUNNING|777\n", **env)  # main job A beside it doesn't stop it
        self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
        self.assertRegex(j.stderr, r"refusing: FileNotFoundError: /pscratch/sd/j/josephrb/eav139-[\s\S]*\[rule\] refusing: the preflight")  # past pins, manifest, queue and times
        job = (w / "nd-unfolding/larger_trees/sbatch_lt.sh").read_text()


        j = self.sh(job, "mainA", str(w), self.fake_c, str(self.run), SQ="lt_rule|RUNNING|778\n", **env)
        self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
        self.assertIn("[lt] refusing: no dry job whose controls passed", j.stderr)  # the made-up receipt lacks the declaration's sha256
        self.assertIn("this step has already run", self.sh(self.script(), "submit").stdout)
        self.fetch_checks()

    def fetch_checks(self):
        src = TS.subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={TS.PS}\n", f"\nP={self.ps}\n"))
        for n in ("777", "778"):
            (self.pw / f"logs/job-{n}.out").write_text(f"end of {n}\n")
            (self.pw / f"logs/job-{n}.err").write_text("")
        ids = []
        for d, part in ((self.run, "mainA"), (self.rule, "check")):
            log = d / f"log-{part}"
            (log / "tasks").mkdir(parents=True)
            (log / "DONE").write_text(f'{{"job": "{part}"}}\n')
            tid = [x for x in (d / f"queues/{part}.tsv").read_text().splitlines() if not x.startswith("#")][0].split("\t")[0]
            ids.append(tid)
            (log / f"{tid}.start").write_text("10.5\n")
            (log / f"tasks/{tid}.time").write_text("Command terminated by signal 9\n\tMaximum resident set size (kbytes): 1234\n\tExit status: 0\n")
            (log / f"tasks/{tid}.log").write_text("".join(f"{part} line {i}\n" for i in range(30)))
            (d / "runs/x").mkdir(parents=True)
            (d / "runs/x/y.npz").write_text("NOT PRINTED\n")
        (self.run / f"log-mainA/{ids[0]}.end").write_text("20.5\n")
        r = self.sh(src, "fetch", self.pw.name)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        self.assertNotIn("NOT PRINTED", r.stdout)
        self.assertIn(f"{ids[0]} start=10.5 end=20.5 Command terminated by signal 9;Maximum resident set size (kbytes)=1234;Exit status=0;\n", r.stdout)
        self.assertNotIn("mainA line", r.stdout)
        self.assertIn("check line 29\n", r.stdout)
        self.assertNotIn("check line 14\n", r.stdout)
        self.assertEqual(len(re.findall(r"(?m)^\S+ start=\S+ end=", r.stdout)), 112)
        for x in ("== FILE logs/job-778.out", "== FILE run/log-mainA/DONE", "== FILE rule/log-check/DONE", "== ABSENT rule/log-check/STOP", "12 rule/runs/x/y.npz"):
            self.assertIn(x, r.stdout)
        (self.rule / "queues/check.tsv").unlink()
        r = self.sh(src, "fetch", self.pw.name)
        self.assertEqual(r.returncode, 3)
        self.assertIn("FETCH-ERROR no check queue", r.stdout)
        self.assertEqual(self.sh(src, "fetch", "lt139-x").returncode, 2)

    def test_the_queue_and_the_room(self):
        for name in ("met_dry", "cov2d_x", "lt_dry"):
            self.halts("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
        self.halts("fenced jobs are queued or running: 6 met_dry", SQ2="6 met_dry PENDING\n")  # it came during the tests; the check's folder was set aside
        self.halts("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.halts("iris: 10.25 node-h is above half", USED="10090")
        self.halts("the scratch room is under", FILES="9999400")
        self.halts("with this run, scratch would be above", FILES="9198901")
        self.halts("with this run, scratch would be above", KIB="19751606682")
        self.assertEqual(len(list(self.pw.glob("rule-stopped-*"))), 1)
        r = self.sh(self.script(), "submit")  # and the step can be tried again
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])

    def test_the_dry_job_must_be_whole(self):
        for new in ({"controls_pass": False}, {"ended": 13}, {"job": "dry1"}):
            self.receipt(**new)
            self.halts("the dry job's receipt doesn't say")
        self.receipt()
        (self.run / "stage.json").rename(self.d / "stage.json")
        self.halts("the dry job's times or stage record is missing")
        (self.d / "stage.json").rename(self.run / "stage.json")
        other = self.ps / "lt139-20261228T000000Z/run/log-dry2"
        other.mkdir(parents=True)
        (other / "DONE").write_text("{}")
        self.halts("there are 2 finished dry jobs, not one")
        (other / "DONE").unlink()
        (self.run / "log-dry2/DONE").rename(self.d / "DONE")
        self.halts("there are 0 finished dry jobs, not one")
        (self.d / "DONE").rename(self.run / "log-dry2/DONE")
        (self.run / "log-mainA").mkdir()
        self.halts(f"{self.run}/log-mainA exists: this step has already run")

    def test_changed_code_or_tests_that_fail(self):
        self.halts("not passed: test_rule_probe; nothing was submitted", TRC="1", TOUT="FAILED (failures=1)", TBODY="why it failed")
        self.halts("not passed", NTEST="22")
        self.halts("not passed", TOUT="OK (skipped=1)")
        r = self.halts("after the tests: the clone is not clean", LITTER="1")
        self.assertNotIn("TEST test_lt", r.stdout)
        (self.pw / "code/nd-unfolding/larger_trees/litter.txt").unlink()
        f = self.pw / "run_tests.py"
        f.write_text(f.read_text() + "\n")
        self.halts("a file that the dry job's step sent has changed")
        f.write_text(f.read_text()[:-1])
        f = self.pw / "code/nd-unfolding/larger_trees/rule_probe.py"
        f.write_text(f.read_text() + "\n")
        self.halts("before anything is written: the clone is not clean")

    def test_the_submission(self):
        for why, env in (("sbatch failed for lt_mainA", {"SBFAIL": "1"}), ("sbatch failed for lt_rule", {"SBFAIL": "2"}),
                         ("job 778 does not show TimeLimit=02:00:00", {"TLIM": "03:00:00"}), ("job 777 is not one held regular CPU node", {"QOS": "debug"}),
                         ("job 777 is not one held regular CPU node", {"WHY": "Priority"}), ("release 777 778", {"RELFAIL": "777"}),
                         ("release 777 778", {"RELFAIL": "778"}), ("signal", {"SIG": "1"})):
            self.reset()
            self.halts(why, cancelled=True, **env)
            self.assertTrue(self.rule.exists())  # after an sbatch call the folder stays, and blocks a second try until someone has looked

    def test_the_scripts_are_the_dry_jobs_with_the_listed_changes(self):
        for n, b in MM.generate().items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        old, new = ((d / "connect_lt139.sh").read_text().splitlines() for d in (MM.SIZES, PKG))
        self.assertEqual([b[:7] for a, b in zip(old, new) if a != b], ["# The l", "SL_SHA=", "SF_SHA="])
        self.assertEqual(len(old), len(new))
        self.assertEqual((PKG.parent / "launch-lt-dry/fence.txt").read_text().split(), re.search(r'\nFENCE="(.*?)"', (PKG / "submit_remote.sh").read_text())[1].split())


for k in dir(TD.Dry):  # only this package's tests run here
    if k.startswith("test_") and k not in Main.__dict__:
        setattr(Main, k, None)


if __name__ == "__main__":
    unittest.main()
