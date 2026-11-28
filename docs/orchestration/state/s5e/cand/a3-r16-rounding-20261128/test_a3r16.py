"""Tests for the A3R16 package: the remote reader on a fake tree (O_NOATIME injected by the harness only, since macOS has
none), the verifier, the analysis's controls and readings on a synthetic repo and run, and the wrapper's local gates.
Nothing here connects anywhere, and nothing reads the note.

run: python3 -I -B test_a3r16.py   (the repo root is found from this file's location)
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 6))
REMOTE = os.path.join(HERE, "a3r16_remote.py")
VERIFY = os.path.join(HERE, "a3r16_verify.py")
ANALYZE = os.path.join(HERE, "a3r16_analyze.py")
WRAPPER = os.path.join(HERE, "a3r16_fetch.sh")
PREFIX = "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/"
NAMES = (["data_R_upcast.npz", "data_R_jitteredge1.npz", "data_R_jitteredge2.npz"]
         + ["boot/boot_b%d.npz" % b for b in range(1, 101)])
INJECT = ("import os, sys; os.O_NOATIME = 0; sys.argv = ['a3r16_remote.py', sys.argv[1]]; "
          "p = %r; exec(compile(open(p).read(), p, 'exec'))" % REMOTE)
MODULES = ["s5e_analyze_candidate.py", "s5c_coverage.py", "s5c_assemble.py", "s5c_samplesize.py", "project_cov_nd.py",
           "adopt_unified_5d.py", "p4_lib.py", "uq_math.py", "z_assembly.py", "z_contract.py", "s1_assemble.py",
           "s5p_stage1_inspect.py"]
N_FINE = 65856


def sha(b):
    return hashlib.sha256(b).hexdigest()


def npz_bytes(x):
    buf = io.BytesIO()
    np.savez(buf, xsec_flat=x, shape=np.array([14, 16, 7, 7, 6]), meta=json.dumps({"synthetic": True}))
    return buf.getvalue()


def freeze_atimes(root):
    """Harness only: macOS has no O_NOATIME, so give every file an atime after its mtime. The reader's own atime check
    is unchanged and still runs."""
    for d, _, fs in os.walk(root):
        for n in fs:
            p = os.path.join(d, n)
            st = os.lstat(p)
            os.utime(p, ns=(st.st_mtime_ns + 3600 * 10**9, st.st_mtime_ns), follow_symlinks=False)


def write_tree(root, blobs):
    os.makedirs(os.path.join(root, "boot"))
    for n, b in blobs.items():
        with open(os.path.join(root, n), "wb") as f:
            f.write(b)
    freeze_atimes(root)


def run_remote(data_dir, out_tar, inject=True):
    cmd = ([sys.executable, "-I", "-B", "-c", INJECT, data_dir] if inject
           else [sys.executable, "-I", "-B", REMOTE, data_dir])
    with open(out_tar, "wb") as f:
        r = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE)
    return r.returncode, r.stderr.decode()


class Fixture:
    """One synthetic run (103 npz) and one synthetic repo (the pinned modules copied, synthetic A3 JSON/CSV and data
    product consistent with the run), built once."""

    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="a3r16-test-")
        rng = np.random.default_rng(20261128)
        up = rng.uniform(0.5, 1.5, N_FINE) * 1e-42
        x = {"data_R_upcast.npz": up,
             "data_R_jitteredge1.npz": up * (1 + 1e-7 * rng.standard_normal(N_FINE)),
             "data_R_jitteredge2.npz": up * (1 + 1e-7 * rng.standard_normal(N_FINE))}
        for b in range(1, 101):
            x["boot/boot_b%d.npz" % b] = up * (1 + 0.01 * rng.standard_normal(N_FINE))
        self.x = x
        self.blobs = {n: npz_bytes(v) for n, v in x.items()}
        self.src = os.path.join(self.root, "src")
        write_tree(self.src, self.blobs)
        # the synthetic repo
        self.repo = os.path.join(self.root, "repo")
        nd = os.path.join(self.repo, "nd-unfolding")
        os.makedirs(os.path.join(nd, "pv-ladder", "readouts"))
        for m in MODULES:
            shutil.copyfile(os.path.join(REPO, "nd-unfolding", m), os.path.join(nd, m))
        shutil.copyfile(os.path.join(REPO, "nd-unfolding/pv-ladder/readouts/h2_definition.json"),
                        os.path.join(nd, "pv-ladder/readouts/h2_definition.json"))
        os.makedirs(os.path.join(self.repo, "docs/orchestration/state/s5c"))
        shutil.copyfile(os.path.join(REPO, "docs/orchestration/state/s5c/contract.json"),
                        os.path.join(self.repo, "docs/orchestration/state/s5c/contract.json"))
        sys.path.insert(0, nd)
        import s5c_coverage
        import s1_assemble
        from pathlib import Path
        U, names = s5c_coverage.reported_functionals(json.load(open(os.path.join(REPO, "docs/orchestration/state/s5c/contract.json"))))
        M16 = s1_assemble.functional_matrix(s1_assemble.fine_map(Path(os.path.join(nd, "pv-ladder/readouts/h2_definition.json"))))
        sys.path.remove(nd)
        boots = np.array([U @ x["boot/boot_b%d.npz" % b] for b in range(1, 101)])
        dsig = boots.std(0, ddof=1)
        jmax = np.max(np.array([np.abs(U @ x["data_R_jitteredge%d.npz" % j] - U @ up) / dsig for j in (1, 2)]), axis=0)
        self.jmax, self.names, self.M16 = jmax, names, M16
        a3dir = os.path.join(self.repo, "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster")
        os.makedirs(a3dir)
        self.a3_json = {"inputs": {PREFIX + n: {"sha256": sha(b), "bytes": len(b)} for n, b in self.blobs.items()},
                        "receipt": {"A3": {"median": float(np.median(jmax)), "max": float(jmax.max()),
                                           "argmax": names[int(jmax.argmax())]}}}
        with open(os.path.join(a3dir, "a3_rounding_shifts.json"), "w") as f:
            json.dump(self.a3_json, f)
        self.csv_text = "index,name,shift_over_data_sigma\n" + "".join(
            "%d,%s,%r\n" % (i, n, float(v)) for i, (n, v) in enumerate(zip(names, jmax)))
        with open(os.path.join(a3dir, "a3_rounding_shifts.csv"), "w") as f:
            f.write(self.csv_text)
        f16 = M16 @ up
        self.f16 = f16
        self.sig_tot = 0.08 * f16
        pdir = os.path.join(self.repo, "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf/data-product")
        os.makedirs(pdir)
        self.product = {"cells": [{"cell": "R%02d" % c} for c in range(16)], "f": f16.tolist(),
                        "matrices": {"C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e": np.diag(self.sig_tot ** 2).tolist()}}
        with open(os.path.join(pdir, "fd_data_product_vf.json"), "w") as f:
            json.dump(self.product, f)
        self.pins_file = os.path.join(self.root, "pins.json")
        self.write_pins()

    def pins(self):
        sys.path.insert(0, os.path.dirname(ANALYZE))
        import a3r16_analyze as m
        sys.path.pop(0)
        return {rel: sha(open(os.path.join(self.repo, rel), "rb").read()) for rel in m.PINS}

    def write_pins(self, pins=None):
        with open(self.pins_file, "w") as f:
            json.dump(pins or self.pins(), f)

    def run_dir(self, name):
        """A verified-layout run: RUN/data/<name> copied from the source blobs."""
        run = os.path.join(self.root, name)
        os.makedirs(os.path.join(run, "data", "boot"))
        for n, b in self.blobs.items():
            with open(os.path.join(run, "data", n), "wb") as f:
                f.write(b)
        return run

    def analyze(self, run, out, repo=None):
        drv = ("import json, sys; sys.path.insert(0, %r); import a3r16_analyze as m; "
               "m.PINS = json.load(open(%r)); sys.exit(m.main(['a3r16_analyze.py'] + sys.argv[1:]))"
               % (os.path.dirname(ANALYZE), self.pins_file))
        r = subprocess.run([sys.executable, "-I", "-B", "-c", drv, run, repo or self.repo, out],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env={**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
        return r.returncode, r.stdout.decode()


FX = None


def setUpModule():
    global FX
    FX = Fixture()


def tearDownModule():
    shutil.rmtree(FX.root, ignore_errors=True)


class Remote(unittest.TestCase):
    def tree(self, name, mutate=None):
        d = os.path.join(FX.root, name)
        write_tree(d, FX.blobs)
        if mutate:
            mutate(d)
        return d

    def test_good_tree_streams_103_and_a_manifest(self):
        d = self.tree("r-good")
        tar = os.path.join(FX.root, "r-good.tar")
        rc, err = run_remote(d, tar)
        self.assertEqual(rc, 0, err)
        self.assertEqual(err.strip().splitlines()[-1], "FETCH-DONE 103 files")
        with tarfile.open(tar) as t:
            names = t.getnames()
        self.assertEqual(names[-1], "MANIFEST.tsv")
        self.assertEqual(sorted(names[:-1]), sorted(NAMES))

    def test_missing_file_refuses_without_manifest(self):
        d = self.tree("r-miss", lambda d: os.remove(os.path.join(d, "boot", "boot_b57.npz")))
        tar = os.path.join(FX.root, "r-miss.tar")
        rc, err = run_remote(d, tar)
        self.assertEqual(rc, 9)
        self.assertIn("FETCH-REFUSED", err)
        self.assertNotIn(b"MANIFEST.tsv", open(tar, "rb").read())

    def test_symlink_refuses(self):
        def m(d):
            p = os.path.join(d, "data_R_jitteredge2.npz")
            os.rename(p, p + ".real")
            os.symlink(p + ".real", p)
        rc, err = run_remote(self.tree("r-link", m), os.path.join(FX.root, "r-link.tar"))
        self.assertEqual(rc, 9)
        self.assertIn("symlink", err)

    def test_empty_file_refuses(self):
        def m(d):
            open(os.path.join(d, "data_R_upcast.npz"), "wb").close()
            freeze_atimes(d)
        rc, err = run_remote(self.tree("r-empty", m), os.path.join(FX.root, "r-empty.tar"))
        self.assertEqual(rc, 9)
        self.assertIn("empty", err)

    def test_no_noatime_refuses(self):
        if hasattr(os, "O_NOATIME"):
            self.skipTest("this platform has O_NOATIME")
        rc, err = run_remote(self.tree("r-noat"), os.path.join(FX.root, "r-noat.tar"), inject=False)
        self.assertEqual(rc, 9)
        self.assertIn("O_NOATIME", err)

    def test_atime_moved_during_the_read_refuses(self):
        """Harness only: wrap os.lstat so the second lstat of one file reports a later atime."""
        inject = ("import os, sys; os.O_NOATIME = 0; real = os.lstat; seen = {}\n"
                  "class St:\n"
                  "    def __init__(self, st): self._st = st\n"
                  "    def __getattr__(self, k): return getattr(self._st, k)\n"
                  "    st_atime_ns = property(lambda self: self._st.st_atime_ns + 1)\n"
                  "def lstat(p, *a, **k):\n"
                  "    st = real(p, *a, **k); seen[p] = seen.get(p, 0) + 1\n"
                  "    return St(st) if p.endswith('boot_b42.npz') and seen[p] == 2 else st\n"
                  "os.lstat = lstat; sys.argv = ['a3r16_remote.py', sys.argv[1]]\n"
                  "p = %r; exec(compile(open(p).read(), p, 'exec'))" % REMOTE)
        d = self.tree("r-atime")
        tar = os.path.join(FX.root, "r-atime.tar")
        with open(tar, "wb") as f:
            r = subprocess.run([sys.executable, "-I", "-B", "-c", inject, d], stdout=f, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode, 9)
        self.assertIn("atime moved", r.stderr.decode())
        self.assertNotIn(b"MANIFEST.tsv", open(tar, "rb").read())

    def test_wrong_argc_refuses(self):
        r = subprocess.run([sys.executable, "-I", "-B", "-c", INJECT.replace("sys.argv[1]]", "sys.argv[1], 'x']"),
                            FX.src], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode, 9)


class Verify(unittest.TestCase):
    def fetched(self, name, edit=None):
        out = os.path.join(FX.root, name)
        os.mkdir(out)
        rc, err = run_remote(FX.src, os.path.join(out, "fetch.tar"))
        self.assertEqual(rc, 0, err)
        freeze_atimes(FX.src)
        if edit:
            edit(out)
        pins = os.path.join(out, "pins.json")
        with open(pins, "w") as f:
            json.dump(FX.a3_json, f)
        return out, pins

    def verify(self, out, pins):
        r = subprocess.run([sys.executable, "-I", "-B", VERIFY, out, pins], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r.returncode, r.stdout.decode().strip().splitlines()[-1]

    def rewrite(self, out, fn):
        """Rebuild fetch.tar after fn(members) edits the {name: bytes} dict (insertion order kept)."""
        p = os.path.join(out, "fetch.tar")
        with tarfile.open(p) as t:
            mem = {m.name: t.extractfile(m).read() for m in t}
        fn(mem)
        with tarfile.open(p, "w") as t:
            for n, b in mem.items():
                ti = tarfile.TarInfo(n)
                ti.size = len(b)
                t.addfile(ti, io.BytesIO(b))

    def test_good_fetch_verifies_and_writes_data(self):
        out, pins = self.fetched("v-good")
        rc, last = self.verify(out, pins)
        self.assertEqual((rc, last), (0, "VERIFY OK 103"))
        sums = open(os.path.join(out, "SHA256SUMS")).read().splitlines()
        self.assertEqual(len(sums), 103)
        for ln in sums:
            h, p = ln.split("  ")
            self.assertEqual(sha(open(os.path.join(out, p), "rb").read()), h)
        self.assertTrue(os.path.exists(os.path.join(out, "MANIFEST.tsv")))

    def test_no_manifest_refuses(self):
        out, pins = self.fetched("v-noman", lambda o: self.rewrite(o, lambda m: m.pop("MANIFEST.tsv")))
        rc, last = self.verify(out, pins)
        self.assertEqual(rc, 9)
        self.assertIn("no MANIFEST", last)
        self.assertFalse(os.path.exists(os.path.join(out, "data")))

    def test_pin_mismatch_refuses(self):
        out, pins = self.fetched("v-pin")
        a = json.load(open(pins))
        a["inputs"][PREFIX + "boot/boot_b3.npz"]["sha256"] = "0" * 64
        json.dump(a, open(pins, "w"))
        rc, last = self.verify(out, pins)
        self.assertEqual(rc, 9)
        self.assertIn("2026-11-09 pin", last)

    def test_pins_with_an_extra_input_refuse(self):
        out, pins = self.fetched("v-pinextra")
        a = json.load(open(pins))
        a["inputs"][PREFIX + "data_R.npz"] = {"sha256": "0" * 64, "bytes": 1}
        json.dump(a, open(pins, "w"))
        rc, last = self.verify(out, pins)
        self.assertEqual(rc, 9)
        self.assertIn("104 inputs", last)

    def test_member_bytes_differ_from_manifest_refuses(self):
        def edit(m):
            x = bytearray(m["data_R_jitteredge1.npz"])
            x[len(x) // 2] ^= 0xFF
            m["data_R_jitteredge1.npz"] = bytes(x)
        out, pins = self.fetched("v-bytes", lambda o: self.rewrite(o, edit))
        rc, last = self.verify(out, pins)
        self.assertEqual(rc, 9)
        self.assertIn("remote manifest", last)

    def test_atime_moved_refuses(self):
        def edit(m):
            lines = m["MANIFEST.tsv"].decode().splitlines()
            p = lines[5].split("\t")
            p[4] = str(int(p[4]) + 1)
            lines[5] = "\t".join(p)
            m["MANIFEST.tsv"] = ("\n".join(lines) + "\n").encode()
        out, pins = self.fetched("v-atime", lambda o: self.rewrite(o, edit))
        rc, last = self.verify(out, pins)
        self.assertEqual(rc, 9)
        self.assertIn("atime moved", last)

    def test_extra_member_refuses(self):
        out, pins = self.fetched("v-extra", lambda o: self.rewrite(o, lambda m: m.update({"data_R.npz": b"x"})))
        rc, last = self.verify(out, pins)
        self.assertEqual(rc, 9)
        self.assertIn("unexpected tar member", last)

    def test_existing_data_dir_refuses(self):
        out, pins = self.fetched("v-exists", lambda o: os.mkdir(os.path.join(o, "data")))
        rc, last = self.verify(out, pins)
        self.assertEqual(rc, 9)


class Analyze(unittest.TestCase):
    def test_good_run_passes_and_readings_are_the_declared_ones(self):
        run = FX.run_dir("a-good")
        out = os.path.join(FX.root, "a-good.json")
        rc, text = FX.analyze(run, out)
        self.assertEqual(rc, 0, text)
        self.assertIn("A3R16 OK", text)
        rec = json.load(open(out))
        x = FX.x
        delta = np.array([FX.M16 @ x["data_R_jitteredge%d.npz" % j] - FX.f16 for j in (1, 2)])
        z = delta / FX.sig_tot
        np.testing.assert_allclose(rec["readings"]["delta_cm2"], delta, rtol=1e-12)
        np.testing.assert_allclose(rec["readings"]["z"], z, rtol=1e-12)
        zc = np.abs(z).max(axis=0)
        self.assertAlmostEqual(rec["readings"]["R2_z_over_sigma_tot"]["max"], float(zc.max()), places=15)
        self.assertEqual(rec["readings"]["R2_z_over_sigma_tot"]["argmax"], "R%02d" % int(zc.argmax()))
        np.testing.assert_allclose(rec["readings"]["pct_of_f"], 100 * delta / FX.f16, rtol=1e-12)
        sd = np.array([FX.M16 @ x["boot/boot_b%d.npz" % b] for b in range(1, 101)]).std(0, ddof=1)
        np.testing.assert_allclose(rec["readings"]["sigma_data"], sd, rtol=1e-12)
        self.assertTrue((delta < 0).any() and (delta > 0).any())
        self.assertEqual(rec["controls"]["C-A3"]["n"], 153)

    def refused(self, run, out, needle, repo=None):
        rc, text = FX.analyze(run, out, repo)
        self.assertEqual(rc, 9, text)
        self.assertIn(needle, text)
        self.assertFalse(os.path.exists(out))

    def test_c_a3_refuses_a_perturbed_committed_value(self):
        p = os.path.join(FX.repo, "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.csv")
        lines = FX.csv_text.splitlines(keepends=True)
        i, n, v = lines[100].rstrip("\n").split(",")
        lines[100] = "%s,%s,%r\n" % (i, n, float(v) * (1 + 1e-9))
        try:
            open(p, "w").write("".join(lines))
            FX.write_pins()
            self.refused(FX.run_dir("a-a3"), os.path.join(FX.root, "a-a3.json"), "C-A3")
        finally:
            open(p, "w").write(FX.csv_text)
            FX.write_pins()

    def test_c_central_refuses_a_perturbed_f(self):
        p = os.path.join(FX.repo, "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf/data-product/fd_data_product_vf.json")
        bad = json.loads(json.dumps(FX.product))
        bad["f"][7] *= 1 + 1e-9
        try:
            json.dump(bad, open(p, "w"))
            FX.write_pins()
            self.refused(FX.run_dir("a-cen"), os.path.join(FX.root, "a-cen.json"), "C-CENTRAL")
        finally:
            json.dump(FX.product, open(p, "w"))
            FX.write_pins()

    def test_c_input_refuses_an_extra_file(self):
        run = FX.run_dir("a-extra")
        open(os.path.join(run, "data", "data_R.npz"), "wb").write(b"x")
        self.refused(run, os.path.join(FX.root, "a-extra.json"), "C-INPUT")

    def test_c_input_refuses_a_changed_file(self):
        run = FX.run_dir("a-chg")
        p = os.path.join(run, "data", "boot", "boot_b9.npz")
        b = open(p, "rb").read()
        open(p, "wb").write(b[:-1] + bytes([b[-1] ^ 1]))
        self.refused(run, os.path.join(FX.root, "a-chg.json"), "C-INPUT")

    def test_c_pin_refuses_a_changed_operand(self):
        pins = FX.pins()
        pins["nd-unfolding/s1_assemble.py"] = "0" * 64
        FX.write_pins(pins)
        try:
            self.refused(FX.run_dir("a-pin"), os.path.join(FX.root, "a-pin.json"), "C-PIN")
        finally:
            FX.write_pins()

    def test_c_pin_refuses_an_unpinned_import(self):
        pins = FX.pins()
        del pins["nd-unfolding/uq_math.py"]
        FX.write_pins(pins)
        try:
            self.refused(FX.run_dir("a-unp"), os.path.join(FX.root, "a-unp.json"), "not pinned")
        finally:
            FX.write_pins()

    def test_producer_lines_off_their_pinned_text_refuse(self):
        p = os.path.join(FX.repo, "nd-unfolding", "s5e_analyze_candidate.py")
        orig = open(p).read()
        lines = orig.splitlines(keepends=True)
        lines[146] = lines[146].replace("ddof=1", "ddof=0")
        try:
            open(p, "w").write("".join(lines))
            FX.write_pins()
            self.refused(FX.run_dir("a-lines"), os.path.join(FX.root, "a-lines.json"), "pinned text")
        finally:
            open(p, "w").write(orig)
            FX.write_pins()

    def test_existing_output_refuses(self):
        out = os.path.join(FX.root, "a-exists.json")
        open(out, "w").write("{}")
        rc, text = FX.analyze(FX.run_dir("a-exists"), out)
        self.assertEqual(rc, 9)
        self.assertEqual(open(out).read(), "{}")


class ModuleLocation(unittest.TestCase):
    def test_a_key_module_loaded_from_elsewhere_refuses(self):
        import types
        from pathlib import Path
        sys.path.insert(0, HERE)
        import a3r16_analyze as a
        sys.path.pop(0)
        saved = {k: sys.modules.get(k) for k in ("s5e_analyze_candidate", "s5c_coverage", "s1_assemble", "s5p_stage1_inspect")}
        try:
            for k in saved:
                m = types.ModuleType(k)
                m.__file__ = os.path.join(FX.repo, "nd-unfolding", k + ".py")
                sys.modules[k] = m
            a.c_pin_modules(Path(FX.repo), FX.pins())          # all four in the repo: passes
            decoy = types.ModuleType("s1_assemble")
            decoy.__file__ = os.path.join(FX.root, "elsewhere", "s1_assemble.py")
            sys.modules["s1_assemble"] = decoy
            with self.assertRaises(a.Refused) as cm:
                a.c_pin_modules(Path(FX.repo), FX.pins())
            self.assertIn("s1_assemble is not loaded from", str(cm.exception))
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v


class Wrapper(unittest.TestCase):
    def test_bad_mode_and_argc(self):
        for args in (["x", "--go"], ["x", "--check-only", "y"]):
            r = subprocess.run(["bash", WRAPPER] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            self.assertEqual(r.returncode, 2, r.stdout)

    def test_tampered_remote_refuses_before_any_connect(self):
        d = tempfile.mkdtemp(dir=FX.root)
        for f in (WRAPPER, REMOTE, VERIFY):
            shutil.copyfile(f, os.path.join(d, os.path.basename(f)))
        with open(os.path.join(d, "a3r16_remote.py"), "a") as f:
            f.write("\n# tampered\n")
        r = subprocess.run(["bash", os.path.join(d, "a3r16_fetch.sh"), os.path.join(d, "out"), "--check-only"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("a3r16_remote.py is not", r.stdout.decode())
        self.assertFalse(os.path.exists(os.path.join(d, "out")))

    def test_wrapper_pins_are_the_helpers(self):
        text = open(WRAPPER).read()
        self.assertNotIn("@", text.split("REMOTE_SHA=")[1].split("\n")[0])
        rs = text.split("REMOTE_SHA=")[1].split("\n")[0]
        vs = text.split("VERIFY_SHA=")[1].split("\n")[0]
        self.assertEqual(rs, sha(open(REMOTE, "rb").read()))
        self.assertEqual(vs, sha(open(VERIFY, "rb").read()))

    def test_remote_list_equals_verifier_and_analysis_lists(self):
        ns = {}
        src = open(REMOTE).read()
        exec(compile(src.split("def fail")[0], REMOTE, "exec"), ns)
        sys.path.insert(0, HERE)
        import a3r16_verify as v
        import a3r16_analyze as a
        sys.path.pop(0)
        self.assertEqual(list(ns["NAMES"]), list(v.EXPECTED))
        self.assertEqual(list(ns["NAMES"]), list(a.NAMES))
        self.assertEqual(v.PREFIX, a.PREFIX)


if __name__ == "__main__":
    unittest.main(verbosity=2)
