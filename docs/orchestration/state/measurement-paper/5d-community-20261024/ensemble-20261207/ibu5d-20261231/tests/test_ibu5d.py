#!/usr/bin/env python3
"""Tests of this package's scripts. Local: no NERSC, no real input, no unfolding.   python3 -B tests/test_ibu5d.py

The login script runs for real on a made-up scratch with stand-in Slurm commands and a made-up repository with the listed files; then the job from that clone, with a
stand-in for the programs; then the fetch and the unpacking."""
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
ROOT = PKG.parents[6]
sys.path[:0] = [str(PKG), str(PKG.parent / "unfold2d-20261226")]
import mk_ibu5d as MK  # noqa: E402
import test_launch as TL  # noqa: E402

PS, GIT, subst = TL.PS, TL.GIT, TL.subst
# did.py's main() imports these and reads config.json, and fv_member.py part_replica.py only for a run with --vary; IBU calls neither. scipy is a package.
NOT_CALLED = {("docs/orchestration/state/next-preparation-20261009/d-id/did.py", x) for x in ("s5p_converge", "s5c_coverage", "s5e_geometry", "scipy", "docs/orchestration/state/next-preparation-20261009/d-id/config.json")} \
    | {("nd-unfolding/few_vars/fv_member.py", x) for x in ("part_replica", "nd-unfolding/one_program/part_replica.py")}
MCFS, MAPSUM = TL.MCFS, "a1" * 32
NAMES = {s: ["part-0.tsv", "part-0.tar", "results.tar", f"part-replicas-{MK.STEPS[s][2]}.tsv", f"part-replicas-{MK.STEPS[s][2]}.tar"] for s in MK.STEPS}
STANDINS = {**{k: v for k, v in TL.STANDINS.items() if k not in ("scontrol", "python3", "squeue", "srun")},
    "squeue": 'case "$*" in *" -j "*) echo "${ME:-ibu5d_trial}" ;; *) echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi ;; esac',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 ArrayTaskId=${TASKS:-0} JobName=$NAME Account=m5425 TimeLimit=${TLIM:-$LIMIT} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"',
    "python3": '''case "$*" in
  *"import flux_universe"*) exit "${FLUXRC:-0}" ;;
  *test_ibu5_data.py*) [ -z "${LITTER:-}" ] || echo x > "$(dirname "$3")/litter.txt"; echo "Ran ${NTEST:-13} tests in 1s"; echo "${TOUT:-OK}"; exit "${TRC:-0}" ;;
  *test_paired_replica.py*) echo "Ran 8 tests in 1s"; echo OK ;;
  *test_fv_batch.py*) echo "Ran 10 tests in 1s"; echo OK ;;
  *"import sys, numpy, lightgbm, ROOT"*) echo "${VERS:-''' + TL.VERS + '''}" ;;
  *"fv_batch.py --runs "*) echo "$* threads=${OMP_NUM_THREADS:-unset}" >> "$T/calls"; while [ $# -gt 0 ]; do case "$1" in --store) m=$2 ;; --out) o=$2 ;; esac; shift; done
    mkdir "$m/weight"; echo result > "$m/weight/a.w.npz"; echo table > "$o/part-0.tsv"; [ -n "${NOTAR:-}" ] || echo archive > "$o/part-0.tar"; exit "${BATCHRC:-0}" ;;
  *"ibu5_data.py replicas "*) echo "$*" >> "$T/calls"; while [ $# -gt 0 ]; do case "$1" in --numbers) n=$2 ;; --out) o=$2 ;; esac; shift; done
    echo rtable > "$o/part-replicas-$n.tsv"; echo rarchive > "$o/part-replicas-$n.tar"; exit "${REPRC:-0}" ;;
  *) exec "$PY" "$@" ;;
esac'''}


class Package(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        cls.listed = {s: re.search(r'\nFILES="([^"]*)"\n', MK.submit(s))[1].split() for s in MK.STEPS}
        cls.repo = cls.base / "repo"
        for f in cls.listed["trial"]:
            (cls.repo / f).parent.mkdir(parents=True, exist_ok=True)
            here = ROOT / f                                     # before the commit is pinned: this checkout's; afterwards the pinned bytes
            (cls.repo / f).write_bytes(here.read_bytes() if MK.C == "0" * 40 and here.exists() else
                                       subprocess.run([GIT, "-C", str(ROOT), "cat-file", "blob", f"{'HEAD' if MK.C == '0' * 40 else MK.C}:{f}"], capture_output=True, check=True).stdout)
        (cls.repo / "not-listed.txt").write_text("the clone must not hold this file\n")
        (cls.repo / ".gitignore").write_text("__pycache__/\n")
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run([GIT, "-C", str(cls.repo), "-c", "core.hooksPath=/dev/null", *a], check=True)
        cls.c = subprocess.run([GIT, "-C", str(cls.repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        self.ps, self.shm = self.d / "ps", self.d / "shm"
        for x in (self.ps, self.shm, self.d / "bin"):
            x.mkdir()
        for f in TL.IN:
            (self.ps / f).parent.mkdir(parents=True, exist_ok=True)
            (self.ps / f).write_text("made up")
        m = self.ps / "missmap-20261227T000000Z/run"
        (m / "log").mkdir(parents=True)
        (m / "log/DONE").write_text("x")
        there = self.d / "cfs/missmap-20261227T000000Z"
        there.mkdir(parents=True)
        (there / "miss_map.npz").write_text("map")
        (m / "report.json").write_text(json.dumps({"passed": True, "sha256": {"miss_map.npz": MAPSUM}}))
        (m / "log/SHA256SUMS").write_text(f"{MAPSUM}  {there}/miss_map.npz\n")
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)

    def sh(self, src, *argv, step="trial", **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "OMP_", "MKL_", "OPENBLAS_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), "PY": sys.executable, "NAME": f"ibu5d_{step}", "LIMIT": MK.STEPS[step][3], **env})

    def submit(self, step="trial", src=None, **env):
        text = re.sub(r"\nC=\S+ ", f"\nC={self.c} ", subst(src or MK.submit(step), (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                                                          (f"\nMCFS={MCFS} ", f"\nMCFS={self.d}/cfs "), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n")))
        return self.sh(f"echo $$ > {self.d}/pid\n" + text, "submit", step=step, **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def folder(self, step="trial"):
        pw, = self.ps.glob(f"ibu5d-{step}-*")
        return pw

    def job(self, pw, step="trial", **env):
        src = subst((pw / "code" / MK.E / "ibu5d-20261231/sbatch_ibu5d.sh").read_text(), ("\nSHM=/dev/shm; ", f"\nSHM={self.shm}; "))
        line = self.calls()[0]
        argv = line[line.index("sbatch_ibu5d.sh ") + len("sbatch_ibu5d.sh "):].split()
        (self.d / "calls").unlink()
        return self.sh(src, *argv, step=step, SLURM_JOB_ID="777", SLURM_ARRAY_TASK_ID="0", ME=f"ibu5d_{step}", **env)

    def fetch(self, pw, step="trial"):
        return self.sh(subst(MK.fetch(step), (f"\nP={PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name, step=step)

    def test_from_the_submit_to_the_files_at_home(self):
        for step in MK.STEPS:
            with self.subTest(step):
                select, numbers, limit, last = MK.STEPS[step][1:5]
                r = self.submit(step)
                self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-1500:])
                pw, c = self.folder(step), self.calls()
                self.assertEqual((len(c), c[1]), (2, "release 777"))
                for x in ("--hold", "--array=0 ", "-A m5425", "-C cpu", "-N 1", "-q regular", f"-t {limit}", f"-J ibu5d_{step}", f"sbatch_ibu5d.sh {pw}/code {self.c} {pw}/run {select} {numbers} {last} {self.d}/cfs/missmap-20261227T000000Z/miss_map.npz {MAPSUM}"):
                    self.assertIn(x, c[0])
                self.assertIn(f"777|ibu5d_{step}|PENDING\njob 777 ibu5d_{step} regular {limit} array=0 -\nSUBMITTED job=777 PW={pw}\n", r.stdout)
                self.assertFalse((pw / "code/not-listed.txt").exists())
                j = self.job(pw, step)
                self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
                a, b = self.calls()
                self.assertRegex(a, rf"fv_batch\.py --runs {pw}/code/\S+/ibu5d-20261231/variations\.tsv --select {select} --part 0/1 --out {pw}/run --store {self.shm}/ibu5d-store\.\w+ --lanes 16 --last-start {last} ")
                self.assertRegex(a, rf"--map-sha256 {MAPSUM} --member {pw}/code/nd-unfolding/ibu_5d/ibu5_data\.py --launcher-json \[.*\] threads=1$")
                self.assertRegex(b, rf"ibu5_data\.py replicas --runs {pw}/code/\S+/unfold2d-20261226/runs\.tsv --numbers {numbers} --workers 48 --out {pw}/run$")
                self.assertEqual(list(self.shm.iterdir()), [])                       # the results' folder in memory is gone, and they are in the archive
                with tarfile.open(pw / "run/results.tar") as t:
                    self.assertIn("./weight/a.w.npz", t.getnames())
                self.assertTrue((pw / "run/log/DONE-0").exists())
                again = self.sh((pw / "code" / MK.E / "ibu5d-20261231/sbatch_ibu5d.sh").read_text(), str(pw / "code"), self.c, str(pw / "run"), select, numbers, last.__str__(), "m", "s", SLURM_JOB_ID="777", SLURM_ARRAY_TASK_ID="0")
                self.assertIn("a run is never continued", again.stdout)
                self.assertIn("STOP this test's job has already started", self.submit(step).stdout)
                for x in ("out", "err"):
                    (pw / f"logs/job-0.{x}").write_text("log\n")
                (pw / "run/log/STOP-0").unlink()
                f = self.fetch(pw, step)
                self.assertEqual(f.returncode, 0, f.stdout[-1500:] + f.stderr)
                self.unpacked(f.stdout, pw, step)
                (self.d / "calls").unlink(missing_ok=True)

    def unpacked(self, text, pw, step):
        out, run = self.d / "s.out", lambda to: subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack_ibu5d.py"), str(self.d / "s.out"), str(self.d / to)], capture_output=True, text=True)
        out.write_text(text)
        r = run(f"home-{step}")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual({p.name: p.read_bytes() for p in (self.d / f"home-{step}").iterdir()}, {n: (pw / "run" / n).read_bytes() for n in NAMES[step]})
        self.assertNotEqual(run(f"home-{step}").returncode, 0)                       # an existing folder
        i = text.index("== base64 run/results.tar")
        k = text.index("\n", i) + 1
        for bad in (text[:k] + ("A" if text[k] != "A" else "B") + text[k + 1:], text[:i]):      # a changed byte; a cut output
            out.write_text(bad)
            r = run("bad")
            self.assertIn("STOP", r.stderr)
            self.assertFalse((self.d / "bad").exists())
        (pw / "run/results.tar").unlink()
        f = self.fetch(pw, step)
        self.assertEqual(f.returncode, 3)
        out.write_text(f.stdout)
        r = run(f"some-{step}")
        self.assertEqual((r.returncode, "MISSING run/results.tar" in r.stdout), (1, True))

    def test_main_needs_the_trial(self):
        self.assertIn("STOP the step before this one, trial, is done 0 times, not once", self.submit("main").stdout)
        self.assertEqual(self.calls(), [])
        (self.ps / "ibu5d-trial-20270107T000000Z/run/log").mkdir(parents=True)
        (self.ps / "ibu5d-trial-20270107T000000Z/run/log/DONE-0").write_text("x")
        self.assertIn("SUBMITTED", self.submit("main").stdout)

    def test_what_stops_the_login(self):
        for name in ("small139", "purity139", "cov2d_x", "met_main", "ll5d139_own", "ibu2d_part1", "cover139_main", "ibu5d_main"):
            self.assertRegex(self.submit(SQ=name).stdout, r"STOP a job \w+\* is queued")
        self.assertIn("STOP a cov2d job is unended", self.submit(SA="9|cov2d_a|RUNNING\n").stdout)
        self.assertIn("STOP iris: 0.5 node-h is above half", self.submit(USED="3999.5").stdout)
        self.assertIn("STOP with this run, scratch would be above", self.submit(NFILES="9199751").stdout)
        self.assertEqual((self.calls(), list(self.ps.glob("ibu5d-*"))), ([], []))
        for env, why in (({"TRC": "1"}, "the tests did not pass"), ({"NTEST": "11"}, "the tests did not pass"), ({"TOUT": "OK (skipped=1)"}, "the tests did not pass"), ({"FLUXRC": "1"}, "the tests did not pass"),
                         ({"LITTER": "1"}, "after the tests: the clone is not clean"), ({"SQ2": "small139"}, "a job small139* is queued")):
            (self.d / "asked").unlink(missing_ok=True)
            self.assertIn(f"STOP {why}", self.submit(**env).stdout)
            self.assertEqual(self.calls(), [])
            shutil.rmtree(self.folder())
        for env, why in (({"TASKS": "0-2"}, "is not one held regular CPU node"), ({"NN": "2"}, "is not one held regular CPU node"), ({"WHY": "Priority"}, "is not one held regular CPU node"),
                         ({"TLIM": "02:00:00"}, "does not show TimeLimit=00:30:00"), ({"RELRC": "1"}, "release 777"), ({"SIG": "1"}, "signal")):
            self.assertRegex(self.submit(**env).stdout, f"STOP .*{why}")
            self.assertEqual(self.calls()[-1], "scancel 777")
            shutil.rmtree(self.folder())
        self.assertEqual(list(self.shm.iterdir()), [])

    def stopped(self, why, both=True, **env):
        self.assertIn("SUBMITTED", self.submit().stdout)
        pw = self.folder()
        j = self.job(pw, **env)
        self.assertEqual((j.returncode, (pw / "run/log/DONE-0").exists()), (2, False), j.stdout)
        self.assertIn(why, (pw / "run/log/STOP-0").read_text())
        self.assertEqual(len(self.calls()), 2 if both else 0)
        self.assertEqual(list(self.shm.iterdir()), [])
        shutil.rmtree(pw)
        (self.d / "calls").unlink(missing_ok=True)

    def test_what_stops_the_job(self):
        self.stopped("not all variations passed", BATCHRC="1")                       # and the replicas are made all the same
        self.stopped("not all replicas passed, see part-replicas-1-3.tsv", REPRC="1")
        self.stopped("checksums", NOTAR="1")
        self.stopped("the Python is not version 2's", both=False, VERS="python 3.12")
        self.stopped("a job met_* is queued", both=False, SQ="met_main")
        self.stopped("a job ll5d139* is queued", both=False, SQ="ll5d139_own")
        self.assertIn("SUBMITTED", self.submit().stdout)
        (self.folder() / "code/nd-unfolding/ibu_5d/ibu5_data.py").write_text("changed")
        self.assertIn("not clean", self.job(self.folder()).stdout)

    def test_the_clone_has_what_the_programs_need(self):
        read = lambda f: (self.repo / f).read_text()  # noqa: E731
        files = [f for f in self.listed["trial"] if f not in MK.PROGRAMS]                # the others: the next test
        self.assertEqual(self.listed["trial"], self.listed["main"])
        self.assertEqual(len(set(files)), len(files))
        self.assertFalse([f for f in self.listed["trial"] if "choice" in f])          # the file with the choice stays at home
        needs = TL.not_listed(files, read, ROOT) - TL.UNUSED - NOT_CALLED - {(MK.E + "ibu5d-20261231/sbatch_ibu5d.sh", MK.E.rstrip("/"))}
        for x in re.findall(r"\$E/([\w./-]+)", read(MK.E + "ibu5d-20261231/sbatch_ibu5d.sh")):
            self.assertIn(MK.E + x, files)
        needs = {(f, x) for f, x in needs if x not in MK.PROGRAMS}
        self.assertEqual(needs, set(), needs)

    def test_the_programs_run_with_the_listed_files_alone(self):
        clone = self.d / "clone"
        shutil.copytree(self.repo, clone, ignore=shutil.ignore_patterns(".git"))
        r = subprocess.run([sys.executable, "-I", "-B", str(clone / "nd-unfolding/ibu_5d/test_ibu5_data.py")], capture_output=True, text=True, timeout=280,
                           env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        self.assertRegex(r.stderr, rf"Ran {MK.N_TESTS} tests in \S+\n\nOK\n$")
        self.assertEqual([str(p) for p in clone.rglob("__pycache__")], [])

    def test_the_list_of_the_variations(self):
        rows = [x.split("\t") for x in MK.variations().splitlines()]
        kinds = [r[1] for r in rows[1:]]
        self.assertEqual({k: kinds.count(k) for k in set(kinds)}, {"weight": 167, "detector-weight": 8, "shifted": 10, "response": 8, "generator": 4, "period": 3})
        self.assertEqual(sorted(r[1] for r in rows[1:] if r[2] == "1"), sorted(set(kinds)))        # the trial has one of each kind
        old = {x.split("\t")[0]: x.split("\t") for x in MK.MK2.variations().splitlines()[1:]}
        listed = {}                                                                                # version 2's files in five observables, from the list of the copies
        for x in (PKG.parent / "inputs-copy-20261227/files.tsv").read_text().splitlines()[1:]:
            listed["/pscratch/sd/j/josephrb/" + x.split("\t")[2]] = x.split("\t")[4]
        whole, parts = 32846302, {"PA": 16792616, "PB": 10223136, "PC": 5830550}                   # the files' own receipts of version 2 ("rows_signal"); the files in two observables hold 2801, 1428, 866 and 507 more
        used = set()
        for r in rows[1:]:
            o, name = old[r[0]], re.sub(r"^(lat|mp1s1|5b)_|_b-_j-$", "", r[0])
            self.assertEqual((r[3], r[4], r[5:8], r[9], r[11]), (o[3], "pt,pz,eavail,q3,W", o[5:8], o[9], o[11]), r[0])          # writer, own weights and arguments are the 2D list's
            if r[1] in ("shifted", "response", "period"):
                (_, npz, a), (_, bkg, b) = json.loads(r[8])
                self.assertEqual((listed[npz], listed[bkg]), (a, b))
                self.assertRegex(npz, rf"/(lat|mp1|b5)_{name}_v2\.npz$")
                self.assertRegex(bkg, rf"/lat_{name}_bkg\.npz$")
                used |= {npz, bkg}
                self.assertEqual(json.loads(r[10]), {"rows": parts.get(name, whole)}, r[0])
            else:
                self.assertEqual((r[8], r[10]), (o[8], o[10]), r[0])
        self.assertEqual(len(used), 42)
        self.assertEqual({k for k in ("em", "meson", "other", "proton", "xtalk", "zero") for r in rows[1:] if f"_{k}_" in r[0]}, {"em", "meson", "other", "proton"})

    def test_the_files_are_the_generators_and_the_launcher_is_omnifolds(self):
        for name, text in MK.files().items():
            self.assertEqual((PKG / name).read_text(), text, name)
        old = (MK.MK2.OF / "rest/connect_fv2d_rest.sh").read_text().splitlines()
        for step in MK.STEPS:
            new = MK.connect(step, "a", "b").replace(f"connect_ibu5d_{step}", "connect_fv2d_rest").replace(f"ibu5d-{step}", "fv2d-rest").splitlines()
            other = [b[:7] for a, b in zip(old, new, strict=True) if a != b]
            self.assertEqual(other, ["# Binne", "# by mk", "OUTROOT", "SL_SHA=", "SF_SHA="])
            self.assertEqual((PKG / step / "../../../../../../../..").resolve(), ROOT)
            self.assertEqual((PKG / step / f"connect_ibu5d_{step}.sh").exists(), MK.C != "0" * 40)


if __name__ == "__main__":
    unittest.main()
