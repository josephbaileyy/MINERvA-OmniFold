#!/usr/bin/env python3
"""Tests for bank_rowid.py on small fixture banks in a temporary directory (never a real bank, never NERSC).

Run: python3 -I test_bank_rowid.py        (BANK_ROWID_PATH=<copy> for the mutant receipt)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bank_rowid", os.environ.get("BANK_ROWID_PATH", HERE / "bank_rowid.py"))
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)


def arrays(seed=1):
    rng = np.random.default_rng(seed)
    n = 50
    gen = rng.normal(size=(n, 5))
    gen[3] = np.nan                                 # a sentinel row, as in the real bank
    return {"MCgen": gen, "MCreco": rng.normal(size=(n, 5)), "pass_reco": rng.random(n) > 0.3,
            "pass_truth": rng.random(n) > 0.2, "measured": rng.normal(size=(40, 5)),
            "bkg_cols": rng.normal(size=(30, 5)), "wt": rng.random(n)}


def independent_rowid(a: dict) -> str:
    """The row-id hash computed here, independently of bank_rowid.rowid_hash."""
    h = hashlib.sha256()
    for k in ("MCgen", "MCreco", "pass_reco", "pass_truth", "measured", "bkg_cols"):
        x = np.ascontiguousarray(a[k])
        h.update(json.dumps({"key": k, "dtype": x.dtype.str, "shape": list(x.shape)}, sort_keys=True).encode() + b"\n")
        h.update(x.tobytes(order="C"))
    return h.hexdigest()


class Fixture(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.dir = Path(self.td.name)
        self.path = self.dir / "cv.npz"
        self.a = arrays()
        np.savez(self.path, **self.a)
        self.pin = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.size = self.path.stat().st_size

    def go(self, path=None, pin=None, size=None):
        rec = {}
        try:
            B.run(rec, str(path or self.path), pin or self.pin, size or self.size)
            return rec, None
        except B.Refusal as e:
            return rec, str(e)


class TestSuccess(Fixture):
    def test_hashes_and_identity(self):
        rec, err = self.go()
        self.assertIsNone(err)
        self.assertEqual(rec["file_sha256"], self.pin)
        self.assertEqual(rec["rowid_sha256"], independent_rowid(self.a))
        self.assertEqual(rec["arrays"]["MCgen"], {"dtype": "<f8", "shape": [50, 5]})
        self.assertEqual(rec["arrays"]["pass_reco"]["dtype"], "|b1")
        self.assertEqual(rec["lstat_before"], rec["lstat_after"])
        self.assertTrue(rec["identity_unchanged"])
        self.assertEqual(rec["lstat_before"]["st_nlink"], 1)
        self.assertNotIn("wt", rec["arrays"])

    def test_row_order_matters(self):
        b = dict(self.a)
        b["MCreco"] = self.a["MCreco"][::-1].copy()
        np.savez(self.path, **b)
        rec, err = self.go(pin=hashlib.sha256(self.path.read_bytes()).hexdigest(), size=self.path.stat().st_size)
        self.assertIsNone(err)
        self.assertNotEqual(rec["rowid_sha256"], independent_rowid(self.a))
        self.assertEqual(rec["rowid_sha256"], independent_rowid(b))


class TestRefusals(Fixture):
    def test_absent(self):
        rec, err = self.go(path=self.dir / "gone.npz")
        self.assertIn("ABSENT", err)
        self.assertNotIn("file_sha256", rec)

    def test_hard_link_refused(self):
        os.link(self.path, self.dir / "link.npz")
        rec, err = self.go()
        self.assertIn("st_nlink 2 != 1", err)
        self.assertNotIn("file_sha256", rec)

    def test_symlink_refused(self):
        s = self.dir / "sym.npz"
        os.symlink(self.path, s)
        rec, err = self.go(path=s)
        self.assertIn("not a regular file", err)
        self.assertNotIn("file_sha256", rec)

    def test_size_refused(self):
        rec, err = self.go(size=self.size + 1)
        self.assertIn(f"size {self.size} != {self.size + 1}", err)
        self.assertNotIn("file_sha256", rec)

    def test_pin_mismatch_never_hashes_rows(self):
        called = []
        keep = B.rowid_hash
        try:
            B.rowid_hash = lambda fd, keys=B.ALIGN_KEYS: called.append(1) or ("x", {})
            rec, err = self.go(pin="0" * 64)
        finally:
            B.rowid_hash = keep
        self.assertIn("the row-id hash is not computed", err)
        self.assertEqual(rec["file_sha256"], self.pin)
        self.assertIsNone(rec["rowid_sha256"])
        self.assertEqual(called, [])

    def test_missing_array_refused(self):
        b = {k: v for k, v in self.a.items() if k != "bkg_cols"}
        np.savez(self.path, **b)
        rec, err = self.go(pin=hashlib.sha256(self.path.read_bytes()).hexdigest(), size=self.path.stat().st_size)
        self.assertIn("no array bkg_cols", err)

    def test_identity_change_refused(self):
        keep = B.check_lstat
        calls = []

        def flip(path, size):
            calls.append(1)
            r = keep(path, size)
            return r if len(calls) == 1 else dict(r, st_mtime_ns=r["st_mtime_ns"] + 1)
        try:
            B.check_lstat = flip
            rec, err = self.go()
        finally:
            B.check_lstat = keep
        self.assertIn("identity changed during the read", err)

    def test_fstat_mismatch_refused(self):
        keep = B.identity
        n = []

        def ident(st):
            n.append(1)
            r = keep(st)
            return r if len(n) != 2 else dict(r, st_ino=r["st_ino"] + 1)   # the second call is the fstat
        try:
            B.identity = ident
            rec, err = self.go()
        finally:
            B.identity = keep
        self.assertIn("fstat of the open descriptor differs", err)


class TestMainUsesTheConstants(Fixture):
    def test_main_success_reads_the_constant_path(self):
        import contextlib
        import io
        keep = (B.STAGED, B.PIN, B.STAGED_SIZE)
        try:
            B.STAGED, B.PIN, B.STAGED_SIZE = str(self.path), self.pin, self.size
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = B.main()
        finally:
            B.STAGED, B.PIN, B.STAGED_SIZE = keep
        rec = json.loads(buf.getvalue())
        self.assertEqual(rc, 0)
        self.assertEqual(rec["path"], str(self.path))
        self.assertEqual(rec["rowid_sha256"], independent_rowid(self.a))


class TestConstantsAndMain(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(B.STAGED, "/pscratch/sd/j/josephrb/fd-prr-20261108/stage/bank/cv.npz")
        self.assertEqual(B.PIN, "072643e1e86ed0f359fa2dc94b87eebe5c9437615c05df5fbeb65e7d89ce9e3b")
        self.assertEqual(B.STAGED_SIZE, 2163648810)
        self.assertEqual(B.ALIGN_KEYS, ("MCgen", "MCreco", "pass_reco", "pass_truth", "measured", "bkg_cols"))
        self.assertNotIn("bank_sweep_5d_bkgaware", Path(B.__file__).read_text().split('"""', 2)[2])

    def test_pin_matches_committed_inventory(self):
        inv = HERE.parents[3] / "s1" / "PRESERVE-INVENTORY.sha256"
        line = [l for l in inv.read_text().splitlines() if l.endswith("bank_sweep_5d_bkgaware/cv.npz")]
        self.assertEqual(len(line), 1)
        self.assertEqual(line[0].split()[0], B.PIN)

    def test_main_refusal_is_rc3_with_json(self):
        keep = B.STAGED
        try:
            B.STAGED = "/nonexistent/cv.npz"
            import contextlib
            import io
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = B.main()
        finally:
            B.STAGED = keep
        self.assertEqual(rc, 3)
        self.assertIn("ABSENT", json.loads(buf.getvalue())["refused"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
