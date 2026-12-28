#!/usr/bin/env python3
"""Tests of the login step, the job and the fetch, from the real command lines to the report. Local: no NERSC, no real input.

    python3 -B test_launch.py        (outside the repository: WP_REPO=<a clone with main>)

The login step runs for real on a made-up scratch with stand-in Slurm and quota commands; it runs the packing program's own tests. Then the job
script runs as Slurm would start it, on made-up unfoldings, with both tasks side by side, and the fetch prints its report.
WP_WHEEL=<the real wheel>, with a Python 3.11.14 and numpy 1.26.4, runs it with the real wheel and version check; otherwise a wheel is made of the h5py here."""
import csv
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

PKG = Path(__file__).resolve().parent
REPO = os.environ.get("WP_REPO") or str(PKG.parents[6])
sys.path.insert(0, str(PKG))
import mk_launch as MK  # noqa: E402
try:                                                        # the hosted runner has no h5py: there only the last class runs
    import h5py
    import numpy as np
    import test_pack as TP
except ImportError:
    h5py = None

PS, SHM = "/pscratch/sd/j/josephrb", "/dev/shm"
PY = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
STORE = "/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228"
WANT = "python 3.11.14 numpy 1.26.4 h5py 3.13.0"
STANDINS = {
    "squeue": 'echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi',
    "sacct": 'printf "%s" "${SA:-}"',
    "iris": 'echo "Project  Role  x  Used  Allocated"; echo "m5425  user  1  ${USED:-100.0}  ${ALLOC:-200.0}"',
    "cfsquota": '[ "$*" = m3246 ] || exit 9; echo "Project  Usage  Quota"; echo "${CFS:-m3246   94350   102400   92   39302257   75000000   52}"; exit "${CFSRC:-0}"',
    "lfs": 'echo "      /pscratch ${KIB:-19756829081}  21474836480 32212254720       - ${NFILES:-9199960}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 JobName=weights_pack Account=${AC:-m5425} TimeLimit=${TLIM:-01:00:00} QOS=${QOS:-regular_1} NumNodes=${NN:-2-2} JobState=PENDING Reason=${WHY:-JobHeldUser} x"',
    # both tasks at once, as on two nodes; HOOK runs before the step it names
    "srun": 'echo "srun $*" >> "$T/steps"; while [ "$1" != "${1#-}" ]; do case $1 in -N|-n) shift 2 ;; *) shift ;; esac; done; '
            'for s in "$@"; do step=$s; done; [ "$step" != "${HOOK:-}" ] || bash "$T/hook.sh" || { echo "THE HOOK FAILED"; exit 9; }; '
            'SLURM_PROCID=0 "$@" & a=$!; SLURM_PROCID=1 "$@"; r=$?; wait $a || r=$?; exit $r'}


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


def wheel() -> bytes:
    if os.environ.get("WP_WHEEL"):
        return Path(os.environ["WP_WHEEL"]).read_bytes()
    out, here = io.BytesIO(), Path(h5py.__file__).parent
    with zipfile.ZipFile(out, "w") as z:
        for top in (here, here.parent / "h5py.libs"):
            for p in sorted(top.rglob("*")) if top.is_dir() else []:
                if p.is_file() and "__pycache__" not in p.parts and "tests" not in p.parts:
                    z.write(p, p.relative_to(here.parent))
    return out.getvalue()


@unittest.skipUnless(h5py, "h5py isn't installed here")
class Launch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """The made-up unfoldings, once: 20 columns or more in three files, with the constants where the job expects them."""
        cls.top = Path(tempfile.mkdtemp()).resolve()
        cls.made = TP.sources(cls.top)
        cls.wheel = wheel()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.top)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(self.clean)
        self.ps, self.shm, self.cfs = self.d / "ps", self.d / "shm", self.d / "cfs"
        for x in (self.ps, self.shm, self.cfs, self.d / "bin"):
            x.mkdir()
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)
        self.store, src = self.cfs / "unbinned", self.made["src"]
        rows = [dict(r) for r in self.made["rows"]]
        for r in rows:                                                              # the scale's file comes with the package, as in the real list
            if r["scale"] != "-":
                r["scale"] = f"{self.store}/minos-0.npy"
        TP.write(self.d / "list.tsv", rows)
        self.rows = rows
        self.files = {n: (PKG / n).read_bytes() for n in MK.TEXT} | {
            "list.tsv": (self.d / "list.tsv").read_bytes(), "edges.npz": (src / "edges.npz").read_bytes(),
            "minos-0.npy": (src / "scale.npy").read_bytes(), "minos-1.npy": (src / "scale.npy").read_bytes(),
            "central-table.txt": f"{self.made['central'][1]}  {self.made['central'][0]}\n".encode()}
        self.files["job.sh"] = subst(self.files["job.sh"].decode(), (f"\nPY={PY}\n", f"\nPY={sys.executable}\n"), (f"\nSTORE={STORE}\n", f"\nSTORE={self.store}\n"),
                                     (f"\nSHM={SHM}\n", f"\nSHM={self.shm}\n"), (f'\nWANT="{WANT}"\n', f'\nWANT="{self.want()}"\n'), ("xargs -P 21", "xargs -P 2")).encode()
        self.files["pack_weights.py"] = subst(self.files["pack_weights.py"].decode(), ('\nSCRATCH = "/pscratch/" ', f'\nSCRATCH = "{self.top}/" ')).encode()

    def want(self):
        return WANT if os.environ.get("WP_WHEEL") else f"python {sys.version.split()[0]} numpy {np.__version__} h5py {h5py.__version__}"

    def clean(self):
        subprocess.run(["chmod", "-R", "u+w", str(self.d)], check=True)
        shutil.rmtree(self.d)

    def script(self, *edits):
        text = subst(MK.submit(self.files).decode(), (f"\nP={PS}\n", f"\nP={self.ps}\n"), (f"\nSHM={SHM}\n", f"\nSHM={self.shm}\n"), (f"\nSTORE={STORE}\n", f"\nSTORE={self.store}\n"),
                     ("\nWHEEL_BYTES=4509058\n", f"\nWHEEL_BYTES={len(self.wheel)}\n"),
                     (f"{MK.WHEEL_SHA}  h5py.whl\n", f"{hashlib.sha256(self.wheel).hexdigest()}  h5py.whl\n"), ("umask 077\n", f"umask 077\necho $$ > {self.d}/pid\n"))
        return subst(text.replace(f"\nPY={PY}\n", f"\nPY={sys.executable}\n"), *edits)

    def sh(self, argv, src=None, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "PYTHON"))}
        r = subprocess.run(argv, input=src, capture_output=True, timeout=300,
                           env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), **env})
        r.stdout, r.stderr = r.stdout.decode(errors="replace"), r.stderr.decode(errors="replace")
        return r

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def clear(self):
        for x in self.ps.glob("wpack-*"):
            subprocess.run(["chmod", "-R", "u+w", str(x)], check=True)
            shutil.rmtree(x)
        for x in ("calls", "asked", "steps"):
            (self.d / x).unlink(missing_ok=True)

    NTESTS = len(re.findall("\n    def test_", (PKG / "test_pack.py").read_text()))
    FAST = ('timeout 300 "$PY" -s -B "$PW/code/test_pack.py"', f"printf 'Ran {NTESTS} tests in 0s\\n\\nOK\\n'")

    def submitted(self, *edits, **env):
        r = self.sh(["bash", "-s", "submit"], self.script(*edits).encode() + self.wheel, **env)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        return r, Path(re.search(r"\nSUBMITTED job=777 PW=(\S+) ", r.stdout)[1])

    def stops(self, why, *edits, cancelled=None, keep=False, slow=False, wheel=None, **env):
        if not keep:
            self.clear()
        r = self.sh(["bash", "-s", "submit"], self.script(*(() if slow else (self.FAST,)), *edits).encode() + (self.wheel if wheel is None else wheel), **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
        self.assertEqual(list(self.shm.iterdir()), [])

    def job(self, **env):
        """The job as sbatch was asked to start it, from the recorded command line."""
        line = self.calls()[0].split()
        i = next(i for i, x in enumerate(line) if x.endswith("/code/job.sh"))
        r = self.sh(["bash", *line[i:]], SLURM_JOB_ID="777", **env)
        self.assertEqual(list(self.shm.iterdir()), [])                             # each task removes its unpacked wheel
        return r

    def fetch(self, pw):
        return self.sh(["bash", "-s", "fetch", pw.name], src=subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n"), (f"\nSTORE={STORE}\n", f"\nSTORE={self.store}\n")).encode())

    def again(self, pw):
        """The run folder and the target as before the job."""
        if self.store.exists():
            subprocess.run(["chmod", "-R", "u+w", str(self.store)], check=True)
            shutil.rmtree(self.store)
        for p in (pw / "run").iterdir():
            p.unlink()

    def test_from_the_submit_to_the_fetch(self):
        for r in self.rows:
            os.utime(r["path"], (10 ** 9, 10 ** 9))
        first = self.ps / "wpack-20261228T000824Z"                                 # the first try, which ended without a result, is still there
        first.mkdir(); (first / "job.jobid").write_text("64039976\n")
        r, pw = self.submitted(SA="64039976|weights_pack|FAILED\n")
        self.assertRegex(r.stdout, r"Ran \d+ tests in \S+\n\nOK\n")
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-q regular", "-C cpu", "-N 2", "--exclusive", "--licenses=scratch,cfs", "--no-requeue", "-t 01:00:00", "-J weights_pack", f"{pw}/code/job.sh {pw} "):
            self.assertIn(x, c[0])
        self.assertFalse(self.store.exists())                                      # the login step makes nothing in the project space
        self.assertIn("== ABSENT run/DONE", self.fetch(pw).stdout)                 # before the job has started
        j = self.job()
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr + "".join(p.read_text() for p in (pw / "run").glob("*.log")))
        steps = (self.d / "steps").read_text().splitlines()
        self.assertEqual([s.split()[-1] for s in steps], ["prepare", "pack", "verify", "factors"])
        self.assertTrue(all("-N 2 -n 2 --ntasks-per-node=1" in s for s in steps))
        logs = {f"{s}-{n}": (pw / f"run/{s}-{n}.log").read_text() for s in ("pack", "verify") for n in (0, 1)}
        names = {k: set(re.findall(r"\bw\d\.h5", v)) for k, v in logs.items()}
        self.assertEqual((names["pack-0"], names["pack-1"]), (names["verify-1"], names["verify-0"]))      # each node reads the other's files
        self.assertEqual((names["pack-0"] | names["pack-1"], names["pack-0"] & names["pack-1"]), ({"w0.h5", "w1.h5", "w2.h5"}, set()))
        self.assertEqual({os.stat(r["path"]).st_atime for r in self.rows}, {10 ** 9})
        with h5py.File(self.made["wanted"] / "events.h5") as f:                    # the packed columns are the made-up ones
            cell = f["cell"][:]
        for r in self.rows:
            with h5py.File(self.store / "weights" / r["file"]) as f:
                got = f[r["name"]][:]
            if r["table"] == "central":
                np.testing.assert_array_equal(got, np.load(r["path"])["w"])
            else:
                np.testing.assert_array_equal(np.isnan(got), cell < 0)
        with h5py.File(self.made["wanted"] / "factors.h5") as f, h5py.File(self.store / "factors.h5") as g:
            self.assertEqual(f["names"][:].tolist(), g["names"][:].tolist())
            np.testing.assert_array_equal(f["cells"][:], g["cells"][:])
            np.testing.assert_allclose(g["phi"][:], f["phi"][:], rtol=1e-6)
        said = (self.store / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(sorted(x.split("  ")[1] for x in said), sorted(str(p.relative_to(self.store)) for p in self.store.rglob("*") if p.is_file() and p.name != "SHA256SUMS"))
        self.assertTrue(all(hashlib.sha256((self.store / x.split("  ")[1]).read_bytes()).hexdigest() == x[:64] for x in said))
        self.assertEqual({p.stat().st_mode & 0o777 for p in self.store.rglob("*") if p.is_file()}, {0o440})
        f = self.fetch(pw)
        self.assertEqual(f.returncode, 0, f.stdout + f.stderr)
        total = sum(p.stat().st_size for p in (self.store / "weights").iterdir())
        self.assertRegex(f.stdout, rf"== cat run/DONE sha256=\S+ bytes=\d+\njob=777 files=3 columns={len(self.rows)} bytes={total}\n")
        self.assertIn("== ABSENT run/STOP", f.stdout)
        self.assertEqual(f.stdout.count("\nSAME w"), 3)
        self.assertLessEqual(sum(1 for _ in pw.rglob("*")), 40)
        (self.d / "calls").unlink()
        self.stops(f"this job was already submitted: {pw}/job.jobid", keep=True)
        (self.d / "calls").write_text(c[0] + "\n")
        j = self.job()                                                             # and the same job started twice
        self.assertEqual(j.returncode, 2)
        self.assertIn("is there already", (pw / "run/STOP").read_text())

    def test_the_job_stops(self):
        _, pw = self.submitted(self.FAST)
        def bad(why, hook=None, step="verify", **env):
            self.again(pw)
            if hook:
                (self.d / "hook.sh").write_text(hook)
                env["HOOK"] = step
            j = self.job(**env)
            self.assertEqual(j.returncode, 2, j.stdout)
            self.assertFalse((pw / "run/DONE").exists() or (self.store / "SHA256SUMS").exists())
            text = (pw / "run/STOP").read_text() + j.stdout + "".join(p.read_text() for p in (pw / "run").glob("*.log"))
            self.assertRegex(text, why)
            self.assertNotIn("THE HOOK FAILED", text)
        def edit(name, old, new):
            p = pw / "code" / name
            (pw / "code").chmod(0o700); p.chmod(0o700)
            p.write_text(subst(p.read_text(), (old, new)))
        w = self.store / "weights"
        change = f"PYTHONPATH={Path(h5py.__file__).parents[1]} {sys.executable} -c \"import h5py; f = h5py.File('{w}/w1.h5', 'a'); d = f[sorted(f)[0]]; d[3] = d[3] * 1.5 + 1\""
        bad(r"job=777 verify\n[\s\S]*w1\.h5: \S+ isn't its source bit for bit", change)          # changed between packing and reading back
        bad(r"job=777 verify\n[\s\S]*No such file", f"rm -f {w}/w0.h5")
        bad(r"job=777 pack\n[\s\S]*events\.h5", f"rm -f {self.store}/events.h5", step="pack")
        bad(r"job=777 factors\n[\s\S]*the parts don't hold the listed unfoldings", f"cp {self.store}/factor-parts/w1.h5.npz {self.store}/factor-parts/w2.h5.npz", step="factors")
        r = next(r for r in self.rows if r["name"] == "MaRES_0")
        good = Path(r["path"]).read_bytes()
        try:
            Path(r["path"]).write_bytes(good[:500] + bytes([good[500] ^ 1]) + good[501:])
            bad(r"job=777 pack\n[\s\S]*MaRES_0\.w\.npz: another checksum than listed")
        finally:
            Path(r["path"]).write_bytes(good)
        edit("job.sh", f'WANT="{self.want()}"', 'WANT="python 3 numpy 1 h5py 1"')
        bad("a file of the package differs")
        self.again(pw)
        self.assertEqual(self.sh(["bash", f"{pw}/code/job.sh", str(pw), "0" * 64], SLURM_JOB_ID="777").returncode, 2)
        self.assertIn("code/SHA256SUMS is not the submitted one", (pw / "run/STOP").read_text())
        self.assertFalse(self.store.exists())

    def test_another_python(self):
        self.files["job.sh"] = subst(self.files["job.sh"].decode(), (f'WANT="{self.want()}"', 'WANT="python 3 numpy 1 h5py 1"')).encode()
        _, pw = self.submitted(self.FAST)
        j = self.job()
        self.assertEqual(j.returncode, 2)
        self.assertIn("not [python 3 numpy 1 h5py 1]", j.stdout)
        self.assertFalse((self.store / "events.h5").exists())

    def test_the_queue_the_quotas_and_the_room(self):
        for name, shown in (("cov2d_x", "cov2d"), ("weights_pack", "weights_pack")):
            self.stops(f"a job {shown}* is queued", SQ=name)
        self.assertEqual(list(self.ps.glob("wpack-*")), [])
        self.stops("a job cov2d* is queued", SQ2="cov2d_y")                        # it came during the tests
        self.stops("a cov2d job or an earlier one", SA="9|cov2d_a|RUNNING\n")
        self.stops("a cov2d job or an earlier one", SA="9|weights_pack|PENDING\n")
        self.stops("iris: 2 node-h", USED="196.1")
        self.stops("iris: 2 node-h", ALLOC="many")
        for x in ("nothing", "m3246 97031 102400 92 39302257 75000000 52", "m3246 94350 102400 92 74249881 75000000 52"):
            self.stops("the project space has less than", CFS=x)
        self.stops("the project space has less than", CFSRC="1")
        self.stops("the scratch room is under", NFILES="9999980")
        self.stops("with this run, scratch would be above", NFILES="9199961")
        self.stops("with this run, scratch would be above", KIB="19756829082")
        self.stops("Slurm input variable SBATCH_QOS", SBATCH_QOS="x")
        self.store.mkdir()
        self.stops(f"{self.store} is there already")
        self.assertEqual(list(self.ps.glob("wpack-*")), [])

    def test_the_files_sent_and_their_tests(self):
        for x in (b"", self.wheel[:-1]):
            self.stops("the h5py wheel did not follow the script whole", wheel=x)
        self.stops("a file of the package did not arrive as sent", wheel=self.wheel[:-1] + bytes([self.wheel[-1] ^ 1]))        # another wheel
        self.stops("a file of the package did not arrive as sent", ("CHUNK = 1 << 20\n", "CHUNK = 1 << 21\n"))
        self.stops("the tests did not pass", (f"NTESTS={self.NTESTS}\n", "NTESTS=99\n"))
        archive = next(r["product"] for r in self.rows if "!" in r["product"]).split("!")[0]
        for gone in (Path(next(r["product"] for r in self.rows if "!" not in r["product"])), Path(archive)):
            gone.rename(self.d / "away")
            try:
                self.stops(f"no input {gone}")
            finally:
                (self.d / "away").rename(gone)
        good = self.files["pack_weights.py"]
        self.files["pack_weights.py"] = subst(good.decode(), ("flags | keep", "flags | 0")).encode()     # a program that moves the access times
        self.stops("the tests did not pass", slow=True)

    def test_the_submission(self):
        by_name = "scancel -u josephrb -n weights_pack"
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled=by_name, SBRC="1", SBOUT=x)
        self.stops("sbatch printed", cancelled=by_name, SBOUT="error")
        self.stops("job 777 does not show TimeLimit=01:00:00", cancelled="scancel 777", TLIM="02:00:00")
        self.stops("job 777 does not show Account=m5425", cancelled="scancel 777", AC="m3246")
        for x in ({"NN": "1"}, {"WHY": "Priority"}, {"QOS": "debug"}):
            self.stops("job 777 is not one held regular job on two nodes", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")


class Committed(unittest.TestCase):
    def test_the_launcher_sends_the_wheel_after_the_script(self):
        """The launcher's own lines, run on small files."""
        con = (PKG / "connect_wpack.sh").read_text()
        a, b = con.index('snapcheck "$SCRIPT" "$SNAP" "$PIN" || exit 3\n'), con.index('\n[ -x "$SSH" ]') + 1
        self.assertIn(MK.SENT_WHEEL.decode(), con[a:b])
        with tempfile.TemporaryDirectory() as t:
            script, wheel, snap = (Path(t, x) for x in ("script", "wheel", "snap"))
            script.write_bytes(b"{\nhead -c 300 | sha256sum\nexit 0\n}\n")
            wheel.write_bytes(bytes(range(256)) + b"\n" * 44)
            digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
            def run(mode, want):
                snap.write_bytes(script.read_bytes())
                return subprocess.run(["bash", "-uc", f"MODE={mode} SCRIPT={script} SNAP={snap} WHEEL={wheel} WHEEL_SHA={want}\n{MK.SENT_WHEEL.decode()}echo on"], capture_output=True, text=True)
            self.assertEqual(run("fetch", digest).stdout, "on\n")
            self.assertEqual(snap.read_bytes(), script.read_bytes())
            r = run("submit", "0" * 64)
            self.assertEqual((r.returncode, "REFUSED" in r.stdout), (3, True))
            self.assertEqual(run("submit", digest).stdout, "on\n")
            self.assertEqual(snap.read_bytes(), script.read_bytes() + wheel.read_bytes())
            r = subprocess.run(["bash", "-s", "submit"], input=snap.read_bytes(), capture_output=True)
            self.assertEqual(r.stdout.decode(), digest + "  -\n")                    # the script's own command gets the wheel, not its later lines

    def test_the_scripts(self):
        self.assertEqual(MK.main(["--repo", REPO, "--check"]), 0)
        sub, con = ((PKG / n).read_text() for n in ("submit_remote.sh", "connect_wpack.sh"))
        for text in (sub, con.split("\n# --- end of the block", 1)[1].split("TAPE_RE=")[0]):
            self.assertNotRegex(text, r'(^|[/"\s=])[.]tape([/"\s]|$)')

    def test_the_list(self):
        with open(PKG / "list.tsv", newline="") as f:
            rows = {r["name"]: r for r in csv.DictReader(f, delimiter="\t")}
        self.assertEqual(len(rows), 2204)
        stat = [n for n in rows if n.startswith("stat_")]
        self.assertEqual(stat, [f"stat_{i}" for i in range(1, 2001)])
        for i in range(1, 2001):                                                   # each replica by its number, in path, result and file
            r, tag = rows[f"stat_{i}"], f"data_b{i}_j{i + 100}"
            self.assertTrue(r["path"].endswith(f"/{tag}/product/ensemble-columns/{tag}.w.npz") and r["product"].endswith(f"/{tag}/product/{tag}.npz"), r)
            self.assertEqual((r["file"], r["table"], r["scale"]), (f"statistics-{(i + 49) // 50:02d}.h5", "central", "-"))
        new = {n for n, r in rows.items() if "!" in r["product"]}                    # the unfoldings with the missed events' own weights
        self.assertEqual((len(new), sum(n.startswith("Flux_") for n in new)), (179, 100))
        for n in new:
            r = rows[n]
            run = ("ms139_" if r["file"] == "starting-shapes.h5" else "S1_") + n
            self.assertRegex(r["path"], rf"^/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/fv5d-(trial|all)-[0-9TZ]+/(own-weights|detector|starting-shape)/{run}\.w\.npz$")
            self.assertRegex(r["product"], rf"^{PS}/fv5d-(trial|all)-[0-9TZ]+/run/part-\d+\.tar!{run}/product/{run}\.npz$")
            self.assertEqual((r["table"], r["scale"]), ("central", "-"))
        for k in ("path", "sha256", "product", "product_sha256"):
            self.assertEqual(len({r[k] for r in rows.values()}), 2204, k)
        for r in rows.values():
            for k in ("path", "product", "table"):
                self.assertTrue(r[k].startswith((PS + "/ensemble-", PS + "/eav139-")) or r[k] == "central" or r["name"] in new, r[k])
            self.assertIn(r["scale"], ("-", STORE + "/minos-0.npy", STORE + "/minos-1.npy"))
        self.assertEqual({n for n, r in rows.items() if r["scale"] != "-"}, {"lat_Muon_Energy_MINOS_0", "lat_Muon_Energy_MINOS_1"})
        for i in (0, 1):
            self.assertEqual(rows[f"lat_Muon_Energy_MINOS_{i}"]["scale_sha256"], hashlib.sha256((PKG / f"minos-{i}.npy").read_bytes()).hexdigest())
        digest, table = (PKG / "central-table.txt").read_text().split()
        self.assertEqual({r["table_sha256"] for r in rows.values() if r["table"] == "central"}, {digest})
        self.assertTrue(table.startswith(PS + "/ensemble-"))


if __name__ == "__main__":
    unittest.main()
