#!/usr/bin/env python3
"""Write verify-arrays-20261211/deploy-needs.txt: every path the class verification reads in its code copy.

    python3 -B make_deploy_needs.py            derive the list from the git index and write it (`git add` first)
    python3 -B make_deploy_needs.py --check    exit 1, naming the paths, if the file is not what the index gives

The list is derived, never edited (the director, 2026-12-24): sparse_deploy.required (the login's bound files, the paths
their code names, the guard's constants, the rosters the class tables name) plus every repo file the bound code imports,
directly or not. One repo-relative path a line, sorted; a directory ends in "/". login_verify.sh binds the file and,
after the checkout and before any sbatch, stops with the names of the paths that are not there. After a change to a bound file or a class
table: `git add` it, run this, `git add` the list, then run verify-arrays-20261211/fill_verify_pins.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sparse_deploy as sd  # noqa: E402

NEEDS = f"{sd.VPKG}/deploy-needs.txt"


def derive(rev: str) -> list[str]:
    """The list at rev: a commit or a tree."""
    paths = set(sd.required(rev, "verify")) | sd.import_closure(rev, sd.entries(rev, "verify"), "verify")[0]
    return sorted(p + ("/" if t == "tree" else "") for p, t in sd.types(rev, paths).items())


def main(argv: list[str]) -> int:
    if argv not in ([], ["--check"]):
        raise SystemExit("usage: make_deploy_needs.py [--check]")
    want = derive(sd.git("write-tree", cwd=sd.REPO).strip())
    f = sd.REPO / NEEDS
    have = f.read_text().splitlines() if f.is_file() else []
    if argv:
        for sign, some in (("missing from the list", set(want) - set(have)), ("not needed", set(have) - set(want))):
            for p in sorted(some):
                print(f"{sign}: {p}")
        print(f"make_deploy_needs --check: {'OK' if want == have else 'DRIFT'}, {len(want)} paths")
        return 0 if want == have else 1
    f.write_text("".join(p + "\n" for p in want))
    print(f"{NEEDS}: {len(want)} paths")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
