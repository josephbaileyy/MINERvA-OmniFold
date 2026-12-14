#!/usr/bin/env python3
"""Build ENSEMBLE's DEF=139 input manifest (declaration §0.1, D:66-67; C-INPUT, D:145) from committed receipts.

The output, ``inputs-139.json``, is an ``ensemble-inputs/1`` document (``ensemble_common.input_manifest``): each entry
is ``{name, sha256, receipt}``, where ``name`` is the path suffix C-INPUT matches (``ensemble_common.match_input``)
and ``receipt`` is a tracked EAVAIL139 binding receipt whose bytes hold the sha256 (``check_receipts``).

Coverage: the reads of the four classes whose 139 inputs exist (central, stat, seeds, universes; D:169-170).
- ``eav139-b1-run2/out/of_inputs_5d_v2.npz`` (A1) and ``eav139-u1a/lane4/out/bkg/bkg_dump.npz`` (the designated
  U-A lane-4 dump d1ea28f5, D:163) for every class; and the U-A lane-6 and lane-7 dumps, for the 7 U-A universes'
  139 C-ANCHOR reproductions (the director's D1, 2026-12-11). Names are path suffixes as the inputs sit on pscratch (the refree
  leg's names); a staged copy keeps these relative paths under its own root.
- For universes, every file the 175 universes read at 135 (the arrays-a table's ``read_pins`` and
  ``reads_receipted``), mapped to its 139 equivalent: ``bank/<f>`` -> ``bank_v2/<f>``, ``bank_detector/<f>`` ->
  ``bank_detector_v2/<f>``, the flux-universe ROOT unchanged. ``bank_v2/cv.npz`` is binding 1's patched CV
  (a91ada46). Every other bank file must have been VERIFIED by a binding U-A or U-C step (``kind == verify`` and
  ``sha256 == expect``) at exactly ONE sha256. That sha is its 139 pin, and the step's ``steps.json`` is its receipt.
  A bank file with no such step, or with two shas, refuses the build.

Every receipt is checked here: the file is tracked at REV and its bytes contain the pin. The build is deterministic
from REV.

    make_inputs_139.py --rev REV --write    # writes inputs-139.json beside this file
    make_inputs_139.py --rev REV --check    # exit 1 if the committed file differs from the build
"""
import argparse
import collections
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "inputs-139.json"
E139 = "docs/orchestration/state/v2-20261130/eavail139/"
U1 = E139 + "binding-u1/receipts/"
ARRAYS_A = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/"
            "tables/arrays-a-universes.json")
STAGE = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/"
V2 = "/pscratch/sd/j/josephrb/eav139-b1-run2/out/"
FETCHES = ("fetch-ua-20261206", "fetch-uc-20261209")
# (name, sha256, receipt): the inputs every 139 class reads, each with its binding receipt
FIXED = (
    ("eav139-b1-run2/out/of_inputs_5d_v2.npz", "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f",
     E139 + "binding1/receipts/fetch-run2-20261203/manifest.txt"),
    ("eav139-u1a/lane4/out/bkg/bkg_dump.npz", "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a",
     U1 + "fetch-ua-20261206/npz.manifest.txt"),
    ("bank_v2/cv.npz", "a91ada468314a2183bdd77d17cbcee6ef6357c58dee7c7377838f38d758ea8cd",
     E139 + "binding1/receipts/fetch-run2-20261203/fetch-run2-20261203/out/bank_v2/cv.npz.eavail139.json.txt"),
    ("eav139-u1a/lane6/stage/flux_integral_universes_MEFHC.root", "5eecae84509ba8ededbe8fdee63508d8e36cd057cc0547a940383f80248580eb",
     U1 + "fetch-ua-20261206/out/lane6/stage/flux_integral_universes_MEFHC.root.eavail139.json"),
)
# The U-A lanes whose own dump the 7 U-A universes' 139 C-ANCHOR reproductions read (the director's D1, 2026-12-11:
# lane 6 made S1_CV, Flux_0, Flux_99, 2p2h_0; lane 7 made MaCCQE_1, FrAbs_pi_0, MinosEfficiency_0, GEANT_Neutron_1).
# Each sha256 is PARSED from the U-A fetch manifest's line for that path, never typed.
ANCHOR_LANES = (6, 7)
UA_MANIFEST = U1 + "fetch-ua-20261206/npz.manifest.txt"
# the 135 reads that FIXED replaces: the stage's npz, dump, CV and flux
REPLACED = {"inputs/of_inputs_5d.npz", "inputs/bkg_dump.npz", "bank/cv.npz",
            "inputs-flux/flux_integral_universes_MEFHC.root"}


class Refused(Exception):
    pass


TOP = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                          check=True).stdout.strip())     # ls-tree paths are relative to -C: run at the top


def git(rev, *args, text=True):
    r = subprocess.run(["git", "-C", str(TOP), *args], capture_output=True, text=text)
    if r.returncode != 0:
        raise Refused(f"git {' '.join(args)}: rc {r.returncode}: {r.stderr}")
    return r.stdout


def show(rev, path, text=True):
    return git(rev, "show", f"{rev}:{path}", text=text)


def universes_135(rev):
    """{135 stage path: sha256}: every file the arrays-a universes read, each at ONE sha."""
    doc = json.loads(show(rev, ARRAYS_A))
    seen = collections.defaultdict(set)
    if len(doc["members"]) != 175:
        raise Refused(f"arrays-a universes has {len(doc['members'])} members, not 175")
    for m in doc["members"]:
        for p, s in m["read_pins"].items():
            seen[p].add(s)
        for p, v in m["reads_receipted"].items():
            seen[p].add(v["sha256"])
    multi = sorted(p for p, v in seen.items() if len(v) != 1)
    if multi:
        raise Refused(f"135 reads with more than one sha: {multi[:3]}")
    out = {p: next(iter(v)) for p, v in seen.items()}
    if any(not p.startswith(STAGE) for p in out):
        raise Refused("a 135 universes read is outside the stage root")
    return out


def anchor_dumps(rev):
    """[(name, sha256, receipt)] for each ANCHOR_LANES dump, from ONE line ``<sha256>  <bytes>  ./out/laneN/out/bkg/
    bkg_dump.npz`` of the U-A fetch manifest."""
    lines = show(rev, UA_MANIFEST).splitlines()
    out = []
    for lane in ANCHOR_LANES:
        tail = f"./out/lane{lane}/out/bkg/bkg_dump.npz"
        hits = [ln.split() for ln in lines if ln.split()[-1:] == [tail]]
        if len(hits) != 1 or len(hits[0]) != 3 or len(hits[0][0]) != 64:
            raise Refused(f"{UA_MANIFEST}: {len(hits)} well-formed lines for {tail}, not one")
        out.append((f"eav139-u1a/lane{lane}/out/bkg/bkg_dump.npz", hits[0][0], UA_MANIFEST))
    return out


def verified_139(rev):
    """{139 path: {sha256: [steps.json receipts]}} from every U-A and U-C verify step that matched its expect."""
    ver = collections.defaultdict(lambda: collections.defaultdict(list))
    for fetch in FETCHES:
        for f in git(rev, "ls-tree", "-r", "--name-only", rev, U1 + fetch).split():
            if f.endswith("/steps.json"):
                for s in json.loads(show(rev, f)):
                    if s.get("kind") == "verify" and s.get("sha256") == s.get("expect"):
                        ver[s["path"]][s["sha256"]].append(f)
    return ver


def build(rev):
    need, ver = universes_135(rev), verified_139(rev)
    entries = [{"name": n, "sha256": s, "receipt": r} for n, s, r in (*FIXED, *anchor_dumps(rev))]
    covered = set()
    for p in sorted(need):
        rel = p[len(STAGE):]
        if rel in REPLACED:
            covered.add(rel)
            continue
        top, base = rel.split("/", 1)
        if top not in ("bank", "bank_detector") or "/" in base:
            raise Refused(f"unmapped 135 read {p}")
        q = V2 + top + "_v2/" + base
        shas = ver.get(q, {})
        if len(shas) != 1:
            raise Refused(f"{q}: {len(shas)} verified sha256s in U-A/U-C, not one")
        (sha, receipts), = shas.items()
        entries.append({"name": f"{top}_v2/{base}", "sha256": sha, "receipt": sorted(receipts)[0]})
    if covered != REPLACED:
        raise Refused(f"the 135 universes did not read {sorted(REPLACED - covered)}")
    names = [e["name"] for e in entries]
    if len(names) != len(set(names)):
        raise Refused("a name repeats")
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
