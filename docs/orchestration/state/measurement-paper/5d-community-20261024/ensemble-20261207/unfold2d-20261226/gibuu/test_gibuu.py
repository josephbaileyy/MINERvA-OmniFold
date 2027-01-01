#!/usr/bin/env python3
"""Tests of the GiBUU job's list, login, job and fetch scripts, with ../test_launch.py's made-up scratch and stand-ins. Local: no NERSC, no real input, no unfolding.

    python3 -B test_gibuu.py        (outside the repository: FV_REPO=<a clone with main>. With FV_PY=<a Python with lightgbm and ROOT> also the programs' own tests, from the job's clone)

The corrected ratio here is made up, also once the real one is in the package: so both states of the package are tested."""
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parent
sys.path[:0] = [str(PKG), str(PKG.parent)]
os.environ.setdefault("FV_REPO", str(PKG.parents[7]))
import mk_gibuu as MG  # noqa: E402
import test_launch as T  # noqa: E402

ZERO, MADE = MG.PIN == "0" * 40, b'{"made up": true}\n'
SUM = hashlib.sha256(MADE).hexdigest()
NAMES = ["five_ms139_gibuu", "five_ms139_gibuu_corrected", "ms139_gibuu", "ms139_gibuu_corrected"]
STORE = "/global/cfs/cdirs/m3246/josephrb/unfold2d-20261226"


def table(text):
    return list(csv.DictReader(text.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE))


def state(corrected):
    """What the generator writes with this sum of the corrected ratio; None: it isn't there yet."""
    was = MG.CORRECTED, MG.READY, MG.NEW
    MG.CORRECTED, MG.READY = corrected, corrected is not None
    MG.NEW = ("@CLONE@/" + MG.PK + "gibuu-corrected.json", corrected) if corrected else MG.OLD
    try:
        return MG.scripts()
    finally:
        MG.CORRECTED, MG.READY, MG.NEW = was


class Gibuu(T.Launch):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(setattr, T.MB, "scripts", T.MB.scripts)
        cls.addClassCleanup(setattr, T.MB, "PIN", T.MB.PIN)
        cls.whole, cls.made, cls.empty = MG.files(T.REPO), state(SUM), state(None)      # before the generator is replaced below
        cls.whole_text = MG.scripts()
        cls.list = re.search(r'\nFILES="([^"]*)"\n', cls.made["submit_remote.sh"])[1].split()
        old = [f for f in cls.list if not f.startswith(MG.PK)]
        T.MB.scripts, T.MB.PIN = lambda step: {"submit_remote.sh": '\nFILES="' + "\n".join(old) + '"\n'}, MG.PIN
        super().setUpClass()
        cls.c_empty = cls.commit({"runs-gibuu.tsv": cls.empty["runs-gibuu.tsv"], "sbatch_gibuu.sh": cls.empty["sbatch_gibuu.sh"]})
        cls.c = cls.commit({"runs-gibuu.tsv": cls.made["runs-gibuu.tsv"], "gibuu-corrected.json": MADE.decode()})

    @classmethod
    def commit(cls, files):
        for n, t in files.items():
            p = cls.repo / MG.PK / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(t)
        for a in (["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "--allow-empty", "-qm", "x"]):
            subprocess.run([T.GIT, "-C", str(cls.repo), "-c", "core.hooksPath=/dev/null", *a], check=True)
        return subprocess.run([T.GIT, "-C", str(cls.repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def setUp(self):
        super().setUp()
        self.ratio = self.ps / MG.OLD[0].removeprefix(T.PS + "/")
        self.ratio.parent.mkdir(parents=True)
        self.ratio.write_text("made up")
        (self.d / "cfs/unfold2d").mkdir()
        show = T.STANDINS["scontrol"].replace("JobName=fv2d_central", "JobName=fv2d_gibuu").replace("${TLIM:-00:30:00}", "${TLIM:-01:00:00}").replace("Reason=", "ArrayJobId=777 ArrayTaskId=${TASKS:-0} Reason=")
        (self.d / "bin/scontrol").write_text(f"#!/bin/bash\n{show}\n")

    def script(self, text=None):
        return super().script(text or self.made["submit_remote.sh"])

    def runs(self):
        return sorted(self.ps.glob("fv2d-gibuu-*"))

    def clear(self):
        super().clear()
        (self.d / "cfs/unfold2d").mkdir()

    def started(self, **env):
        r, pw = self.submitted(**env)
        call = [c for c in self.calls() if c.startswith("sbatch ")][-1]
        (self.d / "bin/squeue").write_text('#!/bin/bash\ncase "$*" in *" -j "*) echo "${ME-fv2d_gibuu}" ;; *) echo "${SQ:-other_job}" ;; esac\n')
        job = (pw / "code" / MG.PK / "sbatch_gibuu.sh").read_text()
        return r, pw, call, lambda k=0, **e: self.sh(job, *call.split("sbatch_gibuu.sh ")[1].split(), SLURM_JOB_ID="778", SLURM_ARRAY_TASK_ID=str(k), **e)

    def test_the_list_is_the_two_old_rows_and_only_the_ratio_changes(self):
        for made, new in ((self.made, ["@CLONE@/" + MG.PK + "gibuu-corrected.json", SUM]), (self.empty, list(MG.OLD))):
            rows = table(made["runs-gibuu.tsv"])
            self.assertEqual([r["run"] for r in rows], NAMES)
            for i, (_, path, xsec) in enumerate(MG.SOURCES):
                src, = [r for r in table((PKG / path).read_text()) if r["run"] == "ms139_gibuu"]
                for r, known, ratio in ((rows[2 * i], xsec, list(MG.OLD)), (rows[2 * i + 1], None, new)):
                    self.assertEqual({k: v for k, v in r.items() if k not in ("run", "first", "known", "shared")}, {k: v for k, v in src.items() if k not in ("run", "first", "known", "shared")})
                    self.assertEqual((r["first"], json.loads(r["known"])), ("1", {"weights": False, "xsec": known}))
                    a, b = json.loads(src["shared"]), json.loads(r["shared"])
                    self.assertEqual([x for x in a if x[0] != "--ratio"], [x for x in b if x[0] != "--ratio"])
                    self.assertEqual(([x[1:] for x in a if x[0] == "--ratio"], [x[1:] for x in b if x[0] == "--ratio"]), ([list(MG.OLD)], [ratio]))
        self.assertEqual([r["variables"] for r in rows], ["pt,pz,eavail,q3,W"] * 2 + ["pt,pz"] * 2)

    def test_the_known_answers_are_the_ones_on_record(self):
        """The cross section in pT and p-parallel stands in the receipt of the step `rest`, the one in five variables in its own list."""
        rec = (PKG.parent / "rest/receipts/fetch-20261229T054727Z/CHECKS.txt").read_text()
        self.assertRegex(rec, rf"\nms139_gibuu: generator, PASS, .*\n +w [0-9a-f]{{64}} xsec {MG.SOURCES[1][2]} ")
        src, = [r for r in table((PKG / MG.SOURCES[0][1]).read_text()) if r["run"] == "ms139_gibuu"]
        self.assertEqual(json.loads(src["known"])["xsec"], MG.SOURCES[0][2])

    def test_the_batch_program_takes_the_list(self):
        """fv_batch.py's own selection: the four runs, in one part."""
        code = ("import sys, json; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import fv_batch as F\n"
                "print(json.dumps([[r['run'], r['class'], r['swap'], r['known']['xsec']] for r in F.select(Path(sys.argv[2]), 'first')]))")
        (self.d / "l.tsv").write_text(self.made["runs-gibuu.tsv"])
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(Path(T.REPO) / "nd-unfolding/few_vars"), str(self.d / "l.tsv")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), [[n, c, 0, x] for n, c, x in zip(NAMES, ["starting-shape"] * 2 + ["generator"] * 2, [MG.SOURCES[0][2], None, MG.SOURCES[1][2], None])])

    def test_from_the_submit_to_the_files_at_home(self):
        r, pw, call, run = self.started()
        store = self.store(pw)
        self.assertIn(f"\njob 777 fv2d_gibuu regular 01:00:00 array=0 -\nSUBMITTED job=777 PW={pw} STORE={store}\n", r.stdout)
        for x in ("--hold --array=0 -A m5425 -C cpu -N 1 --exclusive", "-q regular -t 01:00:00 -J fv2d_gibuu"):
            self.assertIn(x, call)
        self.assertTrue(call.endswith(f"gibuu/sbatch_gibuu.sh {pw}/code {self.c} {pw}/run {store} first 1 600"), call)
        self.assertEqual((list(store.iterdir()), store.stat().st_mode & 0o777), ([], 0o700))
        (self.d / "calls").unlink()
        j = run()
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
        c, = [c for c in self.calls() if "fv_batch.py --runs" in c]
        self.assertEqual(c, f"-I -B {pw}/code/nd-unfolding/few_vars/fv_batch.py --runs {pw}/run/runs.tsv --select first --part 0/1 --out {pw}/run --store {store} --lanes 8 --last-start 600")
        made = (pw / "run/runs.tsv").read_text()
        self.assertEqual(made, self.made["runs-gibuu.tsv"].replace("@CLONE@", f"{pw}/code"))
        paths = [x[1:] for r in table(made) for x in json.loads(r["shared"]) if x[0] == "--ratio"]
        self.assertEqual(paths, [list(MG.OLD), [f"{pw}/code/{MG.PK}gibuu-corrected.json", SUM]] * 2)
        self.assertEqual(hashlib.sha256(Path(paths[1][0]).read_bytes()).hexdigest(), SUM)
        self.assertIn(f"{hashlib.sha256(made.encode()).hexdigest()}  runs.tsv\n", (pw / "run/log/part-0/SHA256SUMS").read_text())
        self.assertEqual([(pw / f"run/log/{x}-0").exists() for x in ("DONE", "STOP")], [True, False])
        for x in ("out", "err"):
            (pw / f"logs/job-0.{x}").write_text("x\n")
        again = run()
        self.assertEqual((again.returncode, "has been started before" in again.stdout), (2, True))
        f = self.sh(T.subst(self.made["fetch_remote.sh"], (f"\nP={T.PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name)
        self.assertEqual(f.returncode, 0, f.stdout[-2000:] + f.stderr)
        out, home = self.d / "s.out", self.d / "home"
        out.write_text(f.stdout)
        u = subprocess.run([sys.executable, "-I", "-B", str(PKG.parent / "unpack.py"), str(out), str(home), "1"], capture_output=True, text=True)
        self.assertEqual(u.returncode, 0, u.stderr)
        self.assertEqual({p.name: p.read_text() for p in home.iterdir()}, {"part-0.tsv": "table 0\n", "part-0.tar": "archive 0\n"})
        (self.d / "bin/squeue").write_text(f"#!/bin/bash\n{T.STANDINS['squeue']}\n")
        self.assertIn("STOP this test's job has already started", self.sh(self.script(), "submit").stdout)

    def test_nothing_is_submitted_without_the_corrected_ratio(self):
        src = self.script(self.empty["submit_remote.sh"]).replace(f"\nC={self.c} ", f"\nC={self.c_empty} ")
        for s in (src, T.subst(self.script(), (f"\nRATIOSUM={SUM}\n", f"\nRATIOSUM={MG.OLD[1]}\n")), T.subst(self.script(), (f"\nRATIOSUM={SUM}\n", "\nRATIOSUM=\n"))):
            self.stops("the corrected ratio isn't in the package yet", src=s)
            self.assertEqual((self.runs(), self.calls()), ([], []))                       # before it looks at anything or writes anything

    def other(self, *changes):
        """The login script as reviewed, but the commit it names holds other files."""
        files = {"runs-gibuu.tsv": self.made["runs-gibuu.tsv"], "sbatch_gibuu.sh": self.made["sbatch_gibuu.sh"], "gibuu-corrected.json": MADE.decode()}
        for name, a, b in changes:
            self.assertIn(a, files[name])
            files[name] = files[name].replace(a, b)
        c = self.commit(files)
        self.addCleanup(self.commit, {"runs-gibuu.tsv": self.made["runs-gibuu.tsv"], "sbatch_gibuu.sh": self.made["sbatch_gibuu.sh"], "gibuu-corrected.json": MADE.decode()})
        return T.subst(self.script(), (f"\nC={self.c} ", f"\nC={c} ")), files

    def test_another_list_ratio_or_job_in_the_clone_is_not_submitted(self):
        """compute-prep's three cases, and a job script that isn't the reviewed one. The commit is clean each time."""
        false = hashlib.sha256(b"false\n").hexdigest()
        rows = self.made["runs-gibuu.tsv"].splitlines()
        muon = rows[4], rows[4].replace(SUM, MG.OLD[1]).replace("@CLONE@/" + MG.PK + "gibuu-corrected.json", MG.OLD[0])
        ratio = ("gibuu-corrected.json", MADE.decode(), "false\n")
        for what, changes in {"the ratio's bytes": [ratio], "the old ratio in the muon row": [("runs-gibuu.tsv", *muon)], "ratio and list together": [ratio, ("runs-gibuu.tsv", SUM, false)],
                              "the job": [("sbatch_gibuu.sh", "--lanes 8", "--lanes 9")]}.items():
            with self.subTest(what):
                self.stops("after the checkout: the list, the corrected ratio or the job isn't the reviewed one", src=self.other(*changes)[0])

    def test_the_four_rows_are_looked_at_too(self):
        """Even if the sum of the list were made from a wrong list."""
        rows = self.made["runs-gibuu.tsv"].splitlines()
        for i, sums in ((4, (SUM, MG.OLD[1])), (2, (SUM, MG.OLD[1])), (1, (MG.OLD[1], SUM))):
            src, files = self.other(("runs-gibuu.tsv", rows[i], rows[i].replace(*sums)))
            old, new = (hashlib.sha256(x.encode()).hexdigest() for x in (self.made["runs-gibuu.tsv"], files["runs-gibuu.tsv"]))
            self.stops("after the checkout: the four runs don't have the old and the corrected ratio in turn", src=T.subst(src, (f"\nLISTSUM={old}\n", f"\nLISTSUM={new}\n")))

    def test_a_folder_that_is_there_stays_as_it_is(self):
        """The new folder on scratch is made alone and first: if it exists, nothing is written into it and nothing in the project space."""
        self.clear()
        fixed = T.subst(self.script(), ("$(date -u +%Y%m%dT%H%M%SZ); W=", "20270103T000000Z; W="))
        there = self.ps / "fv2d-gibuu-20270103T000000Z"
        there.mkdir()
        (there / "x").write_text("x")
        self.stops("could not make ", keep=True, src=fixed)
        self.assertEqual(([p.name for p in there.rglob("*")], list((self.d / "cfs/unfold2d").iterdir())), (["x"], []))

    def test_the_pinned_commit_is_compared_when_the_files_are_written(self):
        if ZERO:
            self.skipTest("nothing is pinned yet")
        with mock.patch.object(MG, "scripts", lambda: {**self.whole_text, "runs-gibuu.tsv": self.whole_text["runs-gibuu.tsv"] + "x"}), self.assertRaisesRegex(SystemExit, "pinned commit isn't the one here"):
            MG.files(T.REPO)

    def test_the_login_step_refuses_or_stops(self):
        for n in ("cov2d_x", "small139_x", "purity139", "met_main", "fv2d_gibuu"):
            self.stops(f"a job {n.split('_x')[0].replace('met_main', 'met_')}* is queued", SQ=n)
        self.stops("iris: 1 node-h is above half", USED="3999")
        self.stops("job 777 is not a held array 0-0", cancelled="scancel 777", TASKS="0-1")
        self.stops("job 777 does not show TimeLimit=01:00:00", cancelled="scancel 777", TLIM="02:00:00")
        self.stops("sbatch failed", cancelled="scancel -u josephrb -n fv2d_gibuu", SBRC="1", SBOUT="")
        for x in ("NTEST2", "NTEST3"):
            self.stops("the tests did not pass", **{x: "3"})
        self.ratio.unlink()
        self.stops("no input ")

    def test_the_project_space_comes_first(self):
        """Without the folder that has to stay, or if the new one is there already, nothing is written anywhere."""
        self.clear()
        (self.d / "cfs/unfold2d").rmdir()
        self.stops("no ", keep=True)
        self.assertEqual(self.runs(), [])
        (self.d / "cfs/unfold2d").mkdir()
        fixed = T.subst(self.script(), ("$(date -u +%Y%m%dT%H%M%SZ); W=", "20270103T000000Z; W="))
        (self.d / "cfs/unfold2d/fv2d-gibuu-20270103T000000Z").mkdir()
        self.stops("no ", keep=True, src=fixed)
        self.assertEqual(self.runs(), [])

    def test_the_jobs_that_may_wait_beside_it(self):
        """cov2d, 1 January 2027: main of the coverage test and step A may be in the queue, at the login step and when the job starts."""
        both = "fv2d_covermain\nstepa_tables"
        _, pw, _, run = self.started(SQ=both)
        j = run(SQ=both)
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr)

    def test_the_job_refuses_or_stops(self):
        _, pw, _, run = self.started()
        for k, (why, env, n) in enumerate((("this job is [fv2d_rest]", {"ME": "fv2d_rest"}, 0), ("a job purity139* is queued", {"SQ": "purity139"}, 0), ("the Python is not", {"VERS": "python 3.9"}, 0),
                                           ("not all runs of part 3 passed", {"BADPART": "3"}, 1), ("the list", {}, 0))):
            (self.d / "calls").write_text("")
            j = run(k, **env)
            self.assertEqual((j.returncode, f"STOP {why}" in j.stdout), (2, True), why + j.stdout + j.stderr)
            self.assertEqual(len([c for c in self.calls() if "fv_batch.py --runs" in c]), n, why)
            self.assertEqual([(pw / f"run/log/{x}-{k}").exists() for x in ("DONE", "STOP")], [False, True])
        (pw / "code/x").write_text("x")
        self.assertIn("not clean", run(9).stdout)

    def test_the_files_here_are_the_generators(self):
        for name, body in self.whole.items():
            self.assertEqual((PKG / name).read_bytes(), body, name)
        self.assertEqual((PKG / "gibuu-corrected.json").exists(), MG.READY)
        p = PKG / "connect_fv2d_gibuu.sh"
        self.assertEqual(p.exists(), not ZERO)
        if not ZERO:
            text = p.read_text()
            self.assertEqual((PKG / re.search(r"\nREPOROOT=\$HERE/(\S+)\n", text)[1]).resolve(), PKG.parents[7])
            for x in ("STOPFILE", "^fv2d-gibuu-[0-9]", *(T.MK.sha(self.whole[f"{f}_remote.sh"]) for f in ("submit", "fetch"))):
                self.assertIn(x, text)
            subprocess.run(["bash", "-n", str(p)], check=True)
        for f in ("sbatch_gibuu.sh", "submit_remote.sh", "fetch_remote.sh"):
            subprocess.run(["bash", "-n", str(PKG / f)], check=True)

    def test_what_changes_when_the_corrected_ratio_comes(self):
        """Its file and its sum in two rows of the list; in the login step its name in the clone's list of files, its sum and the list's. Nothing else."""
        self.assertEqual({k for k in self.made if self.made[k] != self.empty[k]}, {"runs-gibuu.tsv", "submit_remote.sh"})
        a, b = (x["submit_remote.sh"].splitlines() for x in (self.empty, self.made))
        new = hashlib.sha256(self.made["runs-gibuu.tsv"].encode()).hexdigest()
        self.assertEqual([x for x in b if x not in a], [MG.PK + "gibuu-corrected.json", f"RATIOSUM={SUM}", f"LISTSUM={new}"])
        self.assertEqual(len(b), len(a) + 1)
        a, b = (x["runs-gibuu.tsv"].splitlines() for x in (self.empty, self.made))
        self.assertEqual([i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y], [2, 4])

    def test_every_project_module_is_in_the_clone(self):
        read = lambda f: (self.repo / f).read_text()
        self.assertEqual(len(self.list), len(set(self.list)))
        out = {x for x in T.not_listed(self.list, read, Path(T.REPO)) if "/" not in x[1] or x[0].endswith(".sh")}
        self.assertEqual(out - {(f, m) for f, m in out if m in ("scipy", "uproot")}, T.UNUSED)
        self.assertEqual({r["writer"] for r in table(self.made["runs-gibuu.tsv"])}, {"pvl_unfold"})
        self.assertIn("nd-unfolding/pv-ladder/pvl_unfold.py", self.list)

    def test_the_programs_tests_find_all_their_files(self):
        """The clone on scratch holds only the listed files: each test file must import from them alone."""
        py = os.environ.get("FV_PY")
        if not py:
            self.skipTest("FV_PY names no Python with lightgbm and ROOT")
        _, pw = self.submitted()
        for f, n in re.findall(r"(\S+\.py):(\d+)", re.search(r"\n  for t in (.*); do\n", self.made["submit_remote.sh"])[1]):
            r = subprocess.run([py, "-I", "-B", str(pw / "code/nd-unfolding" / f)], capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "1"})
            self.assertEqual((r.returncode, f"Ran {n} tests " in r.stderr, r.stderr.splitlines()[-1]), (0, True, "OK"), r.stderr[-2500:])


for name in [n for n in dir(T.Launch) if n.startswith("test_") and n not in Gibuu.__dict__]:
    setattr(Gibuu, name, None)                                                     # ../test_launch.py runs its own
del name


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(Gibuu)


if __name__ == "__main__":
    unittest.main()
