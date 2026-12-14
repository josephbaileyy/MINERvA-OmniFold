#!/usr/bin/env python3
"""The POT_Total discriminating read (spec POT-TOTAL-SPEC.txt, sha256 d8182039..., approved; route R2: a direct ROOT
open of each data anatuple on a compute node, DIR-RULING-POTREAD-ROUTE-20261214). Runs inside the job only.

For every path in the readset (1818 rows, path<TAB>read_mode), in readset order: open it, read the Meta tree only,
and sum POT_Used and POT_Total over its entries in double precision. This is the loop in
q2-opendata-20261014/triage/scripts/probe.py lines 17-25, which reproduced production's 1A dataPOTUsed to 3e-16
relative (agg_full.json 8.972756120489265e19 vs potcheck.json 8.972756120489268e19). No event tree is read.

The verdict follows the spec's frozen rule, in this order:
  1. self-check: each playlist's U equals the bound expected value (expected-u.json, copied from potcheck.json at M
     by fill_potread_pins.py) to <= 1e-12 relative, and every file opened with a Meta tree holding POT_Used. Else
     STOP: no T is reported anywhere (the TSV's POT_Total column is '-', the summary has no T).
  2. UNDETERMINED if any file's Meta lacks POT_Total (count and paths reported).
  3. SUPPORTED if |T - 1.061e21| <= 5e17, else REFUTED. Either way T, T/U and per-playlist T/U are reported.
The rule tests consistency with the printed number only.

Run: python -I -B pot_meta_sum.py --readset <tsv> --expected <json> --out <new dir> [--workers N]
Writes <out>/potread.tsv and <out>/potread-summary.json (the out dir must not exist). Exit 0 for SUPPORTED or
REFUTED, 3 for UNDETERMINED, 4 for STOP, 2 for a usage or input error.
"""
import argparse
import json
import math
import os
import re
import sys

PLAYLISTS = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")
PRINTED = 1.061e21
HALF_UNIT = 5e17
REL_TOL = 1e-12
PATH_RE = re.compile(r"^/pscratch/sd/j/josephrb/minerva/minerva_large_files/Data/Playlist(1[A-P])/[^/\t\n]+\.root$")
N_ROWS = 1818


class InputError(Exception):
    pass


def load_readset(p):
    with open(p, encoding="utf-8", newline="") as fh:
        lines = fh.read().split("\n")
    if lines[-1] == "":
        lines.pop()
    if not lines or lines[0] != "path\tread_mode":
        raise InputError("readset header is not 'path<TAB>read_mode'")
    rows = []
    for i, ln in enumerate(lines[1:], 2):
        f = ln.split("\t")
        if len(f) != 2 or f[1] != "plain":
            raise InputError(f"readset line {i}: not '<path><TAB>plain'")
        m = PATH_RE.match(f[0])
        if not m or m.group(1) not in PLAYLISTS:
            raise InputError(f"readset line {i}: path outside the Data playlists: {f[0]!r}")
        rows.append((f[0], m.group(1)))
    if len(rows) != N_ROWS or len({r[0] for r in rows}) != N_ROWS:
        raise InputError(f"readset has {len(rows)} rows ({len({r[0] for r in rows})} distinct), expected {N_ROWS}")
    return rows


def load_expected(p):
    with open(p, encoding="utf-8") as fh:
        e = json.load(fh)
    if not isinstance(e, dict) or sorted(e) != sorted(PLAYLISTS):
        raise InputError("expected-u.json must map exactly the 12 playlists")
    for k, v in e.items():
        if type(v) is not float or not math.isfinite(v) or v <= 0:
            raise InputError(f"expected U for {k} is not a positive finite float")
    return e


def read_meta(path, root):
    """One file: {'bytes', 'mtime', 'entries', 'used', 'total'} with total None when the branch is absent, or
    {'error': ...}. root is the PyROOT module (a fake in the tests)."""
    try:
        st = os.stat(path)
    except OSError as x:
        return {"error": f"stat: {x.__class__.__name__}"}
    f = root.TFile.Open(path)
    if not f:
        return {"error": "open failed"}
    try:
        if f.IsZombie():
            return {"error": "open failed"}
        meta = f.Get("Meta")
        if not meta:
            return {"error": "no Meta tree"}
        if not meta.GetBranch("POT_Used"):
            return {"error": "Meta has no POT_Used"}
        has_total = bool(meta.GetBranch("POT_Total"))
        n = int(meta.GetEntries())
        used = 0.0
        total = 0.0
        for i in range(n):
            if meta.GetEntry(i) <= 0:
                return {"error": f"Meta entry {i} unreadable"}
            used += float(meta.POT_Used)
            if has_total:
                total += float(meta.POT_Total)
        return {"bytes": st.st_size, "mtime": int(st.st_mtime), "entries": n, "used": used,
                "total": total if has_total else None}
    finally:
        f.Close()


def summarize(rows, results, expected):
    """rows: [(path, playlist)]; results: the read_meta dicts in the same order. Returns (summary, tsv_rows, rc)."""
    if len(results) != len(rows):
        raise InputError("one result per row is required")
    errors = [(p, r["error"]) for (p, _), r in zip(rows, results) if "error" in r]
    no_total = [p for (p, _), r in zip(rows, results) if "error" not in r and r["total"] is None]
    U = {pl: 0.0 for pl in PLAYLISTS}
    T = {pl: 0.0 for pl in PLAYLISTS}
    n = {pl: 0 for pl in PLAYLISTS}
    for (p, pl), r in zip(rows, results):
        n[pl] += 1
        if "error" in r:
            continue
        U[pl] += r["used"]
        if r["total"] is not None:
            T[pl] += r["total"]
    rel = {pl: abs(U[pl] - expected[pl]) / expected[pl] for pl in PLAYLISTS}
    mismatch = sorted(pl for pl in PLAYLISTS if not rel[pl] <= REL_TOL)
    u_sum = math.fsum(U[pl] for pl in PLAYLISTS)
    s = {"rows": len(rows), "files_per_playlist": n, "U": U, "U_total": u_sum,
         "expected_U": expected, "U_rel_diff": rel, "rel_tol": REL_TOL,
         "read_errors": [{"path": p, "error": e} for p, e in errors],
         "self_check": "PASS" if not errors and not mismatch else "FAIL",
         "self_check_mismatch": mismatch, "printed": PRINTED, "half_unit": HALF_UNIT}
    show_t = s["self_check"] == "PASS"
    tsv = []
    for (p, pl), r in zip(rows, results):
        if "error" in r:
            tsv.append([pl, p, "-", "-", "-", "-", "ERROR " + r["error"]])
        else:
            tot = "-" if (r["total"] is None or not show_t) else repr(r["total"])
            tsv.append([pl, p, str(r["bytes"]), str(r["mtime"]), str(r["entries"]), repr(r["used"]), tot])
    if not show_t:
        s["verdict"] = "STOP"
        s["reason"] = "file set or reader differs from production"
        return s, tsv, 4
    if no_total:
        s["verdict"] = "UNDETERMINED"
        s["no_pot_total"] = {"count": len(no_total), "paths": no_total}
        return s, tsv, 3
    t_sum = math.fsum(T[pl] for pl in PLAYLISTS)
    s.update(T=T, T_total=t_sum, T_over_U=t_sum / u_sum,
             T_over_U_per_playlist={pl: T[pl] / U[pl] for pl in PLAYLISTS},
             T_minus_printed=t_sum - PRINTED)
    s["verdict"] = "SUPPORTED" if abs(t_sum - PRINTED) <= HALF_UNIT else "REFUTED"
    return s, tsv, 0


def _one(path):
    import ROOT  # noqa: PLC0415  only on the compute node, in the job's env
    ROOT.gErrorIgnoreLevel = ROOT.kError
    return read_meta(path, ROOT)


def read_all(paths, workers):
    if workers == 1:
        return [_one(p) for p in paths]
    import multiprocessing as mp  # noqa: PLC0415
    with mp.get_context("fork").Pool(workers) as pool:
        return pool.map(_one, paths, chunksize=4)


def main(argv=None, reader=read_all):
    ap = argparse.ArgumentParser()
    ap.add_argument("--readset", required=True)
    ap.add_argument("--expected", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args(argv)
    if not 1 <= a.workers <= 64:
        print("STOP --workers must be 1..64")
        return 2
    try:
        rows = load_readset(a.readset)
        expected = load_expected(a.expected)
        os.mkdir(a.out)
    except (InputError, OSError, ValueError) as x:
        print(f"STOP input: {x}")
        return 2
    results = reader([p for p, _ in rows], a.workers)
    s, tsv, rc = summarize(rows, results, expected)
    with open(os.path.join(a.out, "potread.tsv"), "w", encoding="utf-8") as fh:
        fh.write("playlist\tpath\tbytes\tmtime\tmeta_entries\tPOT_Used\tPOT_Total\n")
        for r in tsv:
            fh.write("\t".join(r) + "\n")
    with open(os.path.join(a.out, "potread-summary.json"), "w", encoding="utf-8") as fh:
        json.dump(s, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"VERDICT {s['verdict']} self_check={s['self_check']} rows={len(rows)} rc={rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
