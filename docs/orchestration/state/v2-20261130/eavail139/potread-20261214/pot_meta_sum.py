#!/usr/bin/env python3
"""The POT_Total discriminating read (spec POT-TOTAL-SPEC.txt, sha256 d8182039..., approved; route R2: a direct ROOT
open of each data anatuple on a compute node, DIR-RULING-POTREAD-ROUTE-20261214). Runs inside the job only.

PREFLIGHT, before any ROOT open (read 1, finding 1): every readset path must be its own canonical path (realpath equal
to the path: no link in any component), a regular file by lstat, with one link. The fence on the login compares path
strings, and this makes the string the file: a link into a protected tree or a staged tape-area path fails here. Any refusal
STOPs the run before a single file is opened. Each file's device and inode are recorded, and they are checked again
after its read.
For every path, in readset order: open it, read the Meta tree only, and sum POT_Used and POT_Total over its entries in
double precision. This is the loop in q2-opendata-20261014/triage/scripts/probe.py lines 17-25, which reproduced
production's 1A dataPOTUsed to 3e-16 relative (agg_full.json 8.972756120489265e19 vs potcheck.json
8.972756120489268e19). The checks added (read 1, finding 2): each entry is read by the tree AND by each required
branch with a positive byte count; every value is finite; any exception reading one file is that file's error.
No event tree is read.

The verdict follows the spec's frozen rule, in this order:
  1. self-check: each playlist's U equals the bound expected value (expected-u.json, copied from potcheck.json at M
     by fill_potread_pins.py) to <= 1e-12 relative, and every file passed the preflight and was read with a Meta tree
     holding POT_Used. Else STOP: no T is reported anywhere (the TSV's POT_Total column is '-' on every row, the
     summary has no T key).
  2. UNDETERMINED if any file's Meta lacks the POT_Total branch (count and paths reported).
  3. SUPPORTED if |T - 1.061e21| <= 5e17, else REFUTED. Either way T, T/U and per-playlist T/U are reported.
The rule tests consistency with the printed number only.

Run: python -I -B pot_meta_sum.py --readset <tsv> --expected <json> --out <new dir> [--workers N]
Writes <out>/potread.tsv and <out>/potread-summary.json. They are written into <out>.partial and renamed to <out> only
when both are complete, so <out> never holds one file without the other. Neither <out> nor <out>.partial may exist.
Exit 0 for SUPPORTED or REFUTED, 3 for UNDETERMINED, 4 for STOP, 2 for a usage or input error.
"""
import argparse
import json
import math
import os
import re
import stat
import sys

PLAYLISTS = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")
PRINTED = 1.061e21
HALF_UNIT = 5e17
REL_TOL = 1e-12
PATH_RE = re.compile(r"^/pscratch/sd/j/josephrb/minerva/minerva_large_files/Data/Playlist(1[A-P])/[^/\t\n]+\.root$")
N_ROWS = 1818
POOL_TIMEOUT_S = 1200           # 20 of the job's 30 minutes: setup and preflight take the first minutes, and a lost
                                # worker must fail the run with time left to tear the pool down and log (read 2)


class InputError(Exception):
    pass


def _no_dup(pairs):
    keys = [k for k, _ in pairs]
    if len(set(keys)) != len(keys):
        raise InputError(f"duplicate JSON keys {sorted(k for k in set(keys) if keys.count(k) > 1)}")
    return dict(pairs)


def load_readset(p):
    with open(p, encoding="utf-8", newline="") as fh:
        lines = fh.read().split("\n")
    if lines[-1] == "":
        lines.pop()
    if not lines or lines[0] != "path\tread_mode":
        raise InputError("readset header is not 'path<TAB>read_mode'")
    rows = []
    for i, ln in enumerate(lines[1:], 2):
        if "\x00" in ln:
            raise InputError(f"readset line {i}: holds a NUL byte")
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


def check_expected(e):
    if not isinstance(e, dict) or sorted(e) != sorted(PLAYLISTS):
        raise InputError("expected-u.json must map exactly the 12 playlists")
    for k, v in e.items():
        if type(v) is not float or not math.isfinite(v) or v <= 0:
            raise InputError(f"expected U for {k} is not a positive finite float")
    return e


def load_expected(p):
    with open(p, encoding="utf-8") as fh:
        return check_expected(json.load(fh, object_pairs_hook=_no_dup))


def preflight(path):
    """{'id': (dev, ino)} for a canonical regular file with one link, else {'error': ...}. Nothing is opened."""
    try:
        if os.path.realpath(path) != path:
            return {"error": "preflight: not its own canonical path (a link in a component)"}
        st = os.lstat(path)
    except OSError as x:
        return {"error": f"preflight: {x.__class__.__name__}"}
    if not stat.S_ISREG(st.st_mode):
        return {"error": "preflight: not a regular file"}
    if st.st_nlink != 1:
        return {"error": f"preflight: {st.st_nlink} links"}
    return {"id": (st.st_dev, st.st_ino)}


def read_meta(path, root, ident=None):
    """One file: {'bytes', 'mtime', 'entries', 'used', 'total'} with total None when the POT_Total branch is absent,
    or {'error': ...}. root is the PyROOT module (a fake in the tests). ident, from preflight, must still name the
    file after the read."""
    try:
        r = _read_meta(path, root)
        if "error" not in r and ident is not None:
            st = os.lstat(path)
            if (st.st_dev, st.st_ino) != ident or not stat.S_ISREG(st.st_mode) or os.path.realpath(path) != path:
                return {"error": "the file changed between the preflight and the read"}
        return r
    except Exception as x:          # noqa: BLE001  one file's failure is that file's error: the run STOPs
        return {"error": f"exception {x.__class__.__name__}"}


def _read_meta(path, root):
    st = os.stat(path)
    f = root.TFile.Open(path)
    if not f:
        return {"error": "open failed"}
    try:
        if f.IsZombie():
            return {"error": "open failed"}
        meta = f.Get("Meta")
        if not meta:
            return {"error": "no Meta tree"}
        b_used = meta.GetBranch("POT_Used")
        if not b_used:
            return {"error": "Meta has no POT_Used"}
        b_total = meta.GetBranch("POT_Total")
        n = int(meta.GetEntries())
        for name, b in (("POT_Used", b_used), ("POT_Total", b_total)):
            if b and int(b.GetEntries()) != n:
                return {"error": f"Meta branch {name} has {int(b.GetEntries())} entries, the tree {n}"}
        used = 0.0
        total = 0.0
        for i in range(n):
            if meta.GetEntry(i) <= 0:
                return {"error": f"Meta entry {i} unreadable"}
            if b_used.GetEntry(i) <= 0:
                return {"error": f"Meta entry {i}: POT_Used unreadable"}
            u = float(meta.POT_Used)
            if not math.isfinite(u):
                return {"error": f"Meta entry {i}: POT_Used not finite"}
            used += u
            if b_total:
                if b_total.GetEntry(i) <= 0:
                    return {"error": f"Meta entry {i}: POT_Total unreadable"}
                t = float(meta.POT_Total)
                if not math.isfinite(t):
                    return {"error": f"Meta entry {i}: POT_Total not finite"}
                total += t
        if not (math.isfinite(used) and math.isfinite(total)):
            return {"error": "a sum is not finite"}
        return {"bytes": st.st_size, "mtime": int(st.st_mtime), "entries": n, "used": used,
                "total": total if b_total else None}
    finally:
        f.Close()


def _fsum(xs):
    try:
        return math.fsum(xs)
    except OverflowError:       # an intermediate overflow: the sum is not a number we can classify
        return math.inf


def _j(x):
    """JSON-safe: a non-finite float is written as its repr string (the summary is dumped with allow_nan=False)"""
    return x if math.isfinite(x) else repr(x)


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
    u_sum = _fsum(U[pl] for pl in PLAYLISTS)
    t_sum = _fsum(T[pl] for pl in PLAYLISTS)
    nonfinite = sorted([f"U[{pl}]" for pl in PLAYLISTS if not math.isfinite(U[pl])]
                       + [f"T[{pl}]" for pl in PLAYLISTS if not math.isfinite(T[pl])]
                       + [k for k, v in (("U_total", u_sum), ("T_total", t_sum)) if not math.isfinite(v)])
    s = {"rows": len(rows), "files_per_playlist": n, "U": {pl: _j(U[pl]) for pl in PLAYLISTS}, "U_total": _j(u_sum),
         "expected_U": expected, "U_rel_diff": {pl: _j(rel[pl]) for pl in PLAYLISTS}, "rel_tol": REL_TOL,
         "read_errors": [{"path": p, "error": e} for p, e in errors],
         "self_check": "PASS" if not errors and not mismatch and not nonfinite else "FAIL",
         "self_check_mismatch": mismatch, "nonfinite_sums": nonfinite, "printed": PRINTED, "half_unit": HALF_UNIT}
    show_t = s["self_check"] == "PASS"
    tsv = []
    for (p, pl), r in zip(rows, results):
        if "error" in r:
            tsv.append([pl, p, "-", "-", "-", "-", "-", r["error"]])
        else:
            tot = "-" if (r["total"] is None or not show_t) else repr(r["total"])
            tsv.append([pl, p, str(r["bytes"]), str(r["mtime"]), str(r["entries"]), repr(r["used"]), tot, "-"])
    if not show_t:
        s["verdict"] = "STOP"
        s["reason"] = "file set or reader differs from production"
        return s, tsv, 4
    if no_total:
        s["verdict"] = "UNDETERMINED"
        s["no_pot_total"] = {"count": len(no_total), "paths": no_total}
        return s, tsv, 3
    s.update(T=T, T_total=t_sum, T_over_U=t_sum / u_sum,
             T_over_U_per_playlist={pl: T[pl] / U[pl] for pl in PLAYLISTS},
             T_minus_printed=t_sum - PRINTED)
    s["verdict"] = "SUPPORTED" if abs(t_sum - PRINTED) <= HALF_UNIT else "REFUTED"
    return s, tsv, 0


def _one(job):
    path, ident = job
    try:
        import ROOT  # noqa: PLC0415  only on the compute node, in the job's env
        ROOT.gErrorIgnoreLevel = ROOT.kError
    except Exception as x:          # noqa: BLE001
        return {"error": f"exception {x.__class__.__name__} importing ROOT"}
    return read_meta(path, ROOT, ident)


def read_all(jobs, workers):
    """jobs: [(path, (dev, ino))] -> results in the same order; a lost worker raises (no verdict, rc nonzero)"""
    if workers == 1:
        return [_one(j) for j in jobs]
    import multiprocessing as mp  # noqa: PLC0415
    with mp.get_context("fork").Pool(workers) as pool:
        return pool.map_async(_one, jobs, chunksize=4).get(timeout=POOL_TIMEOUT_S)


def write_out(out, s, tsv):
    part = out + ".partial"
    os.mkdir(part)
    with open(os.path.join(part, "potread.tsv"), "w", encoding="utf-8") as fh:
        fh.write("playlist\tpath\tbytes\tmtime\tmeta_entries\tPOT_Used\tPOT_Total\terror\n")
        for r in tsv:
            fh.write("\t".join(r) + "\n")
    with open(os.path.join(part, "potread-summary.json"), "w", encoding="utf-8") as fh:
        json.dump(s, fh, indent=1, sort_keys=True, allow_nan=False)
        fh.write("\n")
    os.rename(part, out)


def main(argv=None, reader=read_all, pre=preflight):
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
        for d in (a.out, a.out + ".partial"):
            if os.path.lexists(d):
                raise InputError(f"{d} exists")
    except (InputError, OSError, ValueError) as x:
        print(f"STOP input: {x}")
        return 2
    checks = [pre(p) for p, _ in rows]
    if any("error" in c for c in checks):
        results = [c if "error" in c else {"error": "not read (the preflight refused another file)"} for c in checks]
    else:
        results = reader([(p, c["id"]) for (p, _), c in zip(rows, checks)], a.workers)
    s, tsv, rc = summarize(rows, results, expected)
    write_out(a.out, s, tsv)
    print(f"VERDICT {s['verdict']} self_check={s['self_check']} rows={len(rows)} rc={rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
