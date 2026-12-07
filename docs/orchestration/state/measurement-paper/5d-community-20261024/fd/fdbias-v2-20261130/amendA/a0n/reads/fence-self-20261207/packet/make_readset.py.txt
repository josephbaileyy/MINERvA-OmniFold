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
tracked atime-named file under docs/orchestration. Any hit is a refusal, except a hit in a run's OWN closed atime
record listed in SELF_RECORDS (exact path and sha256, closure parsed by check_self; cov2d's terms, 2026-12-07). A proper ancestor of a read path that sits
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
# A run's OWN atime records, exempt from the atime-named clause only when CLOSED (cov2d's terms and the director's ruling,
# 2026-12-07; cov2d 12-06: the clause covers OPEN evidence only). One entry per terminal, fetched run: its job id, the
# commit holding its fetch, and the exact repo path and sha256 of its sacct row, fetch record (atime.json: a before AND an
# after for every path) and submit record (atime.txt: before-only rows, closed only by the fetch record). check_self()
# verifies every pin and parses the closure; a hit in an exempt file is then recorded, never refused. Every other
# atime-named file still refuses, and the protected test applies to the whole read set unchanged. A later run's records
# need their own entry, by review.
A0N = f"{MP}/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n"
SELF_RECORDS = {
    "A0-N run 1": {
        "job": "62751622",
        "fetch_commit": "a9cdc5fd23b6277bea5250f5fd1144ec61603c88",
        "sacct": (f"{A0N}/job-run-1/fetch/OUT-fetch/sacct-job.txt", "d1bb80a26b1164db02c4cabf23e4b55c2e7ae80128b3c45c7b44f4562fbc3823"),
        "fetch": (f"{A0N}/job-run-1/fetch/OUT-fetch/out/atime.json", "b7ca8332071425dfa020013a07c90f09e3d21dd409f7eebc6079b8b7c01ab3dd"),
        "submit": (f"{A0N}/job-run-1/submit/OUT-submit/atime.txt", "f4efb42c625ddbd19069bc32c8b404ff44596f36152d2552ddc8c5dab9fcf60e"),
    },
}
TERMINAL = {"COMPLETED", "FAILED", "CANCELLED", "TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL", "PREEMPTED", "BOOT_FAIL",
            "DEADLINE"}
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


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_self(repo: Path, table: dict) -> dict:
    """Verifies each SELF_RECORDS entry and returns {exempt repo path: run name}. Refuses, naming the file, on: an
    untracked or re-pinned file ("self record changed"); a sacct row that is not this job's or not terminal, a fetch
    record path without both a before and an after atime, or a submit-record path absent from the fetch record with both
    values ("self record not closed")."""
    tracked = set(subprocess.run(["git", "-C", str(repo), "ls-files", "docs/orchestration"], capture_output=True,
                                 text=True, check=True).stdout.splitlines())
    exempt = {}
    for run, e in table.items():
        for key in ("sacct", "fetch", "submit"):
            path, pin = e[key]
            if path not in tracked:
                raise Refusal(f"self record changed: {run} {key} {path} is not tracked")
            if sha256_file(repo / path) != pin:
                raise Refusal(f"self record changed: {run} {key} {path} does not match its pin")
        g = ["git", "-C", str(repo)]
        if subprocess.run(g + ["merge-base", "--is-ancestor", e["fetch_commit"], "HEAD"], capture_output=True).returncode:
            raise Refusal(f"self record changed: {run} fetch commit {e['fetch_commit']} is not an ancestor of HEAD")
        at = subprocess.run(g + ["show", f"{e['fetch_commit']}:{e['fetch'][0]}"], capture_output=True)
        if at.returncode or hashlib.sha256(at.stdout).hexdigest() != e["fetch"][1]:
            raise Refusal(f"self record changed: {run} fetch record differs from the one its fetch commit holds")
        rows = [ln.split("|") for ln in (repo / e["sacct"][0]).read_text().splitlines() if ln.strip()]
        if len(rows) != 1 or len(rows[0]) < 3 or rows[0][0] != e["job"] or rows[0][2] not in TERMINAL:
            raise Refusal(f"self record not closed: {run} sacct does not show job {e['job']} terminal: {rows}")
        rec = json.loads((repo / e["fetch"][0]).read_text())
        before, after = rec.get("before_ns"), rec.get("after_ns")
        if not isinstance(before, dict) or not isinstance(after, dict) or not before:
            raise Refusal(f"self record not closed: {run} fetch record has no before_ns/after_ns maps")
        for p in set(before) | set(after):
            if not (isinstance(before.get(p), int) and isinstance(after.get(p), int)):
                raise Refusal(f"self record not closed: {run} fetch record lacks a before or an after for {p}")
        lines = (repo / e["submit"][0]).read_text().splitlines()
        if not lines or not lines[0].strip().isdigit():
            raise Refusal(f"self record not closed: {run} submit record has no epoch line")
        for ln in lines[1:]:
            parts = ln.split(" ", 2)
            if len(parts) != 3 or not parts[0].isdigit() or parts[2] not in before or parts[2] not in after:
                raise Refusal(f"self record not closed: {run} submit row not closed by the fetch record: {ln!r}")
        exempt[e["fetch"][0]] = run
        exempt[e["submit"][0]] = run
    return exempt


def fence(repo: Path, rows: list[dict], self_records: dict | None = None) -> dict:
    self_records = SELF_RECORDS if self_records is None else self_records
    exempt = check_self(repo, self_records)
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
    atime_hits, agreed, self_hits = [], [], []
    for f in atime_files:
        text = (repo / f).read_text(errors="replace")
        for r in rows:
            if r["path"] in text:
                if f in exempt:
                    self_hits.append((r["path"], f))
                    continue
                ok = r["path"] in ATIME_AGREED and f.endswith(ATIME_AGREED[r["path"]][0])
                (agreed if ok else atime_hits).append((r["path"], f))
    if hits or atime_hits:
        raise Refusal(f"fence: protected hits ({len(hits)}) {hits}, atime hits ({len(atime_hits)}) {atime_hits}")
    for r in rows:
        r["read_mode"] = "strict-A" if any(a[0] == r["path"] for a in agreed) else "plain"
    return {"protected_paths": len(prot), "atime_files": len(atime_files), "hits": 0,
            "root_traversed": P,
            "traversal_relations_accepted": [{"ancestor": a, "above_protected": q} for a, q in sorted(traversal)],
            "atime_agreed": [{"path": a[0], "file": a[1], "basis": ATIME_AGREED[a[0]][1]} for a in agreed],
            "atime_hits_remaining": [],
            "self_exempt_records": len(exempt),
            "self_exempt_hits_per_file": {f: sum(1 for h in self_hits if h[1] == f) for f in sorted(exempt)}}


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
