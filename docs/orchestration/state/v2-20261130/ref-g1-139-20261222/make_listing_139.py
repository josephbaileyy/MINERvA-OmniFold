#!/usr/bin/env python3
"""listing-139.json: every OmniFold product REF-G1-139's reader opens, at its place on the reader's machine, with the sha256 that
its class report accepted (declaration section 1, "a new 139 listing"). It opens no product; --check-files also hashes each one.

    python3 -I -B make_listing_139.py --write | --check | --check-files | --unpack-models

The replicas, universes and the central come from the accepted class manifests, at the digests pinned below, which are those of
v2-assembly-20261222/run-139/mk_assembly_inputs.py. The model unfolds and closures come from cmodel139-20261222/files.tsv. Their
bytes are home only as text in that package's committed fetch; --unpack-models writes the five files, each checked against its pin.
"""
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
OUT = HERE / "listing-139.json"
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
C = E + "arrays-a-run-20261211/class-reports-139-20261222/"
HOME = Path("/home/agent/ibu-chi-data")
M = HOME / "copyhome/v2members-20261222T115224Z/unpacked"
MANIFESTS = (  # group, folder, class-manifest.tsv's sha256, members, the production folder's copy
    ("e_replicas", C + "setA139-b1-second", "ce2e5dfaf4dd6c63a946e1ea716ac15fc6c536244e18a84baef96af8f0f59ee1", 50, M / "ensemble-arraysa-setA139-20261222T091021Z"),
    ("e_replicas", C + "setA139-b2", "5caa4648f8a352bca0ec3133f41adfcba2b818636f45d99d74dce2f2188924fb", 640,
     HOME / "copyhome/v2b2-20261222T222434Z/unpacked/ensemble-arraysa-setA139b2-20261222T150600Z"),
    ("e_replicas", C + "setA139-b3", "db45a7a6b0fc446bdf079851065631a0b0bb04a086426c7e9e64fca780789435", 640,
     HOME / "copyhome/v2b3-20261222T222745Z/unpacked/ensemble-arraysa-setA139b3-20261222T165400Z"),
    ("e_replicas", C + "setA139-b4", "bc008fb737b2ed62b1cd01ecca7c3071d1b5583b8d8ea3c40c37e7663368a919", 670, HOME / "copyhome/v2b4-20261223T003138Z/unpacked/ensemble-arraysa-setA139b4-20261222T200502Z"),
    ("e_universes", C + "universes139", "507638a8dd1741a2621c2dd7335bba2e20ad43bf60ea629fbee0f93c13f3d3ec", 175, M / "ensemble-arraysa-universes139-20261221T031354Z"),
    ("e_central", E + "central139-20261222/class-verify-20261222T111355Z", "11f4ce03f5481f5a037216bbb361ab753a78202d5f2b7c93c83b2071674a15c3", 1,
     HOME / "central139-class-20261222T111355Z/root"),
)
FILES = E + "cmodel139-20261222/files.tsv"
FETCH = E + "cmodel139-20261222/receipts/fetch-20261222T044854Z/s.out.txt"
MODELS = HOME / "ref-g1-139/models"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build():
    files = {g: [] for g in ("e_central", "e_replicas", "e_universes", "e_ladder_unfolds", "e_f0b_closures")}
    sources = {}
    for group, folder, want, n, root in MANIFESTS:
        p = REPO / folder / "class-manifest.tsv"
        sources[f"{folder}/class-manifest.tsv"] = got = sha(p)
        report = json.loads((REPO / folder / "class-verify.json.txt").read_text())
        if got != want or report["manifest"]["sha256"] != got or not (report["C-COMPLETE"]["pass"] is report["C-REPEAT"]["pass"] is True):
            sys.exit(f"{folder}: not the accepted manifest")
        head, *rows = (line.split("\t") for line in p.read_text().splitlines()[1:])
        if len(rows) != n:
            sys.exit(f"{folder}: {len(rows)} members, not {n}")
        for row in rows:
            r = dict(zip(head, row))
            if Path(r["product"]).name != r["member"]:
                sys.exit(f"{folder}: {r['member']} names another product")
            files[group].append({"path": str(root / r["product"]), "pin": r["product_sha256"]})
    sources[FILES] = sha(REPO / FILES)
    for line in (REPO / FILES).read_text().splitlines():
        definition, digest, name, _ = line.split("\t")
        if definition != "139" or not name.startswith("L-5D-PV_e_") or name == "L-5D-PV_e_tune_v1.npz":
            continue
        group = "e_f0b_closures" if "closure" in name else "e_ladder_unfolds"
        files[group].append({"path": str(MODELS / name), "pin": digest})
    want = {f"data_b{b}_j{100 + b}.npz" for b in range(1, 2001)}
    got = [Path(f["path"]).name for f in files["e_replicas"]]
    counts = {g: len(v) for g, v in files.items()}
    if set(got) != want or counts != {"e_central": 1, "e_replicas": 2000, "e_universes": 175, "e_ladder_unfolds": 3, "e_f0b_closures": 2}:
        sys.exit(f"not the declared set: {counts}")
    for v in files.values():
        v.sort(key=lambda f: f["path"])
    if len({f["pin"] for v in files.values() for f in v}) != sum(counts.values()):
        sys.exit("two products have one sha256")
    return json.dumps({"schema": "ref-g1-listing/2", "definition": "139", "sources_sha256": sources, "counts": counts, "files": files}, indent=0) + "\n"


def unpack_models(files):
    """Every base64 block of the fetch that decodes to one of the five pinned files; all five, or nothing is written."""
    want = {f["pin"]: Path(f["path"]) for g in ("e_ladder_unfolds", "e_f0b_closures") for f in files[g]}
    found = {}
    for block in re.findall(r"(?:^[A-Za-z0-9+/=]{40,}\n)+(?:^[A-Za-z0-9+/=]+\n)?", (REPO / FETCH).read_text(), re.M):
        try:
            raw = base64.b64decode(block.replace("\n", ""), validate=True)
        except ValueError:
            continue
        found[hashlib.sha256(raw).hexdigest()] = raw
    if not set(want) <= set(found):
        sys.exit(f"{len(set(want) - set(found))} of the five model files are not in the fetch")
    MODELS.mkdir(parents=True)
    for digest, path in want.items():
        path.write_bytes(found[digest])


def main(argv):
    if argv not in (["--write"], ["--check"], ["--check-files"], ["--unpack-models"]):
        sys.exit(__doc__)
    text = build()
    if argv == ["--write"]:
        OUT.write_text(text)
    elif OUT.read_text() != text:
        sys.exit("listing-139.json is not what the sources give")
    if argv == ["--unpack-models"]:
        unpack_models(json.loads(text)["files"])
    if argv == ["--check-files"]:
        bad = [f["path"] for v in json.loads(text)["files"].values() for f in v if sha(f["path"]) != f["pin"]]
        if bad:
            sys.exit(f"{len(bad)} products differ from their pin, first {bad[0]}")
    print(hashlib.sha256(text.encode()).hexdigest(), len(text))


if __name__ == "__main__":
    main(sys.argv[1:])
