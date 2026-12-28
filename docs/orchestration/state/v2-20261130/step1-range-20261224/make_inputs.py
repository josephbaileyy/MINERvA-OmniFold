#!/usr/bin/env python3
"""The input list of read_repeats.py, from committed records on main only: paths and sha256 sums, no result file is opened or hashed here.

    python -I make_inputs.py --folder FOLDER --out inputs-repeats.json      FOLDER holds out/num/ and out/control/ of small139 (from note-exec)"""
import argparse, hashlib, json, os, re, subprocess
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
BASE = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
HOME = "/home/agent/ibu-chi-data/copyhome/"
FETCH = (BASE + "small139-20261222/receipts/fetch-20261223T064432Z/s.out.txt", None)
CENTRAL = (BASE + "central139-20261222/class-verify-20261222T111355Z/class-manifest.tsv", "11f4ce03f5481f5a037216bbb361ab753a78202d5f2b7c93c83b2071674a15c3",
           "/home/agent/ibu-chi-data/central139-class-20261222T111355Z/root/")
CENTRAL_SHA = "91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365"
LISTS = {"setA139-b1-second": (50, "ce2e5dfaf4dd6c63a946e1ea716ac15fc6c536244e18a84baef96af8f0f59ee1", "v2members-20261222T115224Z/unpacked/ensemble-arraysa-setA139-20261222T091021Z"),
         "setA139-b2": (640, "5caa4648f8a352bca0ec3133f41adfcba2b818636f45d99d74dce2f2188924fb", "v2b2-20261222T222434Z/unpacked/ensemble-arraysa-setA139b2-20261222T150600Z"),
         "setA139-b3": (640, "db45a7a6b0fc446bdf079851065631a0b0bb04a086426c7e9e64fca780789435", "v2b3-20261222T222745Z/unpacked/ensemble-arraysa-setA139b3-20261222T165400Z"),
         "setA139-b4": (670, "bc008fb737b2ed62b1cd01ecca7c3071d1b5583b8d8ea3c40c37e7663368a919", "v2b4-20261223T003138Z/unpacked/ensemble-arraysa-setA139b4-20261222T200502Z")}


def need(ok, why):
    if not ok:
        raise SystemExit("STOP " + why)


def record(path, sha):
    b = subprocess.run(["git", "-C", REPO, "show", "origin/main:" + path], capture_output=True, check=True).stdout
    need(sha is None or hashlib.sha256(b).hexdigest() == sha, f"{path}: another sha256")
    return b.decode()


def manifest(path, sha, root):
    lines = [q.split("\t") for q in record(path, sha).splitlines()[1:]]
    k = lines[0]
    return [{"path": os.path.join(root, d["product"]), "sha256": d["product_sha256"]} for d in (dict(zip(k, q)) for q in lines[1:])]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--folder", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), a.out); need(not os.path.exists(out), "the output exists")
    text = record(*FETCH)
    need("CONTROL equal to v2's central in every cell" in text, "the job's control")
    got = dict((n, s) for s, n in re.findall(r"^([0-9a-f]{64})  (out/\S+)$", text, re.M))
    pin = lambda n: {"path": os.path.join(a.folder, n), "sha256": got[n]}
    central = manifest(CENTRAL[0], CENTRAL[1], CENTRAL[2]); need(len(central) == 1 and central[0]["sha256"] == CENTRAL_SHA, "the central")
    replicas = []
    for k, (n, s, root) in LISTS.items():
        q = manifest(BASE + f"arrays-a-run-20261211/class-reports-139-20261222/{k}/class-manifest.tsv", s, HOME + root)
        need(len(q) == n, f"{k}: {len(q)} replicas"); replicas += q
    doc = {"repeats": {str(i): pin(f"out/num/data_b-_j{i}.npz") for i in range(1, 21)}, "control": pin("out/control/data_b-_j-.npz"), "central": central[0], "replicas": replicas}
    paths = [q["path"] for q in [*doc["repeats"].values(), doc["control"], doc["central"], *replicas]]
    need(len(set(paths)) == 2022 and len({q["sha256"] for q in replicas}) == 2000, "a path or a replica appears twice")
    missing = [p for p in paths if not os.path.isfile(p)]
    need(not missing, f"{len(missing)} files aren't there, the first: {missing[:1]}")
    with open(out, "w") as f:
        json.dump(doc, f, indent=0)
    print("20 repeats, control, central,", len(replicas), "replicas |", a.out, hashlib.sha256(open(out, "rb").read()).hexdigest())


if __name__ == "__main__":
    main()
