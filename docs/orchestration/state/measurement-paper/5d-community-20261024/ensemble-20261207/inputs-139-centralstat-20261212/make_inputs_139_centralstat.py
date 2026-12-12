#!/usr/bin/env python3
"""Build the DEF=139 central + stat ADDENDUM input manifest (the director's ruling 2026-12-12, option A) from committed
receipts.

Option A runs the 51 central/set-A members as 139 C-BIND reproductions of their U-A products, each on its own U-A
lane's background dump AT THE PATH U-A RECORDED (D:162-164): C-INPUT matches by path suffix
(``ensemble_common.match_input``), so a byte-identical copy at another lane's path does not serve. ``../inputs-139-
20261211/inputs-139.json`` names the dumps of lanes 4, 6 and 7 only. The other five lanes' dumps go HERE, in a NEW
``ensemble-inputs/1`` document: lanes 0 and 1 (new bytes, 6c7bebc5 and 61f1da35) and lanes 2, 3 and 5 (the bytes of
lane 4's d1ea28f5 and of lane 6's 18f3088b, at their own paths). ``inputs-139.json`` stays byte-identical, because the
queued universes139 launch binds it (#2097).

Each entry is ``{name, sha256, receipt}``. ``name`` is the path suffix C-INPUT matches (``ensemble_common.match_input``),
spelled as the dump sits on pscratch, like inputs-139.json's dumps. ``sha256`` is PARSED from exactly ONE line of the U-A
fetch manifest (``<sha256>  <bytes>  ./out/laneN/out/bkg/bkg_dump.npz``), never typed, and that manifest is the
receipt. The build refuses if a line is missing, repeated or malformed, if a NAME is already in inputs-139.json at REV
(the two documents must be disjoint by name, so a consumer reading both matches each dump path exactly once; a sha may
repeat, since lanes 2, 3 and 5 hold copies of pinned bytes), or if a receipt is untracked at REV or lacks the pin.

    make_inputs_139_centralstat.py --rev REV --write    # writes inputs-139-centralstat.json beside this file
    make_inputs_139_centralstat.py --rev REV --check    # exit 1 if the committed file differs from the build
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "inputs-139-centralstat.json"
U1 = "docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/"
UA_MANIFEST = U1 + "fetch-ua-20261206/npz.manifest.txt"
BASE = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211/"
        "inputs-139.json")
LANES = (0, 1, 2, 3, 5)  # the U-A lanes whose own dump path inputs-139.json lacks (option A; 4, 6, 7 are there)


class Refused(Exception):
    pass


TOP = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                          check=True).stdout.strip())


def show(rev, path, text=True):
    r = subprocess.run(["git", "-C", str(TOP), "show", f"{rev}:{path}"], capture_output=True, text=text)
    if r.returncode != 0:
        raise Refused(f"git show {rev}:{path}: rc {r.returncode}: {r.stderr}")
    return r.stdout


def lane_dumps(rev):
    """[(name, sha256, bytes)] for each LANES dump, from ONE well-formed U-A fetch manifest line."""
    lines = show(rev, UA_MANIFEST).splitlines()
    out = []
    for lane in LANES:
        tail = f"./out/lane{lane}/out/bkg/bkg_dump.npz"
        hits = [ln.split() for ln in lines if ln.split()[-1:] == [tail]]
        if (len(hits) != 1 or len(hits[0]) != 3 or len(hits[0][0]) != 64
                or any(c not in "0123456789abcdef" for c in hits[0][0]) or not hits[0][1].isdigit()):
            raise Refused(f"{UA_MANIFEST}: {len(hits)} well-formed lines for {tail}, not one")
        out.append((f"eav139-u1a/lane{lane}/out/bkg/bkg_dump.npz", hits[0][0], int(hits[0][1])))
    return out


def build(rev):
    base = json.loads(show(rev, BASE))["inputs"]
    base_names = {e["name"] for e in base}
    entries = []
    for name, sha, _ in lane_dumps(rev):
        if name in base_names:
            raise Refused(f"{name} is already in inputs-139.json at {rev}")
        entries.append({"name": name, "sha256": sha, "receipt": UA_MANIFEST})
    for e in entries:                                   # every receipt is tracked at rev and holds the pin
        if e["sha256"].encode() not in show(rev, e["receipt"], text=False):
            raise Refused(f"{e['receipt']} does not record {e['name']}'s sha256")
    doc = {"schema": "ensemble-inputs/1", "definition": "139",
           "inputs": sorted(entries, key=lambda e: e["name"])}
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rev", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        raw = build(a.rev)
    except Refused as exc:
        print(f"REFUSED: {exc}")
        return 2
    n = len(json.loads(raw)["inputs"])
    if a.write:
        OUT.write_bytes(raw)
        print(f"wrote {OUT.name}: {n} inputs")
        return 0
    ok = OUT.is_file() and OUT.read_bytes() == raw
    print(f"{'PASS' if ok else 'FAIL'}: {OUT.name} {'equals' if ok else 'differs from'} the build at {a.rev} "
          f"({n} inputs)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
