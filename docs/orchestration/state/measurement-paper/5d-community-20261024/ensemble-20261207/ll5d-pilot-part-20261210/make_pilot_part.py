"""The LL5D pilot part's generator (ens-build, 2026-12-10; DESIGN.md is the spec and its rulings).

Every file this package derives is written here, from committed sources, by exact substitutions whose counts are
asserted (pilot-c's ``make_pilot_c.py`` precedent). The substitution lists ARE the allowlist of change classes: the
test re-derives each file and refuses any other byte. Nothing below types a digest or a member name that a committed
file already states; each one is parsed from its source and the source is named.

STEP 1 (this revision). Two outputs are REGENERATED, never committed, exactly as the LL5D launch package treats its
class table (its README, "The class table is regenerated, not committed"): they name member products by file name,
which the receipt-artifact gate reads as bare citations of missing files, and the toy's ``--items`` token, which
test_ll5d Seeds refuses in a tracked file. Only their sha256 is committed (``tables/SHA256SUMS``); the login
regenerates them with ``--out`` and refuses other bytes. The generator is deterministic.


* ``tables/central/argv.json``: the data central's producer argv. It is pilot-20261208's m1-float32 argv.json with
  ONE substitution, ``--pairs=1:101`` -> ``--pairs=-:-``. That is ``s2-num-tasks.tsv:2``'s task ``n1_data_ctrl``
  pair ``-:-`` (``data_b-_j-``), moved onto the staged inputs exactly as m1 was moved from line 6. The re-derivation
  from the TSV line is the test's.
* ``tables/endpoints.json``: §8 run 3's ten endpoint side files. Each path and sha256 is parsed from the committed
  final fetch (``lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out``) with its line number. The job reads
  them IN PLACE and refuses on a mismatch (the director, ruling 1).
* ``tables/pilot-part-members.json``: the four attempts, all in wave 1. The first three are rows of the LL5D class
  table (``make_launch_tables.build`` at the login's pinned COMMIT and PRODUCER, checked against
  ``ll5d-launch-20261209/tables/SHA256SUMS``). Their commands come from ``run_ll5d_launch.step_cmd``, the production
  builder. pilot-c's table step and fence are carried unchanged.
  - member 8: the toy row named at ENSEMBLE-DECLARATION.md §6, row 8;
  - member 9: ``ll5d_ar23_central_T`` (§6 row 9);
  - the clipmean extra ``ll5d_ar23_clipmean_all`` (LR, 2026-12-10), unnamed in the launch gate;
  - the data central, from pilot-c's m1-float32 row (stage --input-root pairs included) with the central's argv and
    its tape reference (``RELEASE-MANIFEST.tsv:52``), unnamed in the launch gate.

``--check`` writes nothing and exits 1 if the committed argv.json or SHA256SUMS would change. ``--out DIR`` writes
the two regenerated tables into DIR (refusing existing files) after checking them against SHA256SUMS.

    python3 -I -B make_pilot_part.py [--check | --write | --out DIR]
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
PILOT, PILOT_C, LAUNCH = ENS / "pilot-20261208", ENS / "pilot-c-20261209", ENS / "ll5d-launch-20261209"
LATREDUMP = ENS / "lateral-redump-20261209"
DECLARATION = ENS / "ENSEMBLE-DECLARATION.md"
RELEASE = HERE.parents[1] / "release-finegrid-20261207/RELEASE-MANIFEST.tsv"
S2_TASKS = REPO / "docs/orchestration/state/s5p/s2-num-tasks.tsv"
FETCH = LATREDUMP / "run3-fetch-20261210T204139Z/s.out"
PW_LAT = "/pscratch/sd/j/josephrb/ensemble-latredump-20261210b"
EXTRA = "ll5d_ar23_clipmean_all"            # LR, 2026-12-10 (DESIGN.md): "all" bounds "minus2" within the tune
CENTRAL = "data_b-_j-"
N_ENDPOINTS = 10


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def sha(b):
    return hashlib.sha256(b).hexdigest()


def subst(src, pairs, name):
    for old, new, count in pairs:
        n = src.count(old)
        if n != count:
            raise SystemExit(f"REFUSED: {name}: {old!r} occurs {n} times, not {count}")
        src = src.replace(old, new)
    return src


def dump(doc):
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def login_pins():
    """COMMIT and PRODUCER as the LL5D launch login pins them (ll5d_login.sh), never typed here."""
    text = (LAUNCH / "ll5d_login.sh").read_text()
    out = {}
    for key in ("COMMIT", "PRODUCER"):
        found = re.findall(rf"^{key}=([0-9a-f]{{40}})\s", text, re.M)
        if len(found) != 1:
            raise SystemExit(f"REFUSED: ll5d_login.sh pins {key} {len(found)} times, not once")
        out[key] = found[0]
    return out


def class_table():
    """The LL5D class table, built in process by the launch package's own generator and checked against its
    committed SHA256SUMS (the bytes ``make_launch_tables.main`` writes)."""
    mlt = load("make_launch_tables", LAUNCH / "make_launch_tables.py")
    pins = login_pins()
    table, _manifest = mlt.build(REPO, pins["COMMIT"], pins["PRODUCER"])
    raw = (json.dumps(table, indent=1, sort_keys=True) + "\n").encode()
    sums = dict(reversed(line.split()) for line in (LAUNCH / "tables/SHA256SUMS").read_text().splitlines() if line)
    if sums.get("ll5d-launch.json") != sha(raw):
        raise SystemExit(f"REFUSED: the regenerated class table is {sha(raw)}, not SHA256SUMS' "
                         f"{sums.get('ll5d-launch.json')}")
    return table, sha(raw), pins


def declared_member(n):
    """The member name of ENSEMBLE §6's row n, parsed from the declaration's roster table."""
    rows = re.findall(rf"^\| {n} \| `ll5d_b` \| `(ll5d_[A-Za-z0-9_]+)` \|", DECLARATION.read_text(), re.M)
    if len(rows) != 1:
        raise SystemExit(f"REFUSED: ENSEMBLE §6 has {len(rows)} ll5d_b rows numbered {n}, not 1")
    return rows[0]


def central_argv():
    src = (PILOT / "tables/attempts/m1-float32/argv.json").read_text()
    return subst(src, [('"--pairs=1:101"', '"--pairs=-:-"', 1)], "m1-float32/argv.json").encode()


def central_reference():
    """RELEASE-MANIFEST.tsv's central row (line 52): its sha256, bytes and tape location."""
    lines = RELEASE.read_text().splitlines()
    head = lines[0].split("\t")
    row = dict(zip(head, lines[51].split("\t")))
    if row.get("file_name") != f"{CENTRAL}.npz" or row.get("set") != "central":
        raise SystemExit(f"REFUSED: RELEASE-MANIFEST.tsv:52 is not the central {CENTRAL}.npz row")
    tar, sep, member = row["location"].removeprefix("hpss:").partition("#")
    if not sep or not tar.endswith(".tar"):
        raise SystemExit(f"REFUSED: RELEASE-MANIFEST.tsv:52's location {row['location']!r} is not tar#member")
    return {"bytes": int(row["bytes"]), "hpss_tar": tar, "member": member, "sha256": row["sha256"]}


def endpoints():
    """§8 run 3's ten main side files, each with its sha256 and line in the committed final fetch."""
    pat = re.compile(rf"^([0-9a-f]{{64}})  ({re.escape(PW_LAT)}/main/([A-Za-z_]+_[01])/product/ensemble-union/"
                     r"lat_\3_b-_j-\.union\.npz)$")
    rows = []
    for i, line in enumerate(FETCH.read_text().splitlines(), 1):
        m = pat.match(line)
        if m:
            rows.append({"endpoint": m.group(3), "path": m.group(2), "sha256": m.group(1), "line": i})
    if len(rows) != N_ENDPOINTS or len({r["endpoint"] for r in rows}) != N_ENDPOINTS:
        raise SystemExit(f"REFUSED: the fetch lists {len(rows)} main side files, not {N_ENDPOINTS} distinct")
    return {"schema": "ensemble-ll5d-pilot-part-endpoints/1",
            "source": {"path": FETCH.relative_to(REPO).as_posix(), "sha256": sha(FETCH.read_bytes())},
            "note": f"GENERATED by {REL}/make_pilot_part.py: §8 run 3's main side files, read IN PLACE by the job; "
                    "each read re-hashes and refuses a mismatch (the director, 2026-12-10).",
            "endpoints": sorted(rows, key=lambda r: r["endpoint"])}


def ll5d_rows(table, rll):
    by_name = {m["name"]: m for m in table["members"]}
    picks = [(8, declared_member(8)), (9, declared_member(9)), ("clipmean-extra", EXTRA)]
    rows = []
    for member, name in picks:
        m = by_name.get(name)
        if m is None or m["set"] != "rerun":
            raise SystemExit(f"REFUSED: {name} is not a rerun-set row of the class table")
        row = rll.attempt(m)
        row.update({
            "member": member, "wave": 1, "product": m["product"], "producer_commit": table["producer_commit"],
            "reference_tape": m["reference_tape"], "make_out": True, "threads": table["world"]["threads"],
            "cmd": rll.step_cmd(table, Path("{W}"), Path("{PROD}"), Path("{REF}"), m, "{OUT}", None),
            "deferred": None, "gate": None, "dtype": None, "inputs_sha256": {}, "reads": {},
            "note": f"the LL5D class table's rerun row {name}; cmd by run_ll5d_launch.step_cmd (production's)."})
        rows.append(row)
    return rows


def central_row(argv_rel, argv_sha, ref):
    pc = json.loads((PILOT_C / "tables/pilot-members.json").read_text())
    m1 = [a for a in pc["attempts"] if a["attempt"] == "m1-float32"]
    if len(m1) != 1:
        raise SystemExit("REFUSED: pilot-c's pilot-members.json has no single m1-float32 row")
    old_argv = "{W}/" + (PILOT / "tables/attempts/m1-float32/argv.json").relative_to(REPO).as_posix()
    old_ref = "{W}/" + m1[0]["reference"]
    text = subst(json.dumps(m1[0], sort_keys=True), [
        (json.dumps(old_argv), json.dumps("{W}/" + argv_rel), 1),
        (json.dumps(old_ref), json.dumps("{REF}/" + ref["member"]), 1),
        (json.dumps(m1[0]["reference_sha256"]), json.dumps(ref["sha256"]), 2),   # the cmd's and the field
        ('"--pairs=1:101"', '"--pairs=-:-"', 1),                                 # producer_argv
    ], "pilot-c m1-float32 row")
    row = json.loads(text)
    row.update({"attempt": "data-central", "member": "data-central", "name": CENTRAL, "wave": 1,
                "reference": "{REF}/" + ref["member"], "reference_tape": ref,
                "inputs_sha256": {argv_rel: argv_sha},
                "note": "the 135 data central, C-BIND against its tape copy (RELEASE-MANIFEST.tsv:52; ENSEMBLE §6). "
                        "pilot-c's m1-float32 row with the central's argv (tables/central/argv.json) and reference."})
    return row


def tables():
    rll = load("run_ll5d_launch", LAUNCH / "run_ll5d_launch.py")
    table, table_sha, pins = class_table()
    argv = central_argv()
    argv_rel = f"{REL}/tables/central/argv.json"
    ref = central_reference()
    pc = json.loads((PILOT_C / "tables/pilot-members.json").read_text())
    doc = {"schema": "ensemble-pilot-tables/1", "table": pc["table"], "fence": pc["fence"],
           "staging_root": pc["staging_root"], "receipt": pc["receipt"], "commit": pc["commit"],
           "flux_addendum": pc["flux_addendum"],
           "class_table": {"sha256": table_sha, "commit": pins["COMMIT"], "producer": pins["PRODUCER"]},
           "attempts": ll5d_rows(table, rll) + [central_row(argv_rel, sha(argv), ref)],
           "note": f"GENERATED by {REL}/make_pilot_part.py: the LL5D pilot part's four attempts (DESIGN.md); "
                   "pilot-c's table step, fence and staging carried unchanged."}
    return {"tables/central/argv.json": argv, "tables/endpoints.json": dump(endpoints()),
            "tables/pilot-part-members.json": dump(doc)}


REGENERATED = ("tables/endpoints.json", "tables/pilot-part-members.json")
COMMITTED = ("tables/central/argv.json",)


def build():
    out = tables()
    sums = "".join(f"{sha(out[rel])}  {rel.removeprefix('tables/')}\n" for rel in REGENERATED)
    out["tables/SHA256SUMS"] = sums.encode()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="exit 1 if a committed file would change")
    mode.add_argument("--write", action="store_true", help="write the committed files (argv.json, SHA256SUMS)")
    mode.add_argument("--out", type=Path, help="write the regenerated tables here, checked against SHA256SUMS")
    a = ap.parse_args(argv)
    out = build()
    committed = (*COMMITTED, "tables/SHA256SUMS")
    drift = [rel for rel in committed if not (HERE / rel).is_file() or (HERE / rel).read_bytes() != out[rel]]
    if a.check:
        for rel in drift:
            print(f"DRIFT {rel}")
        print("CHECK", "FAIL" if drift else "PASS")
        return 1 if drift else 0
    if a.write:
        for rel in drift:
            (HERE / rel).parent.mkdir(parents=True, exist_ok=True)
            (HERE / rel).write_bytes(out[rel])
            print(f"wrote {rel} {sha(out[rel])}")
        return 0
    if drift:
        print(f"REFUSED: the committed {drift} differ from this generation", file=sys.stderr)
        return 2
    targets = [a.out / Path(rel).name for rel in REGENERATED]
    if any(t.exists() for t in targets):
        print(f"REFUSED: refusing to overwrite {[str(t) for t in targets if t.exists()]}", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    for rel, t in zip(REGENERATED, targets):
        t.write_bytes(out[rel])
    print(json.dumps({"tables": "PASS", **{Path(rel).name: sha(out[rel]) for rel in REGENERATED}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
