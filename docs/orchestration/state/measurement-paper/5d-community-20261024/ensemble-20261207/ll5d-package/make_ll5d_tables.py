#!/usr/bin/env python3
"""ENSEMBLE (B) ll5d_b launch package, DRAFT: the task tables, generated from committed files at a pinned commit
(read with ``git show``; nothing copied). Binds nothing.

Sources (all at --commit):
* the bulk lanes: ``fd/receipts-ll5d/bulk/package/bulk-lanes.tsv`` (1,649 items of section 9 not in ll5d_b.PILOT);
* the pilot lanes: the LANES heredoc of ``fd/receipts-ll5d/pilot-r2/connect-pilot.sh`` (ll5d_b.PILOT's 13 items);
* the references: ``release-finegrid-20261207/RELEASE-MANIFEST.tsv`` rows whose ensemble starts with ``LL5D``;
* the product name: ``ll5d_b.product_name`` = ``ll5d_<truth>_<role>_<item>.npz`` (``ll5d_b.py:85-86``).

Writes (refusing to overwrite):
* ``rerun-tasks.tsv``: one row per re-made product (C-RERUN against its reference), 1,662 expected;
* ``stat-new-tasks.tsv``: A2's new stat ids 51..2,000 at g18 and ar23, 3,900 expected, each with its reference argv
  item (the same tune's stat id 1, tier3-design's A2: "take the same tune's id-1 stat argv, changing only the item").

Every count is asserted; a failed assertion writes nothing.
"""
from __future__ import annotations

import argparse
import csv
import io
import re
import subprocess
import sys
from pathlib import Path

LL5D = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ll5d"
BULK = f"{LL5D}/bulk/package/bulk-lanes.tsv"
PILOT = f"{LL5D}/pilot-r2/connect-pilot.sh"
MANIFEST = "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
A2_TRUTHS = ("g18", "ar23")
A2_IDS = range(51, 2001)
EXPECT = {"rerun": 1662, "toys": 1200, "null": 454, "extras": 8, "bulk": 1649, "pilot": 13, "new": 3900}


def show(repo: Path, commit: str, path: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), "show", f"{commit}:{path}"], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"git show {commit}:{path} rc={r.returncode}: {r.stderr.strip()}")
    return r.stdout


def product_name(truth: str, role: str, item: str) -> str:          # ll5d_b.py:85-86, TAG = "ll5d"
    return f"ll5d_{truth}_{role}_{item}.npz"


def lane_rows(text: str, source: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        f = line.split("\t")
        if source == "bulk":
            node, lane, truth, role, items = f
        else:
            node, (lane, truth, role, items) = "pilot", f
        for item in items.split(","):
            out.append({"truth": truth, "role": role, "item": item, "source": f"{source}:{node}:{lane}"})
    return out


def pilot_lanes(script: str) -> str:
    m = re.search(r"^# lane\ttruth\trole\titems \(LL5D pilot[^\n]*\n(.*?)^LANES$", script, re.M | re.S)
    if not m:
        sys.exit("the pilot LANES table was not found")
    return m.group(1)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True, help="a full sha (main), pasted from git rev-parse")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.commit):
        sys.exit("--commit must be a full 40-hex sha")
    tasks = lane_rows(show(a.repo, a.commit, BULK), "bulk")
    n_bulk = len(tasks)
    tasks += lane_rows(pilot_lanes(show(a.repo, a.commit, PILOT)), "pilot")
    man = [r for r in csv.DictReader(io.StringIO(show(a.repo, a.commit, MANIFEST)), delimiter="\t")
           if r["ensemble"].startswith("LL5D")]
    by_name = {}
    for r in man:
        if r["file_name"] in by_name:
            sys.exit(f"manifest names {r['file_name']} twice")
        by_name[r["file_name"]] = r
    names = [product_name(t["truth"], t["role"], t["item"]) for t in tasks]
    checks = {
        "bulk": n_bulk == EXPECT["bulk"],
        "pilot": len(tasks) - n_bulk == EXPECT["pilot"],
        "rerun": len(tasks) == EXPECT["rerun"] and len(set(names)) == len(names),
        "manifest_rows": len(man) == EXPECT["rerun"],
        "tasks_equal_manifest": set(names) == set(by_name),
        "toys": sum(r["ensemble"] == "LL5D toys" for r in man) == EXPECT["toys"],
        "null": sum(r["ensemble"] == "LL5D null roles" for r in man) == EXPECT["null"],
        "extras": sum(r["ensemble"] == "LL5D extras" for r in man) == EXPECT["extras"],
        "manifest_set_is_truth": all(by_name[n]["set"] == t["truth"] for n, t in zip(names, tasks) if n in by_name),
    }
    stat1 = {t["truth"]: product_name(t["truth"], "stat", "1") for t in tasks
             if t["role"] == "stat" and t["item"] == "1"}
    new = [{"truth": tr, "role": "stat", "item": str(b), "product": product_name(tr, "stat", str(b)),
            "reference_argv_item": "1", "reference_product": stat1.get(tr, "")} for tr in A2_TRUTHS for b in A2_IDS]
    checks["new"] = len(new) == EXPECT["new"] and not ({r["product"] for r in new} & set(by_name))
    checks["stat1_present"] = set(stat1) >= set(A2_TRUTHS)
    print(" ".join(f"{k}={'ok' if v else 'FAIL'}" for k, v in checks.items()))
    if not all(checks.values()):
        return 1
    a.out.mkdir(parents=True, exist_ok=True)
    for name in ("rerun-tasks.tsv", "stat-new-tasks.tsv"):
        if (a.out / name).exists():
            sys.exit(f"refusing to overwrite {a.out / name}")
    head = f"# generated by make_ll5d_tables.py from {a.commit}: {BULK}, {PILOT} (LANES), {MANIFEST}\n"
    cols = ("truth", "role", "item", "product", "source", "ref_ensemble", "ref_sha256", "ref_bytes", "ref_location",
            "ref_pin")
    with open(a.out / "rerun-tasks.tsv", "w") as fh:
        fh.write(head + "\t".join(cols) + "\n")
        for t, n in zip(tasks, names):
            r = by_name[n]
            fh.write("\t".join((t["truth"], t["role"], t["item"], n, t["source"], r["ensemble"], r["sha256"],
                                r["bytes"], r["location"], r["pin"])) + "\n")
    cols = ("truth", "role", "item", "product", "reference_argv_item", "reference_product")
    with open(a.out / "stat-new-tasks.tsv", "w") as fh:
        fh.write(head + "\t".join(cols) + "\n")
        for r in new:
            fh.write("\t".join(r[c] for c in cols) + "\n")
    print(f"wrote {a.out}/rerun-tasks.tsv ({len(tasks)}) and stat-new-tasks.tsv ({len(new)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
