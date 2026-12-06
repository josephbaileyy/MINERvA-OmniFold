#!/usr/bin/env python3
"""EAVAIL139 order 3: the stat-only atime listing of the A9 inputs (the director, 2026-12-06: purge risk, ahead of v2).

One login connect. It LISTS directories and lstat()s entries, and never opens a file. Symlinks are recorded and
never followed. The roots are the order-3 (A9) inputs of the 12-01 inventory
(inventory/run-20261201/inventory.jsonl, steps "A9*"), plus the gen5d directory (for its meta.json files, existence and
size only) and A1, which Tune v1 reads. A root related to a cov2d protected path (EQUAL, UNDER or ABOVE; the list
embedded below, binding3/protected-list.txt) is refused before anything is touched (exit 3), and so is a root
with a symlinked component (os.path.realpath(root) != root; cov2d's fence, 2026-12-06). Listing a directory moves that
directory's own atime (readdir), never a file's; every listed directory is under an unprotected root.

Output: one JSON object on stdout:
- every entry as [relative path, type, size, mtime, atime, ctime] (epoch seconds);
- per root: counts, the oldest atime, and the entries whose atime age is >= WARN_DAYS (49 = the 56-day purge window
  less 7) or >= PURGE_DAYS (56).
Exit 0 = listed; 3 = protected relation; 5 = over MAX_ENTRIES; 6 = a root missing (still listed as missing).

Run (on the director's GO and cov2d's ack):
  ssh … <login host> 'ulimit -v 2097152 && env -i PATH=/usr/bin:/bin HOME=/tmp nice -n 19 <conda python> -I -B -' < this
"""
import hashlib
import json
import os
import socket
import stat
import sys
import time

P = "/pscratch/sd/j/josephrb"
G = P + "/MINERvA-OmniFold/3d-unfolding/genie"
ROOTS = [  # (path, max depth below it; 0 = the path itself)
    (G + "/genie_mefhc_cv_ALL.gst.root", 0),
    (G + "/genie_mefhc_mec_ALL.gst.root", 0),
    (G + "/xsec_graphs.root", 0),
    (G + "/flux_mefhc_numu.root", 0),
    (G + "/flux_mefhc_numu_nuwro.root", 0),
] + [(G + "/work_nuwro_p%d" % i, 1) for i in range(1, 9)] + [
    (G + "/work_gibuu_arr", 2),
    (P + "/s5p-20260926/gen5d", 2),
    (P + "/s5p-20260926/gen5d_fluxfix", 2),
    (P + "/eav139-b1-run2/out/of_inputs_5d_v2.npz", 0),
]
WARN_DAYS, PURGE_DAYS = 49, 56
MAX_ENTRIES = 20000
PROTECTED_SHA256 = "8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79"   # binding3/protected-list.txt
PROTECTED = """\
# cov2d_protected_paths from docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/d2s0e1-20261127/production-config.ready.json
/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt
/pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partb/out/ER/xsec.root
/pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partb/out
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV.root
/pscratch/sd/j/josephrb/cov2d-run-20261104
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root
/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root
/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz
/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz
/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware
/pscratch/sd/j/josephrb/s5p-20260926/bank_detector
/pscratch/sd/j/josephrb/fd-1b-20261030/pins.json
/pscratch/sd/j/josephrb/fd-1b-staged-20261102/stage1/in/flux_universes.npz
/pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/prep
/pscratch/sd/j/josephrb/fd-1b-inv-20261101/i0/in
/pscratch/sd/j/josephrb/ll5d-calib-20261108
/pscratch/sd/j/josephrb/ll5d-calib-2-20261109
/pscratch/sd/j/josephrb/ll5d-calib-3-20261110
/pscratch/sd/j/josephrb/ll5d-gate-g18-20261108
/pscratch/sd/j/josephrb/ll5d-gate-ar23-20261108
/pscratch/sd/j/josephrb/ll5d-gate-2-g18-20261110
/pscratch/sd/j/josephrb/ll5d-gate-2-ar23-20261110
/pscratch/sd/j/josephrb/ll5d-vicheck-20261110
/pscratch/sd/j/josephrb/ll5d-pilot-r1
/pscratch/sd/j/josephrb/ll5d-unfolds-r1
/pscratch/sd/j/josephrb/ll5d-bulk-r1
/pscratch/sd/j/josephrb/ll5d-null-r1
/pscratch/sd/j/josephrb/ll5d-readout-r1
/pscratch/sd/j/josephrb/cov2d-inputs-20261104
/pscratch/sd/j/josephrb/cov2d-g2r-20261112
/pscratch/sd/j/josephrb/cov2d-g2r-deploy-j1
/pscratch/sd/j/josephrb/cov2d-re2shapes-20261114
/pscratch/sd/j/josephrb/cov2d-re2shapes-20261115
/pscratch/sd/j/josephrb/cov2d-cr-g2r-20261116
/pscratch/sd/j/josephrb/cov2d-xk-g2r-20261116
"""


def protected_paths():
    return [l.strip() for l in PROTECTED.splitlines() if l.strip() and not l.startswith("#")]


def relation(p, q):
    p, q = p.rstrip("/"), q.rstrip("/")
    if p == q:
        return "EQUAL"
    if p.startswith(q + "/"):
        return "UNDER"
    if q.startswith(p + "/"):
        return "ABOVE"
    return None


def kind(mode):
    return ("reg" if stat.S_ISREG(mode) else "dir" if stat.S_ISDIR(mode) else "lnk" if stat.S_ISLNK(mode)
            else "other")


def row(rel, st):
    return [rel, kind(st.st_mode), st.st_size, int(st.st_mtime), int(st.st_atime), int(st.st_ctime)]


def walk(root, depth, out, budget):
    """lstat root, then list (never open) directories down to depth, never following a link."""
    st = os.lstat(root)
    out.append(row(".", st))
    stack = [(root, ".", 0)] if stat.S_ISDIR(st.st_mode) and depth > 0 else []
    while stack:
        path, rel, d = stack.pop()
        with os.scandir(path) as it:
            ents = sorted(it, key=lambda e: e.name)
        for e in ents:
            if len(out) >= budget:
                raise OverflowError
            s = e.stat(follow_symlinks=False)
            r = e.name if rel == "." else rel + "/" + e.name
            out.append(row(r, s))
            if stat.S_ISDIR(s.st_mode) and d + 1 < depth:
                stack.append((e.path, r, d + 1))


def summarize(rows, now):
    age = lambda t: (now - t) / 86400.0
    regs = [r for r in rows if r[1] == "reg"]
    return {"n": len(rows), "n_reg": len(regs), "n_lnk": sum(r[1] == "lnk" for r in rows),
            "bytes_reg": sum(r[2] for r in regs),
            "oldest_atime_days": round(max((age(r[4]) for r in regs), default=0.0), 2),
            "warn": [r[0] for r in regs if age(r[4]) >= WARN_DAYS],
            "past_purge": [r[0] for r in regs if age(r[4]) >= PURGE_DAYS]}


def main():
    if hashlib.sha256(PROTECTED.encode()).hexdigest() != PROTECTED_SHA256:
        print(json.dumps({"refused": "the embedded protected list differs from its pinned sha256"}))
        return 3
    prot = protected_paths()
    if len(prot) != 36:
        print(json.dumps({"refused": "protected list has %d entries, not 36" % len(prot)}))
        return 3
    bad = [(r, q, relation(r, q)) for r, _ in ROOTS for q in prot if relation(r, q)]
    if bad:
        print(json.dumps({"refused": "protected relation", "pairs": bad}))
        return 3
    # cov2d's fence (2026-12-06): the protected test is lexical, so a symlinked component of a root would carry lookup
    # and readdir elsewhere. Every root must resolve to itself (realpath uses lstat and readlink only).
    real = [(r, os.path.realpath(r)) for r, _ in ROOTS]
    linked = [(r, rp) for r, rp in real if rp != r]
    if linked:
        print(json.dumps({"refused": "a root has a symlinked component", "pairs": linked}))
        return 3
    bad = [(rp, q, relation(rp, q)) for _, rp in real for q in prot if relation(rp, q)]
    if bad:
        print(json.dumps({"refused": "protected relation (realpath)", "pairs": bad}))
        return 3
    now = time.time()
    rec = {"schema": "eavail139-order3-atime/1", "host": socket.gethostname(),
           "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "now": int(now),
           "warn_days": WARN_DAYS, "purge_days": PURGE_DAYS, "roots": {}}
    total, rc = 0, 0
    for root, depth in ROOTS:
        rows = []
        try:
            walk(root, depth, rows, MAX_ENTRIES - total)
        except FileNotFoundError:
            rec["roots"][root] = {"missing": True}
            rc = rc or 6
            continue
        except OverflowError:
            rec["roots"][root] = {"overflow": True, "rows": rows}
            print(json.dumps(rec))
            return 5
        total += len(rows)
        rec["roots"][root] = {"depth": depth, **summarize(rows, now), "rows": rows}
    rec["n_total"] = total
    print(json.dumps(rec))
    return rc


if __name__ == "__main__":
    sys.exit(main())
