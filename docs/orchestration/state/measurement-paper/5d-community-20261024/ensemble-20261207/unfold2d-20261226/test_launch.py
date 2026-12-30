#!/usr/bin/env python3
"""Tests of the login, job, fetch and unpack scripts. Local: no NERSC, no real input, no unfold.

    python3 -B test_launch.py        (outside the repository: FV_REPO=<a clone with main>)

The login script runs for real on a made-up scratch with stand-in Slurm commands, against a made-up repository that holds the listed files. Then the job
script runs from that clone: srun runs its command, and a stand-in answers for the programs. Then the fetch and the unpacking.

One test reads the programs themselves: every project file that they import or open by its name has to be in the clone's list."""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent
ROOT = PKG.parents[6]
REPO = os.environ.get("FV_REPO") or str(ROOT)
sys.path.insert(0, str(PKG))
import mk_batch as MB  # noqa: E402
import mk_launch as MK  # noqa: E402

PS = "/pscratch/sd/j/josephrb"
VERS = "python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"
GIT = shutil.which("git")
RUNS = ("five", "two", "again", "seed45")
IN = ("eav139-b1-run2/out/of_inputs_5d_v2.npz", "eav139-u1a/lane4/out/bkg/bkg_dump.npz",
      "ensemble-refree-leg-20261211/main/r1/product/ensemble-columns/data_b-_j-.w.npz")
CFS = "/global/cfs/cdirs/m3246/josephrb/unfold2d-20261226"
MCFS = "/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226"
MAP = "a1" * 32
OUTSIDE = {"ROOT", "lightgbm", "numpy", "omnifold", "sklearn", "tensorflow", "xgboost"}            # packages; every other name that isn't Python's own is a project file
# s5e_trace.py imports this one in its own main(), which no run calls: the runs use its functions
UNUSED = {("nd-unfolding/s5e_trace.py", "s5c_coverage")}
NO_FLUX = {("nd-unfolding/s5p_universe.py", "flux_universe")}                                       # imported for a flux variation only; the central value isn't one
STANDINS = {
    "squeue": 'case "$*" in *"%j %l"*) echo "${ME:-fv2d_central 30:00}" ;; *) echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi ;; esac',
    "sacct": 'printf "%s" "${SA:-}"',
    "iris": 'echo "m5425 0.0 4000.0 ${USED:-319.3} 4000.0"',
    "lfs": 'echo "      /pscratch ${KIB:-19754752409}  21474836480 32212254720       - ${NFILES:-9199600}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "$SCRATCH ${OMP_NUM_THREADS:-unset}" > "$T/scratch"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 JobName=fv2d_central Account=m5425 TimeLimit=${TLIM:-00:30:00} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"',
    "srun": 'echo "srun $*" >> "$T/calls"; while [ "${1#-}" != "$1" ]; do if [ "$1" = -c ] || [ "$1" = --mem ]; then shift; fi; shift; done; exec "$@"',
    "python3": '''case "$*" in
  *check_paired_events.py*) echo "$*" >> "$T/calls"; echo "${PAIRED:-SAME WEIGHTS}"; exit "${PRC:-0}" ;;
  *test_paired_replica.py*) echo "Ran ${NTEST3:-8} tests in 1s"; echo OK ;;
  *test_fv_member.py*) [ -z "${REAL:-}" ] || exec "$PY" "$@"; [ -z "${LITTER:-}" ] || echo x > "$(dirname "$3")/litter.txt"; echo "why"; n=17; [ ! -e "${3%/few_vars/*}/one_program/paired_replica.py" ] || n=18; echo "Ran ${NTEST:-$n} tests in 1s"; echo "${TOUT:-OK}"; exit "${TRC:-0}" ;;
  *"import sys, numpy, lightgbm, ROOT"*) echo "${VERS:-''' + VERS + '''}" ;;
  *test_fv_batch.py*) echo "Ran ${NTEST2:-10} tests in 1s"; echo OK ;;
  *"fv_batch.py --runs "*) echo "$*" >> "$T/calls"; while [ $# -gt 0 ]; do case "$1" in --part) k=${2%/*} ;; --out) o=$2 ;; esac; shift; done
    echo "table $k" > "$o/part-$k.tsv"; echo "archive $k" > "$o/part-$k.tar"; [ "${BADPART:-}" != "$k" ] || exit 1 ;;
  *"fv_member.py equal "*) echo "$*" >> "$T/calls"; exit "${EQRC:-0}" ;;
  *"fv_member.py run "*) store=; while [ $# -gt 0 ]; do case "$1" in --record) r=$2 ;; --out) o=$2 ;; --weights-dir) store=$2 ;; esac; shift; done
    n=$(basename "$o"); [ "${BAD:-}" != "$n" ] || { echo "why it failed" >&2; exit 1; }
    mkdir -p "$o"; echo "product $n" > "$o/data_b-_j-.npz"; [ "${NOFILE:-}" = "$n" ] || echo "record $n" > "$r"; [ "$n" = five ] || echo "side $n" > "${r%.json}.side.npz"
    [ -z "$store" ] || { echo weights > "$store/data_b-_j-.w.npz"; echo fine > "$store/data_b-_j-.fine.npz"; [ -z "${EXTRA:-}" ] || echo x > "$store/other"; } ;;
  *) exec "$PY" "$@" ;;
esac'''}


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


def not_listed(files, read, root):
    """(program, name) for every project file that a listed program or job script needs and the list doesn't have: imports wherever they stand, also inside
    functions and through import_module("name"); paths written out in a program, if such a file is in the repository; paths below the clone in a job script; and
    the writers that runs.tsv names. ``read`` gives a listed file's text, ``root`` is a full checkout."""
    have, out = {Path(f).stem for f in files if f.endswith(".py")}, set()
    for f in files:
        names = set()
        if f.endswith("/runs.tsv"):
            rows = [x.split("\t") for x in read(f).splitlines()]
            names = {x[rows[0].index("writer")] for x in rows[1:]}
        elif f.endswith(".sh"):
            out |= {(f, x) for x in re.findall(r"\$\{?D\}?/([\w./-]+)", read(f)) if x not in files}
        elif f.endswith(".py"):
            for n in ast.walk(ast.parse(read(f))):
                if isinstance(n, ast.Import):
                    names |= {a.name.split(".")[0] for a in n.names}
                elif isinstance(n, ast.ImportFrom):
                    names.add((n.module or "").split(".")[0])
                elif isinstance(n, ast.Call) and ast.unparse(n.func).split(".")[-1] in ("import_module", "__import__") and isinstance(n.args[0], ast.Constant):
                    names.add(n.args[0].value.split(".")[0])
                elif isinstance(n, ast.Constant) and isinstance(n.value, str) and re.fullmatch(r"[\w-][\w./-]*\.(py|sh|json|tsv|txt)", n.value):
                    for base in (Path(f).parent, Path(f).parent.parent, Path("nd-unfolding"), Path()):
                        if (root / base / n.value).is_file() and str(base / n.value) not in files:
                            out.add((f, str(base / n.value)))
        out |= {(f, x) for x in names if x not in have | OUTSIDE | set(sys.stdlib_module_names)}
    return out


class Launch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        cls.text = (PKG / "submit_remote.sh").read_text()
        cls.files = re.search(r'\nFILES="([^"]*)"\n', cls.text)[1].split()
        more = re.search(r'\nFILES="([^"]*)"\n', MB.scripts("rest")["submit_remote.sh"])[1].split()
        cls.repo = cls.base / "repo"
        cls.pin = re.search(r"\nC=([0-9a-f]{40}) ", cls.text)[1]
        for f in {*cls.files, *more}:                                                        # the bytes that the job will run, not this checkout's
            (cls.repo / f).parent.mkdir(parents=True, exist_ok=True)
            pin = MB.PIN if f in more else cls.pin                                           # the later steps have a commit of their own
            here, rev = Path(REPO) / f, "HEAD" if pin == "0" * 40 else pin                  # before the commit is pinned: this checkout's
            (cls.repo / f).write_bytes(here.read_bytes() if rev == "HEAD" and here.exists() else
                                       subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{rev}:{f}"], capture_output=True, check=True).stdout)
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
        (self.d / "cfs").mkdir()
        for f in IN:
            (self.ps / f).parent.mkdir(parents=True, exist_ok=True)
            (self.ps / f).write_text("made up")
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)

    def script(self, text=None):
        return re.sub(r"\nC=\S+ ", f"\nC={self.c} ", subst(text or self.text, (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                                                          (f"\nCFS={CFS} ", f"\nCFS={self.d}/cfs/unfold2d "), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n")))

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "OMP_", "MKL_", "OPENBLAS_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), "PY": sys.executable, **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def runs(self):
        return sorted(self.ps.glob("fv2d-central-*"))

    def store(self, pw):
        return self.d / "cfs/unfold2d" / pw.name

    def clear(self):
        shutil.rmtree(self.d / "cfs/unfold2d", ignore_errors=True)
        for x in self.runs():
            shutil.rmtree(x)
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)

    def stops(self, why, cancelled=None, keep=False, src=None, **env):
        if not keep:
            self.clear()
        r = self.sh(f"echo $$ > {self.d}/pid\n" + (src or self.script()), "submit", **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
        self.assertEqual(list(self.shm.iterdir()), [])
        return r

    def submitted(self, **env):
        self.clear()
        r = self.sh(self.script(), "submit", **env)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        pw, = self.runs()
        return r, pw

    def job(self, pw, **env):
        src = subst((pw / "code" / MB.PK / "sbatch_central.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n"),
                    ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"))
        return self.sh(src, str(pw / "code"), self.c, str(pw / "run"), str(self.store(pw)), SLURM_JOB_ID="777", **env)

    def fetch(self, pw):
        return self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name)

    def test_from_the_submit_to_the_files_at_home(self):
        r, pw = self.submitted()
        store = self.store(pw)
        self.assertEqual((store.stat().st_mode & 0o777, list(store.iterdir())), (0o700, []))
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 00:30:00", "-J fv2d_central", f"sbatch_central.sh {pw}/code {self.c} {pw}/run {store}"):
            self.assertIn(x, c[0])
        self.assertEqual((self.d / "scratch").read_text(), f"{pw} unset\n")          # what the job inherits: its folder, and no thread setting
        self.assertFalse((pw / "code/not-listed.txt").exists())
        self.assertIn(f"777|fv2d_central|PENDING\njob 777 fv2d_central regular 00:30:00 array=- -\nSUBMITTED job=777 PW={pw} STORE={store}\n", r.stdout)
        (self.d / "calls").unlink()
        inputs = [self.ps / x for x in IN]
        for x in inputs:
            os.utime(x, (1e9, 1.1e9))                                              # last read before the last change: a normal read would move it
        j = self.job(pw)
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
        self.assertEqual([x.stat().st_atime for x in inputs], [1e9] * 3)
        self.assertEqual(list(self.shm.iterdir()), [])                             # the copies are gone
        steps = {re.search(r"--record \S+/(\w+)\.json", x)[1]: x for x in self.calls() if x.startswith("srun ")}
        self.assertEqual(sorted(steps), sorted(RUNS))
        for n, x in steps.items():
            self.assertNotIn(str(self.ps / "e"), x)                                # no program was given an original
            self.assertIn("--exact -n1 -c 32 --mem 56G", x)
            self.assertRegex(x, rf" --released {self.shm}/fv2d-in\.\w+/data_b-_j-\.w\.npz .* -- --npz {self.shm}/fv2d-in\.\w+/of_inputs_5d_v2\.npz --bkg {self.shm}/fv2d-in\.\w+/bkg_dump\.npz ")
            self.assertIn(f"--config R --iters 5 --construction data --pairs=-:- --estimator-seed {45 if n == 'seed45' else 42} --threads 32 --tag data --out {pw}/run/products/{n}", x)
            self.assertIn(f"--variables {'pt,pz,eavail,q3,W' if n == 'five' else 'pt,pz'} ", x)
            self.assertEqual(("--must-equal-released" in x, f"--weights-dir {store}" in x), (n == "five", n == "two"))
        self.assertRegex("\n".join(self.calls()), rf"equal {pw}/run/records/two.json {pw}/run/records/again.json {pw}/run/records/seed45.json")
        self.assertIn(f"  {store}/data_b-_j-.w.npz\n", (pw / "run/log/SHA256SUMS").read_text())
        again = self.job(pw)
        self.assertEqual(again.returncode, 2)
        self.assertIn("a run is never continued", again.stdout)
        (self.d / "calls").unlink()
        self.stops("this test's job has already started", keep=True)
        for x, t in (("out", j.stdout), ("err", j.stderr)):
            (pw / f"logs/job-777.{x}").write_text(t)
        f = self.fetch(pw)
        self.assertEqual(f.returncode, 0, f.stdout[-2000:] + f.stderr)
        self.assertNotIn("product five", f.stdout)
        out, home = self.d / "s.out", self.d / "home"
        out.write_text(f.stdout)
        run = [sys.executable, "-I", "-B", str(PKG / "unpack.py"), str(out)]
        self.assertEqual(subprocess.run([*run, str(home)], capture_output=True).returncode, 0)
        self.assertEqual({str(p.relative_to(home)): p.read_text() for p in home.rglob("*") if p.is_file()},
                         {f"products/{n}/data_b-_j-.npz": f"product {n}\n" for n in RUNS} | {f"records/{n}.json": f"record {n}\n" for n in RUNS}
                         | {f"records/{n}.side.npz": f"side {n}\n" for n in RUNS[1:]})
        self.assertNotEqual(subprocess.run([*run, str(home)], capture_output=True).returncode, 0)         # an existing folder
        i = f.stdout.index("== base64 run/products/again/")
        k = f.stdout.index("\n", i) + 1
        for bad in (f.stdout[:k] + ("A" if f.stdout[k] != "A" else "B") + f.stdout[k + 1:], f.stdout[:i]):  # a changed byte; files missing
            out.write_text(bad)
            self.assertNotEqual(subprocess.run([*run, str(self.d / "home2")], capture_output=True).returncode, 0)
            self.assertFalse((self.d / "home2").exists())

    def test_the_job_refuses_or_stops(self):
        for why, env, started in (("this job is [fv2d_central 1:00:00]", {"ME": "fv2d_central 1:00:00"}, False), ("a job small139* is queued", {"SQ": "small139"}, False),
                                  ("the Python is not", {"VERS": "python 3.9"}, True), ("failed: five", {"BAD": "five"}, True), ("failed: again", {"NOFILE": "again"}, True),
                                  ("the three runs in two variables differ", {"EQRC": "1"}, True), ("the weights folder doesn't hold", {"EXTRA": "1"}, True)):
            _, pw = self.submitted()
            j = self.job(pw, **env)
            self.assertEqual(j.returncode, 2, why + j.stdout + j.stderr)
            self.assertIn(f"STOP {why}", j.stdout)
            self.assertEqual((pw / "run/log/STOP").exists(), started, why)
            self.assertFalse((pw / "run/log/DONE").exists())
            for x in ("out", "err"):
                (pw / f"logs/job-777.{x}").write_text("x\n")
            f = self.fetch(pw)
            self.assertIn("no DONE: no product is sent", f.stdout)
            self.assertNotIn("== base64", f.stdout)
            if "BAD" in env:
                self.assertIn("why it failed", f.stdout)
        _, pw = self.submitted()
        (self.ps / IN[2]).rename(self.d / "w")
        j = self.job(pw)
        (self.d / "w").rename(self.ps / IN[2])
        self.assertIn("STOP copy ", j.stdout)
        self.assertEqual((list(self.shm.iterdir()), list(self.store(pw).iterdir())), ([], []))
        _, pw = self.submitted()
        (self.store(pw) / "x").write_text("x")
        self.assertIn("isn't an empty folder", self.job(pw).stdout)
        _, pw = self.submitted()
        (pw / "code/nd-unfolding/x.py").write_text("x")
        self.assertIn("not clean", self.job(pw).stdout)

    def match(self, passed=True, named=MAP, name="missmap-20261227T000000Z"):
        """A finished match of the missed events: its report, its list of sums and the map."""
        log, m = self.ps / name / "run/log", self.d / "cfs/missed" / name / "miss_map.npz"
        for x in (log, m.parent):
            x.mkdir(parents=True, exist_ok=True)
        m.write_text("map")
        (log / "DONE").write_text("x")
        (log.parent / "report.json").write_text(json.dumps({"passed": passed, "sha256": {"miss_map.npz": MAP}}))
        (log / "SHA256SUMS").write_text(f"{named}  {m}\n")
        return m

    def batch(self, step, match=True, **env):
        """The login step of a later step, as if the step before it had ended well."""
        title, select, parts, limit, last, hours, before, n = MB.STEPS[step]
        time.sleep(1.1)                                                            # the folders carry the second in their names
        ran = [x for x in self.ps.glob(f"fv2d-{before}-2*") if list(x.glob("run/log/DONE*"))]
        for k in range(n or 1):
            f = (ran[0] if ran else self.ps / f"fv2d-{before}-20270101T000000Z") / "run/log" / (f"DONE-{k}" if n else "DONE")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x")
        tasks = "0" if parts == 1 else f"0-{parts - 1}"
        show = STANDINS["scontrol"].replace("JobName=fv2d_central", f"JobName=fv2d_{step}").replace("${TLIM:-00:30:00}", limit).replace("Reason=", "ArrayJobId=777 ArrayTaskId=${TASKS:-" + tasks + "} Reason=")
        (self.d / "bin/scontrol").write_text(f"#!/bin/bash\n{show}\n")
        if match:
            self.match()
        return self.sh(self.later(step), "submit", **env)

    def later(self, step):
        return self.script(subst(MB.scripts(step)["submit_remote.sh"], (f"\nMCFS={MCFS} ", f"\nMCFS={self.d}/cfs/missed ")))

    def test_the_later_steps(self):
        for step, (title, select, parts, limit, last, hours, before, n) in MB.STEPS.items():
            for name, text in MB.scripts(step).items():
                self.assertEqual((PKG / step / name).read_text(), text)
            r = self.batch(step)
            self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
            self.assertIn(f"\njob 777 fv2d_{step} regular {limit} array={'0' if parts == 1 else f'0-{parts - 1}'} -\nSUBMITTED job=777 ", r.stdout)
            pw, = self.ps.glob(f"fv2d-{step}-2*Z/code")
            pw = pw.parent
            store = self.store(pw)
            call = [c for c in self.calls() if c.startswith("sbatch ")][-1]
            for x in (f"--array={'0' if parts == 1 else f'0-{parts - 1}'} -A m5425 -C cpu -N 1", f"-t {limit} -J fv2d_{step}", f"sbatch_batch.sh {pw}/code {self.c} {pw}/run {store} {select} {parts} {last} {self.d}/cfs/missed/missmap-20261227T000000Z/miss_map.npz {MAP}"):
                self.assertIn(x, call)
            job = subst((pw / "code" / MB.PK / "sbatch_batch.sh").read_text())
            run = lambda k, **e: self.sh(job, *call.split("sbatch_batch.sh ")[1].split(), SLURM_JOB_ID="778", SLURM_ARRAY_TASK_ID=str(k), ME=f"fv2d_{step}", **e)
            (self.d / "bin/squeue").write_text('#!/bin/bash\ncase "$*" in *" -j "*) echo "$ME" ;; *) echo "${SQ:-other_job}" ;; esac\n')
            j = run(77, SQ="small139")                                       # a part of its own, so that part 0 can still start below
            self.assertEqual((j.returncode, "STOP a job small139* is queued or running" in j.stdout), (2, True), j.stdout + j.stderr)
            self.assertEqual([(pw / f"run/log/{x}-77").exists() for x in ("DONE", "STOP")], [False, True])
            self.assertFalse([c for c in self.calls() if "--part 77/" in c])
            shutil.rmtree(pw / "run/log/part-77")
            (pw / "run/log/STOP-77").unlink()
            bad = parts - 1 if parts > 1 else None                          # in the steps with several parts the last one fails
            for k in range(parts):
                j = run(k, **({"BADPART": str(k)} if k == bad else {}))
                self.assertEqual(j.returncode, 2 if k == bad else 0, j.stdout + j.stderr)
                self.assertIn(f"--select {select} --part {k}/{parts} --out {pw}/run --store {store} --lanes 8 --last-start {last} --map {self.d}/cfs/missed/missmap-20261227T000000Z/miss_map.npz --map-sha256 {MAP}", self.calls()[-1])
                self.assertEqual([(pw / f"run/log/{x}-{k}").exists() for x in ("DONE", "STOP")], [k != bad, k == bad])
                for x in ("out", "err"):
                    (pw / f"logs/job-{k}.{x}").write_text("x\n")
            again = run(0)
            self.assertEqual((again.returncode, "has been started before" in again.stdout), (2, True))
            f = self.sh(subst((PKG / step / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name)
            self.assertEqual(f.returncode, 0, f.stdout[-2000:] + f.stderr)
            out, home = self.d / "s.out", self.d / f"home-{step}"
            out.write_text(f.stdout)
            r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack.py"), str(out), str(home), str(parts)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual({p.name: p.read_text() for p in home.iterdir()}, {f"part-{k}.{x}": f"{t} {k}\n" for k in range(parts) for x, t in (("tsv", "table"), ("tar", "archive"))})
            self.a_part_without_files(step, pw, parts, f.stdout)
            (self.d / "bin/squeue").write_text(f"#!/bin/bash\n{STANDINS['squeue']}\n")
            self.assertIn("STOP this test's job has already started", self.batch(step).stdout)

    def test_every_variation_belongs_to_one_step(self):
        """By name, from the list itself: each run that `first` left over is in `rest` or in `periods`, none in both, none missing, none twice."""
        sys.path.insert(0, str(Path(REPO) / "nd-unfolding/few_vars"))
        import fv_batch
        names = {x: [r["run"] for r in fv_batch.select(PKG / "runs.tsv", x)] for x in ("first", "rest", "periods")}
        rows = [x.split("\t") for x in (PKG / "runs.tsv").read_text().splitlines()[1:]]
        self.assertEqual(rows.pop()[0], "data_b{B}_j{J}")                                            # the replicas' pattern: replica 1 is in `first`
        left = {x[0]: x[1] for x in rows if x[0] not in names["first"]}
        for run in left:
            self.assertEqual(names["rest"].count(run) + names["periods"].count(run), 1, run)
        self.assertEqual(set(names["rest"]) | set(names["periods"]), set(left))
        self.assertEqual(set(names["first"]), {x[0] for x in rows} - set(left) | {"data_b1_j101"})
        self.assertEqual({x for x, kind in left.items() if kind == "period-replica"}, set(names["periods"]))
        self.assertEqual((len(rows), len(left), len(names["rest"]), len(names["periods"])), (234, 226, 197, 29))
        self.assertEqual({x: MB.STEPS[x][1] for x in ("first", "rest", "periods")}, {x: x for x in ("first", "rest", "periods")})        # each step asks for its own selection

    def test_every_project_file_that_a_program_needs_is_in_the_clone(self):
        read = lambda f: (self.repo / f).read_text()
        old = lambda f: subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{self.pin}:{f}"], capture_output=True, text=True, check=True).stdout
        self.assertEqual(not_listed(self.files, old, ROOT), UNUSED | NO_FLUX)                        # the central value has an older commit
        for step in MB.STEPS:
            files = re.search(r'\nFILES="([^"]*)"\n', MB.scripts(step)["submit_remote.sh"])[1].split()
            self.assertEqual(not_listed(files, read, ROOT), UNUSED, step)
        started = {"nd-unfolding/few_vars/fv_batch.py", "nd-unfolding/one_program/check_paired_events.py", MB.PK + "runs.tsv", "setup_salloc_env.sh",
                   "nd-unfolding/pv-ladder/readouts/h2_definition.json"}
        by_login = {f for f in files if Path(f).name.startswith("test_") or f == MB.PK + "sbatch_batch.sh"}          # the login step starts these itself
        unseen = {f for f in files if not not_listed([x for x in files if x != f], read, ROOT) - UNUSED}            # each file taken out in turn
        self.assertEqual(unseen, by_login | {"nd-unfolding/s1_assemble.py"})                         # this one came with small139's list; no program here needs it
        self.assertLessEqual(started, set(files) - unseen)
        self.assertIn(("nd-unfolding/s5p_universe.py", "flux_universe"), not_listed([f for f in files if f != "nd-unfolding/flux_universe.py"], read, ROOT))

    def test_a_submitted_step_keeps_its_commit(self):
        for step in MB.STEPS:
            self.assertIn(f"\nC={'917b51ca62010cad1514e8cebc01a030dcc52a5b' if step == 'first' else MB.PIN} # the commit", MB.scripts(step)["submit_remote.sh"])

    def test_the_login_step_imports_the_flux_program(self):
        self.assertIn("== flux_universe.py is there\n", self.batch("rest").stdout)
        self.clear()
        (self.d / "bin/python3").write_text("#!/bin/bash\n" + STANDINS["python3"].replace("case \"$*\" in\n", 'case "$*" in\n  *"import flux_universe"*) exit 1 ;;\n', 1))
        for x in self.ps.glob("fv2d-rest-*"):
            shutil.rmtree(x)
        r = self.batch("rest")
        self.assertEqual((r.returncode, "STOP the tests did not pass; nothing was submitted" in r.stdout, self.calls()), (2, True, []), r.stdout[-800:])

    def test_the_replicas_are_compared_before_the_first_step(self):
        self.assertEqual(self.batch("first").returncode, 0)
        pw, = (x.parent for x in self.ps.glob("fv2d-first-2*Z/code"))
        call = [c for c in self.calls() if c.startswith("sbatch ")][-1].split("sbatch_batch.sh ")[1].split()
        job = (pw / "code" / MB.PK / "sbatch_batch.sh").read_text()
        (self.d / "bin/squeue").write_text('#!/bin/bash\ncase "$*" in *" -j "*) echo "$ME" ;; *) echo other_job ;; esac\n')
        run = lambda k, **e: self.sh(job, *call, SLURM_JOB_ID="778", SLURM_ARRAY_TASK_ID=str(k), ME="fv2d_first", **e)
        for k, bad in enumerate(({"PAIRED": "DIFFERENT WEIGHTS", "PRC": "1"}, {"PAIRED": "DIFFERENT WEIGHTS"}, {"PRC": "2"}), 5):
            j = run(k, **bad)
            self.assertEqual((j.returncode, "STOP the replicas aren't paired" in j.stdout, (pw / f"run/log/STOP-{k}").exists()), (2, True, True), j.stdout + j.stderr)
            self.assertFalse([c for c in self.calls() if "fv_batch.py --runs" in c])
        j = run(0)
        self.assertEqual((j.returncode, "SAME WEIGHTS" in j.stdout), (0, True), j.stdout + j.stderr)
        names = ["check_paired_events.py" if "check_paired" in c else "fv_batch.py" for c in self.calls() if "check_paired" in c or "fv_batch.py --runs" in c]
        self.assertEqual(names[-2:], ["check_paired_events.py", "fv_batch.py"])
        first = json.loads((PKG / "runs.tsv").read_text().splitlines()[1].split("\t")[8])               # the same two files as the five-variable check
        self.assertIn(" ".join(x for f in first for x in f[1:]), next(c for c in self.calls() if "check_paired" in c))

    def a_part_without_files(self, step, pw, parts, whole):
        """A node that failed before it wrote its table and archive: the other parts still come home. A cut output doesn't."""
        out, last = self.d / "s.out", parts - 1
        def unpack(text, to):
            out.write_text(text)
            return subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack.py"), str(out), str(self.d / to), str(parts)], capture_output=True, text=True)
        r = unpack(whole[:whole.index(f"== base64 run/part-{last}.tar ")], f"cut-{step}")
        self.assertIn("STOP: the fetch holds", r.stderr)
        for x in ("tsv", "tar"):
            (pw / f"run/part-{last}.{x}").unlink()
        f = self.sh(subst((PKG / step / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name)
        self.assertEqual(f.returncode, 3)
        r = unpack(f.stdout, f"some-{step}")
        self.assertEqual(r.returncode, 1, r.stderr)
        if parts == 1:
            self.assertIn("STOP: the fetch holds []", r.stderr)                    # nothing came: no folder
        else:
            self.assertIn(f"MISSING run/part-{last}.tsv\nMISSING run/part-{last}.tar\n", r.stdout)
            self.assertEqual({p.name for p in (self.d / f"some-{step}").iterdir()}, {f"part-{k}.{x}" for k in range(last) for x in ("tsv", "tar")})
        self.assertEqual([(self.d / f"{x}-{step}").exists() for x in ("cut", "some")], [False, parts > 1])

    def test_the_room_of_the_large_step(self):
        self.assertIn("STOP with this run, scratch would be above", self.batch("rep2000", NFILES="9199601").stdout)
        self.assertIn("SUBMITTED", self.batch("rep300", NFILES="9199601").stdout)

    def test_a_later_step_needs_the_one_before_and_an_array(self):
        r = self.sh(self.later("first"), "submit")
        self.assertIn("STOP the step before this one, central, has 0 parts done, not 1", r.stdout)
        self.assertEqual(self.calls(), [])
        r = self.batch("rest", TASKS="0-5")
        self.assertIn("STOP job 777 is not a held array 0-2", r.stdout)
        self.assertEqual(self.calls()[-1], "scancel 777")
        self.assertIn("SUBMITTED", self.batch("rest").stdout)                  # a submission that failed doesn't block the next one
        self.assertIn("STOP the tests did not pass", self.batch("rep300", NTEST2="7").stdout)

    def test_the_map_of_the_missed_events(self):
        self.assertIn("STOP there isn't exactly one finished match", self.batch("first", match=False).stdout)
        for change, why in ((lambda: self.match(passed=False), "don't name the same map: [not passed]"), (lambda: self.match(named="b" * 64), "don't name the same map"),
                            (lambda: self.match().unlink(), "STOP no map "), (lambda: (self.match(), self.match(name="missmap-20261228T000000Z")), "STOP there isn't exactly one finished match")):
            change()
            r = self.batch("first", match=False)
            self.assertIn(why, r.stdout)
            self.assertEqual(self.calls(), [])
            self.assertEqual([x for x in self.ps.glob("fv2d-first-*")], [])

    def test_the_queue_and_the_room(self):
        for name in ("small139", "purity139", "cov2d_x", "met_main", "fv2d_main"):
            self.stops(f"a job {name.split('_x')[0].split('main')[0]}* is queued", SQ=name)
            self.assertEqual(self.runs(), [])
        self.stops("a job small139* is queued", SQ2="small139")                     # it came during the tests
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("iris: 0.5 node-h is above half", USED="3999.5")
        self.stops("the scratch room is under", NFILES="9999800")
        self.stops("with this run, scratch would be above", NFILES="9199751")
        self.stops("with this run, scratch would be above", KIB="19754752410")
        self.assertEqual(self.runs(), [])

    def test_the_clone_the_inputs_and_the_tests(self):
        self.stops("the tests did not pass", TRC="1")
        self.stops("the tests did not pass", NTEST="9")
        self.stops("the tests did not pass", TOUT="OK (skipped=1)")
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.stops("after the checkout: the clone's files are not the listed ones", src=subst(self.script(), ("nd-unfolding/writer_temp.py\n", "nd-unfolding/writer_tamp.py\n")))
        (self.ps / "eav139-u1a/lane4/out/bkg/bkg_dump.npz").unlink()
        self.stops("no input ")

    def test_the_submission(self):
        by_name = "scancel -u josephrb -n fv2d_central"
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled=by_name, SBRC="1", SBOUT=x)
        self.stops("sbatch printed", cancelled=by_name, SBOUT="error")
        self.stops("job 777 does not show TimeLimit=00:30:00", cancelled="scancel 777", TLIM="01:00:00")
        for x in ({"QOS": "gpu_regular"}, {"NN": "2"}, {"WHY": "Priority"}):
            self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    def test_the_launchers_are_small139s(self):
        small = MK.small139(REPO, "HEAD" if self.pin == "0" * 40 else self.pin)
        for step in ("central", *MB.STEPS):
            pinned = (self.pin if step == "central" else MB.PIN) != "0" * 40
            p = PKG / MK.name_of(step)
            body = MK.launcher(step, small, (p.parent / "submit_remote.sh").read_bytes(), (p.parent / "fetch_remote.sh").read_bytes())
            self.assertEqual(p.read_bytes() if p.exists() else None, body if pinned else None)       # no launcher before the commit is pinned
            subprocess.run(["bash", "-n"], input=body, check=True)
            old = small.decode().replace("connect_small139", p.stem).replace("small139", f"fv2d-{step}").splitlines()
            new = body.decode().splitlines()
            extra = [x for x in new if "STOPFILE" in x]
            self.assertEqual([x[:9] for x in extra], ["STOPFILE=", "[ ! -e \"$"])
            rest = [b for a, b in zip(old, [x for x in new if x not in extra], strict=True) if a != b]
            self.assertEqual([x[:7] for x in rest], ["# The r", "# by mk", "# submi", "OUTROOT", *([] if step == "central" else ["REPOROO"]), "SL_SHA=", "SF_SHA="])
            self.assertEqual(rest[3], "OUTROOT=/Users/josephbailey/ens-build-data/fv2d")
            root = next(x for x in new if x.startswith("REPOROOT=")).removeprefix("REPOROOT=$HERE/")
            self.assertEqual((p.parent / root).resolve(), ROOT)
            self.assertIn(f"^fv2d-{step}-[0-9]", body.decode())
            self.assertLess(new.index(extra[1]), next(i for i, x in enumerate(new) if x.startswith("step s ")))


if __name__ == "__main__":
    unittest.main()
