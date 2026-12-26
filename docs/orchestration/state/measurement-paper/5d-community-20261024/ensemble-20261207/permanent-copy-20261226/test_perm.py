#!/usr/bin/env python3
"""Tests of the permanent copies' scripts. Local: no NERSC, no real input.

    python3 -B test_perm.py

For each copy: the committed files are what mk_perm.py writes; the derived package passes the tests of the package it comes from, from the submit to the
fetch; and the program that copies is byte for byte the one that copied the 62 input files."""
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
import mk_perm as MP  # noqa: E402

COPY_INPUTS = "f1a09193d2a62bac966cfe9c503b87a43483b904d9b09f999f5e74e4ce6604b2"


class Perm(unittest.TestCase):
    def test_the_committed_files_and_the_derived_tests(self):
        self.assertEqual(sorted(p.name for p in PKG.iterdir() if p.is_dir() and p.name.startswith("permcopy")), sorted(MP.COPIES))
        for copy in MP.COPIES:
            with self.subTest(copy=copy), tempfile.TemporaryDirectory() as d:
                made = MP.package(REPO, copy)
                self.assertEqual(hashlib.sha256(made["copy_inputs.py"]).hexdigest(), COPY_INPUTS)
                for n in ("files.tsv", "submit_remote.sh", "fetch_remote.sh", f"connect_{copy}.sh"):
                    self.assertEqual((PKG / copy / n).read_bytes(), made[n], n)
                for n, b in made.items():
                    (Path(d) / n).write_bytes(b)
                r = subprocess.run([sys.executable, "-B", f"{d}/test_launch.py"], capture_output=True, text=True, timeout=600, env={**os.environ, "IC_REPO": REPO})
                self.assertEqual(r.returncode, 0, r.stderr[-3000:])
                self.assertRegex(r.stderr, r"Ran 7 tests in ")

    def test_a_wrong_size_or_sum_stops_the_list(self):
        real = MP.show
        self.addCleanup(setattr, MP, "show", real)
        sha = b"587358a997860d61533dac0610c2098ad2e999b861858c8756714cdb440518d3"       # the first file of the set pool
        for where, old, new in (("/pool-", b"75162272", b"75162273"), ("/pool-", sha, b"0" * 64), ("home", sha, b"0" * 64), ("/pool-", b"pool_b5.npy", b"pool_b6.npy")):
            def changed(repo, path):
                b = real(repo, path)
                hit = path.endswith("copyhome-20261222/files.tsv") if where == "home" else where in path
                if hit:
                    self.assertIn(old, b)
                return b.replace(old, new) if hit else b
            MP.show = changed
            with self.assertRaises(SystemExit):
                MP.table(REPO, "permcopy1")


if __name__ == "__main__":
    unittest.main()
