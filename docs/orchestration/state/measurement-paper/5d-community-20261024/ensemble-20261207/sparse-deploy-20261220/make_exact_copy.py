#!/usr/bin/env python3
"""Write the exact code copy of the F0 re-validation (login_f.sh's modes smoke-r and submit-r): what it copies, and what it needs.

    python3 -B make_exact_copy.py            derive both files from the git index and write them (`git add` first)
    python3 -B make_exact_copy.py --check    exit 1, naming the rows, if a file is not what the index gives

    final-members-20261210/deploy-exact-patterns.tsv   <copy> TAB <pattern>   git sparse-checkout patterns (--no-cone)
    final-members-20261210/deploy-exact-needs.tsv      <copy> TAB <path>      files the two modes read in that copy

<copy> is "wrapper" or a producer's commit. The other modes of login_f.sh keep their folders (deploy-cone-*.txt).
The director, 2026-12-24: exact patterns for these two modes only, at most CAP inodes; a program makes the list; the login
compares all five copies with it before any submit.

Both files are derived, never edited. The wrapper needs what sparse_deploy.required gives for the two modes' tables, plus
every repo file its programs import. A producer needs the code files its members hash, the {PROD}/ paths in their commands,
and every repo file that their writer's own program imports. UNNOTICED names what the run could miss without stopping; it
must be on the list, and no folder with an __init__.py may lie directly in a producer's code folders. The patterns are the folders of these files, whole, plus the .py files directly in
nd-unfolding and 2d-unfolding, where modules are looked up by name. An import that is found nowhere, or outside the copy,
is refused by name unless it is reviewed below. After a change to a bound file or a table: `git add` it, run
make_final_c.py, `git add`, run this, `git add`, run make_final_c.py again (its login binds both files).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sparse_deploy as sd  # noqa: E402

PATTERNS, NEEDS = f"{sd.FPKG}/deploy-exact-patterns.tsv", f"{sd.FPKG}/deploy-exact-needs.tsv"
MODES = ("smoke-r", "submit-r")
#: the director, 2026-12-24: 1,694 inodes at 06351d64, +20%. At main 81058456 the copy has 1,767 (wrapper 922; producers 218, 203, 190, 233)
CAP = 2033
LOOKUP = ("nd-unfolding", "2d-unfolding")
CODE = tuple(f"/{d}/*.py" for d in LOOKUP)
#: the wrapper's program -> what it loads from the producer copy, under nd-unfolding/
RUNS = {"s5p_nullexp": ("s5p_nullexp.py",), "s5n_pseudo": ("s5n_pseudo.py", "s5e_candidate.py"), "pvl_unfold": ("pv-ladder/pvl_unfold.py",),
        "ensemble_data": ("s5p_numerics.py", "s5e_trace.py", "s5p_stage1_inspect.py", "xsec_nd.py")}     # the table step (its --writer, and reporting_grid)
#: installed packages, and omnifold, which the 2d driver's own main looks up at an absolute path outside the copy (test_sparse_deploy.py)
NOT_REPO_MODULES = {"numpy", "ROOT", "lightgbm", "xgboost", "tensorflow", "omnifold"}
#: reviewed 2026-12-24: (module, importer) found outside the copy, imported inside a function these modes do not call
#: (the premise, that no attempt runs the nd driver, is tested in test_sparse_deploy.T1Imports)
LAZY_OUTSIDE = {("omnifold", "nd-unfolding/unfold_nd_omnifold_unbinned.py")}
#: reviewed 2026-12-24 (f0-reval-copy-20261224/VERDICTS.tsv, all 132 places): what the code treats as normal when it is
#: absent, and must find: (the copy it is in, or "producers" for each of them; a file, or a folder of which one file is needed)
UNNOTICED = (("wrapper", "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json"),    # run_pilot_c.py: `and p.is_file()`
             ("producers", "2d-unfolding/"))                                                    # ens_capture.py: `.is_dir()`


class Refused(Exception):
    """The two modes need something the copy will not hold."""


def mode_tables(rev: str) -> dict[str, dict]:
    """The tables of the two modes, which must be the same ones."""
    modes, tabs = sd.final_modes(rev), sd.final_tables(rev)
    if set(modes[MODES[0]]) != set(modes[MODES[1]]):
        raise Refused("smoke-r and submit-r load different tables")
    return {p: tabs[p] for p in modes[MODES[0]]}


def closure(rev: str, start, which: str, cone_rev: str) -> set[str]:
    """Every repo file the start files import. Refused, with the names, if one is found nowhere or outside the folders."""
    seen, unresolved, outside = sd.import_closure(rev, start, which, cone_rev=cone_rev)
    bad = [f"{m} (imported by {f} at {rev[:8]}): not found" for m, fs in unresolved.items() if m not in NOT_REPO_MODULES for f in fs]
    bad += [f"{m} (imported by {f} at {rev[:8]}): {p} is outside the copy" for m, hits in outside.items() for p, f, how in hits
            if how == "top" or (m, f) not in LAZY_OUTSIDE]
    if bad:
        raise Refused("; ".join(sorted(bad)))
    return seen


def needs(rev: str) -> dict[str, set[str]]:
    """{copy: the files it must hold} at rev, a commit or a tree."""
    tabs, every = mode_tables(rev), sd.final_tables
    sd.final_tables = lambda _rev: tabs              # required, entries and producer_required then see these tables only
    try:
        out = {"wrapper": set(sd.required(rev, "final-wrapper")) | closure(rev, sd.entries(rev, "final-wrapper"), "final-wrapper", rev)}
        for c, r in sd.producer_required(rev, "final").items():
            out[c] = {p for p, t in sd.types(c, set(r)).items() if t == "blob"}
    finally:
        sd.final_tables = every
    for t in tabs.values():
        for a in t["attempts"] + ([t["table"]] if t.get("table") else []):
            writer = a["cmd"][0].rsplit("/", 1)[1].removeprefix("ens_").removesuffix(".py")
            start = [f"nd-unfolding/{x}" for x in RUNS[writer]]
            c = a["producer_commit"]
            if len(sd.types(c, start)) != len(start):
                raise Refused(f"{c[:8]} does not hold {start}")
            out[c] |= closure(c, start, "final-producer", rev)
    check_unnoticed(out)
    return out


def check_unnoticed(need: dict[str, set[str]]) -> None:
    """The two kinds of absence that would not stop the run: an UNNOTICED file, and a package folder in a code folder, which
    ens_capture.module_origins looks for by its __init__.py and the patterns would leave out."""
    for where, path in UNNOTICED:
        for c in (sorted(set(need) - {"wrapper"}) if where == "producers" else [where]):
            if not any(p == path or (path.endswith("/") and p.startswith(path)) for p in need[c]):
                raise Refused(f"{path} is not on the list of {c}: the run would not notice")
    for c in sorted(set(need) - {"wrapper"}):
        for d in LOOKUP:
            subs = sd.git("ls-tree", "-d", "--name-only", c, "--", f"{d}/", cwd=sd.REPO).splitlines()
            pk = sd.types(c, [f"{s}/__init__.py" for s in subs])
            if pk:
                raise Refused(f"{c[:8]} has packages in {d}, which the patterns leave out: {sorted(pk)}")


def patterns(files: set[str], wrapper: bool) -> list[str]:
    dirs = {p.rsplit("/", 1)[0] for p in files if "/" in p} - set(LOOKUP)
    dirs = {d for d in dirs if not any(d.startswith(e + "/") for e in dirs)}
    return ["/" + d + "/" for d in sorted(dirs)] + [*CODE] + (sorted("/" + p for p in files if "/" not in p) if wrapper else [])


def derive(rev: str) -> dict[str, str]:
    """{path: text} of both files at rev. The wrapper's rows first, then the producers' by commit."""
    need = needs(rev)
    order = ["wrapper", *sorted(set(need) - {"wrapper"})]
    return {PATTERNS: "".join(f"{c}\t{p}\n" for c in order for p in patterns(need[c], c == "wrapper")),
            NEEDS: "".join(f"{c}\t{p}\n" for c in order for p in sorted(need[c]))}


def main(argv: list[str]) -> int:
    if argv not in ([], ["--check"]):
        raise SystemExit("usage: make_exact_copy.py [--check]")
    try:
        want = derive(sd.git("write-tree", cwd=sd.REPO).strip())
    except Refused as e:
        raise SystemExit(f"make_exact_copy: REFUSED: {e}") from None
    bad = 0
    for path, text in want.items():
        f = sd.REPO / path
        have = f.read_text() if f.is_file() else ""
        if argv:
            for sign, x, y in (("missing", text, have), ("not needed", have, text)):
                for row in sorted(set(x.splitlines()) - set(y.splitlines())):
                    print(f"{path.rsplit('/', 1)[1]}: {sign}: {row}")
            bad += text != have
        else:
            f.write_text(text)
        print(f"{path.rsplit('/', 1)[1]}: {len(text.splitlines())} rows{(', DRIFT' if text != have else ', OK') if argv else ''}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
