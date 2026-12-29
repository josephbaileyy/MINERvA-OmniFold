#!/usr/bin/env python3
"""Tests of the login step, the job and the fetch, from the real command lines to the report. Local: no NERSC, no real event.

    python3 -B test_launch.py        (outside the repository: WC_REPO=<a clone with main>)

The login step runs for real on a made-up scratch with stand-in Slurm and quota commands. Then the job script runs as Slurm would start it, on the made-up
package of weights-pack-20261228 in the packing job's folder, and the fetch sends its tar.
WC_WHEEL=<the real wheel>, with a Python 3.11.14 and numpy 1.26.4, runs it with the real wheel and version check; otherwise a wheel is made of the h5py here."""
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
REPO = os.environ.get("WC_REPO") or str(PKG.parents[6])
PACK = PKG.parent / "weights-pack-20261228"
sys.path[:0] = [str(PKG), str(PACK)]
import mk_launch as MK  # noqa: E402
try:                                                        # the hosted runner has no h5py: there only the last class runs
    import h5py
    import numpy as np
    import made_up
    import newbins
except ImportError:
    h5py = None

PS, SHM = "/pscratch/sd/j/josephrb", "/dev/shm"
PY = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
STORE = "/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228"
WANT = "python 3.11.14 numpy 1.26.4 h5py 3.13.0"
STANDINS = {
    "squeue": 'case "$*" in *%i*) echo "${IDS:-5}";; *) echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi;; esac',
    "sacct": 'printf "%s" "${SA:-}"',
    "iris": 'echo "Project  Role  x  Used  Allocated"; echo "m5425  user  1  ${USED:-100.0}  ${ALLOC:-200.0}"',
    "lfs": 'echo "      /pscratch ${KIB:-19756644761}  21474836480 32212254720       - ${NFILES:-9199880}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 JobName=weights_check Account=${AC:-m5425} TimeLimit=${TLIM:-04:00:00} QOS=${QOS:-regular_1} NumNodes=${NN:-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"'}


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


def digest(b):
    return hashlib.sha256(b).hexdigest()


def wheel() -> bytes:
    if os.environ.get("WC_WHEEL"):
        return Path(os.environ["WC_WHEEL"]).read_bytes()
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
        """The made-up package, and comparison files made from newbins.py's own results on it."""
        cls.top = Path(tempfile.mkdtemp()).resolve()
        made_up.make(cls.top / "p", seed=4)
        k = json.loads((cls.top / "p/constants.json").read_text())            # as in the real table, nearly every event lies in one of the sixteen cells
        r = np.array(k["region_of_fine_cell"])
        with h5py.File(cls.top / "p/events.h5") as f:
            cell = f["cell"][:]
        n = np.bincount(cell[cell >= 0], minlength=r.size)
        stay = min(np.flatnonzero((r < 0) & (n > 0)), key=lambda i: n[i])       # one cell with an event stays outside, as in the real table
        r[(r < 0) & (np.arange(r.size) != stay)] = 0
        k["region_of_fine_cell"] = r.tolist()
        (cls.top / "p/constants.json").write_text(json.dumps(k))
        cls.constants = (cls.top / "p/constants.json").read_bytes()
        cls.sent = {}
        for b in MK.BINNINGS:
            how = ["--sixteen"]
            if b != "sixteen":
                cls.sent[f"comparison/{b}.json"] = (PKG / f"comparison/{b}.json").read_bytes()
                how = ["--edges", str(PKG / f"comparison/{b}.json")]
            with contextlib.redirect_stdout(io.StringIO()):
                newbins.main([str(cls.top / "p"), *how, "--out", str(cls.top / f"{b}.npz"), "--processes", "2"])
            z = np.load(cls.top / f"{b}.npz")
            use = np.flatnonzero(np.isfinite(np.diag(z["V_total"])))
            assert use.size > 0, b
            at, out = np.ix_(use, use), io.BytesIO()
            np.savez(out, bins=use, f=z["f"][use], V_total=z["V_total"][at], V_without_scaling=z["V_without_scaling"][at],
                     **{"sigma_" + k[2:]: np.sqrt(np.diag(z[k])[use]) for k in z.files if k.startswith("V_") and k not in ("V_total", "V_without_scaling")})
            cls.sent[f"comparison/{b}.npz"] = out.getvalue()
        with h5py.File(cls.top / "p/events.h5") as f:
            cls.events = f["cell"].size
        cls.unfoldings = len(z["names"])
        cls.replicas = sum(str(n).startswith("stat_") for n in z["names"])
        cls.wheel = wheel()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.top)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(self.clean)
        self.ps, self.shm, self.store = self.d / "ps", self.d / "shm", self.d / "cfs"
        for x in (self.ps, self.shm, self.store, self.store / "weights", self.store / "rows", self.d / "bin"):
            x.mkdir()
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)
        for n in ("events.h5", "factors.h5", *(f"weights/{p.name}" for p in (self.top / "p/weights").iterdir())):
            shutil.copy(self.top / "p" / n, self.store / n)
        self.parts()
        (self.store / "rows/x.npy").write_bytes(b"x")                                # the packing job leaves such files too
        names = sorted(str(p.relative_to(self.store)) for p in self.store.rglob("*") if p.is_file())
        sums = "".join(f"{digest((self.store / n).read_bytes())}  {n}\n" for n in names)
        (self.store / "SHA256SUMS").write_text(sums)
        self.files = {n: (PKG / n).read_bytes() for n in ("check_factors.py", "check_sums.py", "compare.py", "job.sh", "newbins.py", "ownbins.py")} | self.sent
        self.files |= {"constants.json": self.constants}
        self.sums = digest(sums.encode())
        self.files["compare.py"] = subst(self.files["compare.py"].decode(), ("\nALL = 2000\n", f"\nALL = {self.replicas}\n")).encode()
        self.files["job.sh"] = subst(self.files["job.sh"].decode(), (f"\nPY={PY}\n", f"\nPY={sys.executable}\n"), (f"\nSTORE={STORE}\n", f"\nSTORE={self.store}\n"),
                                     (f"\nSHM={SHM}\n", f"\nSHM={self.shm}\n"), (f'\nWANT="{WANT}"\n', f'\nWANT="{self.want()}"\n'), ("MANY=47; OWN=64; PER_FILE=3000 ", "MANY=2; OWN=2; PER_FILE=60 "),
                                     ("UNFOLDINGS=2204; EVENTS=32849103; FILES=47", f"UNFOLDINGS={self.unfoldings}; EVENTS={self.events}; FILES=3")).encode()

    def parts(self):
        """The packing job's parts of factors.h5: for each file of weights, every unfolding's factors on all fine cells."""
        (self.store / "factor-parts").mkdir()
        with h5py.File(self.store / "factors.h5") as f:
            names, cells, phi, size = f["names"].asstr()[:].tolist(), f["cells"][:], f["phi"][:], f.attrs["fine_cells"]
        full = np.zeros((len(names), size))
        full[:, cells] = phi
        for p in sorted((self.store / "weights").iterdir()):
            with h5py.File(p) as f:
                inside = list(f)
            np.savez_compressed(self.store / "factor-parts" / (p.name + ".npz"), names=np.array(inside), phi=full[[names.index(n) for n in inside]])

    def want(self):
        return WANT if os.environ.get("WC_WHEEL") else f"python {sys.version.split()[0]} numpy {np.__version__} h5py {h5py.__version__}"

    def clean(self):
        subprocess.run(["chmod", "-R", "u+w", str(self.d)], check=True)
        shutil.rmtree(self.d)

    def script(self, *edits):
        text = subst(MK.submit(self.files).decode(), (f"\nP={PS}\n", f"\nP={self.ps}\n"), (f"\nSTORE={STORE}\n", f"\nSTORE={self.store}\n"),
                     ("\nWHEEL_BYTES=4509058\n", f"\nWHEEL_BYTES={len(self.wheel)}\n"),
                     (f"{MK.WHEEL_SHA}  h5py.whl\n", f"{digest(self.wheel)}  h5py.whl\n"), ("umask 077\n[", f"umask 077\necho $$ > {self.d}/pid\n["))
        return subst(text, *edits)

    def sh(self, argv, src=None, limit=300, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "PYTHON"))}
        r = subprocess.run(argv, input=src, capture_output=True, timeout=limit,
                           env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), **env})
        r.raw, r.stdout, r.stderr = r.stdout, r.stdout.decode(errors="replace"), r.stderr.decode(errors="replace")
        return r

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def clear(self):
        for x in self.ps.glob("wcheck-*"):
            subprocess.run(["chmod", "-R", "u+w", str(x)], check=True)
            shutil.rmtree(x)
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)

    def submitted(self, *edits):
        r = self.sh(["bash", "-s", "submit", self.sums], self.script(*edits).encode() + self.wheel)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        return r, Path(re.search(r"\nSUBMITTED job=777 PW=(\S+) ", r.stdout)[1])

    def stops(self, why, *edits, cancelled=None, keep=False, wheel=None, **env):
        if not keep:
            self.clear()
        r = self.sh(["bash", "-s", "submit", self.sums], self.script(*edits).encode() + (self.wheel if wheel is None else wheel), **env)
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

    def test_from_the_submit_to_the_fetch(self):
        before = {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in self.store.rglob("*")}
        r, pw = self.submitted()
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-q regular", "-C cpu", "-N 1", "--exclusive", "--licenses=scratch,cfs", "--no-requeue", "-t 04:00:00", "-J weights_check", f"{pw}/code/job.sh {pw} "):
            self.assertIn(x, c[0])
        self.nothing_sent(pw, "the job didn't finish the steps before the checksums")
        j = self.job(pw)
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr + "".join(p.read_text() for p in (pw / "run").glob("*.log")))
        self.assertIn("DONE job=777 different: none", j.stdout)
        self.assertEqual(j.stdout.count(": the same as our result\n"), 10)
        self.assertEqual(len(re.findall(r"newbins \w+: rc=0, 2 processes, \d+ s, at most \d+ MiB", j.stdout)), 10)
        steps = [j.stdout.index(x) for x in ("newbins eavail:", "newbins sixteen:", "compare sixteen:", "ownbins: ", "factors: SAME ", "sums: SAME ", "DONE job=777")]
        self.assertEqual(steps, sorted(steps))                                     # the sums last: their speed isn't known
        files = [x[66:] for x in (self.store / "SHA256SUMS").read_text().splitlines()]
        lines = (pw / "run/sums.log").read_text().splitlines()
        self.assertEqual(sorted(x.rsplit(" ", 2)[0] for x in lines[:-1]), sorted(f"OK {n} {(self.store / n).stat().st_size} bytes" for n in files))
        self.assertRegex(lines[-1], rf"^SAME {len(files)} of {len(files)} files at their sums, 0 not, 0 out of time, \d+ bytes$")
        self.assertEqual({p: (p.stat().st_mtime_ns, p.stat().st_size) for p in self.store.rglob("*")}, before)
        self.assertLessEqual(sum(1 for _ in pw.rglob("*")), 120)
        self.nothing_sent(pw, "has not ended", IDS="777")
        f = self.fetch(pw)
        self.assertEqual(f.returncode, 0, f.stderr[-1500:])
        self.assertIn("SENT 20 results", f.stderr)
        self.assertIn("== ABSENT run/STOP", f.stderr)
        self.assertNotIn("CHECKSUMS OPEN", f.stderr)
        self.assertRegex(f.stderr, rf"== FILE run/factors.log [^\n]*\nSAME {self.unfoldings} unfoldings in 3 parts, ")
        home = self.d / "home"
        home.mkdir()
        with tarfile.open(fileobj=io.BytesIO(f.raw)) as t:
            t.extractall(home, filter="data") if hasattr(tarfile, "data_filter") else t.extractall(home)
        self.assertEqual(subprocess.run(["sha256sum", "-c", "--quiet", "--strict", "products.sha256"], cwd=home).returncode, 0)
        for b in MK.BINNINGS:
            a, z = np.load(home / f"theirs/{b}.npz"), np.load(self.top / f"{b}.npz")
            np.testing.assert_allclose(a["V_total"], z["V_total"], rtol=1e-12)
        r = subprocess.run([sys.executable, "-B", str(PKG / "compare_all.py"), str(home / "own"), str(home / "theirs"), "--unfoldings", str(self.unfoldings)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        p = pw / "run/theirs/pt.npz"
        p.write_bytes(p.read_bytes() + b"x")
        self.nothing_sent(pw, "a result is not at its sum")
        (self.d / "calls").unlink()
        self.stops("this job was already submitted", keep=True)
        (self.d / "calls").write_text(c[0] + "\n")
        j = self.job(pw)
        self.assertEqual(j.returncode, 2)
        self.assertIn("this job has run already", (pw / "run/STOP").read_text())
        self.nothing_sent(pw, "a STOP that isn't from the checksums")

    def test_a_difference_is_named_and_comes_home(self):
        z = dict(np.load(io.BytesIO(self.sent["comparison/W.npz"])))
        z["f"] = z["f"] * (1 + 1e-5)
        out = io.BytesIO(); np.savez(out, **z)
        self.files["comparison/W.npz"] = out.getvalue()
        _, pw = self.submitted()
        self.assertIn("DONE job=777 different: W\n", self.job(pw).stdout)
        self.assertEqual(self.fetch(pw).returncode, 0)

    def test_the_job_stops(self):
        _, pw = self.submitted()
        def bad(why, do, undo, code="job.sh"):
            for p in ("pkg", "theirs", "own"):
                shutil.rmtree(pw / "run" / p, ignore_errors=True)
            for p in (pw / "run").iterdir():
                p.unlink()
            do()
            try:
                j = self.job(pw)
            finally:
                undo()
            self.assertEqual(j.returncode, 2, j.stdout)
            self.assertFalse((pw / "run/DONE").exists())
            self.assertRegex((pw / "run/STOP").read_text() + "".join(p.read_text() for p in (pw / "run").glob("*.log")), why)
            self.assertEqual(self.fetch(pw).raw, b"")
        def swap(p, new):
            old = p.read_bytes()
            def put(b):
                mode = p.stat().st_mode
                p.chmod(0o600); p.write_bytes(b); p.chmod(mode)
            return lambda: put(new(old)), lambda: put(old)
        flip = lambda b: b[:-9] + bytes([b[-9] ^ 1]) + b[-8:]
        w = sorted((self.store / "weights").iterdir())[0]
        bad(rf"holds other files", lambda: (self.store / "weights/y.h5").write_bytes(b"y"), lambda: (self.store / "weights/y.h5").unlink())
        bad(r"holds other files", lambda: w.rename(self.d / "away"), lambda: (self.d / "away").rename(w))
        bad("SHA256SUMS is not the one that came home", *swap(self.store / "SHA256SUMS", lambda b: b + b"\n"))
        bad("a file of the package differs", *swap(pw / "code/newbins.py", lambda b: b + b"\n"))
        bad("code/SHA256SUMS is not the submitted one", *swap(pw / "code/SHA256SUMS", lambda b: b + b"\n"))
        bad("newbins.py eavail", *swap(w, lambda b: b[:100]))

    def test_only_the_checksums_are_open(self):
        """Everything before them is done: the results come home with exit code 5 and the line CHECKSUMS OPEN, after a STOP from the checksums and after a cut-off."""
        def comes(pw, why):
            f = self.fetch(pw)
            self.assertEqual(f.returncode, 5, f.stderr[-900:])
            self.assertRegex(f.stderr, rf"\nSENT 20 results\nCHECKSUMS OPEN: {why}\n")
            with tarfile.open(fileobj=io.BytesIO(f.raw)) as t:
                self.assertEqual(len(t.getnames()), 21)
        (self.store / "rows/x.npy").write_bytes(b"y")
        _, pw = self.submitted()
        self.assertEqual(self.job(pw).returncode, 2)
        self.assertFalse((pw / "run/DONE").exists())
        self.assertIn("DIFFERS rows/x.npy 1 bytes", (pw / "run/sums.log").read_text())
        comes(pw, r"STOP \d+ of \d+ files at their sums, 1 not, 0 out of time, \d+ bytes")
        (pw / "run/STOP").write_text("checksums: x\nownbins.py\n")                  # any other reason: nothing is sent
        self.nothing_sent(pw, "a STOP that isn't from the checksums")
        (pw / "run/STOP").unlink()
        comes(pw, "the job was cut off")
        (pw / "run/RESULTS").unlink()
        self.nothing_sent(pw, "the job didn't finish the steps before the checksums")
        self.clear()
        self.files["check_sums.py"] = b"import os, signal\nos.kill(os.getppid(), signal.SIGTERM)\nraise SystemExit(1)\n"       # Slurm's signal arrives meanwhile
        _, pw = self.submitted()
        self.assertEqual(self.job(pw).returncode, 2)
        comes(pw, "signal")

    def test_the_factors(self):
        """factors.h5 or a part is wrong, with every file at its sum: check_factors.py stops at it, and the job with it."""
        h5, folder = self.store / "factors.h5", self.store / "factor-parts"
        keep = {p: p.read_bytes() for p in (h5, *folder.iterdir())}
        def check(want=self.unfoldings, files=3):
            r = self.sh([sys.executable, "-B", str(PKG / "check_factors.py"), str(h5), str(folder), str(want), str(files)], PYTHONPATH=os.environ.get("PYTHONPATH", ""))
            return r.returncode, r.stdout + r.stderr
        def rewrite(**new):
            with h5py.File(h5) as f:
                d = {"names": f["names"].asstr()[:].astype(object), "cells": f["cells"][:], "phi": f["phi"][:], "size": f.attrs["fine_cells"]}
            d |= {k: v(d) for k, v in new.items()}
            with h5py.File(h5, "w") as f:
                f["names"], f["cells"], f["phi"] = np.array(d["names"], dtype=h5py.string_dtype()), d["cells"], d["phi"]
                f.attrs["fine_cells"] = d["size"]
        def part(k, **new):
            p = sorted(folder.iterdir())[k]
            z = dict(np.load(p))
            np.savez(p, **{**z, **{a: v(z) for a, v in new.items()}})
        def swapped(d):
            i = np.arange(len(d["phi"])); i[[5, 6]] = [6, 5]
            return d["phi"][i]
        def one_bit(d):
            x = d["phi"].copy(); i, j = np.argwhere(x != 0)[len(x)]
            x.view(np.uint64)[i, j] ^= np.uint64(1)
            return x
        def extra(d):
            return np.sort(np.append(d["cells"], np.setdiff1d(np.arange(d["size"]), d["cells"])[0]))
        def with_extra(d):
            return np.insert(d["phi"], np.searchsorted(extra(d), np.setdiff1d(extra(d), d["cells"])[0]), 0, axis=1)
        def elsewhere(z):
            x = z["phi"].copy(); x[0, np.flatnonzero(np.all(x == 0, axis=0))[0]] = 1
            return x
        self.assertEqual(check()[0], 0, check()[1])
        for why, do in (("fine cells differ from", lambda: rewrite(phi=swapped)),
                        ("fine cells differ from", lambda: rewrite(phi=one_bit)),
                        ("fine cells differ from", lambda: rewrite(cells=lambda d: d["cells"][1:], phi=lambda d: d["phi"][:, 1:])),
                        ("fine cells differ from", lambda: part(1, phi=elsewhere)),
                        ("the cells aren't those with a factor", lambda: rewrite(cells=extra, phi=with_extra)),
                        ("the cells aren't a rising list", lambda: rewrite(cells=lambda d: d["cells"][::-1], phi=lambda d: d["phi"][:, ::-1])),
                        ("is not in factors.h5, or in two parts", lambda: rewrite(names=lambda d: ["x", *d["names"][1:]])),
                        ("is not in factors.h5, or in two parts", lambda: part(1, names=lambda z: z["names"][[0, 0, *range(2, len(z["names"]))]], phi=lambda z: z["phi"][[0, 0, *range(2, len(z["names"]))]])),
                        ("factors.h5 holds", lambda: rewrite(names=lambda d: [*d["names"][1:], d["names"][1]])),
                        ("factors.h5 holds", lambda: rewrite(phi=lambda d: d["phi"].astype(np.float32))),
                        ("the parts hold", lambda: part(2, names=lambda z: z["names"][1:], phi=lambda z: z["phi"][1:])),
                        ("not on the", lambda: part(0, phi=lambda z: z["phi"][:, 1:])),
                        ("2 parts, not 3", lambda: sorted(folder.iterdir())[1].unlink())):
            do()
            rc, said = check()
            self.assertEqual(rc, 2, said)
            self.assertRegex(said, r"^STOP [^\n]*" + why)
            for p, b in keep.items():
                p.write_bytes(b)
        rewrite(phi=one_bit)
        names = [x[66:] for x in (self.store / "SHA256SUMS").read_text().splitlines()]
        sums = "".join(f"{digest((self.store / n).read_bytes())}  {n}\n" for n in names)
        (self.store / "SHA256SUMS").write_text(sums)
        self.sums = digest(sums.encode())
        _, pw = self.submitted()
        self.assertEqual(self.job(pw).returncode, 2)
        self.assertEqual((pw / "run/STOP").read_text(), "check_factors.py\n")
        self.assertIn("1 fine cells differ from", (pw / "run/factors.log").read_text())

    def test_the_sums(self):
        """check_sums.py alone, on files longer than one piece; its list has to be one of sums and different names."""
        d, files = self.d / "sums", {"a": b"x" * (9 << 20), "b/c": b"y" * (4 << 20), "empty": b"", "small": b"z"}
        (d / "b").mkdir(parents=True)
        for n, b in files.items():
            (d / n).write_bytes(b)
        good = [f"{digest(b)}  {n}" for n, b in files.items()]
        def check(rows, limit=60):
            (self.d / "list").write_text("".join(x + "\n" for x in rows))
            r = self.sh([sys.executable, "-B", str(PKG / "check_sums.py"), str(d), str(self.d / "list"), "2", str(limit)], limit=30)
            return r.returncode, r.stdout, r.stderr
        rc, said, err = check(good)
        self.assertEqual((rc, said.count("OK "), said.splitlines()[-1]), (0, 4, f"SAME 4 of 4 files at their sums, 0 not, 0 out of time, {sum(map(len, files.values()))} bytes"), err)
        for n in files:                                                              # a wrong last byte, in each file
            b = files[n]
            (d / n).write_bytes(b[:-1] + b"!")
            rc, said, _ = check(good)
            self.assertEqual((rc, re.findall(r"DIFFERS (\S+)", said), said.splitlines()[-1][:12]), (2, [n], "STOP 3 of 4 "))
            (d / n).write_bytes(b)
        for rows in ([], good + [good[0]], good + ["x  y"], good + [good[0][:66] + "a b"]):
            rc, said, err = check(rows)
            self.assertEqual((rc, said), (2, "STOP the list isn't one of sums and different names\n"), err)
        rc, said, err = check(good + [good[0][:66] + "gone"])
        self.assertEqual((rc, "DIFFERS gone can't be read: No such file or directory" in said, "STOP 4 of 5 " in said), (2, True, True), said + err)
        for n in ("hangs", "waits"):                                                 # opening a pipe that nobody writes to never ends: both places are taken
            os.mkfifo(d / n)
        rc, said, err = check([f"{'0' * 64}  hangs", f"{'0' * 64}  waits", good[2]], 1.5)    # all are of size 0, so the two come before "small"
        self.assertEqual((rc, len(re.findall(r"(?m)^TIMEOUT (?:hangs|waits) not finished after 2 s$", said)), said.count("OK ")), (2, 2, 1), said + err)
        rc, said, err = check([f"{'0' * 64}  hangs", f"{'0' * 64}  waits", *good], 1.5)
        self.assertEqual((rc, said.count("TIMEOUT "), said.splitlines()[-1][:12]), (2, 2, "STOP 4 of 6 "), said + err)

    def test_other_versions_or_counts(self):
        good = self.files["job.sh"]
        more = (f"UNFOLDINGS={self.unfoldings}", f"UNFOLDINGS={self.unfoldings + 1}")
        for why, *edits in (("not \\[python 3 numpy 1 h5py 1\\]", (f'WANT="{self.want()}"', 'WANT="python 3 numpy 1 h5py 1"')),
                            ("ownbins.py", more),
                            ("check_factors.py", more, ('--unfoldings "$UNFOLDINGS"', f'--unfoldings {self.unfoldings}'))):      # only the check of the factors expects one more
            self.clear()
            self.files["job.sh"] = subst(good.decode(), *edits).encode()
            _, pw = self.submitted()
            self.assertEqual(self.job(pw).returncode, 2)
            self.assertRegex((pw / "run/STOP").read_text(), why)

    def test_before_the_submission(self):
        first = self.ps / "wcheck-20261228T151956Z"                                # the first try's folder doesn't stop the second; any other one does
        first.mkdir()
        (first / "job.jobid").write_text("64077201\n")
        _, pw = self.submitted()
        self.assertEqual((sorted(p.name for p in first.iterdir()), (first / "job.jobid").read_text()), (["job.jobid"], "64077201\n"))
        (self.d / "calls").unlink()
        self.stops(f"this job was already submitted: {pw}/job.jobid", keep=True)
        for name in ("cov2d_x", "weights_pack", "weights_check"):
            self.stops(f"a job {name.replace('_x', '')}* is queued", SQ=name)
        self.assertEqual(list(self.ps.glob("wcheck-*")), [])
        self.stops("a job cov2d* is queued", SQ2="cov2d_y")
        self.stops("a cov2d job or an earlier one", SA="9|cov2d_a|RUNNING\n")
        self.stops("a cov2d job or an earlier one", SA="9|weights_pack|RUNNING\n")
        self.stops("iris: 4 node-h", USED="192.1")
        self.stops("iris: 4 node-h", ALLOC="many")
        self.stops("the scratch room is under", NFILES="9999900")
        self.stops("with this run, scratch would be above", NFILES="9199881")
        self.stops("with this run, scratch would be above", KIB="19756644762")
        self.stops("Slurm input variable SBATCH_QOS", SBATCH_QOS="x")
        for x in (b"", self.wheel[:-1]):
            self.stops("the h5py wheel did not follow the script whole", wheel=x)
        self.stops("a file of the package did not arrive as sent", wheel=self.wheel[:-1] + bytes([self.wheel[-1] ^ 1]))
        self.stops("a file of the package did not arrive as sent", ("LIMIT = 1e-6\n", "LIMIT = 1e-5\n"))
        (self.store / "SHA256SUMS").write_text("other\n")
        self.stops("the packing job's SHA256SUMS is not the one that came home")
        good, self.sums = self.sums, "0" * 63
        self.assertIn("STOP usage", self.sh(["bash", "-s", "submit", self.sums], self.script().encode()).stdout)
        self.sums = good
        shutil.rmtree(self.store)
        self.stops(f"no {self.store}")

    def test_the_submission(self):
        by_name = "scancel -u josephrb -n weights_check"
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled=by_name, SBRC="1", SBOUT=x)
        self.stops("sbatch printed", cancelled=by_name, SBOUT="error")
        self.stops("job 777 does not show TimeLimit=04:00:00", cancelled="scancel 777", TLIM="02:00:00")
        self.stops("job 777 does not show Account=m5425", cancelled="scancel 777", AC="m3246")
        for x in ({"NN": "2"}, {"WHY": "Priority"}, {"QOS": "debug"}):
            self.stops("job 777 is not one held regular job on one node", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")


class Committed(unittest.TestCase):
    def test_the_scripts(self):
        self.assertEqual(MK.main(["--repo", REPO, "--check"]), 0)
        sub, con = ((PKG / n).read_text() for n in ("submit_remote.sh", "connect_wcheck.sh"))
        for text in (sub, con.split("\n# --- end of the block", 1)[1].split("TAPE_RE=")[0]):
            self.assertNotRegex(text, r'(^|[/"\s=])[.]tape([/"\s]|$)')

    def test_the_files(self):
        self.assertEqual((PKG / "newbins.py").read_bytes(), (PKG.parent / "weights-user-20261227/newbins.py").read_bytes())
        self.assertEqual((PKG / "compare.py").read_bytes(), (PKG.parent / "weights-user-20261227/compare.py").read_bytes())
        job = (PKG / "job.sh").read_text()
        self.assertEqual(sorted(re.search(r'BINNINGS="([^"]*)"', job)[1].split()), MK.BINNINGS)
        self.assertEqual(sorted(re.search(r'\nNB="([^"]*)"', (PKG / "fetch_remote.sh").read_text())[1].split()), MK.BINNINGS)
        self.assertIn("MANY=47;", job)
        self.assertIn("; FILES=47\n", job)
        self.assertEqual(len({x.split("\t")[1] for x in (PACK / "list.tsv").read_text().splitlines()[1:]}), 47)
        k = json.loads((PKG / "constants.json").read_text())
        self.assertEqual((len(k["groups"]["statistics"]), len(k["own_factor_by_pt"])), (2000, 167))


if __name__ == "__main__":
    unittest.main()
