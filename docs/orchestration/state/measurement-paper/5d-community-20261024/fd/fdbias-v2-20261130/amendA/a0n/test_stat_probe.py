#!/usr/bin/env python3
"""Tests for stat_probe.py: synthetic read sets in a temporary directory, plus the committed readset.tsv and config.

Run: python3 -I test_stat_probe.py        (STAT_PROBE_PATH=<copy> for the mutant receipt)
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("stat_probe", os.environ.get("STAT_PROBE_PATH", HERE / "stat_probe.py"))
SP = importlib.util.module_from_spec(spec)
spec.loader.exec_module(SP)
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
CONFIG = REPO / ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/flux4-20261126/"
                 "production-config.ready.json")


class Synthetic(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.d = Path(self.td.name)
        self.keep = (SP.READSET_SHA, SP.N_ROWS, dict(SP.COMMITTED_SIZE))
        self.addCleanup(self.restore)

    def restore(self):
        SP.READSET_SHA, SP.N_ROWS = self.keep[0], self.keep[1]
        SP.COMMITTED_SIZE.clear()
        SP.COMMITTED_SIZE.update(self.keep[2])

    def readset(self, paths):
        t = self.d / "readset.tsv"
        t.write_text("truth\trole\tread_mode\tpath\tsha256\n" + "".join(f"x\tproduct\tplain\t{p}\t{'0' * 64}\n"
                                                                        for p in paths))
        SP.READSET_SHA = hashlib.sha256(t.read_bytes()).hexdigest()
        SP.N_ROWS = len(paths)
        return t

    def test_probe_present_absent_and_sizes(self):
        a = self.d / "a.npz"
        a.write_bytes(b"x" * 10)
        b = self.d / "b.npz"
        b.write_bytes(b"y" * 7)
        gone = self.d / "gone.npz"
        SP.COMMITTED_SIZE.update({str(a): 10, str(b): 8})
        res = SP.probe(SP.load_readset(self.readset([str(a), str(b), str(gone)])))
        self.assertEqual((res["present"], res["absent"]), (2, 1))
        self.assertEqual(res["absent_paths"], [str(gone)])
        pp = {x["path"]: x for x in res["per_path"]}
        self.assertEqual(pp[str(a)]["size_check"], "match")
        self.assertEqual(pp[str(b)]["size_check"], "MISMATCH (committed 8)")
        self.assertEqual(pp[str(a)]["size"], 10)
        self.assertTrue(pp[str(a)]["regular"])
        self.assertIn("atime_ns", pp[str(a)])
        self.assertFalse(pp[str(gone)]["present"])

    def test_probe_never_opens_or_lists(self):
        a = self.d / "a.npz"
        a.write_bytes(b"x")
        rows = SP.load_readset(self.readset([str(a)]))
        calls = []
        keep_open, keep_scandir, keep_listdir = os.open, os.scandir, os.listdir
        try:
            os.open = lambda *x, **k: calls.append("open") or keep_open(*x, **k)
            os.scandir = lambda *x, **k: calls.append("scandir") or keep_scandir(*x, **k)
            os.listdir = lambda *x, **k: calls.append("listdir") or keep_listdir(*x, **k)
            SP.probe(rows)
        finally:
            os.open, os.scandir, os.listdir = keep_open, keep_scandir, keep_listdir
        self.assertEqual(calls, [])

    def test_symlink_is_reported_not_followed(self):
        a = self.d / "a.npz"
        a.write_bytes(b"x" * 5)
        s = self.d / "s.npz"
        os.symlink(a, s)
        res = SP.probe(SP.load_readset(self.readset([str(s)])))
        self.assertTrue(res["per_path"][0]["symlink"])
        self.assertFalse(res["per_path"][0]["regular"])

    def test_readset_pin_and_count(self):
        t = self.readset(["/p/a.npz"])
        SP.READSET_SHA = "0" * 64
        with self.assertRaisesRegex(SP.Refusal, "is not readset.tsv"):
            SP.load_readset(t)
        t = self.readset(["/p/a.npz"])
        SP.N_ROWS = 2
        with self.assertRaisesRegex(SP.Refusal, "1 rows"):
            SP.load_readset(t)
        t = self.readset(["rel/a.npz"])
        with self.assertRaisesRegex(SP.Refusal, "relative path"):
            SP.load_readset(t)

    def test_check_refuses_every_relation(self):
        cfg = self.d / "cfg.json"
        prot = [f"/pscratch/x/p{i}" for i in range(35)] + ["/pscratch/x/prot/dir"]
        cfg.write_text(json.dumps({"cov2d_protected_paths": prot}))
        for p in ("/pscratch/x/prot/dir", "/pscratch/x/prot/dir/f.npz", "/pscratch/x/prot"):
            with self.subTest(p=p), self.assertRaisesRegex(SP.Refusal, "relate to the protected set"):
                SP.check(SP.load_readset(self.readset([p])), cfg)
        self.assertEqual(SP.check(SP.load_readset(self.readset(["/pscratch/x/other/f.npz"])), cfg)["hits"], 0)
        cfg.write_text(json.dumps({"cov2d_protected_paths": prot[:-1]}))
        with self.assertRaisesRegex(SP.Refusal, "35 protected paths"):
            SP.check(SP.load_readset(self.readset(["/pscratch/x/other/f.npz"])), cfg)


class Python36(unittest.TestCase):
    """The probe runs under the login node's /usr/bin/python3 (3.6) with -I -B -S: it must parse as 3.6, carry no
    annotation or postponed evaluation, and import only the standard library modules listed here."""

    def test_runs_on_36(self):
        import ast
        src = Path(SP.__file__).read_text()
        tree = ast.parse(src, feature_version=(3, 6))
        self.assertNotIn("from __future__", src)
        ann = [n for n in ast.walk(tree) if (isinstance(n, ast.arg) and n.annotation is not None)
               or (isinstance(n, ast.FunctionDef) and n.returns is not None) or isinstance(n, ast.AnnAssign)]
        self.assertEqual(ann, [])
        mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        mods |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertEqual(mods, {"argparse", "hashlib", "json", "os", "posixpath", "stat", "sys", "pathlib"})


class Committed(unittest.TestCase):
    def test_committed_readset_and_check(self):
        rows = SP.load_readset(HERE / "readset.tsv")
        self.assertEqual(len(rows), 206)
        self.assertEqual(SP.check(rows, CONFIG), {"mode": "check", "rows": 206, "protected": 36, "hits": 0})
        self.assertIn("/pscratch/sd/j/josephrb/fd-prr-20261108/stage/bank/cv.npz", SP.COMMITTED_SIZE)

    def test_main_check_and_refusal(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = SP.main(["check", "--readset", str(HERE / "readset.tsv"), "--protected-config", str(CONFIG)])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(buf.getvalue())["hits"], 0)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = SP.main(["check", "--readset", str(HERE / "readset.tsv")])
        self.assertEqual(rc, 3)
        self.assertIn("needs --protected-config", json.loads(buf.getvalue())["refused"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
