#!/usr/bin/env python3
"""EAVAIL139 P diagnosis, the cv read (the director's ruling 3, 2026-12-06): one read-only pass over three unprotected
pscratch npz files that prints COUNTS and HASHES only (never an array), as one JSON object on stdout.

Inputs (embedded, so this file's sha256 pins them; remote paths from the producers' own records):
- V2   binding 1 run2's A1 output, of_inputs_5d_v2.npz (binding1/receipts/fetch-run2-20261203/out/check.stdout.txt);
- BANK binding 1 run2's A2 output, bank_v2/cv.npz (the same check.stdout.txt);
- RD   binding 3 P's cv redump, cv5d_redump139.npz (binding3/receipts/fetch-20261206/out/cv/out/redump-cv5d.stdout.txt).

What it measures:
1. per MCgen column of V2: rows == -9999 (float32), rows < -9000, non-finite rows; the same for BANK (with NaN);
2. the s5p_universe check_alignment (@d5617470:66-80) on V2 against BANK, reproduced: MC row shapes; MCreco,
   pass_reco, pass_truth and measured equal; the sentinel mask any(isnan(BANK MCgen)) & any(V2 MCgen < -9000) and
   its count; rows that differ outside it, per column;
3. the redump overlap: for each candidate mask (V2 MCgen column c == -9999, and any column < -9000), its count, the
   sha256 of its row indices (int64), and whether V2's non-masked rows equal RD's rows, in order, in MCreco,
   pass_reco and pass_truth (the equiv unit's E2 premise), with per-column counts of MCgen rows that differ.

Every input is opened O_RDONLY | O_NOATIME | O_NOFOLLOW, must be a regular file, and is lstat'ed before and after:
any change of ino, dev, size, mtime_ns, ctime_ns or atime_ns is recorded and makes the exit code 4. A path related to
a cov2d protected path (EQUAL, UNDER or ABOVE; the list embedded below, binding3/protected-list.txt) is refused before
any open (exit 3). Nothing is written. Exit 0 = measured.

Run (one connect, on the director's GO and cov2d's ack; see README.md):
  ssh … <login host> 'env -i PATH=/usr/bin:/bin HOME=/tmp nice -n 19 <conda python> -I -B -' < eavail139_cvread.py
"""
import hashlib
import json
import os
import stat
import sys

V2 = "/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz"
BANK = "/pscratch/sd/j/josephrb/eav139-b1-run2/out/bank_v2/cv.npz"
RD = "/pscratch/sd/j/josephrb/eav139-b3-p/cv/out/cv5d_redump139.npz"
INPUTS = {"v2": V2, "bank": BANK, "redump": RD}
SENTINEL = -9999.0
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


def ident(st):
    return {"ino": st.st_ino, "dev": st.st_dev, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
            "ctime_ns": st.st_ctime_ns, "atime_ns": st.st_atime_ns}


def open_noatime(path):
    na = getattr(os, "O_NOATIME", None)
    if na is None:
        raise SystemExit("REFUSED: O_NOATIME is not available on this host")
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode):
        raise SystemExit(f"REFUSED: {path} is not a regular file")
    fd = os.open(path, os.O_RDONLY | na | os.O_NOFOLLOW)
    if ident(os.fstat(fd)) | {"atime_ns": 0} != ident(st) | {"atime_ns": 0}:
        os.close(fd)
        raise SystemExit(f"REFUSED: {path} changed between lstat and open")
    return fd, ident(st)


def idx_sha(mask, np):
    return hashlib.sha256(np.flatnonzero(mask).astype("<i8").tobytes()).hexdigest()


def col_counts(a, np):
    a = np.asarray(a)
    return [{"eq_minus9999": int(np.sum(a[:, c] == np.float32(SENTINEL))), "lt_minus9000": int(np.sum(a[:, c] < -9000)),
             "nonfinite": int(np.sum(~np.isfinite(a[:, c])))} for c in range(a.shape[1])]


def measure(z, np):
    v, b, r = z["v2"], z["bank"], z["redump"]
    out = {"keys": {k: sorted(z[k].files) for k in z}}
    try:                                      # allow_pickle stays False: an object-dtype axes array is recorded, not read
        out["axes"] = [str(x) for x in v["axes"]] if "axes" in v.files else None
    except ValueError:
        out["axes"] = "object array (not read)"
    g_v, g_b, g_r = np.asarray(v["MCgen"]), np.asarray(b["MCgen"]), np.asarray(r["MCgen"])
    out["shapes"] = {"v2_MCgen": list(g_v.shape), "bank_MCgen": list(g_b.shape), "redump_MCgen": list(g_r.shape)}
    out["v2_cols"], out["bank_cols"], out["redump_cols"] = col_counts(g_v, np), col_counts(g_b, np), col_counts(g_r, np)
    # 2. s5p_universe.check_alignment, reproduced (counts only)
    al = {"shape_equal": g_v.shape == g_b.shape}
    for key in ("MCreco", "pass_reco", "pass_truth", "measured"):
        al[f"{key}_equal"] = bool(key in b.files and key in v.files and np.array_equal(np.asarray(b[key]), np.asarray(v[key])))
    if al["shape_equal"]:
        differ = g_b != g_v
        sent = np.any(np.isnan(g_b), axis=1) & np.any(g_v < -9000, axis=1)
        al["sentinel_rows"] = int(sent.sum())
        al["sentinel_idx_sha256"] = idx_sha(sent, np)
        al["differ_outside_sentinel_rows"] = int(np.sum(np.any(differ, axis=1) & ~sent))
        al["differ_outside_sentinel_per_col"] = [int(np.sum(differ[:, c] & ~sent)) for c in range(g_v.shape[1])]
        al["check_alignment_would_pass_mcgen"] = al["differ_outside_sentinel_rows"] == 0 and al["sentinel_rows"] == 2801
    out["alignment_v2_bank"] = al
    # 3. the redump overlap, per candidate mask
    masks = {f"col{c}_eq_minus9999": g_v[:, c] == np.float32(SENTINEL) for c in range(g_v.shape[1])}
    masks["any_lt_minus9000"] = np.any(g_v < -9000, axis=1)
    ov = {}
    for name, m in masks.items():
        e = {"count": int(m.sum()), "idx_sha256": idx_sha(m, np), "rows_left": int(g_v.shape[0] - m.sum())}
        if e["rows_left"] == g_r.shape[0]:
            keep = ~m
            for key in ("MCreco", "pass_reco", "pass_truth"):
                e[f"{key}_equal_in_order"] = bool(np.array_equal(np.asarray(v[key])[keep], np.asarray(r[key])))
            d = g_v[keep] != g_r
            e["mcgen_differ_per_col"] = [int(np.sum(d[:, c])) for c in range(g_v.shape[1])]
        ov[name] = e
    out["redump_overlap"] = ov
    return out


def main():
    import numpy as np
    prot = protected_paths()
    if hashlib.sha256(PROTECTED.encode()).hexdigest() != PROTECTED_SHA256 or len(prot) != 36:
        print(json.dumps({"refused": "the embedded protected list is not binding 3's (sha or count)"}))
        return 3
    bad = [(k, p, q, relation(p, q)) for k, p in INPUTS.items() for q in prot if relation(p, q)]
    if bad:
        print(json.dumps({"refused": "an input is related to a protected path", "relations": bad}))
        return 3
    rec, z, fds, fobjs = {"inputs": {}}, {}, [], []
    try:
        for k, p in INPUTS.items():
            fd, before = open_noatime(p)
            fds.append(fd)
            rec["inputs"][k] = {"path": p, "before": before}
            fobjs.append(os.fdopen(os.dup(fd), "rb"))
            z[k] = np.load(fobjs[-1], allow_pickle=False)
        rec["result"] = measure(z, np)
    finally:
        for f in list(z.values()) + fobjs:
            f.close()
        for fd in fds:
            os.close(fd)
    moved = []
    for k, p in INPUTS.items():
        after = ident(os.lstat(p))
        rec["inputs"][k]["after"] = after
        if after != rec["inputs"][k]["before"]:
            moved.append(k)
    rec["changed_during_read"] = moved
    print(json.dumps(rec, sort_keys=True))
    return 4 if moved else 0


if __name__ == "__main__":
    sys.exit(main())
