#!/usr/bin/env python3
"""Tests of the login step, the job and the fetch, from the real command lines to the report. Local: no NERSC, no real input.

    python3 -B test_launch.py        (outside the repository: IC_REPO=<a clone with main>)

The login step runs for real on a made-up scratch with stand-in Slurm and quota commands and a made-up list; it runs the copy program's own tests; then
the job script runs as Slurm would start it, on made-up files, and the fetch prints its report."""
import hashlib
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
REPO = os.environ.get("IC_REPO") or str(PKG.parents[6])
sys.path.insert(0, str(PKG))
import mk_files as MF  # noqa: E402
import mk_launch as MK  # noqa: E402

PS, SHM = "/pscratch/sd/j/josephrb", "/dev/shm"
PY = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
PARENT = "/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209"
STANDINS = {
    "squeue": 'echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi',
    "sacct": 'printf "%s" "${SA:-}"',
    "cfsquota": '[ "$*" = m3246 ] || exit 9; echo "Project  Usage  Quota"; echo "${CFS:-m3246   94350   102400   92   39302257   75000000   52}"; exit "${CFSRC:-0}"',
    "lfs": 'echo "      /pscratch ${KIB:-19756829081}  21474836480 32212254720       - ${NFILES:-9199960}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 JobName=enscopy_inputs Account=m3246 TimeLimit=${TLIM:-01:00:00} QOS=${QOS:-xfer} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"'}


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


class Launch(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(self.clean)
        self.ps, self.shm, self.cfs = self.d / "ps", self.d / "shm", self.d / "cfs"
        for x in (self.ps, self.shm, self.cfs, self.d / "bin"):
            x.mkdir()
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)
        self.made = {"u1a/out/bkg.npz": b"b" * 5000, "b3/out/x.npz": b"xyz" * 3000}
        for n, b in self.made.items():
            (self.ps / n).parent.mkdir(parents=True)
            (self.ps / n).write_bytes(b)
        rows = ["order\tgroup\tpath\tbytes\tsha256\trecord"] + [
            f"{i}\tg\t{n}\t{len(b)}\t{hashlib.sha256(b).hexdigest()}\tr.json" for i, (n, b) in enumerate(self.made.items(), 1)]
        self.files = {n: (PKG / n).read_bytes() for n in MK.SENT} | {"files.tsv": ("\n".join(rows) + "\n").encode()}
        self.files["job.sh"] = subst(self.files["job.sh"].decode(), (f"\nPY={PY}\n", f"\nPY={sys.executable}\n"), (f"\nSRC={PS}\n", f"\nSRC={self.ps}\n"),
                                     (f"\nDEST={PARENT}/", f"\nDEST={self.cfs}/")).encode()

    def clean(self):
        subprocess.run(["chmod", "-R", "u+w", str(self.d)], check=True)
        shutil.rmtree(self.d)

    def script(self, *edits):
        text = subst(MK.submit(self.files).decode(), (f"\nP={PS}\n", f"\nP={self.ps}\n"), (f"\nSHM={SHM}\n", f"\nSHM={self.shm}\n"),
                     (f"umask 077\n", "umask 077\n" + f"echo $$ > {self.d}/pid\n"))
        return subst(text.replace(f"\nPY={PY}\n", f"\nPY={sys.executable}\n"), *edits)

    def sh(self, argv, src=None, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "PYTHON"))}
        return subprocess.run(argv, input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def clear(self):
        for x in self.ps.glob("incopy-*"):
            subprocess.run(["chmod", "-R", "u+w", str(x)], check=True)
            shutil.rmtree(x)
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)

    def submitted(self, mode="first"):
        (self.d / "calls").unlink(missing_ok=True)
        r = self.sh(["bash", "-s", mode], self.script())
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        return r, Path(re.search(r"\nSUBMITTED job=777 PW=(\S+)\n", r.stdout)[1])

    def stops(self, why, *edits, mode="first", cancelled=None, keep=False, **env):
        if not keep:
            self.clear()
        r = self.sh(["bash", "-s", mode], self.script(*edits), **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
        self.assertEqual(list(self.shm.iterdir()), [])

    def job(self, n="777"):
        """The job as sbatch was asked to start it, from the recorded command line."""
        line = self.calls()[0].split()
        i = next(i for i, x in enumerate(line) if x.endswith("/code/job.sh"))
        return self.sh(["bash", *line[i:]], SLURM_JOB_ID=n)

    def fetch(self, pw):
        return self.sh(["bash", "-s", "fetch", pw.name], subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n")))

    def test_from_the_submit_to_the_fetch(self):
        r, pw = self.submitted()
        self.assertRegex(r.stdout, r"Ran 8 tests in \S+\n\nOK\n")
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m3246", "-q xfer", "-C cron", "--licenses=SCRATCH", "--no-requeue", "-t 01:00:00", "-J enscopy_inputs", f"{pw}/code/job.sh {pw} first "):
            self.assertIn(x, c[0])
        self.assertIn("777|enscopy_inputs|PENDING\n", r.stdout)
        self.assertLessEqual(sum(1 for _ in pw.rglob("*")), 40)
        self.assertEqual(list(self.cfs.iterdir()), [])                             # the login step makes nothing in the project space
        f = self.fetch(pw)                                                         # before the job has started
        self.assertIn("== ABSENT run/DONE", f.stdout)
        j = self.job()
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
        dest = self.cfs / "inputs139-20261227"
        self.assertEqual({n: (dest / n).read_bytes() for n in self.made}, self.made)
        f = self.fetch(pw)
        self.assertEqual(f.returncode, 0, f.stdout + f.stderr)
        for n, b in self.made.items():
            s = hashlib.sha256(b).hexdigest()
            self.assertIn(f"\t{n}\t{len(b)}\t{self.ps}/{n}\t{dest}/{n}\t{s}\t{s}\t{s}\tr.json\tcopied\n", f.stdout)
        self.assertRegex(f.stdout, r"== cat run/DONE sha256=\S+ bytes=\d+\njob=777 files=2 bytes=14000 copied=2 already_there=0 ")
        self.assertIn("== ABSENT run/STOP", f.stdout)
        self.assertLessEqual(sum(1 for _ in pw.rglob("*")), 40)
        (self.d / "calls").unlink()
        self.stops("this copy was already submitted", keep=True)                   # a second first run
        time.sleep(1.1)                                                            # a new second, so a new run folder
        r, pw2 = self.submitted("repeat")
        self.assertNotEqual(pw, pw2)
        self.assertIn(f"{pw2}/code/job.sh {pw2} repeat ", self.calls()[0])
        j = self.job("778")
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
        self.assertIn("DONE job=778 files=2 bytes=14000 copied=0 already_there=2 ", j.stdout)

    def test_the_job_stops(self):
        _, pw = self.submitted()
        self.assertEqual(self.sh(["bash", f"{pw}/code/job.sh", str(pw), "first", "0" * 64], SLURM_JOB_ID="777").returncode, 2)
        self.assertIn("code/SHA256SUMS is not the submitted one", (pw / "run/STOP").read_text())
        (pw / "run/STOP").unlink()
        (pw / "code").chmod(0o700)
        (pw / "code/files.tsv").chmod(0o600)
        (pw / "code/files.tsv").write_text("x\n")
        self.assertEqual(self.job().returncode, 2)
        self.assertIn("a file of the package differs", (pw / "run/STOP").read_text())
        (pw / "code/files.tsv").write_bytes(self.files["files.tsv"])
        (self.ps / "b3/out/x.npz").write_bytes(b"XYZ" * 3000)
        j = self.job()
        self.assertEqual(j.returncode, 2)
        self.assertRegex((pw / "run/STOP").read_text(), r"^job=777 rc=1 STOP after the first write: .*x\.npz: the sha256 read at the source")
        self.assertFalse((pw / "run/DONE").exists())
        self.assertIn("== cat run/STOP", self.fetch(pw).stdout)

    def test_the_queue_the_quota_and_the_room(self):
        for name, shown in (("cov2d_x", "cov2d"), ("enscopy_inputs", "enscopy_"), ("enscopy_copy", "enscopy_")):
            self.stops(f"a job {shown}* is queued", SQ=name)
        self.assertEqual(list(self.ps.glob("incopy-*")), [])
        self.stops("a job cov2d* is queued", SQ2="cov2d_y")                        # it came during the tests
        self.stops("a cov2d or copy job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("a cov2d or copy job is unended", SA="9|enscopy_inputs|PENDING\n")
        self.stops("cfsquota gave no row", CFS="nothing")
        self.stops("cfsquota gave no row", CFSRC="1")
        self.stops("the scratch room is under", NFILES="9999980")
        self.stops("with this run, scratch would be above", NFILES="9199961")
        self.stops("with this run, scratch would be above", KIB="19756829082")
        self.stops("a repeat, but no earlier run", mode="repeat")
        self.stops("Slurm input variable SBATCH_QOS", SBATCH_QOS="x")
        self.assertEqual(list(self.ps.glob("incopy-*")), [])

    def test_the_files_sent_and_their_tests(self):
        self.stops("a file of the package did not arrive as sent", ("PROJECT = \"m3246\"\n", "PROJECT = \"m5425\"\n"))
        self.stops("the tests did not pass", ("\nNTESTS=8\n", "\nNTESTS=9\n"))
        good = self.files["copy_inputs.py"]
        self.files["copy_inputs.py"] = good.replace(b"os.O_NOATIME, out)", b"0, out)")     # a program that moves the access times
        self.stops("the tests did not pass")
        self.files["copy_inputs.py"] = good

    def test_the_submission(self):
        by_name = "scancel -u josephrb -n enscopy_inputs"
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled=by_name, SBRC="1", SBOUT=x)
        self.stops("sbatch printed", cancelled=by_name, SBOUT="error")
        self.stops("job 777 does not show TimeLimit=01:00:00", cancelled="scancel 777", TLIM="02:00:00")
        self.stops("job 777 does not show QOS=xfer", cancelled="scancel 777", QOS="regular_1")
        for x in ({"NN": "2"}, {"WHY": "Priority"}):
            self.stops("job 777 is not one held job on one node", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    def test_the_committed_scripts_and_list(self):
        self.assertEqual((PKG / "files.tsv").read_bytes(), MF.table(REPO))
        sub = MK.submit({n: (PKG / n).read_bytes() for n in MK.SENT})
        self.assertEqual((PKG / "submit_remote.sh").read_bytes(), sub)
        con = MK.connect(REPO, sub)
        self.assertEqual((PKG / "connect_incopy.sh").read_bytes(), con)
        old = subprocess.run(["git", "-C", REPO, "cat-file", "blob", f"{MK.C}:{MK.SMALL}"], capture_output=True, check=True).stdout.decode().splitlines()
        new = con.decode().splitlines()
        self.assertEqual(len(new), len(old) + 2)                                   # the stop file's name and its gate
        self.assertEqual(sum(a not in new for a in (x.replace("small139", "incopy") for x in old)), 11)
        self.assertNotRegex(sub.decode() + con.decode().split("\n# --- end of the block", 1)[1].split("TAPE_RE=")[0], r'(^|[/"\s=])[.]tape([/"\s]|$)')

    def test_no_listed_file_is_protected(self):
        spec = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/ensemble_copy.py"
        text = subprocess.run(["git", "-C", REPO, "cat-file", "blob", f"{MK.C}:{spec}"], capture_output=True, check=True).stdout
        old = {"__name__": "ensemble_copy"}
        exec(compile(text, "ensemble_copy.py", "exec"), old)                       # the older tool's fence and its list of 36 paths
        protected = old["protected_paths"]()
        rows = [x.split("\t") for x in (PKG / "files.tsv").read_text().splitlines()[1:]]
        self.assertEqual(len(rows), 62)
        for r in rows:
            old["fence"](f"{PS}/{r[2]}", protected, "source", resolve=False)
            old["fence"](f"{PARENT}/inputs139-20261227/{r[2]}", protected, "copy", resolve=False)


if __name__ == "__main__":
    unittest.main()
