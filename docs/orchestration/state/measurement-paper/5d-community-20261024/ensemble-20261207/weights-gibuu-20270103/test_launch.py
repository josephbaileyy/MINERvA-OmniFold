#!/usr/bin/env python3
"""Tests of the login step, the job and the fetch, from the real command lines to the results at home. Local: no NERSC, no real event.

    python3 -B test_launch.py        (outside the repository: WG_REPO=<a clone with main>)

The login step runs for real on a made-up scratch with stand-in Slurm and quota commands. The job script then runs as Slurm would start it, on the made-up package of
weights-pack-20261228, and the fetch sends its tar. WG_WHEEL=<the real wheel>, with Python 3.11.14 and numpy 1.26.4, uses the real wheel and version check."""
import contextlib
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
import zipfile
from pathlib import Path

PKG = Path(__file__).resolve().parent
REPO = os.environ.get("WG_REPO") or str(PKG.parents[6])
sys.path[:0] = [str(PKG), str(PKG.parent / "weights-check-20261228"), str(PKG.parent / "weights-pack-20261228")]
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("mk_gibuu_launch", PKG / "mk_launch.py")      # the two other folders have a mk_launch.py too
MK = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MK)
try:                                                        # the hosted runner has no h5py: there only the last class runs
    import h5py
    import numpy as np
    import made_up
    import newbins
    import pack_weights
except ImportError:
    h5py = None

PS, SHM = "/pscratch/sd/j/josephrb", "/dev/shm"
PY = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
STORE = "/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228"
NEW = "/global/cfs/cdirs/m3246/josephrb/unbinned-weights-gibuu-20270103"
WANT = "python 3.11.14 numpy 1.26.4 h5py 3.13.0"
F, SHAPES = "starting-shapes.h5", ["tune_v1", "genie_mec", "nuwro", "gibuu"]
TABLE = "a" * 64
STANDINS = {
    "squeue": 'case "$*" in *%i*) echo "${IDS:-5}";; *) echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi;; esac',
    "sacct": 'printf "%s" "${SA:-}"',
    "iris": 'echo "Project  Role  x  Used  Allocated"; echo "m5425  user  1  ${USED:-100.0}  ${ALLOC:-200.0}"',
    "cfsquota": 'echo "m3246 ${GB:-1000} ${GBMAX:-6121} 1 ${NF:-1000} ${NFMAX:-751010} 1"',
    "lfs": 'echo "      /pscratch ${KIB:-19754752409}  21474836480 32212254720       - ${NFILES:-9199700}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; '
                'echo "JobId=777 JobName=weights_gibuu Account=${AC:-m5425} TimeLimit=${TLIM:-04:00:00} QOS=${QOS:-regular_1} NumNodes=${NN:-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"'}


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


def digest(b):
    return hashlib.sha256(b).hexdigest()


def npz(**x):
    out = io.BytesIO()
    np.savez(out, **x)
    return out.getvalue()


def wheel() -> bytes:
    if os.environ.get("WG_WHEEL"):
        return Path(os.environ["WG_WHEEL"]).read_bytes()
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
        cls.top = Path(tempfile.mkdtemp()).resolve()
        made_up.make(cls.top / "p", seed=4)
        k = json.loads((cls.top / "p/constants.json").read_text())            # as in the real table, nearly every event lies in one of the sixteen cells
        r = np.array(k["region_of_fine_cell"])
        with h5py.File(cls.top / "p/events.h5") as f:
            cls.cell, cls.entry = f["cell"][:], f["entry"][:]
        n = np.bincount(cls.cell[cls.cell >= 0], minlength=r.size)
        stay = min(np.flatnonzero((r < 0) & (n > 0)), key=lambda i: n[i])
        r[(r < 0) & (np.arange(r.size) != stay)] = 0
        k["region_of_fine_cell"] = r.tolist()
        cls.constants = json.dumps(k).encode() + b"\n"
        cls.wheel = wheel()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.top)

    def source(self, folder, tar, name, w, seed, note="", member=None):
        """One run's weights and result, as fv_batch.py leaves them: its row of the packing's list."""
        size = len(np.bincount(self.cell[self.cell >= 0], minlength=self.size))
        s = np.bincount(self.cell[self.cell >= 0], weights=w[self.cell >= 0].astype(float), minlength=size)
        x = s * 1e-42 * (1 + 1e-3 * np.random.default_rng(seed).random(size)) / self.volume.ravel()
        meta = json.dumps({"n_rows": int(w.size), "table_sha256": TABLE, "entry_sha256": digest(self.entry.astype("<u4").tobytes()), "note": note})
        raw, result = npz(w=w, meta=np.array(meta)), npz(xsec_flat=x)
        p = folder / f"{member or name}.w.npz"
        p.write_bytes(raw)
        m = f"{member or name}/product/{member or name}.npz"
        with tarfile.open(tar, "a") as t:
            i = tarfile.TarInfo(m); i.size = len(result)
            t.addfile(i, io.BytesIO(result))
        return [name, F, "w", str(p), digest(raw), "central", TABLE, f"{tar}!{m}", digest(result), "-", "-"]

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(self.clean)
        self.ps, self.shm, self.store, self.new = self.d / "ps", self.d / "shm", self.d / "cfs", self.d / "cfs-new"
        for x in (self.ps, self.shm, self.store, self.store / "weights", self.store / "factor-parts", self.store / "rows", self.d / "bin", self.d / "old", self.d / "gi"):
            x.mkdir()
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)
        edges = list(made_up.EDGES.values())
        self.volume = pack_weights.fine_volume(edges)
        self.size = self.volume.size
        np.savez(self.store / "edges.npz", **{f"edges_{i}": np.array(e, float) for i, e in enumerate(edges)})
        shutil.copy(self.top / "p/events.h5", self.store / "events.h5")
        with h5py.File(self.store / "events.h5", "a") as f:
            f.attrs.update(source_sha256=TABLE, entry_sha256=digest(self.entry.astype("<u4").tobytes()))
        with h5py.File(self.top / "p/factors.h5") as f:
            names, cells, phi = f["names"].asstr()[:].tolist(), f["cells"][:], f["phi"][:]
        full = np.zeros((len(names), self.size)); full[:, cells] = phi
        where, w = {}, {}
        for p in sorted((self.top / "p/weights").iterdir()):                  # the four starting shapes get a file of their own, as in the real package
            with h5py.File(p) as a, h5py.File(self.store / "weights" / p.name, "w") as b:
                inside = [n for n in a if n not in SHAPES]
                for n in inside:
                    a.copy(n, b); where[n] = p.name
                w |= {n: a[n][:] for n in a if n in SHAPES}
            np.savez_compressed(self.store / "factor-parts" / (p.name + ".npz"), names=np.array(inside), phi=full[[names.index(n) for n in inside]])
        rows = {n: self.source(self.d / "old", self.d / "old/part-0.tar", n, w[n], i) for i, n in enumerate(SHAPES)}
        other = lambda n: [n, where[n], "w", f"/x/{n}", digest(n.encode()), "central", TABLE, f"/x/{n}!y", digest(b"p" + n.encode()), "-", "-"]
        lines = ["\t".join(pack_weights.COLUMNS)] + ["\t".join(rows.get(n) or other(n)) for n in names]
        (self.store / "list.tsv").write_text("\n".join(lines) + "\n")
        with contextlib.redirect_stdout(io.StringIO()):
            pack_weights.cmd_pack(self.store / "list.tsv", self.store, F)
            pack_weights.cmd_factors(self.store / "list.tsv", self.store)
        self.old = w["gibuu"]
        again = self.source(self.d / "gi", self.d / "gi/part-0.tar", "gibuu", self.old, 3, "another note", "five_ms139_gibuu")
        better = (self.old * (1 + .1 * np.sin(np.arange(self.old.size)))).astype(np.float32)
        self.row = self.source(self.d / "gi", self.d / "gi/part-0.tar", "gibuu", better, 9, "", "five_ms139_gibuu_corrected")
        (self.store / "rows/x.npy").write_bytes(b"x")
        self.sign()
        self.files = MK.package() | {"constants.json": self.constants, "repeat.txt": f"{again[4]} {TABLE} {again[3]}\n".encode(), "row.tsv": (lines[0] + "\n" + "\t".join(self.row) + "\n").encode()}
        self.files["job.sh"] = subst(self.files["job.sh"].decode(), (f"\nPY={PY}\n", f"\nPY={sys.executable}\n"), (f"\nSTORE={STORE}\n", f"\nSTORE={self.store}\n"), (f"\nNEW={NEW}\n", f"\nNEW={self.new}\n"),
                                     (f"\nSHM={SHM}\n", f"\nSHM={self.shm}\n"), (f'\nWANT="{WANT}"\n', f'\nWANT="{self.want()}"\n'), ("MANY=47; OWN=64; PER_FILE=3000 ", "MANY=2; OWN=2; PER_FILE=60 "),
                                     ("UNFOLDINGS=2204; EVENTS=32849103; FILES=47", f"UNFOLDINGS={len(names)}; EVENTS={self.cell.size}; FILES=4")).encode()
        self.names = names

    def sign(self):
        """The packing job's SHA256SUMS, for the files as they are now."""
        names = sorted(str(p.relative_to(self.store)) for p in self.store.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
        sums = "".join(f"{digest((self.store / n).read_bytes())}  {n}\n" for n in names)
        (self.store / "SHA256SUMS").write_text(sums)
        self.sums = digest(sums.encode())

    def want(self):
        return WANT if os.environ.get("WG_WHEEL") else f"python {sys.version.split()[0]} numpy {np.__version__} h5py {h5py.__version__}"

    def clean(self):
        subprocess.run(["chmod", "-R", "u+w", str(self.d)], check=True)
        shutil.rmtree(self.d)

    def script(self, *edits):
        text = subst(MK.submit(self.files).decode(), (f"\nP={PS}\n", f"\nP={self.ps}\n"), (f"\nSTORE={STORE}\n", f"\nSTORE={self.store}\n"), (f"\nNEW={NEW}\n", f"\nNEW={self.new}\n"),
                     ("\nWHEEL_BYTES=4509058\n", f"\nWHEEL_BYTES={len(self.wheel)}\n"), (f"{MK.WHEEL_SHA}  h5py.whl\n", f"{digest(self.wheel)}  h5py.whl\n"))
        return subst(text, *edits)

    def sh(self, argv, src=None, limit=300, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "PYTHON"))}
        r = subprocess.run(argv, input=src, capture_output=True, timeout=limit, env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), **env})
        r.raw, r.stdout, r.stderr = r.stdout, r.stdout.decode(errors="replace"), r.stderr.decode(errors="replace")
        return r

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def clear(self):
        for x in [*self.ps.glob("wgibuu-*"), *([self.new] if self.new.exists() else [])]:
            subprocess.run(["chmod", "-R", "u+w", str(x)], check=True)
            shutil.rmtree(x)
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)

    def submitted(self, *edits):
        r = self.sh(["bash", "-s", "submit", self.sums], self.script(*edits).encode() + self.wheel)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        return r, Path(re.search(r"\nSUBMITTED job=777 PW=(\S+) ", r.stdout)[1])

    def stops(self, why, *edits, cancelled=None, keep=False, **env):
        if not keep:
            self.clear()
        r = self.sh(["bash", "-s", "submit", self.sums], self.script(*edits).encode() + self.wheel, **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])

    def job(self, pw):
        """The job as sbatch was asked to start it, from the recorded command line; its output where Slurm would put it."""
        line = self.calls()[0].split()
        i = next(i for i, x in enumerate(line) if x.endswith("/code/job.sh"))
        r = self.sh(["bash", *line[i:]], SLURM_JOB_ID="777")
        (pw / "logs/job-777.out").write_text(r.stdout); (pw / "logs/job-777.err").write_text(r.stderr)
        self.assertEqual(list(self.shm.iterdir()), [])                             # the unpacked wheel is gone
        return r

    def fetch(self, pw, **env):
        return self.sh(["bash", "-s", "fetch", pw.name], src=subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n")).encode(), **env)

    def nothing_sent(self, pw, why, **env):
        f = self.fetch(pw, **env)
        self.assertEqual((f.returncode, f.raw), (4, b""), f.stderr[-600:])
        self.assertIn(why, f.stderr)
        self.assertIn("NO RESULTS SENT", f.stderr)
        return f

    def stopped(self, why, made=False):
        """A job that has to stop before or after the new folder is made."""
        self.clear()
        _, pw = self.submitted()
        j = self.job(pw)
        self.assertEqual(j.returncode, 2, j.stdout)
        self.assertFalse((pw / "run/DONE").exists() or (pw / "run/RESULTS").exists())
        self.assertRegex((pw / "run/STOP").read_text(), why)
        self.assertEqual(self.new.exists(), made)
        self.nothing_sent(pw, "the job didn't finish the steps before the checksums")
        return pw

    def test_from_the_submit_to_the_fetch(self):
        before = {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in self.store.rglob("*")}
        r, pw = self.submitted()
        self.assertIn("inputs: 7 files are there", r.stdout)
        self.assertFalse(self.new.exists())
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-q regular", "-C cpu", "-N 1", "--exclusive", "--licenses=scratch,cfs", "--no-requeue", "-t 04:00:00", "-J weights_gibuu", f"{pw}/code/job.sh {pw} "):
            self.assertIn(x, c[0])
        self.nothing_sent(pw, "the job didn't finish the steps before the checksums")
        j = self.job(pw)
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr + "".join(f"\n{p.name}\n{p.read_text()}" for p in (pw / "run").glob("*.log")))
        steps = [j.stdout.index(x) for x in ("SAME 9 of 9 files", "control: SAME weights", "counts: COUNTS 40000 events; negative weights: 0, 0.0e+00 of the sum of weights; fine cells with a negative sum: 0; weights that aren't finite: 0",
                                             "SAME list but for gibuu", "pack: starting-shapes.h5: 4 columns", "verify: SAME starting-shapes.h5", "factors: factors.h5: ", "others: SAME but for gibuu: 3 columns",
                                             f"SAME {len(self.names)} unfoldings in 4 parts", "SAME 4 of 4 files", "made: 4 files", "newbins eavail: rc=0", "newbins sixteen: rc=0", "ownbins: ", "sums: SAME ", "DONE job=777")]
        self.assertEqual(steps, sorted(steps), j.stdout)
        self.assertEqual({p: (p.stat().st_mtime_ns, p.stat().st_size) for p in self.store.rglob("*")}, before)
        # the new folder: what it holds, and that both files have the corrected run and nothing else new
        made = sorted(str(p.relative_to(self.new)) for p in self.new.rglob("*") if p.is_file())
        self.assertEqual(made, ["SHA256SUMS", f"factor-parts/{F}.npz", "factors.h5", "list.tsv", f"weights/{F}"])
        self.assertTrue(all(oct((self.new / n).stat().st_mode)[-3:] == "440" for n in made))
        self.assertEqual(subprocess.run(["sha256sum", "-c", "--quiet", "--strict", "SHA256SUMS"], cwd=self.new).returncode, 0)
        with h5py.File(self.new / "weights" / F) as f, h5py.File(self.store / "weights" / F) as g:
            z = np.load(self.row[3])["w"]
            self.assertEqual(f["gibuu"][:].tobytes(), z.tobytes())
            self.assertEqual([n for n in f if f[n][:].tobytes() != g[n][:].tobytes()], ["gibuu"])
        self.assertLessEqual(sum(1 for _ in pw.rglob("*")), 300)
        self.nothing_sent(pw, "has not ended", IDS="777")
        f = self.fetch(pw)
        self.assertEqual(f.returncode, 0, f.stderr[-1500:])
        for n in (f"weights/{F}", "factors.h5"):
            self.assertIn(f"\n{digest((self.new / n).read_bytes())}  {n}\n", f.stderr)
            self.assertIn(f"\n{(self.new / n).stat().st_size} {n}\n", f.stderr)
        self.assertEqual(re.findall(r"== ABSENT (\S+)", f.stderr), ["run/STOP"])
        home = self.d / "home"; home.mkdir()
        with tarfile.open(fileobj=io.BytesIO(f.raw)) as t:
            t.extractall(home, filter="data") if hasattr(tarfile, "data_filter") else t.extractall(home)
        r = subprocess.run([sys.executable, "-B", str(PKG.parent / "weights-check-20261228/compare_all.py"), str(home / "own"), str(home / "theirs"), "--unfoldings", str(len(self.names))], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        # the results at home are those of a package put together here from the new files; against the old package, only the starting shape's term moved
        got = {}
        for what, top in (("old", self.store), ("new", self.new)):
            p = self.d / what / "pkg"; (p / "weights").mkdir(parents=True)
            (p / "constants.json").write_bytes(self.constants)
            (p / "events.h5").symlink_to(self.store / "events.h5"); (p / "factors.h5").symlink_to(top / "factors.h5")
            for x in (self.store / "weights").iterdir():
                (p / "weights" / x.name).symlink_to((top if x.name == F else self.store) / "weights" / x.name)
            with contextlib.redirect_stdout(io.StringIO()):
                newbins.main([str(p), "--sixteen", "--out", str(self.d / f"{what}.npz"), "--processes", "2"])
            got[what] = np.load(self.d / f"{what}.npz")
        b = np.load(home / "theirs/sixteen.npz")
        moved = {k: sorted(n for n in z.files if n.startswith("V_") and not np.array_equal(z[n], b[n], equal_nan=True)) for k, z in got.items()}
        self.assertEqual(moved, {"new": [], "old": ["V_starting_shape", "V_total", "V_without_scaling"]})
        # nothing runs twice
        (self.d / "calls").unlink()
        self.stops("this job was already submitted", keep=True)
        (self.d / "calls").write_text(c[0] + "\n")
        self.assertIn("this job has run already", self.job(pw).stdout)

    def test_the_control_stops_everything(self):
        """One event of the repeated run has another last bit."""
        w = self.old.copy(); w.view(np.uint32)[17] ^= 1
        again = self.source(self.d / "gi", self.d / "gi/other.tar", "gibuu", w, 3, "", "five_ms139_gibuu")
        self.files["repeat.txt"] = f"{again[4]} {TABLE} {again[3]}\n".encode()
        pw = self.stopped(r"control: STOP the repeated run's weights differ from the packed column in 1 of 40000 events")
        self.assertFalse((pw / "run/work").exists())
        self.files["repeat.txt"] = f"{'0' * 64} {TABLE} {again[3]}\n".encode()
        self.stopped("control: STOP the repeated run's file has another checksum")
        self.files["repeat.txt"] = f"{again[4]} {'b' * 64} {again[3]}\n".encode()
        self.stopped("control: STOP the repeated run has another event table")

    def test_the_job_stops(self):
        p = self.d / "old/nuwro.w.npz"; b = p.read_bytes()
        p.write_bytes(b + b"x")
        self.stopped("pack_weights.py pack: pack_weights: .*another checksum than listed")
        p.write_bytes(b)
        p = Path(self.row[3]); b = p.read_bytes()
        p.write_bytes(b + b"x")
        self.stopped("counts: STOP the corrected run's file has another checksum")
        p.write_bytes(b)
        p = self.store / "weights" / F; b = p.read_bytes()
        p.write_bytes(b[:-1] + bytes([b[-1] ^ 1]))
        self.stopped("check_sums.py .*: STOP 8 of 9 files at their sums, 1 not")
        p.write_bytes(b)
        (self.store / "weights/y.h5").write_bytes(b"y")
        self.stopped("the folder holds other files than the packing job left")
        (self.store / "weights/y.h5").unlink()
        self.clear()                                                               # the new folder appeared between the login step and the job
        _, pw = self.submitted()
        self.new.mkdir()
        self.assertEqual(self.job(pw).returncode, 2)
        self.assertIn("is there already, or can't be written", (pw / "run/STOP").read_text())
        self.assertEqual(list(self.new.iterdir()), [])

    def test_only_the_checksums_are_open(self):
        p = self.store / "rows/x.npy"
        p.write_bytes(b"y")
        _, pw = self.submitted()
        self.assertEqual(self.job(pw).returncode, 2)
        self.assertFalse((pw / "run/DONE").exists())
        f = self.fetch(pw)
        self.assertEqual(f.returncode, 5, f.stderr[-900:])
        self.assertRegex(f.stderr, r"\nSENT 20 results\nCHECKSUMS OPEN: STOP \d+ of \d+ files at their sums, 1 not")

    def test_before_the_submission(self):
        self.stops("a job cov2d* is queued", SQ="cov2d_x")
        self.stops("a job weights_gibuu* is queued", SQ="weights_gibuu")
        self.stops("a job cov2d* is queued", SQ2="cov2d_x")
        self.stops("a cov2d job or an earlier one", SA="5|weights_gibuu|RUNNING\n")
        self.stops("iris", USED="193.0")
        self.stops("the project space has less", GB="1001")
        self.stops("the project space has less", NF="1001")
        self.stops("with this run, scratch would be above", KIB="19754752410")
        self.stops("with this run, scratch would be above", NFILES="9199701")
        self.clear(); self.new.mkdir()
        self.stops(f"{self.new} is there already", keep=True)
        p = self.d / "old/part-0.tar"; p.rename(self.d / "away")
        self.stops("no input")
        (self.d / "away").rename(p)
        self.stops("a file of the package did not arrive", ("cat > row.tsv", "sed 's/gibuu/gibuv/' > row.tsv"))
        good, self.sums = self.sums, "0" * 64
        self.stops("the packing job's SHA256SUMS")
        self.sums = good
        self.submitted()

    def test_the_submission(self):
        self.stops("sbatch failed", cancelled="scancel -u josephrb -n weights_gibuu", SBRC="1", SBOUT="")
        self.stops("job 777 does not show", cancelled="scancel 777", TLIM="05:00:00")
        self.stops("job 777 is not one held", cancelled="scancel 777", NN="2-2")
        self.stops("job 777 is not one held", cancelled="scancel 777", WHY="Priority")
        self.stops("release 777", cancelled="scancel 777", RELRC="1")

    def column(self, *a):
        r = self.sh([sys.executable, "-B", str(PKG / "gibuu_column.py"), *map(str, a)], PYTHONPATH=os.environ.get("PYTHONPATH", ""))
        return r.returncode, r.stdout + r.stderr

    def test_the_list(self):
        old, row, k = self.store / "list.tsv", self.d / "row", 0
        head = "\t".join(pack_weights.COLUMNS)
        def check(x, h=head):
            nonlocal k; k += 1
            row.write_text(h + "\n" + "\t".join(x) + "\n")
            return self.column("list", old, row, self.d / f"out{k}")
        was = next(x for x in old.read_text().splitlines() if x.startswith("gibuu\t")).split("\t")
        self.assertEqual(check(self.row)[0], 0)
        a, b = old.read_text().splitlines(), (self.d / "out1").read_text().splitlines()
        self.assertEqual([x.split("\t")[0] for x, y in zip(a, b) if x != y], ["gibuu"]); self.assertEqual(len(a), len(b))
        for i in (0, 1, 2, 5, 6, 9, 10):
            self.assertEqual(check([*self.row[:i], "other", *self.row[i + 1:]])[0], 2, i)
        for i in (3, 4, 7, 8):
            self.assertIn("still names an old file", check([*self.row[:i], was[i], *self.row[i + 1:]])[1])
        self.assertEqual(check(self.row[:-1])[0], 2)
        self.assertEqual(check(self.row, head.replace("kind", "sort"))[0], 2)

    def test_the_counts(self):
        w = self.old.copy(); low = np.flatnonzero(self.cell == self.cell.max()); w[low] *= -1; w[0] = np.nan
        p = self.d / "x.npz"; p.write_bytes(npz(w=w))
        rc, said = self.column("counts", p, digest(p.read_bytes()), self.store / "events.h5")
        g = w[np.isfinite(w)].astype(float)
        self.assertEqual((rc, said.strip()), (0, f"COUNTS 40000 events; negative weights: {np.sum(g < 0)}, {-g[g < 0].sum() / g.sum():.1e} of the sum of weights; fine cells with a negative sum: 1; weights that aren't finite: 1"))

    def test_only_gibuu_changed(self):
        """gibuu_column.py others: every other difference stops it."""
        _, pw = self.submitted()
        self.assertEqual(self.job(pw).returncode, 0)
        x, y, a, b = self.store / "weights" / F, self.d / "s.h5", self.store / "factors.h5", self.d / "f.h5"
        digest_ = self.row[4]
        def check(shapes=None, factors=None, old=x, want=digest_):
            shutil.copy(self.new / "weights" / F, y); shutil.copy(self.new / "factors.h5", b); y.chmod(0o600); b.chmod(0o600)
            for p, do in ((y, shapes), (b, factors)):
                if do:
                    with h5py.File(p, "a") as f:
                        do(f)
            return self.column("others", old, y, a, b, want)
        def bit(d, i):
            v = d[:].copy(); v.view(np.uint8).reshape(-1)[i] ^= 1; d[...] = v
        def put(f, n, v):
            del f[n]; f[n] = v
        k = self.names.index("central")
        def row(f):
            v = f["phi"][:]; v[k, 3] *= 1 + 1e-15; put(f, "phi", v)
        def order(f):
            n = f["names"].asstr()[:].astype(object); n[[0, 1]] = n[[1, 0]]; put(f, "names", np.array(n, dtype=h5py.string_dtype()))
        self.assertEqual(check()[0], 0, check()[1])
        for why, k_ in (("the column nuwro changed", dict(shapes=lambda f: bit(f["nuwro"], 8))), ("the column nuwro changed", dict(shapes=lambda f: f["nuwro"].attrs.update(source_sha256="x"))),
                        ("hold other columns", dict(shapes=lambda f: f.move("nuwro", "nuwrp"))), ("isn't the corrected run's", dict(want="0" * 64)),
                        ("isn't the corrected run's", dict(old=self.new / "weights" / F)), ("the factors of 2 unfoldings changed", dict(factors=row)), ("in another order", dict(factors=order))):
            rc, said = check(**k_)
            self.assertEqual(rc, 2, said); self.assertIn(why, said)


class Files(unittest.TestCase):
    """The written files belong to their sources."""
    def test_written_files(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_launch.py"), "--repo", REPO, "--check"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.count("OK ")), (0, 2), r.stdout + r.stderr)

    def test_the_row(self):
        """The new row and the repeated run come from one job's folder, and nothing but the run changes against the packing's list."""
        with tempfile.TemporaryDirectory() as t:
            r = subprocess.run([sys.executable, "-B", str(PKG / "gibuu_column.py"), "list", str(PKG.parent / "weights-pack-20261228/list.tsv"), str(PKG / "row.tsv"), t + "/x"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, "SAME list but for gibuu: 2204 rows\n"), r.stderr)
        row, again = (PKG / "row.tsv").read_text().splitlines()[1].split("\t"), (PKG / "repeat.txt").read_text().split()
        self.assertEqual((Path(row[3]).parent, row[6]), (Path(again[2]).parent, again[1]))
        self.assertNotEqual(row[4], again[0])


if __name__ == "__main__":
    unittest.main()
