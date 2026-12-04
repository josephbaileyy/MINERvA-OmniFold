"""Write ratio_manifest.tsv (v2.3): the 11 build truths' ratio files, the only JSON that A0-L and the adapter package read.

The ten v2 rows come from A0-L run record b5d82620 (run/a0l.json, "committed_paths"). Only those paths are read, with
`git show <COMMIT>:<path>`, and each file's sha256 must equal the record's pin. nominal has no ratio (path and sha "-").

v2.3 adds closure_nuwro (the director's rulings of 2026-12-04): its placed copy amendA/ratios/L-5D-PV/nuwro.json, read
at PLACED_COMMIT. Its sha256 must equal each of three records, all read at that same commit:
  1. fd_f0_regrade.py's RATIO entry for closure_nuwro (exactly one such line);
  2. the producer's nd-unfolding/pv-ladder/prep-SHA256SUMS, the ./ratios/L-5D-PV/nuwro.json line (exactly one);
  3. the closure fetch record's SHA256SUMS, the nuwro.json line (exactly one).
fd_f0_regrade.py and prep-SHA256SUMS must also be the bytes A0-L pins (a0l.py CODE_PINS). No other file is opened.

Usage: python3 -I make_ratio_manifest.py           (writes ratio_manifest.tsv next to this file)
       python3 -I make_ratio_manifest.py --check   (exit 0 only if the worktree's ratio_manifest.tsv equals what would be written)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMIT = "b00fac6efe524f026fb4c1b973dca60f46d3b59a"  # the head recorded in b5d82620's controls
RECORD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0l/run/a0l.json"
RECORD_COMMIT = "b5d82620d"
ORDER = ("nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv", "W1", "W3", "A7_nuwro", "stage0c_gibuu",
         "A7_gibuu")
AMENDA = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA"
PLACED_COMMIT = "218146cf3f72bac0a364dbc89981364af6931b29"  # v2.3 step 1, which added CLOSURE_REL
CLOSURE_REL = f"{AMENDA}/ratios/L-5D-PV/nuwro.json"
REGRADE = "nd-unfolding/fd_f0_regrade.py"
REGRADE_SHA256 = "0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2"  # a0l.py CODE_PINS
PREP_SUMS = "nd-unfolding/pv-ladder/prep-SHA256SUMS"
PREP_SUMS_SHA256 = "29ac6b7ca0ffda2f6a433aa74d68481ed30ae3942fcf0d6e8f378e29a5f08403"  # a0l.py CODE_PINS
FETCH_SUMS = f"{AMENDA}/closure-fetch/run-1/out-cnf.GuD9MD/SHA256SUMS"
_REGRADE_LINE = re.compile(r'^\s*"closure_nuwro": "([0-9a-f]{64})",', re.M)


def show(rev: str, rel: str) -> bytes:
    # MANIFEST_GEN_REPO lets the mutant runner test a copy kept outside the repository; read at call time, never at import
    where = os.environ["MANIFEST_GEN_REPO"] if "MANIFEST_GEN_REPO" in os.environ else str(HERE)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}     # as readset: no inherited git state
    top = subprocess.run(["git", "--no-replace-objects", "-C", where, "rev-parse", "--show-toplevel"], capture_output=True,
                         text=True, check=True, env=env).stdout.strip()
    return subprocess.run(["git", "--no-replace-objects", "-C", top, "show", f"{rev}:{rel}"], capture_output=True,
                          check=True, env=env).stdout


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sums_entries(text: str, name: str) -> list[str]:
    """The sha256 of every line of a sha256sum-format file that names exactly `name`."""
    out = []
    for line in text.splitlines():
        f = line.split()
        if len(f) == 2 and f[1] == name:
            out.append(f[0])
    return out


def closure_row(get=show) -> str:
    """closure_nuwro's manifest row, refused unless its placed file's sha256 equals each of the three records."""
    got = sha256(get(PLACED_COMMIT, CLOSURE_REL))
    regrade = get(PLACED_COMMIT, REGRADE)
    prep = get(PLACED_COMMIT, PREP_SUMS)
    if sha256(regrade) != REGRADE_SHA256:
        sys.exit(f"{REGRADE} at {PLACED_COMMIT} is not A0-L's pinned bytes")
    if sha256(prep) != PREP_SUMS_SHA256:
        sys.exit(f"{PREP_SUMS} at {PLACED_COMMIT} is not A0-L's pinned bytes")
    records = {
        "fd_f0_regrade RATIO": _REGRADE_LINE.findall(regrade.decode()),
        "prep-SHA256SUMS": sums_entries(prep.decode(), "./ratios/L-5D-PV/nuwro.json"),
        "fetch SHA256SUMS": sums_entries(get(PLACED_COMMIT, FETCH_SUMS).decode(), "nuwro.json"),
    }
    for label, pins in records.items():
        if pins != [got]:
            sys.exit(f"closure_nuwro: {CLOSURE_REL} is {got}, but {label} gives {pins} (exactly one equal pin needed)")
    return f"closure_nuwro\t{CLOSURE_REL}\t{got}"


def manifest_text(get=show) -> str:
    rec = json.loads(get(RECORD_COMMIT, RECORD))
    rows = ["truth\tpath\tsha256"]
    for name in ORDER:
        t = rec["truths"][name]
        if name == "nominal":
            if t["pin_sha256"] is not None or t["committed_paths"]:
                sys.exit("nominal carries a pin or path in the record")
            rows.append("nominal\t-\t-")
            continue
        (rel,) = t["committed_paths"]
        got = sha256(get(COMMIT, rel))
        if got != t["pin_sha256"]:
            sys.exit(f"{name}: {rel} at {COMMIT} is {got}, not the record's pin {t['pin_sha256']}")
        rows.append(f"{name}\t{rel}\t{got}")
    if set(rec["truths"]) - set(ORDER) != {"closure_nuwro"}:
        sys.exit("the record's truths are not the manifest's ten plus closure_nuwro")
    if rec["truths"]["closure_nuwro"]["pin_sha256"] != closure_row(get).split("\t")[2]:
        sys.exit("closure_nuwro: the record's pin is not the placed file's sha256")
    rows.append(closure_row(get))
    return "\n".join(rows) + "\n"


def main(argv: list[str]) -> int:
    text = manifest_text()
    out = HERE / "ratio_manifest.tsv"
    if argv[1:] == ["--check"]:
        same = out.read_text() == text
        print("manifest matches" if same else "manifest DIFFERS from what would be written")
        return 0 if same else 1
    if argv[1:]:
        sys.exit(__doc__)
    out.write_text(text)
    print(f"wrote {len(text.splitlines()) - 1} entries")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
