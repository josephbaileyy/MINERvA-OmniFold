#!/usr/bin/env python3
"""What run_cov.py and check_old.py refuse: python3 -I -B test_run_cov.py. The chain itself is tested by the control, on version 2's own members."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_cov as R  # noqa: E402

FREE = "/home/agent/no-such-folder-of-run-cov"


class Refuses(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        self.f = self.t / "old.npz"
        self.f.write_bytes(b"x")
        self.own = self.t / "own.json"
        self.own.write_text("{}")
        self.answers = {"status": "", "rev-parse HEAD": "a" * 40, "fetch": "", "rev-parse FETCH_HEAD": "a" * 40}
        self.go, self.ran = b"no line\n", []

    def fake(self, argv, **k):
        self.ran.append(argv)
        return subprocess.CompletedProcess(argv, 0 if "show" in argv else 1, stdout=self.go, stderr=b"")

    def stop(self, text, *argv, env=None, old=None):
        git = lambda *a: next(v for k, v in self.answers.items() if " ".join(a).startswith(k))
        with mock.patch.dict(R.os.environ, R.ONE | (env or {})), mock.patch.object(R, "OLD", old or {self.f: R.sha(self.f)}), mock.patch.object(R, "git", git), \
                mock.patch.object(R.subprocess, "run", self.fake), mock.patch.object(sys, "argv", ["run_cov.py", *argv]), self.assertRaises(SystemExit) as c:
            R.main()
        self.assertIn(text, str(c.exception))

    def test_everything_before_the_closed_folder(self):
        new = ("--folder", FREE, "--members", "new", "--own", str(self.own), "--go", "docs/GO.md")
        old = ("--folder", FREE, "--members", "old")
        self.stop("STOP: set ", *old, env={"OPENBLAS_CORETYPE": "Haswell"})
        self.stop("directly below /home/agent", "--folder", str(self.t / "x"), "--members", "old")
        with mock.patch.object(R.os.path, "lexists", lambda p: True):
            self.stop("directly below /home/agent", *old)
        self.stop("needs both", *new[:6])
        self.stop("needs both", *old, "--go", "docs/GO.md")
        self.stop("is not the accepted one", *old, old={self.f: "0" * 64})
        self.stop("has no line", *new)
        self.go = b"No V2-PROJ FIRST NUMBER GO yet\n"                  # the words inside a sentence aren't the line
        self.stop("has no line", *new)
        self.answers["rev-parse FETCH_HEAD"] = "b" * 40
        self.stop("isn't the newest main", *new)
        self.answers["status"] = " M x"
        self.stop("isn't clean", *old)
        self.assertFalse([a for a in self.ran if "make" in a])

    def test_with_everything_right_it_makes_the_folder(self):
        self.go = b"text\nV2-PROJ FIRST NUMBER GO\n"
        for argv in (("--folder", FREE, "--members", "new", "--own", str(self.own), "--go", "docs/GO.md"), ("--folder", FREE, "--members", "old")):
            self.ran = []
            self.stop("v2_closed make", *argv)
            self.assertEqual([a[5:8] for a in self.ran if "make" in a], [[FREE, "a" * 40, "--source"]])


class CheckOld(unittest.TestCase):
    def run_it(self, change=None):
        with tempfile.TemporaryDirectory() as t:
            for d in ("a", "b"):
                p = Path(t, d)
                p.mkdir()
                np.savez(p / "m.npz", v=np.array([1.0, np.nan, 3.0]), n=np.array("x"))
                (p / "r.json").write_text(json.dumps({"x": [1.5, {"y": 2}], "sha": d, "seconds": len(d) + (d == "b")}))
                (p / "t.csv").write_text("cell,value\n1,0.25\n")
            if change:
                change(Path(t, "b"))
            r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "check_old.py"), str(Path(t, "a")), str(Path(t, "b"))], capture_output=True, text=True)
            return r.returncode, r.stdout

    def test_equal_numbers_pass_and_any_other_fails(self):
        rc, said = self.run_it()
        self.assertEqual((rc, said.splitlines()[0]), (0, "3 files in both; 7 numbers compared; 0 differ; 1 texts differ"))
        for change in (lambda p: np.savez(p / "m.npz", v=np.array([1.0, np.nan, np.nextafter(3, 4)]), n=np.array("x")), lambda p: np.savez(p / "m.npz", v=np.array([1.0, 2.0, 3.0]), n=np.array("x")),
                       lambda p: (p / "r.json").write_text(json.dumps({"x": [1.5, {}], "sha": "b"})), lambda p: (p / "t.csv").write_text("cell,value\n1,0.26\n"),
                       lambda p: (p / "r.json").write_text(json.dumps({"x": [1.5, {"y": "2"}], "sha": "b"}))):
            rc, said = self.run_it(change)
            self.assertEqual((rc, said.splitlines()[-1]), (1, "FAIL"), said)


if __name__ == "__main__":
    unittest.main()
