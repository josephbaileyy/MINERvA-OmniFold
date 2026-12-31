#!/usr/bin/env python3
"""Tests of this package's scripts. Local: no NERSC, no real input, no unfolding.   python3 -B tests/test_cover139.py [Class ...]

The login script runs for real on a made-up scratch with stand-in Slurm commands and a made-up repository with the listed files; then the job from that clone on made-up nodes, with a stand-in for
run_cover139.py (which has its own tests); then the fetch and the unpacking."""
import hashlib
import io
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
import mk_cover139 as MK  # noqa: E402
import test_launch as TL  # noqa: E402

PS, GIT, subst = TL.PS, TL.GIT, TL.subst
VERS = "python 3.11.14 numpy 1.26.4 scipy 1.16.3"
#: files that no command names: the tunes' ratios, and the true events' weights of version 2's six GEANT variations in the bank (LL5D's reference is made from them)
OTHERS = {f"PREP/bridged/genie_v3_{t}.json" for t in ("g18", "ar23")} | {f"BANK/GEANT_{x}_{i}_tdw.npy" for x in ("Neutron", "Pion", "Proton") for i in (0, 1)}
#: lines of the 2D package's launcher that this one changes, by their beginning
CHANGED = ["# Binned I", "# by mk_ib", "# submit m", '< "$script', "OUTROOT=/U", "PWN=$4; FL", 'RCMD="exec']
#: what each part makes here: repeats on the other node, as run_cover139.py deals them
MADE = {("trial", 0): ["main/a.npz"], ("main", 0): ["main/b.npz", "again/a.npz", "again/c.npz"], ("main", 1): ["main/c.npz", "again/b.npz", "own/b.npz"]}
DRIVER = '''import hashlib, os, sys, tarfile
from pathlib import Path
step, k, node, out = sys.argv[1], sys.argv[3], Path(sys.argv[5]), Path(sys.argv[7])
made, rows = eval(os.environ["MADE"])[(step, int(k))], []
for n in made:
    (node / n).parent.mkdir(exist_ok=True); (node / n).write_text(f"{step} {n}")
    rows.append(f"{n}\\t{hashlib.sha256((node / n).read_bytes()).hexdigest()}\\t{(node / n).stat().st_size}\\n")
(out / f"part-{k}.tsv").write_text("".join(sorted(rows))); (out / f"node-{k}.txt").write_text(os.environ["NODE"] + "\\n")
(out / f"processes-{k}").mkdir(); (out / f"processes-{k}/000-main.log").write_text("a process's log\\n")
with tarfile.open(out / f"part-{k}.tar", "x:") as t:
    for f in (f"part-{k}.tsv", f"node-{k}.txt"): t.add(out / f, arcname=f)
    for n in sorted(made): t.add(node / n, arcname=n)
print(f"FILES {len(made)} of {len(made)}, 0.0 MB; part-{k}.tar sha256={hashlib.sha256((out / f'part-{k}.tar').read_bytes()).hexdigest()}")
rc = int(os.environ.get(f"DRC{k}", 0))
if not rc: print(f"DONE {step} part {k}")
sys.exit(rc)
'''
STANDINS = {**{k: v for k, v in TL.STANDINS.items() if k not in ("scontrol", "python3", "squeue", "srun", "hostname", "sacct")},
    "sacct": 'case "$*" in *"State,ExitCode"*Start*) echo "777|the whole record" ;; *State,ExitCode*) echo "${STATE:-COMPLETED|0:0}" ;; *) printf "%s" "${SA:-}" ;; esac',
    "squeue": 'case "$*" in *" -j "*) echo "${ME:-cover139_trial}" ;; *"%A"*) echo "${RUNNING:-1}" ;; *) echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi ;; esac',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 ArrayTaskId=${TASKS:-0} JobName=$NAME Account=m5425 TimeLimit=${TLIM:-$LIMIT} QOS=${QOS:-regular_1} NumNodes=${NN:-$NODES} JobState=PENDING Reason=${WHY:-JobHeldUser} x"',
    "hostname": 'echo "nid00000${SLURM_PROCID:-9}"',
    "srun": '''echo "$*" >> "$T/calls"; n=$4; for a in "$@"; do case "$a" in --output=*) o=${a#*=} ;; --error=*) e=${a#*=} ;; esac; done
while [ "$1" != bash ]; do shift; done; rc=0
for ((i = 0; i < n; i++)); do j=$((i + ${FIRST:-1})); [ -z "${SAME:-}" ] || j=$SAME; SLURM_PROCID=$i NODE=nid00000$j "$@" > "${o/\\%t/$i}" 2> "${e/\\%t/$i}" || rc=$?; done; exit $rc''',
    "python3": '''case "$*" in
  *"import flux_universe"*) exit "${FLUXRC:-0}" ;;
  *test_ibu_cover139.py*) [ -z "${LITTER:-}" ] || echo x > "$(dirname "$3")/litter.txt"; echo "Ran ${NTEST:-20} tests in 1s"; echo "${TOUT:-OK}"; exit "${TRC:-0}" ;;
  *test_run_cover139.py*) echo "Ran ${NTEST2:-15} tests in 1s"; echo OK ;;
  *"import sys, numpy, scipy"*) echo "${VERS:-''' + VERS + '''}" ;;
  *"run_cover139.py "*) echo "$* threads=${OMP_NUM_THREADS:-unset}" >> "$T/calls"; shift 3; exec "$PY" -I -B "$T/driver.py" "$@" ;;
  *) exec "$PY" "$@" ;;
esac'''}


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        cls.listed = {s: re.search(r'\nFILES="([^"]*)"\n', MK.submit(s))[1].split() for s in MK.STEPS}
        cls.repo = cls.base / "repo"
        for f in cls.listed["trial"]:
            (cls.repo / f).parent.mkdir(parents=True, exist_ok=True)
            here = ROOT / f                                     # before the commit is pinned: this checkout's; afterwards the pinned bytes
            raw = here.read_bytes() if MK.C == "0" * 40 else subprocess.run([GIT, "-C", str(ROOT), "cat-file", "blob", f"{MK.C}:{f}"], capture_output=True, check=True).stdout
            (cls.repo / f).write_bytes(raw.replace(PS.encode(), str(cls.base / "ps").encode()) if f.endswith("cover139-20261231/reads.txt") else raw)
        (cls.repo / "not-listed.txt").write_text("the clone must not hold this file\n")
        (cls.repo / ".gitignore").write_text("__pycache__/\n")
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run([GIT, "-C", str(cls.repo), "-c", "core.hooksPath=/dev/null", *a], check=True)
        cls.c = subprocess.run([GIT, "-C", str(cls.repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def setUp(self):
        self.d, self.ps = Path(tempfile.mkdtemp(dir=self.base)), self.base / "ps"
        shutil.rmtree(self.ps, ignore_errors=True)
        self.shm = self.d / "shm"
        for x in (self.ps, self.shm, self.d / "bin"):
            x.mkdir()
        self.cfs = [p for p in (x.split("  ", 1)[1] for x in MK.reads().splitlines()) if not p.startswith(PS)]
        for x in (self.repo / MK.E / "cover139-20261231/reads.txt").read_text().splitlines():
            p = Path(x.split("  ", 1)[1])
            if str(p).startswith(str(self.ps)):
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("made up")
        (self.d / "driver.py").write_text(DRIVER)
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)

    def sh(self, src, *argv, step="trial", raw=False, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "OMP_", "MKL_", "OPENBLAS_"))}
        r = subprocess.run(["bash", "-s", *argv], input=src.encode(), capture_output=True, timeout=300,
                           env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), "PY": sys.executable, "NAME": f"cover139_{step}", "MADE": repr(MADE),
                                "NODES": "1-1" if step == "trial" else "2-2", "LIMIT": MK.STEPS[step][2], "NFILES": "9199000", "KIB": "19752000000", **env})
        r.stderr = r.stderr.decode()
        r.stdout = r.stdout if raw else r.stdout.decode()
        return r

    def submit(self, step="trial", src=None, **env):
        one, = self.cfs                                         # the map is on the project disk, which this machine doesn't have
        t = subst(src or MK.submit(step), (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"),
                  ('while read -r _ f; do [ -f "$f" ]', f'while read -r _ f; do [ "$f" = {one} ] && f={self.d}/bin/srun; [ -f "$f" ]'))
        return self.sh(f"echo $$ > {self.d}/pid\n" + re.sub(r"\nC=\S+ ", f"\nC={self.c} ", t), "submit", step=step, **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def folder(self, step="trial"):
        pw, = self.ps.glob(f"cover139-{step}-*")
        return pw

    def job(self, pw, step="trial", **env):
        """The job from the clone. Its copy for the nodes is the clone's too, with this machine's folder in memory."""
        line = self.calls()[0]
        argv = line[line.index("sbatch_cover139.sh ") + len("sbatch_cover139.sh "):].split()
        (self.d / "calls").unlink()
        there = self.d / "job.sh"
        there.write_text(subst((pw / "code" / MK.E / "cover139-20261231/sbatch_cover139.sh").read_text(), ("\nSHM=/dev/shm; ", f"\nSHM={self.shm}; "), ("; SELF=$D/" + MK.E + "cover139-20261231/sbatch_cover139.sh\n", f"; SELF={there}\n")))
        return self.sh(there.read_text(), *argv, step=step, SLURM_JOB_ID="777", SLURM_ARRAY_TASK_ID="0", **{"ME": f"cover139_{step}", "FIRST": "1" if step == "trial" else "2", **env})

    def fetch(self, pw, step="trial", src=None, **env):
        for x in ("out", "err"):
            (pw / f"logs/job-0.{x}").write_text("log\n")
        return self.sh(subst(src or MK.fetch(step), (f"\nP={PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name, step=step, raw=True, **env)


class Way(Case):
    def test_from_the_submit_to_the_files_at_home(self):
        closed = self.d / "closed"
        closed.mkdir(mode=0o700)
        for step, k, node1 in (("trial", 1, "none"), ("main", 2, "nid000001")):
            r = self.submit(step)
            self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-1500:])
            pw, c, (_, nodes, limit) = self.folder(step), self.calls(), MK.STEPS[step][:3]
            self.assertEqual((len(c), c[1]), (2, "release 777"))
            for x in ("--hold", "--array=0 ", "-A m5425", "-C cpu", f"-N {nodes} ", "--exclusive", "-q regular", f"-t {limit}", f"-J cover139_{step}", f"sbatch_cover139.sh {pw}/code {self.c} {pw}/run {step} {node1}"):
                self.assertIn(x, c[0])
            self.assertEqual("--exclude=nid000001" in c[0], step == "main")
            self.assertIn(f"777|cover139_{step}|PENDING\njob 777 cover139_{step} regular {limit} array=0 -\nSUBMITTED job=777 PW={pw}\n", r.stdout)
            self.assertIn("inputs there: 736", r.stdout)
            self.assertFalse((pw / "code/not-listed.txt").exists())
            j = self.job(pw, step)
            self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
            srun, *parts = self.calls()
            self.assertRegex(srun, rf"^-N {nodes} -n {nodes} --ntasks-per-node=1 .*--kill-on-bad-exit=0")
            self.assertEqual(len(parts), nodes)
            for i, p in enumerate(parts):
                self.assertRegex(p, rf"^-I -B {pw}/code/nd-unfolding/ibu_cover139/run_cover139\.py {step} --part {i} --node {self.shm}/cover139\.\w+ --out {pw}/run threads=4$")
            self.assertEqual(list(self.shm.iterdir()), [])
            self.assertTrue((pw / "run/log/DONE-0").exists())
            self.assertIn("STOP this test's job has already started", self.submit(step).stdout)
            (self.d / "calls").unlink()
            f = self.fetch(pw, step)
            self.assertEqual(f.returncode, 0, f.stderr[-1500:])
            self.assertIn("a process's log", f.stderr)
            self.home(closed, f, f"fetch-2027011{k}T000000Z", 0)
        got = {str(p.relative_to(closed / "products")): p.read_text() for p in (closed / "products").rglob("*.npz")}
        self.assertEqual(got, {n: f"{s} {n}" for (s, _), names in MADE.items() for n in names})
        self.assertEqual(json.loads((closed / "products/nodes.json").read_text())["again/a.npz"], "nid000002")

    def home(self, closed, f, name, rc, serr=None):
        (closed / name).mkdir(mode=0o700)
        (closed / name / "s.out").write_bytes(f.stdout)
        (self.d / "s.err").write_text(serr or f.stderr)
        code = f"import sys; sys.path.insert(0, {str(PKG)!r}); import unpack_cover139 as U; from pathlib import Path; sys.exit(U.main(sys.argv[1:], Path({str(closed)!r})))"
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, name, str(self.d / "s.err")], capture_output=True, text=True)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        return r.stdout

    def refused(self, why, out, err):
        closed = Path(tempfile.mkdtemp(dir=self.d))
        self.assertIn(why, self.home(closed, subprocess.CompletedProcess([], 0, out, err), "fetch-20270116T000000Z", 1))
        self.assertFalse((closed / "products").exists())

    def test_what_the_unpacking_refuses(self):
        self.submit()
        self.job(self.folder())
        f = self.fetch(self.folder())
        for i, (change, why) in enumerate(((lambda b, e: (b[:2000] + bytes([b[2000] ^ 1]) + b[2001:], e), "REFUSED"), (lambda b, e: (b, e.replace("LIST ", "LAST ")), "lists no archive"),
                                           (lambda b, e: (b, re.sub(r"(LIST \S+ sha256=).", r"\g<1>g", e)), "lists no archive"), (lambda b, e: (b"", e), "REFUSED"))):
            closed = self.d / f"closed{i}"
            closed.mkdir(mode=0o700)
            b, e = change(f.stdout, f.stderr)
            self.assertIn(why, self.home(closed, subprocess.CompletedProcess([], 0, b, e), "fetch-20270116T000000Z", 1))
            self.assertFalse((closed / "products").exists())
        whole = bytearray(f.stdout)
        with tarfile.open(fileobj=io.BytesIO(f.stdout)) as t:
            m, = t.getmembers()
            whole[m.offset_data + m.size - 1] ^= 1                # in the archive's empty end: only its sum shows it
        self.refused("is not the archive that the fetch listed", bytes(whole), f.stderr)
        self.refused("s.out lacks ['part-1.tar']", f.stdout, f.stderr + "LIST part-1.tar sha256=" + "0" * 64 + "\n")
        raw = io.BytesIO()                                        # an archive at its sum, whose own list names other bytes
        with tarfile.open(fileobj=raw, mode="w:") as t:
            for n, b in (("part-0.tsv", b"main/a.npz\t" + b"0" * 64 + b"\t1\n"), ("node-0.txt", b"nid000001\n"), ("main/a.npz", b"x")):
                i = tarfile.TarInfo(n)
                i.size = len(b)
                t.addfile(i, io.BytesIO(b))
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode="w:") as t:
            i = tarfile.TarInfo("part-0.tar")
            i.size = len(raw.getvalue())
            t.addfile(i, io.BytesIO(raw.getvalue()))
        self.refused("aren't the ones of its list", out.getvalue(), f"LIST part-0.tar sha256={hashlib.sha256(raw.getvalue()).hexdigest()}\n")
        closed = self.d / "twice"
        closed.mkdir(mode=0o700)
        self.home(closed, f, "fetch-20270116T000000Z", 0)
        self.assertIn("a file comes twice", self.home(closed, f, "fetch-20270116T000001Z", 1))
        os.chmod(closed, 0o750)
        self.assertIn("mode 700", self.home(closed, f, "fetch-20270116T000002Z", 1))

    def test_a_repeat_from_its_first_runs_node_is_refused_at_home_too(self):
        closed = self.d / "closed"
        closed.mkdir(mode=0o700)
        self.submit()
        self.job(self.folder())
        self.home(closed, self.fetch(self.folder()), "fetch-20270116T000000Z", 0)
        nodes = closed / "products/nodes.json"
        nodes.write_text(nodes.read_text().replace("nid000001", "nid000002"))
        (self.d / "calls").unlink(missing_ok=True)
        self.submit("main")
        self.job(self.folder("main"), "main")
        self.assertIn("again/a.npz was made on the node of its first run", self.home(closed, self.fetch(self.folder("main"), "main"), "fetch-20270117T000000Z", 1))
        self.assertEqual(sorted(p.name for p in (closed / "products/main").iterdir()), ["a.npz"])


class Stops(Case):
    def test_main_needs_the_trial_and_its_node(self):
        self.assertIn("STOP the step before this one, trial, is done 0 times, not once", self.submit("main").stdout)
        t = self.ps / "cover139-trial-20270116T070000Z/run"
        (t / "log").mkdir(parents=True)
        (t / "log/DONE-0").write_text("x")
        self.assertIn("STOP the trial's node is unreadable", self.submit("main").stdout)
        (t / "node-0.txt").write_text("nid1; echo\n")
        self.assertIn("STOP the trial's node is unreadable", self.submit("main").stdout)
        self.assertEqual(self.calls(), [])
        (t / "node-0.txt").write_text("nid004263\n")
        self.assertIn("SUBMITTED", self.submit("main").stdout)
        self.assertIn("--exclude=nid004263", self.calls()[0])
        for n in ("1-1", "3-3"):
            shutil.rmtree(self.folder("main"))
            self.assertIn("is not one held regular job of two CPU nodes", self.submit("main", NN=n).stdout)
            self.assertEqual(self.calls()[-1], "scancel 777")

    def test_what_stops_the_login(self):
        for name in ("small139", "purity139", "cov2d_x", "met_main", "ll5d139_own", "ibu2d_part1", "ibu5d_main", "cover139_main"):
            self.assertRegex(self.submit(SQ=name).stdout, r"STOP a job \w+\* is queued")
        self.assertIn("STOP a cov2d job is unended", self.submit(SA="9|cov2d_a|RUNNING\n").stdout)
        self.assertIn("STOP iris: 0.5 node-h is above half", self.submit(USED="3999.5").stdout)
        self.assertIn("STOP with this run, scratch would be above", self.submit(NFILES="9199751").stdout)
        self.assertIn("STOP with this run, scratch would be above", self.submit(KIB="19754752410").stdout)
        self.assertEqual((self.calls(), list(self.ps.glob("cover139-*"))), ([], []))
        for env, why in (({"TRC": "1"}, "the tests did not pass"), ({"NTEST": "19"}, "the tests did not pass"), ({"NTEST2": "14"}, "the tests did not pass"), ({"TOUT": "OK (skipped=1)"}, "the tests did not pass"),
                         ({"FLUXRC": "1"}, "the tests did not pass"), ({"LITTER": "1"}, "after the tests: the clone is not clean"), ({"SQ2": "small139"}, "a job small139* is queued")):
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
        next((self.ps / "eav139-b1-run2/out/bank_v2").glob("*_tdw.npy")).unlink()
        self.assertRegex(self.submit().stdout, r"STOP no input \S+_tdw\.npy")

    def stopped(self, why, step="trial", parts=1, **env):
        if step == "main":
            t = self.ps / "cover139-trial-20270116T070000Z/run"
            (t / "log").mkdir(parents=True, exist_ok=True)
            (t / "log/DONE-0").write_text("x")
            (t / "node-0.txt").write_text("nid000001\n")
        self.assertIn("SUBMITTED", self.submit(step).stdout)
        pw = self.folder(step) if step == "trial" else next(p for p in self.ps.glob("cover139-main-*"))
        j = self.job(pw, step, **env)
        self.assertEqual((j.returncode, (pw / "run/log/DONE-0").exists()), (2, False), j.stdout)
        self.assertIn(why, (pw / "run/log/STOP-0").read_text() + "".join(p.read_text() for p in (pw / "run/log").glob("part-?.log")))
        self.assertEqual(sum("run_cover139.py" in c for c in self.calls()), parts)
        self.assertEqual(list(self.shm.iterdir()), [])
        (self.d / "calls").unlink(missing_ok=True)
        f = self.fetch(pw, step)
        self.assertEqual(f.stdout, b"")                                              # the logs come home, no file does
        self.assertIn("NO FILES FETCHED", f.stderr)
        shutil.rmtree(pw)

    def test_what_stops_the_job(self):
        self.stopped("a part ended with 7", DRC0="7")
        self.stopped("the Python is not REF-G1-139's", parts=0, VERS="python 3.12")
        self.stopped("a job met_* is queued", parts=0, SQ="met_main")
        self.stopped("a job ll5d139* is queued", parts=0, SQ="ll5d139_own")
        self.stopped("part 1 isn't done", step="main", parts=2, DRC1="3")
        self.stopped("on the node of its first run", step="main", parts=2, SAME="5")
        self.stopped("on the node of its first run", step="main", parts=2, FIRST="1")
        shutil.rmtree(self.ps / "cover139-trial-20270116T070000Z")
        self.assertIn("SUBMITTED", self.submit().stdout)
        (self.folder() / "code/nd-unfolding/ibu_cover139/run_cover139.py").write_text("changed")
        self.assertIn("not clean", self.job(self.folder()).stdout)

    def test_what_stops_the_fetch(self):
        self.submit()
        pw = self.folder()
        self.job(pw)
        for env, src, why in (({"RUNNING": "777"}, None, "has not ended"), ({"STATE": "FAILED|2:0"}, None, "NO FILES FETCHED"), ({}, MK.fetch("trial").replace(f"MAX_BYTES={2 ** 26}", "MAX_BYTES=9"), "more than 9: nothing fetched")):
            f = self.fetch(pw, src=src, **env)
            self.assertEqual(f.stdout, b"")
            self.assertIn(why, f.stderr)
        with open(pw / "run/part-0.tar", "ab") as fh:
            fh.write(b"x")
        f = self.fetch(pw)
        self.assertEqual((f.stdout, f.returncode), (b"", 3))
        self.assertIn("not what the job wrote", f.stderr)


class Lists(Case):
    def test_the_programs_run_with_the_listed_files_alone(self):
        clone = self.d / "clone"
        shutil.copytree(self.repo, clone, ignore=shutil.ignore_patterns(".git"))
        env, runs = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}, []
        for x in MK.TESTS.split():                              # side by side
            name, n = x.split(":")
            runs.append((n, subprocess.Popen([sys.executable, "-I", "-B", str(clone / "nd-unfolding" / name)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)))
        for n, p in runs:
            self.assertRegex(p.communicate(timeout=280)[0], rf"Ran {n} tests in \S+\n\nOK\n$")
        self.assertEqual([str(p) for p in clone.rglob("__pycache__")], [])

    def test_the_inputs_are_the_ones_that_the_commands_name(self):
        sys.path.insert(0, str(ROOT / "nd-unfolding/ibu_cover139"))
        import run_cover139 as D
        listed = {p: h for h, p in (x.split("  ", 1) for x in MK.reads().splitlines())}
        self.assertEqual(len(listed), 736)
        w, named = D.world(), {}
        for runs in D.chunks(D.roster()):
            c = D.command(runs, w, Path("/node"))
            at = lambda k: c[c.index(k) + 1]  # noqa: E731
            if runs[0].folder == "shifted":
                named |= dict(at(k).rsplit(":", 1) for k in ("--npz", "--bkg"))
                continue
            named |= {at("--npz"): w["files"]["--npz"]["sha256"], at("--bkg"): w["files"]["--bkg"]["sha256"], at("--flux-table"): at("--expect-flux-table-sha256"), at("--flux-constraint"): w["files"]["--flux-constraint"]["sha256"]}
            if "--map" in c:
                named[at("--map")] = json.loads((ROOT / at("--own")).read_text())["map"]["sha256"]
            if "--clip-prep" in c:
                named[at("--clip-prep")] = at("--expect-clip-prep-sha256")
        self.assertEqual({k: listed.get(k) for k in named}, named)
        pins = json.loads((ROOT / w["pins"]["path"]).read_text())["files"]
        self.assertLessEqual({(p, r["sha256"]) for p, r in pins.items()}, set(listed.items()))
        self.assertEqual({p.replace(w["bank"], "BANK").replace(w["prep"], "PREP") for p in set(listed) - set(named) - set(pins)}, OTHERS)

    def test_the_files_are_the_generators(self):
        for name, text in MK.files().items():
            self.assertEqual((PKG / name).read_text(), text, name)

    def test_the_launcher_is_the_2d_packages_with_the_closed_folder(self):
        for step, s in MK.STEPS.items():
            old, new = (MK.MK2.connect(s[7], "a", "b"), MK.connect(step, "a", "b"))
            a, b = (set(re.sub(r"(ibu2d|cover139)([-_])(trial|part1|main)", "X", t).splitlines()) for t in (old, new))
            self.assertEqual(sorted(x.strip()[:10] for x in a - b), CHANGED)
            for x in ('CLOSEDROOT=/home/agent/ibu-chi-data/cover139-closed', '    < "$script" > "$SOUT/$x.out" 2> "$OUT/$x.err"'):
                self.assertIn(x, b)
            self.assertEqual(subprocess.run(["bash", "-n"], input=new, text=True).returncode, 0)
            self.assertEqual((PKG / step / "../../../../../../../..").resolve(), ROOT)
            self.assertEqual((PKG / step / f"connect_cover139_{step}.sh").exists(), MK.C != "0" * 40)


if __name__ == "__main__":
    unittest.main()
