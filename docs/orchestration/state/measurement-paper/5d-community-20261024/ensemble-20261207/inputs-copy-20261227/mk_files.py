#!/usr/bin/env python3
"""Write files.tsv, or check it: the 62 input files of version 2's unfoldings that have no recorded second place, in the order they are copied.

    python3 -B mk_files.py --repo <a clone with main> [--check]

Each path and sha256 comes from an accepted list or job table of the repository at one commit, named in the row's record. The sizes come from the
copy tool's list, from the logs of the jobs that read the files, or from a fetch's listing. It stops if a file has no size or no sum, if two logs
disagree, or if a log and an accepted list disagree."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = "7f28348becb927811c1c7bc491997f1f6d0afd59"
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
A = E + "arrays-a-run-20261211/"
P = "/pscratch/sd/j/josephrb/"
B1 = "eav139-b1-run2/out/"
LOGS = [A + x for x in ("fetch-20261218T152426Z/s.out", "fetch-20261218T164429Z/s.out", "fetch-20261219T130251Z/s.out",
                        "fetch-20261221T172333Z/s.out.txt", "fetch-20261222T065228Z/s.out.txt",
                        "periods139r-fetch-20261222T224350Z/s.out.txt")]
RATIO_SIZES = "docs/orchestration/state/v2-20261130/eavail139/binding-2k/receipts/fetch-20261218T071243Z/out-listing.txt"
SPECS, REBIND = E + "copy-20261209/copy-specs.json", E + "inputs-139-rebind-20261216/inputs-139-rebind.json"
CRESP, SPREAD = E + "arrays-a-20261210/tables/arrays-a-cresp139.json", E + "model-spread-139-20261218/ms139-inputs.json"
ORDER = ["common background", "detector response", "shifted inputs", "run periods", "universes", "model spread"]
COUNTS = [1, 22, 20, 6, 9, 4]


def table(repo):
    def show(path):
        return subprocess.run(["git", "-C", repo, "show", f"{C}:{path}"], capture_output=True, text=True, check=True).stdout

    want, size = {}, {}                                    # path: (group, sha256, record); path: bytes

    def add(path, group, sha, record):
        if path in want:
            raise SystemExit(f"{path} comes from two lists")
        want[path] = (group, sha, record)
    for k, v in json.loads(show(SPECS))["classes"]["inputs139"]["context"].items():
        add(B1 + k, "universes", v["sha256"], SPECS)
        size[B1 + k] = v["size"]
    for r in json.loads(show(REBIND))["inputs"]:
        period = re.search(r"/(b5_P[ABC]_v2|lat_P[ABC]_bkg)\.npz$", r["name"])
        add(r["name"], "run periods" if period else "shifted inputs", r["sha256"], REBIND)
    for r in json.loads(show(SPREAD))["inputs"]:
        if "/ratios/" in r["name"] or r["name"].endswith("/bkg_dump.npz"):
            add(r["name"], "model spread" if "/ratios/" in r["name"] else "common background", r["sha256"], SPREAD)
    for m in json.loads(show(CRESP))["members"]:             # each unfolding's own command line names its two inputs and their sums
        a = m["producer_argv"]
        for what in ("npz", "bkg"):
            add(a[a.index("--" + what) + 1].removeprefix(P), "detector response", a[a.index(f"--expect-{what}-sha256") + 1], CRESP)
    for n, name in re.findall(r"\|(\d+)\|(prep/ratios/L-5D-PV/\w+\.json)", show(RATIO_SIZES)):
        for path in want:
            if path.endswith("/out/" + name):
                size[path] = int(n)
    logged = {}
    for log in LOGS:
        for path, sha, n in re.findall(r'"' + re.escape(P) + r'([^"]+)": \{\s*"mtime_ns": \d+,\s*"sha256": "([0-9a-f]{64})",\s*"size": (\d+)', show(log)):
            if path in want and logged.setdefault(path, (sha, int(n))) != (sha, int(n)):
                raise SystemExit(f"two logs disagree on {path}")
    rows = []
    for path, (group, sha, record) in sorted(want.items(), key=lambda t: (ORDER.index(t[1][0]), t[0])):
        lsha, n = logged.get(path, (None, None))
        if lsha not in (None, sha) or (path in size and n not in (None, size[path])) or not (n or path in size):
            raise SystemExit(f"{path}: no size, or the log and the list disagree")
        rows.append([str(len(rows) + 1), group, path, str(size.get(path) or n), sha, record])
    got = [sum(r[1] == g for r in rows) for g in ORDER]
    if got != COUNTS:
        raise SystemExit(f"files per group {got}, not {COUNTS}")
    return "".join("\t".join(r) + "\n" for r in [["order", "group", "path", "bytes", "sha256", "record"], *rows]).encode()


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_files.py --repo <clone> [--check]")
    p, body = HERE / "files.tsv", table(argv[1])
    if argv[2:]:
        same = p.read_bytes() == body
        print("OK" if same else "DIFFERS", hashlib.sha256(body).hexdigest())
        return int(not same)
    p.write_bytes(body)
    print("wrote files.tsv", hashlib.sha256(body).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
