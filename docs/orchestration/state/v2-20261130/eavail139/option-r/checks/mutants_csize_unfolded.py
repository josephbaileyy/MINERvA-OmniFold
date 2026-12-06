#!/usr/bin/env python3
"""Mutants for csize_unfolded.py: each mutant is one exact string replacement in a temporary copy of the checker,
run under test_csize_unfolded.py (CSIZE_TEST_REPO = this checkout, for the real 135 operands). A baseline run of the
unmutated copy must pass first. A mutant is KILLED when the tests fail. Exit 0 only if every mutant is killed."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True).stdout.strip()
SRC, TEST = "csize_unfolded.py", "test_csize_unfolded.py"

MUTANTS = [
    ("BIG_THRESHOLD_01", "big = abs(d_first[c]) > 0.05 * s[c]", "big = abs(d_first[c]) > 0.1 * s[c]"),
    ("BIG_GE", "big = abs(d_first[c]) > 0.05 * s[c]", "big = abs(d_first[c]) >= 0.05 * s[c]"),
    ("HALF_TO_QUARTER", "bound = max(0.5 * abs(d_first[c]), 0.05 * s[c])", "bound = max(0.25 * abs(d_first[c]), 0.05 * s[c])"),
    ("MAX_TO_MIN", "bound = max(0.5 * abs(d_first[c]), 0.05 * s[c])", "bound = min(0.5 * abs(d_first[c]), 0.05 * s[c])"),
    ("FLOOR_DROPPED", "bound = max(0.5 * abs(d_first[c]), 0.05 * s[c])", "bound = 0.5 * abs(d_first[c])"),
    ("SMALL_BOUND_02", "bound = 0.1 * s[c]", "bound = 0.2 * s[c]"),
    ("S_OVER_F139", "s = sigma / f135", "s = sigma / f139"),
    ("EXACT_OVER_F139", "d_exact = (f139 - f135) / f135", "d_exact = (f139 - f135) / f139"),
    ("DEV_LE_TO_LT", "dev <= bound)", "dev < bound * 0.999)"),
    ("CEIL_TO_ROUND", 'f"{math.ceil(100 * mx) / 100:.2f}"', 'f"{round(100 * mx) / 100:.2f}"'),
    ("CELLMAX_FULL_ROW", "z = (f139 - f) / np.sqrt(np.diag(m))", "z = (f139 - f) / np.sqrt(np.abs(m).sum(axis=1))"),
    ("TOL_LOOSE", "TOL_F = 1e-12", "TOL_F = 1e-6"),
    ("NO_VOLUME", "weights=(xs * v)[sel]", "weights=xs[sel]"),
    ("MAP_DROPS_R00", "sel = fm >= 0\n    return np.bincount(fm[sel], weights=(xs * v)",
     "sel = fm > 0\n    return np.bincount(fm[sel], weights=(xs * v)"),
    ("O5_JOB_UNCHECKED", ', "slurm_job": SLURM_JOB}', "}"),
    ("O5_SEED_UNCHECKED", '"estimator_seed": 42, ', ""),
    ("O5_SHAPE_UNCHECKED", "if shape != FINE_SHAPE or xs.size != int(np.prod(FINE_SHAPE)):", "if False:"),
    ("VOL_DIGEST_UNCHECKED", 'if hashlib.sha256(v.astype("<f8").tobytes()).hexdigest() != VOL_SHA256:', "if False:"),
    ("CSV_LAYOUT_UNCHECKED", 'if not rows or rows[0] != ["cell"] + CELLS or [r[0] for r in rows[1:]] != CELLS:', "if False:"),
    ("F135_POSITIVE_UNCHECKED", 'f135, sigma = vector(f135, "f135", positive=True)', 'f135, sigma = vector(f135, "f135")'),
    ("ARMS_SWAPPED", '"with": "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e", "without": "C_total_plus_C_resp_plus_DeltaC_e"',
     '"with": "C_total_plus_C_resp_plus_DeltaC_e", "without": "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"'),
    ("BREACH_EXITS_0", 'return 0 if rec["verdict"] == "PASS" else 1', "return 0"),
    ("F_CONTROL_DROPPED", '"f135_vs_data_product_f_max_rel": same(f135, f_dp,', '"f135_vs_data_product_f_max_rel": 0.0 or (f135, f_dp,'),
    ("CSV_CONTROL_DROPPED", '"csv_vs_data_product_matrix_max_rel": same(C,', '"csv_vs_data_product_matrix_max_rel": 0.0 or (C,'),
    ("OUT_EXISTS_ALLOWED", "    if a.out.exists():\n", "    if False:\n"),
]


def run_tests(d: Path) -> int:
    env = dict(os.environ, CSIZE_TEST_REPO=REPO, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    return subprocess.run(["nice", "-n", "10", sys.executable, "-B", TEST], cwd=d, env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600).returncode


def main() -> int:
    if shutil.disk_usage(Path.home()).free < 10 * 2**30:
        print("REFUSED: under 10 GB free"); return 2
    src = (HERE / SRC).read_text()
    with tempfile.TemporaryDirectory(prefix="csize-mut-") as t:
        d = Path(t)
        shutil.copyfile(HERE / TEST, d / TEST)
        (d / SRC).write_text(src)
        if run_tests(d) != 0:
            print("BASELINE FAILED: the unmutated copy does not pass"); return 2
        print("BASELINE ok")
        survivors = []
        for name, old, new in MUTANTS:
            n = src.count(old)
            if n != 1:
                print(f"{name}: ANCHOR count {n} (must be 1)"); return 2
            (d / SRC).write_text(src.replace(old, new))
            rc = run_tests(d)
            print(f"{name}: {'KILLED' if rc != 0 else 'SURVIVED'}")
            if rc == 0:
                survivors.append(name)
        (d / SRC).write_text(src)
    print(f"{len(MUTANTS) - len(survivors)}/{len(MUTANTS)} killed" + (f"; survivors {survivors}" if survivors else ""))
    return 0 if not survivors else 1


if __name__ == "__main__":
    sys.exit(main())
