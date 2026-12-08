#!/usr/bin/env python3
"""Tests of overlay_check on a throwaway git repository. Run: python3 -B test_overlay_check.py"""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

_T = Path(__file__).resolve().parent
sys.path.insert(0, str(_T.parent / "ensemble"))
import overlay_check as oc  # noqa: E402


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid", *args],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


class Overlay(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "deploy"
        self.mod = "w" + uuid.uuid4().hex[:10]                # a fresh module name: import caches by name
        (self.repo / "nd-unfolding").mkdir(parents=True)
        (self.repo / "2d-unfolding").mkdir()
        self.wf = f"nd-unfolding/{self.mod}.py"
        (self.repo / self.wf).write_text("def unfold(x):\n    return x\n\n\ndef other():\n    return 1\n")
        (self.repo / "2d-unfolding/u2d.py").write_text("V = 1\n")
        git(self.tmp.name, "init", "-q", str(self.repo))
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "pin")
        self.pin = git(self.repo, "rev-parse", "HEAD")
        (self.repo / "nd-unfolding/ensemble").mkdir()
        (self.repo / "nd-unfolding/ensemble/ens_x.py").write_text("X = 1\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self, **kw):
        args = dict(deploy=self.repo, pin=self.pin, writer_files=[self.wf, "2d-unfolding/u2d.py"], expect={},
                    hooks=[f"{self.mod}:unfold"])
        args.update(kw)
        return oc.check(**args)

    def sha(self, rel):
        return hashlib.sha256((self.repo / rel).read_bytes()).hexdigest()

    def test_pass(self):
        res = self.run_check(expect={self.wf: self.sha(self.wf)})
        self.assertTrue(res["pass"], res)
        self.assertEqual(res["items"]["overlay_adds_only"]["overlay_files"], ["nd-unfolding/ensemble/ens_x.py"])

    def test_tracked_byte_changed(self):
        (self.repo / "2d-unfolding/u2d.py").write_text("V = 2\n")
        res = self.run_check()
        self.assertFalse(res["items"]["no_tracked_change"]["pass"])
        self.assertFalse(res["items"]["writer_files"]["pass"])
        self.assertFalse(res["pass"])

    def test_staged_change(self):
        (self.repo / "2d-unfolding/u2d.py").write_text("V = 3\n")
        git(self.repo, "add", "2d-unfolding/u2d.py")
        self.assertFalse(self.run_check()["items"]["no_tracked_change"]["pass"])

    def test_index_only_change(self):                 # staged, then the worktree restored: only the index differs
        f = self.repo / "2d-unfolding/u2d.py"
        f.write_text("V = 4\n")
        git(self.repo, "add", "2d-unfolding/u2d.py")
        f.write_text("V = 1\n")
        res = self.run_check()
        self.assertTrue(res["items"]["writer_files"]["pass"])
        self.assertFalse(res["items"]["no_tracked_change"]["pass"])

    def test_file_outside_overlay(self):
        (self.repo / "nd-unfolding/extra.py").write_text("Y = 1\n")
        res = self.run_check()
        self.assertFalse(res["items"]["overlay_adds_only"]["pass"])
        self.assertEqual(res["items"]["overlay_adds_only"]["outside_overlay"], ["nd-unfolding/extra.py"])

    def test_no_overlay_files(self):
        (self.repo / "nd-unfolding/ensemble/ens_x.py").unlink()
        self.assertFalse(self.run_check()["items"]["overlay_adds_only"]["pass"])

    def test_overlay_dir_tracked_at_pin(self):
        git(self.repo, "add", "nd-unfolding/ensemble/ens_x.py")
        git(self.repo, "commit", "-q", "-m", "overlay committed")
        self.pin = git(self.repo, "rev-parse", "HEAD")
        (self.repo / "nd-unfolding/ensemble/ens_y.py").write_text("Z = 1\n")
        self.assertFalse(self.run_check()["items"]["overlay_adds_only"]["pass"])

    def test_head_not_pin(self):
        old = self.pin
        (self.repo / "README").write_text("r\n")
        git(self.repo, "add", "README")
        git(self.repo, "commit", "-q", "-m", "later")
        self.assertFalse(self.run_check(pin=old)["items"]["head_is_pin"]["pass"])

    def test_short_pin_refused(self):
        self.assertFalse(self.run_check(pin=self.pin[:8])["items"]["head_is_pin"]["pass"])

    def test_recorded_sha_differs(self):
        res = self.run_check(expect={self.wf: "0" * 64})
        self.assertFalse(res["items"]["writer_files"]["pass"])

    def test_hook_outside_listed_files(self):
        res = self.run_check(writer_files=["2d-unfolding/u2d.py"])
        self.assertFalse(res["items"]["hooks_in_pinned_files"]["pass"])

    def test_missing_hook_is_a_stop(self):
        res = self.run_check(hooks=[f"{self.mod}:no_such"])
        self.assertFalse(res["items"]["hooks_in_pinned_files"]["pass"])
        self.assertIn("AttributeError", res["items"]["hooks_in_pinned_files"]["hooks"][f"{self.mod}:no_such"]["error"])

    def test_cli_refuses_overwrite(self):
        out = Path(self.tmp.name) / "o.json"
        out.write_text("{}")
        self.assertEqual(oc.main(["--deploy", str(self.repo), "--pin", self.pin, "--out", str(out)]), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
