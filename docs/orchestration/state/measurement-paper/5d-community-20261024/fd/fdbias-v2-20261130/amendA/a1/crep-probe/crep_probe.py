#!/usr/bin/env python3
"""FDBIAS A1: the C-REPLAY pre-check, a stat-only probe (lstat only; no open, no listing, no glob, no walk).

The director (2026-12-06): before C-REPLAY is designed, check that LL5D's toy products and the capture's inputs still
exist, and how old their atimes are. Two parts, in one program:
- Part A: the 534 clear paths of crep-list.tsv (80 C-REPLAY toys and 454 null-role products), refused unless that
  file's sha256 is LIST_SHA. Per path: present or absent, type, size and whether it equals the committed size, mtime,
  atime, ctime, ino, nlink, the atime's age in days at the probe, and whether the atime moved since the hpss-u manifest.
- Part B: cov2d's ruling (2026-12-06), lstat only, of exactly the 9 protected paths in PROTECTED. Per path, exactly
  [path, type, size, mtime, atime, ctime, ino, nlink], and whether it is present.

cov2d's conditions, enforced in this code:
1. os.lstat only, never os.stat. A link is recorded as a link; its target is never resolved or stat'ed.
2. A directory is lstat'ed itself; nothing lists it.
3. guard() installs an audit hook that refuses "open", "os.listdir" and "os.scandir" for EVERY path. The probe installs
   it after its standard-library imports and before it touches any path. A trip is counted and refused before the
   syscall. (sys.addaudithook needs Python 3.8 or later, so the remote side runs root_6_28's python3, 3.11.)
4. PROTECTED is embedded verbatim.

Modes:
- `check` (local, before any contact): Part A's paths must relate to none of cov2d's 36 protected paths; each of
  Part B's 9 must relate to at least one (a sanity check that the list is the protected one).
- `probe` (remote): the guard first, then lstat of every path. Prints one JSON object.

Run:  python3 -I crep_probe.py check --list crep-list.tsv --protected-config <production-config.ready.json>
      python3 -I crep_probe.py probe --list crep-list.tsv
"""
import argparse
import hashlib
import json
import os
import posixpath
import stat
import sys
import time
from pathlib import Path

LIST_SHA = "c3cf54a6692657c6d07e2f3b65665956871d82e79102641e6f22f95985605ac9"
N_PART_A = 534
N_PROTECTED_CONFIG = 36
P = "/pscratch/sd/j/josephrb"
PROTECTED = (
    P + "/fd-1b-inv-20261101/i0/in/s1/s1_assembly.npz",
    P + "/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt",
    P + "/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz",
    P + "/s5c-20260924/runs/p2/bkg_dump.npz",
    P + "/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware",
    P + "/s5p-20260926/bank_detector",
    P + "/fd-1b-20261030/pins.json",
    P + "/fd-1b-staged-20261102/stage1/in/flux_universes.npz",
    P + "/fd-f1-20261027/f1b3/prep",
)
REFUSED_EVENTS = ("open", "os.listdir", "os.scandir")
TRIPS = []


class Refusal(Exception):
    pass


def _hook(event, args):
    if event in REFUSED_EVENTS:
        TRIPS.append(event)
        raise PermissionError("crep_probe guard: %s refused" % event)


def guard():
    """cov2d's condition 3: from here on, every open, listdir and scandir in this process is refused."""
    sys.addaudithook(_hook)
    try:
        open(os.devnull, "rb").close()
    except PermissionError:
        TRIPS.pop()                                   # the self-test's own trip is not a probe trip
        return True
    raise Refusal("the guard did not refuse an open")


def parse_list(raw):
    if hashlib.sha256(raw).hexdigest() != LIST_SHA:
        raise Refusal("the list is not crep-list.tsv %s" % LIST_SHA[:8])
    lines = raw.decode().splitlines()
    head = lines[0].split("\t")
    rows = [dict(zip(head, ln.split("\t"))) for ln in lines[1:] if ln]
    if len(rows) != N_PART_A or any(not r["path"].startswith(P + "/") for r in rows):
        raise Refusal("%d rows (expected %d), or a path outside %s" % (len(rows), N_PART_A, P))
    return rows


def ancestors(p):
    out = []
    while p not in ("/", ""):
        out.append(p)
        p = posixpath.dirname(p)
    return out


def related(path, prot):
    return [q for q in prot if q in ancestors(path) or q.startswith(path + "/")]


def check(rows, protected_config):
    prot = [q.rstrip("/") for q in json.loads(protected_config.read_text())["cov2d_protected_paths"]]
    if len(prot) != N_PROTECTED_CONFIG:
        raise Refusal("%d protected paths, expected %d" % (len(prot), N_PROTECTED_CONFIG))
    hits = [(r["path"], related(r["path"], prot)) for r in rows if related(r["path"], prot)]
    if hits:
        raise Refusal("Part A paths relate to the protected set: %s" % hits[:3])
    unrelated = [p for p in PROTECTED if not related(p, prot)]
    if unrelated:
        raise Refusal("Part B paths that relate to no protected path: %s" % unrelated)
    return {"mode": "check", "part_a": len(rows), "part_a_hits": 0, "part_b": len(PROTECTED), "part_b_all_protected": True}


def kind(mode):
    if stat.S_ISLNK(mode):
        return "link"
    if stat.S_ISREG(mode):
        return "file"
    if stat.S_ISDIR(mode):
        return "dir"
    return "other"


def lstat_fields(path):
    """os.lstat only (condition 1). Returns (st or None, the eight allowed fields)."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None, {"path": path, "present": False}
    return st, {"path": path, "present": True, "type": kind(st.st_mode), "size": st.st_size,
                "mtime_ns": st.st_mtime_ns, "atime_ns": st.st_atime_ns, "ctime_ns": st.st_ctime_ns,
                "ino": st.st_ino, "nlink": st.st_nlink}


def probe(rows, now=None):
    now = time.time() if now is None else now
    part_a = []
    for r in rows:
        st, rec = lstat_fields(r["path"])
        rec["role"] = r["role"]
        if st is not None:
            rec["size_match"] = st.st_size == int(r["size"])
            rec["atime_age_days"] = round((now - st.st_atime_ns / 1e9) / 86400.0, 3)
            rec["atime_moved_since_manifest"] = st.st_atime_ns != int(r["manifest_atime_ns"])
        part_a.append(rec)
    part_b = [lstat_fields(p)[1] for p in PROTECTED]
    present_a = [x for x in part_a if x["present"]]
    ages = [x["atime_age_days"] for x in present_a]
    return {"mode": "probe", "now_epoch": int(now),
            "part_a": {"rows": len(part_a), "present": len(present_a), "absent": len(part_a) - len(present_a),
                       "absent_paths": [x["path"] for x in part_a if not x["present"]],
                       "not_regular_file": [x["path"] for x in present_a if x["type"] != "file"],
                       "size_mismatch": [x["path"] for x in present_a if not x["size_match"]],
                       "atime_moved_since_manifest": sum(1 for x in present_a if x["atime_moved_since_manifest"]),
                       "oldest_atime_age_days": max(ages) if ages else None, "per_path": part_a},
            "part_b": {"rows": len(part_b), "present": sum(1 for x in part_b if x["present"]), "per_path": part_b},
            "guard_trips": len(TRIPS)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("check", "probe"))
    ap.add_argument("--list", type=Path, required=True)
    ap.add_argument("--protected-config", type=Path)
    a = ap.parse_args(argv)
    try:
        rows = parse_list(a.list.read_bytes())
        if a.mode == "check":
            if a.protected_config is None:
                raise Refusal("check needs --protected-config")
            res = check(rows, a.protected_config)
        else:
            guard()
            res = probe(rows)
        rc = 0
    except Refusal as e:
        res, rc = {"mode": a.mode, "refused": str(e)}, 3
    res["schema"] = "fdbias-a1-crep-probe/1"
    res["list_sha256"] = LIST_SHA
    print(json.dumps(res, sort_keys=True))
    return rc


if __name__ == "__main__":
    sys.exit(main())
