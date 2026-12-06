#!/usr/bin/env python3
"""Mutant receipt for a0n_truth.py: each mutant is one textual change to a COPY in a temporary directory (never the
live tree); test_a0n_truth.py runs against it with A0N_TRUTH_PATH. The unmutated copy runs first and must pass.

Run: python3 -I mutants_a0n_truth.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "a0n_truth.py").read_text()
MUTANTS = [
    ("allow-list-gone", "    if key not in ALLOWED_KEYS:\n", "    if False:\n"),
    ("pin-check-gone", "        if h.hexdigest() != pin:\n", "        if False:\n"),
    ("regular-file-gone", "    if not stat.S_ISREG(st0.st_mode):\n", "    if False:\n"),
    ("strict-nlink-gone", "    if strict and st0.st_nlink != 1:\n", "    if False:\n"),
    ("strict-needs-noatime-gone", "    if strict and not noatime:\n", "    if False:\n"),
    ("strict-fallback-allowed", "        if strict:\n            raise Refusal(\"strict-A: O_NOATIME refused\")\n", ""),
    ("strict-atime-gone", "    if strict and st1.st_atime_ns != st0.st_atime_ns:\n", "    if False:\n"),
    ("fstat-identity-gone", "        if identity(os.fstat(fd)) != identity(st0):\n", "        if False:\n"),
    ("identity-after-gone", "    if identity(st1) != identity(st0):\n", "    if False:\n"),
    ("descr-check-gone", "head.get(\"descr\") != \"<f8\" or ", ""),
    ("shape-check-gone", " or tuple(head.get(\"shape\", ())) != (n,)", ""),
    ("bin-rel-loosened", "REL = 1e-9\n", "REL = 1e-8\n"),
    ("floor-dropped", "        tol = REL * abs(r) + floor\n", "        tol = REL * abs(r)\n"),
    ("mask-ignored", "    ok = nbad == 0 and mask_eq and norm_ok and xbad == 0\n",
     "    ok = nbad == 0 and norm_ok and xbad == 0\n"),
    ("norm-ignored", "    ok = nbad == 0 and mask_eq and norm_ok and xbad == 0\n",
     "    ok = nbad == 0 and mask_eq and xbad == 0\n"),
    ("integrals-ignored", "    ok = nbad == 0 and mask_eq and norm_ok and xbad == 0\n",
     "    ok = nbad == 0 and mask_eq and norm_ok\n"),
    ("xt-positivity-gone", "                if not all(math.isfinite(v) and v > 0 for v in X):\n", "                if False:\n"),
    ("reference-is-last", "        res = {\"products\": len(prods), \"reference\": prods[0][\"path\"],",
     "        prods = prods[::-1]\n        res = {\"products\": len(prods), \"reference\": prods[0][\"path\"],"),
    ("absent-not-failure", "                res[\"failures\"].append({\"path\": r[\"path\"], \"why\": \"ABSENT\"})\n", ""),
    ("non-product-read", "        if r[\"role\"] == \"product\" and r[\"truth\"] not in truths:\n",
     "        if r[\"truth\"] not in truths:\n"),
    ("first-index-wrong", "            if first is None:\n                first = i\n", "            first = i\n"),
    ("integral-skips-unreported", "        if c >= 0:\n            X[c] += vol[i] * x[i]\n",
     "        X[c] += vol[i] * x[i]\n"),
]


def run_tests(copy: Path) -> tuple[int, list[str]]:
    env = dict(os.environ, A0N_TRUTH_PATH=str(copy), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_a0n_truth.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE))
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main() -> int:
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        copy = Path(t) / "a0n_truth.py"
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
