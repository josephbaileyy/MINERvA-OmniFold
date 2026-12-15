#!/usr/bin/env python3
"""LANE 2's producer P'': abdc88c5 (the set A references' producer) plus the KNOWN_ISSUES 113 fix's declared files at
their M' blobs, built from ``git`` objects alone (the director's ruling (1) of 2026-12-12), and the check that proves
what it differs by.

    python3 -B producer_ki113.py build            # print P'''s commit (deterministic: same objects, same sha)
    python3 -B producer_ki113.py check [--expect SHA]

``build`` reads abdc88c5's tree into a private index, sets each declared path to its blob at M' (a4fde1d9), writes the
tree and commits it with abdc88c5 as the only parent, a fixed identity and a fixed date. Nothing in the working tree
or the repository's index is touched.

``check`` rebuilds P'' and compares, failing closed (exit 1) on any of:
  - the declared files are fix-files-ki113.json's four, and each M' blob's sha256 is the declared digest;
  - ``git diff --raw abdc88c5 P''`` names exactly the four declared paths (so every other path's blob and mode are
    abdc88c5's), each at its M' blob and M' mode;
  - for each declared path that abdc88c5 holds at its M'^1 blob, ``git diff abdc88c5 P''`` on that path is byte for
    byte ``git diff M'^1 M'`` on it (#2116's own hunk);
  - the declared paths abdc88c5 does not hold are exactly ADDED_WHOLE (fd_xcov.py, the director's one stated
    exception), each ADDED whole, and no tracked file at abdc88c5 names its module (nothing there can import it).
With ``--expect``, P'' must also be that commit (the pushed tag's).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, check=True).stdout.strip())
BASE = "abdc88c52b909cfc1eb658ae97bd9defc8f640e7"       # the producer every repo-local C_stat set A reference records
M_PRIME = "a4fde1d9cae498d39161dd0478de95258db36c69"    # #2116's merge
FIX_FILES = (REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
             "arrays-a-20261210/fix-files-ki113.json")
PREFIX = "nd-unfolding/"
TAG = "producer-abdc88c5-ki113"
#: the ONE declared file abdc88c5 does not hold (added by a293dc3de, after it), so P'' adds it whole: the director's
#: stated exception of 2026-12-12 (fix_code_guard needs every declared file tracked at its declared digest)
ADDED_WHOLE = frozenset({"nd-unfolding/fd_xcov.py"})
IDENTITY = {"GIT_AUTHOR_NAME": "tier3-design", "GIT_AUTHOR_EMAIL": "tier3-design@minerva-omnifold.invalid",
            "GIT_COMMITTER_NAME": "tier3-design", "GIT_COMMITTER_EMAIL": "tier3-design@minerva-omnifold.invalid",
            "GIT_AUTHOR_DATE": "2026-12-12T00:00:00+0000", "GIT_COMMITTER_DATE": "2026-12-12T00:00:00+0000"}
MESSAGE = (f"[producer] P'': {BASE[:8]} with the KNOWN_ISSUES 113 fix's declared files at their M' {M_PRIME[:8]} "
           "blobs (LANE 2, the director's ruling (1) of 2026-12-12)\n")


#: every object read here is the object itself: a local replace ref or graft could stand in for abdc88c5 and change
#: what read-tree and the proof see alike (LANE 2 read 1, MINOR); a grafts file refuses outright
NO_REPLACE = ("--no-replace-objects",)


def git(*args: str, env: dict | None = None, data: bytes | None = None) -> str:
    p = subprocess.run(["git", *NO_REPLACE, "-C", str(REPO), *args], capture_output=True, input=data,
                       env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1", **(env or {})})
    if p.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: rc {p.returncode}: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout.decode()


def declared() -> dict[str, str]:
    doc = json.loads(FIX_FILES.read_text())
    if doc.get("pr") != 2116 or not isinstance(doc.get("files"), dict) or len(doc["files"]) != 4:
        raise SystemExit(f"{FIX_FILES}: not #2116's four declared files")
    return {PREFIX + name: sha for name, sha in sorted(doc["files"].items())}


def entry(rev: str, path: str) -> tuple:
    """(mode, blob id) of ``path`` at ``rev``, or (None, None)."""
    out = git("ls-tree", rev, "--", path).split()
    return (out[0], out[2]) if out else (None, None)


def blob(rev: str, path: str) -> str | None:
    return entry(rev, path)[1]


def build() -> str:
    files = declared()
    with tempfile.TemporaryDirectory(prefix="producer-ki113-") as tmp:
        env = {**IDENTITY, "GIT_INDEX_FILE": str(Path(tmp) / "index")}
        git("read-tree", BASE, env=env)
        for path in files:
            mode, b = entry(M_PRIME, path)
            if b is None:
                raise SystemExit(f"{path} is not at M' {M_PRIME}")
            git("update-index", "--add", "--cacheinfo", f"{mode},{b},{path}", env=env)
        tree = git("write-tree", env=env).strip()
    return git("commit-tree", tree, "-p", BASE, env=IDENTITY, data=MESSAGE.encode()).strip()


def check(p: str) -> list[str]:
    """Print the evidence; return the failures."""
    bad = []
    files = declared()
    m1 = git("rev-parse", f"{M_PRIME}^1").strip()
    print(f"P'' {p}\nbase {BASE}\nM' {M_PRIME}\nM'^1 {m1}")
    parents = git("rev-list", "--parents", "-n", "1", p).split()[1:]
    if parents != [BASE]:
        bad.append(f"P'''s parents are {parents}, not [{BASE}]")
    for path, sha in files.items():
        raw = git("cat-file", "blob", blob(M_PRIME, path) or "0" * 40).encode()
        if hashlib.sha256(raw).hexdigest() != sha:
            bad.append(f"{path} at M' is not the declared {sha}")
    rows = {}
    for line in git("diff", "--raw", "--no-renames", "--no-abbrev", BASE, p).splitlines():
        meta, path = line.split("\t", 1)
        old_mode, new_mode, old, new, status = meta.lstrip(":").split()
        rows[path] = (new_mode, new, status)
        print(f"diff --raw: {status} {path} {old[:12]} -> {new[:12]} mode {new_mode}")
    if set(rows) != set(files):
        bad.append(f"git diff --raw names {sorted(rows)}, not the declared {sorted(files)}")
    for path in files:
        mode, new, status = rows.get(path, (None, None, None))
        if (mode, new) != entry(M_PRIME, path):
            bad.append(f"{path}: P'' holds {new} mode {mode}, not M''s {entry(M_PRIME, path)}")
        if (blob(BASE, path) is None) != (path in ADDED_WHOLE):
            bad.append(f"{path}: {'absent' if blob(BASE, path) is None else 'present'} at base, but the stated "
                       f"exception is exactly {sorted(ADDED_WHOLE)}")
        elif path in ADDED_WHOLE:
            module = Path(path).stem
            g = subprocess.run(["git", *NO_REPLACE, "-C", str(REPO), "grep", "-l", "-w", module, BASE, "--", "."],
                               capture_output=True, text=True, env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"})
            if g.returncode not in (0, 1):                     # 1 = no match; anything else is no answer
                raise SystemExit(f"git grep {module} {BASE}: rc {g.returncode}: {g.stderr.strip()}")
            hits = g.stdout.splitlines()
            print(f"ADDED whole: {path} (absent at base; files at base naming {module!r}: {len(hits)})")
            if status != "A" or hits:
                bad.append(f"{path}: absent at base, but status {status} or named by {hits}")
        elif blob(BASE, path) == blob(m1, path):
            same = git("diff", BASE, p, "--", path) == git("diff", m1, M_PRIME, "--", path)
            print(f"#2116's hunk exactly: {path}: {same}")
            if not same:
                bad.append(f"{path}: git diff base P'' is not git diff M'^1 M'")
        else:
            bad.append(f"{path}: base holds {blob(BASE, path)}, neither M'^1's {blob(m1, path)} nor absent")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=("build", "check"))
    ap.add_argument("--expect")
    a = ap.parse_args(argv)
    grafts = Path(git("rev-parse", "--git-path", "info/grafts").strip())
    if (grafts if grafts.is_absolute() else REPO / grafts).exists():
        raise SystemExit(f"REFUSED: {grafts} exists; a graft could stand in for {BASE[:8]}'s parents")
    p = build()
    if a.action == "build":
        print(p)
        return 0
    bad = check(p)
    if a.expect is not None and a.expect != p:
        bad.append(f"P'' is {p}, not the expected {a.expect}")
    print("CHECK " + ("PASS" if not bad else "FAIL"))
    for b in bad:
        print("  " + b)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
