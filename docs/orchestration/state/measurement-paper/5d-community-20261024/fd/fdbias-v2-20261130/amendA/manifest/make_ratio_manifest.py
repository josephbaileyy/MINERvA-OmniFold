"""Write ratio_manifest.tsv: the build truths' ratio files, the only JSON that A0-L v2 and the adapter package v2 read.

The paths come from A0-L run record b5d82620 (run/a0l.json, "committed_paths"). Only those paths are read, with
`git show <COMMIT>:<path>`, and each file's sha256 must equal the record's pin. No other file is opened or hashed.
nominal has no ratio (path and sha "-"). closure_nuwro is absent: its ratio is not committed (A0-N reads it).

Usage: python3 -I make_ratio_manifest.py      (writes ratio_manifest.tsv next to this file)
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMIT = "b00fac6efe524f026fb4c1b973dca60f46d3b59a"  # the head recorded in b5d82620's controls
RECORD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0l/run/a0l.json"
RECORD_COMMIT = "b5d82620d"
ORDER = ("nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv", "W1", "W3", "A7_nuwro", "stage0c_gibuu",
         "A7_gibuu")


def show(rev: str, rel: str) -> bytes:
    top = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip()
    return subprocess.run(["git", "-C", top, "show", f"{rev}:{rel}"], capture_output=True, check=True).stdout


def main() -> int:
    rec = json.loads(show(RECORD_COMMIT, RECORD))
    rows = ["truth\tpath\tsha256"]
    for name in ORDER:
        t = rec["truths"][name]
        if name == "nominal":
            if t["pin_sha256"] is not None or t["committed_paths"]:
                sys.exit("nominal carries a pin or path in the record")
            rows.append("nominal\t-\t-")
            continue
        (rel,) = t["committed_paths"]
        got = hashlib.sha256(show(COMMIT, rel)).hexdigest()
        if got != t["pin_sha256"]:
            sys.exit(f"{name}: {rel} at {COMMIT} is {got}, not the record's pin {t['pin_sha256']}")
        rows.append(f"{name}\t{rel}\t{got}")
    if set(rec["truths"]) - set(ORDER) != {"closure_nuwro"}:
        sys.exit("the record's truths are not the manifest's ten plus closure_nuwro")
    (HERE / "ratio_manifest.tsv").write_text("\n".join(rows) + "\n")
    print(f"wrote {len(rows) - 1} entries")
    return 0


if __name__ == "__main__":
    sys.exit(main())
