#!/usr/bin/env python3
"""Write verify-arrays-20261211/deploy-needs.txt: every path the class verification reads in its code copy.

    python3 -B make_deploy_needs.py            derive the list from the git index and write it (`git add` first)
    python3 -B make_deploy_needs.py --check    exit 1, naming the paths, if the file is not what the index gives

The list is derived, never edited (the director, 2026-12-24): sparse_deploy.required (the login's bound files, the paths
their code names, the guard's constants, the rosters the class tables name) plus every repo file the bound code imports,
directly or not, plus every tracked file one of those programs names beside itself (HERE / "name"). An import that leads
out of the copy, or to no file at all, is refused by name unless it is reviewed below. One repo-relative path a line, sorted; a directory ends in "/". login_verify.sh binds the file and,
after the checkout and before any sbatch, stops with the names of the paths that are not there. After a change to a bound file or a class
table: `git add` it, run this, `git add` the list, then run verify-arrays-20261211/fill_verify_pins.py.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sparse_deploy as sd  # noqa: E402

NEEDS = f"{sd.VPKG}/deploy-needs.txt"


#: reviewed 2026-12-24: not modules of this repo. numpy is installed; the other two are words of verify_guard's text
NOT_REPO_MODULES = {"numpy", "calls", "happens"}
#: reviewed 2026-12-24: (module, importer) found outside the copy, imported inside a function no verification calls
#: (test_sparse_deploy.T1Imports holds the premise)
LAZY_OUTSIDE = {("evw5d", "nd-unfolding/ensemble/ensemble_data.py")}


class Refused(Exception):
    """The bound code imports a module the copy will not hold."""


def imports(rev: str) -> set[str]:
    """Every repo file the entry code imports. Refused, with the names, if one lies outside the copy or is not found."""
    seen, unresolved, outside = sd.import_closure(rev, sd.entries(rev, "verify"), "verify")
    bad = [f"{m} (imported by {f}): not found" for m, fs in unresolved.items() if m not in NOT_REPO_MODULES for f in fs]
    bad += [f"{m} (imported by {f}): {p} is outside the copy" for m, hits in outside.items() for p, f, how in hits
            if how == "top" or (m, f) not in LAZY_OUTSIDE]
    if bad:
        raise Refused("; ".join(sorted(bad)))
    return seen


def beside(rev: str, files) -> set[str]:
    """Names a program builds from its own folder, HERE / "a" / "b"; derive keeps those that are tracked."""
    return {"/".join([f.rsplit("/", 1)[0], *re.findall(r'"([^"]+)"', m)]) for f in files if f.endswith(".py")
            for m in re.findall(r'\bHERE((?:\s*/\s*"[^"]+")+)', sd.show(rev, f))}


def derive(rev: str) -> list[str]:
    """The list at rev: a commit or a tree."""
    paths = set(sd.required(rev, "verify")) | imports(rev)
    paths |= beside(rev, paths)
    return sorted(p + ("/" if t == "tree" else "") for p, t in sd.types(rev, paths).items())


def main(argv: list[str]) -> int:
    if argv not in ([], ["--check"]):
        raise SystemExit("usage: make_deploy_needs.py [--check]")
    try:
        want = derive(sd.git("write-tree", cwd=sd.REPO).strip())
    except Refused as e:
        raise SystemExit(f"make_deploy_needs: REFUSED: {e}") from None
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
