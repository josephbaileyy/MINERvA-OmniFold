"""Mutation check for fdbias_dcheck.py (the (d') check, the director's ruling of 2026-11-30): each mutant is applied to a COPY of the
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
MOD, TEST = HERE / "fdbias_dcheck.py", HERE / "test_fdbias_dcheck.py"

MUTANTS = [
    ("S: ddof 0", "S = np.cov(E, rowvar=False, ddof=1) / n", "S = np.cov(E, rowvar=False, ddof=0) / n"),
    ("S: not over n", "S = np.cov(E, rowvar=False, ddof=1) / n", "S = np.cov(E, rowvar=False, ddof=1)"),
    ("N: not over m", "N = np.cov(R, rowvar=False, ddof=1) / m * np.outer(X, X)", "N = np.cov(R, rowvar=False, ddof=1) * np.outer(X, X)"),
    ("N: not carried by X", "N = np.cov(R, rowvar=False, ddof=1) / m * np.outer(X, X)", "N = np.cov(R, rowvar=False, ddof=1) / m"),
    ("d: F1 bias not carried by X", "d = E.mean(axis=0) - R.mean(axis=0) * X\n", "d = E.mean(axis=0) - R.mean(axis=0)\n"),
    ("chi2: diagonal N as the primary", "chi2 = float(d @ np.linalg.solve(V, d))", "chi2 = float(d @ np.linalg.solve(Vd, d))"),
    ("diag form: full N", "Vd = S + np.diag(np.diag(N))", "Vd = S + N"),
    ("batch: N not over m", "N = np.einsum(\"kmi,kmj->kij\", Rc, Rc) / (m - 1) / m * np.outer(X, X)[None]", "N = np.einsum(\"kmi,kmj->kij\", Rc, Rc) / (m - 1) * np.outer(X, X)[None]"),
    ("boot: E not centred", "E0 = np.asarray(E, np.float64) - np.mean(E, axis=0)", "E0 = np.asarray(E, np.float64)"),
    ("boot: R not centred", "R0 = np.asarray(R, np.float64) - np.mean(R, axis=0)", "R0 = np.asarray(R, np.float64)"),
    ("boot: strict exceedance", "exceed += int(np.sum(c >= chi2))", "exceed += int(np.sum(c > chi2 + 1e9))"),
    ("boot: no +1", "\"p_boot\": (1 + exceed) / (1 + n_boot)", "\"p_boot\": exceed / n_boot"),
    ("decide: <= threshold", "if p < P_DECIDE)", "if p <= P_DECIDE)"),
    ("decide: all, not any", "\"PERSISTS\" if hit else \"DISSOLVES\"", "\"PERSISTS\" if len(hit) == len(ps) else \"DISSOLVES\""),
    ("decide: accept missing evaluations", "if set(ps) != set(EVALS) or", "if False and set(ps) != set(EVALS) or"),
    ("check_f1: no refusal", "    if R.shape != (int(rec[\"n_experiments\"]), NDF) or not all(rv.within(v, F1_REL) for v in out.values()):", "    if False:"),
    ("C-BLIND off", "if _sha(DECL) != DECL_SHA256:", "if False:"),
    ("C-PIN code off", "    if _sha(_path) != _want:", "    if False:"),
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
