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
import contextlib
import ctypes
import hashlib
import io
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


def ordered32(x):
    """read b3-p-r1: float32 values as ordered integers (the bit pattern, sign-folded), so the distance between two
    values is the number of representable float32 steps between them; -0.0 and +0.0 are the same point."""
    u = np.ascontiguousarray(np.asarray(x, np.float32)).view(np.uint32).astype(np.int64)
    return np.where(u & 0x80000000, -(u & 0x7FFFFFFF), u)


def ulp_distance(a, b):
    return np.abs(ordered32(a) - ordered32(b))


def compare_eavail(a, b):
    """E1: per row, at most ONE representable float32 step apart (integer ulp distance; read b3-p-r1: the spacing
    test overflowed at float32 max and let two steps pass below 1.0). NaN == NaN, NaN vs a number fails.
    Returns (ok, n_differ, worst steps)."""
    a = np.asarray(a, np.float32); b = np.asarray(b, np.float32)
    if a.shape != b.shape:
        raise Refused(f"E1: shapes {a.shape} and {b.shape}")
    both_nan = np.isnan(a) & np.isnan(b)
    one_nan = np.isnan(a) ^ np.isnan(b)
    dist = np.where(both_nan | one_nan, 0, ulp_distance(a, b))
    inf_moved = (np.isinf(a) | np.isinf(b)) & (a != b)       # read b3-p-r2: max vs inf is adjacent but an overflow
    bad = one_nan | inf_moved | (dist > 1)
    differ = one_nan | inf_moved | (dist > 0)
    worst = int(dist.max()) if a.size else 0
    return (not bool(bad.any())), int(differ.sum()), worst


ROW_KEYS = ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco")


SENTINEL_BELOW = -9000.0                     # KNOWN_ISSUES 76's truth sentinel is -9999 in q3 or W (P rev 2)
KI76_SENTINELS = 2801                         # KNOWN_ISSUES 76: the legacy rows A1 kept (32,849,103 - 32,846,302)
# P rev 2: the sha256 of A1's sentinel row indices (np.flatnonzero(mask) as '<i8'), from the cv read
# (receipts/cvread-20261206/cvread.json, result.redump_overlap.any_lt_minus9000.idx_sha256; a test re-reads it)
KI76_IDX_SHA256 = "18df856acb5d22aa4139b6c6dc3b5e8833aec850d1a5b3d3b057a056c060c972"


def sentinel_mask(mcgen):
    """P rev 2 (job 62727334's cv STOP; the cv read, 2026-12-06): a legacy row is one whose truth coordinates hold the
    sentinel in ANY column. The read found it in q3 (1,327 rows) and W (1,474 rows), never in truth E_avail, so the
    rev-1 mask on the E_avail column counted 0."""
    return np.any(np.asarray(mcgen) < np.float32(SENTINEL_BELOW), axis=1)


def idx_sha256(mask):
    return hashlib.sha256(np.flatnonzero(mask).astype("<i8").tobytes()).hexdigest()


def align_sentinels(zp, zd, expect=KI76_SENTINELS, expect_idx=KI76_IDX_SHA256):
    """The 5D CV unit ONLY (binding 3 section 1b; the director, 2026-12-04; the mask revised in P rev 2): binding 1's A1
    patch ran with --rows legacy, which keeps the truth-sentinel rows (KNOWN_ISSUES 76), while a fresh D4 re-dump uses
    today's collector, which drops them. Guards:
      1. the mask is defined BY VALUE: rows of the patch with any truth coordinate (MCgen) below -9000; the re-dump
         must contain ZERO such rows; the aligned-out count must be exactly `expect` (2,801) and the rows' index digest
         exactly `expect_idx` (the cv read's);
      2. ORDER IS PRESERVED: the patch's non-sentinel rows are kept in their original order (a boolean mask: no sort,
         no join on keys), so E2's bitwise equality on the row arrays is also the proof that the rows line up.
    Anything else refuses. Returns (zp_aligned, n_sentinel)."""
    sent = sentinel_mask(zp["MCgen"])
    n_red = int(sentinel_mask(zd["MCgen"]).sum())
    if n_red != 0:
        raise Refused(f"the re-dump has {n_red} sentinel rows; it must have none")
    if int(sent.sum()) != expect:
        raise Refused(f"the patch has {int(sent.sum())} sentinel rows (by value), not the expected {expect}")
    if idx_sha256(sent) != expect_idx:
        raise Refused(f"the patch's sentinel row indices hash to {idx_sha256(sent)}, not the cv read's {expect_idx}")
    n_p, n_d = np.asarray(zp["MCgen"]).shape[0], np.asarray(zd["MCgen"]).shape[0]
    if n_p - int(sent.sum()) != n_d:
        raise Refused(f"row counts {n_p} (patch) - {int(sent.sum())} sentinel != {n_d} (re-dump)")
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
        if a.shape != b.shape or a.dtype != b.dtype:                # read b3-p-r1: dtypes exactly (object != unicode)
            differ.append(k); continue
        if k == "MCgen":
            keep = [j for j in range(a.shape[1]) if j != k_col]
            if np.ascontiguousarray(a[:, keep]).tobytes() != np.ascontiguousarray(b[:, keep]).tobytes():
                differ.append("MCgen[other columns]")                 # BYTES: -0.0 vs +0.0 differs, equal NaNs agree
            continue
        if a.dtype == object:
            if [(type(x), x) for x in a.ravel().tolist()] != [(type(x), x) for x in b.ravel().tolist()]:
                differ.append(k)
        elif a.tobytes() != b.tobytes():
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
    # read b3-p-r1: BOTH values within one float32 step of the crossed edge (a value far from it, with the other
    # exactly on it, is no rounding move)
    near = (ulp_distance(e_p[moved], crossed) <= 1) & (ulp_distance(e_d[moved], crossed) <= 1)
    gap_ok = np.abs(ip[moved] - idd[moved]) == 1                    # one edge crossed, not several
    good = near & gap_ok
    return bool(good.all()), int(moved.sum()), int((~good).sum())


def stored_reproduced(h, stored):
    """read b3-p-r2: the recomputed histogram is the stored one bit for bit (dtype, shape and bytes: +0.0 != -0.0)"""
    h, stored = np.asarray(h), np.asarray(stored)
    return h.dtype == stored.dtype and h.shape == stored.shape and h.tobytes() == stored.tobytes()


def e3_result(moves, h_p, h_d, zp, zd, other_differ):
    """E3 as recorded: the moves are explained, both stored histograms are reproduced, and no other coordinate or
    weight differs between the paths (read b3-p-r2: a pure function, so each clause has a test)."""
    ok3, n_moved, n_bad = moves
    stored_ok = stored_reproduced(h_p, zp["denom_nd"]) and stored_reproduced(h_d, zd["denom_nd"])
    return {"ok": bool(ok3 and stored_ok and not other_differ), "stored_hist_reproduced": stored_ok,
            "moved_events": n_moved, "unexplained_moves": n_bad, "other_coordinates_differing": other_differ}


def coords_differing(td, d4, extras_names, k):
    """read b3-p-r1/r3: every coordinate other than E_avail (index k of the extras), and the weights, must be the same
    events in both paths; returns the names that differ (a pT or q3 move is otherwise invisible to E3's count)."""
    others = [("pt", td["pt"], d4["pt"]), ("pz", td["pz"], d4["pz"]), ("w", td["w"], d4["w"])] + \
        [(extras_names[j], td["extras"][j], d4["extras"][j]) for j in range(len(extras_names)) if j != k]
    return [n for n, x, y in others if not np.array_equal(np.asarray(x, np.float64), np.asarray(y, np.float64))]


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


def load_pinned(pt, path, want):
    """read b3-p-r1: ONE O_NOATIME read (the patch tool's read_noatime, recorded in its READS), hashed and loaded from
    the same bytes, so the file checked against its pin is the file loaded."""
    buf = io.BytesIO()
    got = pt.read_noatime(path, sink=buf.write)
    if got != want:
        raise Refused(f"{path} is {got}, not its pinned sha256 {want}")
    buf.seek(0)
    return dict(np.load(buf, allow_pickle=True))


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
    # read b3-p-r1: every OTHER coordinate and the weights must be the same events in both paths (a move in pT or q3
    # would otherwise be invisible to E3's E_avail move count)
    same_events = coords_differing(td, d4, extras_names, k)
    return np.asarray(e_p), np.asarray(d4["extras"][k]), h_p, h_d, pt.READS, same_events


@contextlib.contextmanager
def stdout_to_stderr():
    """P rev 2 (job 62727334): stdout carries exactly one JSON object, the driver's contract. While the unit works,
    everything else bound for stdout goes to stderr, at the Python level AND at fd 1: the shared collectors' [INFO]
    lines (collect_truth_denom_nd prints one for a lateral universe) and any C-level output (ROOT). Before fd 1 is
    restored, the Python stdout buffers (the entry sys.stdout and sys.__stdout__) and the C stdio buffers are flushed,
    so they drain to stderr. (Read p-rev2-r1: unsynced C++ streams and output after main returns are not covered; a
    stray line there makes the driver's strict parse STOP, which fails closed.)"""
    entry = sys.stdout
    entry.flush()
    saved = os.dup(1)
    try:
        os.dup2(2, 1)
        with contextlib.redirect_stdout(sys.stderr):
            yield
    finally:
        try:
            for s in (entry, sys.__stdout__):
                if s is not None:
                    s.flush()
            sys.stderr.flush()
            ctypes.CDLL(None).fflush(None)
        finally:
            os.dup2(saved, 1)
            os.close(saved)


def refusal_atime_moved():
    """the reads (through the patch tool's guard, if it was loaded) whose atime moved before a refusal"""
    pt = sys.modules.get("eavail139_patch")
    return [r["path"] for r in getattr(pt, "READS", []) if r.get("atime_changed")]


def main(argv=None) -> int:
    with stdout_to_stderr():
        rc, line = _main(argv)
    print(line)                                      # the one stdout line, after fd 1 is restored
    if rc == 3:
        # P rev 3 (read p3-r1): on a FAIL the driver's STOP line quotes stderr's last three lines whenever stderr is
        # non-empty, so the summary (E2's arrays included) is repeated as stderr's LAST line, after the guard's drain
        sys.stdout.flush()
        print(f"[FAIL] {line}", file=sys.stderr, flush=True)
    return rc


def _main(argv):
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
        pt = load_fence(a.protected_list, inputs=[a.omnifile, a.patched, a.redump], outputs=[a.out])
        zp = load_pinned(pt, a.patched, a.patched_sha256)
        zd = load_pinned(pt, a.redump, a.redump_sha256)
        names = [str(x) for x in np.asarray(zp["axes"]).tolist()]
        k = names.index("eavail")
        zp, n_sent = align_sentinels(zp, zd) if a.align_sentinels else (zp, 0)
        e1 = compare_eavail(np.asarray(zp["MCgen"])[:, 2 + k], np.asarray(zd["MCgen"])[:, 2 + k])
        e2 = compare_others(zp, zd, 2 + k)
        edges = [np.asarray(zp[f"edges_{i}"], float) for i in range(int(zp["nedges"]))]
        e_p, e_d, h_p, h_d, reads, other_differ = denominators_both_paths(a.omnifile, edges, names)
        e3 = e3_result(bin_moves(e_p, e_d, edges[2 + k]), h_p, h_d, zp, zd, other_differ)
    except Exception as e:                    # a refusal of the patch tool's (PatchRefused) included: never a traceback
        # read p-rev2-r1: a refusal after a read keeps that read's atime evidence. The [ATIME] line on stderr is the
        # driver's incident route (it STOPs on it), and the [REFUSED] line ends the stderr tail the STOP line quotes.
        moved = refusal_atime_moved()
        print(f"[REFUSED] {type(e).__name__}: {e}", file=sys.stderr)
        if moved:
            print(f"[ATIME] atime changed during these reads (report to cov2d): {moved}", file=sys.stderr)
        return 2, json.dumps({"refused": f"{type(e).__name__}: {e}", "atime_changed": moved})
    v = verdict(e1, e2, e3)
    body = {"schema": SCHEMA, "verdict": v, "patched": a.patched, "redump": a.redump, "omnifile": a.omnifile,
            "sentinel_rows_aligned_out": n_sent,
            "E1": {"ok": e1[0], "rows_differing": e1[1], "worst_ulp_steps": e1[2]},
            "E2": {"ok": e2[0], "arrays_differing": e2[1]}, "E3": e3, "reads": reads,
            "atime_changed": [r["path"] for r in reads if r.get("atime_changed")],
            "code_sha256": sha256(os.path.abspath(__file__)), "seconds": round(time.time() - t0, 1)}
    fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(body, indent=1, sort_keys=True) + "\n")
    return (0 if v == "PASS" else 3), json.dumps({"verdict": v, "out": a.out, "atime_changed": body["atime_changed"],
                                                  "E1_rows_differing": e1[1], "E2_arrays_differing": e2[1],
                                                  "E3_moved": e3["moved_events"],
                                                  "E3_unexplained": e3["unexplained_moves"]})


if __name__ == "__main__":
    sys.exit(main())
