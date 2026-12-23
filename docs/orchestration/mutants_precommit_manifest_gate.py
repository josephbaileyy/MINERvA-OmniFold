#!/usr/bin/env python3
"""Mutants for the pre-commit MANIFEST gate. Each one rewrites one line of the gate in a private temp copy of
.githooks/pre-commit and runs test_precommit_manifest_gate.py against that copy (MANIFEST_GATE_HOOK). Every mutant
must be KILLED. It never edits the real hook. Run: python3 docs/orchestration/mutants_precommit_manifest_gate.py"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOOK = HERE.parents[1] / ".githooks" / "pre-commit"
TEST = HERE / "test_precommit_manifest_gate.py"
SRC = HOOK.read_text(encoding="utf-8")
RUN = 'run "MANIFEST current (staged tree)" python3 docs/orchestration/generate_manifest.py --check --at-sha "${manifest_obj:-UNRESOLVED-INDEX}"'
MUTANTS = {
    "M1 committed-only instead of the index object":
        (RUN, 'run "MANIFEST current (staged tree)" python3 docs/orchestration/generate_manifest.py --check --committed-only'),
    "M2 --at-sha HEAD (the parent) instead of the index object":
        (RUN, 'run "MANIFEST current (staged tree)" python3 docs/orchestration/generate_manifest.py --check --at-sha HEAD'),
    "M3 gate on every staged path (no --diff-filter=ADR)":
        ("git diff --cached --name-only --diff-filter=ADR 2>/dev/null", "git diff --cached --name-only 2>/dev/null"),
    "M4 classifier inputs ignored":
        ('if [ -n "$manifest_paths$manifest_inputs" ]; then', 'if [ -n "$manifest_paths" ]; then'),
    "M5 gate never opens":
        ('if [ -n "$manifest_paths$manifest_inputs" ]; then', 'if false; then'),
    # `run ... || true` would be EQUIVALENT: the hook's run() always returns 0 and records failure in $fail.
    "M6 the check bypasses run() (its failure discarded)":
        (RUN, 'python3 docs/orchestration/generate_manifest.py --check --at-sha "${manifest_obj:-UNRESOLVED-INDEX}" >/dev/null || true'),
}


def main() -> int:
    killed = 0
    for name, (old, new) in MUTANTS.items():
        if SRC.count(old) != 1:
            print(f"BROKEN   {name}: anchor found {SRC.count(old)} times")
            return 2
        with tempfile.TemporaryDirectory(prefix="gate-mutant-") as d:
            hook = Path(d) / "pre-commit"
            hook.write_text(SRC.replace(old, new), encoding="utf-8")
            r = subprocess.run([sys.executable, str(TEST)], capture_output=True, text=True,
                               env={**os.environ, "MANIFEST_GATE_HOOK": str(hook)})
        verdict = "KILLED" if r.returncode != 0 else "SURVIVED"
        killed += verdict == "KILLED"
        first = next((ln for ln in r.stderr.splitlines() if ln.startswith(("FAIL:", "ERROR:"))), "suite OK")
        print(f"{verdict:8} {name}: {first}")
    print(f"MUTANTS {killed}/{len(MUTANTS)} killed")
    return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
