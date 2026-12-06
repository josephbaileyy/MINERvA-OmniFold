#!/usr/bin/env python3
"""FDBIAS A0-N: the read set, derived from committed inventories only, and fenced against cov2d's protected paths.

A DRAFT (NOT RUN on NERSC, NOT BOUND). Amendment A §7 (AMENDMENT-A-DRAFT-20261202.md:226-263) gives A0-N's products per
truth. Every path here comes from a committed inventory, never from memory:
- row 1 (s5e assessment): nominal 40, and W1, W2 and W3 20 each, from
  5d-design-20261023/stage0/INVENTORY.sha256 (267c6c7c…), the lines under s5e-20260925/runs/cand/assess/{nominal,W1,W2,W3}/
  (q3 and eavail_gibuu are not A0-N truths);
- row 2 (Stage 0c GiBUU): 20, from 5d-design-20261023/stage0/receipts-A/products.sha256 (e7148c9d…), the runs/new_gibuu/
  lines, rooted at $P/5d-stage0-20261023/ (FD-F0-DECLARATION.md:77);
- row 3 (closure_nuwro): the single product $P/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz, with its digest
  from nd-unfolding/pv-ladder/readouts/cmodel_5d.json inputs.products_sha256 (fff9030e…) (FD-F0-DECLARATION.md:78);
- row 4 (A7 f4): 80, from fd/F4-PRESERVE-INVENTORY.sha256 (16 per truth);
- the four fine-rho npz, from the committed fine ratios' rho_npz fields (amendA/adapters/README.md:181-190);
- the bank: FD-PRR's staged copy, read only by bank_rowid.py (director (b-i), cov2d's pre-fence agreement, 2026-12-06).
Every path is tested against cov2d's 36 protected paths (equal, under, over, or protected-is-ancestor) and against every
tracked atime-named file under docs/orchestration. Any hit is a refusal. A proper ancestor of a read path that sits
above a protected path (a directory traversed by path lookup, never listed) is REPORTED as an accepted traversal
relation, not refused (cov2d, 2026-12-06).

Run: python3 -I make_readset.py --repo <worktree> --out <readset.tsv>     (prints the counts and the fence result)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import subprocess
import sys
from pathlib import Path

P = "/pscratch/sd/j/josephrb"
MP = "docs/orchestration/state/measurement-paper"
INV_S5E = (f"{MP}/5d-design-20261023/stage0/INVENTORY.sha256",
           "267c6c7c")
INV_STAGE0 = (f"{MP}/5d-design-20261023/stage0/receipts-A/products.sha256", "e7148c9d")
INV_F4 = (f"{MP}/5d-community-20261024/fd/F4-PRESERVE-INVENTORY.sha256", "c3c245cf")
CMODEL = "nd-unfolding/pv-ladder/readouts/cmodel_5d.json"
CLOSURE = f"{P}/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz"
STAGE0_ROOT = f"{P}/5d-stage0-20261023"
FINE_RATIOS = {   # truth -> committed fine ratio json (its rho_npz field names the npz and its sha256)
    "A7_genie_cv": "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json",
    "A7_genie_mec": "docs/orchestration/state/s5p/ratios/nullsF/null-genie_mec-F.json",
    "A7_nuwro": "docs/orchestration/state/s5p/ratios/nullsF/null-nuwro_cv-F.json",
    "A7_gibuu": "docs/orchestration/state/s5p/ratios/nullsF/null-gibuu_cv-F.json",
}
BANK = (f"{P}/fd-prr-20261108/stage/bank/cv.npz",
        "072643e1e86ed0f359fa2dc94b87eebe5c9437615c05df5fbeb65e7d89ce9e3b")
# An atime-named path may enter only by an explicit, recorded agreement, and is then read in the strict mode (A): lstat
# (regular, nlink 1, size and digest), O_NOATIME with no fallback, the pin before the truth keys, st_atime unchanged.
ATIME_AGREED = {
    CLOSURE: ("fd/receipts-ref-g1/atime/stat-all-20261105T154245Z.txt",
              "REF-G1 atime dependence lapsed (audit closed 2026-11-05); cov2d's agreement and the director's ruling "
              "(A), 2026-12-06"),
}
PROTECTED_CONFIG = f"{MP}/5d-community-20261024/fd/rpd-reco/flux4-20261126/production-config.ready.json"
COUNTS = {"nominal": 40, "W1": 20, "W2": 20, "W3": 20, "stage0c_gibuu": 20, "closure_nuwro": 1,
          "A7_mnvtune": 16, "A7_genie_cv": 16, "A7_genie_mec": 16, "A7_nuwro": 16, "A7_gibuu": 16}
F4_TRUTH = {"mnvtune_half": "A7_mnvtune", "genie_cv_half": "A7_genie_cv", "genie_mec_half": "A7_genie_mec",
            "nuwro_cv_half": "A7_nuwro", "gibuu_cv_half": "A7_gibuu"}


class Refusal(Exception):
    pass


def show(repo: Path, path: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{path}"], capture_output=True, text=True,
                          check=True).stdout


def pinned(repo: Path, inv: tuple[str, str]) -> list[tuple[str, str]]:
    text = show(repo, inv[0])
    if not hashlib.sha256(text.encode()).hexdigest().startswith(inv[1]):
        raise Refusal(f"{inv[0]} is not {inv[1]}…")
    return [tuple(line.split(None, 1)) for line in text.splitlines() if line.strip()]


def build(repo: Path) -> list[dict]:
    rows = []
    for sha, path in pinned(repo, INV_S5E):
        parts = path.split("/runs/cand/assess/")
        if len(parts) == 2 and parts[1].split("/")[0] in ("nominal", "W1", "W2", "W3"):
            rows.append({"truth": parts[1].split("/")[0], "role": "product", "path": path, "sha256": sha})
    for sha, rel in pinned(repo, INV_STAGE0):
        if rel.startswith("runs/new_gibuu/"):
            rows.append({"truth": "stage0c_gibuu", "role": "product", "path": f"{STAGE0_ROOT}/{rel}", "sha256": sha})
    cm = json.loads(show(repo, CMODEL))["inputs"]["products_sha256"]["L-5D-PV_e_closure_nuwro"]
    rows.append({"truth": "closure_nuwro", "role": "product", "path": CLOSURE, "sha256": cm})
    for sha, path in pinned(repo, INV_F4):
        rows.append({"truth": F4_TRUTH[path.split("/f4/")[1].split("/")[0]], "role": "product", "path": path,
                     "sha256": sha})
    for truth, rel in FINE_RATIOS.items():
        rho = json.loads(show(repo, rel))["rho_npz"]
        rows.append({"truth": truth, "role": "fine-rho", "path": rho["path"], "sha256": rho["sha256"]})
    rows.append({"truth": "-", "role": "bank (bank_rowid.py only)", "path": BANK[0], "sha256": BANK[1]})
    got = {}
    for r in rows:
        if r["role"] == "product":
            got[r["truth"]] = got.get(r["truth"], 0) + 1
    if got != COUNTS:
        raise Refusal(f"product counts {got} != {COUNTS}")
    if len({r["path"] for r in rows}) != len(rows):
        raise Refusal("a path appears twice")
    return rows


def ancestors(p: str) -> list[str]:
    out = []
    while p not in ("/", ""):
        out.append(p)
        p = posixpath.dirname(p)
    return out


def fence(repo: Path, rows: list[dict]) -> dict:
    prot = [q.rstrip("/") for q in json.loads(show(repo, PROTECTED_CONFIG))["cov2d_protected_paths"]]
    if len(prot) != 36:
        raise Refusal(f"{len(prot)} protected paths, expected 36")
    hits = []
    traversal = set()   # a proper ancestor of a read path that sits above a protected path: reported, not refused
    for r in rows:
        t = r["path"]
        for q in prot:
            if t == q or t.startswith(q + "/") or q.startswith(t + "/") or q in ancestors(t):
                hits.append((t, q))
        for a in ancestors(t)[1:]:
            if not a.startswith(P + "/"):
                continue        # the user root and above are traversed by every path; reported once, below
            for q in prot:
                if q.startswith(a + "/"):
                    traversal.add((a, q))
    atime_files = [f for f in subprocess.run(["git", "-C", str(repo), "ls-files", "docs/orchestration"],
                                             capture_output=True, text=True, check=True).stdout.splitlines()
                   if "atime" in f.lower()]
    atime_hits, agreed = [], []
    for f in atime_files:
        text = (repo / f).read_text(errors="replace")
        for r in rows:
            if r["path"] in text:
                ok = r["path"] in ATIME_AGREED and f.endswith(ATIME_AGREED[r["path"]][0])
                (agreed if ok else atime_hits).append((r["path"], f))
    if hits or atime_hits:
        raise Refusal(f"fence: protected hits {hits[:5]}, atime hits {atime_hits[:5]}")
    for r in rows:
        r["read_mode"] = "strict-A" if any(a[0] == r["path"] for a in agreed) else "plain"
    return {"protected_paths": len(prot), "atime_files": len(atime_files), "hits": 0,
            "root_traversed": P,
            "traversal_relations_accepted": [{"ancestor": a, "above_protected": q} for a, q in sorted(traversal)],
            "atime_agreed": [{"path": a[0], "file": a[1], "basis": ATIME_AGREED[a[0]][1]} for a in agreed]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        rows = build(a.repo)
        f = fence(a.repo, rows)
    except Refusal as e:
        print(f"REFUSED: {e}")
        return 3
    a.out.write_text("truth\trole\tread_mode\tpath\tsha256\n" + "".join(
        f"{r['truth']}\t{r['role']}\t{r['read_mode']}\t{r['path']}\t{r['sha256']}\n" for r in rows))
    print(json.dumps({"rows": len(rows), "products": sum(r["role"] == "product" for r in rows), "fence": f}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
