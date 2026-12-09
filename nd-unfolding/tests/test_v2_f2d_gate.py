"""Tests for v2_f2d_gate.require_committed, on a tiny temporary git repository."""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
import v2_f2d_gate as vg  # noqa: E402


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid", *args],
                          check=True, capture_output=True, text=True).stdout


class Gate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "r"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "receipts").mkdir()
        self.rec = self.repo / "receipts" / "support.json"
        self.rec.write_text('{"K": 3}\n')
        git(self.repo, "add", "receipts/support.json")
        git(self.repo, "commit", "-q", "-m", "support receipt")

    def tearDown(self):
        self.tmp.cleanup()

    def test_committed_passes_and_reports(self):
        out = vg.require_committed(self.repo, self.rec)
        self.assertEqual(out["head"], git(self.repo, "rev-parse", "HEAD").strip())
        self.assertEqual(out["path"], "receipts/support.json")
        self.assertEqual(out["sha256"], hashlib.sha256(self.rec.read_bytes()).hexdigest())
        self.assertEqual(out["blob"], git(self.repo, "rev-parse", "HEAD:receipts/support.json").strip())
        self.assertEqual(vg.require_committed(self.repo, self.rec, out["sha256"])["sha256"], out["sha256"])

    def test_expected_sha(self):
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, self.rec, "0" * 64)

    def test_changed_on_disk(self):
        self.rec.write_text('{"K": 4}\n')
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, self.rec)

    def test_change_hidden_from_status(self):
        """skip-worktree hides an edit from git status; the byte comparison still sees it."""
        git(self.repo, "update-index", "--skip-worktree", "receipts/support.json")
        self.rec.write_text('{"K": 5}\n')
        self.assertEqual(git(self.repo, "status", "--porcelain=v1", "--untracked-files=all").strip(), "")
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, self.rec)

    def test_outside_file_named_like_a_tracked_one(self):
        (self.repo / "same.json").write_text("{}\n")
        git(self.repo, "add", "same.json")
        git(self.repo, "commit", "-q", "-m", "same")
        outside = Path(self.tmp.name) / "same.json"
        outside.write_text("{}\n")
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, outside)

    def test_repo_must_be_the_top_level(self):
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo / "receipts", self.rec)

    def test_staged_change(self):
        self.rec.write_text('{"K": 4}\n')
        git(self.repo, "add", "receipts/support.json")
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, self.rec)

    def test_other_untracked_file(self):
        (self.repo / "receipts" / "stray.json").write_text("{}")
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, self.rec)

    def test_other_tracked_file_modified(self):
        other = self.repo / "other.txt"
        other.write_text("a")
        git(self.repo, "add", "other.txt")
        git(self.repo, "commit", "-q", "-m", "other")
        other.write_text("b")
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, self.rec)

    def test_untracked_record(self):
        new = self.repo / "receipts" / "frozen.json"
        new.write_text("{}")
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, new)

    def test_missing_and_outside(self):
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, self.repo / "receipts" / "none.json")
        outside = Path(self.tmp.name) / "x.json"
        outside.write_text("{}")
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, outside)

    def test_committed_then_deleted_from_head(self):
        git(self.repo, "rm", "-q", "--cached", "receipts/support.json")
        git(self.repo, "commit", "-q", "-m", "untrack")
        with self.assertRaises(vg.GateRefusal):
            vg.require_committed(self.repo, self.rec)


if __name__ == "__main__":
    unittest.main()
