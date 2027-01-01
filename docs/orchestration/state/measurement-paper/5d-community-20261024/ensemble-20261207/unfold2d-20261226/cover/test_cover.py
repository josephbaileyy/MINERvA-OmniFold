#!/usr/bin/env python3
"""Tests of the coverage test's login, job and fetch scripts, with ../test_launch.py's made-up scratch and stand-ins. Local: no NERSC, no real input, no unfolding.

    python3 -B test_cover.py        (outside the repository: FV_REPO=<a clone with main>. With FV_PY=<a Python with lightgbm and ROOT> also the programs' own tests, from the job's clone)"""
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
import mk_cover as MC  # noqa: E402
import test_launch as T  # noqa: E402

ZERO = MC.PIN == "0" * 40
TESTS = {"test_pseudo_2d.py": 23, "test_pseudo_batch.py": 16, "test_pseudo_clip.py": 9}
REAL = T.STANDINS["python3"].replace('case "$*" in\n', '''case "$*" in
''' + "".join(f'  *{t}*) echo "Ran ${{NT_{t.split("_")[2].split(".")[0]}:-{n}}} tests in 1s"; echo OK ;;\n' for t, n in TESTS.items()) + '''  *"pseudo_batch.py run "*) echo "$*" >> "$T/calls"; while [ $# -gt 0 ]; do case "$1" in --part) k=${2%/*} ;; --out) o=$2 ;; esac; shift; done
    echo "table $k" > "$o/part-$k.tsv"; echo "archive $k" > "$o/part-$k.tar"; [ "${BADPART:-}" != "$k" ] || exit 1 ;;
  *"pseudo_clip.py --own "*) echo "$PWD ${OMP_NUM_THREADS:-}${OPENBLAS_NUM_THREADS:-}${MKL_NUM_THREADS:-} $*" >> "$T/calls"; while [ $# -gt 0 ]; do case "$1" in --out) o=$2 ;; esac; shift; done
    mkdir "$o"; for f in limits.json clip-g18.npz ${NOFILE:-clip-ar23.npz}; do echo "made $f" > "$o/$f"; done; [ -z "${BADCLIP:-}" ] || exit 1 ;;
''', 1)
WORLD = "nd-unfolding/ensemble/ll5d139/world139.json"


class Cover(T.Launch):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(setattr, T.MB, "scripts", T.MB.scripts)
        cls.addClassCleanup(setattr, T.MB, "PIN", T.MB.PIN)
        cls.made, cls.whole = {s: MC.scripts(s) for s in MC.STEPS}, MC.files(T.REPO)     # before the generator is replaced below
        every = "\n".join(sorted({f for s in MC.STEPS for f in MC.files_of(s)}))
        T.MB.scripts, T.MB.PIN = lambda step: {"submit_remote.sh": f'\nFILES="{every}"\n'}, MC.PIN      # the made-up repository gets these jobs' files at these jobs' commit
        super().setUpClass()

    def setUp(self):
        super().setUp()
        self.cfs_map = self.d / "cfs/miss_map.npz"
        for f in {f for s in MC.STEPS for f in MC.inputs_of(s)}:
            p = self.cfs_map if f == MC.MAP else self.ps / f.removeprefix(MC.P)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("made up")
        (self.d / "bin/python3").write_text(f"#!/bin/bash\n{REAL}\n")
        self.step = "main"

    def script(self, text=None):
        t = (text or self.made[self.step]["submit_remote.sh"]).replace(T.PS + "/", f"{self.ps}/").replace(MC.MAP, str(self.cfs_map))
        return re.sub(r"\nC=\S+ ", f"\nC={self.c} ", T.subst(t, (f"\nP={T.PS}\n", f"\nP={self.ps}\n"), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n")))

    def runs(self):
        return sorted(self.ps.glob(f"fv2d-cover{self.step}-*"))

    def use(self, step, first=True):
        """The stand-ins for one step; before main, the first step has ended well."""
        self.step = step
        n, limit = MC.STEPS[step][1:3]
        tasks = "0" if n == 1 else f"0-{n - 1}"
        show = T.STANDINS["scontrol"].replace("JobName=fv2d_central", f"JobName=fv2d_cover{step}").replace("${TLIM:-00:30:00}", "${TLIM:-" + limit + "}").replace("Reason=", "ArrayJobId=777 ArrayTaskId=${TASKS:-" + tasks + "} Reason=")
        (self.d / "bin/scontrol").write_text(f"#!/bin/bash\n{show}\n")
        (self.d / "bin/squeue").write_text(f"#!/bin/bash\n{T.STANDINS['squeue']}\n")
        if step == "main" and first and not list(self.ps.glob("fv2d-coverfirst-*/run/log/DONE-0")):
            f = self.ps / "fv2d-coverfirst-20270116T000000Z/run/log/DONE-0"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x")

    def started(self, step):
        """A submission, its sbatch call, and a function that runs one of its parts."""
        self.use(step)
        r, pw = self.submitted()
        call = [c for c in self.calls() if c.startswith("sbatch ")][-1]
        name = MC.STEPS[step][5]
        job = (pw / "code" / MC.PK / name).read_text()
        if "\nSHM=/dev/shm\n" in job:
            job = T.subst(job, ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"))
        (self.d / "bin/squeue").write_text(f'#!/bin/bash\ncase "$*" in *" -j "*) [ -z "${{SQBAD:-}}" ] || exit 1; echo "${{ME-fv2d_cover{step}}}" ;; *) echo "${{SQ:-other_job}}" ;; esac\n')
        return r, pw, call, lambda k, **e: self.sh(job, *call.split(name + " ")[1].split(), SLURM_JOB_ID="778", SLURM_ARRAY_TASK_ID=str(k), **e)

    def home(self, pw, *names):
        f = self.sh(T.subst(self.made[self.step]["fetch_remote.sh"], (f"\nP={T.PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name)
        self.assertEqual(f.returncode, 0, f.stdout[-2000:] + f.stderr)
        out, home = self.d / "s.out", self.d / f"home-{self.step}"
        out.write_text(f.stdout)
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG.parent / "unpack.py"), str(out), str(home), *names], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return {str(p.relative_to(home)): p.read_text(errors="replace") for p in home.rglob("*") if p.is_file()}

    def test_the_unfoldings_from_the_submit_to_the_files_at_home(self):
        for step, n, last in (("first", 1, 600), ("main", 10, 15300)):
            r, pw, call, run = self.started(step)
            tasks, limit = ("0", "01:00:00") if n == 1 else ("0-9", "04:45:00")
            self.assertIn(f"\njob 777 fv2d_cover{step} regular {limit} array={tasks} -\nSUBMITTED job=777 PW={pw}\n", r.stdout)
            self.assertFalse((self.d / "cfs/unfold2d").exists())                   # nothing in the project space
            for x in (f"--hold --array={tasks} -A m5425 -C cpu -N 1 --exclusive", f"-q regular -t {limit} -J fv2d_cover{step}"):
                self.assertIn(x, call)
            self.assertTrue(call.endswith(f"cover/sbatch_unfold.sh {pw}/code {self.c} {pw}/run {step} {n} {last}"), call)
            for k in range(n):
                (self.d / "calls").unlink()
                j = run(k)
                self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
                c, = [c for c in self.calls() if "pseudo_batch.py run " in c]
                got = re.fullmatch(rf"-I -B {pw}/code/nd-unfolding/few_vars/pseudo_batch\.py run --step {step} --part {k}/{n} --out {pw}/run --own (\S+) --map (\S+) --detector-2d (\S+) --detector-2d-list (\S+) --last-start (\d+) --memory {self.shm}", c)
                self.assertTrue(last - 100 < int(got[5]) <= last, c)
                self.assertEqual((got[2], got[3]), (MC.MAP, "/pscratch/sd/j/josephrb/inputs2d-20261227T112133Z/out/detector"))
                for x in (got[1], got[4]):                                         # both lists are in the clone, at the sums given
                    self.assertEqual(T.MK.sha(Path(x.rpartition(":")[0]).read_bytes()), x.rpartition(":")[2])
                self.assertEqual([(pw / f"run/log/{x}-{k}").exists() for x in ("DONE", "STOP")], [True, False])
                for x in ("out", "err"):
                    (pw / f"logs/job-{k}.{x}").write_text("x\n")
            again = run(0)
            self.assertEqual((again.returncode, "has been started before" in again.stdout), (2, True))
            self.assertEqual(self.home(pw, str(n)), {f"part-{k}.{x}": f"{t} {k}\n" for k in range(n) for x, t in (("tsv", "table"), ("tar", "archive"))})
            self.use(step)
            self.assertIn("STOP this test's job has already started", self.sh(self.script(), "submit").stdout)

    def test_the_clipping_draws_from_the_submit_to_the_files_at_home(self):
        r, pw, call, run = self.started("clip")
        self.assertIn(f"\njob 777 fv2d_coverclip regular 01:00:00 array=0 -\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        self.assertTrue(call.endswith(f"cover/sbatch_clip.sh {pw}/code {self.c} {pw}/run 9000 120"), call)
        (self.d / "calls").unlink()
        j = run(0)
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
        c, = [c.split() for c in self.calls() if "pseudo_clip.py --own " in c]
        self.assertEqual(c[:2], [f"{pw}/code", "111"])                             # there the world file's names hold; one thread for each process
        opts = dict(zip(c[5::2], c[6::2]))
        self.assertEqual({k: opts[k] for k in ("--map", "--out", "--draws", "--processes")}, {"--map": MC.MAP, "--out": f"{pw}/run/clip", "--draws": "9000", "--processes": "120"})
        self.assertEqual(T.MK.sha((pw / "code" / opts["--own"]).read_bytes()), opts["--expect-own-sha256"])
        for k in ("--pins", "--manifest"):
            self.assertEqual(T.MK.sha((pw / "code" / opts[k]).read_bytes()), opts[f"--expect-{k[2:]}-sha256"])
        self.assertEqual((opts["--npz"], opts["--bkg"], opts["--flux-constraint"], opts["--flux-table"]), tuple(MC.inputs_of("clip")[:4]))
        self.assertEqual(set(opts), {"--own", "--expect-own-sha256", "--map", "--out", "--draws", "--processes", "--npz", "--bkg", "--bank", "--detector-dir", "--pins", "--expect-pins-sha256",
                                     "--flux-constraint", "--flux-table", "--expect-flux-table-sha256", "--prep", "--manifest", "--expect-manifest-sha256"})
        self.assertEqual([(pw / f"run/log/{x}-0").exists() for x in ("DONE", "STOP")], [True, False])
        for x in ("out", "err"):
            (pw / f"logs/job-0.{x}").write_text("x\n")
        again = run(0)
        self.assertEqual((again.returncode, "has been started before" in again.stdout), (2, True))
        (pw / "run/log/STOP-0").unlink()
        got = self.home(pw, "1")
        self.assertEqual(sorted(got), ["part-0.tar", "part-0.tsv"])
        with tarfile.open(self.d / "home-clip/part-0.tar") as t:
            made = {m.name: t.extractfile(m).read() for m in t.getmembers()}
        self.assertEqual(made, {f"clip/{f}": f"made {f}\n".encode() for f in ("limits.json", "clip-g18.npz", "clip-ar23.npz")})
        self.assertEqual(got["part-0.tsv"], "".join(f"{T.MK.sha(made[n])}  {n}\n" for n in made))

    def test_the_jobs_refuse_or_stop(self):
        both = (("this job is [other]", {"ME": "other"}, 0), ("a job purity139* is queued", {"SQ": "purity139"}, 0), ("the Python is not", {"VERS": "python 3.9"}, 0))
        for step, mark, cases in (("main", "pseudo_batch.py run ", (("not all runs of part 3 passed", {"BADPART": "3"}, 1),)),
                                  ("clip", "pseudo_clip.py --own ", (("pseudo_clip.py", {"BADCLIP": "1"}, 1), ("not all three files are there", {"NOFILE": "other"}, 1)))):
            _, pw, _, run = self.started(step)
            for k, (why, env, n) in enumerate((*both, *cases)):
                (self.d / "calls").write_text("")
                j = run(k, **env)
                self.assertEqual((j.returncode, f"STOP {why}" in j.stdout), (2, True), why + j.stdout + j.stderr)
                self.assertEqual(len([c for c in self.calls() if mark in c]), n, why)
                self.assertEqual([(pw / f"run/log/{x}-{k}").exists() for x in ("DONE", "STOP")], [False, True])
                if (pw / "run/clip").exists():
                    (pw / "run/clip").rename(pw / f"run/clip-{k}")
            (pw / "code/x").write_text("x")
            self.assertIn("not clean", run(9).stdout)

    def test_the_name_of_an_arrays_last_task(self):
        """It has the whole array's number: squeue answers with one line for each task that runs, and one for all that wait. Every line has to be the job's name."""
        for step in ("first", "main"):
            _, pw, _, run = self.started(step)
            me, k = f"fv2d_cover{step}", 0
            for running, waiting in ((10, 0), (9, 1), (2, 1), (1, 1), (1, 0)):
                j = run(k, ME="\n".join([me] * (running + waiting)))
                self.assertEqual((j.returncode, (pw / f"run/log/DONE-{k}").exists()), (0, True), j.stdout + j.stderr)
                k += 1
            for names in (["fv2d_split"], [me + "x"], [me[:-1]], [me, "other"], ["other", me, me], [me, me, me + "2"], [""]):
                j = run(k, ME="\n".join(names))
                self.assertEqual((j.returncode, "STOP this job is [" in j.stdout, (pw / f"run/log/STOP-{k}").exists()), (2, True, True), names)
                k += 1
            j = run(k, SQBAD="1")
            self.assertEqual((j.returncode, "STOP squeue" in j.stdout), (2, True))

    def test_the_submissions(self):
        self.use("main", first=False)
        self.stops("the first step has 0 parts done, not 1")
        self.use("main")
        self.stops("job 777 is not a held array 0-9", cancelled="scancel 777", TASKS="0-8")
        self.stops("job 777 does not show TimeLimit=04:45:00", cancelled="scancel 777", TLIM="05:00:00")
        self.stops("iris: 47.5 node-h is above half", USED="3906")
        self.stops("a job met_* is queued", SQ="met_main")
        for x in ("NT_2d", "NT_batch"):
            self.stops("the tests did not pass", **{x: "3"})
        self.use("clip")
        self.stops("the tests did not pass", NT_clip="8")
        self.cfs_map.unlink()
        self.stops("no input ")
        self.cfs_map.write_text("made up")
        self.use("first")
        (self.ps / MC.REFERENCE).unlink()                                          # only first compares with it
        self.stops("no input ")
        self.use("clip")
        self.submitted()

    def stopped_first(self, name=None, *parts):
        """The folder that the stopped first left on scratch: a part's log and a STOP-0, no DONE-0."""
        pw = self.ps / (name or MC.STOPPED)
        for p in parts or ("part-0",):
            (pw / "run/log" / p).mkdir(parents=True)
        (pw / "run/log/STOP-0").write_text("the old run")
        (pw / "job.jobid").write_text("64309774\n")
        return pw

    def test_first_starts_again_beside_the_stopped_run_only(self):
        """The one stopped run doesn't keep first from starting again. Every other earlier start does, and so does the stopped run itself if it has a DONE-0 or a second part."""
        self.use("first")
        why, old = "this test's job has already started", MC.STOPPED
        for name, *parts in ((old[:-2] + "2Z",), (old + "x",), (old, "part-1"), (old, "part-0", "part-1")):
            for beside in (False, True)[:1 + (name != old)]:                       # alone, and beside the stopped run
                self.clear()
                if beside:
                    self.stopped_first()
                self.stopped_first(name, *parts)
                self.stops(why, keep=True)
        self.clear()
        pw = self.stopped_first()
        (pw / "run/log/DONE-0").write_text("x")
        self.stops("the stopped run has a DONE-0", keep=True)
        (pw / "run/log/DONE-0").unlink()
        before = {str(p): p.stat().st_mtime_ns for p in (pw, *pw.rglob("*"))}
        self.stops("a job fv2d_coverfirst* is queued or running", keep=True, SQ="fv2d_coverfirst")
        ended = "64309774_0|fv2d_coverfirst|FAILED\n"                               # the accounting still knows the old job
        r = self.sh(self.script(), "submit", SA=ended)
        self.assertEqual((r.returncode, "\nSUBMITTED job=777 PW=" in r.stdout), (0, True), r.stdout[-2000:] + r.stderr)
        self.assertEqual({str(p): p.stat().st_mtime_ns for p in (pw, *pw.rglob("*"))}, before)          # the old folder stays as it was
        new, = [p for p in self.runs() if p.name != old]
        (new / "run/log/part-0").mkdir()
        (self.d / "calls").unlink()
        self.stops(why, keep=True)                                                 # there is no third start

    def test_the_fetch_takes_the_new_run_alone(self):
        self.use("first")
        old, new = self.stopped_first(), self.stopped_first("fv2d-coverfirst-20270102T000000Z")
        for pw, word in ((old, "old"), (new, "new")):
            (pw / "logs").mkdir()
            for f in ("logs/job-0.out", "logs/job-0.err", "run/part-0.tsv", "run/part-0.tar"):
                (pw / f).write_text(f"the {word} one\n")
        (new / "run/log/STOP-0").unlink()
        (new / "run/log/DONE-0").write_text("x")
        self.assertEqual(self.home(new, "1"), {f"part-0.{x}": "the new one\n" for x in ("tsv", "tar")})
        out = (self.d / "s.out").read_text()
        self.assertEqual([x in out for x in (old.name, "the old", "== ABSENT run/log/STOP-0")], [False, False, True])
        f = self.sh(T.subst(self.made["first"]["fetch_remote.sh"], (f"\nP={T.PS}\n", f"\nP={self.ps}\n")), "fetch", old.name)
        self.assertEqual((f.returncode, f.stdout), (2, f"STOP {old.name} is the run that stopped itself; it has been fetched\n"))
        for s in ("clip", "main"):
            self.assertNotIn(old.name, "".join(self.made[s].values()))

    def test_main_counts_the_new_first_alone(self):
        self.use("main", first=False)
        self.stopped_first()
        self.stops("the first step has 0 parts done, not 1", keep=True)
        new = self.ps / "fv2d-coverfirst-20270102T000000Z/run/log"
        new.mkdir(parents=True)
        self.stops("the first step has 0 parts done, not 1", keep=True)            # the new one has started and isn't done
        (new / "DONE-0").write_text("x")
        self.submitted()

    def test_the_limits_together(self):
        """At most 55 node-hours (the declaration), with one node-hour left for runs that crashed as Python ended."""
        h = {s: x[1] * sum(int(v) * w for v, w in zip(x[2].split(":"), (1, 1 / 60, 1 / 3600))) for s, x in MC.STEPS.items()}
        self.assertEqual({s: x[4] for s, x in MC.STEPS.items()}, h)
        self.assertLessEqual(sum(h.values()) + 1, 55)
        for s in ("first", "main"):
            self.assertEqual(MC.STEPS[s][6].split(), [s, str(MC.STEPS[s][1]), str(MC.STEPS[s][3])])

    def test_the_inputs_are_the_world_files(self):
        """The login step looks for the very files that the programs will open."""
        import json
        w = json.loads((self.repo / WORLD).read_text())
        for s in MC.STEPS:
            self.assertEqual(MC.inputs_of(s)[:4], [w["files"][k]["path"] for k in ("--npz", "--bkg", "--flux-constraint", "--flux-table")])
        self.assertEqual(MC.inputs_of("main")[5:], [w["clip_prep"][t]["path"] for t in ("g18", "ar23")])
        self.assertIn(f'"{MC.P}{MC.REFERENCE}"', (self.repo / "nd-unfolding/few_vars/pseudo_batch.py").read_text())
        for s in MC.STEPS:
            self.assertIn(f"\nMAP={MC.MAP} ", (PKG / MC.STEPS[s][5]).read_text())

    def test_the_files_here_are_the_generators(self):
        for name, body in self.whole.items():
            self.assertEqual((PKG / name).read_bytes(), body, name)
        for s in MC.STEPS:
            p = PKG / s / f"connect_fv2d_cover{s}.sh"
            self.assertEqual(p.exists(), not ZERO)
            if not ZERO:
                text = p.read_text()
                root = re.search(r"\nREPOROOT=\$HERE/(\S+)\n", text)[1]
                self.assertEqual((p.parent / root).resolve(), PKG.parents[7])
                for x in ("STOPFILE", f"^fv2d-cover{s}-[0-9]", *(T.MK.sha(self.whole[f"{s}/{f}_remote.sh"]) for f in ("submit", "fetch"))):
                    self.assertIn(x, text)
                subprocess.run(["bash", "-n", str(p)], check=True)
        for f in ("sbatch_unfold.sh", "sbatch_clip.sh"):
            subprocess.run(["bash", "-n", str(PKG / f)], check=True)

    def test_every_project_module_is_in_the_clone(self):
        """Every import in a listed file, wherever it stands: also those that no test reaches. s5e_trace.py's one import is in its own main(), which nobody calls."""
        read = lambda f: (self.repo / f).read_text()
        for s in MC.STEPS:
            files = MC.files_of(s)
            self.assertEqual(len(files), len(set(files)))
            out = {x for x in T.not_listed(files, read, Path(T.REPO)) if "/" not in x[1] or x[0].endswith(".sh")}
            self.assertEqual(out - {(f, m) for f, m in out if m in ("scipy", "uproot")}, T.UNUSED, s)
            self.assertIn(("nd-unfolding/s5p_universe.py", "flux_universe"), T.not_listed([f for f in files if not f.endswith("/flux_universe.py")], read, Path(T.REPO)))

    def test_the_programs_tests_find_all_their_files(self):
        """The clone on scratch holds only the listed files: each test file must import from them alone."""
        py = os.environ.get("FV_PY")
        if not py:
            self.skipTest("FV_PY names no Python with lightgbm and ROOT")
        for step in ("main", "clip"):
            self.use(step)
            _, pw = self.submitted()
            for t in MC.STEPS[step][7]:
                f, n = t.split(":")
                r = subprocess.run([py, "-I", "-B", str(pw / "code/nd-unfolding/few_vars" / f)], capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "1"})
                self.assertEqual((r.returncode, f"Ran {n} tests " in r.stderr, r.stderr.splitlines()[-1]), (0, True, "OK"), r.stderr[-2500:])


for name in [n for n in dir(T.Launch) if n.startswith("test_") and n not in Cover.__dict__]:
    setattr(Cover, name, None)                                                     # ../test_launch.py runs its own
del name


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(Cover)


if __name__ == "__main__":
    unittest.main()
