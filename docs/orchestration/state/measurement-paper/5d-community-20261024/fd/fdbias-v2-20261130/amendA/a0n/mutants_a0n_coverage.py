#!/usr/bin/env python3
"""Mutant receipt for a0n_coverage.py: each mutant is one textual change (every occurrence) to a COPY in a temporary
directory beside copies of its support modules (a0n_job.py, recompute.py), never the live tree. test_a0n_coverage.py
runs against it with A0N_COVERAGE_PATH. The unmutated copy runs first and must pass.
Run: python3 -I -B mutants_a0n_coverage.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUPPORT = ("a0n_job.py", "recompute.py", "a0n_truth.py", "fine_map_int32le.bin", "fine_volume_f64le.bin")
SRC = (HERE / "a0n_coverage.py").read_text()
MUTANTS = [
    ("required-is-and", 'required = np.asarray(inputs["pass_reco"], bool) | np.asarray(inputs["pass_truth"], bool)',
     'required = np.asarray(inputs["pass_reco"], bool) & np.asarray(inputs["pass_truth"], bool)'),
    ("nonfinite-not-counted", "    bad = required & ~(np.isfinite(r) & (r > 0))\n", "    bad = required & (r <= 0)\n"),
    ("zero-allowed", "    bad = required & ~(np.isfinite(r) & (r > 0))\n", "    bad = required & ~(np.isfinite(r) & (r >= 0))\n"),
    ("not-required-only", "    bad = required & ~(np.isfinite(r) & (r > 0))\n", "    bad = ~(np.isfinite(r) & (r > 0))\n"),
    ("first-rows-shifted", '"first_row_indices": [int(i) for i in idx[:FIRST]]', '"first_row_indices": [int(i) for i in idx[1:FIRST + 1]]'),
    ("verdict-always-pass", '"verdict": "PASS" if not bad.any() else "FAIL"}', '"verdict": "PASS"}'),
    ("result-ignores-fail", '        result = "ok" if all(x["verdict"] == "PASS" for x in truth_rows) else "fail"\n', '        result = "ok"\n'),
    ("inputs-pin-off", '        if len(inputs_rows) != 1 or inputs_rows[0]["sha256"] != replay["input_npz_sha256"]:\n', "        if False:\n"),
    ("fence-stop-off", "    if os.fstat(trip_fd).st_size:\n        result = \"fence-stop\"\n", "    if False:\n        result = \"fence-stop\"\n"),
    ("req-min-over-all", "    req_r = r[required]\n", "    req_r = r\n"),
]


def run_tests(copy: Path):
    env = dict(os.environ, A0N_COVERAGE_PATH=str(copy), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_a0n_coverage.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE), timeout=1800)
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main() -> int:
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        for f in SUPPORT:
            shutil.copyfile(HERE / f, d / f)
        copy = d / "a0n_coverage.py"
        copy.write_text(SRC)
        rc, failed = run_tests(copy)
        print("baseline: rc=%d failed=%s" % (rc, failed), flush=True)
        if rc != 0:
            print("RC=2 (the unmutated copy must pass)")
            return 2
        killed = 0
        for name, old, new in MUTANTS:
            n = SRC.count(old)
            if n == 0:
                print("%s: NOT APPLIED (text absent)" % name, flush=True)
                continue
            copy.write_text(SRC.replace(old, new))
            rc, failed = run_tests(copy)
            killed += rc != 0
            print("%s: %s rc=%d occurrences=%d by=%s" % (name, "KILLED" if rc else "SURVIVED", rc, n, failed), flush=True)
        print("TALLY killed=%d survived=%d of %d" % (killed, len(MUTANTS) - killed, len(MUTANTS)))
        return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
