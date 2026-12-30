#!/usr/bin/env python3
"""Tests of the login step, the job, the fetch and the table, on made-up events and with stand-ins for Slurm: python3 -B test_launch.py. No NERSC.
Outside the repository: WC_REPO=<a clone with main>."""
import contextlib
import hashlib
import io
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
REPO = os.environ.get("WC_REPO") or str(PKG.parents[6])
sys.path.insert(0, str(PKG))
import mk_launch as MK  # noqa: E402
import table as TB  # noqa: E402
import test_int_types as TI  # noqa: E402

PS, PY = "/pscratch/sd/j/josephrb", "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
TABLE_SHA = "a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e"
COPY = "/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209"
STANDINS = {
    "squeue": 'echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi',
    "sacct": 'printf "%s" "${SA:-}"',
    "iris": 'echo "Project  Role  x  Used  Allocated"; echo "m5425  user  1  ${USED:-100.0}  ${ALLOC:-200.0}"',
    "lfs": 'echo "      /pscratch ${KIB:-19756829081}  21474836480 32212254720       - ${NFILES:-9199960}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; '
                'echo "JobId=777 JobName=int_types Account=${AC:-m5425} TimeLimit=${TLIM:-00:30:00} QOS=${QOS:-shared} NumNodes=${NN:-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"'}


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


def digest(b):
    return hashlib.sha256(b).hexdigest()


class Launch(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(self.clean)
        self.ps, self.cfs = self.d / "ps", self.d / "cfs"
        self.ps.mkdir(); (self.d / "bin").mkdir()
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n"); (self.d / "bin" / n).chmod(0o755)
        self.e = TI.Types("test_the_table"); self.e.setUp(); self.addCleanup(self.e.doCleanups)
        self.want = self.e.run_it()                                            # the same events, counted without the job; the made-up files lie in self.e.d
        s1, tab = self.cfs / "permanent-mp2-s1-20261228/measurement-paper/phase1/mp2/s1", self.cfs / "permanent139-2to5-20261226/ensemble-refree-leg-20261211/main/table"
        s1.mkdir(parents=True); tab.mkdir(parents=True)
        for p in self.e.d.glob("s1_*.npz"):
            shutil.copy(p, s1)
        shutil.copy(self.e.d / "table.npz", tab / "of_inputs_5d_v2.table.npz")
        self.s1, self.tab = s1, tab / "of_inputs_5d_v2.table.npz"
        self.files = {n: (PKG / n).read_bytes() for n in MK.SENT} | {"s1.sha256": (self.e.d / "sums.txt").read_bytes(), "regions.npz": (self.e.d / "r.npz").read_bytes()}
        self.files["job.sh"] = subst(self.files["job.sh"].decode(), (f"\nPY={PY}\n", f"\nPY={sys.executable}\n"), (f"\nCOPY={COPY}\n", f"\nCOPY={self.cfs}\n"), (TABLE_SHA, self.e.sha)).encode()

    def clean(self):
        subprocess.run(["chmod", "-R", "u+w", str(self.d)], check=True)
        shutil.rmtree(self.d)

    def sh(self, argv, src=None, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "PYTHON"))}
        return subprocess.run(argv, input=src, capture_output=True, text=True, timeout=120, env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def submit(self, *edits, **env):
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)
        return self.sh(["bash", "-s", "submit"], subst(MK.submit(self.files).decode(), (f"\nP={PS}\n", f"\nP={self.ps}\n"), *edits), **env)

    def clear(self):
        for x in self.ps.iterdir():
            subprocess.run(["chmod", "-R", "u+w", str(x)], check=True); shutil.rmtree(x)

    def submitted(self):
        r = self.submit()
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-1000:])
        return Path(re.search(r"\nSUBMITTED job=777 PW=(\S+)\n", r.stdout)[1])

    def job(self, pw):
        line = self.calls()[0].split()
        r = self.sh(["bash", *line[next(i for i, x in enumerate(line) if x.endswith("/code/job.sh")):]], SLURM_JOB_ID="777")
        (pw / "logs/job-777.out").write_text(r.stdout); (pw / "logs/job-777.err").write_text(r.stderr)
        return r

    def fetch(self, name):
        return self.sh(["bash", "-s", "fetch", name], subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n")))

    def test_from_the_submit_to_the_table(self):
        before = {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in self.cfs.rglob("*")}
        pw = self.submitted()
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-q shared", "-C cpu", "-N 1 -n 1 -c 16 --mem=32G", "--licenses=scratch,cfs", "--no-requeue", "-t 00:30:00", "-J int_types", f"{pw}/code/job.sh {pw} "):
            self.assertIn(x, c[0])
        j = self.job(pw)
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
        self.assertIn("DONE job=777\n", j.stdout)
        self.assertEqual({p: (p.stat().st_mtime_ns, p.stat().st_size) for p in self.cfs.rglob("*")}, before)
        self.assertLessEqual(sum(1 for _ in pw.rglob("*")), 40)
        f = self.fetch(pw.name)
        self.assertEqual(f.returncode, 0, f.stdout + f.stderr)
        got = f.stdout.split("== FILE run/types.json ")[1].split("\n", 1)[1].split("\n== END run/types.json")[0]
        self.assertEqual(json.loads(got), self.want)
        self.assertIn("== ABSENT run/STOP", f.stdout)
        self.assertRegex(f.stdout, r"types.log [^\n]*\nDONE 6000 events: p_T and p_parallel equal in every row")
        r = self.submit(); self.assertEqual(r.returncode, 2); self.assertIn("STOP this job was already submitted", r.stdout); self.assertEqual(self.calls(), [])
        self.assertEqual(self.fetch("inttypes-1").returncode, 2)

    def test_the_job_stops(self):
        def bad(why, p, new):
            old, mode = p.read_bytes(), p.stat().st_mode
            p.chmod(0o600); p.write_bytes(new(old)); p.chmod(mode)
            for x in (pw / "run").iterdir():
                x.unlink()
            j = self.job(pw)
            p.chmod(0o600); p.write_bytes(old); p.chmod(mode)
            self.assertEqual(j.returncode, 2); self.assertRegex((pw / "run/STOP").read_text(), why)
            self.assertFalse((pw / "run/DONE").exists() or (pw / "run/types.json").exists())
        pw = self.submitted()
        flip = lambda b: b[:-9] + bytes([b[-9] ^ 1]) + b[-8:]  # noqa: E731
        bad("int_types.py, rc=2: STOP .*s1_7.npz is not at its sha256", self.s1 / "s1_7.npz", flip)
        bad("int_types.py, rc=2: STOP .*table.npz is not at its sha256", self.tab, flip)
        bad("a file of the package differs", pw / "code/int_types.py", lambda b: b + b"\n")
        bad("code/SHA256SUMS is not the submitted one", pw / "code/SHA256SUMS", lambda b: b + b"\n")
        (pw / "run/STOP").unlink(missing_ok=True); self.tab.rename(self.d / "away")
        self.assertEqual(self.job(pw).returncode, 2); self.assertIn("a permanent copy isn't there", (pw / "run/STOP").read_text())

    def test_the_login_step_stops(self):
        def stops(why, *edits, cancelled=None, **env):
            self.clear()
            r = self.submit(*edits, **env)
            self.assertEqual(r.returncode, 2, r.stdout[-1000:]); self.assertIn(f"STOP {why}", r.stdout); self.assertNotIn("SUBMITTED", r.stdout)
            self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
            if not cancelled:
                self.assertEqual(self.calls(), [])
        stops("a job cov2d* is queued", SQ="cov2d_x"); stops("a job int_types* is queued", SQ="int_types"); stops("a job cov2d* is queued", SQ2="cov2d_y")
        stops("a cov2d job or an earlier one", SA="9|cov2d_a|RUNNING\n"); stops("a cov2d job or an earlier one", SA="9|int_types|PENDING\n")
        stops("iris: 0.1 node-h", USED="199.9"); stops("iris: 0.1 node-h", ALLOC="many")
        stops("the scratch room is under", NFILES="9999970"); stops("with this run, scratch would be above", NFILES="9199961"); stops("with this run, scratch would be above", KIB="19756829082")
        stops("Slurm input variable SBATCH_QOS", SBATCH_QOS="x")
        stops("a file of the package did not arrive as sent", ("MISSING = -9999.0 ", "MISSING = -9998.0 "))
        by_name = "scancel -u josephrb -n int_types"
        stops("sbatch failed", cancelled=by_name, SBRC="1", SBOUT=" "); stops("sbatch printed", cancelled=by_name, SBOUT="error")
        stops("job 777 does not show TimeLimit", cancelled="scancel 777", TLIM="02:00:00"); stops("job 777 does not show Account", cancelled="scancel 777", AC="m3246")
        for x in ({"NN": "2"}, {"WHY": "Priority"}, {"QOS": "regular_1"}):
            stops("job 777 is not one held shared job", cancelled="scancel 777", **x)
        stops("release 777", cancelled="scancel 777", RELRC="1")

    def test_the_table(self):
        s, n = np.array(self.want["cross_section"]), np.array(self.want["number"])
        out = self.e.d / "out.json"
        np.savez(self.d / "home.npz", cross_section=s.sum(axis=1, keepdims=True), number=n.sum(axis=1, keepdims=True))
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(TB.main([str(out), str(self.d / "home.npz")]), 0)
        rows = [x for x in said.getvalue().splitlines() if x.startswith("| ")]
        self.assertEqual((rows[0], len(rows)), ("| region | QE | 2p2h | RES | DIS | other | events |", 19))
        self.assertEqual(self.want["codes"], [1, 2, 3, 4, 6, 8])
        for i, x in enumerate(rows[1:]):
            c = [float(y.split(" ± ")[0]) for y in x.split(" | ")[1:6]]
            np.testing.assert_allclose(c, 100 * np.array([s[i, 0], s[i, 5], s[i, 1], s[i, 2], s[i, 3] + s[i, 4]]) / s[i].sum(), atol=.051)
        moved = n.copy(); moved[0, 0] += 1; moved[1, 0] -= 1                                # one event in another region, the same number in all
        for k, x in (("cross_section", s * (1 + 1e-8)), ("number", n + np.eye(18, 6, dtype=int)), ("number", moved)):
            np.savez(self.d / "home.npz", **{"cross_section": s.sum(axis=1), "number": n.sum(axis=1), k: x.sum(axis=1)})
            with self.assertRaisesRegex(SystemExit, "STOP"):
                TB.main([str(out), str(self.d / "home.npz")])

    def test_the_uncertainty(self):
        """Against 4,000 repetitions with Poisson numbers of events."""
        g = np.random.default_rng(3)
        w, k = g.uniform(.5, 2, 400), g.integers(0, 3, 400)
        many = np.array([[np.sum((w * x)[k == j]) for j in range(3)] for x in g.poisson(1, (4000, 400))])
        t = {"codes": [1, 2, 8], "rows": ["a"], "events": 400, "rows_that_differ": {}, "number": [np.bincount(k).tolist()], "cross_section": [np.bincount(k, w).tolist()], "squares": [np.bincount(k, w * w).tolist()]}
        (self.d / "t.json").write_text(json.dumps(t))
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            TB.main([str(self.d / "t.json")])
        got = [float(x) for x in re.findall(r"± ([0-9.]+)", said.getvalue())]
        sd = 100 * np.std(many / many.sum(axis=1, keepdims=True), axis=0)
        np.testing.assert_allclose([got[0], got[2], got[1]], sd, rtol=.06); self.assertEqual(got[3:], [0, 0])


class Committed(unittest.TestCase):
    def test_the_scripts(self):
        self.assertEqual(MK.main(["--repo", REPO, "--check"]), 0)
        for n in ("submit_remote.sh", "fetch_remote.sh"):
            self.assertNotRegex((PKG / n).read_text(), r'(^|[/"\s=])[.]tape([/"\s]|$)')
        self.assertEqual(len((PKG / "s1.sha256").read_text().splitlines()), 12)
        mine = subprocess.run(["git", "-C", REPO, "show", f"{MK.C}:docs/orchestration/state/measurement-paper/phase1/mp2/s1_npz_sha256.txt"], capture_output=True, check=True).stdout
        self.assertEqual((PKG / "s1.sha256").read_bytes(), mine)


if __name__ == "__main__":
    unittest.main(warnings="ignore")
