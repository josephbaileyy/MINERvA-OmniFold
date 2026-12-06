#!/usr/bin/env python3
"""Builds readset-job.tsv, the A0-N batch job's read set, from committed sources only (no typed path or digest).
- Every product row and every fine-rho row of readset.tsv, verbatim and in order. readset.tsv itself is NOT changed: it
  is pinned by connect-a0n.sh (part 1), and must hash to that pin, read from connect-a0n.sh's READSET_SHA line.
- The bank row is dropped: the recompute never reads the bank.
- One inputs row: FD-PRR's staged of_inputs_5d.npz, from fd/receipts-prr/dry/cluster/stage.json (files[] role
  of_inputs_5d, its `copy` path and sha256). That sha256 must equal replay.json's input_npz_sha256 (FD-F0's pin).
Run: python3 -I -B make_readset_job.py --repo <worktree> --write     (or --check)
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGE = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-prr/dry/cluster/stage.json"
HEAD = "truth\trole\tread_mode\tpath\tsha256"


def build(repo: Path) -> str:
    m = re.findall(r"^READSET_SHA=([0-9a-f]{64})\b", (HERE / "connect-a0n.sh").read_text(), re.M)
    raw = (HERE / "readset.tsv").read_bytes()
    if len(m) != 1 or hashlib.sha256(raw).hexdigest() != m[0]:
        raise SystemExit("readset.tsv is not connect-a0n.sh's READSET_SHA")
    lines = raw.decode().splitlines()
    if lines[0] != HEAD:
        raise SystemExit("readset.tsv header %r" % lines[0])
    keep = []
    for line in lines[1:]:
        role = line.split("\t")[1]
        if role in ("product", "fine-rho"):
            keep.append(line)
        elif not role.startswith("bank"):
            raise SystemExit("readset.tsv role %r" % role)
    files = [f for f in json.loads((repo / STAGE).read_text())["files"] if f.get("role") == "of_inputs_5d"]
    replay = json.loads((HERE / "replay.json").read_text())
    if len(files) != 1 or files[0]["sha256"] != replay["input_npz_sha256"]:
        raise SystemExit("stage.json has no single of_inputs_5d at replay's input pin")
    path = files[0]["copy"]
    if not path.startswith("/pscratch/") or any(c in ("", ".", "..") for c in path[1:].split("/")):
        raise SystemExit("the staged inputs path %r is not a canonical pscratch path" % path)
    rows = [HEAD, "\t".join(("-", "inputs", "noatime", path, files[0]["sha256"]))] + keep
    return "\n".join(rows) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = build(a.repo.resolve())
    target = HERE / "readset-job.tsv"
    if a.write:
        target.write_text(text)
        print(hashlib.sha256(text.encode()).hexdigest())
        return 0
    ok = target.is_file() and target.read_text() == text
    print("readset-job.tsv " + ("matches a fresh build" if ok else "DIFFERS from a fresh build"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
