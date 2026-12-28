#!/usr/bin/env python3
"""The block ``own_weights`` for run_cov.py, from the two steps' fetched files at home.

    mk_own.py --match report.json --before assembly.npz --step members.tsv FOLDER --step members.tsv FOLDER --out NEW_FOLDER

FOLDER is what unpack.py wrote for that step, with part-<k>.tar. members.tsv is check_runs.py's list, with <its name>.check.json beside it. NEW_FOLDER gets
own.json and, each at its sha256 in the list, <run>/record.added.npz of every run, and <run>/product/<run>.npz and <run>/record.union.npz of the 167. A file that is missing, there twice or at another sha256 stops it. It opens no array and prints counts and sha256 only."""
import argparse
import csv
import hashlib
import json
import sys
import tarfile
from pathlib import Path


def sha(b) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else Path(b).read_bytes()).hexdigest()


def pin(p) -> dict:
    return {"path": str(Path(p).resolve(strict=True)), "sha256": sha(p)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--match", type=Path, required=True)
    ap.add_argument("--before", type=Path, required=True)
    ap.add_argument("--step", nargs=2, type=Path, action="append", required=True, metavar=("MEMBERS", "FOLDER"))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    a.out.mkdir()
    steps, seen = [], set()
    for n, (table, folder) in enumerate(a.step):
        with open(table, newline="") as f:
            rows = {r["run"]: r for r in csv.DictReader(f, delimiter="\t")}
        want = {f"{r}/record.added.npz": x["added_sha256"] for r, x in rows.items()}
        want |= {f"{r}/{name}": x[k] for r, x in rows.items() if x["class"] == "own-weights" for name, k in ((f"product/{r}.npz", "product_sha256"), ("record.union.npz", "side_sha256"))}
        files = len(want)
        root = a.out / f"step-{n}"
        for tar in sorted(folder.glob("part-*.tar")):
            with tarfile.open(tar) as t:
                for m in t:
                    if m.name in seen:
                        raise SystemExit(f"STOP: {m.name} is there twice")
                    if not m.isfile() or m.name not in want:
                        continue
                    raw = t.extractfile(m).read()
                    if sha(raw) != want[m.name]:
                        raise SystemExit(f"STOP: {m.name} isn't at the sha256 of the list")
                    seen.add(m.name)
                    p = root / m.name
                    p.parent.mkdir(parents=True, exist_ok=True)
                    with open(p, "xb") as f:
                        f.write(raw)
                    del want[m.name]
        if want:
            raise SystemExit(f"STOP: {len(want)} files of {table} aren't in the archives, first {next(iter(want))}")
        steps.append({"members": pin(table), "check": pin(f"{table}.check.json"), "root": str(root.resolve())})
        print(f"{table}: {len(rows)} runs, {files} files")
    with open(a.out / "own.json", "x") as f:
        f.write(json.dumps({"match": pin(a.match), "before": pin(a.before), "steps": steps}, indent=1) + "\n")
    print(sha(a.out / "own.json"), a.out / "own.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
