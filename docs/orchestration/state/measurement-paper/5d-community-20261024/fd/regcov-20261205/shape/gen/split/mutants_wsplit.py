#!/usr/bin/env python3
"""Mutant receipt for wsplit.py: each mutant is one textual change to a COPY of wsplit.py in a temporary directory
(never the live tree); test_wsplit.py runs against it with WSPLIT_PATH. The unmutated copy runs first and must pass.

Run: REGCOV_REPO=<worktree> python3 -I mutants_wsplit.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "wsplit.py").read_text()
MUTANTS = [
    ("edge-check-gone", "            if lo not in edges or hi not in edges:\n", "            if False:\n"),
    ("count-check-gone", "        if int(m.sum()) != CELLS[name]:\n", "        if False:\n"),
    ("identity-b-gone", "\"W1+W2+W3=(b)\": np.array_equal(X[0] + X[1] + X[2], b)", "\"W1+W2+W3=(b)\": True"),
    ("identity-b1-gone", "\"W1=(b1)\": np.array_equal(X[0], b1)", "\"W1=(b1)\": True"),
    ("identity-E-gone", "checks[f\"{w}E1+{w}E2={w}\"] = np.array_equal(X[3 + 2 * j] + X[4 + 2 * j], X[j])",
     "checks[f\"{w}E1+{w}E2={w}\"] = True"),
    ("exceeds-T-gone", "    if np.any(U[:-1] > U[-1][None, :]):\n", "    if False:\n"),
    ("kappa-not-relative", "kappa = s[i] / sg[i]", "kappa = f[1 + i] / g[1 + i]"),
    ("sigma-kappa-no-pred", "math.sqrt(Vs[i, i] / s[i] ** 2 + Vsg[i, i] / sg[i] ** 2)", "math.sqrt(Vs[i, i] / s[i] ** 2)"),
    ("z-within-no-pred", "(s[i] - sg[i]) / math.sqrt(Vs[i, i] + Vsg[i, i])", "(s[i] - sg[i]) / math.sqrt(Vs[i, i])"),
    ("share-denominator-T", "    order = list(range(1, 1 + len(SUB))) + [0]\n    xs = x[order]",
     "    order = list(range(1, 1 + len(SUB))) + [len(x) - 1]\n    xs = x[order]"),
    ("prev5-r-gone", "((\"r\", r, old[\"r\"]), ", "("),
    ("prev5-z-gone", ",\n                              (\"z_shape\", z, old[\"contrasts\"][\"tune\"][\"z_shape\"]))", ",)"),
    ("prev5-b2-wrong", "    A[2, 2] = A[2, 3] = 1             # (b2) = W2 + W3\n", "    A[2, 2] = 1\n"),
    ("psd-shares-gone", "    psd_s = M.psd(Vs, \"V shares of (b) (9 rows)\", 5)\n", "    psd_s = psd\n"),
    ("norm-not-wired", "    norm_left = M.norm_cancels(M.jacobian(f[order]), C_norm[np.ix_(order, order)], Vs)\n",
     "    norm_left = 0.0\n"),
    ("vc-without-resp", "    Vc = Vf + Vresp\n", "    Vc = Vf\n"),
    ("unverified-dropped", "\"split_information_beyond_tune_prior\": \"UNVERIFIED\",", ""),
    ("stop-filter-gone", "        if not isinstance(e, tuple(stops)):\n            raise\n", "        raise\n"),
]


def run_tests(copy: Path) -> tuple[int, list[str]]:
    env = dict(os.environ, WSPLIT_PATH=str(copy), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_wsplit.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE))
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main() -> int:
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        copy = Path(t) / "gen" / "split" / "wsplit.py"
        copy.parent.mkdir(parents=True)
        copy.write_text(SRC)
        rc, failed = run_tests(copy)
        print(f"BASELINE rc={rc} failed={failed}")
        if rc != 0:
            print("BASELINE FAILED: no mutant verdict is valid")
            return 4
        killed = 0
        for name, old, new in MUTANTS:
            if SRC.count(old) != 1:
                print(f"{name}: INVALID (anchor found {SRC.count(old)} times)")
                return 5
            copy.write_text(SRC.replace(old, new))
            rc, failed = run_tests(copy)
            killed += rc != 0
            print(f"{name}: {'KILLED' if rc else 'SURVIVED'} rc={rc} by={failed}")
        print(f"TALLY killed={killed} survived={len(MUTANTS) - killed} of {len(MUTANTS)}")
        return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
