"""Generate the stage0fetch package's table and pins from committed records; --check fails on any drift.

    python3 -I -B make_tapestage.py [--check]

Cloned from tapestage-20261212/make_tapestage.py. Writes (or, with --check, compares):

- tables/stage.json. Every number and digest in it is read from a committed record, never typed:
  - s0 (the KI-113 exact rebuild's Stage 0 inputs): the rows of the 5D Stage 0 INVENTORY.sha256 (425 rows) whose path
    is a set-A data product data_b<b>_j<100+b>.npz (b = 1..50), the central data_b-_j-.npz,
    nd-unfolding/of_inputs_5d.npz, or s5c-20260924/runs/p2/bkg_dump.npz (REF-G1, the director 2026-12-12): 53 rows,
    selected by command. The tar member is the path without its leading "/"
    (stage0_preserve.sh: tar strips it). A member's bytes come from a committed record of the SAME sha256 where one
    exists (RELEASE-MANIFEST.tsv's set-A rows; the pscr-20261112 fetch record for of_inputs_5d.npz; the 2026-11-11
    shared_inputs htar verify log joined by path to its SHA256SUMS.shared_inputs for bkg_dump.npz); else null, and
    its sha256 is the gate (the director, 2026-12-12). The tar's bytes and sha256 come from receipts-P/preserve.log's
    tar line, its md5 from the hashcreate line there.
  - a3 (A3-r16's data inputs, App. A's 1.43): the "inputs" of a3_rounding_shifts.json, 103 pscratch files, each with
    sha256 and bytes. They are in no HPSS tar.
- login_tapestage.sh's PINS block: the table spec, the bound.sha256 rows (the stager, the job script and the table),
  and NEED_KIB = ceil(1.5 x (the tar's bytes + the a3 bytes) / 1024); the login refuses unless the pscratch soft-quota
  headroom is at least NEED_KIB.
- connect_tapestage.sh's PINS block: SL_SHA, SF_SHA, SS_SHA, SR_SHA (login, fetch, send and receiver scripts) and the
  table spec, after the login's block is filled.
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
PKG = HERE.relative_to(REPO).as_posix()
B = "docs/orchestration/state/measurement-paper/5d-community-20261024"
INV = "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/INVENTORY.sha256"
PLOG = "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/receipts-P/preserve.log"
MANIFEST = f"{B}/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
PSCR = "docs/orchestration/state/2d-closeout/stageF/methods/methods-short-20261109/pscr-20261112/session/fetch.out.txt"
A3 = "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json"
HTARLOG = f"{B}/fd/retention-20261110/hpss-20261111/cluster/logs/htar-shared_inputs.log.txt"
HSUMS = f"{B}/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.shared_inputs"
HPSS = "/home/j/josephrb/mnv-5d-stage0-inputs-20261023/stage0-inputs.tar"
DATA = "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/"
OFIN = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"
BKG = "/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz"
A3_DIR = "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/"
DEST_TOP = "/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212"
QUOTA_FACTOR = 1.5
BOUND = ("stage_tape.py", "sbatch_tapestage.sh", "tables/stage.json")


def text(rel):
    return (REPO / rel).read_bytes().decode()


def one(found, what):
    if len(found) != 1:
        raise SystemExit(f"make_tapestage: {what}: {len(found)} matches, not 1")
    return found[0]


def selected(path):
    """The 53 rows: set A's data_b<b>_j<100+b>.npz (b = 1..50), the central data_b-_j-.npz, of_inputs_5d.npz,
    bkg_dump.npz."""
    if path in (OFIN, BKG, DATA + "data_b-_j-.npz"):
        return True
    m = re.fullmatch(re.escape(DATA) + r"data_b([1-9][0-9]?)_j([0-9]+)\.npz", path)
    return bool(m) and 1 <= int(m[1]) <= 50 and int(m[2]) == 100 + int(m[1])


def known_bytes():
    """sha256 -> bytes from committed records of the same file: RELEASE-MANIFEST.tsv rows, the pscr fetch record, the
    shared_inputs htar verify lines (path, bytes) joined by path to SHA256SUMS.shared_inputs (sha256, path)."""
    out = {}
    rows = [l.split("\t") for l in text(MANIFEST).splitlines()]
    col = {k: rows[0].index(k) for k in ("sha256", "bytes")}
    for r in rows[1:]:
        out.setdefault(r[col["sha256"]], set()).add(int(r[col["bytes"]]))
    for n, sha_ in re.findall(rf"^FILE {re.escape(OFIN)} bytes=(\d+) sha256=([0-9a-f]{{64}}) ", text(PSCR), re.M):
        out.setdefault(sha_, set()).add(int(n))
    hsha = {p: s for s, p in re.findall(r"^([0-9a-f]{64})  (/\S+)$", text(HSUMS), re.M)}
    for rel, n in re.findall(r"^HTAR: v (pscratch/\S+), (\d+) bytes, ", text(HTARLOG), re.M):
        if "/" + rel in hsha:
            out.setdefault(hsha["/" + rel], set()).add(int(n))
    return out


def s0_group():
    inv = [l.split("  ", 1) for l in text(INV).splitlines()]
    if len(inv) != 425 or not all(len(r) == 2 for r in inv):
        raise SystemExit("make_tapestage: INVENTORY.sha256 is not 425 '<sha256>  <path>' rows")
    sizes = known_bytes()
    members = []
    for n, (sha_, path) in enumerate(inv, 1):
        if not selected(path):
            continue
        b = sizes.get(sha_, set())
        if len(b) > 1:
            raise SystemExit(f"make_tapestage: {sha_} has more than one recorded size {sorted(b)}")
        members.append({"member": path.lstrip("/"), "dest": f"s0/{path.rsplit('/', 1)[1]}", "sha256": sha_,
                        "bytes": b.pop() if b else None, "pin": f"{INV}:{n}"})
    if len(members) != 53:
        raise SystemExit(f"make_tapestage: {len(members)} INVENTORY rows selected, not 53")
    log = text(PLOG)
    sha_, nbytes = one(re.findall(r"^\[P\] \S+ tar ([0-9a-f]{64})  /pscratch/\S+/stage0-inputs\.tar bytes=(\d+)$", log,
                                  re.M), "the stage0 tar line in preserve.log")
    md5 = one(re.findall(rf"^([0-9a-f]{{32}}) \(md5\) {re.escape(HPSS)}$", log, re.M), "the stage0 md5")
    src = {"hpss": HPSS, "bytes": int(nbytes), "md5": md5, "sha256": sha_, "pscratch_copy": None, "records": [PLOG]}
    return {"source": src, "members": members}


def a3_group():
    inputs = json.loads(text(A3))["inputs"]
    members = []
    for path in sorted(inputs, key=lambda p: (p.count("/"), p)):
        rec = inputs[path]
        if not path.startswith(A3_DIR):
            raise SystemExit(f"make_tapestage: {path} is not under {A3_DIR}")
        members.append({"member": path, "dest": "a3/" + path[len(A3_DIR):], "sha256": rec["sha256"],
                        "bytes": rec["bytes"], "pin": f"{A3}:inputs"})
    if len(members) != 103:
        raise SystemExit(f"make_tapestage: {len(members)} a3 inputs, not 103")
    return {"source": {"kind": "pscratch-files", "records": [A3]}, "members": members}


def table_bytes():
    t = {"schema": "stage0fetch/1", "dest_top": DEST_TOP, "quota_factor": QUOTA_FACTOR,
         "groups": {"s0": s0_group(), "a3": a3_group()}}
    return (json.dumps(t, indent=1, sort_keys=True) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need_kib(table):
    a3 = sum(m["bytes"] for m in table["groups"]["a3"]["members"])
    return math.ceil(QUOTA_FACTOR * (table["groups"]["s0"]["source"]["bytes"] + a3) / 1024)


def fill(path, begin, end, body):
    src = path.read_bytes().decode()
    pat = re.compile(rf"(?ms)^{re.escape(begin)}\n.*?^{re.escape(end)}$")
    if len(pat.findall(src)) != 1:
        raise SystemExit(f"make_tapestage: {path.name} has not exactly one {begin!r} block")
    return pat.sub(lambda _: f"{begin}\n{body}{end}", src)


def generate():
    """Returns {relative path: new text} for every generated file."""
    tb = table_bytes()
    table = json.loads(tb)
    out = {"tables/stage.json": tb.decode()}
    bound = []
    for rel in BOUND:
        data = tb if rel == "tables/stage.json" else (HERE / rel).read_bytes()   # stager, job script: raw bytes
        bound.append(f"{sha(data)}  {PKG}/{rel}\n")
    body = (f'TABLE="{PKG}/tables/stage.json:{sha(tb)}"\n'
            f"NEED_KIB_SUBMIT={need_kib(table)}\n"
            "write_bound() {\ncat > \"$1\" <<'SUMS'\n" + "".join(bound) + "SUMS\n}\n")
    login = fill(HERE / "login_tapestage.sh", "# --- PINS (written by make_tapestage.py; its --check fails on any drift)",
                 "# --- end PINS", body)
    out["login_tapestage.sh"] = login
    pins = (f"SL_SHA={sha(login.encode())}\n"
            f"SF_SHA={sha((HERE / 'fetch_tapestage.sh').read_bytes())}\n"
            f"SS_SHA={sha((HERE / 'send_stage0.sh').read_bytes())}\n"
            f"SR_SHA={sha((HERE / 'recv_stage0.py').read_bytes())}\n"
            f'TABLE_SPEC="{PKG}/tables/stage.json:{sha(tb)}"\n')
    out["connect_tapestage.sh"] = fill(HERE / "connect_tapestage.sh",
                                       "# --- PINS (written by make_tapestage.py; its --check fails on any drift)",
                                       "# --- end PINS", pins)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    out = generate()
    drift = [rel for rel, new in out.items() if not (HERE / rel).exists() or (HERE / rel).read_bytes() != new.encode()]
    if a.check:
        for rel in drift:
            print(f"DRIFT {PKG}/{rel}")
        print("make_tapestage --check: " + ("FAIL" if drift else "OK"))
        return 1 if drift else 0
    for rel in drift:
        (HERE / rel).parent.mkdir(parents=True, exist_ok=True)
        (HERE / rel).write_bytes(out[rel].encode())
        print(f"wrote {PKG}/{rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
