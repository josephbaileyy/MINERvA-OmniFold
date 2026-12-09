#!/bin/bash
M=/private/tmp/claude-501/s/598715867534/scratchpad/mut-refree3
/Users/josephbailey/miniconda3/bin/python3 - <<'PY'
import subprocess, sys
sys.path.insert(0, "/private/tmp/claude-501/s/598715867534/scratchpad/mut-refree3")
from mutants import MUTANTS
for m in MUTANTS:
    r = subprocess.run(["/private/tmp/claude-501/s/598715867534/scratchpad/mut-refree3/spot.sh", *m], capture_output=True, text=True)
    print((r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else f"NO OUTPUT {m[0]}", flush=True)
PY
echo DONE
