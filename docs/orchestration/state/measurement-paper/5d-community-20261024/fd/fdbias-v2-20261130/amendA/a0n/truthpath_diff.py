#!/usr/bin/env python3
"""FDBIAS A0-N (a): is the TRUTH PATH byte-identical across every git version of the producer files? (director,
2026-12-06)

For each producer file, every version in git history (`git log --format=%H -- <file>` on the given ref) is read from
git objects. For each named root function, the source of the root is extracted, together with every module-level
function, class or assignment it references by name, transitively. Each version's extract is hashed. The truth path is
"identical" for a file when all versions give one hash. All versions are compared, a superset of the versions any
product could have recorded.
Prints one JSON object (per file: versions, their dates, commits, file sha256, truth-path sha256, and whether all
agree). Run: python3 -I truthpath_diff.py --repo <worktree> [--ref origin/main]
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOTS = {
    "nd-unfolding/s5n_pseudo.py": ["true_xsec", "truth_weight", "eavail_ratio_weight", "build_pseudo"],
    "nd-unfolding/s5c_pseudo.py": ["half_mask", "split_key_for", "truth_weight"],
    "nd-unfolding/s5c_unfold.py": ["load_inputs"],
    "nd-unfolding/xsec_nd.py": ["extract_cross_section_nd"],
    "nd-unfolding/s5p_truths.py": ["hypothesis_weight", "install", "load_fine_rho"],
    "nd-unfolding/s5e_deform.py": ["install_ratio_truth", "ratio_weight"],
    "nd-unfolding/pv-ladder/pvl_lib.py": ["row_weight", "closure_inputs", "npz_axes"],
}


def git(repo: Path, *args) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def top_level(tree):
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out[node.name] = node
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                for n in ast.walk(t):
                    if isinstance(n, ast.Name):
                        out[n.id] = node
    return out


def closure(src: str, roots):
    tree = ast.parse(src)
    defs = top_level(tree)
    seen, todo = [], [r for r in roots if r in defs]
    missing = [r for r in roots if r not in defs]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.append(name)
        for n in ast.walk(defs[name]):
            if isinstance(n, ast.Name) and n.id in defs and n.id not in seen:
                todo.append(n.id)
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in defs:
                todo.append(n.value.id)
    nodes = sorted({id(defs[n]): defs[n] for n in seen}.values(), key=lambda d: d.lineno)
    text = "\n".join(ast.get_source_segment(src, d) for d in nodes)
    return text, sorted(seen), missing


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--ref", default="origin/main")
    a = ap.parse_args(argv)
    res, all_same = {}, True
    for path, roots in ROOTS.items():
        commits = git(a.repo, "log", a.ref, "--format=%H %cs", "--", path).split("\n")
        versions = []
        for line in filter(None, commits):
            c, date = line.split()
            try:
                src = git(a.repo, "show", f"{c}:{path}")
            except subprocess.CalledProcessError:
                continue                     # a commit that deleted or renamed the file
            text, names, missing = closure(src, roots)
            versions.append({"commit": c[:12], "date": date, "file_sha256": hashlib.sha256(src.encode()).hexdigest(),
                             "truth_path_sha256": hashlib.sha256(text.encode()).hexdigest(),
                             "names": names, "roots_missing": missing})
        hashes = {v["truth_path_sha256"] for v in versions}
        same = len(hashes) == 1 and not any(v["roots_missing"] for v in versions)
        all_same &= same
        res[path] = {"versions": len(versions), "truth_path_identical": same,
                     "distinct_truth_paths": len(hashes), "detail": versions}
    print(json.dumps({"ref": a.ref, "all_truth_paths_identical": all_same, "files": res}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
