#!/usr/bin/env python3
"""Tests of the login and fetch scripts of the missed-event test's second dry job. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_mt2d_launch.py [-v]        (outside the repository: LT_REPO=<a clone with main>)

The sizes job's tests (larger-trees-20261224/launch-lt-sizes/tests/test_lt_launch.py) run again on this package's script, with this job's name, limit and
room. The four ratio files are made up here: one line each, with its own sum. New here: these files' folder, the first test's two products, the
manifest and the queues, the fetch, and that nothing differs from the larger-tree test's scripts but mk_mt2d.py's list.
MT2_REAL=1 also runs the program's 28 tests inside the submit script (about two minutes); without it a stand-in answers for them.
"""
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
import mk_mt2d as MD  # noqa: E402
sys.path.insert(1, str(MD.TREES / "launch-lt-sizes/tests"))
import test_lt_launch as TS  # noqa: E402

TS.PKG = PKG
OLD = "met139-20261223T064712Z"
LINE = b"(this file is not in the public repository)\n"
BASE = TS.Launch
KEPT = {"test_a_missing_input_or_changed_code", "test_the_fence_list_is_in_the_script_twice_and_the_same"}


def made_up(script):
    """The public script with sums that fit its four one-line ratio files."""
    listed = (PKG / "ratios.sha256").read_text()
    new = listed
    for name, (sha, _) in MD.RATIOS.items():
        script = TS.subst(script, (f"put {name} {sha} <<", f"put {name} {MD.MK.sha(LINE)} <<"))
        new = TS.subst(new, (sha, MD.MK.sha(LINE)))
    return TS.subst(script, (listed, new), (f"put ratios.sha256 {MD.MK.sha(listed.encode())} ", f"put ratios.sha256 {MD.MK.sha(new.encode())} "))


class Dry(BASE):
    @classmethod
    def setUpClass(cls):
        ratios = MD.ratio_files()
        cls.gen, cls.full = MD.generate(TS.REPO, ratios, None if ratios else (PKG / "submit_remote.sha256").read_text().split()[0])
        was, TS.MK.generate = TS.MK.generate, lambda _repo: {"submit_remote.sh": made_up(cls.gen["submit_public.sh"].decode()).encode()}
        try:
            super().setUpClass()
        finally:
            TS.MK.generate = was

    def setUp(self):
        super().setUp()
        for name, edits in (("scontrol", (("JobName=lt_sizes", "JobName=mt2_dry"), ("${TLIM:-00:15:00}", "${TLIM:-00:45:00}"))),
                            ("lfs", (("${KIB:-19752655257}", "${KIB:-19750558105}"),)), ("python3", (("n=37", "n=28"),))):
            f = self.d / "bin" / name
            f.write_text(TS.subst(f.read_text(), *edits))
        self.old_products()

    def old_products(self):
        for arm in ("B0", "OD"):
            f = self.ps / OLD / f"run/runs/{arm}/gibuu/met_{arm}_gibuu_s991000.npz"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("made up")

    def clear(self):
        super().clear()
        self.old_products()

    def made(self):
        return sorted(x.name for x in self.ps.iterdir() if x.name != OLD)

    def test_a_good_submit_then_the_job_script_and_the_fetch(self):
        real = os.environ.get("MT2_REAL", "")
        r = self.sh(self.script(), "submit", REAL=real, SQ="1 other_job RUNNING\n2 lt_dry PENDING\n")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertRegex(r.stdout, r"TEST test_mt2_probe rc=0 seconds=\d+: Ran 28 tests in \S+ OK\n")
        self.assertEqual(len(re.findall(r"(?m)^input bytes=", r.stdout)), 5)
        self.assertIn('{"queued": {"dry": 8, "main": 206}}', r.stdout)
        pw, = (x for x in self.ps.iterdir() if x.name.startswith("mt2139-"))
        w, out, rt = pw / "code", pw / "run", self.ps / "mt2-ratios-20261225"
        self.assertEqual(sorted(x.name for x in rt.iterdir()), sorted(MD.RATIOS))
        self.assertFalse((pw / "ratios").exists())
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 00:45:00", "-J mt2_dry",
                  f"{w}/nd-unfolding/missed_event_2/sbatch_mt2.sh dry {w} {self.fake_c} {out}"):
            self.assertIn(x, c[0])
        self.assertIn(f"777|mt2_dry|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        self.assertEqual({str(x.relative_to(out)) for x in out.rglob("*") if x.is_file()},
                         {"fence.txt", "old-runs.txt", "manifest.json", "queues/dry.tsv", "queues/main.tsv"})
        self.assertEqual((out / "old-runs.txt").read_text(), f"{self.ps}/{OLD}/run/runs\n")
        self.assertEqual(list(self.shm.iterdir()), [])
        job = (w / "nd-unfolding/missed_event_2/sbatch_mt2.sh").read_text()
        env = {"MT2_SMOKE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        j = self.sh(job, "dry", str(w), self.fake_c, str(out), **env)
        self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
        self.assertIn("[mt2] refusing: the preflight", j.stderr)
        self.assertRegex(j.stderr, "FileNotFoundError.*/pscratch/sd/j/josephrb/eav139-")  # past the pins, the lists, the manifest and the queue
        j = self.sh(job, "dry", str(w), self.fake_c, str(out), SQ="met_main|PENDING\n", **env)
        self.assertIn("refusing: fenced jobs (met_*) are queued or running", j.stderr)
        self.fetch_checks(pw)
        r = self.sh(self.script(), "submit", SQ="")  # the first one has started
        self.assertIn("STOP a dry job of this test has already started", r.stdout)

    def fetch_checks(self, pw):
        src = TS.subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={TS.PS}\n", f"\nP={self.ps}\n"))
        log = pw / "run/log-dry"
        (pw / "logs/job-777.out").write_text("[mt2] done\n")
        (pw / "logs/job-777.err").write_text("")
        (log / "tasks").mkdir(parents=True)
        for n in ("DONE", "selftest.log", "pair.json", "controls.json"):
            (log / n).write_text(f"made-up {n}\n")
        ids = [x.split("\t")[0] for x in (pw / "run/queues/dry.tsv").read_text().splitlines() if not x.startswith("#")]
        for t in ids[:2]:
            (log / f"{t}.start").write_text("10.5\n")
            (log / f"tasks/{t}.time").write_text("\tMaximum resident set size (kbytes): 1234\n\tExit status: 0\n")
            (log / f"tasks/{t}.log").write_text("".join(f"line {i}\n" for i in range(30)))
        (log / f"{ids[0]}.end").write_text("20.5\n")
        (pw / "run/runs/B0/gibuu").mkdir(parents=True)
        (pw / "run/runs/B0/gibuu/x.npz").write_text("NOT PRINTED\n")
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        self.assertNotIn("NOT PRINTED", r.stdout)
        self.assertIn(f"{ids[0]} start=10.5 end=20.5 Maximum resident set size (kbytes)=1234;Exit status=0;\n", r.stdout)
        self.assertIn(f"{ids[1]} start=10.5 end=none", r.stdout)  # it didn't end: the last 15 lines of its log
        self.assertIn("line 29\n", r.stdout)
        self.assertNotIn("line 14\n", r.stdout)
        self.assertEqual(len(re.findall(r"(?m)^\S+ start=\S+ end=", r.stdout)), 8)
        for x in ("made-up selftest.log", "made-up pair.json", "made-up controls.json", "== ABSENT run/log-dry/STOP", "12 run/runs/B0/gibuu/x.npz"):
            self.assertIn(x, r.stdout)
        (pw / "run/queues/dry.tsv").unlink()
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual(r.returncode, 3)
        self.assertIn("FETCH-ERROR no dry queue", r.stdout)
        for bad in ("lt139-20261227T000000Z", "mt2139-x"):
            self.assertEqual(self.sh(src, "fetch", bad).returncode, 2)

    def test_the_queue_and_the_room(self):
        for name in ("met_dry", "cov2d_x", "mt2_main"):
            self.stops("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("iris: 7.5 node-h is above half", USED="10095")
        self.stops("the scratch room is under", FILES="9999600")
        self.stops("with this run, scratch would be above", FILES="9199501")
        self.stops("with this run, scratch would be above", KIB="19750558106")
        self.assertEqual(self.made(), [])  # each stops before it makes a folder

    def test_what_blocks_the_job_before_anything_is_written(self):
        (self.ps / "mt2139-20261228T000000Z/run/log-dry").mkdir(parents=True)
        self.stops("a dry job of this test has already started", keep=True)
        self.clear()
        (self.ps / OLD / "run/runs/OD/gibuu/met_OD_gibuu_s991000.npz").unlink()
        self.stops("the first test's product OD is no longer at", keep=True)
        self.assertEqual(self.made(), [])

    def test_the_folder_of_the_ratio_files(self):
        rt = self.ps / "mt2-ratios-20261225"

        def again(change):
            self.clear()
            rt.mkdir()
            for n in MD.RATIOS:
                (rt / n).write_bytes(LINE)
            change()
            return self.sh(self.script(), "submit")
        self.assertIn("SUBMITTED", again(lambda: None).stdout)  # an earlier try left the right four
        first = next(iter(MD.RATIOS))
        for change in (lambda: (rt / first).write_text("changed\n"), lambda: (rt / first).unlink(), lambda: (rt / "more.json").write_text("{}\n")):
            r = again(change)
            self.assertIn("does not hold exactly the four ratio files", r.stdout)
            self.assertEqual((r.returncode, self.calls()), (2, []))
        self.clear()
        (self.d / "elsewhere").mkdir()
        rt.symlink_to(self.d / "elsewhere")
        r = self.sh(self.script(), "submit")
        self.assertIn("does not hold exactly the four ratio files", r.stdout)
        rt.unlink()

    def test_the_environment_and_the_tests(self):
        no = "not passed: test_mt2_probe; nothing was submitted"
        r = self.stops(no, TRC="1", TOUT="FAILED (failures=1)", TBODY="FAIL: test_a (m.A.test_a)\n======\nFAIL: test_a (m.A.test_a)\nwhy a")
        self.assertIn("why a", r.stdout)
        self.stops(no, NTEST="27")
        self.stops(no, TOUT="OK (skipped=1)")
        self.assertIn("124: over 500 s", self.stops(no, TRC="124", TOUT="test_slow ... ").stdout)
        self.stops("after the tests: the clone is not clean", LITTER="1")

    def test_a_changed_program_makes_no_queue(self):
        s = self.script().replace("\nmt manifest --run-dir", "\necho '# x' >> \"$W/nd-unfolding/s5p_alt_ratios.py\"\nmt manifest --run-dir")
        r = self.sh(s, "submit")
        self.assertEqual(r.returncode, 2)
        self.assertRegex(r.stdout, "STOP (the manifest or the queues|before the submission: the clone is not clean)")
        self.assertEqual(self.calls(), [])

    def test_the_submission(self):
        self.stops("sbatch printed", cancelled="scancel -u josephrb -n mt2_dry", SBOUT="error")
        self.stops("job 777 does not show TimeLimit=00:45:00", cancelled="scancel 777", TLIM="03:00:00")
        self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", WHY="Priority")
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    def test_the_files_are_the_larger_tree_tests_with_the_listed_changes(self):
        for n, b in self.gen.items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        for n in ("run_tests.py", "fence.txt", "inputs.txt"):
            self.assertEqual((PKG / n).read_bytes(), (MD.LT / n).read_bytes(), n)
        old, new = (MD.LT / "connect_lt139.sh").read_text().splitlines(), self.gen["connect_mt2139.sh"].decode().splitlines()
        self.assertEqual([b[:7] for a, b in zip(old, new) if a.replace("lt139", "mt2139") != b], ["# The m", f"SL={MD.SENDROOT}"[:7], "SL_SHA=", "SF_SHA="])
        self.assertEqual(len(old), len(new))
        self.assertIn(f"\nSL_SHA={(PKG / 'submit_remote.sha256').read_text().split()[0]}\n", self.gen["connect_mt2139.sh"].decode())

    @unittest.skipUnless(MD.ratio_files(), "the four ratio files are not on this computer")
    def test_the_script_that_is_sent(self):
        self.assertEqual((MD.SENDROOT / "submit_remote.sh").read_bytes(), self.full)
        public = self.gen["submit_public.sh"]
        for name, raw in MD.ratio_files().items():
            public = MD.MK.once(public, f"put {name} {MD.RATIOS[name][0]} <<'{MD.MK.END}'\n".encode() + LINE, f"put {name} {MD.RATIOS[name][0]} <<'{MD.MK.END}'\n".encode() + raw)
        self.assertEqual(public, self.full)
        self.assertNotIn(b".tape", self.full)


for k in dir(BASE):  # replaced above, or a test of files that this package takes over unchanged
    if k.startswith("test_") and k not in KEPT and k not in Dry.__dict__:
        setattr(Dry, k, None)
Dry.fetch_checks.__test__ = False
del TS.Launch, BASE  # only this package's tests run here


if __name__ == "__main__":
    unittest.main()
