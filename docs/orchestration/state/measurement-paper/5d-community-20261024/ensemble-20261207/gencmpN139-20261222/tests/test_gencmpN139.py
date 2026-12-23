#!/usr/bin/env python3
"""Tests of gencmpN139-20261222 (local; no NERSC, no ROOT; needs numpy).   python3 -B tests/test_gencmpN139.py [-v]

The submit script runs for real on a fake pscratch with stub Slurm commands. The steps then run on the files it wrote, on synthetic
events, through the unchanged driver; ROOT is the driver tests' fake. The macro itself and the two flux histograms are stubbed: only
the job's own 135 controls test them."""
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

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = PKG.parents[6]
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

TOKEN = "ACK-COV2D-T1"
PW_RE = r"gencmpN139-\d{8}T\d{6}Z"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Case(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps = self.d / "ps"
        self.ps.mkdir()
        self.log = self.d / "calls"
        for n, b in {"squeue": 'cat "$T/sq" 2>/dev/null; true', "sacct": 'cat "$T/sa" 2>/dev/null; true',
                     "iris": 'echo "m3246_g x y ${IRIS:-10.0 100.0}"', "lfs": 'echo "/pscratch 5 ${LFS:-900000000} 0"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo ${SB:-777}', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": 'echo "JobId=777 JobName=${JN:-gencmpn139} Account=${ACC:-m3246_g} TimeLimit=00:30:00 QOS=gpu_debug NumNodes=1 JobState=PENDING x"'}.items():
            fake_bin(self.d, n, b)
        for ln in (PKG / "INPUTS-N139.sha256").read_text().splitlines():
            p = ln.split()[1]
            if p.startswith("/pscratch/sd/j/josephrb/"):
                f = self.ps / p[len("/pscratch/sd/j/josephrb/"):]
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("x")
        for f in ("NATIVE.sha256", "NATIVE-RAW.sizes"):
            for ln in (PKG / f).read_text().splitlines():
                a, p = ln.split()
                q = self.ps / p[len("/pscratch/sd/j/josephrb/"):]
                q.parent.mkdir(parents=True, exist_ok=True)
                with q.open("wb") as fh:
                    fh.truncate(1 if len(a) == 64 else int(a))        # sparse

    def submit(self, edit=None, argv=("submit",), **env):
        src = (PKG / "submit_remote.sh").read_text()
        head, rest = src.split("\nput ", 1)
        head = head.replace("P=/pscratch/sd/j/josephrb\n", f"P={self.ps}\n")
        assert str(self.ps) in head
        i = rest.rindex("@@END-OF-SENT-FILE@@")
        tail = rest[i:].replace('  n=$((n + 1)); [ -f', f'  p=${{p/#\\/pscratch\\/sd\\/j\\/josephrb/{self.ps}}}\n  n=$((n + 1)); [ -f')
        t2 = tail.replace("  h=$((h + 1)); s=$(stat", f"  p=${{p/#\\/pscratch\\/sd\\/j\\/josephrb/{self.ps}}}; h=$((h + 1)); s=$(stat")
        assert tail != rest[i:] and t2 != tail
        tail = t2
        src = head + "\nput " + rest[:i] + tail
        if edit:
            assert src.count(edit[0]) == 1, edit[0]
            src = src.replace(*edit)
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=120,
                              env={**{k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_"))},
                                   "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def pw(self):
        got = [p for p in self.ps.iterdir() if re.fullmatch(PW_RE, p.name)]
        self.assertEqual(len(got), 1)
        return got[0]

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


class Submit(Case):
    def test_writes_every_file_and_submits_one_debug_job(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2000:])
        pw = self.pw()
        self.assertIn("pinned inputs: 33 listed, 0 missing", r.stdout)
        self.assertIn("native files: 284 listed, 0 missing or changed", r.stdout)
        self.assertIn("\n777|gencmpn139|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual(len(self.calls()), 1)
        for w in ("-A m3246_g", "-q debug", "-N 1", "-t 00:30:00", "-J gencmpn139 ", f"{pw}/job.sh {pw}"):
            self.assertIn(w, self.calls()[0])
        rows = [ln.split("  ") for ln in (pw / "sent.sha256").read_text().splitlines()]
        self.assertEqual({p for _, p in rows}, {str(f.relative_to(pw)) for f in pw.rglob("*") if f.is_file()} - {"sent.sha256", "job.jobid"})
        for h, p in rows:
            self.assertEqual(sha((pw / p).read_bytes()), h)
        for d, m in (("135", "0.135"), ("139", "0.13957")):
            self.assertRegex((pw / f"tree{d}/3d-unfolding/genie/genie_to_xsec3d.py").read_text(), rf"(?m)^MASS_PI_PM = {re.escape(m)} ")
            self.assertRegex((pw / f"tree{d}/3d-unfolding/genie/gibuu_to_xsec3d.py").read_text(), rf"(?m)^MASS_PI, MASS_P = {re.escape(m)},")
            self.assertRegex((pw / f"macro{d}/nuwro_to_flat_5d.C").read_text(), rf"const double MPI = {re.escape(m)},")

    def test_a_missing_or_changed_native_file_stops(self):
        raw = sorted((self.ps / "gencmp-20261101/d/gen").rglob("nuwro.root"))[3]
        raw.write_text("short")
        r = self.submit()
        self.assertEqual((r.returncode, self.calls()), (2, []))
        self.assertRegex(r.stdout, r"(?m)^SIZE 5 not \d+ ")
        shutil.rmtree(self.pw())
        raw.unlink()
        r = self.submit()
        self.assertEqual((r.returncode, self.calls()), (2, []))
        self.assertRegex(r.stdout, r"(?m)^MISSING \S+/nuwro\.root$")

    def test_a_job_that_is_not_the_declared_one_is_cancelled(self):
        self.assertEqual(self.submit(ACC="m3246").returncode, 2)
        self.assertEqual(self.calls()[-1], "scancel 777")
        shutil.rmtree(self.pw())
        self.assertEqual(self.submit(JN="gencmpN139").returncode, 2)           # the job name is the lowercase one
        self.assertEqual(self.calls()[-1], "scancel 777")

    def test_a_live_job_of_that_name_stops(self):
        (self.d / "sq").write_text("5 gencmpn139 RUNNING\n")
        self.assertEqual((self.submit().returncode, self.calls()), (2, []))


RUN = r"""
import io, sys
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
pw, o3, tests, args = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
import numpy as np
sys.path.insert(0, pw)
root = mock.MagicMock(name="ROOT")
sys.modules["ROOT"] = root
import hyd139 as H
import nat139 as N
real = H.load_driver
def load_driver(p):
    R, W = real(p)
    W.ORDER3, W.POOL = o3, o3 + "/pool"
    sys.path.insert(0, tests)
    import test_fd_gencmp_rebuild as T
    class Root(T.FakeROOT):                       # the driver tests' ROOT over np.savez bytes, plus opening a file by path
        class gROOT:
            GetVersion = staticmethod(lambda: "fake")
            SetBatch = staticmethod(lambda b: None)
        class TFile:
            Open = staticmethod(lambda q, *a: T.FakeROOT().TMemFile(q, Path(q).read_bytes(), Path(q).stat().st_size, "READ"))
        def RDataFrame(self, tree, path=None):
            return T.FakeDF(tree if path is None else self.TFile.Open(path).Get(tree))
    fake = Root()
    sys.modules["ROOT"] = fake
    R.gfr.import_root = lambda: fake
    def read_th1(ROOT, path, name):               # the two flux histograms, on phi_t's bins
        e = np.arange(0.0, 100.5, 0.5)
        # NuWro's own flux is flat here; the supplement's is phi_t's shape above 50 GeV, as the driver's control requires
        return e, np.where(e[:-1] < 50, 1.0, 0.0) if "nuwro" in path else np.where(e[:-1] >= 50, np.exp(-e[:-1] / 5), 0.0)
    R.gfr.read_th1 = read_th1
    return R, W
H.load_driver = load_driver
sys.exit(N.main([pw, *args]))
"""


class Steps(Case):
    """The steps on the files the submit script wrote, through the unchanged driver, on synthetic events in a fake ROOT."""

    def world(self):
        sys.path.insert(0, str(REPO / "nd-unfolding/tests"))
        import test_fd_gencmp_rebuild as T
        self.assertEqual(self.submit().returncode, 0)
        self.p, self.o3 = self.pw(), self.ps / "eav139-order3-20261215"
        self.gen = self.ps / "gencmp-20261101/d/gen"
        self.events = {}
        for i, f in enumerate(sorted(self.gen.rglob("flat5d.root"))):
            self.events[f.relative_to(self.gen)] = d = {**T.nuwro_flat(40, seed=i), "nTotal": 40.0}
            self.flat(f, d)
            (f.parent / "nuwro.root").write_text(f"raw {i}")
        e = np.arange(0.0, 100.5, 0.5)
        dens = np.exp(-e[:-1] / 5)
        np.savez(self.o3 / "gen5d_fluxfix/phi_t.npz", edges=e, phi_t_density=dens, Phi_t=float((dens * 0.5).sum()))
        (self.o3 / "pool").mkdir()
        for b, P in enumerate(T.synthetic_pools()):
            np.save(self.o3 / f"pool/pool_b{b}.npy", P)
        src = (self.p / "nat139.py").read_text()
        src, n = re.subn(r'(?m)^ROOT135 = "/pscratch/sd/j/josephrb/', f'ROOT135 = "{self.ps}/', src)
        self.assertEqual(n, 1)
        (self.p / "nat139.py").write_text(src)
        self.repin()

    def flat(self, f, d):
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("wb") as fh:
            np.savez(fh, **d)

    def repin(self):
        for name in ("INPUTS-N139.sha256", "NATIVE.sha256", "NATIVE-RAW.sizes"):
            out = []
            for ln in (PKG / name).read_text().splitlines():
                q = ln.split()[1].replace("/pscratch/sd/j/josephrb/measurement-paper/phase1/mp5/run/pool", f"{self.o3}/pool")
                q = q.replace("/pscratch/sd/j/josephrb", str(self.ps)).replace("@PW@", str(self.p))
                b = Path(q).read_bytes()
                out.append(f"{len(b) if name.endswith('sizes') else sha(b)}  {q}\n")
            (self.p / name).write_text("".join(out))

    def step(self, *args):
        r = subprocess.run([sys.executable, "-B", "-c", RUN, str(self.p), str(self.o3), str(REPO / "nd-unfolding/tests"), *args],
                           capture_output=True, text=True, timeout=600, cwd=self.p)
        return r.returncode, r.stdout + r.stderr

    def flatten(self, d, change=()):
        for i, (rel, ev) in enumerate(self.events.items()):
            ev = dict(ev)
            if d == "139":
                ev["eavail"] = ev["eavail"] - 0.00457 * (np.arange(40) % 3)
            if str(rel) in change:
                ev["pt"] = ev["pt"] + 1e-15
                ev["pt"][0] = 1.0
            self.flat(self.p / f"flat{d}" / rel, ev)

    def test_stage_copies_and_refuses(self):
        self.world()
        rc, out = self.step("stage")
        self.assertEqual(rc, 0, out[-3000:])
        self.assertEqual(len([f for f in (self.p / "stage").rglob("*") if f.is_file()]), 284)
        self.assertEqual(len((self.p / "stage.sha256").read_text().splitlines()), 284)
        for q in (self.gen / "main/c007/a0/nuwro.root", self.gen / "supp/c003/a0/flat5d.root", self.gen.parent / "rebuild/nuwro_CHnative_wonly.npz"):
            shutil.rmtree(self.p / "stage")
            keep = q.read_bytes()
            q.write_bytes(keep + b"\n")
            rc, out = self.step("stage")
            self.assertEqual(rc, 2, out[-2000:])
            self.assertIn(f"REFUSED: {q}", out)
            q.write_bytes(keep)

    def test_flats_names_every_file_that_fails(self):
        self.world()
        self.assertEqual(self.step("stage")[0], 0)
        two = ("main/c003/a0/flat5d.root", "supp/c010/a0/flat5d.root")
        self.flatten("135", two)
        rc, out = self.step("flats", "135")
        self.assertEqual(rc, 3, out[-2000:])
        self.assertEqual(sorted(re.findall(r"(?m)^FLAT FAILED (\S+): 135 pt is not the pinned file's$", out)), sorted(two))
        self.assertIn("CONTROL FAILED: flats 135: 2 of 138 files failed", out)
        self.flatten("135")
        rc, out = self.step("flats", "135")                           # before any 139 file exists
        self.assertEqual(rc, 0, out[-2000:])
        self.assertIn("FLATS 135 OK 138 files, 135 bit for bit", out)
        self.flatten("139", two[:1])
        rc, out = self.step("flats", "139")
        self.assertEqual((rc, re.findall(r"(?m)^FLAT FAILED (\S+): 139 pt differs", out)), (3, [two[0]]), out[-2000:])
        self.flatten("139")
        rc, out = self.step("flats", "139")
        self.assertEqual(rc, 0, out[-2000:])
        self.assertIn(f"139 differs by {138 * 39} charged pions", out)
        for rel, ev in self.events.items():
            self.flat(self.p / "flat139" / rel, ev)                   # the 135 macro run twice
        self.assertIn("no charged pion in any file", self.step("flats", "139")[1])

    def test_135_must_equal_the_old_rebuild_then_139(self):
        self.world()
        self.assertEqual(self.step("stage")[0], 0)
        self.flatten("135")
        self.flatten("139")
        st, out135 = self.p / "stage/rebuild", self.p / "out/n135"
        for f in st.glob("*.npz"):                                    # an old rebuild of other events
            np.savez(f, **{k: np.zeros(65856) for k in ("xsec_flat", "sumw2_flat", "nevt_flat")})
        rc, out = self.step("gen", "135")
        self.assertEqual(rc, 3, out[-3000:])
        self.assertIn("CONTROL FAILED: 135 nuwro_CHnative_ana_s202611011", out)
        self.assertEqual(len(list(out135.glob("*.npz"))), 8)
        for f in out135.glob("*.npz"):
            shutil.copy(f, st)

        def again():
            shutil.rmtree(out135)
            (self.p / "INPUTS-135.filled.sha256").unlink()
            return self.step("gen", "135")
        rc, out = again()
        self.assertEqual(rc, 0, out[-3000:])
        self.assertIn("all 8 variants equal the 135 rebuild's bit for bit", out)
        rec = json.loads((out135 / "rebuild.json").read_text())       # the 135 run's file order reached the driver
        order = json.loads((PKG / "REF135-N.json").read_text())["order"]
        got = [r["path"].split("/flat135/")[1] for r in rec["inputs_read"] if "/flat135/" in r["path"]]
        self.assertEqual(got, order["main"] + order["supp"])
        with np.load(st / "nuwro_CHnative_wonly.npz") as z:
            a = {k: z[k] for k in z.files}
        i = int(np.flatnonzero(a["xsec_flat"])[0])
        a["xsec_flat"][i] = np.nextafter(a["xsec_flat"][i], 1.0)      # one bit in one cell of one variant
        np.savez(st / "nuwro_CHnative_wonly.npz", **a)
        rc, out = again()
        self.assertEqual(rc, 3, out[-3000:])
        self.assertIn("135 nuwro_CHnative_wonly: ['xsec_flat'] differ", out)
        rc, out = self.step("gen", "139")
        self.assertEqual(rc, 0, out[-3000:])
        self.assertIn("charged-pion mass 0.13957 ", out)
        x, y = (np.load(self.p / f"out/{n}/nuwro_CHnative_gen.npz")["nevt_flat"] for n in ("n135", "n139"))
        self.assertFalse(np.array_equal(x, y))                        # the mass reaches the arrays
        self.assertGreater(y.sum(), 1000)
        (self.p / "flat139/main/c001/a0/flat5d.root").unlink()
        shutil.rmtree(self.p / "out/n139")
        (self.p / "INPUTS-139.filled.sha256").unlink()
        rc, out = self.step("gen", "139")
        self.assertEqual(rc, 2, out[-2000:])
        self.assertIn("does not hold exactly the 138 files", out)


class Job(Case):
    """job.sh itself, with its fixed paths moved to this fake root and stubs for conda, python3 and root."""
    ALL = ["stage", "flats 135", "gen 135", "flats 139", "gen 139"]

    def job(self, **env):
        n = len(list(self.ps.glob("gencmpN139-*")))
        pw = self.ps / f"gencmpN139-20261222T0102{n:02d}Z"
        for i in range(138):
            q = pw / f"stage/gen/{'main' if i < 128 else 'supp'}/c{i:03d}/a0"
            q.mkdir(parents=True)
            (q / "nuwro.root").write_text("x")
        (pw / "setup_nuwro.sh").write_text('[ -z "$NOSETUP" ]\n')
        (pw / "sent.sha256").write_text(f"{sha((pw / 'setup_nuwro.sh').read_bytes())}  setup_nuwro.sh\n")
        fake_bin(self.d, "conda", "[ -z \"$NOCONDA\" ] || exit 1; echo 'conda() { :; }'")
        fake_bin(self.d, "python3", """case "$*" in *sys.prefix*) echo "${PREFIX:-$T/env}"; exit 0 ;; esac
s="${*:4}"; echo "$s" >> "$T/calls"; echo a > "out/${s// /-}.json"
[ "$s" != "$BADSTEP" ] || exit 3""")
        fake_bin(self.d, "root", """a="${!#}"; o=${a##*,\\"}; o=${o%\\")}
case "$a" in *"$BADROOT"*) [ -z "$BADROOT" ] || { echo "Failed to call $a"; exit 0; } ;; esac
echo "$a" > "$o"; echo "nuwro_to_flat_5d: wrote $o" """)
        mc = self.d / "mc/usr/lib64"
        mc.mkdir(parents=True, exist_ok=True)
        src = (PKG / "job.sh").read_text()
        for f, h in (("libssl.so.1.0.1e", "09014658ec1cf8732017a140682980df6c1b864000d03785d0190b9c159e36b8"),
                     ("libcrypto.so.1.0.1e", "e2d490bd55499035af622d53386ea8a45601f4d62747a495a2e657df6ca73c1b")):
            (mc / f).write_text(f)
            self.assertEqual(src.count(h), 1)
            src = src.replace(h, sha(f.encode()) if not env.get("BADSHIM") else "0" * 64)
        for old, new in (("/pscratch/sd/j/josephrb", str(self.ps)), ("ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28", f"ENVP={self.d}/env"),
                         ("CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda", f"CONDA={self.d}/bin/conda"),
                         ("MC=/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3", f"MC={self.d}/mc")):
            self.assertEqual(src.count(old), 1, old)
            src = src.replace(old, new)
        (self.d / "job.sh").write_text(src)
        self.log.unlink(missing_ok=True)
        r = subprocess.run(["bash", str(self.d / "job.sh"), str(pw)], capture_output=True, text=True, timeout=120, cwd=self.d,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "BADROOT": "", **env})
        return r, pw

    def test_the_steps_in_order_with_138_flattenings_each(self):
        r, pw = self.job()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        self.assertEqual(self.calls(), self.ALL)
        self.assertRegex(r.stdout, r"(?s)FLATTEN 135 n=138 bad=0.*STEP gen 135 rc=0.*FLATTEN 139 n=138 bad=0")
        for d in ("135", "139"):
            fs = sorted((pw / f"flat{d}").rglob("flat5d.root"))
            self.assertEqual(len(fs), 138)
            for f in fs:
                a = f.read_text()
                self.assertIn(f"/macro{d}/nuwro_to_flat_5d.C(", a)
                self.assertIn(f"/stage/gen/{f.parent.relative_to(pw / f'flat{d}')}/nuwro.root", a)
        self.assertEqual(len((pw / "out.sha256").read_text().splitlines()), 5)

    def test_a_failure_stops_what_rests_on_it(self):
        A = self.ALL
        for i, bad in enumerate(A):
            want = A[:i + 1]
            with self.subTest(bad):
                r, _ = self.job(BADSTEP=bad)
                self.assertEqual((r.returncode, self.calls()), (3, want), r.stdout)
                self.assertIn("GENCMPN139 rc=3 ", r.stdout)
        for kw, rc, n in ((dict(BADROOT="flat135/supp/c130"), 3, 1), (dict(BADROOT="flat139/supp/c130"), 3, 3), (dict(NOSETUP="1"), 3, 1), (dict(BADSHIM="1"), 2, 1)):
            with self.subTest(kw):
                r, pw = self.job(**kw)
                self.assertEqual((r.returncode, self.calls()), (rc, A[:n]), r.stdout)
                self.assertEqual((pw / "flat139").exists(), n == 3)
        r, _ = self.job(NOCONDA="1")
        self.assertEqual((r.returncode, self.calls()), (2, []), r.stdout)


class Fetch(Case):
    def test_prints_the_records_and_no_npz(self):
        self.submit()
        pw = self.pw()
        src = (PKG / "fetch_remote.sh").read_text().replace("P=/pscratch/sd/j/josephrb\n", f"P={self.ps}\n")
        go = lambda *a: subprocess.run(["bash", "-s", *a], input=src, capture_output=True, text=True, timeout=60,  # noqa: E731
                                       env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d)})
        self.assertEqual(go("fetch", pw.name).returncode, 3)
        fs = ["logs/job-777.out", "logs/job-777.err", "stage.sha256", "out.sha256", "out/flats135.json", "out/flats139.json"]
        fs += [f"out/n{d}/rebuild.json" for d in ("135", "139")]
        for f in [*fs, "out/n139/a.npz", "stage/x"]:
            (pw / f).parent.mkdir(parents=True, exist_ok=True)
            (pw / f).write_text(f"text of {f}\n")
        r = go("fetch", pw.name)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        for f in fs:
            self.assertIn(f"text of {f}\n", r.stdout)
        self.assertIn(" out/n139/a.npz\n", r.stdout)
        self.assertNotIn("text of out/n139/a.npz", r.stdout)
        self.assertNotIn("stage/x", r.stdout)
        for bad in (("fetch",), ("fetch", "../x"), ("submit", pw.name)):
            self.assertEqual(go(*bad).returncode, 2)


class Generated(unittest.TestCase):
    """Apart from Launcher, whose setUp skips on hosted CI: this check must run there."""

    def test_generated_files_match_and_the_job_writes_only_in_its_pw(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_gencmpN139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = "".join((PKG / f).read_text() for f in ("job.sh", "submit_extra.sh", "fetch_remote.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod|git)\b", own))


    def test_the_job_name_is_one_the_window_guard_accepts(self):
        """The guard, the release step and the job registry take lowercase names only: a package based on this one keeps this test."""
        names = re.findall(r"(?m)^J=(.*)$", (PKG / "submit_remote.sh").read_text())
        self.assertEqual(len(names), 1)
        self.assertRegex(names[0], r"^[a-z0-9_]+$")


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("gencmpN139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("submit_remote.sh", "fetch_remote.sh"):
            shutil.copy(PKG / f, self.pkg)
        src = (PKG / "connect_gencmpN139.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.head, self.tail = src[:b0] + blk, src[b1:]
        self.install()
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def install(self, tail=None):
        (self.pkg / "connect_gencmpN139.sh").write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / "connect_gencmpN139.sh").read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / "connect_gencmpN139.sh"), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        pw = "gencmpN139-20261222T010203Z"
        self.refused(3, "0" * 64, TOKEN, "submit")
        self.refused(2, self.sha, "nope", "submit")
        self.refused(3, self.sha, "ACK-COV2D-T2", "submit")
        self.refused(4, self.sha, TOKEN, "submit", T_CERT="1000")
        for bad in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", pw + ";ls"), ("debug",)):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        self.refused(0, self.sha, TOKEN, "submit", "--check-only")
        self.refused(0, self.sha, TOKEN, "fetch", pw, "--check-only")

    def test_a_changed_script_or_a_tape_path_refuses(self):
        p = self.pkg / "submit_remote.sh"
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, "submit")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "submit")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), ("fetch gencmpN139-20261222T010203Z", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual(len(log), 1)
            self.assertTrue(log[0].endswith(f"bash -s {mode}"), log[0])
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f).read_bytes())
            self.assertNotIn("\nremote\n", r.stdout)


if __name__ == "__main__":
    unittest.main()
