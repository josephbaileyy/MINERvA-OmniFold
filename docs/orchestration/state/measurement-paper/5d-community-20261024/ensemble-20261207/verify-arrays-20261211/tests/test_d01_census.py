"""Tests for d01_census.py (the D01 fleet-power mirror check and the POWER-SKIP baseline census of this package's
mutant runners). Each case plants its own git repo or package dirs under a temp dir and calls the real functions.

Run:  python3 -B tests/test_d01_census.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d01_census  # noqa: E402

FP = d01_census.FLEET_POWER
GITENV = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="t",
              GIT_AUTHOR_EMAIL="t@t.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t.invalid")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env=GITENV).stdout.strip()


class FleetPowerWhole(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp(prefix="d01t-"))
        self.addCleanup(shutil.rmtree, self.td)
        self.repo = self.td / "repo"
        (self.repo / FP / "sub").mkdir(parents=True)
        (self.repo / FP / "render_power.py").write_text("x = 1\n")
        (self.repo / FP / "sub" / "power_linux.sh").write_text("true\n")
        (self.repo / "other.txt").write_text("o\n")
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "c")
        self.rev = git(self.repo, "rev-parse", "HEAD")
        self.root = self.td / "root"
        shutil.copytree(self.repo / FP, self.root / FP)

    def test_a_whole_copy_passes(self):
        self.assertIsNone(d01_census.fleet_power_whole(self.repo, self.rev, self.root))

    def test_a_missing_file_is_named(self):
        (self.root / FP / "sub" / "power_linux.sh").unlink()
        why = d01_census.fleet_power_whole(self.repo, self.rev, self.root)
        self.assertIn("missing", why)
        self.assertIn(FP + "/sub/power_linux.sh", why)

    def test_an_extra_file_is_named(self):
        (self.root / FP / "planted.py").write_text("y\n")
        why = d01_census.fleet_power_whole(self.repo, self.rev, self.root)
        self.assertIn(FP + "/planted.py", why)

    def test_no_fleet_power_dir_in_the_mirror(self):
        shutil.rmtree(self.root / FP)
        why = d01_census.fleet_power_whole(self.repo, self.rev, self.root)
        self.assertIn(FP + "/render_power.py", why)

    def test_a_rev_without_fleet_power(self):
        git(self.repo, "rm", "-q", "-r", FP)
        git(self.repo, "commit", "-q", "-m", "drop")
        why = d01_census.fleet_power_whole(self.repo, git(self.repo, "rev-parse", "HEAD"), self.root)
        self.assertIn("lists no", why)


SUITE = '''import unittest
class A(unittest.TestCase):
    def test_one(self):
        pass
    def test_two(self):
        {two}
class B(unittest.TestCase):
    def test_three(self):
        pass
if __name__ == "__main__":
    unittest.main({main})
'''


class Gate(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp(prefix="d01g-"))
        self.addCleanup(shutil.rmtree, self.td)

    def pkg(self, name, two="pass", main=""):
        d = self.td / name
        (d / "tests").mkdir(parents=True)
        (d / "tests" / "test_x.py").write_text(SUITE.format(two=two, main=main))
        return d

    def gate(self, copy, live):
        return d01_census.gate(copy, live, ["tests/test_x.py"], None, 120)

    def test_a_clean_suite_passes_with_its_census_line(self):
        bad, lines = self.gate(self.pkg("c"), self.pkg("l"))
        self.assertIsNone(bad)
        self.assertEqual(lines, ["BASELINE CENSUS test_x.py: Ran 3 = loader, 0 skip(s), mirror = live dir"])

    def test_the_same_skip_in_both_passes_and_names_its_reason(self):
        two = 'self.skipTest("no os.chflags on this platform")'
        bad, lines = self.gate(self.pkg("c", two), self.pkg("l", two))
        self.assertIsNone(bad)
        self.assertIn("1 skip(s)", lines[0])
        self.assertIn("no os.chflags on this platform", lines[0])

    def test_a_power_predicate_skip_is_bad(self):
        two = 'self.skipTest("the fleet power predicate refuses on this host")'
        bad, _ = self.gate(self.pkg("c", two), self.pkg("l", two))
        self.assertIn("skip on the power predicate", bad)

    def test_a_skip_only_in_the_mirror_is_bad(self):
        bad, _ = self.gate(self.pkg("c", 'self.skipTest("mirror only")'), self.pkg("l"))
        self.assertIn("the mirror's skips differ", bad)
        self.assertIn("mirror only", bad)

    def test_a_skip_only_in_the_live_dir_is_bad(self):
        bad, _ = self.gate(self.pkg("c"), self.pkg("l", 'self.skipTest("live only")'))
        self.assertIn("missing", bad)
        self.assertIn("live only", bad)

    def test_a_direct_run_that_runs_fewer_than_the_loader_is_bad(self):
        main = 'defaultTest="A"'
        bad, _ = self.gate(self.pkg("c", main=main), self.pkg("l", main=main))
        self.assertIn("the direct run ran ['2'] tests, the loader finds 3", bad)

    def test_a_failing_suite_fails_the_census(self):
        bad, _ = self.gate(self.pkg("c", "self.fail('x')"), self.pkg("l"))
        self.assertIn("a census run failed (direct False, mirror False, live True)", bad)

    def test_a_failing_live_suite_fails_the_census(self):
        bad, _ = self.gate(self.pkg("c"), self.pkg("l", "self.fail('x')"))
        self.assertIn("live False", bad)

    def test_the_first_bad_suite_stops_the_gate(self):
        c, l = self.pkg("c"), self.pkg("l")
        (c / "tests" / "test_y.py").write_text(SUITE.format(two='self.skipTest("power predicate refuses")', main=""))
        (l / "tests" / "test_y.py").write_text(SUITE.format(two='self.skipTest("power predicate refuses")', main=""))
        bad, lines = d01_census.gate(c, l, ["tests/test_x.py", "tests/test_y.py"], None, 120)
        self.assertIn("test_y.py", bad)
        self.assertEqual(len(lines), 1)


if __name__ == "__main__":
    unittest.main()
