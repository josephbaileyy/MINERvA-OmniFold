#!/usr/bin/env python3
"""The producer files an LL5D job needs from its sparse deploy (the director, 2026-12-12, (d)), from committed files at
the producer commit (read with ``git show``; nothing copied):

* the static import closure of the writer (``nd-unfolding/ll5d_b.py``) and of the fix-validation check's producer
  imports, over the producer's import roots (ROOTS);
* every module re-smoke 4 actually loaded (its run record's ``module_origins``, in the committed fetch receipt);
* every tracked repo path that a module re-smoke 4 loaded (or an entry) names in a string literal: a file, or a
  directory's tracked files. The scan is over the LOADED modules only: the static closure over-approximates (imports
  inside functions the writer never calls), and its modules' literals would pull in whole receipt trees;
and, in ``sparse-wrapper.txt``, every file the DRIVER opens from the WRAPPER checkout at each pass (ll5d-repin-r1
read, BLOCKER: 18 of them were outside the sparse set): the launch table's sources (``check_sources``), its rerun
manifest and fix files, the world's pins and manifest, from the table ``make_launch_tables.build`` makes at the
login's COMMIT and PRODUCER; and every ``{path, sha256}`` the committed ``plan.json`` binds (its gates). These are
wrapper files (several exist only at the deploy commit M, not at the producer), so the gates check them in the wrapper.

    make_sparse_required.py --producer SHA --write    # writes sparse-required.txt and sparse-wrapper.txt here
    make_sparse_required.py --producer SHA --check    # exit 1 if either committed file differs from the build

``run_ll5d_launch.py``'s gates refuse a producer deploy missing any listed file, at the start of every pass;
``test_ll5d_sparse.py`` fails if a listed file is outside ``sparse-paths.txt``.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "sparse-required.txt"
OUT_WRAPPER = HERE / "sparse-wrapper.txt"
REPO = HERE.parents[6]
ROOTS = ("nd-unfolding", "2d-unfolding/cov2d", "2d-unfolding")          # the producer's import roots, in order
ENTRIES = ("nd-unfolding/ll5d_b.py", "nd-unfolding/fd_1b_mc.py", "nd-unfolding/s5p_numerics.py",
           "nd-unfolding/s5n_pseudo.py", "nd-unfolding/s5c_unfold.py", "nd-unfolding/s5e_trace.py")
RS4 = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-run-20261211/"
       "fetch-smoke-20261212T054149Z/s.out")
ORIGIN = re.compile(r'"[A-Za-z0-9_]+": "/pscratch/[^"]*/deploy/producer-[0-9a-f]{40}/([^"]+\.py)"')
LITERAL = re.compile(r"(?:docs|nd-unfolding|2d-unfolding)/[A-Za-z0-9_./-]+")
HEX40 = re.compile(r"[0-9a-f]{40}")


class Refused(Exception):
    pass


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise Refused(f"git {' '.join(args)}: rc {r.returncode}")
    return r.stdout


def imports(src: str) -> set[str]:
    out = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            out |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            out.add(node.module.split(".")[0])
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "import_module" and node.args \
                and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            out.add(node.args[0].value.split(".")[0])
    return out


def driver_reads(producer: str) -> set[str]:
    """The wrapper files run_ll5d_launch.gates() opens (check_sources, check_plan, the writer argv's pins/manifest, set
    new's roster and input manifest)."""
    sys.path.insert(0, str(HERE))
    import make_launch_tables as mlt
    login = (HERE / "ll5d_login.sh").read_text()
    commit = re.search(r"^COMMIT=([0-9a-f]{40})\b", login, re.M)
    if not commit:
        raise Refused("ll5d_login.sh names no COMMIT=")
    try:
        table = mlt.build(REPO, commit[1], producer)[0]
    except mlt.Refused as exc:
        raise Refused(f"the launch table at the login's COMMIT: {exc}") from None
    out = {s["path"] for s in table["sources"].values()}
    out |= {table["rerun_manifest"], table["fix_files"]["path"], table["world"]["pins"], table["world"]["manifest"],
            table["new_set"]["inputs"]["path"], table["new_set"]["roster"]["path"]}     # set new's frozen files

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("path"), str) and isinstance(x.get("sha256"), str):
                out.add(x["path"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(wrapper_bound(json.loads((HERE / "plan.json").read_text())))
    return out


def wrapper_bound(plan: dict) -> dict:
    """The plan less validation_pass's ``fix_validation`` (RS5's stat-1 done marker and fixval-check record): those
    are files in RS5's PW on scratch, which the purge gate re-hashes there, never wrapper files. Only that subtree is
    dropped, so any other absolute path the plan binds still refuses as an untracked driver read."""
    plan = json.loads(json.dumps(plan))
    vp = (plan.get("gates") or {}).get("validation_pass")
    if isinstance(vp, dict):
        vp.pop("fix_validation", None)
    return plan


def build(producer: str) -> tuple[bytes, bytes]:
    if not HEX40.fullmatch(producer):
        raise Refused("--producer must be 40 hex")
    tracked = set(git("ls-tree", "-r", "--name-only", producer).split("\n")) - {""}
    by_name = {}
    for root in ROOTS:
        for p in sorted(tracked):
            if p.endswith(".py") and str(Path(p).parent) == root:
                by_name.setdefault(Path(p).stem, p)             # first root wins, as on sys.path
    loaded = set(ORIGIN.findall(git("show", f"HEAD:{RS4}")))
    if len(loaded) < 20 or not loaded <= tracked:
        raise Refused(f"RS4's module_origins: {len(loaded)} modules, untracked {sorted(loaded - tracked)}")
    need, todo = set(), [*ENTRIES, *sorted(loaded)]
    while todo:
        p = todo.pop()
        if p in need:
            continue
        if p not in tracked:
            raise Refused(f"{p} is not tracked at {producer}")
        need.add(p)
        src = git("show", f"{producer}:{p}")
        todo += [by_name[n] for n in imports(src) if n in by_name]
    lits = set()
    for p in sorted(loaded | set(ENTRIES)):
        for lit in LITERAL.findall(git("show", f"{producer}:{p}")):
            lit = lit.rstrip("/.")
            hits = {t for t in tracked if t == lit or t.startswith(lit + "/")}
            lits |= hits
    files = sorted(need | lits)
    head = (f"# generated by make_sparse_required.py at producer {producer}: {len(need)} closure modules "
            f"({len(loaded)} loaded by RS4), {len(lits)} named repo files\n")
    reads = driver_reads(producer)
    untracked = sorted(r for r in reads if r not in set(git("ls-files").split("\n")))
    if untracked:
        raise Refused(f"driver reads that are not tracked files: {untracked[:5]}")
    whead = (f"# generated by make_sparse_required.py: the {len(reads)} wrapper files run_ll5d_launch's gates open "
             f"(table sources at the login's COMMIT, producer {producer}; plan.json's bound files)\n")
    return ((head + "".join(f + "\n" for f in files)).encode(),
            (whead + "".join(f + "\n" for f in sorted(reads))).encode())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--producer", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        raws = build(a.producer)
    except Refused as exc:
        print(f"REFUSED: {exc}")
        return 2
    rc = 0
    for out, raw in zip((OUT, OUT_WRAPPER), raws):
        if a.write:
            out.write_bytes(raw)
            print(f"wrote {out.name}: {raw.count(b'\n') - 1} files")
            continue
        ok = out.is_file() and out.read_bytes() == raw
        print(f"{'PASS' if ok else 'FAIL'}: {out.name} {'equals' if ok else 'differs from'} the build at {a.producer}")
        rc |= 0 if ok else 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
