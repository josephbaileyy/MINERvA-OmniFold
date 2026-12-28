#!/usr/bin/env python3
"""The copies are what COPIES.json says, and a folder that holds nothing but them gives the older files' numbers, bit for bit,
for every kind of run that these programs do (the small example's invented events)."""
import hashlib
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
DATA = ("nd-unfolding/pv-ladder/readouts/h2_definition.json",
        "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/production-config.ready.json")
CASES = ("central", "replica", "seed_replica", "varied", "flux", "shifted", "response", "period", "start",
         "two_central", "two_replica", "two_shifted",
         "muon_central", "muon_replica", "muon_seed_replica", "muon_varied", "muon_flux", "muon_start", "muon_shifted", "muon_period")


def alone(target):
    """A folder that holds the listed copies, the two data files they read, and no other program."""
    for name in (*copies.listed(ROOT), *DATA):
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, target / name)
    return target


class Copies(unittest.TestCase):
    def test_every_copy_is_its_older_file(self):
        self.assertEqual(copies.problems(), [])

    def test_a_fix_in_one_of_the_two_is_noticed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = alone(Path(folder))
            shutil.copy(ROOT / "unfold/COPIES.json", root / "unfold/COPIES.json")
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


    def test_each_stated_checksum_is_of_the_file_beside_it(self):
        for name, constant, of in (("ens_data_fix.py", "ED_SHA256", "ensemble_data.py"), ("ens_period_fix.py", "EDF_SHA256", "ens_data_fix.py"),
                                   ("evw5d.py", "ESS_SHA", "ess_capture.py")):
            stated = next(x.split('"')[1] for x in (HERE / name).read_text().split("\n") if x.startswith(constant + " = "))
            self.assertEqual(stated, hashlib.sha256((HERE / of).read_bytes()).hexdigest(), name)

    def test_the_two_fix_programs_load_and_accept_the_copies(self):
        """They take only real stored files, so the small example can't run them: load them from the copies alone, and let
        ens_data_fix make its own check of ensemble_data.py before it replaces parts of it."""
        with tempfile.TemporaryDirectory() as folder:
            root = alone(Path(folder))
            code = ("import sys; sys.path.insert(0, sys.argv[1]); import ens_data_fix, ens_period_fix; ens_data_fix.check_frozen(); "
                    "print(*sorted({str(m.__file__) for m in list(sys.modules.values()) if getattr(m, '__file__', None) and sys.argv[2] in str(m.__file__)}), sep='\\n')")
            r = subprocess.run([sys.executable, "-B", "-c", code, str(root / "unfold"), str(root)], capture_output=True, text=True, cwd=folder)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            loaded = [Path(x) for x in r.stdout.split("\n") if x.endswith(".py")]
            self.assertTrue(loaded)
            self.assertEqual({p.parent.name for p in loaded}, {"unfold"})


@unittest.skipUnless(importlib.util.find_spec("lightgbm"), "needs LightGBM")
class SameBits(unittest.TestCase):
    def test_a_folder_of_the_copies_alone_gives_the_same_numbers(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            runs = {"old": [ROOT], "new": [alone(work / "only-unfold"), "--unfold"]}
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
            for case in ("central", "varied", "shifted"):       # the runs that store every event's weight
                stored = sorted(p.relative_to(work / "old") for p in (work / "old" / f"wrapped_{case}").rglob("*.np[yz]"))
                self.assertTrue(stored, case)
                for path in stored:
                    loaded = [np.load(work / run / path, allow_pickle=False) for run in ("old", "new")]
                    for key in loaded[0].files:
                        a, b = (z[key] for z in loaded)
                        if key != "meta":                       # names files and their checksums
                            self.assertEqual((a.dtype, a.shape, a.tobytes()), (b.dtype, b.shape, b.tobytes()), f"{path} {key}")


if __name__ == "__main__":
    unittest.main()
