#!/usr/bin/env python3
"""Tests of the login, job, fetch and unpack scripts. Local: no NERSC, no real input.

    python3 -B test_launch.py        (outside the repository: MM_REPO=<a clone with main>)

The login script runs for real on a made-up scratch with stand-in Slurm commands, against a made-up repository that holds the listed files. Then the job
script runs from that clone with the real programs on a small made-up bank with two playlists. Then the fetch and the unpacking."""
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

import numpy as np

PKG = Path(__file__).resolve().parent
ROOT = PKG.parents[7]
REPO = os.environ.get("MM_REPO") or str(ROOT)
sys.path.insert(0, str(PKG))
import mk_launch as MK  # noqa: E402

PS = "/pscratch/sd/j/josephrb"
VERS = "python 3.11.14 numpy 1.26.4"
GIT = shutil.which("git")
CFS = "/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226"
MANIFEST = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211/inputs-139.json"
STANDINS = {
    "squeue": 'case "$*" in *"%j %l"*) echo "${ME:-missmap 30:00}" ;; *) echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi ;; esac',
    "sacct": 'printf "%s" "${SA:-}"',
    "iris": 'echo "m5425 0.0 4000.0 ${USED:-319.3} 4000.0"',
    "lfs": 'echo "      /pscratch ${KIB:-19756747161}  21474836480 32212254720       - ${NFILES:-9199850}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "$SCRATCH ${OMP_NUM_THREADS:-unset}" > "$T/scratch"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 JobName=missmap Account=m5425 TimeLimit=${TLIM:-00:30:00} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"',
    "python3": '''case "$*" in
  *test_miss_map.py*) [ -z "${LITTER:-}" ] || echo x > "$(dirname "$3")/litter.txt"; echo "why"; echo "Ran ${NTEST:-15} tests in 1s"; echo "${TOUT:-OK}"; exit "${TRC:-0}" ;;
  *test_miss_job.py*) echo "Ran ${NTEST2:-5} tests in 1s"; echo OK ;;
  *"import json, sys"*) exec "$PY" "$@" ;;
  *"import sys, numpy"*) echo "${VERS:-''' + VERS + '''}" ;;
  *) exec "$PY" "$@" ;;
esac'''}


def bank(folder, fault=None):
    """A made-up bank: two playlists of 4 events, two missed in each, 167 variations. Returns the manifest's text."""
    gen = np.array([[0.1, 3, 0.1, 0.5, 1], [0.12, 3, 0.1, 0.5, 1], [0.2, 3, 0.1, 0.5, 1], [0.8, 3, 0.1, 0.5, 2],
                    [0.3, 3, 0.1, np.nan, 1], [0.9, 3, 0.2, 2.2, 1], [1.1, 3, 0.2, 2.2, 1], [0.2, 3, 0.2, 2.2, np.nan]], np.float32)
    order = np.array([2, 0, 3, 1, 6, 7, 5, 4])
    missed = np.array([0, 0, 1, 1, 0, 0, 1, 1], bool)
    if fault == "alike":
        gen[1] = gen[0]
    sys.path[:0] = [str(Path(REPO) / "nd-unfolding"), os.environ.get("MM_ND", "")]
    from s5p_stage1_inspect import AXES, FINE
    td = gen[order]
    np.savez(folder / "cv.npz", MCgen=gen, pass_reco=np.array([1, 1, 0, 0, 1, 1, 0, 0], bool), pass_truth=np.ones(8, bool),
             **{k: td[:, i] for i, k in enumerate(("td_pt", "td_pz", "td_ea", "td_q3", "td_w"))}, **{f"edges_{i}": np.asarray(FINE[a]) for i, a in enumerate(AXES)})
    central = np.array([2, 3, 5, 7, 11, 13, 17, 19], np.float32)
    for v in ["EtaNCEL_0", *(f"Flux_{i}" for i in range(166))]:
        own = central if v == "EtaNCEL_0" else central * np.float32(1.5 + 0.01 * int(v[5:]))
        wt = np.where(missed, central, own)
        if fault == "weight" and v == "Flux_7":
            wt[4] *= 2
        np.save(folder / f"{v}_wt.npy", wt)
        np.save(folder / f"{v}_tdw.npy", own[order])
        np.save(folder / f"{v}_wr.npy", central)
    return json.dumps({"inputs": [{"name": f"bank_v2/{p.name}", "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(folder.iterdir())]})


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
        cls.text = (PKG / "submit_remote.sh").read_text()
        cls.files = re.search(r'\nFILES="([^"]*)"\n', cls.text)[1].split()
        cls.repo = cls.base / "repo"
        cls.pin = re.search(r"\nC=([0-9a-f]{40}) ", cls.text)[1]
        cls.bank = cls.base / "bank"
        cls.bank.mkdir()
        manifest = bank(cls.bank)
        for f in cls.files:                                                                  # the bytes that the job will run, not this checkout's
            (cls.repo / f).parent.mkdir(parents=True, exist_ok=True)
            here = next((x for x in (Path(os.environ.get("MM_ND", "/none")).parent / f, Path(REPO) / f) if x.is_file()), None)
            got = here.read_bytes() if cls.pin == "0" * 40 and here else subprocess.run(
                [GIT, "-C", REPO, "cat-file", "blob", f"{'HEAD' if cls.pin == '0' * 40 else cls.pin}:{f}"], capture_output=True, check=True).stdout
            (cls.repo / f).write_bytes(got)
        names = [x["name"][8:] for x in json.loads(manifest)["inputs"] if not x["name"].endswith("_wr.npy")]
        cls.listed = "".join(f"{PS}/eav139-b1-run2/out/bank_v2/{x}\n" for x in names)
        (cls.repo / Path(MANIFEST).parents[1] / "missed-weights-20261226/match/inputs.txt").write_text(cls.listed)
        # the made-up bank's numbers go into the copy of miss_map.py and miss_job.py, and its manifest takes the real one's place
        (cls.repo / MANIFEST).write_text(manifest)
        m = cls.repo / "nd-unfolding/missed_event/miss_map.py"
        text = m.read_text()
        rows = re.search(r"\nPLAYLIST_ROWS = \{[^}]*\}\n", text)[0]
        m.write_text(subst(text, (rows, '\nPLAYLIST_ROWS = {"1A": 4, "1B": 4}\n'), ("EXPECTED_MISSED = 8_999_007", "EXPECTED_MISSED = 4"),
                           ("527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77", hashlib.sha256(manifest.encode()).hexdigest())))
        j = cls.repo / "nd-unfolding/missed_event/miss_job.py"
        j.write_text(subst(j.read_text(), ("NO_TRUE_VALUE = 2801 ", "NO_TRUE_VALUE = 2 ")))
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
        self.inputs = self.ps / "eav139-b1-run2/out/bank_v2"
        shutil.copytree(self.bank, self.inputs)
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)

    def script(self, text=None):
        return re.sub(r"\nC=\S+ ", f"\nC={self.c} ", subst(text or self.text, (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                                                          (f"\nCFS={CFS} ", f"\nCFS={self.d}/cfs/map "),
                                                          (f"\nINPUTS_SHA={hashlib.sha256((PKG / 'inputs.txt').read_bytes()).hexdigest()} ", f"\nINPUTS_SHA={hashlib.sha256(self.listed.encode()).hexdigest()} "), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n")))

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "OMP_", "MKL_", "OPENBLAS_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), "PY": sys.executable, **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def runs(self):
        return sorted(self.ps.glob("missmap-*"))

    def store(self, pw):
        return self.d / "cfs/map" / pw.name

    def clear(self):
        shutil.rmtree(self.d / "cfs/map", ignore_errors=True)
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

    def job(self, pw, commit=None, **env):
        src = subst((pw / f"code/{Path(MANIFEST).parents[1]}/missed-weights-20261226/match/job.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n"),
                    ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"))
        return self.sh(src, str(pw / "code"), commit or self.c, str(pw / "run"), str(self.store(pw)), SLURM_JOB_ID="777", **env)

    def fetch(self, pw):
        return self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name)

    def test_the_programs_own_tests(self):
        where = Path(os.environ.get("MM_ND") or ROOT / "nd-unfolding") / "missed_event"
        for name, n in (("test_miss_map.py", 15), ("test_miss_job.py", 5)):
            r = subprocess.run([sys.executable, "-I", "-B", str(where / name)], capture_output=True, text=True)
            self.assertEqual((r.returncode, f"Ran {n} tests in " in r.stderr, r.stderr.splitlines()[-1]), (0, True, "OK"), r.stderr[-2000:])

    def test_from_the_submit_to_the_report_at_home(self):
        r, pw = self.submitted()
        store = self.store(pw)
        self.assertEqual((store.stat().st_mode & 0o777, list(store.iterdir())), (0o700, []))
        self.assertRegex(r.stdout, r"\ninputs: 335 files, \d+ bytes, in ")
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 00:30:00", "-J missmap", f"match/job.sh {pw}/code {self.c} {pw}/run {store}"):
            self.assertIn(x, c[0])
        self.assertEqual((self.d / "scratch").read_text(), f"{pw} unset\n")          # what the job inherits: its folder, and no thread setting
        self.assertFalse((pw / "code/not-listed.txt").exists())
        self.assertIn(f"777|missmap|PENDING\nSUBMITTED job=777 PW={pw} STORE={store}\n", r.stdout)
        (self.d / "calls").unlink()
        inputs = list(self.inputs.iterdir())
        for x in inputs:
            os.utime(x, (1e9, 1.1e9))                                              # last read before the last change: a normal read would move it
        j = self.job(pw)
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
        self.assertEqual({x.stat().st_atime for x in inputs}, {1e9})
        self.assertEqual(list(self.shm.iterdir()), [])                             # the copies are gone
        self.assertEqual([x.name for x in store.iterdir()], ["miss_map.npz"])
        with np.load(store / "miss_map.npz") as z:
            self.assertEqual((z["truth_row"].tolist(), z["missed"].tolist()), ([1, 3, 0, 2, 7, 6, 4, 5], [False, False, True, True] * 2))
        self.assertIn("335 files", (pw / "run/log/copy.log").read_text())
        self.assertIn("all matched; missed ones among them: 1", (pw / "run/log/check.log").read_text())
        self.assertIn(f"  {store}/miss_map.npz\n", (pw / "run/log/SHA256SUMS").read_text())
        self.assertEqual(sorted(x.name for x in (pw / "run").iterdir()), ["log", "report.json"])
        again = self.job(pw)
        self.assertEqual(again.returncode, 2)
        self.assertIn("a run is never continued", again.stdout)
        self.stops("this job has already started", keep=True)
        for x, t in (("out", j.stdout), ("err", j.stderr)):
            (pw / f"logs/job-777.{x}").write_text(t)
        f = self.fetch(pw)
        self.assertEqual(f.returncode, 0, f.stdout[-2000:] + f.stderr)
        out, home = self.d / "s.out", self.d / "report.json"
        out.write_text(f.stdout)
        run = [sys.executable, "-I", "-B", str(PKG / "unpack.py"), str(out)]
        self.assertEqual(subprocess.run([*run, str(home)], capture_output=True).returncode, 0)
        self.assertEqual(home.read_bytes(), (pw / "run/report.json").read_bytes())
        self.assertTrue(json.loads(home.read_text())["passed"])
        self.assertNotEqual(subprocess.run([*run, str(home)], capture_output=True).returncode, 0)         # an existing file
        i = f.stdout.index("== base64 run/report.json")
        k = f.stdout.index("\n", i) + 1
        for bad in (f.stdout[:k] + ("A" if f.stdout[k] != "A" else "B") + f.stdout[k + 1:], f.stdout[:i]):  # a changed byte; no report
            out.write_text(bad)
            self.assertNotEqual(subprocess.run([*run, str(self.d / "home2")], capture_output=True).returncode, 0)
            self.assertFalse((self.d / "home2").exists())

    def test_the_job_refuses_or_stops(self):
        for why, env, started in (("this job is [missmap 1:00:00]", {"ME": "missmap 1:00:00"}, False), ("a job small139* is queued", {"SQ": "small139"}, False),
                                  ("the Python is not", {"VERS": "python 3.9"}, True)):
            _, pw = self.submitted()
            j = self.job(pw, **env)
            self.assertEqual((j.returncode, f"STOP {why}" in j.stdout), (2, True), why + j.stdout + j.stderr)
            self.assertEqual(((pw / "run/log/STOP").exists(), (pw / "run/log/DONE").exists()), (started, False), why)
        _, pw = self.submitted()
        (self.store(pw) / "x").write_text("x")
        self.assertIn("isn't an empty folder", self.job(pw).stdout)
        _, pw = self.submitted()
        (pw / "code/nd-unfolding/x.py").write_text("x")
        self.assertIn("not clean", self.job(pw).stdout)
        _, pw = self.submitted()
        (self.inputs / "Flux_3_tdw.npy").write_bytes((self.inputs / "Flux_4_tdw.npy").read_bytes())
        self.assertIn("STOP the copy of the inputs", self.job(pw).stdout)
        self.assertIn("Flux_3_tdw.npy has sha256", (pw / "run/log/copy.log").read_text())
        self.assertEqual((list(self.shm.iterdir()), list(self.store(pw).iterdir())), ([], []))

    def test_a_failed_match_leaves_no_map_and_says_why(self):
        """The bank's sums are those of the manifest in the clone, so the fault goes into both."""
        for fault, has_report in (("alike", False), ("weight", True)):
            _, pw = self.submitted()
            shutil.rmtree(self.inputs)
            self.inputs.mkdir()
            manifest = bank(self.inputs, fault)
            m = pw / "code/nd-unfolding/missed_event/miss_map.py"
            m.write_text(re.sub(r'\nMANIFEST_SHA256 = "\w+"\n', f'\nMANIFEST_SHA256 = "{hashlib.sha256(manifest.encode()).hexdigest()}"\n', m.read_text()))
            (pw / "code" / MANIFEST).write_text(manifest)
            for a in (["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "y"]):
                subprocess.run([GIT, "-C", str(pw / "code"), "-c", "core.hooksPath=/dev/null", *a], check=True, capture_output=True)
            j = self.job(pw, commit=subprocess.run([GIT, "-C", str(pw / "code"), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip())
            self.assertEqual((j.returncode, "STOP the match failed" in j.stdout), (2, True), j.stdout + j.stderr)
            self.assertEqual((list(self.shm.iterdir()), list(self.store(pw).iterdir())), ([], []))
            self.assertEqual(((pw / "run/report.json").exists(), (pw / "run/log/explain.log").exists()), (has_report, not has_report))
            for x in ("out", "err"):
                (pw / f"logs/job-777.{x}").write_text("x\n")
            f = self.fetch(pw)
            self.assertEqual(f.returncode, 0 if has_report else 3)
            self.assertIn("Checks failed for Flux_7" if has_report else "1A, as they stand: 2 simulated and 2 true events share their coordinates; 0 different", f.stdout)
            shutil.rmtree(self.inputs)
            shutil.copytree(self.bank, self.inputs)

    def test_the_queue_and_the_room(self):
        for name in ("small139", "purity139", "cov2d_x", "met_main", "missmap"):
            self.stops(f"a job {name.split('_x')[0].split('main')[0]}* is queued", SQ=name)
            self.assertEqual(self.runs(), [])
        self.stops("a job small139* is queued", SQ2="small139")                     # it came during the tests
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("iris: 0.5 node-h is above half", USED="3999.5")
        self.stops("the scratch room is under", NFILES="9999851")
        self.stops("with this run, scratch would be above", NFILES="9199851")
        self.stops("with this run, scratch would be above", KIB="19756747162")
        self.assertEqual(self.runs(), [])

    def test_the_clone_the_inputs_and_the_tests(self):
        self.stops("the tests did not pass", TRC="1")
        self.stops("the tests did not pass", NTEST="14")
        self.stops("the tests did not pass", NTEST2="4")
        self.stops("the tests did not pass", TOUT="OK (skipped=1)")
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.stops("after the checkout: the clone's files are not the listed ones", src=subst(self.script(), ("nd-unfolding/s1_assemble.py\n", "nd-unfolding/s1_assembly.py\n")))
        good = hashlib.sha256(self.listed.encode()).hexdigest()
        self.stops("inputs.txt has another checksum", src=subst(self.script(), (good, "0" * 64)))
        self.stops("inputs.txt doesn't name the manifest's files", src=subst(self.script(), ('.endswith(("_wt.npy", "_tdw.npy"))', '.endswith(("_wt.npy", "_wr.npy"))')))
        (self.inputs / "Flux_9_wt.npy").unlink()
        self.stops("no input ")

    def test_the_list_of_inputs(self):
        """inputs.txt names cv.npz and both weight files of the 167 variations, as in the real manifest, by their full paths."""
        real = json.loads(subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"HEAD:{MANIFEST}"], capture_output=True, check=True).stdout)["inputs"]
        want = [f"{PS}/eav139-b1-run2/out/{x['name']}" for x in real if re.fullmatch(r"bank_v2/(cv\.npz|\w+_(wt|tdw)\.npy)", x["name"])]
        self.assertEqual((PKG / "inputs.txt").read_text().splitlines(), want)
        self.assertEqual((len(want), len(set(want))), (335, 335))

    def test_the_submission(self):
        by_name = "scancel -u josephrb -n missmap"
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled=by_name, SBRC="1", SBOUT=x)
        self.stops("sbatch printed", cancelled=by_name, SBOUT="error")
        self.stops("job 777 does not show TimeLimit=00:30:00", cancelled="scancel 777", TLIM="01:00:00")
        for x in ({"QOS": "gpu_regular"}, {"NN": "2"}, {"WHY": "Priority"}):
            self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    @unittest.skipIf(re.search(r"\nC=0{40} ", (PKG / "submit_remote.sh").read_text()), "the commit isn't pinned yet, so there is no launcher")
    def test_the_launcher_is_small139s(self):
        body = MK.generate(REPO)
        self.assertEqual((PKG / "connect_missmap.sh").read_bytes(), body)
        old = subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{self.pin}:{MK.SMALL}"], capture_output=True, check=True).stdout.decode()
        old, new = old.replace("small139", "missmap").splitlines(), body.decode().splitlines()
        extra = [x for x in new if "STOPFILE" in x]
        self.assertEqual([x[:9] for x in extra], ["STOPFILE=", "[ ! -e \"$"])
        rest = [b for a, b in zip(old, [x for x in new if x not in extra], strict=True) if a != b]
        self.assertEqual([x[:7] for x in rest], ["# The m", "# by mk", "# submi", "OUTROOT", "REPOROO", "SL_SHA=", "SF_SHA="])
        self.assertEqual(rest[3], "OUTROOT=/Users/josephbailey/ens-build-data/missmap")
        self.assertLess(new.index(extra[1]), next(i for i, x in enumerate(new) if x.startswith("step s ")))


if __name__ == "__main__":
    unittest.main()
