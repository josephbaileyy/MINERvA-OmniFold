"""Mutation check for fdbias_step0.py (FDBIAS-DECLARATION.md rev 1 sec. 6): each mutant is applied to a COPY of the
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
MOD, TEST = HERE / "fdbias_step0.py", HERE / "test_fdbias_step0.py"

MUTANTS = [
    ("beta: drop the mean-noise subtraction", "beta = (p ** 2 - s / n) / lam", "beta = (p ** 2) / lam"),
    ("beta: noise of one draw, not of the mean", "beta = (p ** 2 - s / n) / lam", "beta = (p ** 2 - s) / lam"),
    ("S: ddof 0", "S = np.cov(E, rowvar=False, ddof=1)\n    p = U.T @ b",
     "S = np.cov(E, rowvar=False, ddof=0)\n    p = U.T @ b"),
    ("phi: not over lambda", "phi = s / lam", "phi = s"),
    ("dset: full total, not frac", "cum >= frac * total", "cum >= total"),
    ("dset: strict reach", "cum >= frac * total", "cum > frac * total"),
    ("dset: ascending order", "order = np.argsort(-beta, kind=\"stable\")", "order = np.argsort(beta, kind=\"stable\")"),
    ("dset: allow total <= 0", "if not (math.isfinite(total) and total > 0):\n        return None",
     "if not math.isfinite(total):\n        return None"),
    ("reading: (phi - 1)+ unclipped", "np.clip(np.asarray(phi, np.float64) - 1.0, 0.0, None)",
     "np.asarray(phi, np.float64) - 1.0"),
    ("reading: bias boundary strict", "ratio >= BIAS_RATIO", "ratio > BIAS_RATIO"),
    ("reading: scatter boundary strict", "ratio <= SCATTER_RATIO", "ratio < SCATTER_RATIO"),
    ("reading: zero denominator always bias", "cls = \"bias-dominated\" if num > 0 else \"scatter-dominated\"",
     "cls = \"bias-dominated\""),
    ("go/stop: mixed stops", "not in (\"bias-dominated\", \"mixed\")", "not in (\"bias-dominated\",)"),
    ("go/stop: scatter goes", "not in (\"bias-dominated\", \"mixed\")",
     "not in (\"bias-dominated\", \"mixed\", \"scatter-dominated\")"),
    ("go/stop: sum(beta) >= 0", "if not r[\"split_all\"][\"num\"] > 0:", "if not r[\"split_all\"][\"num\"] >= 0:"),
    ("go/stop: ignore a not-done evaluation", "            why.append(f\"{e}: not done\")\n            continue",
     "            continue"),
    ("go/stop: ignore missing evaluations", "    if set(evals) != set(EVALS):", "    if False:"),
    ("oracle: drop tau's term in D", "D = float((np.mean((E @ w) ** 2) + w @ C_add @ w) / (q * NDF))",
     "D = float((np.mean((E @ w) ** 2)) / (q * NDF))"),
    ("oracle: t to c without (1 - t)", "c = t / (q * (1.0 - t))", "c = t / q"),
    ("oracle: reachable at t = 1", "if not t < 1.0:", "if not t <= 1.0:"),
    ("oracle: skip solve_t", "    out.update(solve_t(M0, D, q))\n", "    out.update(reachable=True, t=0.0, c=0.0, cq=0.0)\n"),
    ("oracle: c > 0 when M0 <= 1", "if M0 <= 1.0:", "if M0 <= 0.0:"),
    ("m_full: drop tau", "+ np.trace(np.linalg.solve(C, C_add))) / NDF)", ") / NDF)"),
    ("chi2 tail: one term short", "for i in range(1, k // 2):", "for i in range(1, k // 2 - 1):"),
    ("consistency: relative bias not carried", "b1 = np.asarray(bias_rel, np.float64) * X_T",
     "b1 = np.asarray(bias_rel, np.float64)"),
    ("consistency: draws' covariance not over n", "S_mean = np.cov(E, rowvar=False, ddof=1) / E.shape[0]",
     "S_mean = np.cov(E, rowvar=False, ddof=1)"),
    ("C-BLIND off", "if _sha(DECL) != DECL_SHA256:", "if False:"),
    ("C-PIN of regrade_vf off", "if _sha(RV_DIR / \"regrade_vf.py\") != RV_SHA256:", "if False:"),
    ("pinned: no check", "    if got != want:\n        raise Stop(f\"C-PIN: {path.name} is {got}, pinned {want}\")",
     "    pass"),
    ("main: overwrite an existing out", "if a.out.exists() or a.out.is_symlink():", "if False:"),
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
