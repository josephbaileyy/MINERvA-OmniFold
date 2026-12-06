#!/usr/bin/env python3
"""Mutant receipt for stat_probe.py: each mutant is one textual change to a COPY in a temporary directory (never the
live tree); test_stat_probe.py runs against it with STAT_PROBE_PATH. The unmutated copy runs first and must pass.

Run: python3 -I mutants_stat_probe.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "stat_probe.py").read_text()
MUTANTS = [
    ("readset-pin-gone", "    if hashlib.sha256(raw).hexdigest() != READSET_SHA:\n", "    if False:\n"),
    ("row-count-gone", "len(rows) != N_ROWS or ", ""),
    ("relative-path-gone", " or any(not r[\"path\"].startswith(\"/\") for r in rows)", ""),
    ("protected-count-gone", "    if len(prot) != N_PROTECTED:\n", "    if False:\n"),
    ("relation-ancestor-gone", "            if q in ancestors(r[\"path\"]) or q.startswith", "            if False or q.startswith"),
    ("relation-over-gone", " or q.startswith(r[\"path\"] + \"/\")]", "]"),
    ("ancestors-excludes-self", "        out.append(p)\n        p = posixpath.dirname(p)\n", "        p = posixpath.dirname(p)\n        out.append(p)\n"),
    ("hits-ignored", "    if hits:\n        raise Refusal(f\"paths relate", "    if False:\n        raise Refusal(f\"paths relate"),
    ("absent-as-present", "            rec[\"present\"] = False\n", "            rec[\"present\"] = True\n"),
    ("size-mismatch-as-match", "(\"match\" if st.st_size == want else", "(\"match\" if True else"),
    ("lstat-to-stat", "            st = os.lstat(p)\n", "            st = os.stat(p)\n"),
    ("annotation-added", "def probe(rows):\n", "def probe(rows: list) -> dict:\n"),
    ("non-stdlib-import", "import stat\n", "import stat\nimport numpy\n"),
    ("refusal-rc0", "        res, rc = {\"mode\": a.mode, \"refused\": str(e)}, 3\n",
     "        res, rc = {\"mode\": a.mode, \"refused\": str(e)}, 0\n"),
]


def run_tests(copy: Path) -> tuple[int, list[str]]:
    env = dict(os.environ, STAT_PROBE_PATH=str(copy), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_stat_probe.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE))
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main() -> int:
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        copy = Path(t) / "stat_probe.py"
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
