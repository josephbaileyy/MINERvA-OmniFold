#!/usr/bin/env python3
"""Tests of the dry job's login and fetch scripts. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_ltd_launch.py [-v]        (outside the repository: LT_REPO=<a clone with main>)

The sizes job's tests (../launch-lt-sizes/tests/test_lt_launch.py) run again on this package's script, with the dry job's name, limit and room.
New here: the manifest and the queues, the fetch, and that the two scripts differ from the approved ones only by mk_ltd.py's list.
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
sys.path.insert(1, str(PKG.parent / "launch-lt-sizes/tests"))
import mk_ltd as MD  # noqa: E402
import test_lt_launch as TS  # noqa: E402

TS.PKG = MD.MK.HERE = PKG
GONE = {k: getattr(TS.Launch, k) for k in ("test_a_good_submit_then_the_job_script_and_the_fetch", "fetch_checks", "test_the_queue_and_the_room",
                                          "test_a_sizes_job_that_started_blocks_a_second_one", "test_the_submission", "test_the_launcher_is_small139s",
                                          "test_the_runner_of_the_tests", "test_a_real_failure_is_printed_with_its_error")}


class Dry(TS.Launch):
    def setUp(self):
        super().setUp()
        f = self.d / "bin/scontrol"
        f.write_text(TS.subst(f.read_text(), ("JobName=lt_sizes", "JobName=lt_dry"), ("${TLIM:-00:15:00}", "${TLIM:-02:15:00}")))
        f = self.d / "bin/lfs"
        f.write_text(TS.subst(f.read_text(), ("${KIB:-19752655257}", "${KIB:-19750558105}"), ("${FILES:-9199500}", "${FILES:-9199600}")))

    def test_a_good_submit_then_the_job_script_and_the_fetch(self):
        r = self.sh(self.script(), "submit", REAL="1", SQ="1 other_job RUNNING\n")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertRegex(r.stdout, r"TEST test_lt_shapes rc=0 seconds=\d+: Ran 22 tests in \S+ OK\nTEST test_lt_probe rc=0 seconds=\d+: Ran 37 tests in \S+ OK\n")
        self.assertEqual(len(re.findall(r"(?m)^input bytes=", r.stdout)), 5)
        self.assertIn('{"queued": {"dry1": 4, "dry2": 14, "mainA": 32, "mainB": 32}}', r.stdout)
        pw, = self.ps.iterdir()
        w, out = pw / "code", pw / "run"
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 02:15:00", "-J lt_dry", f"{w}/nd-unfolding/larger_trees/sbatch_lt.sh dry {w} {self.fake_c} {out}"):
            self.assertIn(x, self.calls()[0])
        self.assertIn(f"777|lt_dry|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        self.assertEqual({str(x.relative_to(out)) for x in out.rglob("*") if x.is_file()},
                         {"fence.txt", "manifest.json", *(f"queues/{j}.tsv" for j in ("dry1", "dry2", "mainA", "mainB"))})
        self.assertIn(f'--stage\t{out}/stage.json', (out / "queues/dry1.tsv").read_text())
        job = (w / "nd-unfolding/larger_trees/sbatch_lt.sh").read_text()
        j = self.sh(job, "dry", str(w), self.fake_c, str(out), LT_SMOKE="1", PYTHONDONTWRITEBYTECODE="1")
        self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
        self.assertIn("[lt] refusing: the preflight", j.stderr)
        self.assertRegex(j.stderr, "refusing: FileNotFoundError: /pscratch/sd/j/josephrb/eav139-")  # past pins, lists, strengths and queues
        self.fetch_checks(pw)

    def fetch_checks(self, pw):
        src = TS.subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={TS.PS}\n", f"\nP={self.ps}\n"))
        run = pw / "run"
        (pw / "logs/job-777.out").write_text("[lt] done\n")
        (pw / "logs/job-777.err").write_text("")
        for part, tid in (("dry1", "lt_OPL_gibuu_s991000"), ("dry2", "lt_OPS_gibuu_s991000")):
            (run / f"log-{part}/tasks").mkdir(parents=True)
            (run / f"log-{part}/DONE").write_text(f'{{"job": "{part}"}}\n')
            (run / f"log-{part}/{tid}.start").write_text("10.5\n")
            (run / f"log-{part}/tasks/{tid}.time").write_text("\tMaximum resident set size (kbytes): 1234\n\tExit status: 0\n")
            (run / f"log-{part}/tasks/{tid}.log").write_text("".join(f"line {i}\n" for i in range(30)))
        (run / "log-dry1/lt_OPL_gibuu_s991000.end").write_text("20.5\n")
        (run / "rates.json").write_text(json.dumps({"slowdown": 1.2}))
        (run / "runs/B0L/gibuu").mkdir(parents=True)
        (run / "runs/B0L/gibuu/x.npz").write_text("NOT PRINTED\n")
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        self.assertNotIn("NOT PRINTED", r.stdout)
        self.assertIn("lt_OPL_gibuu_s991000 start=10.5 end=20.5 Maximum resident set size (kbytes)=1234;Exit status=0;\n", r.stdout)
        self.assertIn("lt_OPS_gibuu_s991000 start=10.5 end=none", r.stdout)  # it didn't end: the last 15 lines of its log
        self.assertIn("line 29\n", r.stdout)
        self.assertNotIn("line 14\n", r.stdout)
        self.assertEqual(len(re.findall(r"(?m)^lt_\S+ start=", r.stdout)), 18)
        for x in ("== FILE run/rates.json", "== ABSENT run/between.json", "== FILE run/log-dry2/DONE", "== ABSENT run/log-dry1/STOP", "12 run/runs/B0L/gibuu/x.npz"):
            self.assertIn(x, r.stdout)
        (run / "queues/dry2.tsv").unlink()
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual(r.returncode, 3)
        self.assertIn("FETCH-ERROR no dry2 queue", r.stdout)
        self.assertEqual(self.sh(src, "fetch", "lt139-x").returncode, 2)

    def test_the_queue_and_the_room(self):
        for name in ("met_dry", "cov2d_x", "lt_sizes"):
            self.stops("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
        self.stops("iris: 8.25 node-h is above half", USED="10095")
        self.stops("the scratch room is under", FILES="9999700")
        self.stops("with this run, scratch would be above", FILES="9199601")
        self.stops("with this run, scratch would be above", KIB="19750558106")
        self.assertEqual(list(self.ps.iterdir()), [])

    def test_a_dry_job_that_started_blocks_a_second_one(self):
        (self.ps / "lt139-20261227T000000Z/run/log-sizes").mkdir(parents=True)  # the sizes job's folder doesn't
        (self.ps / "lt139-20261228T000000Z/run/log-dry1").mkdir(parents=True)
        r = self.stops("a dry job of this test has already started", keep=True)
        self.assertNotIn("20261227", r.stdout.split("STOP")[1])

    def test_strengths_that_do_not_belong_to_the_draw(self):
        s = self.script().replace("\nlt manifest --run-dir", "\necho ' ' >> \"$W/nd-unfolding/larger_trees/strengths.json\"\nlt manifest --run-dir")
        r = self.sh(s, "submit")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP the manifest or the queues", r.stdout)
        self.assertEqual(self.calls(), [])

    def test_the_submission(self):
        self.stops("sbatch printed", cancelled="scancel -u josephrb -n lt_dry", SBOUT="error")
        self.stops("job 777 does not show TimeLimit=02:15:00", cancelled="scancel 777", TLIM="03:00:00")
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    def test_the_scripts_are_the_sizes_jobs_with_the_listed_changes(self):
        gen = MD.generate(TS.REPO)
        for n, b in gen.items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        self.assertEqual((PKG / "run_tests.py").read_bytes(), (MD.SIZES / "run_tests.py").read_bytes())
        self.assertEqual((PKG / "fence.txt").read_bytes(), (MD.SIZES / "fence.txt").read_bytes())
        n = sum(a != b for f in ("submit_head.sh", "submit_tail.sh") for a, b in zip(gen[f].splitlines(), (MD.SIZES / f).read_bytes().splitlines()) if f == "submit_head.sh")
        self.assertEqual(n, 9)
        old, new = ((d / "connect_lt139.sh").read_text().splitlines() for d in (MD.SIZES, PKG))
        self.assertEqual([b[:7] for a, b in zip(old, new) if a != b], ["# The l", "SL_SHA=", "SF_SHA="])
        self.assertEqual(len(old), len(new))


for k in GONE:  # replaced above, or a test of files that this package takes over unchanged
    if k not in Dry.__dict__:
        setattr(Dry, k, None)
del TS.Launch  # only this package's tests run here


if __name__ == "__main__":
    unittest.main()
