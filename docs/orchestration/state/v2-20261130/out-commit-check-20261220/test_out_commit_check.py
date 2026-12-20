#!/usr/bin/env python3
"""Tests of out_commit_check.py on a planted repository (no network, nothing outside a temp dir)."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = HERE / "out_commit_check.py"
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t.invalid", GIT_COMMITTER_NAME="t",
           GIT_COMMITTER_EMAIL="t@t.invalid", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")
REL = "receipts/smoke-1"


class Case(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="occ-"))
        self.out = self.d / "OUT"
        (self.out / "launch").mkdir(parents=True)
        (self.out / "s.out").write_text("SUBMITTED main=1 repeat=2\n")
        (self.out / "s.err").write_text("")
        (self.out / "s-rc.txt").write_text("0\n")
        (self.out / "launch" / "x.out").write_text("launch\n")
        self.repo = self.d / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        (self.repo / ".gitignore").write_text("*.out\n*.err\n")
        self.git("add", ".gitignore"); self.git("commit", "-q", "-m", "base")

    def tearDown(self):
        shutil.rmtree(self.d)

    def git(self, *a):
        subprocess.run(["git", *a], cwd=self.repo, env=ENV, check=True, capture_output=True)

    def receipt(self, rename=True):
        r = self.repo / REL
        shutil.copytree(self.out, r)
        if rename:
            for p in list(r.rglob("*")):
                if p.suffix in (".out", ".err"):
                    p.rename(str(p) + ".txt")
        return r

    def commit(self):
        self.git("add", REL); self.git("commit", "-q", "-m", "receipt")

    def run_check(self, *extra):
        p = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(self.out), REL, *extra], cwd=self.repo,
                           env=ENV, capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def test_ok(self):
        self.receipt(); self.commit()
        rc, out = self.run_check()
        self.assertEqual(rc, 0, out)
        self.assertTrue(out.splitlines()[-1].startswith("OUT-COMMIT OK files=4 head="), out)

    def test_an_ignored_out_file_planted_and_skipped_by_git_add_refuses(self):
        self.receipt(rename=False); self.commit()             # the 974122f4 case: git add <dir> skipped *.out, *.err
        rc, out = self.run_check()
        self.assertEqual(rc, 1, out)
        self.assertIn("%s/s.out.txt is not in HEAD" % REL, out)
        self.assertIn("%s/launch/x.out.txt is not in HEAD" % REL, out)
        self.assertIn("git status --ignored is not empty", out)
        self.assertEqual(out.splitlines()[-1], "OUT-COMMIT REFUSED")

    def test_a_changed_byte_refuses(self):
        r = self.receipt(); (r / "s-rc.txt").write_text("1\n"); self.commit()
        rc, out = self.run_check()
        self.assertEqual(rc, 1, out); self.assertIn("s-rc.txt in HEAD is not byte-equal", out)

    def test_staged_but_not_committed_refuses(self):
        self.receipt(); self.git("add", REL)
        rc, out = self.run_check()
        self.assertEqual(rc, 1, out); self.assertIn("is not in HEAD", out)

    def test_a_file_changed_after_the_commit_refuses(self):
        r = self.receipt(); self.commit(); (r / "s-rc.txt").write_text("9\n")
        rc, out = self.run_check()
        self.assertEqual(rc, 1, out); self.assertIn("git status --ignored is not empty", out)

    def test_an_ignored_leftover_in_the_receipt_dir_refuses(self):
        r = self.receipt(); self.commit(); (r / "late.out").write_text("x\n")
        rc, out = self.run_check()
        self.assertEqual(rc, 1, out); self.assertIn("git status --ignored is not empty", out)

    def test_an_extra_file_needs_extra(self):
        r = self.receipt(); (r / "console.txt").write_text("c\n"); self.commit()
        rc, out = self.run_check()
        self.assertEqual(rc, 1, out); self.assertIn("console.txt is in HEAD but not in the OUT", out)
        rc, out = self.run_check("--extra", "console.txt")
        self.assertEqual(rc, 0, out)

    def test_a_missing_extra_refuses(self):
        self.receipt(); self.commit()
        rc, out = self.run_check("--extra", "console.txt")
        self.assertEqual(rc, 1, out); self.assertIn("--extra console.txt is not in HEAD", out)

    def test_a_symlink_in_the_out_refuses(self):
        os.symlink("/etc/hostname", self.out / "link.txt")
        self.receipt(); self.commit()
        rc, out = self.run_check()
        self.assertEqual(rc, 1, out); self.assertIn("is not a regular file", out)

    def test_an_empty_out_refuses(self):
        e = self.d / "EMPTY"; e.mkdir()
        p = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(e), REL], cwd=self.repo, env=ENV,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 1, p.stdout); self.assertIn("holds no files", p.stdout)

    def test_usage(self):
        for a in ([], [str(self.out)], [str(self.out), REL, "x"], ["--extra", str(self.out), REL]):
            p = subprocess.run([sys.executable, "-I", "-B", str(CHECK), *a], cwd=self.repo, env=ENV,
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 2, (a, p.stdout, p.stderr))


if __name__ == "__main__":
    unittest.main()
