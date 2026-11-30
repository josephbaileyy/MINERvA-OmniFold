"""Mutation check for fdbias_d1.py (D1, the director's ruling of 2026-11-30): each mutant is applied to a COPY of the
module in a fresh temporary directory, never in place, and the test file is run there against it. A mutant is killed
when pytest exits non-zero. Each old string must occur exactly once (fail closed).

  python3 -I -B mutants_fdbias_step0.py     (prints one line per mutant and the tally; rc 0 only if all are killed)
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[7]
MOD, TEST = HERE / "fdbias_d1.py", HERE / "test_fdbias_d1.py"

MUTANTS = [
    ("c_L: not carried by sigma", "c_L = pcs * sigma / X_T", "c_L = pcs / X_T"),
    ("b_L: not relative", "b_L = E.mean(axis=0) / X_T", "b_L = E.mean(axis=0)"),
    ("c_F: b_F in its place", "c_F = rc.reshape(-1)", "c_F = R.mean(axis=0)"),
    ("draw term sign", "T = {\"draw\": (b_L - c_L) * X_T,", "T = {\"draw\": (c_L - b_L) * X_T,"),
    ("cons term: F1 Poisson in place of closure", "\"cons\": (c_L - c_F) * X_T,", "\"cons\": (c_L - b_F) * X_T,"),
    ("V: S not over n", "V = np.cov(E, rowvar=False, ddof=1) / E.shape[0] +", "V = np.cov(E, rowvar=False, ddof=1) +"),
    ("V: N not carried by X", "np.cov(R, rowvar=False, ddof=1) / R.shape[0] * np.outer(X_T, X_T)", "np.cov(R, rowvar=False, ddof=1) / R.shape[0]"),
    ("classify: reversed", "return \"DRAWS\" if chi2[\"draw\"] > chi2[\"cons\"] else \"CONSTRUCTION\"", "return \"DRAWS\" if chi2[\"draw\"] < chi2[\"cons\"] else \"CONSTRUCTION\""),
    ("classify: tie to draws", "if chi2[\"draw\"] > chi2[\"cons\"]", "if chi2[\"draw\"] >= chi2[\"cons\"]"),
    ("decide: any draws is A", "dec = \"A\" if vals == {\"DRAWS\"}", "dec = \"A\" if \"DRAWS\" in vals"),
    ("decide: no MIXED", "else \"C\" if vals == {\"CONSTRUCTION\"} else \"MIXED\"", "else \"C\""),
    ("decide: accept missing", "if set(cls) != set(EVALS) or", "if False and set(cls) != set(EVALS) or"),
    ("C-BLIND off", "if _sha(DECL) != DECL_SHA256:", "if False:"),
    ("C-PIN code off", "if _sha(RV) != RV_SHA256:", "if False:"),
    ("pinned: no check", "    if got != want:\n        raise Stop(f\"C-PIN: {path.name} is {got}, pinned {want}\")", "    pass"),
    ("main: overwrite", "if a.out.exists() or a.out.is_symlink():", "if False:"),
]


def main() -> int:
    src = MOD.read_text()
    killed, survived = 0, []
    env = {"PATH": os.environ.get("PATH", ""), "FDBIAS_REPO": str(REPO), "OPENBLAS_NUM_THREADS": "1",
           "OMP_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    for name, old, new in [("BASELINE (unmutated copy; must pass)", "", "")] + MUTANTS:
        if name.startswith("BASELINE"):
            with tempfile.TemporaryDirectory() as d:
                dd = Path(d)
                (dd / MOD.name).write_text(src)
                shutil.copy2(TEST, dd / TEST.name)
                p = subprocess.run([sys.executable, "-I", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                    TEST.name], cwd=dd, env=env, capture_output=True, text=True, timeout=600)
            if p.returncode != 0:
                print(f"BASELINE FAILED:\n{p.stdout[-2000:]}")
                return 3
            print("baseline  passes")
            continue
        if src.count(old) != 1:
            print(f"BAD-MUTANT {name}: old string occurs {src.count(old)} times")
            return 3
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            (dd / MOD.name).write_text(src.replace(old, new))
            shutil.copy2(TEST, dd / TEST.name)
            p = subprocess.run([sys.executable, "-I", "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider",
                                TEST.name], cwd=dd, env=env, capture_output=True, text=True, timeout=600)
        if p.returncode != 0:
            killed += 1
            print(f"killed    {name}")
        else:
            survived.append(name)
            print(f"SURVIVED  {name}")
    print(f"MUTANTS {killed}/{len(MUTANTS)} killed; survived: {survived}")
    return 0 if not survived else 1


if __name__ == "__main__":
    sys.exit(main())
