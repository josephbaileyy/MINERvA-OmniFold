#!/usr/bin/env python3
"""Do export.py and the small case say no when they should? Made-up files only; needs numpy.   python3 test_minimal.py"""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "small_case")]
import export  # noqa: E402
import run_case  # noqa: E402


class Export(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.repo = self.d / "repo"
        (self.repo / "a").mkdir(parents=True)
        (self.repo / "a/p.py").write_text("print(1)\n")
        self.row = ["a/p.py", "a job", "ran", hashlib.sha256(b"print(1)\n").hexdigest()]
        for name, value in (("REPO", self.repo), ("HERE", self.repo)):
            m = mock.patch.object(export, name, value)
            m.start()
            self.addCleanup(m.stop)

    def go(self, *rows, target="new"):
        (self.repo / "FILES.tsv").write_text("\n".join(["# a comment", "\t".join(export.COLUMNS), *("\t".join(r) for r in rows)]) + "\n")
        with contextlib.redirect_stdout(io.StringIO()):
            return export.main([str(self.d / target)])

    def refused(self, *rows, says, target="new"):
        with self.assertRaises(SystemExit) as c:
            self.go(*rows, target=target)
        self.assertIn(says, str(c.exception))
        self.assertFalse((self.d / "new").exists())

    def test_it_copies(self):
        self.assertEqual(self.go(self.row), 0)
        self.assertEqual([p.relative_to(self.d / "new").as_posix() for p in (self.d / "new").rglob("*.*")], ["a/p.py"])

    def test_a_changed_file(self):
        (self.repo / "a/p.py").write_text("print(2)\n")
        self.refused(self.row, says="changed since")

    def test_a_missing_file(self):
        self.refused(self.row, ["a/q.py", *self.row[1:]], says="missing")

    def test_a_result_file(self):
        (self.repo / "a/r.npz").write_bytes(b"x")
        self.refused(self.row, ["a/r.npz", "result", "ran", hashlib.sha256(b"x").hexdigest()], says="not allowed")

    def test_a_large_file(self):
        with mock.patch.object(export, "LARGEST", 3):
            self.refused(self.row, says="too large")

    def test_a_link(self):
        (self.repo / "a/l.py").symlink_to("p.py")
        self.refused(["a/l.py", *self.row[1:]], says="missing")

    def test_a_path_outside(self):
        self.refused(["../p.py", *self.row[1:]], says="not allowed")

    def test_twice(self):
        self.refused(self.row, self.row, says="twice")

    def test_an_unknown_label(self):
        self.refused([*self.row[:2], "fine", self.row[3]], says="not allowed")

    def test_into_the_repository(self):
        self.refused(self.row, says="outside", target="repo/new")


class Compare(unittest.TestCase):
    def setUp(self):
        self.value = np.linspace(0.0, 2.0, 101)
        self.stored = json.loads(json.dumps(run_case.summary(self.value)))

    def good(self, value):
        return run_case.compare("x", value, self.stored)[0]

    def test_the_same(self):
        self.assertTrue(self.good(self.value))

    def test_a_stored_bin(self):
        v = self.value.copy()
        v[80] *= 1 + 1e-8
        self.assertFalse(self.good(v))

    def test_another_bin_changes_the_sum(self):
        v = self.value.copy()
        v[81] *= 1.001
        self.assertFalse(self.good(v))

    def test_no_number(self):
        v = self.value.copy()
        v[3] = np.nan
        self.assertFalse(self.good(v))

    def test_another_size(self):
        self.assertFalse(self.good(self.value[:-1]))

    def test_an_empty_bin(self):
        v = self.value.copy()
        v[1], v[2] = 0.0, v[1] + v[2]
        self.assertFalse(self.good(v))


class Strangers(unittest.TestCase):
    def test_a_file_from_elsewhere(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve()
            (d / "in").mkdir()
            for f in ("in/a", "b"):
                (d / f).write_text("")
            (d / "log").write_text(f"{d}/in/a\n{d}/b\n{d}/not-there\n")
            self.assertEqual(run_case.strangers(d / "log", (d / "in",))[0], [f"{d}/b"])


if __name__ == "__main__":
    unittest.main()
