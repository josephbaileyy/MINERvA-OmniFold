#!/usr/bin/env python3
"""Tests of the split job's login, job and fetch scripts, with ../test_launch.py's made-up scratch and stand-ins. Local: no NERSC, no real input, no unfold.

    python3 -B test_split.py        (outside the repository: FV_REPO=<a clone with main>)"""
import os
import re
import subprocess
import sys
import tarfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent
sys.path[:0] = [str(PKG), str(PKG.parent)]
os.environ.setdefault("FV_REPO", str(PKG.parents[7]))
import mk_split as MS  # noqa: E402
import test_launch as T  # noqa: E402

ZERO = MS.PIN == "0" * 40
REAL = T.STANDINS["python3"].replace('case "$*" in\n', '''case "$*" in
  *test_part_replica.py*) echo "Ran ${NTEST4:-5} tests in 1s"; echo OK ;;
  *test_fv_split.py*) echo "Ran ${NTEST5:-9} tests in 1s"; echo OK ;;
  *"fv_batch.py --runs "*"--select first"*) echo "$*" >> "$T/calls"; while [ $# -gt 0 ]; do case "$1" in --out) o=$2 ;; --store) s=$2 ;; esac; shift; done
    mkdir "$s/five-check"; echo weights > "$s/five-check/w"; echo "check table" > "$o/part-0.tsv"; (cd "$s" && tar -cf "$o/part-0.tar" five-check); [ -z "${DIFFERS:-}" ] || exit 1 ;;
  *"fv_batch.py --runs "*) echo "$*" >> "$T/calls"; while [ $# -gt 0 ]; do case "$1" in --part) k=${2%/*} ;; --out) o=$2 ;; esac; shift; done
    echo "table $k" > "$o/part-$k.tsv"; (cd "$o" && tar -cf "part-$k.tar" "part-$k.tsv"); [ "${BADPART:-}" != "$k" ] || exit 1 ;;
''', 1)


class Split(T.Launch):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(setattr, T.MB, "scripts", T.MB.scripts)
        cls.addClassCleanup(setattr, T.MB, "PIN", T.MB.PIN)
        made, cls.whole = MS.scripts(), MS.files(T.REPO)                          # before the generator is replaced below
        T.MB.scripts, T.MB.PIN = lambda step: made, MS.PIN                       # the made-up repository gets this job's files at this job's commit
        super().setUpClass()
        cls.made = made

    def setUp(self):
        super().setUp()
        f = self.ps / MS.CHECK_WEIGHTS
        f.parent.mkdir(parents=True)
        f.write_text("made up")
        (self.d / "bin/python3").write_text(f"#!/bin/bash\n{REAL}\n")
        show = T.STANDINS["scontrol"].replace("JobName=fv2d_central", "JobName=fv2d_split").replace("${TLIM:-00:30:00}", "${TLIM:-04:00:00}").replace("Reason=", "ArrayJobId=777 ArrayTaskId=${TASKS:-3} Reason=")
        (self.d / "bin/scontrol").write_text(f"#!/bin/bash\n{show}\n")
        self.first = self.ps / MS.FIRST / "run"                                    # the job of 31 December: parts 0 to 2 done, task 3 stopped at its check of the name
        for k in range(4):
            (self.first / f"log/part-{k}").mkdir(parents=True)
            (self.first / f"log/{'DONE' if k < 3 else 'STOP'}-{k}").write_text("x")

    def script(self, text=None):
        return re.sub(r"\nC=\S+ ", f"\nC={self.c} ", T.subst(text or self.made["submit_remote.sh"], (f"\nP={T.PS}\n", f"\nP={self.ps}\n"), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                                                          ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n")))

    def runs(self):
        return sorted(p for p in self.ps.glob("fv2d-split-*") if p.name != MS.FIRST)

    def started(self):
        """A submission, and a function that runs one of its parts."""
        _, pw = self.submitted()
        call = [c for c in self.calls() if c.startswith("sbatch ")][-1]
        job = T.subst((pw / "code" / T.MB.PK / "split/sbatch_split.sh").read_text(), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"))
        (self.d / "bin/squeue").write_text('#!/bin/bash\ncase "$*" in *" -j "*) [ -z "${SQBAD:-}" ] || exit 1; echo "${ME-fv2d_split}" ;; *) echo "${SQ:-other_job}" ;; esac\n')
        return pw, call, lambda k, **e: self.sh(job, *call.split("sbatch_split.sh ")[1].split(), SLURM_JOB_ID="778", SLURM_ARRAY_TASK_ID=str(k), **e)

    def test_from_the_submit_to_the_files_at_home(self):
        pw, call, run = self.started()
        self.assertFalse((self.d / "cfs/unfold2d").exists())                       # nothing in the project space
        self.assertTrue(call.endswith(f"split/sbatch_split.sh {pw}/code {self.c} {pw}/run streams:1-200 4 12900"), call)
        for x in ("--hold --array=3 -A m5425 -C cpu -N 1 --exclusive", "-q regular -t 04:00:00 -J fv2d_split"):
            self.assertIn(x, call)
        for k in (3,):
            (self.d / "calls").unlink()
            j = run(k)
            self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
            first, rest = [c for c in self.calls() if "fv_batch.py --runs " in c]
            store = re.search(rf"split/split\.tsv --store ({self.shm}/fv2d-split\.\w+) ", first)[1]
            self.assertTrue(first.endswith(f"--store {store} --select first --part 0/1 --out {pw}/run/check-{k} --lanes 1 --last-start 600"), first)
            left = int(re.search(rf"--store {store} --select streams:1-200 --part {k}/4 --out {pw}/run --lanes 8 --last-start (\d+)$", rest)[1])
            self.assertTrue(12800 < left <= 12900, left)
            self.assertEqual([(pw / f"run/log/{x}-{k}").exists() for x in ("DONE", "STOP")], [True, False])
            self.assertEqual(list(self.shm.iterdir()), [])                         # the check's weights are gone
            for x in ("out", "err"):
                (pw / f"logs/job-{k}.{x}").write_text("x\n")
        self.assertIn("has been started before", run(3).stdout)
        (pw / "run/log/STOP-3").unlink()
        f = self.sh(T.subst(self.made["fetch_remote.sh"], (f"\nP={T.PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name)
        self.assertEqual((f.returncode, f.stdout.count("check table\n"), "ABSENT run/part" in f.stdout), (0, 1, False), f.stdout[-2000:] + f.stderr)
        out, home = self.d / "s.out", self.d / "home"
        out.write_text(f.stdout)
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG.parent / "unpack.py"), str(out), str(home), "3-3"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual({p.name for p in home.iterdir()}, {"part-3.tsv", "part-3.tar"})
        for k in (3,):
            with tarfile.open(home / f"part-{k}.tar") as t:                        # the part's own files, and the check's behind them
                self.assertEqual([m.name for m in t.getmembers()], [f"part-{k}.tsv", "five-check", "five-check/w"])
                self.assertEqual(t.extractfile(f"part-{k}.tsv").read(), f"table {k}\n".encode())
        (self.d / "bin/squeue").write_text(f"#!/bin/bash\n{T.STANDINS['squeue']}\n")
        self.assertIn("STOP task 3 has already been repeated: ", self.sh(self.script(), "submit").stdout)

    def test_the_job_refuses_or_stops(self):
        pw, _, run = self.started()
        for k, (why, env, batches) in enumerate((("version 2's replica 1 did not come out", {"DIFFERS": "1"}, 1), ("not all runs of part 1 passed", {"BADPART": "1"}, 2), ("this job is [fv2d_main]", {"ME": "fv2d_main"}, 0),
                                                 ("a job purity139* is queued", {"SQ": "purity139"}, 0), ("the Python is not", {"VERS": "python 3.9"}, 0))):
            (self.d / "calls").write_text("")
            j = run(k, **env)
            self.assertEqual((j.returncode, f"STOP {why}" in j.stdout), (2, True), why + j.stdout + j.stderr)
            self.assertEqual(len([c for c in self.calls() if "fv_batch.py --runs " in c]), batches, why)      # after a check that differs, no replica starts
            self.assertEqual([(pw / f"run/log/{x}-{k}").exists() for x in ("DONE", "STOP")], [False, True])
            self.assertEqual(list(self.shm.iterdir()), [])
        (pw / "code/x").write_text("x")
        self.assertIn("not clean", run(9).stdout)

    def test_the_name_of_an_arrays_last_task(self):
        """It has the whole array's number: squeue answers with one line for each task that runs, and one for all that wait. Every line has to be the job's name."""
        pw, _, run = self.started()
        me, k = "fv2d_split", 0
        for running, waiting in ((4, 0), (3, 1), (1, 1), (1, 0)):                  # 4, 0 is what stopped task 3 on 31 December
            j = run(k, ME="\n".join([me] * (running + waiting)))
            self.assertEqual((j.returncode, (pw / f"run/log/DONE-{k}").exists()), (0, True), j.stdout + j.stderr)
            k += 1
        for names in (["fv2d_main"], [me + "x"], [me[:-1]], [me, "other"], ["other", me, me], [me, me, me + "2"], [""]):
            j = run(k, ME="\n".join(names))
            self.assertEqual((j.returncode, "STOP this job is [" in j.stdout, (pw / f"run/log/STOP-{k}").exists()), (2, True, True), names)
            k += 1
        j = run(k, SQBAD="1")
        self.assertEqual((j.returncode, "STOP squeue" in j.stdout), (2, True))

    def test_only_task_3_and_only_once(self):
        """The first job's task 3 has to have stopped before it calculated anything, and nobody may have repeated it."""
        for f in ("log/part-3/env.log", "check-3", "part-3.tsv"):
            (self.first / f).write_text("x")
            self.stops(f"task 3 of {self.first} is not as it was")
            (self.first / f).unlink()
        (self.first / "log/STOP-3").unlink()
        self.stops(f"task 3 of {self.first} is not as it was")
        (self.first / "log/STOP-3").write_text("x")
        self.clear()
        for k in (3, 0):
            p = self.ps / f"fv2d-split-20270102T00000{k}Z/run/log/part-{k}"
            p.mkdir(parents=True)
            self.stops("task 3 has already been repeated: ", keep=True)
            self.clear()
        self.submitted()

    def test_the_submission(self):
        for x in ("0-3", "0", "30"):
            self.stops("job 777 is not task 3 alone", cancelled="scancel 777", TASKS=x)
        self.stops("job 777 does not show TimeLimit=04:00:00", cancelled="scancel 777", TLIM="03:00:00")
        self.stops("a job met_* is queued", SQ="met_main")
        self.stops("iris: 4 node-h is above half", USED="3996")
        for x in ("NTEST", "NTEST2", "NTEST4", "NTEST5"):
            self.stops("the tests did not pass", **{x: "3"})
        (self.ps / MS.CHECK_WEIGHTS).unlink()
        self.stops("no input ")

    def test_the_list_of_runs(self):
        sys.path.insert(0, str(Path(T.REPO) / "nd-unfolding/few_vars"))
        try:
            import fv_batch
        except ModuleNotFoundError:
            self.skipTest("no numpy")
        f = self.d / "split.tsv"
        f.write_text(self.made["split.tsv"])
        check, = fv_batch.select(f, "first")
        old, = [r for r in fv_batch.select(PKG.parent / "runs.tsv", "first") if r["run"] == MS.CHECK]
        self.assertEqual(check, old)                                               # the very check of ../first
        got = fv_batch.select(f, MS.SELECT)
        want = {n.replace("{B}", str(b)).replace("{J}", str(b + 100)): (f"{n.split('_')[0]}-only", s, "none" if j == "none" else str(b + 100), f"--pairs={p}".replace("{B}", str(b)).replace("{J}", str(b + 100)))
                for n, (p, s, j, last) in MS.KINDS.items() for b in range(1, last + 1)}
        self.assertEqual({r["run"]: (r["class"], r["vary"]["streams"], r["vary"]["shift"], *[x for x in r["argv"] if x.startswith("--pairs")]) for r in got}, want)
        self.assertEqual([len(got), *(sum(r["class"] == f"{k}-only" for r in got) for k in ("data", "simulation", "shift"))], [500, 200, 200, 100])
        for name, pairs in (("data_b7_j-", "7:-"), ("simulation_b200_j-", "200:-"), ("shift_b-_j107", "-:107")):      # written out, not from the generator
            self.assertEqual(want[name][3], f"--pairs={pairs}")
        like = {b: r for b in (2, 200) for r in fv_batch.select(PKG.parent / "runs.tsv", f"replicas:{b}-{b}")}
        plain = lambda r: {k: v for k, v in r.items() if k not in ("run", "class", "first", "variables", "vary", "argv")} | {"argv": [x for x in r["argv"] if not x.startswith("--pairs")]}  # noqa: E731
        for r in got:                                                              # version 2's settings and files; only the variables, the replica and the shift differ
            self.assertEqual(plain(r), plain(like[2]))
            self.assertEqual(r["variables"], "pt,pz,eavail,q3,W")
        self.assertEqual(plain(like[2]), plain(like[200]))

    def test_the_files_here_are_the_generators(self):
        for name, body in self.whole.items():
            self.assertEqual((PKG / name).read_bytes(), body, name)
        self.assertEqual((PKG / "connect_fv2d_split.sh").exists(), not ZERO)
        if not ZERO:
            text = (PKG / "connect_fv2d_split.sh").read_text()
            root = re.search(r"\nREPOROOT=\$HERE/(\S+)\n", text)[1]
            self.assertEqual((PKG / root).resolve(), PKG.parents[7])
            for x in ("STOPFILE", "^fv2d-split-[0-9]"):
                self.assertIn(x, text)
            subprocess.run(["bash", "-n", str(PKG / "connect_fv2d_split.sh")], check=True)
        subprocess.run(["bash", "-n", str(PKG / "sbatch_split.sh")], check=True)

    def test_the_programs_tests_find_all_their_files(self):
        """The clone on scratch holds only the listed files: each test file must import from them alone."""
        py = os.environ.get("FV_PY")
        if not py:
            self.skipTest("FV_PY names no Python with lightgbm and ROOT")
        _, pw = self.submitted()
        for t, n in (("few_vars/test_fv_split.py", 9), ("one_program/test_part_replica.py", 5), ("few_vars/test_fv_batch.py", 10)):
            r = subprocess.run([py, "-I", "-B", str(pw / "code/nd-unfolding" / t)], capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "1"})
            self.assertEqual((r.returncode, f"Ran {n} tests " in r.stderr, r.stderr.splitlines()[-1]), (0, True, "OK"), r.stderr[-2500:])


for name in [n for n in dir(T.Launch) if n.startswith("test_") and n not in Split.__dict__]:
    setattr(Split, name, None)                                                     # ../test_launch.py runs its own
del name


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(Split)


if __name__ == "__main__":
    unittest.main()
