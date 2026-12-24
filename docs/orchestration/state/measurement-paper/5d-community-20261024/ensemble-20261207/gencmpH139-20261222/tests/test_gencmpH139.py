#!/usr/bin/env python3
"""Tests of gencmpH139-20261222 (local; no NERSC, no ROOT; needs numpy).   python3 -B tests/test_gencmpH139.py [-v]

The submit script runs for real on a fake pscratch with stub Slurm commands. The 135 and 139 GiBUU steps then run on the files
it wrote, on synthetic events, through the unchanged driver and MP3-C code: the alternative-weight step must agree with the
driver bit for bit. What reads ROOT (the flattening, NuWro's histograms, GENIE) is stubbed here: only the job's own 135
controls test it."""
import hashlib
import importlib.util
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
PW_RE = r"gencmpH139-\d{8}T\d{6}Z"
O3 = "/pscratch/sd/j/josephrb/eav139-order3-20261215"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


def load(path):
    spec = importlib.util.spec_from_file_location("hyd139", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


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
                     "scontrol": 'echo "JobId=777 JobName=${JN:-gencmph139} Account=${ACC:-m3246_g} TimeLimit=00:30:00 QOS=gpu_debug NumNodes=1 x"'}.items():
            fake_bin(self.d, n, b)
        for ln in (PKG / "INPUTS-H139.sha256").read_text().splitlines():
            p = ln.split()[1]
            if p.startswith("/pscratch/sd/j/josephrb/"):
                f = self.ps / p[len("/pscratch/sd/j/josephrb/"):]
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("x")
        (self.d / "flux.dat").write_text("x")
        for f in ("HYDROGEN.sha256", "NUWRO-RAW.sizes"):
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
        tail = rest[i:].replace('  n=$((n + 1)); [ -f', f'  p=${{p/#\\/pscratch\\/sd\\/j\\/josephrb/{self.ps}}}; case "$p" in /cvmfs/*) p={self.d}/flux.dat ;; esac\n  n=$((n + 1)); [ -f')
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
        n = self.ps / "gencmp-20261101/d/gen/main/c001/a0/nuwro.root"
        n.parent.mkdir(parents=True)
        n.write_text("native")
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2000:])
        pw = self.pw()
        self.assertIn("pinned inputs: 43 listed, 0 missing", r.stdout)
        self.assertIn("hydrogen files: 140 listed, 0 missing or changed", r.stdout)
        self.assertIn("\n6 main/c001/a0/nuwro.root\n", r.stdout)               # the native files are listed
        self.assertRegex(r.stdout, r"b/out.*No such file")                     # and an absent folder is not fatal
        self.assertEqual(len(self.calls()), 1)
        for w in ("-A m3246_g", "-q debug", "-N 1", "-t 00:30:00", "-J gencmph139 ", f"{pw}/job.sh {pw}"):
            self.assertIn(w, self.calls()[0])
        rows = [ln.split("  ") for ln in (pw / "sent.sha256").read_text().splitlines()]
        self.assertEqual({p for _, p in rows}, {str(f.relative_to(pw)) for f in pw.rglob("*") if f.is_file()} - {"sent.sha256", "job.jobid"})
        for h, p in rows:
            self.assertEqual(sha((pw / p).read_bytes()), h)
        for d, m in (("135", "0.135"), ("139", "0.13957")):
            self.assertRegex((pw / f"tree{d}/3d-unfolding/genie/genie_to_xsec3d.py").read_text(), rf"(?m)^MASS_PI_PM = {re.escape(m)} ")
            self.assertRegex((pw / f"tree{d}/3d-unfolding/genie/gibuu_to_xsec3d.py").read_text(), rf"(?m)^MASS_PI, MASS_P = {re.escape(m)},")
            self.assertRegex((pw / f"macro{d}/nuwro_to_flat_5d.C").read_text(), rf"const double MPI = {re.escape(m)},")

    def test_a_missing_or_changed_hydrogen_file_stops(self):
        raw = sorted((self.ps / "measurement-paper/phase1/mp3b").rglob("nuwro.root"))[3]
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
        self.assertEqual(self.submit(JN="gencmpH139").returncode, 2)           # the job name is the lowercase one
        self.assertEqual(self.calls()[-1], "scancel 777")

    def test_a_live_job_of_that_name_stops(self):
        (self.d / "sq").write_text("5 gencmph139 RUNNING\n")
        self.assertEqual((self.submit().returncode, self.calls()), (2, []))


class Flats(unittest.TestCase):
    def test_only_whole_charged_pions_in_eavail_pass(self):
        H = load(PKG / "hyd139.py")
        n = np.array([0, 1, 3, 0, 2])
        a = {"cc": np.ones(5, np.int32), "pt": np.array([1.0, 2, 3, np.nan, 5]), "eavail": np.linspace(0.5, 2, 5)}
        b = {**a, "eavail": a["eavail"] - 0.00457 * n}
        self.assertEqual(H.compare_flats((a, 5.0), (b, 5.0), (a, 5.0)), (None, 6))
        bad = {"nTotal": ((a, 5.0), (b, 4.0), (a, 5.0)), "135 pt": (({**a, "pt": a["pt"] + 1e-15}, 5.0), (b, 5.0), (a, 5.0)),
               "139 pt": ((a, 5.0), ({**b, "pt": a["pt"] * 2}, 5.0), (a, 5.0)),
               "not a whole": ((a, 5.0), ({**b, "eavail": b["eavail"] - 1e-5}, 5.0), (a, 5.0)),
               "whole number of": ((a, 5.0), ({**a, "eavail": a["eavail"] + 0.00457}, 5.0), (a, 5.0)),
               "135 cc": (({**a, "cc": a["cc"].astype(np.int64)}, 5.0), (b, 5.0), (a, 5.0))}
        for why, args in bad.items():
            with self.subTest(why):
                self.assertIn(why, H.compare_flats(*args)[0])


RUN = r"""
import sys
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
pw, o3, args = sys.argv[1], sys.argv[2], sys.argv[3:]
import numpy as np
root = mock.MagicMock(name="ROOT")
root.gROOT.GetVersion.return_value = "stub"
sys.modules["ROOT"] = root
sys.path.insert(0, pw)
import hyd139 as H
real = H.load_driver
def load_driver(p):
    R, W = real(p)
    W.ORDER3, W.POOL = o3, o3 + "/pool"
    R.install_memroot = lambda *a: []
    flux, rn = R.gfr.DEFAULTS["gibuu_flux"], R.read_noatime
    R.read_noatime = lambda q: (lambda b, r: (b, dict(r, path=q)))(*rn(o3 + "/flux.dat" if str(q) == flux else q))
    lt = np.loadtxt
    np.loadtxt = lambda f, **k: lt(o3 + "/flux.dat" if str(f) == flux else f, **k)
    def nuwro(ctx, name, files, tmeta):            # NuWro's files are ROOT: GiBUU's events stand in, after its own files are listed
        assert (len(files["main"]), len(files["supp"])) == (25, 5)
        return R.load_gibuu(ctx, "gibuu_H", R.sample_files(ctx, "gibuu_H"), None)
    R.LOADERS["nuwro_H"] = nuwro
    return R, W
H.load_driver = load_driver
H.S5P135 = o3 + "/s5p135"
if args[0] == "genie":
    import types
    m = types.ModuleType("mp3a_build")
    ok = args[2] == "ok"
    c = {"bitwise_equal": ok, "sumw2_bitwise": True}
    def one(ROOT, g5, gen, out):
        np.savez(out + "/mp3a_fine_genie_cv.npz", **{k: np.full(65856, 2.0) for k in ("xsec_H1", "sumw2_H1", "nevt_H1", "xsec_C12", "sumw2_C12", "nevt_C12")})
        y = {"matches_product_meta": True}
        return {"control_main": c, "control_full": c, "normalisation_recomputed": {"A_bitwise": True, "B_bitwise": True}, "gst": y, "supplement_file": y}
    m.one = one
    real2 = H.load_driver
    def with_stub(p):
        r = real2(p)
        sys.modules["mp3a_build"] = m
        return r
    H.load_driver = with_stub
    args = args[:2]
sys.exit(H.main([pw, *args]))
"""


class Steps(Case):
    """The steps on the files the submit script wrote; the pscratch paths are moved to the fake root."""

    def world(self):
        sys.path.insert(0, str(REPO / "nd-unfolding/tests"))
        import test_fd_gencmp_rebuild as T
        self.assertEqual(self.submit().returncode, 0)
        self.p, self.o3 = self.pw(), self.ps / "eav139-order3-20261215"
        for i, f in enumerate(sorted((self.ps / "measurement-paper/phase1/mp3c/prod").rglob("FinalEvents.dat"))):
            f.write_text(T.gibuu_text(n_ev=60, seed=i))
        for f in (self.ps / "measurement-paper/phase1/mp3b").rglob("nuwro.root"):
            f.write_text("raw " + f.parent.parent.name)
        e = np.arange(0.0, 100.5, 0.5)
        dens = np.exp(-e[:-1] / 5)
        z = self.o3 / "gen5d_fluxfix/phi_t.npz"
        np.savez(z, edges=e, phi_t_density=dens, Phi_t=float((dens * 0.5).sum()))
        z.with_suffix(".json").write_text(json.dumps({"npz_sha256": sha(z.read_bytes())}))
        E = np.arange(0.025, 20.0, 0.05)
        np.savetxt(self.o3 / "flux.dat", np.column_stack([E, np.exp(-E / 5)]))
        (self.o3 / "pool").mkdir()
        for b, P in enumerate(T.synthetic_pools()):
            np.save(self.o3 / f"pool/pool_b{b}.npy", P)
        src = (self.p / "hyd139.py").read_text()                      # the hydrogen roots, moved with the fake pscratch
        for k in ("MP3B", "MP3C"):
            src, n = re.subn(rf'(?m)^{k} = "/pscratch/sd/j/josephrb/', f'{k} = "{self.ps}/', src)
            self.assertEqual(n, 1)
        (self.p / "hyd139.py").write_text(src)
        self.repin()

    def here(self, p):
        p = p.replace("/pscratch/sd/j/josephrb/measurement-paper/phase1/mp5/run/pool", f"{self.o3}/pool")
        return p.replace("/pscratch/sd/j/josephrb", str(self.ps)).replace("@PW@", str(self.p))

    def repin(self):
        for name in ("INPUTS-H139.sha256", "HYDROGEN.sha256", "NUWRO-RAW.sizes"):
            out = []
            for ln in (PKG / name).read_text().splitlines():
                q = self.here(ln.split()[1])
                b = (self.o3 / "flux.dat" if q.startswith("/cvmfs/") else Path(q)).read_bytes()
                out.append(f"{len(b) if name.endswith('sizes') else sha(b)}  {q}\n")
            (self.p / name).write_text("".join(out))

    def step(self, *args):
        r = subprocess.run([sys.executable, "-B", "-c", RUN, str(self.p), str(self.o3), *args], capture_output=True, text=True, timeout=600, cwd=self.p)
        return r.returncode, r.stdout + r.stderr

    def again(self, *names):
        for n in names:
            q = self.p / n
            shutil.rmtree(q) if q.is_dir() else q.unlink()

    def test_stage_copies_and_refuses(self):
        self.world()
        rc, out = self.step("stage")
        self.assertEqual(rc, 0, out[-3000:])
        self.assertEqual(len([f for f in (self.p / "stage").rglob("*") if f.is_file()]), 140)
        self.assertEqual(len((self.p / "stage.sha256").read_text().splitlines()), 140)
        for f in ("/FinalEvents.dat", "/nuwro.root"):
            self.again("stage")
            q = next(p for p in sorted((self.ps / "measurement-paper/phase1").rglob(Path(f).name)) if str(p).endswith(f))
            keep = q.read_bytes()
            q.write_bytes(keep + b"\n")
            rc, out = self.step("stage")
            self.assertEqual(rc, 2, out[-2000:])
            self.assertIn("REFUSED: ", out)
            q.write_bytes(keep)

    def test_135_then_139_then_the_alternative_weight(self):
        self.world()
        self.assertEqual(self.step("stage")[0], 0)
        for d in ("135", "139"):
            for f in (self.p / "stage").glob("H_*/c*/a*/flat5d.root"):
                t = self.p / f"flat{d}" / f.relative_to(self.p / "stage")
                t.parent.mkdir(parents=True)
                t.write_text(d + str(f))
        rc, out = self.step("gen", "135")                             # these events are not the committed record's
        self.assertEqual(rc, 3, out[-3000:])
        self.assertIn("CONTROL FAILED: 135 nuwro_H", out)
        H = load(PKG / "hyd139.py")
        ref = json.loads((PKG / "REF135.json").read_text())
        for s in ("nuwro_H", "gibuu_H"):
            with np.load(self.p / f"out/h135/{s}_gen.npz") as z:
                ref["gen"][s] = {k: H.adigest(z[k]) for k in H.KEYS}
        old = self.d / "old"
        old.mkdir()
        shutil.copy(self.p / "out/h135/gibuu_H_wonly.npz", old)
        ref["variants"]["gibuu_H_wonly"] = {"path": str(old / "gibuu_H_wonly.npz"), "sha256": sha((old / "gibuu_H_wonly.npz").read_bytes())}
        put = lambda: (self.p / "REF135.json").write_text(json.dumps(ref))  # noqa: E731
        put()
        self.again("out/h135", "INPUTS-135.filled.sha256")
        rc, out = self.step("gen", "135")
        self.assertEqual(rc, 0, out[-3000:])
        self.assertIn("variants equal to the 135 rebuild's: 1 of 16", out)
        self.assertIn("charged-pion mass 0.135 ", out)
        shutil.copy(self.p / "out/h135/gibuu_H_axisonly.npz", old / "gibuu_H_wonly.npz")      # a variant that differs
        ref["variants"]["gibuu_H_wonly"]["sha256"] = sha((old / "gibuu_H_wonly.npz").read_bytes())
        put()
        self.again("out/h135", "INPUTS-135.filled.sha256")
        rc, out = self.step("gen", "135")
        self.assertEqual(rc, 3, out[-3000:])
        self.assertIn("135 gibuu_H_wonly differs", out)
        rc, out = self.step("gen", "139")
        self.assertEqual(rc, 0, out[-3000:])
        self.assertIn("charged-pion mass 0.13957 ", out)
        self.assertEqual(len(list((self.p / "out/h139").glob("*_H_*.npz"))), 16)
        a, b = (np.load(self.p / f"out/{h}/gibuu_H_gen.npz")["nevt_flat"] for h in ("h135", "h139"))
        self.assertFalse(np.array_equal(a, b))                        # the mass reaches the arrays
        rc, out = self.step("alt", "139")                             # the MP3-C reader and the driver agree bit for bit
        self.assertEqual(rc, 0, out[-3000:])
        with np.load(self.p / "out/gibuu_H_alt_139.npz") as x, np.load(self.p / "out/h139/gibuu_H_gen.npz") as y:
            self.assertTrue(np.array_equal(x["nevt_flat"], y["nevt_flat"]))
            self.assertFalse(np.array_equal(x["xsec_flat"], y["xsec_flat"]))
        rc, out = self.step("alt", "135")                             # not the committed 135 arrays
        self.assertEqual(rc, 3, out[-3000:])
        self.assertFalse((self.p / "out/gibuu_H_alt_135.npz").exists())

    def test_genie_needs_its_control_and_reports_absent_135_products(self):
        self.world()
        rc, out = self.step("genie", "135", "ok")
        self.assertEqual(rc, 0, out[-2000:])
        self.assertIn("GENIE 135 NOT DONE: gone from ", out)
        rc, out = self.step("genie", "139", "no")
        self.assertEqual(rc, 3, out[-2000:])
        self.again("out/genie139")
        rc, out = self.step("genie", "139", "ok")
        self.assertEqual(rc, 0, out[-2000:])
        q = self.o3 / "s5p135/gen5d_fluxfix"
        q.mkdir(parents=True)
        for n in ("genie_cv_xsec5d.npz", "genie_cv_xsec5d_full.npz", "phi_t.npz", "phi_t.json"):
            (q / n).write_text(n)
        rc, out = self.step("genie", "135", "ok")
        self.assertEqual(rc, 2, out[-2000:])                          # present, but not the recorded product
        ref = json.loads((PKG / "REF135.json").read_text())
        ref["genie_products"] = {n: sha(f"{n}.npz".encode()) for n in ref["genie_products"]}
        (self.p / "REF135.json").write_text(json.dumps(ref))
        rc, out = self.step("genie", "135", "ok")
        self.assertEqual(rc, 3, out[-2000:])
        self.assertIn("are not MP3-A's", out)

    def test_a_wrong_converter_refuses(self):
        self.world()
        self.assertEqual(self.step("stage")[0], 0)
        f = self.p / "tree135/3d-unfolding/genie/gibuu_to_xsec3d.py"
        f.write_text(f.read_text().replace("MASS_PI, MASS_P = 0.135,", "MASS_PI, MASS_P = 0.13957,"))
        self.repin()
        rc, out = self.step("alt", "135")
        self.assertNotEqual(rc, 0)
        self.assertIn("REFUSED: the charged-pion masses are", out)


class Job(Case):
    """job.sh itself, with its fixed paths moved to this fake root and stubs for conda, python3 and root."""
    ALL = ["stage", "flats", "gen 135", "gen 139", "alt 135", "alt 139", "genie 135", "genie 139"]

    def job(self, **env):
        n = len(list(self.ps.glob("gencmpH139-*")))
        pw = self.ps / f"gencmpH139-20261222T0102{n:02d}Z"
        for i in range(30):
            q = pw / f"stage/{'H_main' if i < 25 else 'H_supp'}/c{i:02d}/a0"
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

    def test_the_steps_in_order_with_sixty_flattenings(self):
        r, pw = self.job()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        self.assertEqual(self.calls(), self.ALL)
        self.assertIn("FLATTEN n=60 bad=0", r.stdout)
        for d in ("135", "139"):
            fs = sorted((pw / f"flat{d}").rglob("flat5d.root"))
            self.assertEqual(len(fs), 30)
            for f in fs:
                a = f.read_text()
                self.assertIn(f"/macro{d}/nuwro_to_flat_5d.C(", a)
                self.assertIn(f"/stage/{f.parent.relative_to(pw / f'flat{d}')}/nuwro.root", a)
        self.assertEqual(len((pw / "out.sha256").read_text().splitlines()), 8)

    def test_a_failure_stops_what_rests_on_it(self):
        A = self.ALL
        for bad, want in (("stage", A[:1]), ("flats", A[:2]), ("gen 135", A[:3]), ("gen 139", A[:4]), ("alt 135", A[:5] + A[6:]), ("genie 135", A[:7])):
            with self.subTest(bad):
                r, _ = self.job(BADSTEP=bad)
                self.assertEqual((r.returncode, self.calls()), (3, want), r.stdout)
                self.assertIn("GENCMPH139 rc=3 ", r.stdout)
        for kw, rc in ((dict(BADROOT="flat139/H_supp/c27"), 3), (dict(NOSETUP="1"), 3), (dict(BADSHIM="1"), 2)):
            with self.subTest(kw):
                r, _ = self.job(**kw)
                self.assertEqual((r.returncode, self.calls()), (rc, ["stage"]), r.stdout)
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
        fs = ["logs/job-777.out", "logs/job-777.err", "stage.sha256", "out.sha256", "out/flats.json"]
        fs += [f"out/{a}{d}/{b}.json" for d in ("135", "139") for a, b in (("h", "rebuild"), ("genie", "mp3a_build"))]
        for f in [*fs, "out/h139/a.npz", "stage/x"]:
            (pw / f).parent.mkdir(parents=True, exist_ok=True)
            (pw / f).write_text(f"text of {f}\n")
        r = go("fetch", pw.name)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        for f in fs:
            self.assertIn(f"text of {f}\n", r.stdout)
        self.assertIn(" out/h139/a.npz\n", r.stdout)
        self.assertNotIn("text of out/h139/a.npz", r.stdout)
        self.assertNotIn("stage/x", r.stdout)
        for bad in (("fetch",), ("fetch", "../x"), ("submit", pw.name)):
            self.assertEqual(go(*bad).returncode, 2)


class Generated(unittest.TestCase):
    """Apart from Launcher, whose setUp skips on hosted CI: this check must run there."""

    def test_generated_files_match_and_the_job_writes_only_in_its_pw(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_gencmpH139.py"), "--check"], capture_output=True, text=True)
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
        self.d = Path(fts.mkdtemp("gencmpH139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("submit_remote.sh", "fetch_remote.sh"):
            shutil.copy(PKG / f, self.pkg)
        src = (PKG / "connect_gencmpH139.sh").read_text()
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
        (self.pkg / "connect_gencmpH139.sh").write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / "connect_gencmpH139.sh").read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / "connect_gencmpH139.sh"), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        pw = "gencmpH139-20261222T010203Z"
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
        for mode, f in (("submit", "submit_remote.sh"), ("fetch gencmpH139-20261222T010203Z", "fetch_remote.sh")):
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
