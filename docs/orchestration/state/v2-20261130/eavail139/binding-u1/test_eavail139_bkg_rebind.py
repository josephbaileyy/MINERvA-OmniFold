#!/usr/bin/env python3
"""Tests for eavail139_bkg_rebind.py: the arrays stay byte-identical, the pairing moves to the patched npz, and every
refusal (the director, 2026-12-05: an extra or changed array key refuses) happens before any write."""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eavail139_bkg_rebind as rb  # noqa: E402


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Rig:
    def __init__(self, tc, bkg_keys=None, meta_npz=None, source=True):
        td = tempfile.TemporaryDirectory(); tc.addCleanup(td.cleanup)
        self.d = Path(td.name)
        self.orig_npz = self.d / "lat_x.npz"
        np.savez_compressed(self.orig_npz, MCgen=np.arange(6, dtype=np.float32).reshape(3, 2),
                            MCreco=np.arange(6, dtype=np.float32).reshape(3, 2))
        src_sha = sha(self.orig_npz)
        self.patched = self.d / "lat_x_v2.npz"
        extra = {"eavail139_source_sha256": np.array(src_sha)} if source else {}
        np.savez_compressed(self.patched, MCgen=np.arange(6, dtype=np.float32).reshape(3, 2) + 1,
                            MCreco=np.arange(6, dtype=np.float32).reshape(3, 2), **extra)
        self.source = src_sha
        self.arrays = {"bkg_reco": np.arange(10, dtype=np.float64).reshape(5, 2), "bkg_w": np.linspace(0, 1, 5),
                       "bkg_nd": np.arange(4, dtype=np.float64).reshape(2, 2)}
        keys = dict(self.arrays)
        if bkg_keys:
            keys = bkg_keys(keys)
        self.bkg = self.d / "lat_x_bkg.npz"
        meta = {"schema": "s5p-lateral-bkg-dump/1", "npz_sha256": meta_npz or src_sha}
        np.savez_compressed(self.bkg, **keys, meta=json.dumps(meta))
        self.out = self.d / "rebound" / "lat_x_bkg.npz"
        self.out.parent.mkdir()

    def argv(self, **over):
        a = {"--bkg": str(self.bkg), "--bkg-sha256": sha(self.bkg), "--patched": str(self.patched),
             "--patched-sha256": sha(self.patched), "--source-sha256": self.source, "--out": str(self.out)}
        a.update(over)
        return [x for kv in a.items() for x in kv]


class TestRebind(unittest.TestCase):
    def test_arrays_byte_identical_and_paired_to_the_patched_npz(self):
        r = Rig(self)
        self.assertEqual(rb.main(r.argv()), 0)
        with np.load(r.out, allow_pickle=False) as z:
            self.assertEqual(sorted(z.files), sorted(rb.KEYS))
            for k, v in r.arrays.items():
                self.assertEqual((z[k].dtype, z[k].shape, z[k].tobytes()), (v.dtype, v.shape, v.tobytes()), k)
            meta = json.loads(str(z["meta"]))
        # exactly the check every s5p_numerics pin makes (meta.npz_sha256 == the npz it is given)
        self.assertEqual(meta["npz_sha256"], sha(r.patched))
        self.assertEqual(meta["eavail139_rebound_from"], sha(r.bkg))
        self.assertEqual(meta["schema"], "s5p-lateral-bkg-dump/1")
        self.assertFalse(Path(str(r.out) + ".eavail139-partial").exists())

    def test_an_extra_or_changed_array_key_refuses_with_no_output(self):
        cases = [lambda k: dict(k, bkg_truth=np.zeros(3)),                          # an extra (truth-level) array
                 lambda k: {("bkg_reco_v" if n == "bkg_reco" else n): v for n, v in k.items()},   # a changed key
                 lambda k: {n: v for n, v in k.items() if n != "bkg_nd"}]             # a missing one
        for f in cases:
            r = Rig(self, bkg_keys=f)
            self.assertEqual(rb.main(r.argv()), 2)
            self.assertFalse(r.out.exists())

    def test_a_background_paired_with_another_dump_refuses(self):
        r = Rig(self, meta_npz="0" * 64)
        self.assertEqual(rb.main(r.argv()), 2)
        self.assertFalse(r.out.exists())

    def test_a_patched_npz_without_its_source_record_refuses(self):
        r = Rig(self, source=False)
        self.assertEqual(rb.main(r.argv()), 2)

    def test_pins_links_and_an_existing_output_refuse(self):
        r = Rig(self)
        self.assertEqual(rb.main(r.argv(**{"--bkg-sha256": "0" * 64})), 2)
        self.assertEqual(rb.main(r.argv(**{"--patched-sha256": "0" * 64})), 2)
        link = r.d / "bkg_link.npz"; os.symlink(r.bkg, link)
        self.assertEqual(rb.main(r.argv(**{"--bkg": str(link)})), 2)
        hard = r.d / "bkg_hard.npz"; os.link(r.bkg, hard)
        self.assertEqual(rb.main(r.argv()), 2)                                     # the original now has 2 links
        os.unlink(hard)
        r.out.write_text("x")
        self.assertEqual(rb.main(r.argv()), 2)

    def test_read_u1_r2_provenance_is_pinned_not_self_asserted(self):
        r = Rig(self)
        self.assertEqual(rb.main(r.argv(**{"--source-sha256": "a" * 64})), 2)           # not the pinned original
        r = Rig(self)
        np.savez_compressed(r.patched, MCgen=np.zeros((3, 2), np.float32), MCreco=np.zeros((3, 2), np.float32),
                            eavail139_source_sha256=np.array("x"))
        np.savez_compressed(r.bkg, **r.arrays, meta=json.dumps({"npz_sha256": "x"}))
        self.assertEqual(rb.main(r.argv(**{"--source-sha256": "x"})), 2)                   # not 64-hex
        r = Rig(self)
        np.savez_compressed(r.patched, MCgen=np.zeros((3, 2), np.float32), MCreco=np.zeros((3, 2), np.float32),
                            eavail139_source_sha256=np.array([r.source, r.source]))
        self.assertEqual(rb.main(r.argv()), 2)                                             # two strings: no traceback

    def test_read_u1_r2_bkg_reco_columns_match_the_reco_columns(self):
        # bkg_nd fits the 3 columns (read u1-r3), so only the patched npz's MCreco columns (2) can refuse it
        r = Rig(self, bkg_keys=lambda k: dict(k, bkg_reco=np.zeros((5, 3)), bkg_nd=np.zeros((2, 2, 2))))
        self.assertEqual(rb.main(r.argv()), 2)
        self.assertFalse(r.out.exists())

    def test_read_u1_r2_publication_never_replaces_a_new_output(self):
        r = Rig(self)
        orig = rb.os.link

        def racing(src, dst):
            Path(dst).write_text("someone else")
            return orig(src, dst)
        rb.os.link = racing
        try:
            self.assertEqual(rb.main(r.argv()), 2)
        finally:
            rb.os.link = orig
        self.assertEqual(r.out.read_text(), "someone else")

    def test_read_u1_r2_a_fifo_input_refuses_without_blocking(self):
        r = Rig(self)
        fifo = r.d / "fifo.npz"; os.mkfifo(fifo)
        self.assertEqual(rb.main(r.argv(**{"--bkg": str(fifo)})), 2)

    def test_read_u1_r3_histogram_and_weights_fit_the_coordinates(self):
        for keys in (lambda k: dict(k, bkg_nd=np.zeros((2, 2, 2))), lambda k: dict(k, bkg_w=np.zeros(4))):
            r = Rig(self, bkg_keys=keys)
            self.assertEqual(rb.main(r.argv()), 2)
            self.assertFalse(r.out.exists())

    def test_read_u1_r3_an_object_array_refuses_without_a_traceback(self):
        r = Rig(self)
        np.savez_compressed(r.patched, MCgen=np.zeros((3, 2), np.float32), MCreco=np.array([[0, 0]], dtype=object),
                            eavail139_source_sha256=np.array(r.source))
        try:
            rc = rb.main(r.argv())
        except Exception as e:                                       # a traceback is the defect, so it FAILs
            self.fail(f"traceback instead of a refusal: {e!r}")
        self.assertEqual(rc, 2)

    def test_a_non_json_meta_refuses(self):
        r = Rig(self)
        np.savez_compressed(r.bkg, **r.arrays, meta="not json")
        self.assertEqual(rb.main(r.argv()), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
