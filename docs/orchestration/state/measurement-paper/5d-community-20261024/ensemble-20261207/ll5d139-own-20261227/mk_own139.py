#!/usr/bin/env python3
"""Write own139.json, the list of the corrected weights for own139.py, or check it:  python3 -I -B mk_own139.py [--check]

Everything comes from committed files, each at the sha256 below:
  ens-build's records of its 180 runs with the missed events' own weights: which file of truth weights each run read (own_wt_sha256), and its inputs
  LL5D-139's own pins (weights139.json): the sha256 of each original file, which must be the one that ens-build's runs started from
  the match's record: the map of the missed events
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
RUNS = ENS / "missed-weights-20261226/runs"
PINS = {
    RUNS / "runs.tsv": "de1d7b3f86ff2afba4bf39ceaa70aab81a60e2fdc056e4402d04558372c86df1",
    RUNS / "check-20261227/all-members.tsv": "add22a0a3c32be866d0e44901162df8ae4ff43cda95af2cce0d319b2b70f3bea",
    RUNS / "check-20261227/trial-members.tsv": "7be5525b2cae844ed288de97cb39b15b68b9161288d714ff5259326eba01fa5c",
    ENS / "ll5d139-launch-20261223/inputs/weights139.json": "bf6942bf4b95f6086c6d3f4fe58da83734631dc1463f2bbf7cd400165f87f575",
    ENS / "missed-weights-20261226/match/receipts/fetch-20261227T031116Z/s.out.txt": "8e6d335934ae07bc747d443b4c404e23072972279db170f17c45224cbd4f1c06",
}
MAP = {"path": "/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/missmap-20261227T011354Z/miss_map.npz",
       "sha256": "c780ae74510818d07ace197a37f365a356116ef9997e9f7c16976979608400e2"}
KINDS = {"own": 159, "same": 8, "detector": 8}


def table(text):
    head, *rows = text.splitlines()
    return [dict(zip(head.split("\t"), r.split("\t"), strict=True)) for r in rows]


def build():
    raw = {}
    for p, want in PINS.items():
        raw[p] = p.read_bytes()
        if hashlib.sha256(raw[p]).hexdigest() != want:
            raise SystemExit(f"{p.name} is not at its sha256")
    runs, all_, trial, pins, match = raw.values()
    if f"{MAP['sha256']}  {MAP['path']}".encode() not in match:
        raise SystemExit("the match's record doesn't name this map")
    pins, original = json.loads(pins)["files"], {}
    for r in table(runs.decode()):
        for name, path, sha in json.loads(r["own"]):
            if name.endswith("_wt.npy") and r["class"] in ("own-weights", "detector"):
                if pins[path]["sha256"] != sha:
                    raise SystemExit(f"{path}: ens-build's runs and LL5D-139 have different files")
                original[r["run"]] = sha
    out = {}
    for r in [*table(trial.decode()), *table(all_.decode())]:
        run = r["run"]
        if run not in original:                                    # the four starting shapes, and Flux 0 with its old weights
            continue
        tag, wt, own = run.removeprefix("S1_"), original[run], r["own_wt_sha256"]
        if tag in out:
            raise SystemExit(f"{tag} is there twice")
        kind = "detector" if r["class"] == "detector" else "same" if own == wt else "own"
        out[tag] = {"kind": kind, "wt_sha256": wt, "own_wt_sha256": None if kind == "detector" else own}
    count = {k: sum(x["kind"] == k for x in out.values()) for k in KINDS}
    if count != KINDS or set(out) != {r.removeprefix("S1_") for r in original}:
        raise SystemExit(f"{count} variations, not {KINDS}")
    doc = {"schema": "ll5d139-own/1", "map": MAP, "sources": {str(p.relative_to(ENS)): s for p, s in PINS.items()}, "universes": out}
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def main(argv):
    if argv not in ([], ["--check"]):
        raise SystemExit("usage: mk_own139.py [--check]")
    p, body = HERE / "own139.json", build()
    same = p.is_file() and p.read_bytes() == body
    if not argv:
        p.write_bytes(body)
    print("wrote" if not argv else "OK" if same else "DIFFERS", p.name, hashlib.sha256(body).hexdigest())
    return int(bool(argv) and not same)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
