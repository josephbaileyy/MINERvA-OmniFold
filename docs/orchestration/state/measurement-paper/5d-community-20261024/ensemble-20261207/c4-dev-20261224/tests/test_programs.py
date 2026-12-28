"""The own tests of the programs that C4's development runs use; no hosted check names these files.

    python3 -B tests/test_programs.py [-v]

A file of its own, because launch_suites.py gives every test file 900 seconds and test_c4dev.py needs most of them on GitHub."""
import subprocess
import sys
import unittest
from pathlib import Path

ND = Path(__file__).resolve().parents[8] / "nd-unfolding"


class Programs(unittest.TestCase):
    def test_the_programs_own_tests(self):
        for name in ("test_smooth_rest.py", "test_smooth_dev.py", "test_smooth_select.py", "test_smooth_c4_timing.py"):
            with self.subTest(name):
                got = subprocess.run([sys.executable, "-B", name], cwd=ND, capture_output=True, text=True)
                self.assertEqual(got.returncode, 0, got.stderr[-3000:])
                self.assertRegex(got.stderr, r"(?m)^Ran [1-9][0-9]* tests")


if __name__ == "__main__":
    unittest.main()
