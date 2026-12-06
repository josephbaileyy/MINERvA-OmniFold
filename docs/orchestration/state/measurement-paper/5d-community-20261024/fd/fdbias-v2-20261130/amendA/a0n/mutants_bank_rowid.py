#!/usr/bin/env python3
"""Mutant receipt for bank_rowid.py: each mutant is one textual change to a COPY in a temporary directory (never the
live tree); test_bank_rowid.py runs against it with BANK_ROWID_PATH. The unmutated copy runs first and must pass.

Run: python3 -I mutants_bank_rowid.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "bank_rowid.py").read_text()
MUTANTS = [
    ("regular-file-check-gone", "    if not stat.S_ISREG(st.st_mode):\n", "    if False:\n"),
    ("nlink-check-gone", "    if st.st_nlink != 1:\n", "    if False:\n"),
    ("size-check-gone", "    if st.st_size != size:\n", "    if False:\n"),
    ("fstat-check-gone", "        if identity(os.fstat(fd)) != before:\n", "        if False:\n"),
    ("pin-check-gone", "        if file_sha != pin:\n", "        if False:\n"),
    ("identity-after-gone", "    if after != before:\n", "    if False:\n"),
    ("key-order-swapped", "ALIGN_KEYS = (\"MCgen\", \"MCreco\",", "ALIGN_KEYS = (\"MCreco\", \"MCgen\","),
    ("header-dropped", "            h.update(head.encode() + b\"\\n\")\n", ""),
    ("missing-key-check-gone", "            if f\"{k}.npy\" not in names:\n", "            if False:\n"),
    ("rowid-on-mismatch", "            rec[\"rowid_sha256\"] = None\n            raise Refusal(",
     "            rec[\"rowid_sha256\"] = rowid_hash(fd)[0]\n            raise Refusal("),
    ("main-rc0-on-refusal", "        rec[\"refused\"], rc = str(e), 3\n", "        rec[\"refused\"], rc = str(e), 0\n"),
    ("main-default-path", "        run(rec, STAGED, PIN, STAGED_SIZE)\n", "        run(rec, \"/nonexistent/x\", PIN, STAGED_SIZE)\n"),
]


def run_tests(copy: Path) -> tuple[int, list[str]]:
    env = dict(os.environ, BANK_ROWID_PATH=str(copy), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_bank_rowid.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE))
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main() -> int:
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        copy = Path(t) / "bank_rowid.py"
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
