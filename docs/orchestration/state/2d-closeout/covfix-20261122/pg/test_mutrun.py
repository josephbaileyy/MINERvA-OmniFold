"""mutrun.classify on recorded lines (the director's ruling on x19's M47, 2026-12-05).

An import or collection error is INVALID only when unittest's own loader class names the error; a test whose name
holds "loader" is not one. Both lines come from committed logs, never typed here:
- M47's ERROR line, from tune-support/x19-m47/m47_probe.out (M47 applied alone in mutrun's own sandbox at ed97b890:
  the mutated code's Refusal in setUp, which the KILL RULE counts as detectable behaviour);
- a real _FailedTest import error, from the selective-io campaign's committed log (sb1-prep_test_branch_select.txt).
Run: python3 -B test_mutrun.py   (from this directory)
"""
import importlib.util
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("mutrun", HERE / "mutrun.py")
R = importlib.util.module_from_spec(_s)
_s.loader.exec_module(R)
M47_OUT = HERE / "tune-support" / "x19-m47" / "m47_probe.out"
FAILED_TEST_LOG = (R.REPO / "docs/orchestration/state/next-preparation-20261009/selective-io/logs/full"
                   / "frozen-at-head-a35b1a3f/sb1-prep_test_branch_select.txt")


def recorded(path, pattern):
    found = re.findall(pattern, path.read_text(), re.M)
    assert len(found) == 1, (path, pattern, len(found))
    return found[0]


class Classify(unittest.TestCase):
    def test_m47s_recorded_error_is_a_kill(self):
        line = recorded(M47_OUT, r"ERROR: test_loader_and_shell_hooks_refuse \([^)]*\)")
        self.assertEqual(line, "ERROR: test_loader_and_shell_hooks_refuse "
                               "(test_covfix_pg.Replay.test_loader_and_shell_hooks_refuse)")
        self.assertIn("loader", line.split("(", 1)[1])          # what the old `"loader" in c` matched
        self.assertEqual(R.classify(1, line + "\n", False), ("KILLED", "test_loader_and_shell_hooks_refuse (error)"))

    def test_a_recorded_failed_test_is_invalid(self):
        line = recorded(FAILED_TEST_LOG, r"^ERROR: \S+ \(unittest\.loader\._FailedTest[^)]*\)$")
        self.assertEqual(R.classify(1, line + "\n", False),
                         ("INVALID", "an import or collection error: test_branch_select"))
        text = FAILED_TEST_LOG.read_text()                       # the whole recorded block, its ImportError too
        self.assertEqual(R.classify(1, text, False)[0], "INVALID")


if __name__ == "__main__":
    unittest.main()
