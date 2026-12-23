"""Tests for f1_survival_stat.sh on planted copies (its F1 root swapped for a temp dir; exactly one occurrence).

    python3 -I -B test_f1_survival_stat.py

Asserts exit codes, the files it leaves and its printed states, never log wording alone: all found -> 0; a missing
file -> 1; a directory in a file's place -> 1; a path under the protected f1b3/prep, a 10th path or a path outside the
root -> 2 with NO stat output; the /dev/shm-style copy is deleted at exit; the script has no listing command.
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "f1_survival_stat.sh"
ROOT = "/pscratch/sd/j/josephrb/fd-f1-20261027"
FILES = ["f1b3/gen5d/genie_v3_ar23_xsec5d.npz", "f1b3/gen5d/genie_v3_ar23_xsec5d.meta.json",
         "f1b3/gen5d/genie_v3_g18_xsec5d.npz", "f1b3/gen5d/genie_v3_g18_xsec5d.meta.json",
         "f1b3/gst/genie_v3_ar23_ALL.gst.root", "f1b3/gst/genie_v3_g18_ALL.gst.root",
         "f1a/graphs_AR23_20i_00_000.root", "f1a/graphs_G18_10a_02_11b.root", "f1a/flux_phi_t_0_100.root"]


class Survival(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.root = self.t / "fd-f1-20261027"

    def tearDown(self):
        self.tmp.cleanup()

    def plant(self, skip=(), as_dir=()):
        for f in FILES:
            p = self.root / f
            p.parent.mkdir(parents=True, exist_ok=True)
            if f in as_dir:
                p.mkdir()
            elif f not in skip:
                p.write_bytes(b"x" * 10)

    def run_copy(self, edit=None):
        text = SCRIPT.read_text()
        self.assertEqual(text.count(f"F1={ROOT}\n"), 1)
        text = text.replace(f"F1={ROOT}\n", f"F1={self.root}\n")
        if edit:
            text = edit(text)
        copy = self.t / "shm-copy.sh"
        copy.write_text(text)
        r = subprocess.run(["bash", str(copy), str(copy)], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                           timeout=60)
        self.assertFalse(copy.exists(), "the staged copy is deleted at exit")
        return r

    def states(self, out):
        return [line.split()[0] for line in out.splitlines() if line.split()[:1] and line.split()[0] in
                ("FOUND", "MISSING", "NOTFILE")]

    def test_all_found_exit_0(self):
        self.plant()
        r = self.run_copy()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.states(r.stdout), ["FOUND"] * 9)

    def test_a_missing_file_exit_1(self):
        self.plant(skip=(FILES[4],))
        r = self.run_copy()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.states(r.stdout).count("MISSING"), 1)
        self.assertEqual(self.states(r.stdout).count("FOUND"), 8)

    def test_a_directory_in_a_files_place_exit_1(self):
        self.plant(as_dir=(FILES[0],))
        r = self.run_copy()
        self.assertEqual(r.returncode, 1)
        self.assertIn("NOTFILE", self.states(r.stdout))

    def test_nothing_planted_all_missing_exit_1(self):
        r = self.run_copy()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.states(r.stdout), ["MISSING"] * 9)

    def refused(self, edit):
        self.plant()
        r = self.run_copy(edit)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(self.states(r.stdout), [], "a refusal stats nothing")
        return r

    def test_a_prep_path_refuses(self):
        self.refused(lambda t: t.replace('"$F1/f1a/flux_phi_t_0_100.root"', '"$F1/f1b3/prep/config-f1.json"'))

    def test_prep_itself_refuses(self):
        self.refused(lambda t: t.replace('"$F1/f1a/flux_phi_t_0_100.root"', '"$F1/f1b3/prep"'))

    def test_a_tenth_path_refuses(self):
        self.refused(lambda t: t.replace('  "$F1/f1a/flux_phi_t_0_100.root"\n',
                                         '  "$F1/f1a/flux_phi_t_0_100.root"\n  "$F1/f1a/other.root"\n'))

    def test_a_path_outside_the_root_refuses(self):
        self.refused(lambda t: t.replace('"$F1/f1a/flux_phi_t_0_100.root"', '"/pscratch/sd/j/josephrb/x.root"'))

    def test_a_dotdot_path_refuses(self):
        self.refused(lambda t: t.replace('"$F1/f1a/flux_phi_t_0_100.root"', '"$F1/f1a/../f1b3/prep/x"'))

    def test_no_listing_command(self):
        code = "\n".join(line for line in SCRIPT.read_text().splitlines() if not line.lstrip().startswith("#"))
        for word in ("ls", "find", "du", "readdir", "tree", "glob", "touch", "cp", "mv"):
            self.assertIsNone(re.search(rf"(^|[\s;|&(`$]){word}(\s|$)", code), word)
        self.assertNotIn("*", code.replace("*..*|*//*|*/)", "").replace('"$F1"/f1b3/prep/*', "")
                         .replace('"$F1"/*)', "").replace("*)", "").replace(") * 10 /", ""), "no glob outside the case patterns")


if __name__ == "__main__":
    unittest.main(verbosity=2)
