#!/usr/bin/env python3
"""Tests of the login and fetch scripts for the main job and Part B. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_met_rest.py [-v]        (outside the repository: MET_REPO=<a clone with main>)

They stand on the first run's tests (../launch/tests/test_met_launch.py): its made-up scratch, repository and Slurm commands. Each test first
makes the first run's folder with the first run's own submit script, then adds what a good dry job leaves.
"""
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PKG), str(PKG.parent / "launch/tests")]
import mk_rest as MR  # noqa: E402
import test_met_launch as T  # noqa: E402

LIMIT = {"main": "03:00:00", "partb": "01:00:00"}
ROW = ('echo "JobId=777 JobName=${JN} Account=m5425 TimeLimit=${TLIM} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"')


class Rest(T.Launch):
    def setUp(self):
        super().setUp()
        r = super().sh(super().script(), "submit")
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-800:])
        self.pw, = self.ps.iterdir()
        self.w, self.out = self.pw / "code", self.pw / "run"
        self.log = self.out / "log-dry"
        self.log.mkdir()
        self.dry = [x.split("\t")[0] for x in (self.out / "queues/dry.tsv").read_text().splitlines() if not x.startswith("#")]
        for t in self.dry:
            (self.log / f"{t}.end").write_text("2\n")
        (self.log / "DONE").write_text("{}\n")
        (self.out / "stage.json").write_text("{}\n")
        s = self.d / "bin/scontrol"
        s.write_text(f'#!/bin/bash\nif [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{RELRC:-0}}"; fi\n[ -z "${{SIG:-}}" ] || kill -TERM "$(cat "$T/pid")"\n{ROW}\n')
        self.reset()

    def reset(self):
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)
        for m in LIMIT:
            (self.pw / f"job-{m}.jobid").unlink(missing_ok=True)

    def rest(self, name="submit_remote.sh"):
        t = T.subst((PKG / name).read_text(), (f"\nP={T.PS}\n", f"\nP={self.ps}\n"))
        if name == "submit_remote.sh":
            t = T.subst(t, (f"\nC={self.c} ", f"\nC={self.fake_c} "), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                        ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"\n', f'\nENV_WANT="{T.VERS}"\n'))
        return f"echo $$ > {self.d}/pid\n{t}"

    def submit(self, m, **env):
        return self.sh(self.rest(), "submit", self.pw.name, m, **{"JN": f"met_{m}", "TLIM": LIMIT[m], **env})

    def files(self):
        return sorted(str(x) for x in self.pw.rglob("*") if ".git" not in x.parts)

    def stops(self, m, why, cancelled=None, writes=False, **env):
        self.reset()
        before = self.files()
        r = self.submit(m, **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
        if not (cancelled or writes):
            self.assertEqual(self.files(), before)

    def test_a_good_submit_of_each_and_the_job_script(self):
        for m, beside in (("main", "met_partb"), ("partb", "met_main")):
            (self.d / "calls").unlink(missing_ok=True)
            r = self.submit(m, SQ=f"1 other_job RUNNING\n2 {beside} PENDING\n")
            self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-800:])
            c = self.calls()
            self.assertEqual((len(c), c[1]), (2, "release 777"))
            for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", f"-t {LIMIT[m]}", f"-J met_{m}", f"--chdir {self.pw} ",
                      f"{self.w}/nd-unfolding/missed_event/sbatch_met.sh {m} {self.w} {self.fake_c} {self.out}"):
                self.assertIn(x, c[0])
            self.assertIn(f"777|met_{m}|PENDING\nSUBMITTED job=777 PW={self.pw}\n", r.stdout)
            self.assertEqual((self.pw / f"job-{m}.jobid").read_text(), "777\n")
            self.assertEqual((self.d / "scratch").read_text(), f"{self.pw}\n")
        # the real job script takes both calls: name, limit, fence and records pass; it refuses at the made-up stage record, or the missing inputs
        job = (self.w / "nd-unfolding/missed_event/sbatch_met.sh").read_text()
        for m, why in (("main", "[met] refusing: the preflight"), ("partb", "[met] refusing: Part B's inputs")):
            j = self.sh(job, m, str(self.w), self.fake_c, str(self.out), MET_SMOKE="1", PYTHONDONTWRITEBYTECODE="1")
            self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
            self.assertIn(why, j.stderr)
            self.assertFalse((self.out / f"log-{m}").exists())

    def test_the_queue_and_the_room(self):
        for m, other in (("main", "met_main"), ("partb", "met_partb")):
            for name in ("small139", "purity139", "cov2d_x", "met_dry", other):
                self.stops(m, "fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
            self.stops(m, "fenced jobs are queued or running: 6 small139", writes=True, SQ2="6 small139 PENDING\n")
        self.stops("main", "a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("main", "iris: 3 node-h is above half", USED="10095")
        self.stops("partb", "iris: 1 node-h is above half", USED="10099")
        self.stops("main", "the scratch room is under", FILES="9999700")
        self.stops("main", "with this run, scratch would be above", FILES="9199551")
        self.stops("partb", "with this run, scratch would be above", FILES="9199971")
        self.stops("main", "with this run, scratch would be above", KIB=str(19756849561 - 4194304 + 1))

    def test_the_first_runs_folder(self):
        def broken(m, why, path, text=None):
            keep = path.read_bytes() if path.exists() else None
            path.unlink(missing_ok=True) if text is None else path.write_text(text)
            self.stops(m, why)
            path.unlink(missing_ok=True) if keep is None else path.write_bytes(keep)
        for m in LIMIT:
            broken(m, f"{self.pw}/code.sha256 is not the first run's", self.pw / "code.sha256", "x\n")
            broken(m, f"{self.out}/fence.txt is not the first run's", self.out / "fence.txt", "cov2d\n")
            broken(m, "before: the clone is not clean", self.w / "new.txt", "x\n")
            broken(m, "before: the clone is not clean", self.w / "nd-unfolding/missed_event/met_probe.py", "x\n")
            (self.out / f"log-{m}").mkdir()
            self.stops(m, "this job was submitted before")
            (self.out / f"log-{m}").rmdir()
        for x in ("STOP", "FAILED"):
            broken("main", "the dry job did not end well", self.log / x, "x\n")
        broken("main", "the dry job did not end well", self.log / "DONE")
        broken("main", "the dry job did not end well", self.out / "stage.json")
        broken("main", f"the dry job's task {self.dry[3]} never ended", self.log / f"{self.dry[3]}.end")
        q = (self.out / "queues/main.tsv").read_text()
        broken("main", "the queues are not 8 and 81 tasks", self.out / "queues/main.tsv", q[:q.rstrip().rindex("\n") + 1])
        broken("partb", f"{self.out}/partb exists", self.out / "partb", "x\n")
        shutil.rmtree(self.log)  # Part B needs no dry job (sbatch_met.sh, declaration section 8)
        r = self.submit("partb")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        r = self.submit("partb")  # and nothing is submitted twice
        self.assertIn(f"STOP this job was submitted before: {self.pw}/job-partb.jobid exists", r.stdout)
        self.assertEqual(sum(c.startswith("sbatch ") for c in self.calls()), 1)

    def test_the_arguments(self):
        for a in ((), ("submit",), ("submit", self.pw.name), ("submit", self.pw.name, "dry"), ("submit", "met139-x", "main"), ("fetch", self.pw.name, "main")):
            r = self.sh(self.rest(), *a)
            self.assertEqual((r.returncode, "STOP usage" in r.stdout), (2, True), a)
        r = self.sh(self.rest(), "submit", "met139-20200101T000000Z", "main")
        self.assertIn("STOP no folder", r.stdout)
        self.assertEqual(self.calls(), [])

    def test_the_submission(self):
        for m in LIMIT:
            for x in (" ", "NERSC: note 12", "777"):
                self.stops(m, f"sbatch failed and printed [{x}]", cancelled=f"scancel -u josephrb -n met_{m}", SBRC="1", SBOUT=x)
            self.stops(m, "sbatch printed", cancelled=f"scancel -u josephrb -n met_{m}", SBOUT="error")
            self.stops(m, f"job 777 does not show TimeLimit={LIMIT[m]}", cancelled="scancel 777", TLIM="00:45:00")
            self.stops(m, f"job 777 does not show JobName=met_{m}", cancelled="scancel 777", JN="met_dry")
        for x in ({"QOS": "debug"}, {"NN": "2"}, {"WHY": "Priority"}):
            self.stops("main", "job 777 is not one held regular CPU node", cancelled="scancel 777", **x)
        self.stops("main", "release 777", cancelled="scancel 777", RELRC="1")
        self.stops("main", "signal", cancelled="scancel 777", SIG="1")

    def test_the_fetch(self):
        src = self.rest("fetch_remote.sh")
        main = [x.split("\t")[0] for x in (self.out / "queues/main.tsv").read_text().splitlines() if not x.startswith("#")]
        for m in LIMIT:
            (self.pw / f"job-{m}.jobid").write_text("778\n")
            (self.out / f"log-{m}/tasks").mkdir(parents=True)
            (self.out / f"log-{m}/DONE").write_text("{}\n")
        for x in ("logs/job-778.out", "logs/job-778.err"):
            (self.pw / x).write_text("[met] x\n")
        for x in ("run/runs/a.npz", "run/partb/met_partb.npz", "run/log-main/controls.json"):  # none is ever printed
            (self.pw / x).parent.mkdir(exist_ok=True)
            (self.pw / x).write_text("NOT PRINTED\n")
        time = "\tMaximum resident set size (kbytes): 123\n\tExit status: 0\n"
        log = self.out / "log-main"
        for t in main[:80]:
            (log / f"{t}.start").write_text("1\n")
            (log / f"{t}.end").write_text("2\n")
            (log / "tasks" / f"{t}.time").write_text(time)
            (log / "tasks" / f"{t}.log").write_text("NOT PRINTED\n")
        (log / "tasks" / f"{main[80]}.log").write_text("the last error\n")
        (log / "tasks" / f"{main[80]}.time").write_text("Command terminated by signal 9\n" + time)
        (log / "controls.log").write_text("the controls\n")
        (self.out / "log-partb/partb.log").write_text("Part B PASS\n")
        (self.out / "log-partb/partb.time").write_text(time)
        r = self.sh(src, "fetch", self.pw.name, "main")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        self.assertEqual(r.stdout.count("start=1 end=2 Maximum resident set size (kbytes)=123;Exit status=0;\n"), 80)
        self.assertIn(f"{main[80]} start=none end=none Command terminated by signal 9;Maximum", r.stdout)
        self.assertIn(f"-- {main[80]}, last lines of its log\nthe last error\n", r.stdout)
        self.assertIn("the controls\n", r.stdout)
        self.assertNotIn("Part B PASS", r.stdout)
        p = self.sh(src, "fetch", self.pw.name, "partb")
        self.assertEqual(p.returncode, 0, p.stdout[-1500:] + p.stderr)
        self.assertIn("Part B PASS\n", p.stdout)
        self.assertIn("\npartb Maximum resident set size (kbytes)=123;Exit status=0;\n", p.stdout)
        for x in (r, p):
            self.assertNotIn("NOT PRINTED", x.stdout)
            self.assertRegex(x.stdout, r"\n12 run/partb/met_partb\.npz\n")
        (self.pw / "job-main.jobid").unlink()
        self.assertIn("STOP no job id", self.sh(src, "fetch", self.pw.name, "main").stdout)
        self.assertEqual(self.sh(src, "fetch", self.pw.name, "dry").returncode, 2)

    def test_the_constants_and_the_launcher(self):
        s, first = (PKG / "submit_remote.sh").read_text(), PKG.parent / "launch"
        self.assertIn(f"\nCODE_SHA={MR.sha((first / 'code.sha256').read_bytes())} ", s)
        self.assertIn(f"\nFENCE_SHA={MR.sha((first / 'fence.txt').read_bytes())} ", s)
        head = (first / "submit_head.sh").read_text()
        for k in ("C", "ENVP", "ENV_WANT", "MAX_KIB", "FENCE"):
            a, b = (re.search(rf"\n{k}=(\"[^\"]*\"|\S+)", x).group(1) for x in (head, s))
            self.assertEqual(a, b, k)
        self.assertEqual((PKG / MR.OUT).read_bytes(), MR.generate(T.REPO))
        # each call reaches the check of the token, and no further: there is no window here
        # (a copy, whose folder for snapshots is made up: it is in the block that a test may rewrite)
        con = self.d / MR.OUT
        con.write_text(re.sub(r"\nSNAPROOT=/private/\S+\n", f"\nSNAPROOT={self.d}/snap\n", (PKG / MR.OUT).read_text(), count=1))
        self.assertIn(f"\nSNAPROOT={self.d}/snap\n", con.read_text())
        sha = MR.sha(con.read_bytes())

        def call(*a):
            r = subprocess.run(["bash", str(con), sha, "NO-TOKEN", *a], capture_output=True, text=True, timeout=60)
            return r.returncode, r.stdout
        good = "met139-20261223T080000Z"
        for step in ("submit", "fetch"):
            for m in LIMIT:
                for more in ((), ("--check-only",)):
                    self.assertEqual(call(step, good, m, *more), (2, "REFUSED: the token is not a cov2d ack token\n"))
            for a in ((), (good,), (good, "main", "x"), (good, "main", "--check-only", "x")):
                self.assertIn("REFUSED: usage", call(step, *a)[1])
            self.assertIn("the job is main or partb", call(step, good, "dry")[1])
            self.assertIn("not a met139 PW name", call(step, "met139-x; ls", "main")[1])


for _n in [n for n in dir(T.Launch) if n.startswith("test_")]:  # the first run's tests run in their own file
    if _n not in vars(Rest):
        setattr(Rest, _n, None)

if __name__ == "__main__":
    unittest.main()
