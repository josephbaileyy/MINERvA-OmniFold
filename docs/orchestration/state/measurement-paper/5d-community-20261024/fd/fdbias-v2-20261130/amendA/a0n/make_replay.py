#!/usr/bin/env python3
"""Builds replay.json: A0-N (a)'s per-truth replay table and its table of known producer-code versions, from committed
sources only (no typed digest).
- Truth idents come from FD-F0's own table: nd-unfolding/fd_f0_regrade.py TRUTHS, RATIO, HYP and INPUT_NPZ_SHA256 (via
  s1_assemble). Each truth's committed ratio or hypothesis file is located by path and must hash to FD-F0's digest.
- The closure's ratio is the closure fetch's committed nuwro.json, which must hash to FD-F0's RATIO["closure_nuwro"].
- Code versions: for every file a product's meta.code_sha256 can name, the sha256 of each version in git history (`git
  log` on --ref). The recompute requires every recorded digest to be one of these.
- Refused code (the belt-and-braces of the director's ruling, 2026-12-06): s5c_pseudo versions without split_key_for,
  and s5p_nullexp versions whose commit's s5p_truths lacks hypothesis_weight.
Run: python3 -I make_replay.py --repo <worktree> --ref <commit> --write      (or --check)
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = "docs/orchestration/state"
FILES = {   # truth -> committed ratio/hypothesis path (each must hash to FD-F0's pin)
    "W1": f"{STATE}/s5n/eavail-ratio-nuwro-over-genie.json",
    "W2": f"{STATE}/s5e/w2-genie-mec-over-cv-eavailW.json",
    "W3": f"{STATE}/s5e/w3-nuwro-over-genie-pt-pz-eavail.json",
    "stage0c_gibuu": f"{STATE}/measurement-paper/5d-design-20261023/stage0/receipts-A/eavail-ratio-gibuu-over-genie-fluxfix.json",
    "A7_mnvtune": f"{STATE}/s5p/ratios/nullsJ/null-mnvtune_v1-J.json",
    "A7_genie_cv": f"{STATE}/s5p/ratios/nullsF/null-genie_cv-F.json",
    "A7_genie_mec": f"{STATE}/s5p/ratios/nullsF/null-genie_mec-F.json",
    "A7_nuwro": f"{STATE}/s5p/ratios/nullsF/null-nuwro_cv-F.json",
    "A7_gibuu": f"{STATE}/s5p/ratios/nullsF/null-gibuu_cv-F.json",
    "closure_nuwro": (f"{STATE}/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/closure-fetch/"
                      "run-1/out-cnf.GuD9MD/nuwro.json"),
}
A7_HYP = {"A7_mnvtune": "mnvtune_v1", "A7_genie_cv": "genie_cv", "A7_genie_mec": "genie_mec", "A7_nuwro": "nuwro_cv",
          "A7_gibuu": "gibuu_cv"}
CODE_FILES = {   # recorded name -> repository path
    "s5n_pseudo.py": "nd-unfolding/s5n_pseudo.py", "s5c_pseudo.py": "nd-unfolding/s5c_pseudo.py",
    "s5c_unfold.py": "nd-unfolding/s5c_unfold.py", "omnifold_nn_core.py": "nd-unfolding/omnifold_nn_core.py",
    "xsec_nd.py": "nd-unfolding/xsec_nd.py", "unfold_2d_omnifold_unbinned.py": "2d-unfolding/unfold_2d_omnifold_unbinned.py",
    "s5p_nullexp.py": "nd-unfolding/s5p_nullexp.py", "s5p_truths.py": "nd-unfolding/s5p_truths.py",
    "s5e_deform.py": "nd-unfolding/s5e_deform.py", "pvl_unfold.py": "nd-unfolding/pv-ladder/pvl_unfold.py",
    "pvl_lib.py": "nd-unfolding/pv-ladder/pvl_lib.py", "s5e_trace.py": "nd-unfolding/s5e_trace.py",
    "s5e_candidate.py": "nd-unfolding/s5e_candidate.py",
}
# The digests a product's meta.code_sha256 MUST carry, per producer kind (the truth path's files); ratio_nd also needs
# s5e_deform.py (B1 of read a0n-s7-r2, the director's ruling 2026-12-06).
REQUIRED = {"s5n": ["s5c_pseudo.py", "s5n_pseudo.py", "xsec_nd.py"],
            "hypothesis": ["s5c_pseudo.py", "s5n_pseudo.py", "s5p_nullexp.py", "xsec_nd.py"],
            "pvl": ["pvl_lib.py", "pvl_unfold.py", "xsec_nd.py"]}


def git(repo, *a, check=True):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=check).stdout


def show_bytes(repo, ref, path) -> bytes:
    return subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{path}"], capture_output=True, check=True).stdout


def defines(src: str, name: str) -> bool:
    try:
        return any(isinstance(n, ast.FunctionDef) and n.name == name for n in ast.parse(src).body)
    except SyntaxError:
        return False


def build(repo: Path, ref: str) -> dict:
    sys.path.insert(0, str(repo / "nd-unfolding"))
    import fd_f0_regrade as F
    truths = {t["name"]: t for t in F.TRUTHS}
    npz = F.INPUT_NPZ_SHA256
    table = {}
    for name in ("nominal", "W1", "W2", "W3", "stage0c_gibuu"):
        ident = truths[name]["ident"]
        start, count = truths[name]["seeds"]
        e = {"kind": "s5n", "truth": ident["truth"], "amplitude": ident["amplitude"],
             "eavail_ratio_sha256": ident["eavail_ratio_sha256"], "source": FILES.get(name),
             "seeds": [start, start + count - 1],
             "required_code": REQUIRED["s5n"] + (["s5e_deform.py"] if ident["truth"] == "ratio_nd" else [])}
        table[name] = e
    for name, key in A7_HYP.items():
        table[name] = {"kind": "hypothesis", "hypothesis_sha256": F.HYP[key], "source": FILES[name],
                       "seeds": [min(F.F4_SEEDS), max(F.F4_SEEDS)], "required_code": REQUIRED["hypothesis"]}
    table["closure_nuwro"] = {"kind": "pvl", "ratio_sha256": F.RATIO["closure_nuwro"], "source": FILES["closure_nuwro"],
                              "required_code": REQUIRED["pvl"]}
    for name, e in table.items():
        p = e.get("source")
        if p is None:
            continue
        want = e.get("eavail_ratio_sha256") or e.get("hypothesis_sha256") or e.get("ratio_sha256")
        got = hashlib.sha256(show_bytes(repo, ref, p)).hexdigest()
        if got != want:
            raise SystemExit(f"{name}: {p} hashes to {got}, FD-F0 pins {want}")
    versions, refused = {}, {}
    for rec, path in CODE_FILES.items():
        vs = {}
        for c in filter(None, git(repo, "log", ref, "--format=%H", "--", path).split("\n")):
            try:
                b = show_bytes(repo, c, path)
            except subprocess.CalledProcessError:
                continue
            vs[hashlib.sha256(b).hexdigest()] = c
        versions[rec] = sorted(vs)
        if rec == "s5c_pseudo.py":
            refused[rec] = sorted(s for s, c in vs.items() if not defines(show_bytes(repo, c, path).decode(), "split_key_for"))
        if rec == "s5p_nullexp.py":
            bad = []
            for s, c in vs.items():
                tr = show_bytes(repo, c, CODE_FILES["s5p_truths.py"]).decode()
                if not defines(tr, "hypothesis_weight"):
                    bad.append(s)
            refused[rec] = sorted(bad)
    return {"schema": "fdbias-a0n-replay/1", "ref": git(repo, "rev-parse", ref).strip(), "input_npz_sha256": npz,
            "truths": table, "code_versions": versions, "code_refused": refused}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--ref", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = json.dumps(build(a.repo.resolve(), a.ref), indent=1, sort_keys=True) + "\n"
    target = HERE / "replay.json"
    if a.write:
        target.write_text(text)
        print(hashlib.sha256(text.encode()).hexdigest())
        return 0
    ok = target.is_file() and target.read_text() == text
    print("replay.json " + ("matches a fresh build" if ok else "DIFFERS from a fresh build"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
