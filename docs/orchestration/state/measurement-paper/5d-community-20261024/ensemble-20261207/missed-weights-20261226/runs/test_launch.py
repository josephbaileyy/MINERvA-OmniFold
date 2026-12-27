#!/usr/bin/env python3
"""Tests of the login, job and fetch scripts of both steps. Local: no NERSC, no real input, no unfolding.

    python3 -B test_launch.py        (outside the repository: FV_REPO=<a clone with main>)

The login script runs for real on a made-up scratch with stand-in Slurm commands, against a made-up repository that holds the listed files. Then the job
script runs from that clone, with a stand-in for fv_batch.py, whose own tests are in nd-unfolding/few_vars. Then the fetch and the unpacking.
FV_REAL=1 also runs those programs' tests from the clone's listed files alone, as the login step does (needs lightgbm)."""
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent
ROOT = PKG.parents[7]
REPO = os.environ.get("FV_REPO") or str(ROOT)
sys.path.insert(0, str(PKG))
import mk_steps as MK  # noqa: E402

PS = "/pscratch/sd/j/josephrb"
CFS = "/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226"
VERS = "python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"
GIT = shutil.which("git")
STANDINS = {
    "squeue": 'case "$*" in *" -j "*) echo "${ME:-fv5d_x}" ;; *) echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi ;; esac',
    "sacct": 'printf "%s" "${SA:-}"',
    "iris": 'echo "m5425 0.0 4000.0 ${USED:-319.3} 4000.0"',
    "lfs": 'echo "      /pscratch ${KIB:-19754752409}  21474836480 32212254720       - ${NFILES:-9199750}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "$SCRATCH ${OMP_NUM_THREADS:-unset}" > "$T/scratch"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 ArrayJobId=777 ArrayTaskId=${ARR:-$AR} JobName=$JN Account=m5425 TimeLimit=${TLIM:-$TL0} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"',
    "python3": '''case "$*" in
  *test_fv_five.py*) [ -z "${REAL:-}" ] || exec "$PY" "$@"; [ -z "${LITTER:-}" ] || echo x > "$(dirname "$3")/litter.txt"; echo "why"; echo "Ran ${NTEST:-9} tests in 1s"; echo "${TOUT:-OK}"; exit "${TRC:-0}" ;;
  *test_fv_batch.py*) [ -z "${REAL:-}" ] || exec "$PY" "$@"; echo "Ran ${NTEST2:-9} tests in 1s"; echo OK ;;
  *"import sys, numpy, lightgbm, ROOT"*) echo "${VERS:-''' + VERS + '''}" ;;
  *"fv_batch.py --runs "*) echo "$*" >> "$T/calls"; while [ $# -gt 0 ]; do case "$1" in --part) k=${2%/*} ;; --out) o=$2 ;; esac; shift; done
    echo "table $k" > "$o/part-$k.tsv"; echo "archive $k" > "$o/part-$k.tar"; [ "${BADPART:-}" != "$k" ] || exit 1 ;;
  *) exec "$PY" "$@" ;;
esac'''}


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


class Launch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        cls.text = {s: (PKG / s / "submit_remote.sh").read_text() for s in MK.STEPS}
        files = {s: re.search(r'\nFILES="([^"]*)"\n', t)[1].split() for s, t in cls.text.items()}
        cls.repo = cls.base / "repo"
        for f in {*files["trial"], *files["all"]}:
            (cls.repo / f).parent.mkdir(parents=True, exist_ok=True)
            here = ROOT / f                                                                 # before the commit is pinned: this checkout's; then the bytes that the job will run
            (cls.repo / f).write_bytes(here.read_bytes() if MK.COMMIT == "0" * 40 and here.exists() else subprocess.run(
                [GIT, "-C", REPO, "cat-file", "blob", f"{'HEAD' if MK.COMMIT == '0' * 40 else MK.COMMIT}:{f}"], capture_output=True, check=True).stdout)
        (cls.repo / "not-listed.txt").write_text("the clone must not hold this file\n")
        (cls.repo / ".gitignore").write_text("__pycache__/\n")
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run([GIT, "-C", str(cls.repo), "-c", "core.hooksPath=/dev/null", *a], check=True)
        cls.c = subprocess.run([GIT, "-C", str(cls.repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        self.ps, self.shm, self.cfs = self.d / "ps", self.d / "shm", self.d / "cfs"
        for x in (self.ps, self.shm, self.cfs, self.d / "bin"):
            x.mkdir()
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)
        self.a_map()
        self.step = "trial"

    def a_map(self, name="missmap-20261227T010203Z"):
        """What the match leaves: its map in the project space, and on scratch the report, the list of sums and DONE."""
        (self.cfs / name).mkdir()
        m, run = self.cfs / name / "miss_map.npz", self.ps / name / "run"
        m.write_text("the map")
        self.sum = hashlib.sha256(m.read_bytes()).hexdigest()
        (run / "log").mkdir(parents=True)
        (run / "report.json").write_text(json.dumps({"passed": True, "sha256": {"miss_map.npz": self.sum}}))
        (run / "log/SHA256SUMS").write_text(f"{'0' * 64}  report.json\n{self.sum}  {m}\n")
        (run / "log/DONE").write_text("done\n")
        self.map, self.match = m, run

    def inputs(self):
        for f in (PKG / self.step / "inputs.txt").read_text().splitlines():
            p = self.ps / f.removeprefix(PS + "/")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("made up")

    def script(self, *edits):
        t = subst(self.text[self.step], (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"), (f"\nCFS={CFS} ", f"\nCFS={self.cfs} "),
                  ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"), ('do s=$(stat -L -c %s "$f")', f'do f={self.ps}/${{f#{PS}/}}; s=$(stat -L -c %s "$f")'), *edits)
        return re.sub(r"\nC=\S+ ", f"\nC={self.c} ", t)

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "OMP_", "MKL_", "OPENBLAS_"))}
        _, parts, limit, _, _ = MK.STEPS[self.step]
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=600,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), "PY": sys.executable, "JN": f"fv5d_{self.step}", "TL0": limit,
                                   "AR": "0" if parts == 1 else f"0-{parts - 1}", **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def runs(self):
        return sorted(self.ps.glob(f"fv5d-{self.step}-*"))

    def clear(self):
        for x in [*self.runs(), *self.cfs.glob("fv5d-*")]:
            shutil.rmtree(x)
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)

    def stops(self, why, cancelled=None, src=None, made=True, **env):
        self.clear()
        r = self.sh(f"echo $$ > {self.d}/pid\n" + (src or self.script()), "submit", **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
        self.assertEqual((list(self.shm.iterdir()), len(self.runs())), ([], int(made)))

    def submitted(self, **env):
        self.clear()
        r = self.sh(self.script(), "submit", **env)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        pw, = self.runs()
        return r, pw

    def job(self, pw, k, **env):
        sel, parts, _, _, last = MK.STEPS[self.step]
        return self.sh((pw / "code" / MK.PKG / "job.sh").read_text(), str(pw / "code"), self.c, str(pw / "run"), str(self.cfs / pw.name), sel, str(parts), str(last), str(self.map), self.sum,
                       SLURM_JOB_ID="777", SLURM_ARRAY_TASK_ID=str(k), **env)

    def test_from_the_submit_to_the_files_at_home(self):
        for self.step in MK.STEPS:
            sel, parts, limit, _, last = MK.STEPS[self.step]
            self.inputs()
            self.assertEqual(len(list(self.ps.glob("fv5d-trial-*/run/log/DONE-0"))), int(self.step == "all"))      # the trial of this loop's first round
            r, pw = self.submitted()
            store = self.cfs / pw.name
            self.assertEqual((store.stat().st_mode & 0o777, list(store.iterdir())), (0o700, []))
            n = len((PKG / self.step / "inputs.txt").read_text().splitlines())
            self.assertIn(f"\ninputs: {n} files, {7 * n} bytes\n", r.stdout)
            self.assertIn(f"\nmap={self.map} sha256={self.sum}\n", r.stdout)
            c, rel = self.calls()
            self.assertEqual(rel, "release 777")
            for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "--licenses=scratch,cfs", "-q regular", f"-t {limit}", f"-J fv5d_{self.step}", f"--array={'0' if parts == 1 else f'0-{parts - 1}'} ",
                      f"runs/job.sh {pw}/code {self.c} {pw}/run {store} {sel} {parts} {last} {self.map} {self.sum}"):
                self.assertIn(x, c)
            self.assertEqual((self.d / "scratch").read_text(), f"{pw} unset\n")      # what the job inherits: its folder, and no thread setting
            self.assertFalse((pw / "code/not-listed.txt").exists())
            self.assertIn(f"777|fv5d_{self.step}|PENDING\nSUBMITTED job=777 PW={pw} STORE={store}\n", r.stdout)
            (self.d / "calls").unlink()
            for k in range(parts):
                j = self.job(pw, k, BADPART="2")
                self.assertEqual((j.returncode, (pw / f"run/log/DONE-{k}").exists(), (pw / f"run/log/STOP-{k}").exists()), (2, False, True) if k == 2 else (0, True, False), j.stdout + j.stderr)
                self.assertIn(f"--select {sel} --part {k}/{parts} --out {pw}/run --store {store} --lanes 8 --last-start {last} --map {self.map} --map-sha256 {self.sum}", self.calls()[-1])
                for x, t in (("out", j.stdout), ("err", j.stderr)):
                    (pw / f"logs/job-{k}.{x}").write_text(t)
            again = self.job(pw, 0)
            self.assertEqual((again.returncode, "a run is never continued" in again.stdout), (2, True))
            r = self.sh(self.script(), "submit")
            self.assertEqual((r.returncode, "STOP this step has already started" in r.stdout), (2, True))
            f = self.sh(subst((PKG / self.step / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name)
            self.assertEqual(f.returncode, 0, f.stdout[-2000:] + f.stderr)
            (self.d / "s.out").write_text(f.stdout)
            home = self.d / f"home-{self.step}"
            u = subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack.py"), str(self.d / "s.out"), str(home), str(parts)], capture_output=True, text=True)
            self.assertEqual(u.returncode, 0, u.stderr)
            self.assertEqual({p.name: p.read_text() for p in home.iterdir()}, {f"part-{k}.{x}": f"{t} {k}\n" for k in range(parts) for x, t in (("tsv", "table"), ("tar", "archive"))}
                             | {"maps.tsv": "".join(f"{k}\t{self.sum}\n" for k in range(parts))})

    def test_the_job_refuses(self):
        self.inputs()
        for why, env in (("this job is [fv2d_first]", {"ME": "fv2d_first"}), ("a job small139* is queued", {"SQ": "small139"}), ("the Python is not", {"VERS": "python 3.9"})):
            _, pw = self.submitted()
            j = self.job(pw, 0, **env)
            self.assertEqual((j.returncode, f"STOP {why}" in j.stdout), (2, True), why + j.stdout + j.stderr)
            self.assertEqual(((pw / "run/log/STOP-0").exists(), (pw / "run/log/DONE-0").exists(), [c for c in self.calls() if "fv_batch" in c]), (True, False, []))
        _, pw = self.submitted()
        (pw / "code/nd-unfolding/x.py").write_text("x")
        self.assertIn("not clean", self.job(pw, 0).stdout)

    def test_what_must_be_there_first(self):
        """The match with one finished run whose report and sums name the same map; for the second step the finished trial."""
        self.inputs()
        good = (self.match / "report.json").read_text()
        for bad, why in ((good.replace("true", "false"), "the match's report and its list"), (good.replace(self.sum, "0" * 64), "the match's report and its list"), ("{}", "the match's report")):
            (self.match / "report.json").write_text(bad)
            self.stops(why, made=False)
        (self.match / "report.json").write_text(good)
        self.map.unlink()
        self.stops("no map", made=False)
        self.map.write_text("the map")
        (self.match / "log/DONE").unlink()
        self.stops("there isn't exactly one finished match", made=False)
        (self.match / "log/DONE").write_text("done\n")
        self.a_map("missmap-20261228T010203Z")
        self.stops("there isn't exactly one finished match", made=False)
        shutil.rmtree(self.match.parent)
        self.step = "all"
        self.inputs()
        self.stops("the trial has 0 parts done, not 1", made=False)

    def test_the_queue_and_the_room(self):
        self.inputs()
        for name, n in (("small139", "small139"), ("purity139", "purity139"), ("cov2d_x", "cov2d"), ("met_main", "met_"), ("missmap", "missmap"), ("fv5d_all", "fv5d_")):
            self.stops(f"a job {n}* is queued", SQ=name, made=False)
        self.stops("a job small139* is queued", SQ2="small139")                     # it came during the tests
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n", made=False)
        self.stops("iris: 0.75 node-h is above half", USED="3999.0", made=False)
        self.stops("the scratch room is under", NFILES="9999751", made=False)
        self.stops("with this run, scratch would be above", NFILES="9199751", made=False)
        self.stops("with this run, scratch would be above", KIB="19754752410", made=False)

    def test_the_clone_the_inputs_and_the_tests(self):
        self.inputs()
        self.stops("the tests did not pass", TRC="1")
        self.stops("the tests did not pass", NTEST="8")
        self.stops("the tests did not pass", NTEST2="8")
        self.stops("the tests did not pass", TOUT="OK (skipped=1)")
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.stops("after the checkout: the clone's files are not the listed ones", src=self.script(("nd-unfolding/s1_assemble.py\n", "nd-unfolding/s1_assembly.py\n")))
        self.stops("inputs.txt has another checksum", src=self.script((MK.sha((PKG / "trial/inputs.txt").read_bytes()), "0" * 64)))
        next(self.ps.glob("eav139-b1-run2/out/bank_v2/Flux_0_tdw.npy")).unlink()
        self.stops("no input ")

    def test_the_submission(self):
        self.inputs()
        by_name = "scancel -u josephrb -n fv5d_trial"
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled=by_name, SBRC="1", SBOUT=x)
        self.stops("sbatch printed", cancelled=by_name, SBOUT="error")
        self.stops("job 777 does not show TimeLimit=00:45:00", cancelled="scancel 777", TLIM="01:00:00")
        for x in ({"QOS": "gpu_regular"}, {"NN": "2"}, {"WHY": "Priority"}, {"ARR": "0-3"}):
            self.stops("job 777 is not a held array", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    def test_no_program_of_ours_is_missing_from_the_list(self):
        """Every import of one of our programs, also inside a function, names a listed file. The one exception stands in s5e_trace.py's own main, which no run calls."""
        listed = {f for f in re.search(r'\nFILES="([^"]*)"\n', self.text["trial"])[1].split() if f.endswith(".py")}
        names, at = {Path(x).stem for x in listed}, "HEAD" if MK.COMMIT == "0" * 40 else MK.COMMIT
        ours = {Path(x).stem for d in {str(Path(f).parent) for f in listed}
                for x in subprocess.run([GIT, "-C", REPO, "ls-tree", "--name-only", at, d + "/"], capture_output=True, text=True, check=True).stdout.splitlines() if x.endswith(".py")}
        self.assertGreater(len(ours), 100)
        gone = set()
        for f in listed:
            for node in ast.walk(ast.parse((self.repo / f).read_text())):
                for n in [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []:
                    if n.split(".")[0] in ours - names:
                        gone.add((Path(f).name, n))
        self.assertEqual(gone, {("s5e_trace.py", "s5c_coverage")})

    def test_the_generated_files(self):
        for args in (["mk_runs.py", "--check"], ["mk_steps.py", "--repo", REPO, "--check"]):
            r = subprocess.run([sys.executable, "-I", "-B", str(PKG / args[0]), *args[1:]], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertLessEqual(sum(float(x[3]) for x in MK.STEPS.values()), 8)          # the director's cap, 26 December 2026
        for _, parts, limit, hours, last in MK.STEPS.values():
            h, m, _ = map(int, limit.split(":"))
            self.assertEqual(parts * (h + m / 60), float(hours))
            self.assertLessEqual(last + 1200, 3600 * h + 60 * m)                      # the last run to start has 20 minutes

    def test_the_other_suites(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "test_check.py")], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr.splitlines()[-1]), (0, "OK"), r.stderr[-2000:])

    @unittest.skipIf(MK.COMMIT == "0" * 40, "the commit isn't pinned yet, so there are no launchers")
    def test_the_launchers_are_small139s(self):
        old = subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{MK.COMMIT}:{MK.SMALL}"], capture_output=True, check=True).stdout.decode()
        for step in MK.STEPS:
            new = (PKG / step / f"connect_fv5d_{step}.sh").read_text().splitlines()
            extra = [x for x in new if "STOPFILE" in x]
            self.assertEqual([x[:9] for x in extra], ["STOPFILE=", "[ ! -e \"$"])
            rest = [b.strip()[:8] for a, b in zip(old.splitlines(), [x for x in new if x not in extra], strict=True) if a != b]
            self.assertEqual(rest, ["# Versio", "# by mk_", "#   conn", "#   conn", "# submit", "OUTROOT=", "REPOROOT", "SL_SHA=", "SF_SHA=", '[[ "$PWN'][:7] + rest[7:])
            self.assertEqual((len(rest), [x[:7] for x in rest[7:9]], rest[9]), (10, ["SL_SHA=", "SF_SHA="], '[[ "$PWN'))
            self.assertIn("OUTROOT=/Users/josephbailey/ens-build-data/fv5d", new)
            self.assertLess(new.index(extra[1]), next(i for i, x in enumerate(new) if x.startswith("step s ")))

    @unittest.skipUnless(os.environ.get("FV_REAL"), "FV_REAL isn't set")
    def test_the_programs_tests_from_the_listed_files(self):
        self.inputs()
        r, _ = self.submitted(REAL="1")
        self.assertIn("== few_vars/test_fv_five.py rc=0", r.stdout)
        self.assertIn("== few_vars/test_fv_batch.py rc=0", r.stdout)


if __name__ == "__main__":
    unittest.main()
