#!/usr/bin/env python3
"""Mutant receipt for regresp.py: each mutant is one textual change to a COPY of regresp.py, placed in a temporary tree
beside byte-identical copies of regshape.py and regcov.py (never the live tree); test_regresp.py runs against it with
REGRESP_PATH. The unmutated copy runs first, the same way, and must pass.

Run: REGCOV_REPO=<worktree> python3 -I mutants_regresp.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "regresp.py").read_text()
MUTANTS = [
    ("shift-no-half", "products[f\"{s}_m1\"]) / 2.0", "products[f\"{s}_m1\"])"),
    ("xtalk-summed", "C[\"V_resp\"] = sum(C[s] for s in PRIMARY)", "C[\"V_resp\"] = sum(C[s] for s in PRIMARY + BESIDE)"),
    ("rank-species-gone", "        if got[s] > 1:\n", "        if False:\n"),
    ("rank-vresp-gone", "    if got[\"V_resp\"] > len(PRIMARY):\n", "    if False:\n"),
    ("crep-tolerance-off", "if not v <= REL_CREP}", "if False}"),
    ("crep-no-total", " + [(\"V_resp\", \"C_resp\")]", ""),
    ("prev2-matrices-gone", "        if not M.rel_close(base[key], s[key]):\n", "        if False:\n"),
    ("prev2-class-gone", "        if base[\"regions\"][R][\"wording_class\"] != s[\"regions\"][R][\"wording_class\"]:\n",
     "        if False:\n"),
    ("combined-without-resp", "    Vr_c = Vr + Vr_resp\n", "    Vr_c = Vr + 0 * Vr_resp\n"),
    ("z-combined-no-vrho", "(r - rho) / math.sqrt(Vr_c[i, i] + vrho)", "(r - rho) / math.sqrt(Vr_c[i, i])"),
    ("class-from-field", "M.wording_class(row[\"z_shape_combined_tune\"])", "M.wording_class(row[\"z_shape_field_tune\"])"),
    ("changed-flag-inverted", "row[\"wording_class\"] != row[\"wording_class_field_v12\"]",
     "row[\"wording_class\"] == row[\"wording_class_field_v12\"]"),
    ("dr-sigma-field-only", "D * math.sqrt(Vr_c[i, i] / r ** 2 + vrho / rho ** 2)", "D * math.sqrt(Vr[i, i] / r ** 2 + vrho / rho ** 2)"),
    ("total-resp-wrong", "math.sqrt(C5[\"V_resp\"][4, 4]) / f5[4]", "math.sqrt(V5[4, 4]) / f5[4]"),
    ("share-shift-not-relative", "{s: float(shares[s][i] / r) for s in PRIMARY}", "{s: float(shares[s][i]) for s in PRIMARY}"),
    ("caveat-check-gone", "    if base.count(old) != 1:\n", "    if False:\n"),
    ("module-sha-check-gone", "    if not path.is_file() or sha256_file(path) != want:\n", "    if not path.is_file():\n"),
    ("v12-missing-uncaught", "    except Stop as e:\n        res[\"stop\"] = str(e)\n    (a.out",
     "    except KeyError as e:\n        res[\"stop\"] = str(e)\n    (a.out"),
]


def run_tests(copy: Path) -> tuple[int, list[str]]:
    env = dict(os.environ, REGRESP_PATH=str(copy), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_regresp.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE))
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main() -> int:
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        root = Path(t) / "regcov-copy"
        (root / "shape" / "resp").mkdir(parents=True)
        (root / "regcov.py").write_bytes((HERE.parents[1] / "regcov.py").read_bytes())
        (root / "shape" / "regshape.py").write_bytes((HERE.parent / "regshape.py").read_bytes())
        copy = root / "shape" / "resp" / "regresp.py"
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
