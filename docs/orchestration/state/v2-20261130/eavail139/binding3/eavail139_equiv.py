#!/usr/bin/env python3
"""EAVAIL139 binding 3: one equivalence control unit (binding 3 section 1b; the director, 2026-12-04, replacing O4).

For one member of a dump family it compares the PATCH of the existing 135 dump (eavail139_patch.py npz) with a FRESH
re-dump at 139.57 through the D4 collector option (nn_dump_inputs.py --eavail-pion-mass-mev 139.57) of the same 135
source omnifile. The criteria are fixed in the binding before submit:

  E1  truth E_avail (MCgen[:, 2 + k_eavail]) differs by at most 1 float32 ulp per row; the count of differing rows is
      recorded;
  E2  every other shared array is bitwise equal (provenance keys excepted: the patch's eavail139_source_sha256; both
      must carry eavail_pion_mass_mev = 139.57);
  E3  denom_nd: the truth-denominator events are re-read from the source omnifile through BOTH paths (the patch tool's
      read_denom + shifted32, and the D4 collector collect_truth_denom_nd(eavail_pion=(135, 139.57))). Each path's
      histogram must equal its stored denom_nd bitwise, and EVERY event whose E_avail bin differs between the paths must
      have its E_avail within 1 float32 ulp of the edge it crossed. A move the ulp does not explain is a FAILURE.

stdout: one JSON object with atime_changed (the driver's contract), verdict PASS/FAIL and the counts. The receipt
(--out) carries the per-criterion detail and the reads. Exit 0 = PASS, 3 = FAIL, 2 = refused (usage, pins, a missing
key, a shape mismatch).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np

SCHEMA = "eavail139-equiv/1"
PROVENANCE = ("eavail139_source_sha256",)
MASS_KEY = "eavail_pion_mass_mev"


class Refused(Exception):
    pass


def ulp32(x):
    """The float32 spacing at |x| (np.spacing of the float32 value), as float64."""
    return np.abs(np.spacing(np.asarray(x, np.float32))).astype(np.float64)


def compare_eavail(a, b):
    """E1: per-row |a - b| <= 1 float32 ulp (of the larger magnitude). NaN == NaN. Returns (ok, n_differ, worst)."""
    a = np.asarray(a, np.float32); b = np.asarray(b, np.float32)
    if a.shape != b.shape:
        raise Refused(f"E1: shapes {a.shape} and {b.shape}")
    both_nan = np.isnan(a) & np.isnan(b)
    diff = np.abs(a.astype(np.float64) - b.astype(np.float64))
    tol = np.maximum(ulp32(a), ulp32(b))
    bad = ~both_nan & ~(diff <= tol)
    differ = ~both_nan & (diff > 0)
    worst = float(np.max(np.where(both_nan, 0.0, diff / np.where(tol > 0, tol, 1.0)))) if a.size else 0.0
    return (not bool(bad.any())), int(differ.sum()), worst


ROW_KEYS = ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco")


SENTINEL = -9999.0
KI76_SENTINELS = 2801                         # KNOWN_ISSUES 76: the legacy rows A1 kept (32,849,103 - 32,846,302)


def align_sentinels(zp, zd, k_col, expect=KI76_SENTINELS):
    """The 5D CV unit ONLY (binding 3 section 1b; the director, 2026-12-04): binding 1's A1 patch ran with --rows legacy,
    which keeps the -9999 truth-sentinel rows (KNOWN_ISSUES 76), while a fresh D4 re-dump uses today's collector, which
    drops them. Guards:
      1. the mask is defined BY VALUE: rows of the patch whose truth E_avail (MCgen[:, k_col]) equals -9999; the re-dump
         must contain ZERO such rows; the aligned-out count must be exactly `expect` (2,801);
      2. ORDER IS PRESERVED: the patch's non-sentinel rows are kept in their original order (a boolean mask: no sort,
         no join on keys), so E2's bitwise equality on the row arrays is also the proof that the rows line up.
    Anything else refuses. Returns (zp_aligned, n_sentinel)."""
    ep = np.asarray(zp["MCgen"])[:, k_col]
    ed = np.asarray(zd["MCgen"])[:, k_col]
    sent = ep == np.float32(SENTINEL)
    if int(np.sum(ed == np.float32(SENTINEL))) != 0:
        raise Refused(f"the re-dump has {int(np.sum(ed == np.float32(SENTINEL)))} sentinel rows; it must have none")
    if int(sent.sum()) != expect:
        raise Refused(f"the patch has {int(sent.sum())} sentinel rows (by value), not the expected {expect}")
    if ep.shape[0] - int(sent.sum()) != ed.shape[0]:
        raise Refused(f"row counts {ep.shape[0]} (patch) - {int(sent.sum())} sentinel != {ed.shape[0]} (re-dump)")
    out = dict(zp)
    for k in ROW_KEYS:
        out[k] = np.asarray(zp[k])[~sent]                          # order-preserving
    return out, int(sent.sum())


def compare_others(zp, zd, k_col):
    """E2: every shared array bitwise equal, except the E_avail column of MCgen (E1) and provenance."""
    kp, kd = set(zp) - set(PROVENANCE), set(zd) - set(PROVENANCE)
    if kp != kd:
        raise Refused(f"E2: key sets differ: only patch {sorted(kp - kd)}, only re-dump {sorted(kd - kp)}")
    for z, who in ((zp, "patch"), (zd, "re-dump")):
        if MASS_KEY not in z or float(np.asarray(z[MASS_KEY])) != 139.57:
            raise Refused(f"E2: the {who} does not carry {MASS_KEY} = 139.57")
    differ = []
    for k in sorted(kp):
        if k in ("denom_nd",):
            continue                                     # E3
        a, b = np.asarray(zp[k]), np.asarray(zd[k])
        if k == "MCgen":
            if a.shape != b.shape:
                differ.append(k); continue
            keep = [j for j in range(a.shape[1]) if j != k_col]
            if not np.array_equal(a[:, keep], b[:, keep]):
                differ.append("MCgen[other columns]")
            continue
        if a.dtype == object or b.dtype == object:
            if a.tolist() != b.tolist():
                differ.append(k)
        elif a.shape != b.shape or a.dtype != b.dtype or a.tobytes() != b.tobytes():
            differ.append(k)
    return (not differ), differ


def bin_moves(e_p, e_d, edges):
    """E3: events whose E_avail bin differs between the paths, and whether every move is within 1 ulp of the edge it
    crossed. Bins by np.histogramdd's rule (searchsorted right, last edge inclusive). Returns (ok, n_moved, n_bad)."""
    e_p = np.asarray(e_p, np.float64); e_d = np.asarray(e_d, np.float64); edges = np.asarray(edges, np.float64)
    if e_p.shape != e_d.shape:
        raise Refused(f"E3: shapes {e_p.shape} and {e_d.shape}")

    def idx(e):
        k = np.searchsorted(edges, e, side="right") - 1
        return np.where(e == edges[-1], len(edges) - 2, k)
    ip, idd = idx(e_p), idx(e_d)
    moved = ip != idd
    if not moved.any():
        return True, 0, 0
    lo = np.minimum(ip[moved], idd[moved])
    crossed = edges[np.clip(lo + 1, 0, len(edges) - 1)]           # the edge between the two bins
    tol = ulp32(crossed)
    near = (np.abs(e_p[moved] - crossed) <= tol) | (np.abs(e_d[moved] - crossed) <= tol)
    gap_ok = np.abs(ip[moved] - idd[moved]) == 1                    # one edge crossed, not several
    good = near & gap_ok
    return bool(good.all()), int(moved.sum()), int((~good).sum())


def verdict(e1, e2, e3):
    return "PASS" if (e1[0] and e2[0] and e3["ok"]) else "FAIL"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def patch_module():
    """The deploy's patch tool (EAV139_ND, set by the job), imported once."""
    sys.path.insert(0, os.environ["EAV139_ND"])
    sys.path.insert(0, os.path.join(os.path.dirname(os.environ["EAV139_ND"]), "2d-unfolding"))
    import eavail139_patch as pt
    return pt


def load_fence(protected_list, inputs, outputs):
    """read b3-p-r1 BLOCKER 1: the patch tool's ROOT reader (source -> open_source -> fence_input) refuses unless the
    protected-path fence is loaded in THIS process, so the equivalence tool loads it from cov2d's list, with the ROOT
    input, both npz inputs and the receipt fenced, before it reads anything."""
    pt = patch_module()
    pt.refuse_protected(pt.load_protected(protected_list), outputs=outputs, inputs=inputs)
    return pt


def denominators_both_paths(omnifile, edges, extras_names):
    """Re-read mc_truth_denom through the patch tool's reader and through the D4 collector. Runs on NERSC (ROOT); the
    fence is loaded first (load_fence)."""
    pt = patch_module()
    import unfold_2d_omnifold_unbinned as u2d
    import unfold_nd_omnifold_unbinned as und
    extras = [dict(und.EXTRA_AXES[n], name=n) for n in extras_names]
    k = extras_names.index("eavail")
    pt_lo, pt_hi, pz_lo, pz_hi = edges[0][0], edges[0][-1], edges[1][0], edges[1][-1]
    with pt.source(omnifile) as f:
        _, _, pot_scale = u2d.get_pot_scales(f)
        td = pt.read_denom(f.Get("mc_truth_denom"), extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und)
        e_p, _ = pt.shifted32(td["eavail_raw"], td["npip"], "truth_denom")
        d4 = und.collect_truth_denom_nd(f.Get("mc_truth_denom"), extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale,
                                        use_weights=True, eavail_pion=(135.0, 139.57))
    ex_p = list(td["extras"]); ex_p[k] = e_p
    h_p, _ = und.histnd([td["pt"], td["pz"]] + ex_p, td["w"], edges)
    h_d, _ = und.histnd([d4["pt"], d4["pz"]] + d4["extras"], d4["w"], edges)
    return np.asarray(e_p), np.asarray(d4["extras"][k]), h_p, h_d, pt.READS


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--patched", required=True)
    ap.add_argument("--patched-sha256", required=True)
    ap.add_argument("--redump", required=True)
    ap.add_argument("--redump-sha256", required=True)
    ap.add_argument("--omnifile", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--protected-list", required=True, help="cov2d's protected paths (the patch tool's fence)")
    ap.add_argument("--align-sentinels", action="store_true", help="the 5D CV unit only (legacy -9999 rows, KI 76)")
    a = ap.parse_args(argv)
    t0 = time.time()
    try:
        if os.path.lexists(a.out):
            raise Refused(f"the receipt {a.out} exists")
        load_fence(a.protected_list, inputs=[a.omnifile, a.patched, a.redump], outputs=[a.out])
        for path, want in ((a.patched, a.patched_sha256), (a.redump, a.redump_sha256)):
            if sha256(path) != want:
                raise Refused(f"{path} is not at its pinned sha256 {want}")
        zp = dict(np.load(a.patched, allow_pickle=True)); zd = dict(np.load(a.redump, allow_pickle=True))
        names = [str(x) for x in np.asarray(zp["axes"]).tolist()]
        k = names.index("eavail")
        zp, n_sent = align_sentinels(zp, zd, 2 + k) if a.align_sentinels else (zp, 0)
        e1 = compare_eavail(np.asarray(zp["MCgen"])[:, 2 + k], np.asarray(zd["MCgen"])[:, 2 + k])
        e2 = compare_others(zp, zd, 2 + k)
        edges = [np.asarray(zp[f"edges_{i}"], float) for i in range(int(zp["nedges"]))]
        e_p, e_d, h_p, h_d, reads = denominators_both_paths(a.omnifile, edges, names)
        stored_ok = (np.array_equal(h_p, np.asarray(zp["denom_nd"])) and np.array_equal(h_d, np.asarray(zd["denom_nd"])))
        ok3, n_moved, n_bad = bin_moves(e_p, e_d, edges[2 + k])
        e3 = {"ok": ok3 and stored_ok, "stored_hist_reproduced": stored_ok, "moved_events": n_moved,
              "unexplained_moves": n_bad}
    except Exception as e:                    # a refusal of the patch tool's (PatchRefused) included: never a traceback
        print(json.dumps({"refused": f"{type(e).__name__}: {e}", "atime_changed": []}))
        return 2
    v = verdict(e1, e2, e3)
    body = {"schema": SCHEMA, "verdict": v, "patched": a.patched, "redump": a.redump, "omnifile": a.omnifile,
            "sentinel_rows_aligned_out": n_sent,
            "E1": {"ok": e1[0], "rows_differing": e1[1], "worst_in_ulp": e1[2]},
            "E2": {"ok": e2[0], "arrays_differing": e2[1]}, "E3": e3, "reads": reads,
            "atime_changed": [r["path"] for r in reads if r.get("atime_changed")],
            "code_sha256": sha256(os.path.abspath(__file__)), "seconds": round(time.time() - t0, 1)}
    fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(body, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"verdict": v, "out": a.out, "atime_changed": body["atime_changed"],
                      "E1_rows_differing": e1[1], "E3_moved": e3["moved_events"], "E3_unexplained": e3["unexplained_moves"]}))
    return 0 if v == "PASS" else 3


if __name__ == "__main__":
    sys.exit(main())
