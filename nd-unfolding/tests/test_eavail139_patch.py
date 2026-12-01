"""EAVAIL139 D3: eavail139_patch.py against the real producers on stub omnifiles (needs PyROOT).

The stub writes the same final states twice: as a 135 MeV loop (v1) and as a 139.57 MeV loop with the v2
marker. A v1 dump patched by the tool must then equal the same producer's dump of the v2 file. The E_avail
truth column may differ by at most one float32 ulp (D6), and the truth histograms by rtol 1e-12. Every other
array must be identical. The refusals are tested on the same files.
"""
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
        cls.p = make_pair(cls.tmp)
        os.utime(cls.p["v1"], (OLD, OLD))             # an unmarked v1 loop predates the marker
        cls.d1, cls.d2 = cls.tmp / "d1.npz", cls.tmp / "d2.npz"
        run(ND / "nn_dump_inputs.py", "--omnifile", cls.p["v1"], "--mcfile", cls.p["mc"], "--axes", "eavail,q3,W",
            "--out", cls.d1)
        run(ND / "nn_dump_inputs.py", "--omnifile", cls.p["v2"], "--mcfile", cls.p["mc"], "--axes", "eavail,q3,W",
            "--eavail-pion-mass-mev", "139.57", "--out", cls.d2)
        cls.p1 = cls.tmp / "p1.npz"
        run(TESTRUN, "npz", "--dump", cls.d1, "--omnifile", cls.p["v1"], "--rows", "current",
            "--out", cls.p1)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def patch(self, *args):
        return run(TESTRUN, *args, ok=False)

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
        """Grok read 1, NIT 4: a hard link that fails (e.g. across devices) after C-NULL must refuse with rc 3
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
                "sys.exit(ep.main(['bank', '--bankdir', sys.argv[2], '--omnifile', sys.argv[3], '--out-dir', sys.argv[4]]))")
        r = run("-c", code, ND, self.tmp / "bank_io", self.p["v1"], out, ok=False)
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
        self.assertEqual([x["path"] for x in rec["reads"]], [str(src)])
        self.assertEqual(set(rec["reads"][0]["before"]), {"atime_ns", "mtime_ns", "size", "ino", "dev"})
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
                with self.assertRaisesRegex(ep.PatchRefused, "changed during the read|read \\d+ bytes"):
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
                with self.assertRaisesRegex(ep.PatchRefused, "mtime_ns changed during the read"):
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
            try:
                with self.assertRaisesRegex(ep.PatchRefused, "read 25 bytes of 50"):
                    ep.read_noatime(f)
            finally:
                ep.os.read = real

    def test_an_atime_change_is_reported_not_refused(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "a.bin"
            f.write_bytes(b"g" * 30)
            real = ep.os.read
            hit = {"n": 0}

            def read(fd, n):
                b = real(fd, n)
                if b and not hit["n"]:
                    hit["n"] = 1
                    st = os.stat(f)
                    os.utime(f, ns=(st.st_atime_ns + 10**9, st.st_mtime_ns))
                return b
            ep.os.read = read
            n0 = len(ep.READS)
            try:
                ep.read_noatime(f)
            finally:
                ep.os.read = real
            self.assertTrue(ep.READS[n0]["atime_changed"])

    def test_every_input_reader_goes_through_the_guard(self):
        import eavail139_patch as ep
        with tempfile.TemporaryDirectory() as t:
            z, y, x = Path(t) / "z.npz", Path(t) / "y.npy", Path(t) / "x.txt"
            np.savez(z, a=np.arange(2))
            np.save(y, np.arange(2))
            x.write_text("{}")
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


if __name__ == "__main__":
    unittest.main()
