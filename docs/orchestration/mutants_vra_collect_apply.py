#!/usr/bin/env python3
"""Mutants for D02 step B: verify_receipt_artifacts.py's collect()/apply() split and the test file's collect memo.

Each mutant rewrites ONE anchored line in this checkout's working copy, runs
`pytest -x -q -p no:cacheprovider docs/orchestration/test_verify_receipt_artifacts.py`, and restores the file with
`git checkout -- <file>` (in `finally`). It refuses to start unless both files are clean, and checks they are clean
again at the end. Every mutant must be KILLED. Run from a scratch clone only, under a slot GO (a run is
minutes per mutant).
Run: python3 docs/orchestration/mutants_vra_collect_apply.py
"""
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CHK = "docs/orchestration/verify_receipt_artifacts.py"
TST = "docs/orchestration/test_verify_receipt_artifacts.py"
MUTANTS = [
    ("K1 apply honours no pin", CHK,
     "            if (f, digest, name) in exempt:", "            if False:"),
    ("K2 apply ignores its pin-set argument", CHK,
     "    exempt = EXEMPT_BARE if exempt is None else exempt", "    exempt = EXEMPT_BARE"),
    ("K3 apply's pin key in the wrong order", CHK,
     "            if (f, digest, name) in exempt:", "            if (f, name, digest) in exempt:"),
    ("K4 apply stops counting EXEMPT", CHK,
     '                states["EXEMPT"] = states.get("EXEMPT", 0) + 1\n                continue\n            states[state]',
     '                continue\n            states[state]'),
    ("K5 collect hashes other bytes than the receipt", CHK,
     '        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()\n        named =',
     '        digest = hashlib.sha256(text.strip().encode("utf-8")).hexdigest()\n        named ='),
    ("K6 collect inverts the tracked flag", CHK,
     "        named = [(rel, rel in tracked) for rel", "        named = [(rel, rel not in tracked) for rel"),
    ("K7 the memo skips the identity check", TST,
     "    if rev is not None or not _pristine():", "    if rev is not None:"),
    ("K8 the memo serves rev scans too", TST,
     "    if rev is not None or not _pristine():", "    if not _pristine():"),
    ("K9 the memo hands out its own object", TST,
     "    return copy.deepcopy(_MEMO[root])", "    return _MEMO[root]"),
    ("K10 EXEMPT_BARE read inside collect", CHK,
     "    tracked_dirs = {os.path.dirname(t) for t in tracked if t}\n    per_receipt = []",
     "    tracked_dirs = {os.path.dirname(t) for t in tracked if t}\n    per_receipt = [] if EXEMPT_BARE else []"),
]


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True, check=True).stdout


def main() -> int:
    if git("status", "--porcelain", "--", CHK, TST).strip():
        print("REFUSED: checker or test file not clean"); return 2
    killed = 0
    for name, rel, old, new in MUTANTS:
        path = REPO / rel
        src = path.read_text(encoding="utf-8")
        if src.count(old) != 1:
            print(f"BROKEN   {name}: anchor found {src.count(old)} times"); return 2
        t0 = time.time()
        try:
            path.write_text(src.replace(old, new), encoding="utf-8")
            r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", TST],
                               cwd=REPO, capture_output=True, text=True)
        finally:
            git("checkout", "--", rel)
        verdict = "KILLED" if r.returncode != 0 else "SURVIVED"
        killed += verdict == "KILLED"
        first = next((ln for ln in r.stdout.splitlines() if ln.startswith("FAILED ")), "suite OK")
        print(f"{verdict:8} {name} ({time.time() - t0:.0f}s): {first[:200]}", flush=True)
    clean = not git("status", "--porcelain", "--", CHK, TST).strip()
    print(f"MUTANTS {killed}/{len(MUTANTS)} killed; files restored clean: {clean}")
    return 0 if killed == len(MUTANTS) and clean else 1


if __name__ == "__main__":
    sys.exit(main())
