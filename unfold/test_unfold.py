#!/usr/bin/env python3
"""The copies are what COPIES.json says, and a folder that holds nothing but them gives the older files' numbers, bit for bit,
for every kind of run that these programs do (the small example's invented events)."""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import copies  # noqa: E402

RUNNER = ROOT / "reproduction/minimal/small_case/run_case.py"
CASES = ("central", "replica", "seed_replica", "varied", "flux", "shifted", "response", "period", "start",
         "two_central", "two_replica", "two_shifted")


def alone(target):
    """A folder that holds the listed copies and nothing else."""
    for name in copies.listed(ROOT):
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, target / name)
    return target


class Copies(unittest.TestCase):
    def test_every_copy_is_its_older_file(self):
        self.assertEqual(copies.problems(), [])

    def test_a_fix_in_one_of_the_two_is_noticed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = alone(Path(folder))
            for name in ("unfold/COPIES.json",):
                shutil.copy(ROOT / name, root / name)
            for entry in copies.listed(ROOT).values():
                (root / entry["from"]).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / entry["from"], root / entry["from"])
            self.assertEqual(copies.problems(root), [])
            for changed in ("nd-unfolding/s5c_unfold.py", "unfold/s5c_unfold.py", "nd-unfolding/s5n_pseudo.py", "unfold/s5n_pseudo.py"):
                before = (root / changed).read_bytes()
                (root / changed).write_bytes(before + b"# a fix\n")
                self.assertEqual(len(copies.problems(root)), 1, changed)
                (root / changed).write_bytes(before)
            (root / "unfold/extra.py").write_text("")
            self.assertEqual(copies.problems(root), ["unfold/extra.py: not listed in COPIES.json"])


@unittest.skipUnless(importlib.util.find_spec("lightgbm"), "needs LightGBM")
class SameBits(unittest.TestCase):
    def test_a_folder_of_the_copies_alone_gives_the_same_numbers(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            runs = {"old": [ROOT, "--bare"], "new": [alone(work / "only-unfold"), "--unfold"]}
            for name, (root, *flags) in runs.items():
                r = subprocess.run([sys.executable, "-B", str(RUNNER), "--root", str(root), "--out", str(work / name), "--only",
                                    ",".join(CASES), *flags], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
                self.assertIn("0 files from elsewhere", r.stdout)
            for case in CASES:
                products = sorted(p.relative_to(work / "old") for p in (work / "old" / case).glob("*.npz"))
                self.assertEqual(len(products), 1, case)
                with np.load(work / "old" / products[0]) as old, np.load(work / "new" / products[0]) as new:
                    a, b = old["xsec_flat"], new["xsec_flat"]
                    self.assertEqual((a.dtype, a.shape, a.tobytes()), (b.dtype, b.shape, b.tobytes()), case)


if __name__ == "__main__":
    unittest.main()
