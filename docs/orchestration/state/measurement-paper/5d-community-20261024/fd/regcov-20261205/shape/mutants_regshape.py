#!/usr/bin/env python3
"""Mutant receipt for regshape.py: each mutant is one textual change to a COPY of regshape.py (beside a byte-identical
copy of regcov.py in a temporary directory, never the live tree); test_regshape.py runs against it with
REGSHAPE_PATH. The unmutated copy runs first, the same way, and must pass. Prints one line per mutant and a tally.

Run: REGCOV_REPO=<worktree> python3 -I mutants_regshape.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "regshape.py").read_text()
MUTANTS = [
    ("jacobian-sign-flip", "J[:, -1] = -f5[:-1] / fT ** 2", "J[:, -1] = f5[:-1] / fT ** 2"),
    ("jacobian-no-total-term", "J[:, -1] = -f5[:-1] / fT ** 2", "J[:, -1] = 0.0"),
    ("c-norm-disabled", "    if worst > REL:\n", "    if worst > 1e300:\n"),
    ("psd-symmetry-gone", "    if float(np.max(np.abs(V - V.T))) > REL * scale:\n", "    if False:\n"),
    ("psd-diagonal-gone", "    if np.any(np.diag(V) <= 0):\n", "    if False:\n"),
    ("psd-eigen-gone", "    if ev.min() < -REL * ev.max():\n", "    if False:\n"),
    ("psd-nonfinite-gone", "    if not np.all(np.isfinite(V)) or scale == 0:\n", "    if False:\n"),
    ("t-row-count-gone", "int(np.count_nonzero(T)) != N_CELLS or ", ""),
    ("prev-vfield-gone", "    if not rel_close(np.asarray(V5)[:4, :4], R[\"V_field\"]):\n", "    if False:\n"),
    ("prev-groups-gone", "            if not rel_close(g_by[k][i, i], share * row[\"sigma\"] ** 2):\n",
     "            if False:\n"),
    ("prev-f-gone", "        if not rel_close(f5[i], row[\"f\"]):\n", "        if False:\n"),
    ("prev-z-gone", "for name, mine in ((f\"g_{key}\", g[i]), (f\"Vg_{key}\", Vg[i, i]), (f\"z_{key}\", z)):",
     "for name, mine in ((f\"g_{key}\", g[i]), (f\"Vg_{key}\", Vg[i, i])):"),
    ("prev-schema-gone", "prev.get(\"stage\") != \"regions\" or ", ""),
    ("pred-tie-gone", "    if not np.array_equal(U5 @ x, g) or not rel_close(np.diag(Vg), vdiag):\n", "    if False:\n"),
    ("outside20-count-gone", "    if int(out2.sum()) != N_OUTSIDE_20:\n", "    if False:\n"),
    ("wording-above-strict", "    if z_shape_tune >= Z_WORDING:\n", "    if z_shape_tune > Z_WORDING:\n"),
    ("wording-below-strict", "    if z_shape_tune <= -Z_WORDING:\n", "    if z_shape_tune < -Z_WORDING:\n"),
    ("wording-no-sign", "    if z_shape_tune >= Z_WORDING:\n", "    if abs(z_shape_tune) >= Z_WORDING:\n"),
    ("wording-nan-gone", "    if not math.isfinite(z_shape_tune):\n", "    if False:\n"),
    ("wording-on-nuwro", "row[\"wording_class\"] = wording_class(row[\"z_shape_tune\"])",
     "row[\"wording_class\"] = wording_class(row[\"z_shape_nuwro_ch\"])"),
    ("nuwro-printed-in-b", "NUWRO_REGIONS = (\"a\", \"a1\", \"a2\")", "NUWRO_REGIONS = (\"a\", \"b\", \"a1\", \"a2\")"),
    ("vrho-uses-data-jacobian", "        Jg = jacobian(g)\n", "        Jg = J\n"),
    ("zshape-no-pred-variance", "row[f\"z_shape_{key}\"] = (r - rho) / math.sqrt(vr + vrho)",
     "row[f\"z_shape_{key}\"] = (r - rho) / math.sqrt(vr)"),
    ("double-ratio-sigma-no-pred", "D * math.sqrt(vr / r ** 2 + vrho / rho ** 2)", "D * math.sqrt(vr / r ** 2)"),
    ("regcov-sha-check-gone", "    if not path.is_file() or sha256_file(path) != want:\n", "    if not path.is_file():\n"),
    ("pinned-json-sha-gone", "    if sha256_bytes(b) != want:\n", "    if False:\n"),
    ("regcov-stop-uncaught", "        except G.Stop as e:", "        except KeyError as e:"),
]


def run_tests(copy: Path) -> tuple[int, list[str]]:
    env = dict(os.environ, REGSHAPE_PATH=str(copy), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_regshape.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE))
    failed = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))
    return p.returncode, failed


def main() -> int:
    regcov = (HERE.parent / "regcov.py").read_bytes()
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        root = Path(t) / "regcov-copy"
        (root / "shape").mkdir(parents=True)
        (root / "regcov.py").write_bytes(regcov)
        copy = root / "shape" / "regshape.py"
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
            verdict = "KILLED" if rc != 0 else "SURVIVED"
            killed += rc != 0
            print(f"{name}: {verdict} rc={rc} by={failed}")
        print(f"TALLY killed={killed} survived={len(MUTANTS) - killed} of {len(MUTANTS)}")
        return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
