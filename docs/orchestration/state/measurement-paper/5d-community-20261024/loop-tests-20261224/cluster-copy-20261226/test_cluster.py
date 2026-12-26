#!/usr/bin/env python3
"""Tests of the cluster file's copy. Local: no NERSC, no real input.

    python3 -B test_cluster.py

The committed files are what mk_cluster.py writes; the program that copies is byte for byte the one of #2920; the derived package passes that package's
tests, from the submit to the fetch; and the list names the one file, path and sum as the loop tests' job expects them."""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent
REPO = str(PKG.parents[6])
sys.path.insert(0, str(PKG))
import mk_cluster as MC  # noqa: E402

COPY_INPUTS = "f1a09193d2a62bac966cfe9c503b87a43483b904d9b09f999f5e74e4ce6604b2"


class Cluster(unittest.TestCase):
    def test_the_committed_files_and_the_derived_tests(self):
        made = MC.package(REPO)
        self.assertEqual(hashlib.sha256(made["copy_inputs.py"]).hexdigest(), COPY_INPUTS)
        for n in MC.WRITTEN:
            self.assertEqual((PKG / n).read_bytes(), made[n], n)
        with tempfile.TemporaryDirectory() as d:
            for n, b in made.items():
                (Path(d) / n).write_bytes(b)
            r = subprocess.run([sys.executable, "-B", f"{d}/test_launch.py"], capture_output=True, text=True, timeout=600, env={**os.environ, "IC_REPO": REPO})
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        self.assertRegex(r.stderr, r"Ran 7 tests in ")

    def test_the_list(self):
        rows = [x.split("\t") for x in (PKG / "files.tsv").read_text().splitlines()]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][3], "6558953264")
        code = (Path(REPO) / "nd-unfolding/loop_tests/lp_probe.py").read_text()          # the job that will read the file
        self.assertIn(f'\nCLOUDS = "{MC.SCRATCH}{rows[1][2]}"', code)
        self.assertIn(f'\nCLOUDS_SHA256 = "{rows[1][4]}"', code)

    def test_a_changed_record_or_tool_stops_it(self):
        real = MC.show
        self.addCleanup(setattr, MC, "show", real)
        for where, old, new in ((MC.SUM_RECORD, b"of_inputs_pc_fullcloud.npz", b"of_inputs_pc.npz"), (MC.SUM_RECORD, b'"exit_code": 0', b'"exit_code": 1'),
                                (MC.SIZE_RECORD, b"**6,558,953,264 B**", b"6.6 GB"), (MC.OLD + "job.sh", b"inputs139-20261227", b"inputs139-x")):
            def changed(repo, path):
                b = real(repo, path)
                if path == where:
                    self.assertIn(old, b)
                    b = b.replace(old, new)
                return b
            MC.show = changed
            with self.subTest(new=new), self.assertRaises(SystemExit):
                MC.package(REPO)


if __name__ == "__main__":
    unittest.main()
