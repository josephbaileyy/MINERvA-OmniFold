#!/usr/bin/env python3
"""Mutants of the ensemble_data read-guard fix, run on a MIRROR worktree (never the live tree).
usage: mutants_guard.py <mirror worktree> <out.txt>
Each mutant is one exact text replacement in nd-unfolding/ensemble/ensemble_data.py; the full test_ensemble_data suite
must FAIL (killed). The baseline (no mutant) must pass first."""
import subprocess, sys, hashlib
from pathlib import Path

MIRROR, OUT = Path(sys.argv[1]), Path(sys.argv[2])
F = MIRROR / "nd-unfolding/ensemble/ensemble_data.py"
PY = "/Users/josephbailey/miniconda3/bin/python3"
MUTANTS = [
    ("M1 allowed roots hard-coded (input roots ignored, a fixed stage path instead)",
     "    for root in (out_root, REPO, producer_repo, *input_roots):",
     "    for root in (out_root, REPO, producer_repo, *[Path('/pscratch/sd/j/josephrb/ensemble-stage-20261208')][:0]):"),
    ("M2 a plain (non-O_NOATIME) read outside the roots accepted by the guard",
     'getattr(os, "O_NOATIME", 0))',
     'getattr(os, "O_NOATIME", 0) | os.O_CLOEXEC | os.O_RDONLY | 0x1000000)'),
    ("M3a the guard's allowed roots widened to the whole protected trees",
     "[str(real) for _, real in roots], getattr",
     "[str(real) for _, real in roots] + list(evw.ess.PROTECTED), getattr"),
    ("M3b a root that is or contains a protected tree accepted",
     "            if top.is_relative_to(real):",
     "            if False and top.is_relative_to(real):"),
    ("M4 the cov2d-path check of the named roots dropped",
     "        check_paths([a.argv_json, a.relocation, a.read_pins, *a.input_root, *table_dir], protected)",
     "        pass"),
    ("M5a an argv path outside the roots accepted (static check skipped)",
     "        if not within(path, roots):",
     "        if False:"),
    ("M5b argv paths not collected",
     "                yield value",
     "                pass"),
    ("M7 the CLI's own files checked only after the JSON files are read",
     "    require_within(named, roots, protected)\n",
     "    pass\n"),
    ("M6 symlink resolution ignored (lexical containment only)",
     "    return inside(lexical) and any(real.is_relative_to(r) for _, r in roots)",
     "    return inside(lexical)"),
]

def run():
    r = subprocess.run([PY, "-B", "-m", "unittest", "test_ensemble_data"], cwd=F.parent,
                       capture_output=True, text=True, timeout=900)
    tail = (r.stderr.strip().splitlines() or [""])[-1]
    return r.returncode, tail

orig = F.read_text()
lines = [f"mirror {MIRROR} ensemble_data sha256 {hashlib.sha256(orig.encode()).hexdigest()}"]
rc, tail = run()
lines.append(f"BASELINE rc={rc} {tail}")
if rc != 0:
    OUT.write_text("\n".join(lines) + "\nBASELINE FAILED: no mutant run\n"); sys.exit(2)
killed = 0
try:
    for name, old, new in MUTANTS:
        if orig.count(old) != 1:
            lines.append(f"{name}: ANCHOR NOT UNIQUE ({orig.count(old)})"); continue
        F.write_text(orig.replace(old, new))
        rc, tail = run()
        verdict = "KILLED" if rc != 0 else "SURVIVED"
        killed += rc != 0
        lines.append(f"{name}: {verdict} (rc={rc}; {tail})")
finally:
    F.write_text(orig)
lines.append(f"SUMMARY {killed}/{len(MUTANTS)} killed; mirror restored sha256 {hashlib.sha256(F.read_text().encode()).hexdigest()}")
OUT.write_text("\n".join(lines) + "\n")
print("\n".join(lines))
