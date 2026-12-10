#!/usr/bin/env python3
"""Tests of cert_output_lint.py: its self-test, and the real check end to end on staged files in a scratch repo."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import importlib.util
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

LINT = Path(__file__).resolve().parent / "cert_output_lint.py"
LISTING = "k.pub:\n  " + "Signing" + " CA: RSA SHA256:abc\n  " + "Key" + " ID: \"u\"\n  Valid: from a to b\n"


def git(repo, *args):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)


class CertOutputLint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "r"
        self.repo.mkdir()
        git(self.repo, "init", "-q")

    def tearDown(self):
        self.tmp.cleanup()

    def run_lint(self):
        return subprocess.run([sys.executable, str(LINT)], cwd=self.repo, capture_output=True, text=True)

    def test_self_test_passes(self):
        r = subprocess.run([sys.executable, str(LINT), "--self-test"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_widened_exemption_list_fails_the_self_test(self):
        spec = importlib.util.spec_from_file_location("cert_output_lint_t", LINT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.EXEMPT = mod.EXEMPT | {"docs/a-new-cert.txt"}
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(mod.self_test(), 1)
        self.assertIn("not the 33", out.getvalue())

    def test_a_staged_listing_is_refused_and_named(self):
        (self.repo / "receipts").mkdir()
        (self.repo / "receipts" / "cert.txt").write_text(LISTING)
        git(self.repo, "add", "receipts/cert.txt")
        r = self.run_lint()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("receipts/cert.txt", r.stdout)

    def test_the_one_line_summary_passes(self):
        (self.repo / "cert-check.txt").write_text("cert check rc=0, valid until 2026-12-10T13:00:29\n")
        git(self.repo, "add", "cert-check.txt")
        r = self.run_lint()
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_an_unstaged_listing_is_not_this_commits_business(self):
        (self.repo / "cert.txt").write_text(LISTING)
        r = self.run_lint()
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
