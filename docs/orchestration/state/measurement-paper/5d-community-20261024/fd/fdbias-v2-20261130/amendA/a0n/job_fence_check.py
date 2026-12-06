#!/usr/bin/env python3
"""The A0-N job's local pre-contact fence: readset-job.tsv against cov2d's 36 protected paths (equal, under, over, or
protected-is-ancestor) and every tracked atime-named file under docs/orchestration, through make_readset.fence (the
same rule part 1's read set passed). Prints one JSON line; exit 0 only with 0 hits and every strict-A agreement
matching the readset's read_mode.
Run: python3 -I -B job_fence_check.py --repo <worktree> [--readset <tsv>]   (default: readset-job.tsv)
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_readset as M  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--readset", type=Path, default=HERE / "readset-job.tsv")
    a = ap.parse_args(argv)
    lines = a.readset.read_text().splitlines()
    head = lines[0].split("\t")
    rows = [dict(zip(head, ln.split("\t"))) for ln in lines[1:] if ln]
    declared = {r["path"]: r["read_mode"] for r in rows}
    try:
        res = M.fence(a.repo.resolve(), [dict(r) for r in rows])
    except M.Refusal as e:
        print(json.dumps({"rows": len(rows), "refused": str(e)}, sort_keys=True))
        return 3
    strict = {x["path"] for x in res["atime_agreed"]}
    bad = [p for p, m in declared.items() if (m == "strict-A") != (p in strict)]
    res.update(rows=len(rows), read_mode_mismatch=bad)
    print(json.dumps(res, sort_keys=True))
    return 0 if res["hits"] == 0 and not bad else 3


if __name__ == "__main__":
    sys.exit(main())
