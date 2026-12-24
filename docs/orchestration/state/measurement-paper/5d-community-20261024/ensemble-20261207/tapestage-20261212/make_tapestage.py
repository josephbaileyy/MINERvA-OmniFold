"""Generate the tape-stage package's table and pins from committed records; --check fails on any drift.

    python3 -I -B make_tapestage.py [--check]

Writes (or, with --check, compares):

- tables/stage.json. Every number and digest in it is read from a committed record, never typed:
  - cstat (C_stat set A, 30 references) and central (the data-central result, staged only on the director's bind):
    the RELEASE-MANIFEST.tsv rows whose location is hpss:<that tar>#<member>. Each row's sha256 must also be on the
    row's pin line (SHA256SUMS.cstat / SHA256SUMS.central), next to the member's path. The tar's bytes come from
    hsi-ls-after.txt; its md5 comes from hashcreate-<tar>.log.txt.
  - cresp (C_resp's inputs): INVENTORY.sha256 lines 1-33 of the 3b archive. These are the 22 MP-1 S1 lateral dumps and
    the 11 MP-1 S1 unfolds; W2b, lines 34-42, is excluded (the director, 2026-12-11). The 22 dumps' sizes come from
    the eavail139 inventory (run-20261201), whose sha256 must equal INVENTORY's. The 11 unfolds' sizes come from the
    vf input check (vf-input-check-20261125, role mp1_unfolds_dir), whose pinned and found sha256 must both equal
    INVENTORY's, with status EXISTS. The tar's bytes, sha256 and md5 come from preserve.log, and so does its pscratch
    copy's path.
- login_tapestage.sh's PINS block: the table spec, the bound.sha256 rows (the stager, the job script and the table),
  and NEED_KIB per mode = ceil(1.5 x the requested tars' bytes / 1024). The tars' bytes bound the members' bytes from
  above; the login refuses unless the pscratch soft-quota headroom is at least NEED_KIB.
- connect_tapestage.sh's SL_SHA and SF_SHA (login and fetch scripts), after the login's block is filled.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
_rp_spec = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
PKG = HERE.relative_to(REPO).as_posix()
B = "docs/orchestration/state/measurement-paper/5d-community-20261024"
MANIFEST = f"{B}/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
RET = f"{B}/fd/retention-20261110/hpss-20261111/cluster/logs"
PRES = f"{B}/fd/receipts-ct/preserve"
EAVAIL = "docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl"
EAVAIL_DIR = "/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/lateral"
VFCHECK = "docs/orchestration/state/ben-b-20261124/blocks5d-20261124/vf-input-check-20261125/run/vf_inputs_check.tsv"
AT_RISK = "/home/j/josephrb/mnv-at-risk-20261111"
DEST_TOP = "/pscratch/sd/j/josephrb/ensemble-tapestage-20261212"
QUOTA_FACTOR = 1.5
MODES = {"submit": ("cstat", "cresp"), "submit-central": ("cstat", "cresp", "central")}
BOUND = ("stage_tape.py", "sbatch_tapestage.sh", "tables/stage.json")


def text(rel):
    return (REPO / rel).read_bytes().decode()


def one(found, what):
    if len(found) != 1:
        raise SystemExit(f"make_tapestage: {what}: {len(found)} matches, not 1")
    return found[0]


def at_risk_group(tar):
    """cstat / central: the manifest rows, each cross-checked against its pin line; the tar's size and md5."""
    hpss = f"{AT_RISK}/{tar}.tar"
    rows = [l.split("\t") for l in text(MANIFEST).splitlines()]
    head = rows[0]
    col = {k: head.index(k) for k in ("file_name", "sha256", "bytes", "location", "pin")}
    members = []
    for n, r in enumerate(rows[1:], 2):
        loc = r[col["location"]]
        if not loc.startswith(f"hpss:{hpss}#"):
            continue
        member = loc.split("#", 1)[1]
        pin, _, line = r[col["pin"]].split(";")[0].rpartition(":")
        pinned = text(pin).splitlines()[int(line) - 1].split()
        if pinned != [r[col["sha256"]], "/" + member]:
            raise SystemExit(f"make_tapestage: {MANIFEST}:{n} is not its pin line {pin}:{line}")
        members.append({"member": member, "dest": f"{tar}/{r[col['file_name']]}", "sha256": r[col["sha256"]],
                        "bytes": int(r[col["bytes"]]), "pin": f"{MANIFEST}:{n}"})
    nbytes = int(one(re.findall(rf"^\S+\s+\d+\s+\S+\s+\S+\s+(\d+)\s.*\s{tar}\.tar$", text(f"{RET}/hsi-ls-after.txt"),
                                re.M), f"{tar}.tar in hsi-ls-after.txt"))
    md5 = one(re.findall(rf"^([0-9a-f]{{32}}) \(md5\) {re.escape(hpss)}$", text(f"{RET}/hashcreate-{tar}.log.txt"),
                         re.M), f"hashcreate-{tar}")
    src = {"hpss": hpss, "bytes": nbytes, "md5": md5, "sha256": None, "pscratch_copy": None,
           "records": [f"{RET}/hsi-ls-after.txt", f"{RET}/hashcreate-{tar}.log.txt"]}
    return {"source": src, "members": members}


def cresp_group():
    inv = [l.split() for l in text(f"{PRES}/INVENTORY.sha256").splitlines() if l.strip()]
    if len(inv) != 42 or not all(p.startswith("/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/")
                                 for _, p in inv[:33]) \
            or not all(p.startswith("/pscratch/sd/j/josephrb/w2-recoil-20261006/w2b/") for _, p in inv[33:]):
        raise SystemExit("make_tapestage: INVENTORY.sha256 is not 33 MP-1 S1 rows then 9 W2b rows")
    sizes = None
    for line in text(EAVAIL).splitlines():
        rec = json.loads(line)
        if rec.get("path") == EAVAIL_DIR:
            sizes = rec["entries"]
    if sizes is None:
        raise SystemExit(f"make_tapestage: no {EAVAIL_DIR} record in {EAVAIL}")
    vf = {}
    rows = [l.split("\t") for l in text(VFCHECK).splitlines()]
    col = {k: rows[0].index(k) for k in ("role", "path", "pinned_sha256", "found_sha256", "size", "status")}
    for r in rows[1:]:
        if r[col["role"]] == "mp1_unfolds_dir":
            if r[col["path"]] in vf:
                raise SystemExit(f"make_tapestage: {r[col['path']]} twice in {VFCHECK}")
            vf[r[col["path"]]] = r
    members = []
    for n, (sha, path) in enumerate(inv[:33], 1):
        if not path.startswith("/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/"):   # KI-125: named, not incidental
            raise SystemExit(f"make_tapestage: INVENTORY line {n} is not an MP-1 S1 row; W2b (lines 34-42) is never staged")
        name = path.rsplit("/", 1)[1]
        sub = path.split("/")[-2]
        nbytes = None
        if sub == "lateral":
            e = sizes[name]
            if e["sha256"] != sha or e["stat"]["type"] != "file":
                raise SystemExit(f"make_tapestage: {name}: the eavail139 inventory's sha256 is not INVENTORY's")
            nbytes = e["stat"]["size"]
        elif sub == "unf":
            r = vf[path]
            if (r[col["pinned_sha256"]], r[col["found_sha256"]], r[col["status"]]) != (sha, sha, "EXISTS"):
                raise SystemExit(f"make_tapestage: {name}: the vf input check is not INVENTORY's sha256, found")
            nbytes = int(r[col["size"]])
        else:
            raise SystemExit(f"make_tapestage: INVENTORY line {n} is neither lateral nor unf")
        members.append({"member": path.lstrip("/"), "dest": f"cresp/{sub}/{name}", "sha256": sha, "bytes": nbytes,
                        "pin": f"{PRES}/INVENTORY.sha256:{n}"})
    log = text(f"{PRES}/preserve.log")
    sha, copy, nbytes = one(re.findall(r"^\[P\] \S+ tar ([0-9a-f]{64})  (/pscratch/\S+/stage0-inputs\.tar) bytes=(\d+)$",
                                       log, re.M), "the stage0 tar line in preserve.log")
    hpss = "/home/j/josephrb/mnv-5d-ct-3b-inputs-20261028/stage0-inputs.tar"
    md5 = one(re.findall(rf"^([0-9a-f]{{32}}) \(md5\) {re.escape(hpss)}$", log, re.M), "the stage0 md5")
    src = {"hpss": hpss, "bytes": int(nbytes), "md5": md5, "sha256": sha, "pscratch_copy": copy,
           "records": [f"{PRES}/preserve.log"]}
    return {"source": src, "members": members}


def table_bytes():
    t = {"schema": "tapestage/1", "dest_top": DEST_TOP, "quota_factor": QUOTA_FACTOR,
         "groups": {"cstat": at_risk_group("cstat"), "central": at_risk_group("central"), "cresp": cresp_group()}}
    return (json.dumps(t, indent=1, sort_keys=True) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need_kib(table, mode):
    return math.ceil(QUOTA_FACTOR * sum(table["groups"][g]["source"]["bytes"] for g in MODES[mode]) / 1024)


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
            f"NEED_KIB_SUBMIT={need_kib(table, 'submit')}\n"
            f"NEED_KIB_CENTRAL={need_kib(table, 'submit-central')}\n"
            "write_bound() {\ncat > \"$1\" <<'SUMS'\n" + "".join(bound) + "SUMS\n}\n")
    login = fill(HERE / "login_tapestage.sh", "# --- PINS (written by make_tapestage.py; its --check fails on any drift)",
                 "# --- end PINS", body)
    out["login_tapestage.sh"] = login
    pins = (f"SL_SHA={sha(login.encode())}\n"
            f"SF_SHA={sha((HERE / 'fetch_tapestage.sh').read_bytes())}\n")
    out["connect_tapestage.sh"] = render_power.apply(fill(
        HERE / "connect_tapestage.sh",
        "# --- PINS (written by make_tapestage.py; its --check fails on any drift)",
        "# --- end PINS", pins))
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
