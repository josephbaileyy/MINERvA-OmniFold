"""ibucov_f_remap.py against the real consumer: re2_driver.g2r_miss_override (2d-unfolding/re2/re2_driver.py), under
PyROOT, on a synthetic omnifile built as test_re2_miss_map.py builds one and a map written as g2r_prepare.py:103
writes it. The re-pathed map must be accepted against a byte copy of the omnifile at the new path, give an override
bitwise equal to the original map's against the original file, and be refused against the original path; numpy
(allow_pickle=False, as re2_driver.py:1424 loads) must read every array back unchanged. The reader here is not the
writer's: numpy and re2_driver parse the file ibucov_f_remap.py wrote.

    /opt/homebrew/bin/python3.13 -I -B test_ibucov_f_remap_re2.py        (needs PyROOT; it fails, never skips, without)
"""
import hashlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import ROOT  # noqa: F401  (required: this test fails rather than skips without PyROOT)

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REMAP = HERE / "ibucov_f_remap.py"
RE2 = REPO / "2d-unfolding" / "re2" / "re2_driver.py"
MISS_TEST = REPO / "2d-unfolding" / "re2" / "tests" / "test_re2_miss_map.py"
INJECT = ("import sys; ns = {'__name__': 'remap'}; p = %r; exec(compile(open(p).read(), p, 'exec'), ns); "
          "ns['PREFIX'] = sys.argv[1]; sys.exit(ns['main'](['remap'] + sys.argv[2:]))" % str(REMAP))
UNI = ("MaRES", 0)


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RemapAgainstRe2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mt = load(MISS_TEST, "test_re2_miss_map_fixture")          # puts G2R's directories on sys.path
        import g2r
        cls.td = tempfile.TemporaryDirectory()
        root = Path(os.path.realpath(cls.td.name))
        cls.orig = root / "orig" / "fx.root"
        cls.orig.parent.mkdir()
        S, T, blk, _ = mt.write_omnifile(cls.orig)
        miss, truth, _ = g2r.build_map(S, T, blk)
        ns = root / "ibucov-f-run2"
        stage = ns / "stage"
        stage.mkdir(parents=True)
        cls.map = stage / "g2r_map.npz"
        np.savez(cls.map, miss_rows=miss, truth_rows=truth, n_signal=np.array(len(S["MC"])), n_truth=np.array(len(T["MC"])),
                 omnifile=np.array(os.path.realpath(cls.orig)), omnifile_size=np.array(os.path.getsize(cls.orig)))
        cls.staged = stage / "fx.root"
        shutil.copyfile(cls.orig, cls.staged)
        cls.out = stage / "g2r_map_uni-staged.npz"
        r = subprocess.run([sys.executable, "-I", "-B", "-c", INJECT, f"{root}/ibucov-f-", str(ns), str(cls.map),
                            hashlib.sha256(cls.map.read_bytes()).hexdigest(), str(cls.out), os.path.realpath(cls.orig),
                            str(cls.staged), str(os.path.getsize(cls.orig))], capture_output=True)
        assert r.returncode == 0, r.stderr
        cls.re2 = load(RE2, "re2_driver_remap_test")
        cls.f_orig, cls.f_staged = ROOT.TFile.Open(str(cls.orig)), ROOT.TFile.Open(str(cls.staged))

    @classmethod
    def tearDownClass(cls):
        cls.f_orig.Close()
        cls.f_staged.Close()
        cls.td.cleanup()

    def trees(self, f):
        return f.Get("mc_signal_reco"), f.Get("mc_truth_denom")

    def test_numpy_reads_the_written_file_unchanged(self):
        with np.load(self.map, allow_pickle=False) as zb, np.load(self.out, allow_pickle=False) as zu:
            self.assertEqual(zb.files, zu.files)
            self.assertEqual(str(zu["omnifile"]), str(self.staged))
            self.assertEqual(int(zu["omnifile_size"]), os.path.getsize(self.orig))
            for k in ("miss_rows", "truth_rows", "n_signal", "n_truth", "omnifile_size"):
                self.assertEqual((zu[k].dtype, zu[k].shape, zu[k].tobytes()), (zb[k].dtype, zb[k].shape, zb[k].tobytes()), k)

    def test_re2_accepts_the_re_pathed_map_at_the_copy_with_the_same_override(self):
        ov_new, prov = self.re2.g2r_miss_override(str(self.out), str(self.staged), *self.trees(self.f_staged), UNI, True)
        ov_old, _ = self.re2.g2r_miss_override(str(self.map), str(self.orig), *self.trees(self.f_orig), UNI, True)
        self.assertEqual(ov_new.dtype, ov_old.dtype)
        self.assertEqual(ov_new.tobytes(), ov_old.tobytes())
        self.assertGreater(int(np.isfinite(ov_new).sum()), 0)
        self.assertEqual(prov["sha256"], hashlib.sha256(self.out.read_bytes()).hexdigest())

    def test_re2_refuses_the_re_pathed_map_at_the_original_path(self):
        with self.assertRaisesRegex(RuntimeError, "built from"):
            self.re2.g2r_miss_override(str(self.out), str(self.orig), *self.trees(self.f_orig), UNI, True)

    def test_re2_refuses_the_original_map_at_the_copy(self):
        with self.assertRaisesRegex(RuntimeError, "built from"):
            self.re2.g2r_miss_override(str(self.map), str(self.staged), *self.trees(self.f_staged), UNI, True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
