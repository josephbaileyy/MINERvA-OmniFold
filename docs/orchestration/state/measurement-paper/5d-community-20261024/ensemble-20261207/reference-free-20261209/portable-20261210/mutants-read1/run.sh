#!/bin/bash
# Portable copy (rewrite-helper, 2026-12-10). Interpreter and paths come from the environment, nothing else changed:
#   PY       python to run (default: the first python3 on PATH)
#   MUT_DIR  the scratch directory holding mutants.py and spot.sh (required)
# Laptop example (today's values):
#   PY=/Users/josephbailey/miniconda3/bin/python3
#   MUT_DIR=/private/tmp/claude-501/s/598715867534/scratchpad/mut-refree2
M=${MUT_DIR:?set MUT_DIR (see header)}; PY=${PY:-python3}; export MUT_DIR PY
"$PY" - <<'PY'
import os, subprocess, sys
sys.path.insert(0, os.environ["MUT_DIR"])
from mutants import MUTANTS
for m in MUTANTS:
    r = subprocess.run([os.path.join(os.environ["MUT_DIR"], "spot.sh"), *m], capture_output=True, text=True)
    print((r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else f"NO OUTPUT {m[0]}", flush=True)
PY
echo DONE
