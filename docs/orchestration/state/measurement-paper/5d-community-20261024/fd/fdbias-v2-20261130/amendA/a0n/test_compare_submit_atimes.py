#!/usr/bin/env python3
"""Synthetic tests for compare_submit_atimes.py: a throwaway git repo holds a readset at a commit, and the atime files
are written per case. Run: python3 -I -B test_compare_submit_atimes.py"""
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_submit_atimes as C  # noqa: E402

READSET = ("truth\trole\tread_mode\tpath\tsha256\n"
           "-\tinputs\tnoatime\t/s/in.npz\taa\n"
           "W1\tproduct\tplain\t/s/p one.npz\tbb\n"
           "W2\tproduct\tplain\t/s/p2.npz\tcc\n"
           "W1\tfine-rho\tnoatime\t/s/rho.npz\tdd\n")
BASE = "1796623296\n100 10 /s/p one.npz\n200 20 /s/p2.npz\n300 30 /s/in.npz\n"


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.tmp.name) / "r"
        cls.repo.mkdir()
        g = ["git", "-C", str(cls.repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid"]
        subprocess.run(g + ["init", "-q"], check=True)
        (cls.repo / "rs.tsv").write_text(READSET)
        subprocess.run(g + ["add", "rs.tsv"], check=True)
        subprocess.run(g + ["commit", "-q", "-m", "m"], check=True)
        cls.m = subprocess.run(g + ["rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        (cls.repo / "rs.tsv").write_text(READSET.replace("product\tplain\t/s/p2.npz", "inputs\tplain\t/s/p2.npz"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, new, base=BASE, m=None, readset="rs.tsv"):
        d = Path(self.tmp.name)
        (d / "base.txt").write_text(base)
        (d / "new.txt").write_text(new)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = C.main(["--repo", str(self.repo), "--m", m or self.m, "--readset", readset,
                         str(d / "base.txt"), str(d / "new.txt")])
        return rc, out.getvalue(), err.getvalue()

    def test_equal(self):
        rc, out, _ = self.run_case("1796700000\n100 10 /s/p one.npz\n200 20 /s/p2.npz\n999 30 /s/in.npz\n")
        self.assertEqual(rc, 0)
        self.assertEqual(out.splitlines()[-1], "equal")
        self.assertIn("2 product rows", out)

    def test_readset_is_read_at_m_not_the_working_tree(self):
        rc, out, _ = self.run_case("1\n100 10 /s/p one.npz\n201 20 /s/p2.npz\n")
        self.assertEqual(rc, 1)
        self.assertIn("moved /s/p2.npz 200 -> 201", out)

    def test_moved_size_and_missing(self):
        rc, out, _ = self.run_case("1\n100 11 /s/p one.npz\n")
        self.assertEqual(rc, 1)
        self.assertIn("size /s/p one.npz 10 -> 11", out)
        self.assertIn("missing-new /s/p2.npz", out)
        rc, out, _ = self.run_case(BASE, base="1\n200 20 /s/p2.npz\n")
        self.assertEqual(rc, 1)
        self.assertIn("missing-base /s/p one.npz", out)

    def test_refusals(self):
        for new in ("", "notepoch\n", "1\n100 /s/x\n", "1\nx 10 /s/p2.npz\n", "1\n1 1 /s/a\n1 1 /s/a\n"):
            rc, out, err = self.run_case(new)
            self.assertEqual(rc, 2, new)
            self.assertIn("REFUSED", err)
            self.assertNotIn("equal", out)
        rc, _, err = self.run_case(BASE, m="0" * 40)
        self.assertEqual(rc, 2)
        rc, _, err = self.run_case(BASE, readset="absent.tsv")
        self.assertEqual(rc, 2)

    def test_empty_readset_and_non_ascii_digits_refuse(self):
        """Read #1806 finding 4: an empty readset blob and a non-ASCII digit refuse with rc 2, never a crash."""
        g = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid"]
        (self.repo / "empty.tsv").write_text("")
        subprocess.run(g + ["add", "empty.tsv"], check=True)
        subprocess.run(g + ["commit", "-q", "-m", "e"], check=True)
        m2 = subprocess.run(g + ["rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        rc, _, err = self.run_case(BASE, m=m2, readset="empty.tsv")
        self.assertEqual(rc, 2)
        self.assertIn("absent (empty file)", err)
        for new in ("1\n100 1\u00b2 /s/p2.npz\n", "\u00b9\n100 10 /s/p2.npz\n"):
            rc, out, err = self.run_case(new)
            self.assertEqual(rc, 2, new)
            self.assertIn("REFUSED", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
