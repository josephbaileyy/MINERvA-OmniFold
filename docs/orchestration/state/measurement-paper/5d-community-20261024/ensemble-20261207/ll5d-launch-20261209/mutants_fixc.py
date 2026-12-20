#!/usr/bin/env python3
"""Mutants for the set-new fix (C) (DIR-RULING-SETNEW-FIX-C-1218): the sparse-paths.txt negation, fill_ll5d_pins's
NOT_DEPLOYED, and the real-callee map test that guards them.

    python3 -B mutants_fixc.py <this directory in a DETACHED checkout of the commit> > mutants-fixc-<sha>.txt

Never the live tree: each mutant edits one file of THAT checkout, runs the tests named for it, and restores the bytes
(checked by sha256). A BASELINE run of every named test comes first and must pass, or nothing is reported. A mutant is
KILLED when its tests exit non-zero; a survivor is reported as SURVIVED and the run exits 1.
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

MAP = "test_ll5d_sparse.SparseCoverage.test_the_deployed_fixval_code_is_the_validations"
BOUND = "test_ll5d_sparse.SparseCoverage.test_every_bound_file_is_in_the_wrapper"
NOTDEP = "test_ll5d_sparse.NotDeployed"
NEG = "!/nd-unfolding/ensemble/fixval/ens_data_fix.py\n"
FILTER = ' and p.relative_to(REPO).as_posix() not in NOT_DEPLOYED'

# (name, file, old, new, tests): old must occur exactly once in the file; old None appends new; old a list of
# (old, new) pairs applies each in order.
MUTANTS = [
    ("FC-negation-removed", "sparse-paths.txt", NEG, "", [MAP]),
    ("FC-negation-mistyped", "sparse-paths.txt", NEG, NEG.replace(".py\n", ".pyc\n"), [MAP]),
    # RETIRED, EQUIVALENT: FC-negation-before-the-dir (the negation MOVED above /nd-unfolding/ensemble/). git's non-cone
    # match lets the pattern naming the FILE decide whatever the order: the moved and the committed sets deployed the
    # same 987 files at f6755021 (git 2.43; the comparison is in mutants-fixc-*.txt). The committed order stays.
    ("FC-reincluded-by-the-wrapper-list", "sparse-wrapper.txt", None,
     "nd-unfolding/ensemble/fixval/ens_data_fix.py\n", [MAP]),
    ("FC-bound-filter-dropped", "fill_ll5d_pins.py", FILTER, "", [BOUND]),
    ("FC-check-not-deployed-uncalled", "fill_ll5d_pins.py", "    check_not_deployed()\n", "", [NOTDEP]),
    ("FC-check-not-deployed-inverted", "fill_ll5d_pins.py", "    if negated != sorted(NOT_DEPLOYED):",
     "    if negated == sorted(NOT_DEPLOYED):", [NOTDEP, BOUND]),
    ("FC-not-deployed-emptied", "fill_ll5d_pins.py",
     'NOT_DEPLOYED = ("nd-unfolding/ensemble/fixval/ens_data_fix.py",)', "NOT_DEPLOYED = ()", [NOTDEP, BOUND]),
]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(here: Path, tests: list[str]) -> int:
    r = subprocess.run([sys.executable, "-B", "-m", "unittest", *tests], cwd=here, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL)
    return r.returncode


def main(argv: list[str]) -> int:
    here = Path(argv[1]).resolve()
    head = subprocess.run(["git", "-C", str(here), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(here), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True).stdout
    if dirty:
        print(f"REFUSED: the checkout has tracked changes: {dirty[:300]}")
        return 2
    print(f"mutants_fixc at {head} in {here}")
    named = sorted({t for m in MUTANTS for t in m[4]})
    base = run(here, named)
    print(f"BASELINE {'PASS' if base == 0 else 'FAIL'} rc={base} :: {' '.join(named)}")
    if base:
        return 2
    survived = 0
    for name, rel, old, new, tests in MUTANTS:
        p = here / rel
        orig, want = p.read_bytes(), sha(p)
        text = orig.decode()
        pairs = old if isinstance(old, list) else ([] if old is None else [(old, new)])
        mutated = text if pairs or old is not None else text + new
        for o, n in pairs:
            if mutated.count(o) != 1:
                print(f"{name}: REFUSED (the old text occurs {mutated.count(o)} times in {rel})")
                return 2
            mutated = mutated.replace(o, n)
        try:
            p.write_bytes(mutated.encode())
            rc = run(here, tests)
        finally:
            p.write_bytes(orig)
        if sha(p) != want:
            print(f"{name}: RESTORE FAILED for {rel}")
            return 2
        killed = rc != 0
        print(f"{name}: {'KILLED' if killed else 'SURVIVED'} rc={rc} :: {' '.join(tests)}")
        survived += not killed
    # PLANTED: the map test on a recorded map with one VALUE flipped (same keys) must FAIL: it compares digests,
    # not only file names
    p = here / "test_ll5d_sparse.py"
    orig, want = p.read_bytes(), sha(p)
    flip = orig.decode().replace('recorded = json.loads(body)["fixval_code_sha256"]',
                                 'recorded = json.loads(body)["fixval_code_sha256"]; '
                                 'recorded = {k: ("0" * 64 if k == "fixval_core.py" else v) for k, v in recorded.items()}')
    try:
        p.write_bytes(flip.encode())
        rc = run(here, [MAP])
    finally:
        p.write_bytes(orig)
    if sha(p) != want:
        print("FC-map-value-flip: RESTORE FAILED")
        return 2
    print(f"FC-map-value-flip: {'KILLED' if rc else 'SURVIVED'} rc={rc} :: {MAP} (one recorded digest flipped)")
    survived += rc == 0
    total = len(MUTANTS) + 1
    print(f"MUTANTS-FIXC: {total - survived} of {total} killed")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
