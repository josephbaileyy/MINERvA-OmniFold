"""EAVAIL139 D3: eavail139_patch.py against the real producers on stub omnifiles (needs PyROOT).

The stub writes the same final states twice: as a 135 MeV loop (v1) and as a 139.57 MeV loop with the v2
marker. A v1 dump patched by the tool must then equal the same producer's dump of the v2 file. The E_avail
truth column may differ by at most one float32 ulp (D6), and the truth histograms by rtol 1e-12. Every other
array must be identical. The refusals are tested on the same files.
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ND))
sys.path.insert(1, str(ND.parent / "2d-unfolding"))
sys.path.insert(1, str(Path(__file__).resolve().parent))
import eavail_pion_mass as epm  # noqa: E402
import eavail139_patch as _ep  # noqa: E402

REAL_NOATIME_FLAGS = _ep.noatime_flags  # saved before any stub_noatime replaces it

def _have_root() -> bool:
    """Real PyROOT, probed in a fresh process: an in-process stand-in ROOT module (test_rdx installs one) must
    not make these tests skip silently. Every ROOT-side step below also runs in its own process."""
    r = subprocess.run([sys.executable, "-c", "import ROOT; ROOT.TFile; ROOT.TTree"], capture_output=True)
    return r.returncode == 0


HAVE_ROOT = _have_root()
STUB = Path(__file__).resolve().parent / "eavail139_stub.py"
TESTRUN = Path(__file__).resolve().parent / "eavail139_patch_testrun.py"


def make_pair(tmp, *extra):
    run(STUB, "make_pair", tmp, *extra)
    return {"v1": tmp / "omni_v1.root", "v2": tmp / "omni_v2.root", "mc": tmp / "mc.root"}


def legacy_dump(omnifile, out, mcfile):
    run(STUB, "legacy_dump", omnifile, out, mcfile)
OLD = epm.MARKER_REQUIRED_SINCE_EPOCH - 30 * 86400.0
ASSESSMENT = ND.parent / "docs/orchestration/ASSESSMENT-20261031-eavail-charged-pion-mass-switch-pricing.md"


def run(*args, ok=True):
    env = dict(os.environ, PYTHONPATH=f"{ND}:{ND.parent / '2d-unfolding'}")
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, env=env, cwd=str(ND))
    if ok and r.returncode != 0:
        raise AssertionError(f"{args[0]} rc={r.returncode}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    return r


WRAPPER = """
import os, sys
sys.path[:0] = [{nd!r}, {nd2!r}]
import eavail139_patch as ep
if getattr(os, "O_NOATIME", None) is None:
    ep.noatime_flags = lambda: os.O_RDONLY | os.O_NOFOLLOW
real, hit = ep.copy_noatime, {{"n": 0}}
def wrapped(src, dst, **kw):
    # Grok read 1 (8): change a weight file after the receipt check and before its copy, stable during the copy
    if not hit["n"] and str(src).endswith("_wt.npy"):
        hit["n"] = 1
        b = bytearray(open(src, "rb").read()); b[-1] ^= 1
        open(src, "r+b").write(bytes(b))
    return real(src, dst, **kw)
ep.copy_noatime = wrapped
sys.exit(ep.main(sys.argv[1:]))
"""


def _sha(p):
    import hashlib
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pinned_paths(argv):
    """The npz paths a tool invocation loads (read 4, R4-5: each needs a pin)."""
    a = [str(x) for x in argv]
    val = lambda k: [a[i + 1] for i, x in enumerate(a[:-1]) if x == k]   # noqa: E731
    mode = a[0]
    if mode == "npz":
        return val("--dump")
    if mode == "detector":
        return val("--npz-v2") + val("--npz-v1")
    if mode == "bank":
        return [str(Path(b) / "cv.npz") for b in val("--bankdir")]
    if mode == "size":
        return val("--v1") + val("--v2")
    if mode == "check":
        i = a.index("--target-mev")
        return [x for x in a[i + 2:] if not x.startswith("--")]
    return []


def with_pins(argv, where):
    """``argv`` plus a --pins file (in ``where``) pinning every existing npz it loads at its current sha256."""
    a = [str(x) for x in argv]
    if a[0] not in ("npz", "detector", "bank", "size", "check") or "--pins" in a:
        return a
    pins = {os.path.normpath(os.path.abspath(q)): _sha(q) for q in pinned_paths(a) if q != "@OUT" and Path(q).is_file()}
    pins = pins or {"/nonexistent-eavail139-pin": "0" * 64}
    f = Path(tempfile.mkstemp(prefix="pins-", suffix=".json", dir=str(where))[1])
    f.write_text(json.dumps(pins))
    return a + ["--pins", str(f)]


def pin(*paths):
    """In-process: pin each npz at its current sha256 (read 4, R4-5)."""
    import eavail139_patch as ep
    for q in paths:
        ep.PINS[ep._pin_key(q)] = _sha(q)


def ulps(a, b):
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    return np.abs(a.view(np.int32).astype(np.int64) - b.view(np.int32).astype(np.int64))


def eq(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return a.dtype == b.dtype and np.array_equal(a, b, equal_nan=a.dtype.kind == "f")


def npz(p):
    return dict(np.load(p, allow_pickle=True))


@unittest.skipUnless(HAVE_ROOT, "needs PyROOT (the root_6_28 env or a local PyROOT venv)")
class TestPatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import eavail139_stub as stub              # pure Python here; its ROOT work runs through STUB
        cls.stub = stub
        cls.tmp = Path(tempfile.mkdtemp(prefix="eavail139-"))
        # cov2d's list stand-in: a protected area of its own, so no test output is at, under, above or beside it
        (cls.tmp / "protected_area").mkdir()
        cls.held = cls.tmp / "protected_area" / "held.npz"
        cls.held.write_bytes(b"a protected file stand-in")
        cls.pl = cls.tmp / "protected.txt"
        cls.pl.write_text(f"# test stand-in for cov2d_protected_paths\n{cls.held}\n{cls.tmp / 'protected_area' / 'bank_dir'}\n")
        cls.free = shutil.disk_usage(cls.tmp).free // 2
        cls.p = make_pair(cls.tmp)
        os.utime(cls.p["v1"], (OLD, OLD))             # an unmarked v1 loop predates the marker
        cls.d1, cls.d2 = cls.tmp / "d1.npz", cls.tmp / "d2.npz"
        run(ND / "nn_dump_inputs.py", "--omnifile", cls.p["v1"], "--mcfile", cls.p["mc"], "--axes", "eavail,q3,W",
            "--out", cls.d1)
        run(ND / "nn_dump_inputs.py", "--omnifile", cls.p["v2"], "--mcfile", cls.p["mc"], "--axes", "eavail,q3,W",
            "--eavail-pion-mass-mev", "139.57", "--out", cls.d2)
        cls.p1 = cls.tmp / "p1.npz"
        run(TESTRUN, *with_pins(["npz", "--dump", cls.d1, "--omnifile", cls.p["v1"], "--rows", "current",
                                 "--out", cls.p1, "--protected-list", cls.pl], cls.tmp))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def patch(self, *args):
        """The tool, with the test's protected list and (detector, bank) a free-space requirement unless given."""
        args = [str(x) for x in args]
        if args[0] in ("npz", "detector", "bank", "copy") and "--protected-list" not in args:
            args += ["--protected-list", str(self.pl)]
        if args[0] in ("detector", "bank") and "--require-free-bytes" not in args:
            args += ["--require-free-bytes", str(self.free)]
        return run(TESTRUN, *with_pins(args, self.tmp), ok=False)

    def assertRefused(self, r, pattern):
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertRegex(r.stderr, r"\[REFUSED\] .*" + pattern)

    def assert_v2_equal(self, got, want, ea_col=2, hist="denom_nd"):
        for k in want:
            if k in ("MCgen", hist):
                continue
            self.assertIn(k, got)
            self.assertTrue(eq(got[k], want[k]), k)
        g, w = np.asarray(got["MCgen"]), np.asarray(want["MCgen"])
        self.assertEqual(g.shape, w.shape)
        other = [c for c in range(g.shape[1]) if c != ea_col]
        self.assertTrue(eq(g[:, other], w[:, other]))
        self.assertLessEqual(int(ulps(g[:, ea_col], w[:, ea_col]).max()), 1)
        self.assertTrue(np.allclose(got[hist], want[hist], rtol=1e-12, atol=0.0))

    # ------------------------------------------------------------------ defaults (D4: v1 bytes unchanged)
    def test_default_dump_records_no_key_and_never_reads_npip(self):
        tmp = self.tmp / "nonpip"
        tmp.mkdir()
        p = make_pair(tmp, "--no-npip")
        out = tmp / "d.npz"
        run(ND / "nn_dump_inputs.py", "--omnifile", p["v1"], "--mcfile", p["mc"], "--axes", "eavail,q3,W", "--out", out)
        self.assertNotIn(epm.DUMP_KEY, npz(out))
        r = run(ND / "nn_dump_inputs.py", "--omnifile", p["v1"], "--mcfile", p["mc"], "--axes", "eavail,q3,W",
                "--eavail-pion-mass-mev", "139.57", "--out", tmp / "e.npz", ok=False)
        self.assertNotEqual(r.returncode, 0)          # v2 on an unmarked file written now: refused

    def test_v2_dump_of_a_135_loop_shifts_in_the_collector(self):
        out = self.tmp / "d1v2.npz"
        run(ND / "nn_dump_inputs.py", "--omnifile", self.p["v1"], "--mcfile", self.p["mc"], "--axes", "eavail,q3,W",
            "--eavail-pion-mass-mev", "139.57", "--out", out)
        z = npz(out)
        self.assertEqual(epm.dump_mass(z), 139.57)
        self.assert_v2_equal(z, npz(self.d2))

    def test_v1_request_on_a_v2_loop_refused(self):
        r = run(ND / "nn_dump_inputs.py", "--omnifile", self.p["v2"], "--mcfile", self.p["mc"], "--axes",
                "eavail,q3,W", "--out", self.tmp / "x.npz", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("refusing to move truth E_avail from 139.57", r.stderr)

    # ------------------------------------------------------------------- unfold_nd main (D4, in-job readers)
    def _unfold(self, omni, out, *extra, ok=True):
        return run(ND / "unfold_nd_omnifold_unbinned.py", "--omnifile", omni, "--mcfile", self.p["mc"], "--axes",
                   "eavail,q3,W", "--iters", "1", "--use-weights", *extra, "--out", out, ok=ok)

    def _read(self, out):
        code = ("import ROOT, json, sys; f = ROOT.TFile.Open(sys.argv[1]); h = f.Get('hCompletenessND_flat'); "
                "k = f.Get('eavail_pion_mass_mev'); "
                "print(json.dumps({'c': [h.GetBinContent(i) for i in range(1, h.GetNbinsX() + 1)], "
                "'key': k.GetTitle() if k else None}))")
        import json
        return json.loads(run("-c", code, out).stdout.strip().splitlines()[-1])

    def test_unfold_nd_v2_target_on_a_135_loop_equals_the_native_v2_loop(self):
        a, b, c = self.tmp / "u1.root", self.tmp / "u2.root", self.tmp / "u0.root"
        self._unfold(self.p["v1"], a, "--eavail-pion-mass-mev", "139.57")
        self._unfold(self.p["v2"], b, "--eavail-pion-mass-mev", "139.57")
        self._unfold(self.p["v1"], c)
        ra, rb, rc = self._read(a), self._read(b), self._read(c)
        self.assertEqual((ra["key"], rb["key"], rc["key"]), ("139.57", "139.57", None))
        self.assertTrue(np.allclose(ra["c"], rb["c"], rtol=1e-12, atol=0.0))
        self.assertFalse(np.array_equal(ra["c"], rc["c"]))
        r = self._unfold(self.p["v2"], self.tmp / "u3.root", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("refusing to move truth E_avail from 139.57", r.stderr + r.stdout)

    # ------------------------------------------------------------------------------- npz, current rows
    def test_patch_current_equals_the_native_v2_dump(self):
        got = npz(self.p1)
        self.assertEqual(epm.dump_mass(got), 139.57)
        self.assertFalse(np.array_equal(np.asarray(got["MCgen"])[:, 2], np.asarray(npz(self.d1)["MCgen"])[:, 2]))
        self.assertEqual(str(got["eavail139_source_sha256"]),
                         __import__("hashlib").sha256(self.d1.read_bytes()).hexdigest())
        want = npz(self.d2)
        self.assert_v2_equal({k: v for k, v in got.items() if k != "eavail139_source_sha256"}, want)
        self.assertTrue((self.tmp / "p1.npz.eavail139.json").is_file())

    # -------------------------------------------------------------------------------- npz, legacy rows
    def test_patch_legacy_equals_the_native_v2_legacy_dump(self):
        l1, l2 = self.tmp / "l1.npz", self.tmp / "l2.npz"
        shutil.copy(self.d1, l1); shutil.copy(self.d2, l2)
        legacy_dump(self.p["v1"], l1, self.p["mc"])
        legacy_dump(self.p["v2"], l2, self.p["mc"])
        z1 = npz(l1)
        self.assertGreater(int(np.any(np.asarray(z1["MCgen"]) < -9000, axis=1).sum()), 0)   # KI 76 rows exist
        self.assertGreater(np.asarray(z1["MCgen"]).shape[0], np.asarray(npz(self.d1)["MCgen"]).shape[0])
        out = self.tmp / "pl.npz"
        r = self.patch("npz", "--dump", l1, "--omnifile", self.p["v1"], "--rows", "legacy", "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = npz(out)
        got.pop("eavail139_source_sha256"); got.pop(epm.DUMP_KEY)
        want = npz(l2); want.pop(epm.DUMP_KEY)
        self.assert_v2_equal(got, want)
        sent = np.any(np.asarray(z1["MCgen"]) < -9000, axis=1)
        self.assertFalse(np.array_equal(np.asarray(got["MCgen"])[sent, 2], np.asarray(z1["MCgen"])[sent, 2]))

    def test_wrong_row_reader_fails_C_NULL(self):
        l1 = self.tmp / "l1b.npz"
        shutil.copy(self.d1, l1)
        legacy_dump(self.p["v1"], l1, self.p["mc"])
        self.assertRefused(self.patch("npz", "--dump", l1, "--omnifile", self.p["v1"], "--rows", "current",
                                      "--out", self.tmp / "w1.npz"), "C-NULL MCgen")
        self.assertRefused(self.patch("npz", "--dump", self.d1, "--omnifile", self.p["v1"], "--rows", "legacy",
                                      "--out", self.tmp / "w2.npz"), "C-NULL MCgen")
        self.assertFalse((self.tmp / "w1.npz").exists() or (self.tmp / "w2.npz").exists())

    def test_tampered_dump_fails_C_NULL(self):
        for key, col in (("MCgen", 3), ("denom_nd", None), ("w_truth", None)):
            z = npz(self.d1)
            a = np.array(z[key])
            if col is None:
                a.flat[np.flatnonzero(a)[0] if np.any(a) else 0] += 1e-9 if a.dtype.kind == "f" else 1
            else:
                a[0, col] = np.nextafter(a[0, col], np.float32(1e9))
            z[key] = a
            t = self.tmp / f"tamper_{key}.npz"
            np.savez_compressed(t, **z)
            self.assertRefused(self.patch("npz", "--dump", t, "--omnifile", self.p["v1"], "--rows", "current",
                                          "--out", self.tmp / f"tout_{key}.npz"), f"C-NULL {key}")

    # ------------------------------------------------------------------------------------- refusals
    def test_refuses_a_marked_139_source(self):
        """A v1 dump with a 139.57-marked source: open_source must refuse it before any read (mutation run 1's
        survivor P_ACCEPTS_V2_LOOP: with the v2 dump the dump-mass refusal came first and masked this one)."""
        self.assertRefused(self.patch("npz", "--dump", self.d1, "--omnifile", self.p["v2"], "--rows", "current",
                                      "--out", self.tmp / "r1.npz"), "was built with 139.57 MeV")
        self.assertRefused(self.patch("npz", "--dump", self.d2, "--omnifile", self.p["v2"], "--rows", "current",
                                      "--out", self.tmp / "r1b.npz"), "")
        self.assertFalse((self.tmp / "r1.npz").exists() or (self.tmp / "r1b.npz").exists())

    def test_refuses_an_unmarked_source_written_after_the_cutoff(self):
        tmp = self.tmp / "new"
        tmp.mkdir()
        c = tmp / "omni_v1.root"
        shutil.copy(self.p["v1"], c)                  # a fresh copy: mtime now
        self.assertRefused(self.patch("npz", "--dump", self.d1, "--omnifile", c, "--rows", "current",
                                      "--out", tmp / "r.npz"), "no eavail_mass_pion_MeV marker")

    def test_refuses_an_already_patched_dump_and_an_existing_output(self):
        self.assertRefused(self.patch("npz", "--dump", self.p1, "--omnifile", self.p["v1"], "--rows", "current",
                                      "--out", self.tmp / "r2.npz"), "already at 139.57")
        self.assertRefused(self.patch("npz", "--dump", self.d1, "--omnifile", self.p["v1"], "--rows", "current",
                                      "--out", self.p1), "refusing to overwrite")

    def test_refuses_a_sentinel_row_with_charged_pions(self):
        tmp = self.tmp / "sent"
        tmp.mkdir()
        npi = [self.stub.npip(fs) for fs in self.stub.final_states(320, np.random.default_rng(7))]
        e = next(i for i, n in enumerate(npi) if n > 0 and i not in (3, 7, 11, 13) and i % 17 and (i - 5) % 23)
        shutil.rmtree(tmp); tmp.mkdir()
        p = make_pair(tmp, "--sentinel", str(e))
        os.utime(p["v1"], (OLD, OLD))
        d, l1 = tmp / "d.npz", tmp / "l.npz"
        run(ND / "nn_dump_inputs.py", "--omnifile", p["v1"], "--mcfile", p["mc"], "--axes", "eavail,q3,W", "--out", d)
        shutil.copy(d, l1)
        legacy_dump(p["v1"], l1, p["mc"])
        self.assertRefused(self.patch("npz", "--dump", l1, "--omnifile", p["v1"], "--rows", "legacy",
                                      "--out", tmp / "o.npz"), "sentinel E_avail rows carry charged pions")

    # --------------------------------------------------------------------------------------- detector
    def test_detector_patch_equals_the_native_v2_detector_dump(self):
        uni = ",".join(f"{b}:{i}" for b, i in self.stub.UNIVERSES)
        for tag, d in (("v1", self.d1), ("v2", self.d2)):
            run(ND / "s5c_dump_bkg.py", "--omnifile", self.p[tag], "--npz", d, "--out", self.tmp / f"bkg_{tag}.npz")
            run(ND / "s5p_input_dumps.py", "detector", "--omnifile", self.p[tag], "--npz", d, "--bkg",
                self.tmp / f"bkg_{tag}.npz", "--universes", uni, "--out", self.tmp / f"det_{tag}")
        out = self.tmp / "det_p"
        r = self.patch("detector", "--detector-dir", self.tmp / "det_v1", "--omnifile", self.p["v1"],
                       "--npz-v1", self.d1, "--npz-v2", self.p1, "--out-dir", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        for b, i in self.stub.UNIVERSES:
            tag = f"{b}_{i}"
            got, want = np.load(out / f"{tag}_denom_nd.npy"), np.load(self.tmp / "det_v2" / f"{tag}_denom_nd.npy")
            self.assertTrue(np.allclose(got, want, rtol=1e-12, atol=0.0))
            self.assertFalse(np.array_equal(got, np.load(self.tmp / "det_v1" / f"{tag}_denom_nd.npy")))
            for k in ("wt", "wr", "bkgw"):
                # a copy, never a hard link (cov2d's terms (b)2): equal bytes, another inode
                self.assertNotEqual(os.stat(out / f"{tag}_{k}.npy").st_ino,
                                    os.stat(self.tmp / "det_v1" / f"{tag}_{k}.npy").st_ino)
                self.assertEqual((out / f"{tag}_{k}.npy").read_bytes(), (self.tmp / "det_v1" / f"{tag}_{k}.npy").read_bytes())
                self.assertTrue(np.array_equal(np.load(out / f"{tag}_{k}.npy"),
                                               np.load(self.tmp / "det_v2" / f"{tag}_{k}.npy")))
        import json
        rec = json.loads((out / "detector-dump.json").read_text())
        self.assertEqual(rec["npz_sha256"], __import__("hashlib").sha256(self.p1.read_bytes()).hexdigest())
        bad = self.patch("detector", "--detector-dir", self.tmp / "det_v1", "--omnifile", self.p["v1"],
                         "--npz-v1", self.d1, "--npz-v2", self.d2, "--out-dir", self.tmp / "det_bad")
        self.assertRefused(bad, "")

    def test_detector_C_NULL_refuses_another_omnifile(self):
        """With the receipt's checks passed (--omnifile-moved), the denominators recomputed from a different
        omnifile must fail C-NULL before anything is written."""
        uni = ",".join(f"{b}:{i}" for b, i in self.stub.UNIVERSES)
        run(ND / "s5c_dump_bkg.py", "--omnifile", self.p["v1"], "--npz", self.d1, "--out", self.tmp / "bkg_c.npz")
        run(ND / "s5p_input_dumps.py", "detector", "--omnifile", self.p["v1"], "--npz", self.d1, "--bkg",
            self.tmp / "bkg_c.npz", "--universes", uni, "--out", self.tmp / "det_c")
        other = self.tmp / "other"
        other.mkdir(exist_ok=True)
        run(STUB, "make_pair", other, "--seed", "11")
        os.utime(other / "omni_v1.root", (OLD, OLD))
        r = self.patch("detector", "--detector-dir", self.tmp / "det_c", "--omnifile", other / "omni_v1.root",
                       "--omnifile-moved", "--npz-v1", self.d1, "--npz-v2", self.p1, "--out-dir", self.tmp / "det_o")
        self.assertRefused(r, "C-NULL")
        self.assertFalse((self.tmp / "det_o").exists())

    # ------------------------------------------------------------------------------------------- bank
    def test_bank_patch_equals_the_native_v2_bank(self):
        vl = self.tmp / "vlist.txt"
        vl.write_text("".join(f"{b}:{i}\n" for b, i in self.stub.UNIVERSES))
        for tag in ("v1", "v2"):
            run(ND / "sweep_bank_5d.py", "--dump", "--omnifile", self.p[tag], "--mcfile", self.p["mc"],
                "--bankdir", self.tmp / f"bank_{tag}", "--vlist", vl)
        out = self.tmp / "bank_p"
        r = self.patch("bank", "--bankdir", self.tmp / "bank_v1", "--omnifile", self.p["v1"], "--out-dir", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        got, want = npz(out / "cv.npz"), npz(self.tmp / "bank_v2" / "cv.npz")
        self.assertEqual(epm.dump_mass(got), 139.57)
        for k in want:
            if k in ("MCgen", "td_ea"):
                continue
            self.assertTrue(eq(got[k], want[k]), k)
        self.assertTrue(eq(got["MCgen"][:, [0, 1, 3, 4]], want["MCgen"][:, [0, 1, 3, 4]]))
        self.assertLessEqual(int(ulps(got["MCgen"][:, 2], want["MCgen"][:, 2]).max()), 1)
        self.assertLessEqual(int(ulps(got["td_ea"], want["td_ea"]).max()), 1)
        self.assertEqual(got["td_ea"].dtype, want["td_ea"].dtype)
        for f in (self.tmp / "bank_v1").iterdir():
            if f.name != "cv.npz":
                self.assertNotEqual(os.stat(out / f.name).st_ino, f.stat().st_ino)   # a copy, not a link
                self.assertEqual((out / f.name).read_bytes(), f.read_bytes())
        rec = json.loads((out / "cv.npz.eavail139.json").read_text())
        listing = [x for x in rec["reads"] if x["opener"] == "O_NOATIME directory fd (listing)"]
        self.assertEqual([x["path"] for x in listing], [str(self.tmp / "bank_v1")])     # read 3, R3-L
        copied = sum(f.stat().st_size for f in (self.tmp / "bank_v1").iterdir() if f.name != "cv.npz")
        self.assertEqual(rec["copied_bytes"], copied)                                     # R3-N
        self.assertGreater(rec["free_bytes_needed"], copied)
        self.assertRefused(self.patch("bank", "--bankdir", out, "--omnifile", self.p["v1"],
                                      "--out-dir", self.tmp / "bank_pp"), "already at 139.57")
        for key in ("td_q3", "td_ea", "MCreco"):             # C-NULL is the bank's only check: no receipt sha
            bad = self.tmp / f"bank_bad_{key}"
            shutil.copytree(self.tmp / "bank_v1", bad)
            z = npz(bad / "cv.npz")
            a = np.array(z[key])
            a.flat[1] = np.nextafter(a.flat[1], np.float32(1e9)) if a.dtype.kind == "f" else a.flat[1]
            z[key] = a
            np.savez(bad / "cv.npz", **z)
            self.assertRefused(self.patch("bank", "--bankdir", bad, "--omnifile", self.p["v1"],
                                          "--out-dir", self.tmp / f"bank_badout_{key}"), f"C-NULL cv {key}")

    def test_an_io_error_leaves_nothing_at_the_output_path(self):
        """Grok read 1, NIT 4: a copy that fails (here, no space left) after C-NULL must refuse with rc 3
        and leave the output path absent; the partial build stays under its *.eavail139-partial name."""
        vl = self.tmp / "vlist_io.txt"
        vl.write_text("".join(f"{b}:{i}\n" for b, i in self.stub.UNIVERSES))
        run(ND / "sweep_bank_5d.py", "--dump", "--omnifile", self.p["v1"], "--mcfile", self.p["mc"],
            "--bankdir", self.tmp / "bank_io", "--vlist", vl)
        out = self.tmp / "bank_io_out"
        code = ("import os, sys; sys.path[:0] = [sys.argv[1]]; import eavail139_patch as ep\n"
                "if getattr(os, 'O_NOATIME', None) is None: ep.noatime_flags = lambda: os.O_RDONLY | os.O_NOFOLLOW\n"
                "def boom(*a, **k): raise OSError(28, 'No space left on device')\n"
                "ep.copy_noatime = boom\n"
                "sys.exit(ep.main(['bank', '--bankdir', sys.argv[2], '--omnifile', sys.argv[3], '--out-dir', sys.argv[4],"
                " '--protected-list', sys.argv[5], '--require-free-bytes', sys.argv[6], '--pins', sys.argv[7]]))")
        pins = with_pins(["bank", "--bankdir", self.tmp / "bank_io"], self.tmp)[-1]
        r = run("-c", code, ND, self.tmp / "bank_io", self.p["v1"], out, self.pl, self.free, pins, ok=False)
        self.assertRefused(r, "I/O error")
        self.assertFalse(out.exists())
        self.assertTrue((self.tmp / "bank_io_out.eavail139-partial").is_dir())
        r2 = self.patch("bank", "--bankdir", self.tmp / "bank_io", "--omnifile", self.p["v1"], "--out-dir", out)
        self.assertRefused(r2, "refusing to overwrite")     # a leftover partial is looked at, not overwritten

    # ------------------------------------------------------------- Part 2: fallback, copy, free space, reads
    def test_the_first_source_that_passes_C_NULL_is_used(self):
        """MEFHC first, the dump's recorded producer after it (the director, 12-01): only a C-NULL refusal moves on."""
        other = self.tmp / "fb_other"
        other.mkdir(exist_ok=True)
        run(STUB, "make_pair", other, "--seed", "13")
        os.utime(other / "omni_v1.root", (OLD, OLD))
        out = self.tmp / "fb.npz"
        r = self.patch("npz", "--dump", self.d1, "--omnifile", other / "omni_v1.root", self.p["v1"], "--rows",
                       "current", "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = json.loads((self.tmp / "fb.npz.eavail139.json").read_text())
        self.assertEqual(rec["omnifile"], str(self.p["v1"]))
        self.assertEqual([("refused" in x, "c_null" in x) for x in rec["attempts"]], [(True, False), (False, True)])
        self.assertTrue(rec["attempts"][0]["refused"].startswith("C-NULL"))
        self.assertTrue(np.array_equal(npz(out)["MCgen"], npz(self.p1)["MCgen"]))
        # both ROOT reads are bracketed and recorded; the npip column is recorded as read (ruling (b), 12-01)
        roots = [x for x in rec["reads"] if x["opener"].startswith("ROOT")]
        self.assertEqual([x["path"] for x in roots], [str(other / "omni_v1.root"), str(self.p["v1"])])
        self.assertTrue(all("after" in x and x["after"]["ino"] == x["before"]["ino"] for x in roots))
        n_sig = int(npz(out)["MCgen"].shape[0])
        self.assertEqual(rec["npip_as_read"]["signal"]["n"], n_sig)
        self.assertEqual(len(rec["npip_as_read"]["truth_denom"]["sha256"]), 64)

    def test_p_rev2_npz_current_stdout_is_one_json_object(self):
        """P rev 2 (job 62727334's b5 and mp1 STOPs): the --rows current path reaches collect_signal_nd, whose
        "[INFO] signal: kept=..." line went to stdout ahead of the JSON. With the real collector on the stub loop,
        stdout must be exactly one JSON object and the [INFO] line must be on stderr."""
        out = self.tmp / "rev2-one-json.npz"
        r = self.patch("npz", "--dump", self.d1, "--omnifile", self.p["v1"], "--rows", "current", "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[INFO] signal: kept=", r.stderr)
        self.assertNotIn("[INFO]", r.stdout)
        self.assertEqual(len(r.stdout.splitlines()), 1, r.stdout)
        body = json.loads(r.stdout)
        self.assertEqual(body["out"], str(out))
        self.assertIsInstance(body["atime_changed"], list)

    def test_a_non_C_NULL_refusal_does_not_fall_through(self):
        r = self.patch("npz", "--dump", self.d1, "--omnifile", self.p["v2"], self.p["v1"], "--rows", "current",
                       "--out", self.tmp / "fb2.npz")
        self.assertRefused(r, "was built with 139.57 MeV")
        self.assertFalse((self.tmp / "fb2.npz").exists())

    def test_copy_mode_checks_the_recorded_sha(self):
        src = self.tmp / "protected.npz"
        np.savez(src, a=np.arange(3))
        want = __import__("hashlib").sha256(src.read_bytes()).hexdigest()
        dst = self.tmp / "copies" / "protected.npz"
        r = self.patch("copy", "--src", src, "--dst", dst, "--sha256", want)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(dst.read_bytes(), src.read_bytes())
        self.assertNotEqual(os.stat(dst).st_ino, os.stat(src).st_ino)
        rec = json.loads((self.tmp / "copies" / "protected.npz.eavail139.json").read_text())
        self.assertEqual(rec["sha256"], want)
        # the protected list itself is read through the guard first (read 2, R2-B), then the source
        self.assertEqual([x["path"] for x in rec["reads"]], [str(self.pl), str(src)])
        self.assertEqual(rec["protected_list"]["sha256"], __import__("hashlib").sha256(self.pl.read_bytes()).hexdigest())
        self.assertEqual(set(rec["reads"][1]["before"]), {"atime_ns", "mtime_ns", "ctime_ns", "size", "ino", "dev"})
        bad = self.tmp / "copies" / "bad.npz"
        self.assertRefused(self.patch("copy", "--src", src, "--dst", bad, "--sha256", "0" * 64), "not the recorded")
        self.assertFalse(bad.exists() or (self.tmp / "copies" / "bad.npz.eavail139-partial").exists())

    def test_the_free_space_gate_refuses_before_any_copy(self):
        vl = self.tmp / "vlist_fs.txt"
        vl.write_text("".join(f"{b}:{i}\n" for b, i in self.stub.UNIVERSES))
        run(ND / "sweep_bank_5d.py", "--dump", "--omnifile", self.p["v1"], "--mcfile", self.p["mc"],
            "--bankdir", self.tmp / "bank_fs", "--vlist", vl)
        out = self.tmp / "bank_fs_out"
        r = self.patch("bank", "--bankdir", self.tmp / "bank_fs", "--omnifile", self.p["v1"], "--out-dir", out,
                       "--require-free-bytes", str(1 << 62))
        self.assertRefused(r, "required before copying")
        self.assertFalse(out.exists() or (self.tmp / "bank_fs_out.eavail139-partial").exists())

    def test_the_detector_free_space_gate_refuses_before_any_copy(self):
        uni = ",".join(f"{b}:{i}" for b, i in self.stub.UNIVERSES)
        run(ND / "s5c_dump_bkg.py", "--omnifile", self.p["v1"], "--npz", self.d1, "--out", self.tmp / "bkg_fs.npz")
        run(ND / "s5p_input_dumps.py", "detector", "--omnifile", self.p["v1"], "--npz", self.d1, "--bkg",
            self.tmp / "bkg_fs.npz", "--universes", uni, "--out", self.tmp / "det_fs")
        out = self.tmp / "det_fs_out"
        r = self.patch("detector", "--detector-dir", self.tmp / "det_fs", "--omnifile", self.p["v1"],
                       "--npz-v1", self.d1, "--npz-v2", self.p1, "--out-dir", out, "--require-free-bytes", str(1 << 62))
        self.assertRefused(r, "required before copying")
        self.assertFalse(out.exists() or (self.tmp / "det_fs_out.eavail139-partial").exists())

    def test_copy_mode_refuses_a_malformed_sha(self):
        src = self.tmp / "protected_hex.npz"
        np.savez(src, a=np.arange(4))
        want = __import__("hashlib").sha256(src.read_bytes()).hexdigest()
        dst = self.tmp / "copies_hex" / "p.npz"
        self.assertRefused(self.patch("copy", "--src", src, "--dst", dst, "--sha256", want.upper()),
                           "is not 64 lowercase hex")
        self.assertFalse(dst.exists())

    # ---------------------------------------------------------------------------------- C-SIZE, check
    # ------------------------------------------------------------------ read 1's fixes (codex-school, Grok)
    def det_dir(self, name):
        """A fresh v1 detector dump of its own (never shared: some tests change it)."""
        uni = ",".join(f"{b}:{i}" for b, i in self.stub.UNIVERSES)
        run(ND / "s5c_dump_bkg.py", "--omnifile", self.p["v1"], "--npz", self.d1, "--out", self.tmp / f"bkg_{name}.npz")
        run(ND / "s5p_input_dumps.py", "detector", "--omnifile", self.p["v1"], "--npz", self.d1, "--bkg",
            self.tmp / f"bkg_{name}.npz", "--universes", uni, "--out", self.tmp / name)
        return self.tmp / name

    def detector(self, src, out, *extra):
        return self.patch("detector", "--detector-dir", src, "--omnifile", self.p["v1"], "--npz-v1", self.d1,
                          "--npz-v2", self.p1, "--out-dir", out, *extra)

    def test_a_weight_file_changed_before_its_copy_refuses(self):
        src = self.det_dir("det_wt")
        w = self.tmp / "wrap_det.py"
        w.write_text(WRAPPER.format(nd=str(ND), nd2=str(ND.parent / "2d-unfolding")))
        out = self.tmp / "det_wt_out"
        r = run(w, *with_pins(["detector", "--detector-dir", src, "--omnifile", self.p["v1"], "--npz-v1", self.d1,
                               "--npz-v2", self.p1, "--out-dir", out, "--protected-list", self.pl,
                               "--require-free-bytes", str(self.free)], self.tmp), ok=False)
        self.assertRefused(r, "is not its receipt's digest")
        self.assertFalse(out.exists())

    def test_a_receipt_without_a_denominator_refuses(self):
        src = self.det_dir("det_nod")
        rec = json.loads((src / "detector-dump.json").read_text())
        drop = sorted(n for n in rec["files_sha256"] if n.endswith("_denom_nd.npy"))[0]
        del rec["files_sha256"][drop]
        (src / "detector-dump.json").write_text(json.dumps(rec))
        self.assertRefused(self.detector(src, self.tmp / "det_nod_out"), "not exactly the universes'")
        self.assertFalse((self.tmp / "det_nod_out").exists())

    def test_a_receipt_key_that_leaves_the_directory_refuses(self):
        src = self.det_dir("det_esc")
        rec = json.loads((src / "detector-dump.json").read_text())
        rec["files_sha256"]["../escaped.npy"] = "0" * 64
        (src / "detector-dump.json").write_text(json.dumps(rec))
        self.assertRefused(self.detector(src, self.tmp / "det_esc_out"), "is not a single plain file name")
        self.assertFalse((self.tmp / "escaped.npy").exists())

    def bank_dir(self, name):
        vl = self.tmp / f"vlist_{name}.txt"
        vl.write_text("".join(f"{b}:{i}\n" for b, i in self.stub.UNIVERSES))
        run(ND / "sweep_bank_5d.py", "--dump", "--omnifile", self.p["v1"], "--mcfile", self.p["mc"],
            "--bankdir", self.tmp / name, "--vlist", vl)
        return self.tmp / name

    def test_a_bank_entry_with_a_receipt_name_refuses(self):
        src = self.bank_dir("bank_rn")
        (src / "cv.npz.eavail139.json").write_text("{}")
        out = self.tmp / "bank_rn_out"
        self.assertRefused(self.patch("bank", "--bankdir", src, "--omnifile", self.p["v1"], "--out-dir", out),
                           "a source name this tool writes itself")
        self.assertFalse(out.exists())

    def test_a_bank_symlink_refuses(self):
        src = self.bank_dir("bank_sl")
        (src / "zz_link.npz").symlink_to(src / "cv.npz")
        out = self.tmp / "bank_sl_out"
        self.assertRefused(self.patch("bank", "--bankdir", src, "--omnifile", self.p["v1"], "--out-dir", out),
                           "the bank holds only regular files")
        self.assertFalse(out.exists())

    def test_outputs_and_root_inputs_respect_the_protected_list(self):
        src = self.tmp / "pl_src.npz"
        np.savez(src, a=np.arange(2))
        want = __import__("hashlib").sha256(src.read_bytes()).hexdigest()
        beside = self.tmp / "protected_area" / "copy.npz"
        self.assertRefused(self.patch("copy", "--src", src, "--dst", beside, "--sha256", want),
                           "in the directory that holds the protected file")
        nested = self.tmp / "protected_area" / "sub" / "copy.npz"
        self.assertRefused(self.patch("copy", "--src", src, "--dst", nested, "--sha256", want),
                           "in the directory that holds the protected file")
        self.assertFalse((self.tmp / "protected_area" / "sub").exists())
        under = self.tmp / "protected_area" / "bank_dir" / "copy.npz"
        self.assertRefused(self.patch("copy", "--src", src, "--dst", under, "--sha256", want),
                           "under|in the directory that holds")
        self.assertFalse(beside.exists() or under.exists())
        (self.tmp / "protected_area" / "bank_dir").mkdir(exist_ok=True)
        held_omni = self.tmp / "protected_area" / "bank_dir" / "omni.root"
        shutil.copy2(self.p["v1"], held_omni)
        self.assertRefused(self.patch("npz", "--dump", self.d1, "--omnifile", held_omni, "--rows", "current",
                                      "--out", self.tmp / "pl_out.npz"), "a ROOT-opened input at or under")
        empty = self.tmp / "empty_pl.txt"
        empty.write_text("\n")
        self.assertRefused(self.patch("copy", "--src", src, "--dst", self.tmp / "pl_ok.npz", "--sha256", want,
                                      "--protected-list", empty), "is empty")

    def test_a_symlinked_omnifile_refuses(self):
        ln = self.tmp / "omni_link.root"
        if not ln.is_symlink():
            ln.symlink_to(self.p["v1"])
        self.assertRefused(self.patch("npz", "--dump", self.d1, "--omnifile", ln, "--rows", "current",
                                      "--out", self.tmp / "sl_out.npz"), "must be a regular file, not a symlink")

    def test_a_file_named_like_a_C_NULL_message_does_not_fall_through(self):
        """codex read 1 (8): the fallback keys on the refusal's type, not its text."""
        work = self.tmp / "spoof"
        work.mkdir(exist_ok=True)
        shutil.copy2(self.p["v2"], work / "C-NULL-first.root")           # a 139.57 MeV source
        env = dict(os.environ, PYTHONPATH=f"{ND}:{ND.parent / '2d-unfolding'}")
        r = subprocess.run([sys.executable, str(TESTRUN), *with_pins(
                            ["npz", "--dump", str(self.d1), "--omnifile", "C-NULL-first.root", str(self.p["v1"]),
                             "--rows", "current", "--out", str(work / "o.npz"), "--protected-list", str(self.pl)],
                            self.tmp)], capture_output=True, text=True, env=env, cwd=str(work))
        self.assertRefused(r, "C-NULL-first.root was built with 139.57")
        self.assertFalse((work / "o.npz").exists())

    def test_detector_and_bank_outputs_respect_the_protected_list(self):
        out = self.tmp / "protected_area" / "det_out"
        self.assertRefused(self.detector(self.tmp, out), "in the directory that holds the protected file")
        out = self.tmp / "protected_area" / "bank_out"
        self.assertRefused(self.patch("bank", "--bankdir", self.tmp, "--omnifile", self.p["v1"], "--out-dir", out),
                           "in the directory that holds the protected file")

    def test_an_omnifile_changed_during_the_root_read_refuses(self):
        omni = self.tmp / "omni_touch.root"
        shutil.copy2(self.p["v1"], omni)
        code = ("import os, sys; sys.path[:0] = [sys.argv[1], sys.argv[2]]; import eavail139_patch as ep\n"
                "if getattr(os, 'O_NOATIME', None) is None: ep.noatime_flags = lambda: os.O_RDONLY | os.O_NOFOLLOW\n"
                "real = ep.read_denom\n"
                "def touch(*a, **k):\n"
                "    st = os.stat(sys.argv[3]); os.utime(sys.argv[3], ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))\n"
                "    return real(*a, **k)\n"
                "ep.read_denom = touch\n"
                "sys.exit(ep.main(['npz', '--dump', sys.argv[4], '--omnifile', sys.argv[3], '--rows', 'current',"
                " '--out', sys.argv[5], '--protected-list', sys.argv[6], '--pins', sys.argv[7]]))")
        pins = with_pins(["npz", "--dump", self.d1], self.tmp)[-1]
        r = run("-c", code, ND, ND.parent / "2d-unfolding", omni, self.d1, self.tmp / "touch.npz", self.pl, pins,
                ok=False)
        self.assertRefused(r, "changed during the ROOT read")
        self.assertFalse((self.tmp / "touch.npz").exists())

    def hook_run(self, name, hook_body, argv):
        """Run the tool with a hook on read_denom (or read_bank): ``hook_body`` runs once, before the real reader."""
        code = ("import os, sys, json, numpy as np; sys.path[:0] = [sys.argv[1], sys.argv[2]]; import eavail139_patch as ep\n"
                "if getattr(os, 'O_NOATIME', None) is None: ep.noatime_flags = lambda: os.O_RDONLY | os.O_NOFOLLOW\n"
                f"real = ep.{name}\n"
                "hit = {'n': 0}\n"
                "def hooked(*a, **k):\n"
                "    if not hit['n']:\n"
                "        hit['n'] = 1\n"
                + "".join(f"        {line}\n" for line in hook_body.split("\n"))
                + "    return real(*a, **k)\n"
                f"ep.{name} = hooked\n"
                "sys.exit(ep.main(json.loads(sys.argv[3])))")
        return run("-c", code, ND, ND.parent / "2d-unfolding", json.dumps(with_pins(argv, self.tmp)), ok=False)

    def detector_argv(self, src, out, npz_v2=None, free=None):
        return ["detector", "--detector-dir", src, "--omnifile", self.p["v1"], "--npz-v1", self.d1, "--npz-v2",
                npz_v2 or self.p1, "--out-dir", out, "--protected-list", self.pl, "--require-free-bytes",
                free if free is not None else self.free]

    def test_a_denominator_swapped_after_its_receipt_check_refuses(self):
        """Read 2's MAJOR (both readers): the bytes C-NULL checks must be the receipt's."""
        src = self.det_dir("det_swap")
        rec = json.loads((src / "detector-dump.json").read_text())
        name = sorted(n for n in rec["files_sha256"] if n.endswith("_denom_nd.npy"))[0]
        body = (f"p = {str(src / name)!r}; arr = np.load(p) + 1.0; os.unlink(p); np.save(p, arr)")
        out = self.tmp / "det_swap_out"
        r = self.hook_run("read_denom", body, self.detector_argv(src, out))
        self.assertRefused(r, "changed after the receipt check; not its digest")
        self.assertFalse(out.exists())

    def test_a_receipt_missing_a_weight_or_with_an_extra_name_refuses(self):
        for tag, change in (("det_nowt", "drop"), ("det_xtra", "add")):
            src = self.det_dir(tag)
            rec = json.loads((src / "detector-dump.json").read_text())
            if change == "drop":
                del rec["files_sha256"][sorted(n for n in rec["files_sha256"] if n.endswith("_wt.npy"))[0]]
            else:
                rec["files_sha256"]["detector-dump.json.eavail139.json"] = "0" * 64
            (src / "detector-dump.json").write_text(json.dumps(rec))
            self.assertRefused(self.detector(src, self.tmp / f"{tag}_out"), "not exactly the universes'")
            self.assertFalse((self.tmp / f"{tag}_out").exists())

    def test_a_weight_file_that_grows_after_sizing_refuses(self):
        src = self.det_dir("det_grow")
        rec = json.loads((src / "detector-dump.json").read_text())
        name = sorted(n for n in rec["files_sha256"] if n.endswith("_wr.npy"))[0]
        out = self.tmp / "det_grow_out"
        r = self.hook_run("read_denom", f"open({str(src / name)!r}, 'ab').write(b'x')", self.detector_argv(src, out))
        self.assertRefused(r, "its size changed since it was sized")
        self.assertFalse(out.exists())

    def test_a_bank_file_that_grows_after_sizing_refuses(self):
        src = self.bank_dir("bank_grow")
        other = sorted(p.name for p in src.iterdir() if p.name != "cv.npz")[0]
        out = self.tmp / "bank_grow_out"
        r = self.hook_run("read_bank", f"open({str(src / other)!r}, 'ab').write(b'x')",
                          ["bank", "--bankdir", src, "--omnifile", self.p["v1"], "--out-dir", out,
                           "--protected-list", self.pl, "--require-free-bytes", self.free])
        self.assertRefused(r, "its size changed since it was sized")
        self.assertFalse(out.exists())

    def test_the_npz_digest_is_the_validated_read(self):
        """The detector's npz_sha256 is the digest of the bytes it validated, not of a later read."""
        npz2 = self.tmp / "p1_for_digest.npz"
        shutil.copy2(self.p1, npz2)
        want = __import__("hashlib").sha256(npz2.read_bytes()).hexdigest()
        src = self.det_dir("det_dig")
        out = self.tmp / "det_dig_out"
        r = self.hook_run("read_denom", f"open({str(npz2)!r}, 'ab').write(b'tail')",
                          self.detector_argv(src, out, npz_v2=npz2))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads((out / "detector-dump.json").read_text())["npz_sha256"], want)

    def test_a_free_space_requirement_below_the_need_refuses(self):
        """Both call sites pass a real need (> 0): a requirement of 1 byte is less than it."""
        src = self.det_dir("det_need")
        self.assertRefused(self.detector(src, self.tmp / "det_need_out", "--require-free-bytes", "1"),
                           "is less than the")
        bank = self.bank_dir("bank_need")
        self.assertRefused(self.patch("bank", "--bankdir", bank, "--omnifile", self.p["v1"], "--out-dir",
                                      self.tmp / "bank_need_out", "--require-free-bytes", "1"), "is less than the")

    def test_a_stray_file_in_the_built_directory_refuses(self):
        src = self.det_dir("det_stray")
        out = self.tmp / "det_stray_out"
        r = self.hook_run("write_receipt", "open(os.path.join(os.path.dirname(str(a[0])), 'stray.npy'), 'w').write('x')",
                          self.detector_argv(src, out))
        self.assertRefused(r, "not the files this tool wrote")
        self.assertFalse(out.exists())

    def test_the_bank_need_counts_the_new_cv_npz(self):
        import eavail139_patch as ep
        bank = self.bank_dir("bank_cvneed")
        copies = sum(os.lstat(p).st_size for p in bank.iterdir() if p.name != "cv.npz")
        required = ep.with_margin(copies) + 1          # enough for the copies alone, not for the new cv.npz too
        self.assertRefused(self.patch("bank", "--bankdir", bank, "--omnifile", self.p["v1"], "--out-dir",
                                      self.tmp / "bank_cvneed_out", "--require-free-bytes", str(required)),
                           "is less than the")

    # ------------------------------------------------------------------ read 3's fixes (codex-school, Grok)
    PLANT = ("import os, sys, json; sys.path[:0] = [sys.argv[1], sys.argv[2]]; import eavail139_patch as ep\n"
             "if getattr(os, 'O_NOATIME', None) is None: ep.noatime_flags = lambda: os.O_RDONLY | os.O_NOFOLLOW\n"
             "cfg = json.loads(sys.argv[3]); rcs = []\n"
             "for i, name in enumerate(cfg['names']):\n"
             "    out = cfg['out'] + '_' + str(i)\n"
             "    argv = [out if x == '@OUT' else x for x in cfg['argv']]\n"
             "    real, st = getattr(ep, cfg['hook']), {'n': 0}\n"
             "    def hooked(*a, real=real, st=st, name=name, out=out):\n"
             "        r = real(*a)\n"
             "        if not st['n']:\n"
             "            st['n'] = 1\n"
             "            d = out + '.eavail139-partial' if cfg['in_dir'] else os.path.dirname(out)\n"
             "            os.symlink(cfg['target'], os.path.join(d, name.replace('@B', os.path.basename(out))))\n"
             "        return r\n"
             "    setattr(ep, cfg['hook'], hooked)\n"
             "    rcs.append([ep.main(argv), st['n'], os.path.lexists(out)])\n"
             "    setattr(ep, cfg['hook'], real)\n"
             "print('RCS ' + json.dumps(rcs))")

    def plant_each(self, tag, argv, names, hook, in_dir):
        """R3-F (the director): one run per staged name, with a symlink to a protected file planted at that name
        just before it is created; each must refuse, publish nothing, and leave the protected file byte-identical."""
        before = self.held.read_bytes()
        cfg = {"names": names, "out": str(self.tmp / f"r3f_{tag}"), "argv": with_pins(argv, self.tmp), "hook": hook,
               "in_dir": in_dir, "target": str(self.held)}
        r = run("-c", self.PLANT, ND, ND.parent / "2d-unfolding", json.dumps(cfg), ok=False)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-3000:])
        rcs = json.loads([ln for ln in r.stdout.splitlines() if ln.startswith("RCS ")][-1][4:])
        self.assertEqual(rcs, [[3, 1, False]] * len(names), r.stderr[-3000:])
        self.assertEqual(self.held.read_bytes(), before)

    def test_a_symlink_planted_at_each_staged_npz_name_never_writes_through(self):
        self.plant_each("npz", ["npz", "--dump", self.d1, "--omnifile", self.p["v1"], "--rows", "current", "--out",
                                "@OUT", "--protected-list", self.pl],
                        ["@B.eavail139-partial", "@B.eavail139.json.eavail139-partial"], "fence_outputs", False)

    def test_a_symlink_planted_at_each_staged_detector_name_never_writes_through(self):
        src = self.det_dir("det_r3f")
        names = sorted(json.loads((src / "detector-dump.json").read_text())["files_sha256"])
        self.plant_each("det", self.detector_argv(src, "@OUT"),
                        names + ["detector-dump.json", "detector-dump.json.eavail139.json"], "dir_ident", True)

    def test_a_symlink_planted_at_each_staged_bank_name_never_writes_through(self):
        src = self.bank_dir("bank_r3f")
        names = sorted(p.name for p in src.iterdir())
        self.plant_each("bank", ["bank", "--bankdir", src, "--omnifile", self.p["v1"], "--out-dir", "@OUT",
                                 "--protected-list", self.pl, "--require-free-bytes", self.free],
                        names + ["cv.npz.eavail139.json"], "dir_ident", True)

    def retarget_case(self, tag):
        """An output parent that is a symlink to a clean directory, and the listed directory it is retargeted to."""
        clean, via = self.tmp / f"r3b_clean_{tag}", self.tmp / f"r3b_via_{tag}"
        clean.mkdir()
        via.symlink_to(clean)
        prot = self.tmp / "protected_area" / "bank_dir"
        prot.mkdir(exist_ok=True)
        body = f"os.unlink({str(via)!r}); os.symlink({str(prot)!r}, {str(via)!r})"
        return via, prot, sorted(os.listdir(prot)), body

    def test_an_output_parent_retargeted_during_the_reads_refuses_before_any_write(self):
        """R3-B (codex 4): npz, detector and bank check the output fence again just before they write."""
        via, prot, before, body = self.retarget_case("npz")
        r = self.hook_run("load_npz", body, ["npz", "--dump", self.d1, "--omnifile", self.p["v1"], "--rows",
                                             "current", "--out", via / "o.npz", "--protected-list", self.pl])
        self.assertRefused(r, "at, under or above the protected path|in the directory that holds")
        self.assertEqual(sorted(os.listdir(prot)), before)
        via, prot, before, body = self.retarget_case("det")
        r = self.hook_run("read_denom", body, self.detector_argv(self.det_dir("det_r3b"), via / "o"))
        self.assertRefused(r, "at, under or above the protected path|in the directory that holds")
        self.assertEqual(sorted(os.listdir(prot)), before)
        via, prot, before, body = self.retarget_case("bank")
        r = self.hook_run("read_bank", body, ["bank", "--bankdir", self.bank_dir("bank_r3b"), "--omnifile",
                                              self.p["v1"], "--out-dir", via / "o", "--protected-list", self.pl,
                                              "--require-free-bytes", self.free])
        self.assertRefused(r, "at, under or above the protected path|in the directory that holds")
        self.assertEqual(sorted(os.listdir(prot)), before)

    def test_an_npz_output_in_a_new_directory_under_a_retargeted_parent_refuses_before_the_mkdir(self):
        """Run 9's P_FENCE_NPZ_OFF (the director, 12-01): npz mode's out.parent.mkdir(parents=True) is not a
        write_new, so only the fence just before it stops a directory being created under a protected path when an
        output parent is retargeted during the reads."""
        via, prot, before, body = self.retarget_case("npz_mkdir")
        r = self.hook_run("load_npz", body, ["npz", "--dump", self.d1, "--omnifile", self.p["v1"], "--rows",
                                             "current", "--out", via / "new_sub" / "o.npz", "--protected-list",
                                             self.pl])
        self.assertRefused(r, "at, under or above the protected path|in the directory that holds")
        self.assertEqual(sorted(os.listdir(prot)), before)
        self.assertFalse((prot / "new_sub").exists())

    def test_a_file_rewritten_in_a_published_directory_is_taken_back(self):
        """R3-D (codex 3, Grok 3): the directory's files are checked after its rename, inside publish, and a failure
        renames it back."""
        src = self.det_dir("det_r3d")
        out = self.tmp / "det_r3d_out"
        code = ("import os, sys, json, time; sys.path[:0] = [sys.argv[1], sys.argv[2]]; import eavail139_patch as ep\n"
                "if getattr(os, 'O_NOATIME', None) is None: ep.noatime_flags = lambda: os.O_RDONLY | os.O_NOFOLLOW\n"
                "real = ep.os.rename\n"
                "def rewrite(a, b):\n"
                "    r = real(a, b)\n"
                "    if str(b) == sys.argv[4]:\n"
                "        p = os.path.join(b, sorted(n for n in os.listdir(b) if n.endswith('_wt.npy'))[0])\n"
                "        st = os.stat(p); time.sleep(0.05)\n"
                "        with open(p, 'r+b') as fh:\n"
                "            fh.seek(-1, 2); c = fh.read(1); fh.seek(-1, 2); fh.write(bytes([c[0] ^ 1]))\n"
                "        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))\n"
                "    return r\n"
                "ep.os.rename = rewrite\n"
                "sys.exit(ep.main(json.loads(sys.argv[3])))")
        r = run("-c", code, ND, ND.parent / "2d-unfolding", json.dumps(with_pins(self.detector_argv(src, out), self.tmp)),
                out, ok=False)
        self.assertRefused(r, "no longer the one file this copy wrote")
        self.assertFalse(out.exists())
        self.assertTrue((self.tmp / "det_r3d_out.eavail139-partial").is_dir())

    def test_a_file_changed_in_the_built_directory_refuses_before_publication(self):
        """R3-M (codex 13): check_dir_files compares each file's identity before the rename."""
        src = self.det_dir("det_r3m")
        out = self.tmp / "det_r3m_out"
        r = self.hook_run("write_receipt",
                          "d = os.path.dirname(str(a[0])); n = sorted(x for x in os.listdir(d) if x.endswith('_wr.npy'))[0]\n"
                          "open(os.path.join(d, n), 'ab').write(b'x')", self.detector_argv(src, out))
        self.assertRefused(r, r"\.eavail139-partial/\S+_wr\.npy is no longer the one file this copy wrote")
        self.assertFalse(out.exists())

    def test_the_npz_receipts_digest_is_taken_from_the_writing_fd(self):
        """The director's condition 1 on run-time pins: out_sha256 is never re-read from the path."""
        out = self.tmp / "fdsha.npz"
        code = ("import os, sys, json, builtins; sys.path[:0] = [sys.argv[1], sys.argv[2]]; import eavail139_patch as ep\n"
                "if getattr(os, 'O_NOATIME', None) is None: ep.noatime_flags = lambda: os.O_RDONLY | os.O_NOFOLLOW\n"
                "staged, seen = sys.argv[4] + '.eavail139-partial', []\n"
                "ro, rb = os.open, builtins.open\n"
                "def o(p, *a, **k):\n"
                "    if os.fspath(p) == staged: seen.append('os.open')\n"
                "    return ro(p, *a, **k)\n"
                "def b(p, *a, **k):\n"
                "    if isinstance(p, (str, bytes, os.PathLike)) and os.fspath(p) == staged: seen.append('open')\n"
                "    return rb(p, *a, **k)\n"
                "os.open, builtins.open = o, b\n"
                "rc = ep.main(json.loads(sys.argv[3]))\n"
                "print('SEEN ' + json.dumps(seen)); sys.exit(rc)")
        argv = with_pins(["npz", "--dump", self.d1, "--omnifile", self.p["v1"], "--rows", "current", "--out", out,
                          "--protected-list", self.pl], self.tmp)
        r = run("-c", code, ND, ND.parent / "2d-unfolding", json.dumps(argv), out, ok=False)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        self.assertEqual(json.loads([x for x in r.stdout.splitlines() if x.startswith("SEEN ")][-1][5:]), ["os.open"])
        rec = json.loads((self.tmp / "fdsha.npz.eavail139.json").read_text())
        self.assertEqual(rec["out_sha256"], _sha(out))

    def test_the_detector_loads_the_patched_npz_at_its_receipts_pin(self):
        """The binding's flow: detector --npz-v2 is this job's own npz output, pinned at run time by its receipt."""
        src = self.det_dir("det_rpin")
        pins = self.tmp / "pins_rpin.json"
        pins.write_text(json.dumps({str(self.p1): {"receipt": str(self.p1) + ".eavail139.json"}}))
        r = self.patch(*self.detector_argv(src, self.tmp / "det_rpin_out"), "--pins", pins)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        rec = json.loads((self.tmp / "det_rpin_out" / "detector-dump.json.eavail139.json").read_text())
        self.assertEqual(rec["pins"]["receipts"][str(self.p1)]["receipt"], str(self.p1) + ".eavail139.json")

    def test_check_mode_is_the_D5_preflight(self):
        self.assertEqual(self.patch("check", "--target-mev", "139.57", self.p1).returncode, 0)
        self.assertRefused(self.patch("check", "--target-mev", "139.57", self.p1, self.d1), "135.0 MeV")


def stub_noatime(test):
    """In-process tests on a platform without O_NOATIME (macOS): stand in the flag, as eavail139_patch_testrun does."""
    import eavail139_patch as ep
    if getattr(os, "O_NOATIME", None) is None:
        real = ep.noatime_flags
        ep.noatime_flags = lambda: os.O_RDONLY | os.O_NOFOLLOW
        test.addCleanup(setattr, ep, "noatime_flags", real)


GUARD_CHILD = r"""
import ctypes, io, os, sys
sys.path[:0] = [sys.argv[1], sys.argv[2]]
import eavail139_patch as ep
mode = sys.argv[3]
if mode == "wrapped":                # a caller that replaced sys.stdout (over a dup of fd 1) before main
    sys.stdout = io.TextIOWrapper(os.fdopen(os.dup(1), "wb"))
ep.load_pins = lambda path: None
def noisy(a):
    print("[INFO] signal: kept=1 dropped_phase=0")               # a shared helper's print
    sys.stdout.write("[INFO] a sys.stdout.write\n")
    sys.__stdout__.write("DUNDER a buffered write through sys.__stdout__\n")    # read p-rev2-r1
    os.write(1, b"C-LEVEL-FD1 a write to fd 1\n")              # what ROOT's C++ side does
    ctypes.CDLL(None).printf(b"C-LEVEL-PRINTF buffered, never flushed by the helper\n")
    if mode == "refuse":
        raise ep.PatchRefused("a stand-in refusal")
    if mode == "boom":
        raise RuntimeError("an unexpected exception")
    return {"mode": "check", "ok": True}
ep.check = noisy
try:
    rc = ep.main(["check", "--target-mev", "135", "--pins", "unused.json", "unused.npz"])
except RuntimeError:
    print("[AFTER-BOOM-ON-STDOUT]")                                # fd 1 and sys.stdout must be restored
    sys.exit(7)
print("[AFTER] main returned", file=sys.stderr)
sys.exit(rc)
"""


def child_env():
    """read p-rev2-r1: the kills must not depend on inherited buffering (PYTHONUNBUFFERED would let a Python-level
    mutant pass through the fd redirect)"""
    env = dict(os.environ)
    env.pop("PYTHONUNBUFFERED", None)
    return env


class TestStdoutGuard(unittest.TestCase):
    """P rev 2 (job 62727334): every stdout write a mode's helpers make, Python-level, fd 1 or buffered C stdio, goes
    to stderr; stdout carries exactly the one JSON object (or nothing, on a refusal). No PyROOT needed."""

    def child(self, mode):
        return subprocess.run([sys.executable, "-c", GUARD_CHILD, str(ND), str(ND.parent / "2d-unfolding"), mode],
                              capture_output=True, text=True, cwd=str(ND), env=child_env())

    def test_a_clean_run_prints_only_the_json(self):
        r = self.child("ok")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), [json.dumps({"atime_changed": [], "mode": "check", "ok": True},
                                                            sort_keys=True)])
        for x in ("[INFO] signal: kept=1", "[INFO] a sys.stdout.write", "DUNDER", "C-LEVEL-FD1", "C-LEVEL-PRINTF"):
            self.assertIn(x, r.stderr)
        self.assertLess(r.stderr.index("DUNDER"), r.stderr.index("[AFTER]"))
        self.assertLess(r.stderr.index("C-LEVEL-PRINTF"), r.stderr.index("[AFTER]"))   # flushed inside the guard

    def test_a_replaced_sys_stdout_still_gets_only_the_json(self):
        """read p-rev2-r1: sys.stdout is not sys.__stdout__ here, so the Python redirect and the sys.__stdout__ flush
        each matter (with sys.stdout on fd 1, the entry flush alone drains both to stderr)"""
        r = self.child("wrapped")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), [json.dumps({"atime_changed": [], "mode": "check", "ok": True},
                                                            sort_keys=True)])
        for x in ("[INFO] signal: kept=1", "DUNDER"):
            self.assertIn(x, r.stderr)

    def test_a_refusal_prints_nothing_on_stdout(self):
        r = self.child("refuse")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertIn("[REFUSED] a stand-in refusal", r.stderr)
        self.assertIn("C-LEVEL-PRINTF", r.stderr)

    def test_fd1_is_restored_after_main(self):
        r = subprocess.run([sys.executable, "-c", GUARD_CHILD.replace(
            'print("[AFTER] main returned", file=sys.stderr)', 'print("[AFTER-ON-STDOUT]")'), str(ND),
            str(ND.parent / "2d-unfolding"), "ok"], capture_output=True, text=True, cwd=str(ND), env=child_env())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[-1], "[AFTER-ON-STDOUT]")
        self.assertEqual(len(r.stdout.splitlines()), 2)

    def test_an_unexpected_exception_restores_stdout(self):
        r = self.child("boom")
        self.assertEqual(r.returncode, 7, r.stderr)
        self.assertEqual(r.stdout.splitlines(), ["[AFTER-BOOM-ON-STDOUT]"])
        self.assertIn("C-LEVEL-PRINTF", r.stderr)


class TestSize(unittest.TestCase):
    def setUp(self):
        stub_noatime(self)

    def test_expected_values_equal_the_committed_622_table(self):
        import eavail139_patch as ep
        text = ASSESSMENT.read_text()
        block = text[text.index("**The 7 fine E_avail bins:**"):text.index("**Other measured figures:**")]
        prior = [float(m.group(1)) for m in re.finditer(r"^\| \[[^|]+\) \| ([+−-][0-9.]+) % \|",
                                                         block.replace("−", "-"), re.M)]
        self.assertEqual(tuple(prior), ep.SIZE_622_PRIOR_PCT)

    def _pair(self, tmp, pct):
        """v1/v2 denominators whose E_avail marginal changes by exactly ``pct`` and whose total is conserved."""
        import eavail139_patch as ep
        p = np.asarray(pct, np.float64) / 100.0
        m1 = np.array([5.0, 4.0, 3.0, 2.0, 1.5, 1.0, 0.0])
        m1[6] = -(m1[:6] * p[:6]).sum() / p[6]              # sum(m1 * p) = 0: a relabel conserves the total
        self.assertGreater(m1[6], 0.0)
        rng = np.random.default_rng(1)
        d1 = rng.uniform(1.0, 2.0, (3, 3, 7, 2, 2))
        d1 *= (m1 / d1.sum(axis=(0, 1, 3, 4)))[None, None, :, None, None]
        d2 = d1 * (1.0 + p)[None, None, :, None, None]
        edges = [np.arange(4.0), np.arange(4.0), np.array([0, .1, .2, .4, .8, 1.5, 3, 100.]), np.arange(3.0),
                 np.arange(3.0)]
        v1, v2 = tmp / "v1.npz", tmp / "v2.npz"
        common = dict(axes=np.array(["eavail", "q3", "W"], dtype=object), nedges=5,
                      **{f"edges_{i}": e for i, e in enumerate(edges)})
        np.savez(v1, denom_nd=d1, **common)
        np.savez(v2, denom_nd=d2, eavail139_source_sha256=np.array(ep.sha256(v1)),
                 **{epm.DUMP_KEY: np.float64(139.57)}, **common)
        pin(v1, v2)
        return v1, v2

    def test_size_passes_the_measured_change_and_refuses_a_wrong_sign_or_factor(self):
        import argparse
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for name, pct, ok in (("ok", ep.SIZE_622_PRIOR_PCT, True),
                                  ("sign", [-x for x in ep.SIZE_622_PRIOR_PCT], False),
                                  ("factor", [2 * x for x in ep.SIZE_622_PRIOR_PCT], False)):
                (t / name).mkdir()
                v1, v2 = self._pair(t / name, pct)
                if ok:
                    body = ep.size(argparse.Namespace(v1=v1, v2=v2))
                    self.assertLessEqual(body["max_abs_dev_pct"], 1e-9)
                else:
                    with self.assertRaisesRegex(ep.PatchRefused, "C-SIZE"):
                        ep.size(argparse.Namespace(v1=v1, v2=v2))


class TestSizeTotal(unittest.TestCase):
    def setUp(self):
        stub_noatime(self)

    def test_size_refuses_a_change_that_moves_the_total(self):
        """A charged-pion shift only relabels events across E_avail bins; a moved total is a defect even when
        every bin's change is within tolerance of #622."""
        import argparse
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            v1, v2 = TestSize._pair(TestSize(), t, ep.SIZE_622_PRIOR_PCT)
            z = dict(np.load(v2, allow_pickle=True))
            z["denom_nd"] = np.asarray(z["denom_nd"]) * (1.0 + 2e-12)      # far inside SIZE_TOL_PCT per bin
            np.savez(v2, **z)
            pin(v2)
            with self.assertRaisesRegex(ep.PatchRefused, "total moved"):
                ep.size(argparse.Namespace(v1=v1, v2=v2))



class TestNoatimeRequired(unittest.TestCase):
    def test_the_tool_refuses_without_o_noatime(self):
        """No bypass in the production code: without O_NOATIME every input read refuses (cov2d's terms)."""
        import eavail139_patch as ep
        if getattr(os, "O_NOATIME", None) is not None:
            real = os.O_NOATIME
            del os.O_NOATIME
            self.addCleanup(setattr, os, "O_NOATIME", real)
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "x.npz"
            np.savez(f, a=np.zeros(1))
            with self.assertRaisesRegex(ep.PatchRefused, "O_NOATIME is not available"):
                ep.load_npz(f)



class TestReadGuard(unittest.TestCase):
    def setUp(self):
        stub_noatime(self)
        import eavail139_patch as ep
        ep._FENCE.clear()                    # write_new fences every create (read 4, R4-1): a list of its own here
        ep._FENCE["protected"] = ["/nonexistent-eavail139-protected/held.npz"]
        ep.PINS.clear()

    def test_a_file_changed_during_its_read_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "x.bin"
            f.write_bytes(b"a" * 100)
            real = ep.os.read
            hit = {"n": 0}

            def read(fd, n):
                b = real(fd, n)
                if b and not hit["n"]:
                    hit["n"] = 1
                    with open(f, "ab") as fh:
                        fh.write(b"!")
                return b
            ep.os.read = read
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "its open file changed during the read"):
                    ep.read_noatime(f)
            finally:
                ep.os.read = real

    def test_reads_are_recorded_with_lstat_before_and_after(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "y.bin"
            f.write_bytes(b"b" * 10)
            n0 = len(ep.READS)
            d = ep.read_noatime(f)
            self.assertEqual(d, __import__("hashlib").sha256(b"b" * 10).hexdigest())
            r = ep.READS[n0]
            self.assertEqual(r["path"], str(f))
            self.assertEqual(r["before"]["size"], 10)
            self.assertEqual(r["before"]["ino"], r["after"]["ino"])


    def test_the_flags_carry_o_noatime(self):
        """With O_NOATIME present (a stand-in bit where the platform lacks it), the input flags carry it."""
        from unittest import mock
        bit = getattr(os, "O_NOATIME", 0x40000000)
        with mock.patch.object(os, "O_NOATIME", bit, create=True):
            flags = REAL_NOATIME_FLAGS()
        self.assertEqual(flags, os.O_RDONLY | bit | os.O_NOFOLLOW)

    def test_eperm_refuses_with_no_fallback(self):
        import eavail139_patch as ep
        real = ep.os.open
        def deny(*a, **k):
            raise PermissionError(1, "Operation not permitted")
        ep.os.open = deny
        try:
            with self.assertRaisesRegex(ep.PatchRefused, "O_NOATIME open was refused"):
                ep.open_noatime("/nonexistent/any")
        finally:
            ep.os.open = real

    def test_an_mtime_only_change_during_the_read_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "m.bin"
            f.write_bytes(b"c" * 50)
            real = ep.os.read
            hit = {"n": 0}

            def read(fd, n):
                b = real(fd, n)
                if b and not hit["n"]:
                    hit["n"] = 1
                    os.utime(f, ns=(os.stat(f).st_atime_ns, os.stat(f).st_mtime_ns + 10**9))
                return b
            ep.os.read = read
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "its open file changed during the read"):
                    ep.read_noatime(f)
            finally:
                ep.os.read = real


    def test_a_file_replaced_between_its_lstat_and_its_open_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "r.bin"
            f.write_bytes(b"d" * 40)
            real = ep.os.open
            hit = {"n": 0}

            def swap_then_open(path, flags, *rest):
                if not hit["n"] and str(path) == str(f):
                    hit["n"] = 1
                    (Path(t) / "r.new").write_bytes(b"e" * 40)      # same size, another inode
                    os.replace(Path(t) / "r.new", f)
                return real(path, flags, *rest)
            ep.os.open = swap_then_open
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "changed between its lstat and its open"):
                    ep.read_noatime(f)
            finally:
                ep.os.open = real

    def test_a_short_read_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "s.bin"
            f.write_bytes(b"f" * 50)
            real = ep.os.read
            hit = {"n": 0}

            def half(fd, n):
                hit["n"] += 1
                return real(fd, 25) if hit["n"] == 1 else b""
            ep.os.read = half
            n0 = len(ep.READS)
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "read 25 bytes of 50"):
                    ep.read_noatime(f)
            finally:
                ep.os.read = real
            self.assertEqual(ep.READS[n0]["error"], "read 25 bytes of 50")

    def test_an_atime_change_is_reported_not_refused(self):
        """A foreign reader's atime update moves atime only (not ctime): reported in READS, not refused."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "a.bin"
            f.write_bytes(b"g" * 30)
            real = ep.lstat4
            calls = {"n": 0}

            def later(path):
                calls["n"] += 1
                r = real(path)
                return dict(r, atime_ns=r["atime_ns"] + 10**9) if calls["n"] == 2 else r
            ep.lstat4 = later
            n0 = len(ep.READS)
            try:
                ep.read_noatime(f)
            finally:
                ep.lstat4 = real
            self.assertTrue(ep.READS[n0]["atime_changed"])
            self.assertNotIn("error", ep.READS[n0])

    def test_every_input_reader_goes_through_the_guard(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            z, y, x = Path(t) / "z.npz", Path(t) / "y.npy", Path(t) / "x.txt"
            np.savez(z, a=np.arange(2))
            np.save(y, np.arange(2))
            x.write_text("{}")
            pin(z)
            for path, call in ((z, ep.load_npz), (y, ep.load_npy), (x, ep.read_text), (x, ep.sha256)):
                n0 = len(ep.READS)
                call(path)
                self.assertEqual([r["path"] for r in ep.READS[n0:]], [str(path)], call.__name__)

    def test_a_copy_that_does_not_rehash_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            src, dst = Path(t) / "src.bin", Path(t) / "dst.bin"
            src.write_bytes(b"h" * 64)
            real = ep.os.fsync

            def corrupt(fd):
                os.pwrite(fd, b"X", 0)
                return real(fd)
            ep.os.fsync = corrupt
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "does not re-hash to its source"):
                    ep.copy_noatime(src, dst)
            finally:
                ep.os.fsync = real
            self.assertFalse(dst.exists() or dst.is_symlink())       # a failed copy leaves nothing

    def test_a_copy_never_overwrites(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            src, dst = Path(t) / "src.bin", Path(t) / "dst.bin"
            src.write_bytes(b"i" * 8)
            dst.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                ep.copy_noatime(src, dst)
            self.assertEqual(dst.read_bytes(), b"keep")

    def test_the_free_space_gate(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            ep.require_free(t, 1, None)
            ep.require_free(t, 1, 1)
            with self.assertRaisesRegex(ep.PatchRefused, "is less than the 100 bytes this copies"):
                ep.require_free(t, 100, 50)
            with self.assertRaisesRegex(ep.PatchRefused, "required before copying"):
                ep.require_free(t, 1, 1 << 62)


    def test_a_same_size_rewrite_with_its_mtime_restored_refuses(self):
        """ctime cannot be set back: an in-place rewrite of the same length with the old mtime is still refused,
        once the filesystem's timestamp clock has ticked (Linux uses a coarse clock, so the test waits past it)."""
        import time
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "c.bin"
            f.write_bytes(b"j" * 64)
            m0 = os.stat(f).st_mtime_ns
            time.sleep(0.05)
            real = ep.os.read
            hit = {"n": 0}

            def read(fd, n):
                b = real(fd, n)
                if b and not hit["n"]:
                    hit["n"] = 1
                    with open(f, "r+b") as fh:
                        fh.write(b"k" * 64)
                    os.utime(f, ns=(os.stat(f).st_atime_ns, m0))
                return b
            ep.os.read = read
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "its open file changed during the read"):
                    ep.read_noatime(f)
            finally:
                ep.os.read = real

    def test_a_path_replaced_after_the_last_fstat_refuses(self):
        """The window only the closing lstat covers: the path is replaced after the fd's last fstat."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f, g = Path(t) / "p.bin", Path(t) / "p.new"
            f.write_bytes(b"l" * 32)
            real = ep.os.close

            def close(fd):
                g.write_bytes(b"m" * 32)
                os.replace(g, f)
                return real(fd)
            ep.os.close = close
            try:
                n0 = len(ep.READS)
                with self.assertRaisesRegex(ep.PatchRefused, r"(mtime_ns|ctime_ns|size|ino|dev) changed during the read \("):
                    ep.read_noatime(f)
                self.assertIn("changed during the read", ep.READS[n0]["error"])
            finally:
                ep.os.close = real

    def test_the_open_carries_the_noatime_flags(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "o.bin"
            f.write_bytes(b"n" * 8)
            real, seen = ep.os.open, []

            def spy(path, flags, *rest):
                seen.append((str(path), flags))
                return real(path, flags, *rest)
            ep.os.open = spy
            try:
                ep.read_noatime(f)
            finally:
                ep.os.open = real
            self.assertEqual(seen, [(str(f), ep.noatime_flags())])

    def test_eperm_opens_once(self):
        import eavail139_patch as ep
        real, calls = ep.os.open, []

        def deny(*a, **k):
            calls.append(a)
            raise PermissionError(1, "Operation not permitted")
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "e.bin"
            f.write_bytes(b"o")
            ep.os.open = deny
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "O_NOATIME open was refused"):
                    ep.read_noatime(f)
            finally:
                ep.os.open = real
        self.assertEqual(len(calls), 1)

    def test_a_symlink_input_is_not_followed(self):
        import errno
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f, ln = Path(t) / "target.bin", Path(t) / "link.bin"
            f.write_bytes(b"q" * 4)
            ln.symlink_to(f)
            with self.assertRaises(OSError) as cm:
                ep.read_noatime(ln)
            self.assertEqual(cm.exception.errno, errno.ELOOP)

    def test_a_failed_read_is_recorded_with_its_closing_lstat(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "x.bin"
            f.write_bytes(b"r" * 16)
            real = ep.os.read

            def boom(fd, n):
                raise OSError(5, "Input/output error")
            ep.os.read = boom
            n0 = len(ep.READS)
            try:
                with self.assertRaises(OSError):
                    ep.read_noatime(f)
            finally:
                ep.os.read = real
            r = ep.READS[n0]
            self.assertIn("Input/output error", r["error"])
            self.assertEqual(r["after"]["ino"], r["before"]["ino"])

    def test_a_copy_whose_path_was_swapped_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            src, dst, other = Path(t) / "src.bin", Path(t) / "dst.bin", Path(t) / "other.bin"
            src.write_bytes(b"s" * 16)
            real = ep.os.fsync

            def swap(fd):
                other.write_bytes(b"s" * 16)
                os.replace(other, dst)
                return real(fd)
            ep.os.fsync = swap
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "no longer the one file this copy wrote"):
                    ep.copy_noatime(src, dst)
            finally:
                ep.os.fsync = real
            self.assertTrue(dst.exists())          # not this copy's file, so it is not removed

    def test_c_null_is_bytewise_and_typed(self):
        import eavail139_patch as ep
        with self.assertRaises(ep.CNullRefused):
            ep.same("z", np.array([-0.0]), np.array([0.0]))
        with self.assertRaises(ep.CNullRefused):
            ep.same("s", np.zeros(2), np.zeros(3))
        ep.same("ok", np.array([1.0, np.nan]), np.array([1.0, np.nan]))
        # a value difference is refused by the value check itself, and typed (run 5's two survivors)
        with self.assertRaisesRegex(ep.CNullRefused, "differs from the dump"):
            ep.same("v", np.array([1.0]), np.array([2.0]))
        # object arrays (no byte comparison) are still compared by value
        with self.assertRaisesRegex(ep.CNullRefused, "differs from the dump"):
            ep.same("o", np.array(["a"], dtype=object), np.array(["b"], dtype=object))

    def test_a_statvfs_error_propagates(self):
        import eavail139_patch as ep
        real = ep.os.statvfs

        def boom(p):
            raise OSError(5, "statvfs failed")
        ep.os.statvfs = boom
        try:
            with self.assertRaises(OSError):
                ep.require_free("/", 1, 1)
        finally:
            ep.os.statvfs = real

    def test_plain_names(self):
        import eavail139_patch as ep
        for bad in ("", ".", "..", "../x.npy", "a/b.npy", "a\\b", "x\x00"):
            with self.assertRaises(ep.PatchRefused, msg=repr(bad)):
                ep.plain_name(bad)
        self.assertEqual(ep.plain_name("flux_0_wt.npy"), "flux_0_wt.npy")

    def test_the_protected_list_rules(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            t = os.path.realpath(t)
            lst = Path(t) / "pl.txt"
            lst.write_text("# only a comment\n")
            with self.assertRaisesRegex(ep.PatchRefused, "is empty"):
                ep.load_protected(lst)
            lst.write_text("relative/path\n")
            with self.assertRaisesRegex(ep.PatchRefused, "not an absolute path"):
                ep.load_protected(lst)
            area, held = f"{t}/area", f"{t}/area/held.npz"
            os.makedirs(area)
            Path(held).write_bytes(b"h")
            lst.write_text(f"{held}\n{t}/bankdir\n")
            pl = ep.load_protected(lst)
            for out in (held, f"{t}/bankdir/x.npy", f"{t}/area/sibling.npz", f"{t}/area/deep/er/x.npz", t,
                        f"{t}/out/../area/x.npz", f"{t}/out/./x.npz"):
                with self.assertRaises(ep.PatchRefused, msg=out):
                    ep.refuse_protected(pl, outputs=(out,))
            for inp in (held, f"{t}/bankdir/omni.root"):
                with self.assertRaises(ep.PatchRefused, msg=inp):
                    ep.refuse_protected(pl, inputs=(inp,))
            ep.refuse_protected(pl, outputs=(f"{t}/out/new.npz", f"{t}/bankdir-sibling/x.npz"), inputs=(f"{t}/omni.root",))
            # a listed entry is resolved from its raw text: '..' after a symlinked component (read 2, R2-C)
            os.makedirs(f"{t}/vault/session/sub")
            os.symlink(f"{t}/vault/session/sub", f"{t}/alias")
            lst2 = Path(t) / "pl2.txt"
            lst2.write_text(f"{t}/alias/../hold\n")
            with self.assertRaisesRegex(ep.PatchRefused, "under"):
                ep.refuse_protected(ep.load_protected(lst2), outputs=(f"{t}/vault/session/hold/new.npz",))
            # a ROOT input that is the same inode as a listed file (a hard link elsewhere) (R2-E)
            os.link(held, f"{t}/alias_of_held.root")
            with self.assertRaisesRegex(ep.PatchRefused, "same file as a protected path"):
                ep.refuse_protected(pl, inputs=(f"{t}/alias_of_held.root",))
            os.makedirs(f"{t}/bankdir", exist_ok=True)
            os.symlink(f"{t}/bankdir", f"{t}/via")            # a harmless-looking path that lands in a protected dir
            with self.assertRaisesRegex(ep.PatchRefused, "under"):
                ep.refuse_protected(pl, outputs=(f"{t}/via/new.npz",))
            with self.assertRaisesRegex(ep.PatchRefused, "ROOT-opened input"):
                ep.refuse_protected(pl, inputs=(f"{t}/via/omni.root",))

    def test_reads_are_per_invocation(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "d.npz"
            np.savez(d, a=np.zeros(1))
            for _ in range(2):
                self.assertEqual(ep.main(with_pins(["check", "--target-mev", str(ep.V1), str(d)], t)), 0)
            self.assertEqual(len(ep.READS), 2)                  # one invocation's reads: its pins file, then d
            self.assertEqual(ep.READS[1]["path"], str(d))

    def test_atime_changes_are_reported_on_stdout(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "d.npz"
            np.savez(d, a=np.zeros(1))
            real, calls = ep.lstat4, {"n": 0}

            def later(path):
                calls["n"] += 1
                r = real(path)
                return dict(r, atime_ns=r["atime_ns"] + 10**9) if calls["n"] == 4 else r   # 1, 2: the pins file
            ep.lstat4 = later
            try:
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    rc = ep.main(with_pins(["check", "--target-mev", str(ep.V1), str(d)], t))
            finally:
                ep.lstat4 = real
            self.assertEqual(rc, 0)
            self.assertIn(str(d), json.loads(out.getvalue())["atime_changed"])   # (macOS moves the pins file's too)

    def test_the_npip_record(self):
        import hashlib
        import eavail139_patch as ep
        r = ep.npip_record([0, 2, 1])
        self.assertEqual(r, {"sha256": hashlib.sha256(np.array([0, 2, 1], "<i8").tobytes()).hexdigest(), "n": 3,
                             "dtype": "<i8"})

    def test_the_cli_requires_the_protected_list_and_the_free_space(self):
        import contextlib
        import eavail139_patch as ep
        base = {"npz": ["--dump", "d", "--omnifile", "o", "--rows", "current", "--out", "x", "--pins", "p"],
                "detector": ["--detector-dir", "d", "--omnifile", "o", "--npz-v1", "a", "--npz-v2", "b", "--out-dir", "x",
                             "--require-free-bytes", "1", "--pins", "p"],
                "bank": ["--bankdir", "d", "--omnifile", "o", "--out-dir", "x", "--require-free-bytes", "1", "--pins", "p"],
                "copy": ["--src", "s", "--dst", "x", "--sha256", "0" * 64]}
        for mode, args in base.items():
            with self.assertRaises(SystemExit, msg=mode), contextlib.redirect_stderr(io.StringIO()):
                ep.main([mode, *args])
        for mode in ("detector", "bank"):
            args = [a for a in base[mode] if a not in ("--require-free-bytes", "1")] + ["--protected-list", "p"]
            with self.assertRaises(SystemExit, msg=mode), contextlib.redirect_stderr(io.StringIO()):
                ep.main([mode, *args])

    # ------------------------------------------------------------------ read 2's fixes (codex-school, Grok)
    def protected_file(self, t):
        lst = Path(t) / "pl.txt"
        lst.write_text(f"{t}/elsewhere/held.npz\n")
        return lst

    def test_a_size_only_change_between_the_lstat_and_the_open_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "z.bin"
            f.write_bytes(b"t" * 20)
            real, hit = ep.os.open, {"n": 0}

            def grow_then_open(path, flags, *rest):
                if not hit["n"] and str(path) == str(f):
                    hit["n"] = 1
                    with open(f, "ab") as fh:
                        fh.write(b"u")
                return real(path, flags, *rest)
            ep.os.open = grow_then_open
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "changed between its lstat and its open"):
                    ep.read_noatime(f)
            finally:
                ep.os.open = real

    def test_a_ctime_only_change_after_the_last_fstat_refuses(self):
        """A chmod moves only ctime; in the window after the fd's last fstat, only the closing ctime key sees it."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "k.bin"
            f.write_bytes(b"v" * 12)
            time.sleep(0.05)
            real = ep.os.close

            def close(fd):
                os.chmod(f, os.stat(f).st_mode)
                return real(fd)
            ep.os.close = close
            try:
                with self.assertRaisesRegex(ep.PatchRefused, r"ctime_ns changed during the read \("):
                    ep.read_noatime(f)
            finally:
                ep.os.close = real

    def test_an_unobserved_atime_is_none_not_true(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "gone.bin"
            f.write_bytes(b"w" * 8)
            real = ep.os.close

            def close(fd):
                os.unlink(f)
                return real(fd)
            ep.os.close = close
            n0 = len(ep.READS)
            try:
                with self.assertRaises(ep.PatchRefused):
                    ep.read_noatime(f)
            finally:
                ep.os.close = real
            self.assertIsNone(ep.READS[n0]["atime_changed"])

    def test_a_failed_fstat_after_the_exclusive_create_removes_nothing(self):
        """Read 3, R3-I: if the new fd's first fstat fails, the name cannot be tied to it, so nothing is removed."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            src, dst = Path(t) / "s.bin", Path(t) / "d.bin"
            src.write_bytes(b"x" * 8)
            real, hit = ep.os.fstat, {"n": 0}

            def boom(fd):
                if not hit["n"]:
                    hit["n"] = 1
                    raise OSError(5, "fstat failed")
                return real(fd)
            ep.os.fstat = boom
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "fstat failed.*left in place, not removed"):
                    ep.copy_noatime(src, dst)
            finally:
                ep.os.fstat = real
            self.assertTrue(dst.exists())

    def test_a_second_link_to_the_copy_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            src, dst, extra = Path(t) / "s.bin", Path(t) / "d.bin", Path(t) / "extra.bin"
            src.write_bytes(b"y" * 8)
            real = ep.os.fsync

            def link(fd):
                os.link(dst, extra)
                return real(fd)
            ep.os.fsync = link
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "no longer the one file this copy wrote"):
                    ep.copy_noatime(src, dst)
            finally:
                ep.os.fsync = real

    def test_the_re_hash_never_opens_the_destination_by_path(self):
        """A symlink to the source planted at fsync must not be followed by the re-hash (it reads the same fd)."""
        import builtins
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            src, dst = Path(t) / "s.bin", Path(t) / "d.bin"
            src.write_bytes(b"z" * 8)
            real_open, real_fsync, opened = builtins.open, ep.os.fsync, []

            def spy(file, *a, **k):
                opened.append(str(file))
                return real_open(file, *a, **k)

            def plant(fd):
                os.unlink(dst)
                os.symlink(src, dst)
                return real_fsync(fd)
            builtins.open, ep.os.fsync = spy, plant
            try:
                with self.assertRaises(ep.PatchRefused):
                    ep.copy_noatime(src, dst)
            finally:
                builtins.open, ep.os.fsync = real_open, real_fsync
            self.assertNotIn(str(dst), opened)
            self.assertTrue(dst.is_symlink())          # cleanup removes only the inode it created (R4-11)

    def test_c_null_checks_dtype_even_at_equal_value_and_bytes(self):
        import eavail139_patch as ep
        with self.assertRaisesRegex(ep.CNullRefused, "dtype"):
            ep.same("d", np.zeros(1, np.int64), np.zeros(1, np.float64))

    def test_a_pickled_npy_is_never_loaded(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "obj.npy"
            np.save(f, np.array([{"a": 1}], dtype=object), allow_pickle=True)
            with self.assertRaises(ValueError):
                ep.load_npy(f)

    def copy_main(self, t, **hooks):
        """copy mode in process (stand-in O_NOATIME), with optional hooks on the module."""
        import eavail139_patch as ep
        src = Path(t) / "src.npz"
        np.savez(src, a=np.arange(3))
        want = __import__("hashlib").sha256(src.read_bytes()).hexdigest()
        dst = Path(t) / "out" / "c.npz"
        saved = {k: getattr(ep, k) if hasattr(ep, k) else getattr(ep.os, k) for k in hooks}
        for k, v in hooks.items():
            setattr(ep if hasattr(ep, k) else ep.os, k, v)
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                rc = ep.main(["copy", "--src", str(src), "--dst", str(dst), "--sha256", want,
                              "--protected-list", str(self.protected_file(t))])
        finally:
            for k, v in saved.items():
                setattr(ep if hasattr(ep, k) else ep.os, k, v)
        return rc, dst, Path(str(dst) + ".eavail139.json"), err.getvalue()

    def test_a_copy_in_a_new_directory_under_a_retargeted_parent_refuses_before_the_mkdir(self):
        """Run 9 (the director, 12-01): copy mode's dst.parent.mkdir(parents=True) is not a write_new, so only the
        fence just before it stops a directory being created under a protected path when a parent of --dst is
        retargeted after the first check."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src.npz"
            np.savez(src, a=np.arange(3))
            want = __import__("hashlib").sha256(src.read_bytes()).hexdigest()
            prot = Path(t) / "listed_dir"
            prot.mkdir()
            (prot / "held.npz").write_bytes(b"PROTECTED BYTES")
            lst = Path(t) / "pl_dir.txt"
            lst.write_text(f"{prot}\n")
            clean, via = Path(t) / "clean", Path(t) / "via"
            clean.mkdir()
            via.symlink_to(clean)
            dst = via / "new_sub" / "c.npz"
            real, st = ep.refuse_protected, {"n": 0}

            def retarget_after_the_first_check(*a, real=real, st=st, **k):
                r = real(*a, **k)
                if not st["n"]:
                    st["n"] = 1
                    os.unlink(via)
                    os.symlink(prot, via)
                return r
            ep.refuse_protected = retarget_after_the_first_check
            try:
                with contextlib.redirect_stdout(io.StringIO()) as so, contextlib.redirect_stderr(io.StringIO()) as err:
                    rc = ep.main(["copy", "--src", str(src), "--dst", str(dst), "--sha256", want,
                                  "--protected-list", str(lst)])
            finally:
                ep.refuse_protected = real
            self.assertEqual(st["n"], 1)
            self.assertEqual(rc, 3, so.getvalue() + err.getvalue())
            self.assertRegex(so.getvalue() + err.getvalue(), "at, under or above the protected path|in the directory that holds")
            self.assertEqual(sorted(os.listdir(prot)), ["held.npz"])
            self.assertEqual((prot / "held.npz").read_bytes(), b"PROTECTED BYTES")

    def test_the_receipt_is_renamed_before_the_payload(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real, order = ep.os.rename, []

            def spy(a, b):
                order.append(Path(b).name)
                return real(a, b)
            rc, dst, rec, _ = self.copy_main(t, rename=spy)
            self.assertEqual(rc, 0)
            self.assertEqual(order, [rec.name, dst.name])

    def test_a_failed_payload_rename_takes_the_receipt_back(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real, calls = ep.os.rename, {"n": 0}

            def fail_second(a, b):
                calls["n"] += 1
                if calls["n"] == 2:
                    raise OSError(5, "rename failed")
                return real(a, b)
            rc, dst, rec, err = self.copy_main(t, rename=fail_second)
            self.assertEqual(rc, 3)
            self.assertFalse(dst.exists() or rec.exists())
            self.assertTrue(ep.partial(rec).exists())
            self.assertNotIn("rollback left", err)          # the payload never moved: nothing to take back (R4-8)

    def test_a_staged_copy_substituted_before_publication_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real, real_rename, renames = ep.write_receipt, ep.os.rename, []

            def swap(out_json, body):
                staged = ep.partial(Path(body["dst"]))
                os.unlink(staged)
                staged.write_bytes(b"other bytes")
                return real(out_json, body)

            def spy(a, b):
                renames.append(b)
                return real_rename(a, b)
            rc, dst, rec, err = self.copy_main(t, write_receipt=swap, rename=spy)
            self.assertEqual(rc, 3)
            self.assertIn("no longer the one file this copy wrote", err)
            self.assertFalse(dst.exists() or rec.exists())
            self.assertEqual(renames, [])               # refused before anything was published

    def test_a_staged_copy_rewritten_in_place_refuses(self):
        """Same inode, other bytes: the identity includes size and mtime, not only the inode."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real = ep.write_receipt

            def append(out_json, body):
                with open(ep.partial(Path(body["dst"])), "ab") as fh:
                    fh.write(b"appended")
                return real(out_json, body)
            rc, dst, rec, err = self.copy_main(t, write_receipt=append)
            self.assertEqual(rc, 3)
            self.assertIn("no longer the one file this copy wrote", err)
            self.assertFalse(dst.exists() or rec.exists())

    def test_a_copy_substituted_just_after_its_rename_is_taken_back(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real, calls = ep.os.rename, {"n": 0}

            def swap_after(a, b):
                calls["n"] += 1
                r = real(a, b)
                if calls["n"] == 2:
                    os.unlink(b)
                    Path(b).write_bytes(b"other")
                return r
            rc, dst, rec, err = self.copy_main(t, rename=swap_after)
            self.assertEqual(rc, 3)
            self.assertIn("no longer the one file this copy wrote", err)
            self.assertFalse(dst.exists() or rec.exists())

    def test_a_refusal_reports_atime_changes_on_stderr(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "d.npz"
            np.savez(d, a=np.zeros(1))
            real, calls = ep.lstat4, {"n": 0}

            def later(path):
                calls["n"] += 1
                r = real(path)
                return dict(r, atime_ns=r["atime_ns"] + 10**9) if calls["n"] == 4 else r   # 1, 2: the pins file
            ep.lstat4 = later
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                    rc = ep.main(with_pins(["check", "--target-mev", str(ep.V2), str(d)], t))
            finally:
                ep.lstat4 = real
            self.assertEqual(rc, 3)
            self.assertIn("[ATIME]", err.getvalue())
            self.assertIn(str(d), err.getvalue())

    def fake_root(self, zombie=False, close_raises=False):
        import types
        closed = []

        class F:
            def IsZombie(self):
                return zombie

            def __bool__(self):
                return True

            def Close(self):
                closed.append(1)
                if close_raises:
                    raise OSError(5, "close failed")
        mod = types.ModuleType("ROOT")
        mod.TFile = types.SimpleNamespace(Open=lambda path, mode: F())
        return mod, closed

    def with_fake_root(self, mod, fn, protected=("/nonexistent-eavail139-protected/held.npz",)):
        """A stand-in ROOT; open_source needs this invocation's protected list (read 3, R3-A), so one is set."""
        import eavail139_patch as ep
        ep._FENCE.clear()
        if protected is not None:
            ep._FENCE["protected"] = list(protected)
        saved_root, saved_loop = sys.modules.get("ROOT"), ep.epm.loop_mass_from_tfile
        sys.modules["ROOT"] = mod
        ep.epm.loop_mass_from_tfile = lambda f, mtime: ep.V1
        try:
            return fn()
        finally:
            ep.epm.loop_mass_from_tfile = saved_loop
            if saved_root is None:
                sys.modules.pop("ROOT", None)
            else:
                sys.modules["ROOT"] = saved_root

    def test_a_source_is_closed_and_bracketed_when_its_block_raises(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "omni.root"
            f.write_bytes(b"r" * 8)
            mod, closed = self.fake_root()

            def run_block():
                with ep.source(f):
                    raise ValueError("a reader failed")
            n0 = len(ep.READS)
            with self.assertRaises(ValueError):
                self.with_fake_root(mod, run_block)
            self.assertEqual(closed, [1])
            self.assertIn("after", ep.READS[n0])

    def test_a_zombie_source_is_closed_and_bracketed(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "omni.root"
            f.write_bytes(b"r" * 8)
            mod, closed = self.fake_root(zombie=True)
            n0 = len(ep.READS)
            with self.assertRaisesRegex(ep.PatchRefused, "cannot open"):
                self.with_fake_root(mod, lambda: ep.open_source(f))
            self.assertEqual(closed, [1])
            self.assertIn("after", ep.READS[n0])

    def test_a_close_that_raises_still_takes_the_closing_lstat(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "omni.root"
            f.write_bytes(b"r" * 8)
            mod, closed = self.fake_root(close_raises=True)

            def run_block():
                with ep.source(f):
                    pass
            n0 = len(ep.READS)
            with self.assertRaises(OSError):
                self.with_fake_root(mod, run_block)
            self.assertIn("ino", ep.READS[n0]["after"])

    def test_a_source_with_two_links_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "omni.root"
            f.write_bytes(b"r" * 8)
            os.link(f, Path(t) / "alias.root")
            mod, _ = self.fake_root()
            with self.assertRaisesRegex(ep.PatchRefused, "has 2 links"):
                self.with_fake_root(mod, lambda: ep.open_source(f))

    # ------------------------------------------------------------------ read 3's fixes (codex-school, Grok)
    def test_open_source_fences_a_listed_file_moved_onto_the_omnifile_path(self):
        """R3-A (Grok 1): the fence is checked again at open_source's lstat, with the inodes the list first named."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            t = os.path.realpath(t)
            os.makedirs(f"{t}/vault")
            held, omni = Path(f"{t}/vault/held.root"), Path(f"{t}/omni.root")
            held.write_bytes(b"p" * 8)
            omni.write_bytes(b"r" * 8)
            mod, closed = self.fake_root()

            def run_it():
                ep.refuse_protected([str(held)], inputs=(str(omni),))     # passes: a clean one-link file
                os.replace(held, omni)                                      # a listed file mv'd onto the path
                return ep.open_source(omni)
            with self.assertRaisesRegex(ep.PatchRefused, "same file as a protected path"):
                self.with_fake_root(mod, run_it, protected=None)
            self.assertEqual(closed, [])

    def test_open_source_fences_a_parent_retargeted_into_a_listed_directory(self):
        """R3-A (codex 4): a parent symlink retargeted before open_source's lstat is seen by the resolved form."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            t = os.path.realpath(t)
            os.makedirs(f"{t}/clean")
            os.makedirs(f"{t}/vault")
            Path(f"{t}/clean/omni.root").write_bytes(b"r" * 8)
            Path(f"{t}/vault/omni.root").write_bytes(b"s" * 8)
            os.symlink(f"{t}/clean", f"{t}/via")
            mod, closed = self.fake_root()

            def run_it():
                ep.refuse_protected([f"{t}/vault"], inputs=(f"{t}/via/omni.root",))
                os.unlink(f"{t}/via")
                os.symlink(f"{t}/vault", f"{t}/via")
                return ep.open_source(Path(f"{t}/via/omni.root"))
            with self.assertRaisesRegex(ep.PatchRefused, "a ROOT-opened input at or under the protected path"):
                self.with_fake_root(mod, run_it, protected=None)
            self.assertEqual(closed, [])

    def test_open_source_refuses_a_path_replaced_between_its_lstats(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "omni.root"
            f.write_bytes(b"r" * 8)
            real = ep.lstat4

            def swap(path):
                r = real(path)
                new = Path(str(path) + ".new")
                new.write_bytes(b"x" * 8)
                os.replace(new, path)
                return r
            mod, _ = self.fake_root()
            ep.lstat4 = swap
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "changed between its lstats"):
                    self.with_fake_root(mod, lambda: ep.open_source(f))
            finally:
                ep.lstat4 = real

    def test_open_source_needs_a_protected_list(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "omni.root"
            f.write_bytes(b"r" * 8)
            mod, closed = self.fake_root()
            with self.assertRaisesRegex(ep.PatchRefused, "no protected list is loaded"):
                self.with_fake_root(mod, lambda: ep.open_source(f), protected=None)
            self.assertEqual(closed, [])

    def test_the_output_fence_is_checked_again_before_a_write(self):
        """R3-B (codex 4): a parent retargeted after the first check is seen by fence_outputs."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            t = os.path.realpath(t)
            os.makedirs(f"{t}/clean")
            os.makedirs(f"{t}/vault")
            os.symlink(f"{t}/clean", f"{t}/via")
            ep.refuse_protected([f"{t}/vault"], outputs=(f"{t}/via/x.npz",))
            os.unlink(f"{t}/via")
            os.symlink(f"{t}/vault", f"{t}/via")
            with self.assertRaisesRegex(ep.PatchRefused, "at, under or above the protected path"):
                ep.fence_outputs(f"{t}/via/x.npz")
            ep._FENCE.clear()
            with self.assertRaisesRegex(ep.PatchRefused, "no protected list is loaded"):
                ep.fence_outputs(f"{t}/x.npz")

    def test_publish_checks_the_output_fence_again(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            t = os.path.realpath(t)
            os.makedirs(f"{t}/clean")
            os.makedirs(f"{t}/vault")
            os.symlink(f"{t}/clean", f"{t}/via")
            src = Path(t) / "src.npz"
            np.savez(src, a=np.arange(3))
            want = __import__("hashlib").sha256(src.read_bytes()).hexdigest()
            lst = Path(t) / "pl.txt"
            lst.write_text(f"{t}/vault\n")
            real = ep.write_receipt

            def retarget(out_json, body):
                r = real(out_json, body)
                os.unlink(f"{t}/via")
                os.symlink(f"{t}/vault", f"{t}/via")
                return r
            ep.write_receipt = retarget
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                    rc = ep.main(["copy", "--src", str(src), "--dst", f"{t}/via/c.npz", "--sha256", want,
                                  "--protected-list", str(lst)])
            finally:
                ep.write_receipt = real
            self.assertEqual(rc, 5)                                   # its own exit code (the director, read 4)
            self.assertIn("at, under or above the protected path", err.getvalue())
            self.assertIn("the staged outputs were left in place", err.getvalue())      # R4-1
            self.assertIn(f"[LEFT-IN-PLACE] {t}/via/c.npz.eavail139-partial", err.getvalue())
            self.assertIn("[COV2D] a possible condition-(b) event", err.getvalue())
            self.assertEqual(os.listdir(f"{t}/vault"), [])

    def test_a_new_output_that_grows_after_its_re_hash_reached_eof_refuses(self):
        """R3-C (codex 2): the identity is taken before the re-read and must hold after it."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "new.bin"
            real, hit = ep.os.read, {"n": 0}

            def read(fd, n):
                b = real(fd, n)
                if not b and not hit["n"]:
                    hit["n"] = 1
                    with open(dst, "ab") as fh:
                        fh.write(b"late")
                return b
            ep.os.read = read
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "changed while it was re-hashed"):
                    ep.write_new(dst, ep._writer(lambda fh: fh.write(b"abc")))
            finally:
                ep.os.read = real
            self.assertFalse(dst.exists())

    def flip_keep_mtime(self, path):
        """Rewrite one byte in place, the length kept and the mtime set back (only ctime can show it)."""
        st = os.stat(path)
        time.sleep(0.05)
        with open(path, "r+b") as fh:
            b = fh.read(1)
            fh.seek(0)
            fh.write(bytes([b[0] ^ 1]))
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))

    def test_a_staged_copy_rewritten_with_its_mtime_restored_refuses(self):
        """R3-C (Grok 2): ctime is part of the identity before a rename."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real = ep.write_receipt

            def flip(out_json, body):
                self.flip_keep_mtime(ep.partial(Path(body["dst"])))
                return real(out_json, body)
            rc, dst, rec, err = self.copy_main(t, write_receipt=flip)
            self.assertEqual(rc, 3)
            self.assertIn("no longer the one file this copy wrote", err)
            self.assertFalse(dst.exists() or rec.exists())

    def test_a_copy_rewritten_after_its_rename_with_its_mtime_restored_is_taken_back(self):
        """R3-C: after a rename only the re-hash can see a same-size rewrite with its mtime set back."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real, calls = ep.os.rename, {"n": 0}

            def rewrite_after(a, b):
                calls["n"] += 1
                r = real(a, b)
                if calls["n"] == 2:
                    self.flip_keep_mtime(b)
                return r
            rc, dst, rec, err = self.copy_main(t, rename=rewrite_after)
            self.assertEqual(rc, 3)
            self.assertIn("the published bytes are not the receipt's", err)
            self.assertFalse(dst.exists() or rec.exists())

    def test_a_receipt_rewritten_during_the_payload_rename_is_seen(self):
        """R3-D (codex 3): every output is checked after the LAST rename, the receipt included."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real, calls = ep.os.rename, {"n": 0}

            def rewrite_receipt(a, b):
                calls["n"] += 1
                if calls["n"] == 2:
                    self.flip_keep_mtime(Path(str(b) + ".eavail139.json"))
                return real(a, b)
            rc, dst, rec, err = self.copy_main(t, rename=rewrite_receipt)
            self.assertEqual(rc, 3)
            self.assertIn("the published bytes are not the receipt's", err)
            self.assertFalse(dst.exists() or rec.exists())

    def test_the_protected_list_rules_after_read_3(self):
        """R3-E (codex 5, Grok 5, 6): a listed symlink, its target's directory and inode, and "/"."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            t = os.path.realpath(t)
            os.makedirs(f"{t}/vault/data")
            os.makedirs(f"{t}/list")
            target = f"{t}/vault/data/secret.root"
            Path(target).write_bytes(b"s")
            os.symlink(target, f"{t}/list/alias")
            pl = [f"{t}/list/alias"]
            for out in (f"{t}/vault/data/out.npz", f"{t}/vault/data/sub/out.npz", f"{t}/list/out.npz"):
                with self.assertRaises(ep.PatchRefused, msg=out):
                    ep.refuse_protected(pl, outputs=(out,))
            os.link(target, f"{t}/other.root")              # another name for the listed link's target
            with self.assertRaisesRegex(ep.PatchRefused, "same file as a protected path"):
                ep.refuse_protected(pl, inputs=(f"{t}/other.root",))
            # a listed directory reached through a link: at, under and above its target only, not its siblings
            # (the link itself fails closed as a file, so it sits in a directory of its own here)
            os.makedirs(f"{t}/real/dir")
            os.makedirs(f"{t}/links")
            os.symlink(f"{t}/real/dir", f"{t}/links/dlink")
            ep.refuse_protected([f"{t}/links/dlink"], outputs=(f"{t}/real/sibling.npz",))
            for out in (f"{t}/real/dir/x.npz", f"{t}/links/x.npz"):
                with self.assertRaises(ep.PatchRefused, msg=out):
                    ep.refuse_protected([f"{t}/links/dlink"], outputs=(out,))
            self.assertTrue(ep._under("/tmp/x.npz", "/"))
            self.assertFalse(ep._under("/tmpx", "/tmp"))
            with self.assertRaisesRegex(ep.PatchRefused, "at, under or above"):
                ep.refuse_protected(["/"], outputs=("/tmp/x.npz",))
            real = ep._is_file
            ep._is_file = lambda q: q == "/held-eavail139-test.npz"      # a listed file in "/" (not made for real)
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "in the directory that holds"):
                    ep.refuse_protected(["/held-eavail139-test.npz"], outputs=("/tmp/x.npz",))
            finally:
                ep._is_file = real

    def test_a_symlink_planted_at_each_staged_name_never_writes_through(self):
        """R3-F (codex 6; the director: every staged name, the target byte-identical afterwards)."""
        import eavail139_patch as ep
        for which in ("payload", "receipt"):
            with tempfile.TemporaryDirectory() as t:
                protected = Path(t) / "elsewhere" / "held.npz"
                protected.parent.mkdir()
                protected.write_bytes(b"PROTECTED BYTES")
                real, st = ep.fence_outputs, {"n": 0}

                def plant(*paths, real=real, st=st, t=t, which=which, protected=protected):
                    r = real(*paths)
                    if not st["n"]:
                        st["n"] = 1
                        dst = Path(t) / "out" / "c.npz"
                        dst.parent.mkdir(exist_ok=True)
                        name = ep.partial(dst) if which == "payload" else ep.partial(Path(str(dst) + ".eavail139.json"))
                        os.symlink(protected, name)
                    return r
                rc, dst, rec, err = self.copy_main(t, fence_outputs=plant)
                self.assertEqual(st["n"], 1, which)
                self.assertEqual(rc, 3, which + err)
                self.assertEqual(protected.read_bytes(), b"PROTECTED BYTES", which)
                self.assertFalse(dst.exists() or rec.exists(), which)

    def test_a_rollback_never_renames_onto_a_taken_staged_name(self):
        """R3-G (codex 7)."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real, calls = ep.os.rename, {"n": 0}

            def fail_second(a, b):
                calls["n"] += 1
                if calls["n"] == 2:
                    Path(str(b) + ".eavail139.json.eavail139-partial").write_bytes(b"someone else")
                    raise OSError(5, "rename failed")
                return real(a, b)
            rc, dst, rec, err = self.copy_main(t, rename=fail_second)
            self.assertEqual(rc, 3)
            self.assertIn("AND the rollback left these at their final paths", err)
            self.assertTrue(rec.exists())
            self.assertEqual(ep.partial(rec).read_bytes(), b"someone else")

    def test_a_failed_rollback_rename_is_named(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real, calls = ep.os.rename, {"n": 0}

            def fail(a, b):
                calls["n"] += 1
                if calls["n"] in (2, 3):
                    raise OSError(5, "rename failed")
                return real(a, b)
            rc, dst, rec, err = self.copy_main(t, rename=fail)
            self.assertEqual(rc, 3)
            self.assertIn("AND the rollback left these at their final paths", err)
            self.assertTrue(rec.exists())

    def test_a_reader_error_is_not_masked_by_a_failing_close(self):
        """R3-H (codex 8)."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "omni.root"
            f.write_bytes(b"r" * 8)
            mod, _ = self.fake_root(close_raises=True)

            def run_block():
                with ep.source(f):
                    raise ValueError("a reader failed")
            n0 = len(ep.READS)
            with self.assertRaisesRegex(ValueError, "a reader failed"):
                self.with_fake_root(mod, run_block)
            self.assertIn("close_error", ep.READS[n0])
            self.assertIn("error", ep.READS[n0])

    def test_a_zombie_whose_close_fails_still_refuses_as_cannot_open(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "omni.root"
            f.write_bytes(b"r" * 8)
            mod, _ = self.fake_root(zombie=True, close_raises=True)
            n0 = len(ep.READS)
            with self.assertRaisesRegex(ep.PatchRefused, "cannot open"):
                self.with_fake_root(mod, lambda: ep.open_source(f))
            self.assertIn("close_error", ep.READS[n0])

    def test_every_exit_reports_atime(self):
        """R3-H: an exception that is not a refusal still reports the atime rows."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "garbage.npz"
            d.write_bytes(b"not an npz")
            real, calls = ep.lstat4, {"n": 0}

            def later(path):
                calls["n"] += 1
                r = real(path)
                return dict(r, atime_ns=r["atime_ns"] + 10**9) if calls["n"] == 2 else r
            ep.lstat4 = later
            try:
                with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(Exception):
                    ep.main(with_pins(["size", "--v1", str(d), "--v2", str(d)], t))
            finally:
                ep.lstat4 = real
            self.assertIn("[ATIME]", err.getvalue())

    def test_a_close_that_raises_after_the_re_hash_removes_the_new_file(self):
        """R3-I (codex 9)."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "new.bin"
            real_open, real_close, fds = ep.os.open, ep.os.close, []

            def op(path, flags, *rest, **kw):
                fd = real_open(path, flags, *rest, **kw)
                if str(path) == str(dst):
                    fds.append(fd)
                return fd

            def cl(fd):
                real_close(fd)
                if fds and fd == fds[0]:
                    raise OSError(5, "close failed")
            ep.os.open, ep.os.close = op, cl
            try:
                with self.assertRaisesRegex(OSError, "close failed"):
                    ep.write_new(dst, ep._writer(lambda fh: fh.write(b"abc")))
            finally:
                ep.os.open, ep.os.close = real_open, real_close
            self.assertFalse(dst.exists())

    def test_a_dot_component_in_an_output_argument_refuses(self):
        """R3-J (codex 10): checked on the argument's raw text."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src.npz"
            np.savez(src, a=np.arange(3))
            want = __import__("hashlib").sha256(src.read_bytes()).hexdigest()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                rc = ep.main(["copy", "--src", str(src), "--dst", f"{t}/out/./c.npz", "--sha256", want,
                              "--protected-list", str(self.protected_file(t))])
            self.assertEqual(rc, 3)
            self.assertIn("may not contain '.' or '..'", err.getvalue())
            self.assertFalse((Path(t) / "out" / "c.npz").exists())

    def test_the_bank_listing_goes_through_an_o_noatime_directory_fd(self):
        """R3-L (codex 12)."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "bank"
            d.mkdir()
            (d / "b.npz").write_bytes(b"b")
            (d / "a.npz").write_bytes(b"a")
            real, seen = ep.os.open, []

            def spy(path, flags, *rest, **kw):
                seen.append((str(path), flags))
                return real(path, flags, *rest, **kw)
            n0 = len(ep.READS)
            ep.os.open = spy
            try:
                names = ep.list_noatime(d)
            finally:
                ep.os.open = real
            self.assertEqual(names, ["a.npz", "b.npz"])
            self.assertEqual(seen, [(str(d), ep.noatime_flags() | os.O_DIRECTORY | os.O_NONBLOCK)])
            self.assertEqual(ep.READS[n0]["opener"], "O_NOATIME directory fd (listing)")
            self.assertIn("ino", ep.READS[n0]["after"])

    def test_a_directory_changed_during_its_listing_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "bank"
            d.mkdir()
            (d / "a.npz").write_bytes(b"a")
            time.sleep(0.05)
            real = ep.os.listdir

            def add(fd):
                r = real(fd)
                (d / "late.npz").write_bytes(b"l")
                return r
            ep.os.listdir = add
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "changed during the listing"):
                    ep.list_noatime(d)
            finally:
                ep.os.listdir = real

    def test_the_listing_fd_changed_with_the_closing_lstat_unchanged_refuses(self):
        """Run 9's P_LIST_FD_AFTER_OFF (12-01): the fd's own fstat after the listing is checked independently of the
        closing lstat. The closing lstat is stubbed to report the opening state, so only the fd check can see the
        change."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "bank"
            d.mkdir()
            (d / "a.npz").write_bytes(b"a")
            time.sleep(0.05)
            real_ls, real_l4, calls = ep.os.listdir, ep.lstat4, {"n": 0}
            first = {}

            def add(fd):
                r = real_ls(fd)
                (d / "late.npz").write_bytes(b"l")
                return r

            def same_as_before(path):
                calls["n"] += 1
                if calls["n"] == 1:
                    first.update(real_l4(path))
                    return dict(first)
                return dict(first)
            ep.os.listdir, ep.lstat4 = add, same_as_before
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "changed during the listing \\(its open directory\\)"):
                    ep.list_noatime(d)
            finally:
                ep.os.listdir, ep.lstat4 = real_ls, real_l4
            self.assertGreaterEqual(calls["n"], 1)

    def test_a_refused_directory_open_stops(self):
        import eavail139_patch as ep
        real = ep.os.open

        def deny(*a, **k):
            raise PermissionError(1, "Operation not permitted")
        with tempfile.TemporaryDirectory() as t:
            ep.os.open = deny
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "directory open was refused"):
                    ep.list_noatime(t)
            finally:
                ep.os.open = real

    def test_a_final_path_created_during_the_receipt_refuses(self):
        """R3-M (codex 13): publish's own existence check, just before the renames."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real = ep.write_receipt

            def create(out_json, body):
                r = real(out_json, body)
                Path(body["dst"]).write_bytes(b"someone else's")
                return r
            rc, dst, rec, err = self.copy_main(t, write_receipt=create)
            self.assertEqual(rc, 3)
            self.assertIn("refusing to overwrite", err)
            self.assertEqual(dst.read_bytes(), b"someone else's")

    def test_an_io_error_after_an_atime_change_reports_it(self):
        """R3-M (Grok Q4): report_atime on the OSError path."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real, calls = ep.lstat4, {"n": 0}

            def later(path):
                calls["n"] += 1
                r = real(path)
                return dict(r, atime_ns=r["atime_ns"] + 10**9) if calls["n"] == 2 else r

            def boom(*a, **k):
                raise OSError(28, "No space left on device")
            rc, dst, rec, err = self.copy_main(t, lstat4=later, copy_noatime=boom)
            self.assertEqual(rc, 3)
            self.assertIn("I/O error", err)
            self.assertIn("[ATIME]", err)

    def test_a_size_only_difference_at_the_open_refuses(self):
        """R3-M (codex 13): the open-time size key, isolated by a stubbed before-lstat."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "s.bin"
            f.write_bytes(b"s" * 10)
            real, calls = ep.lstat4, {"n": 0}

            def bigger(path):
                calls["n"] += 1
                r = real(path)
                return dict(r, size=r["size"] + 1) if calls["n"] == 1 else r
            ep.lstat4 = bigger
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "changed between its lstat and its open"):
                    ep.read_noatime(f)
            finally:
                ep.lstat4 = real

    def test_an_mtime_only_difference_at_the_closing_lstat_refuses(self):
        """R3-M: the closing mtime key, isolated by a stubbed closing lstat."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "m.bin"
            f.write_bytes(b"m" * 10)
            real, calls = ep.lstat4, {"n": 0}

            def later(path):
                calls["n"] += 1
                r = real(path)
                return dict(r, mtime_ns=r["mtime_ns"] + 1) if calls["n"] == 2 else r
            ep.lstat4 = later
            try:
                with self.assertRaisesRegex(ep.PatchRefused, r"mtime_ns changed during the read \("):
                    ep.read_noatime(f)
            finally:
                ep.lstat4 = real

    # ------------------------------------------------------------------ read 4's fixes (the director's rulings)
    def alias_stat(self, alias, real_dir):
        """Make os.stat report ``alias`` as the directory ``real_dir`` (a bind mount, by inode), for this test."""
        import eavail139_patch as ep
        real = ep.os.stat
        target = real(real_dir)

        def fake(path, *a, **k):
            if os.path.normpath(str(path)) == os.path.normpath(str(alias)) and not a and not k:
                return target
            return real(path, *a, **k)
        ep.os.stat = fake
        self.addCleanup(setattr, ep.os, "stat", real)

    def test_the_inode_fence_sees_a_protected_directory_under_another_name(self):
        """R4-4: a listed directory, or the directory of a listed file, reached through a mount alias."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            t = os.path.realpath(t)
            for d in ("vault", "area", "alias", "alias2"):
                os.makedirs(f"{t}/{d}")
            Path(f"{t}/area/held.npz").write_bytes(b"h")
            Path(f"{t}/alias/omni.root").write_bytes(b"r")
            Path(f"{t}/alias2/omni.root").write_bytes(b"r")
            pl = [f"{t}/vault", f"{t}/area/held.npz"]
            ep.refuse_protected(pl, outputs=(f"{t}/alias/new.npz", f"{t}/alias2/new.npz"),
                                inputs=(f"{t}/alias/omni.root",))          # plain directories: allowed
            self.alias_stat(f"{t}/alias", f"{t}/vault")
            self.alias_stat(f"{t}/alias2", f"{t}/area")
            for out in (f"{t}/alias/new.npz", f"{t}/alias/sub/new.npz", f"{t}/alias2/new.npz"):
                with self.assertRaisesRegex(ep.PatchRefused, "inside a protected directory, by inode", msg=out):
                    ep.refuse_protected(pl, outputs=(out,))
            with self.assertRaisesRegex(ep.PatchRefused, "ROOT-opened input inside a protected directory, by inode"):
                ep.refuse_protected(pl, inputs=(f"{t}/alias/omni.root",))
            ep.refuse_protected(pl, inputs=(f"{t}/alias2/omni.root",))      # beside a listed file: an input may be
            os.rename(f"{t}/vault", f"{t}/vault.moved")        # the listed name is gone; its inode was kept
            self.alias_stat(f"{t}/alias", f"{t}/vault.moved")
            with self.assertRaisesRegex(ep.PatchRefused, "by inode"):
                ep.fence_input(f"{t}/alias/omni.root", None)

    def test_an_unclassifiable_listed_path_refuses(self):
        """R4-9: an lstat error other than absence is never taken as absent."""
        import eavail139_patch as ep
        real = ep.os.lstat

        def eio(path, *a, **k):
            if str(path) == "/eavail139-test/vault/held.npz":
                raise OSError(5, "Input/output error")
            return real(path, *a, **k)
        ep.os.lstat = eio
        try:
            with self.assertRaisesRegex(ep.PatchRefused, "cannot be checked"):
                ep.refuse_protected(["/eavail139-test/vault/held.npz"], outputs=("/eavail139-test/vault/copy.npz",))
        finally:
            ep.os.lstat = real

    def test_the_listing_fd_is_bound_to_its_opening_lstat(self):
        """R4-2: a directory replaced between the listing's lstat and its open refuses."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            d, other = Path(t) / "bank", Path(t) / "decoy"
            d.mkdir()
            other.mkdir()
            (d / "a.npz").write_bytes(b"a")
            (d / "b.npz").write_bytes(b"b")
            (other / "a.npz").write_bytes(b"a")
            real = ep.os.open

            def swap(path, flags, *rest, **kw):
                if str(path) == str(d):
                    os.rename(d, Path(t) / "bank.orig")
                    os.rename(other, d)
                return real(path, flags, *rest, **kw)
            ep.os.open = swap
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "the directory changed between its lstat and its open"):
                    ep.list_noatime(d)
            finally:
                ep.os.open = real

    def test_the_listings_closing_lstat_is_checked(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "bank"
            d.mkdir()
            real, calls = ep.lstat4, {"n": 0}

            def later(path):
                calls["n"] += 1
                r = real(path)
                return dict(r, mtime_ns=r["mtime_ns"] + 1) if calls["n"] == 2 else r
            ep.lstat4 = later
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "mtime_ns changed during the listing"):
                    ep.list_noatime(d)
            finally:
                ep.lstat4 = real

    def test_a_fifo_at_the_listing_path_never_blocks(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "fifo"
            os.mkfifo(f)
            with self.assertRaises(OSError):
                ep.list_noatime(f)

    def test_open_source_refuses_a_file_that_grows_between_its_lstats(self):
        """R4-3(a): the two lstats are compared in full, not only by inode."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "omni.root"
            f.write_bytes(b"r" * 8)
            real = ep.lstat4

            def grow(path):
                r = real(path)
                with open(path, "ab") as fh:
                    fh.write(b"x")
                return r
            mod, closed = self.fake_root()
            ep.lstat4 = grow
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "changed between its lstats"):
                    self.with_fake_root(mod, lambda: ep.open_source(f))
            finally:
                ep.lstat4 = real
            self.assertEqual(closed, [])

    def test_the_tools_own_code_is_never_read_through_a_link(self):
        """R4-6."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f, ln, hl = Path(t) / "code.py", Path(t) / "link.py", Path(t) / "hard.py"
            f.write_bytes(b"x = 1\n")
            self.assertEqual(ep.sha256_own(f), _sha(f))
            ln.symlink_to(f)
            with self.assertRaises(OSError):
                ep.sha256_own(ln)
            os.link(f, hl)
            with self.assertRaisesRegex(ep.PatchRefused, "regular file with one link"):
                ep.sha256_own(f)

    def test_an_npz_is_loaded_only_at_its_pin(self):
        """R4-5 (the director): the bytes read must equal the pin before np.load runs at all."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            z = Path(t) / "z.npz"
            np.savez(z, a=np.arange(3))
            real, calls = ep.np.load, []

            def spy(*a, **k):
                calls.append(1)
                return real(*a, **k)
            ep.np.load = spy
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "no --pins entry"):
                    ep.load_npz(z)
                ep.PINS[ep._pin_key(z)] = "0" * 64
                with self.assertRaisesRegex(ep.PatchRefused, "is not its pin"):
                    ep.load_npz(z)
                self.assertEqual(calls, [])
                pin(z)
                arr, digest = ep.load_npz(z)
                self.assertEqual(digest, _sha(z))
                self.assertEqual(len(calls), 1)
            finally:
                ep.np.load = real

    def test_the_pins_file_is_checked(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "pins.json"
            for text, msg in (("not json", "not JSON"), ("{}", "non-empty JSON object"),
                              ('{"rel/x.npz": "%s"}' % ("0" * 64), "absolute path"),
                              ('{"/x.npz": "ABC"}', "lowercase sha256")):
                f.write_text(text)
                with self.assertRaisesRegex(ep.PatchRefused, msg):
                    ep.load_pins(f)
            for mode in ("npz", "detector", "bank", "size", "check"):
                with self.assertRaises(SystemExit, msg=mode), contextlib.redirect_stderr(io.StringIO()) as err:
                    ep.main({"npz": ["npz", "--dump", "d", "--omnifile", "o", "--rows", "current", "--out", "x",
                                     "--protected-list", "p"],
                             "detector": ["detector", "--detector-dir", "d", "--omnifile", "o", "--npz-v1", "a",
                                          "--npz-v2", "b", "--out-dir", "x", "--require-free-bytes", "1",
                                          "--protected-list", "p"],
                             "bank": ["bank", "--bankdir", "d", "--omnifile", "o", "--out-dir", "x",
                                      "--require-free-bytes", "1", "--protected-list", "p"],
                             "size": ["size", "--v1", "a", "--v2", "b"],
                             "check": ["check", "--target-mev", "139.57", "a"]}[mode])
                self.assertIn("--pins", err.getvalue(), mode)

    def test_a_published_files_fd_keeps_its_full_identity_unless_renamed(self):
        """R4-7: inside a renamed directory a file is compared with ctime at the open too."""
        import types
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "x.bin"
            f.write_bytes(b"x" * 8)
            ident, digest = ep._ident(os.lstat(f)), _sha(f)
            ep.verify_published(f, ident, digest, renamed=False)
            real = ep.os.fstat

            def later_ctime(fd):
                st = real(fd)
                fields = {k: getattr(st, k) for k in dir(st) if k.startswith("st_")}
                fields["st_ctime_ns"] = st.st_ctime_ns + 1
                return types.SimpleNamespace(**fields)
            ep.os.fstat = later_ctime
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "no longer the one file"):
                    ep.verify_published(f, ident, digest, renamed=False)
                ep.verify_published(f, ident, digest, renamed=True)            # a renamed file: ctime may move
            finally:
                ep.os.fstat = real

    def test_a_published_file_substituted_between_its_lstat_and_its_open_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f, g = Path(t) / "x.bin", Path(t) / "x.new"
            f.write_bytes(b"x" * 8)
            ident, digest = ep._ident(os.lstat(f)), _sha(f)
            real = ep.os.open

            def swap(path, flags, *rest, **kw):
                if str(path) == str(f):
                    g.write_bytes(b"y" * 8)
                    os.replace(g, f)
                return real(path, flags, *rest, **kw)
            ep.os.open = swap
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "no longer the one file"):
                    ep.verify_published(f, ident, digest)
            finally:
                ep.os.open = real

    def test_a_link_at_a_published_path_is_refused_before_any_open(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f, ln = Path(t) / "x.bin", Path(t) / "ln.bin"
            f.write_bytes(b"x" * 8)
            ln.symlink_to(f)
            with self.assertRaises(Exception) as cm:
                ep.verify_published(ln, ep._ident(os.lstat(f)), _sha(f))
            self.assertIsInstance(cm.exception, ep.PatchRefused)
            self.assertIn("no longer the one file", str(cm.exception))

    def test_a_published_file_changed_during_its_verification_refuses(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "x.bin"
            f.write_bytes(b"x" * 8)
            ident, digest = ep._ident(os.lstat(f)), _sha(f)
            time.sleep(0.05)
            real, hit = ep.os.read, {"n": 0}

            def read(fd, n):
                b = real(fd, n)
                if b and not hit["n"]:
                    hit["n"] = 1
                    os.chmod(f, os.stat(f).st_mode)              # ctime only: the bytes and the digest stay
                return b
            ep.os.read = read
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "changed while it was verified"):
                    ep.verify_published(f, ident, digest)
            finally:
                ep.os.read = real

    def test_an_interrupt_after_the_payload_rename_takes_both_back(self):
        """R4-8: a rename is recorded before it runs, so an interrupt just after it is still rolled back."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            real, calls = ep.os.rename, {"n": 0}

            def interrupt_after(a, b):
                calls["n"] += 1
                r = real(a, b)
                if calls["n"] == 2:
                    raise KeyboardInterrupt
                return r
            with self.assertRaises(KeyboardInterrupt):
                self.copy_main(t, rename=interrupt_after)
            dst = Path(t) / "out" / "c.npz"
            self.assertFalse(dst.exists() or Path(str(dst) + ".eavail139.json").exists())
            self.assertTrue(ep.partial(dst).exists())

    def test_a_reader_error_is_the_rows_error(self):
        """R4-10: the reader's exception is the audit row's "error"; Close's, on that path, only "close_error"."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "omni.root"
            f.write_bytes(b"r" * 8)
            for close_raises in (False, True):
                mod, _ = self.fake_root(close_raises=close_raises)

                def run_block():
                    with ep.source(f):
                        raise ValueError("a reader failed")
                n0 = len(ep.READS)
                with self.assertRaisesRegex(ValueError, "a reader failed"):
                    self.with_fake_root(mod, run_block)
                self.assertEqual(ep.READS[n0].get("error"), "ValueError: a reader failed")
                self.assertEqual("close_error" in ep.READS[n0], close_raises)

    def test_a_cleanup_that_cannot_unlink_names_what_was_left(self):
        """R4-11."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "new.bin"
            real_fsync, real_unlink = ep.os.fsync, ep.os.unlink

            def corrupt(fd):
                os.pwrite(fd, b"X", 0)
                return real_fsync(fd)

            def deny(path, *a, **k):
                raise PermissionError(1, "Operation not permitted")
            ep.os.fsync, ep.os.unlink = corrupt, deny
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "was left in place"):
                    ep.write_new(dst, lambda fd: (os.write(fd, b"abc"), "0" * 64)[1])
            finally:
                ep.os.fsync, ep.os.unlink = real_fsync, real_unlink

    def test_write_new_fences_its_own_create(self):
        """R4-1: a parent retargeted after the payload, before the receipt's create, never writes there."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            t = os.path.realpath(t)
            os.makedirs(f"{t}/clean")
            os.makedirs(f"{t}/vault")
            os.symlink(f"{t}/clean", f"{t}/via")
            src = Path(t) / "src.npz"
            np.savez(src, a=np.arange(3))
            want = _sha(src)
            lst = Path(t) / "pl.txt"
            lst.write_text(f"{t}/vault\n")
            real = ep.copy_noatime

            def retarget(*a, **k):
                r = real(*a, **k)
                os.unlink(f"{t}/via")
                os.symlink(f"{t}/vault", f"{t}/via")
                return r
            ep.copy_noatime = retarget
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                    rc = ep.main(["copy", "--src", str(src), "--dst", f"{t}/via/c.npz", "--sha256", want,
                                  "--protected-list", str(lst)])
            finally:
                ep.copy_noatime = real
            self.assertEqual(rc, 3)
            self.assertIn("at, under or above the protected path", err.getvalue())
            self.assertEqual(os.listdir(f"{t}/vault"), [])

    def test_output_arguments_are_checked_as_raw_text(self):
        """R4-12, and R3-J for --out and --out-dir: before any mode runs (no ROOT needed)."""
        import eavail139_patch as ep
        cases = ((["npz", "--dump", "d", "--omnifile", "o", "--rows", "current", "--out", "/safe/./o.npz"], "'.' or '..'"),
                 (["npz", "--dump", "d", "--omnifile", "o", "--rows", "current", "--out", "/safe/o.npz/"], "may not end in '/'"),
                 (["detector", "--detector-dir", "d", "--omnifile", "o", "--npz-v1", "a", "--npz-v2", "b",
                   "--out-dir", "/safe/./o", "--require-free-bytes", "1"], "'.' or '..'"),
                 (["bank", "--bankdir", "d", "--omnifile", "o", "--out-dir", "/safe/../o", "--require-free-bytes", "1"],
                  "'.' or '..'"),
                 (["copy", "--src", "s", "--dst", "/safe/c.npz/", "--sha256", "0" * 64], "may not end in '/'"))
        for argv, msg in cases:
            extra = ["--protected-list", "/nonexistent-eavail139/pl.txt"] + (["--pins", "/nonexistent"] if argv[0] != "copy" else [])
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                rc = ep.main(argv + extra)
            self.assertEqual(rc, 3, argv)
            self.assertIn(msg, err.getvalue(), argv)

    # ------------------------------------------------------------------ run-time pins (the director, read 4)
    def npz_receipt(self, t, out, **over):
        """A stand-in for this tool's npz receipt of ``out`` (its out_sha256 is what write_new took from the fd)."""
        import eavail139_patch as ep
        rec = dict(schema=ep.SCHEMA, mode="npz", out=str(out), out_sha256=_sha(out))
        rec.update(over)
        r = Path(t) / (Path(out).name + ".eavail139.json")
        r.write_text(json.dumps(rec))
        return r

    def test_a_job_output_is_pinned_from_its_receipt_read_through_the_guard(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "p.npz"
            np.savez(out, a=np.arange(3))
            rec = self.npz_receipt(t, out)
            pins = Path(t) / "pins.json"
            pins.write_text(json.dumps({str(out): {"receipt": str(rec)}}))
            n0 = len(ep.READS)
            ep.load_pins(pins)
            self.assertEqual(ep.PINS[ep._pin_key(out)], _sha(out))
            self.assertEqual([(r["path"], r["opener"]) for r in ep.READS[n0:]],
                             [(str(pins), "O_NOATIME fd"), (str(rec), "O_NOATIME fd")])
            self.assertEqual(ep.load_npz(out)[1], _sha(out))
            with open(out, "ab") as fh:                       # the reload's digest must equal the receipt's
                fh.write(b"x")
            with self.assertRaisesRegex(ep.PatchRefused, "is not its pin"):
                ep.load_npz(out)

    def test_a_receipt_pin_is_never_read_through_a_link(self):
        import errno
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "p.npz"
            np.savez(out, a=np.arange(3))
            rec = self.npz_receipt(t, out)
            ln = Path(t) / "link.json"
            ln.symlink_to(rec)
            pins = Path(t) / "pins.json"
            pins.write_text(json.dumps({str(out): {"receipt": str(ln)}}))
            with self.assertRaises(OSError) as cm:
                ep.load_pins(pins)
            self.assertEqual(cm.exception.errno, errno.ELOOP)

    def test_a_receipt_pin_from_a_receipt_of_another_mode_refuses(self):
        """The mode case, split from the link test (the director, 12-02): its own receipt file, which says mode copy
        and is otherwise this tool's receipt for exactly the pinned path, so only the mode check can refuse it."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "p.npz"
            np.savez(out, a=np.arange(3))
            rec = Path(t) / "copy-mode.eavail139.json"
            rec.write_text(json.dumps(dict(schema=ep.SCHEMA, mode="copy", out=str(out), out_sha256=_sha(out))))
            pins = Path(t) / "pins.json"
            pins.write_text(json.dumps({str(out): {"receipt": str(rec)}}))
            with self.assertRaisesRegex(ep.PatchRefused, re.escape(f"{rec} is not this tool's npz receipt for {out}")):
                ep.load_pins(pins)
            self.assertEqual(json.loads(rec.read_text())["mode"], "copy")

    def test_a_receipt_pin_for_another_path_refuses(self):
        """Run 9's P_PIN_RECEIPT_OUT_UNCHECKED (12-01): a genuine npz receipt for one output, pinned for another path,
        refuses on the path alone (its own receipt file, so no other case can overwrite it)."""
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            out, other = Path(t) / "p.npz", Path(t) / "q.npz"
            np.savez(out, a=np.arange(3))
            np.savez(other, a=np.arange(4))
            rec = self.npz_receipt(t, out)
            self.assertEqual(json.loads(rec.read_text())["mode"], "npz")
            pins = Path(t) / "pins.json"
            pins.write_text(json.dumps({str(out): {"receipt": str(rec)}}))
            ep.load_pins(pins)                                  # the same receipt for its own path is accepted
            pins.write_text(json.dumps({str(other): {"receipt": str(rec)}}))
            with self.assertRaisesRegex(ep.PatchRefused, re.escape(f"{rec} is not this tool's npz receipt for {other}")):
                ep.load_pins(pins)
            self.assertEqual(json.loads(rec.read_text())["mode"], "npz")


if __name__ == "__main__":
    unittest.main()
