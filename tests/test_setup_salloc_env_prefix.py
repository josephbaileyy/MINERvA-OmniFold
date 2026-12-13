"""setup_salloc_env.sh must export MINERVA_PREFIX before it sources the MINERvA101 setup.

KNOWN_ISSUES row 105: the Arrays A and LL5D guards compare MINERVA_PREFIX with the deploy's
MINERvA101/opt, so the export at setup_salloc_env.sh:20 has to stay. The ENSEMBLE jobs do not
need either untracked setup tree, but they do need that variable.

This test sources a temporary copy of the real script with conda and module stubbed. A stub
MINERvA101/opt/bin/setup.sh reads MINERVA_PREFIX from a child process, so it sees the value only
if it was set AND exported before that source. The mutant tests check that deleting the export,
dropping the `export` keyword, or moving it after the source each make the check fail.
"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "setup_salloc_env.sh"
EXPORT_LINE = re.compile(r'^export MINERVA_PREFIX="\$\{SCRIPT_DIR\}/MINERvA101/opt"$', re.M)
SECOND_SOURCE = 'source "${SCRIPT_DIR}/MINERvA101/opt/bin/setup.sh"'


def prefix_seen_by_minerva_setup(script_text):
    """Source *script_text* from a temp deploy dir; return (expected, seen) MINERVA_PREFIX."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "setup_salloc_env.sh").write_text(script_text)
        stub_dir = root / "MINERvA101" / "opt" / "bin"
        stub_dir.mkdir(parents=True)
        seen = root / "seen.txt"
        # The stub reads the variable in a child process: a plain (unexported) assignment is invisible.
        (stub_dir / "setup.sh").write_text(
            "bash -c 'printf %s \"${MINERVA_PREFIX-UNSET}\"' > \"$SEEN_FILE\"\n")
        driver = ('module() { :; }; conda() { :; }; '
                  'source "$DEPLOY/setup_salloc_env.sh" 2>/dev/null; true')
        env = {"PATH": "/usr/bin:/bin", "HOME": tmp, "SCRATCH": tmp, "DEPLOY": tmp,
               "SEEN_FILE": str(seen), "ROOT628_CONDA": str(root / "no-such-conda")}
        subprocess.run(["bash", "--noprofile", "--norc", "-c", driver], env=env, check=True,
                       timeout=60, stdin=subprocess.DEVNULL)
        got = seen.read_text() if seen.exists() else "STUB-NOT-SOURCED"
        expected = os.path.realpath(root / "MINERvA101" / "opt")
        seen_resolved = os.path.realpath(got) if got.startswith("/") else got
        return expected, seen_resolved


class SetupExportsMinervaPrefix(unittest.TestCase):
    def setUp(self):
        self.text = SCRIPT.read_text()
        self.assertRegex(self.text, EXPORT_LINE, "the MINERVA_PREFIX export line moved or changed")
        self.assertIn(SECOND_SOURCE, self.text, "the MINERvA101 setup source line moved or changed")

    def test_real_script_exports_prefix_before_minerva_setup(self):
        expected, seen = prefix_seen_by_minerva_setup(self.text)
        self.assertEqual(seen, expected)

    def assert_mutant_killed(self, mutant):
        self.assertNotEqual(mutant, self.text, "mutant did not change the script")
        expected, seen = prefix_seen_by_minerva_setup(mutant)
        self.assertNotEqual(seen, expected, "mutant survived: the check would pass without the export")

    def test_mutant_export_deleted_is_killed(self):
        self.assert_mutant_killed(EXPORT_LINE.sub("", self.text, count=1))

    def test_mutant_export_keyword_dropped_is_killed(self):
        self.assert_mutant_killed(EXPORT_LINE.sub(
            lambda m: m.group(0)[len("export "):], self.text, count=1))

    def test_mutant_export_after_minerva_setup_is_killed(self):
        line = EXPORT_LINE.search(self.text).group(0)
        moved = EXPORT_LINE.sub("", self.text, count=1).replace(
            SECOND_SOURCE, SECOND_SOURCE + "\n" + line, 1)
        self.assert_mutant_killed(moved)


if __name__ == "__main__":
    unittest.main()
