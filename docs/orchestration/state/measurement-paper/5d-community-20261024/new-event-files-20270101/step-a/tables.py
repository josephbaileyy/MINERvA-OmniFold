#!/usr/bin/env python3
"""From the event program's table file (StepATables.h) to one .npz per event file, and the checks around it.  numpy and uproot, no ROOT.

  tables.py make TABLES.root FILES.tsv VERSION PERIOD OUT LOG PROGRAM_SHA256   one .npz per event file below OUT/A or OUT/step0, one line of JSON each in LOG
  tables.py same TABLES.root ORDINARY.root                      the tables' rows against version 2's ordinary output from the same files
  tables.py times FILES.tsv RECORD                              first call: access and change times of our own files; later calls: are they the same?
  tables.py lists FILES.tsv VERSION PERIOD FOLDER NEWFOLDER     data.txt and mc.txt for the event program
  tables.py columns LOG COLUMNS.json READING.py                 the columns that a run of the event program used: are they all in the slim copies' list?
  tables.py sums OUT FILES.tsv TO                               every table there, none too many; name, bytes, sha256

It says pass or fail and names, never how many events there are: the counts are in LOG and in the tables."""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

CUTS = ["tracker_z", "apothem", "muon_angle", "minos_match", "deadtime", "muon_charge"]
INTS = ["run", "subrun", "event"]


def stop(why):
    print(f"STOP {why}", flush=True)
    raise SystemExit(2)


def listed(files):
    keys = ("name", "version", "sample", "period", "run", "bytes", "path", "use")
    return [{**dict(zip(keys, ln.rstrip("\n").split("\t"))), "row": i} for i, ln in enumerate(open(files))]


def chosen(files, version, period, sample):
    return [r for r in listed(files) if (r["version"], r["period"], r["sample"]) == (version, period, sample)]


def where(r, new):
    """Our own file, or the slim copy of a new one."""
    return r["path"] if r["version"] == "old" else f"{new}/{r['name']}.root"


def lists(files, version, period, to, new):
    for sample in ("data", "mc"):
        rows = chosen(files, version, period, sample)
        if not rows:
            stop(f"no {sample} files for {version} {period}")
        Path(to, f"{sample}.txt").write_text("".join(where(r, new) + "\n" for r in rows))


def table(f, name, files, sample):
    """(columns of each file's rows, exposure) in the order of the list."""
    t, n = f[name], f[name + "_files"].arrays(library="np")
    if [os.path.basename(str(s)) for s in n["source"]] != [os.path.basename(where(r, "")) for r in files]:
        stop(f"{name}: the event program read other files, or in another order")
    end = np.cumsum(n["rows"])
    if t.num_entries != end[-1]:
        stop(f"{name}: {t.num_entries} rows, the files have {end[-1]}")
    for i, e in enumerate(end):
        a = t.arrays(entry_start=int(e - n["rows"][i]), entry_stop=int(e), library="np")
        if not (a.pop("file") == i).all():
            stop(f"{name}: rows of another file")
        yield a, float(n["pot"][i]), int(n["rows"][i])


def agree(a):
    """The cut by cut answers against version 2's own answer, and our volume cut against version 2's."""
    every = np.logical_and.reduce([a["cut_" + c] for c in CUTS])
    for what, x, y in (("all cuts together", every, a["selected"]), ("volume cut", a["cut_tracker_z"] & a["cut_apothem"], a["in_vol_vtx"]), ("MINOS match", a["cut_minos_match"], a["minos_match"])):
        if not np.array_equal(x, y):
            stop(f"{what}: another answer than version 2's in {int((x != y).sum())} rows")


def sound(name, cols, pot):
    """What both comparison programs need (STEP-A-ADDITION-2.md, points 2 and 3)."""
    for k, v in cols.items():
        ok = (np.int64,) if k.split("_", 1)[1] in INTS + ["slice"] else (np.bool_,) if k.startswith(("rec_cut_", "rec_in_vol_")) or k in ("rec_selected", "rec_minos_match", "ref_is_signal") else (np.float64,)
        if v.dtype not in ok:
            stop(f"{name}: column {k} has the type {v.dtype}")
        if k in ("rec_w", "ref_w_truth") and not np.isfinite(v).all():
            stop(f"{name}: a weight in {k} isn't a number")
    if not (np.isfinite(pot) and pot > 0):
        stop(f"{name}: no exposure")
    parts = cols["frag_pot"]
    if len(parts) and abs(pot - parts.sum()) > 1e-4 * parts.sum():      # never true if a part is unknown
        stop(f"{name}: the file's exposure and the sum of its parts differ by more than 1e-4")


def make(root, files, version, period, out, log, program):
    import uproot
    if "_" in period:
        stop(f"a period's name has no _: {period}")
    with uproot.open(root) as f, open(log, "x") as lg:
        for sample in ("mc", "data"):
            rows = chosen(files, version, period, sample)
            refs = table(f, "ref", rows, sample) if sample == "mc" else None
            for r, (rec, pot, n) in zip(rows, table(f, "rec_" + sample, rows, sample), strict=True):
                agree(rec)
                if sample == "mc":
                    ref, pot2, n2 = next(refs)
                    if pot2 != pot:
                        stop(f"{r['name']}: two exposures")
                else:                                             # every gate with a reconstructed event, once, in the order of the file; the files have no list of empty gates
                    ids = np.stack([rec[c] for c in INTS], 1)
                    first = np.sort(np.unique(ids, axis=0, return_index=True)[1]) if len(ids) else np.zeros(0, int)
                    ref, n2 = {c: rec[c][first] for c in INTS}, n
                pairs = np.unique(np.concatenate([np.stack([x["run"], x["subrun"]], 1) for x in (ref, rec)]), axis=0)
                cols = {"frag_run": pairs[:, 0], "frag_subrun": pairs[:, 1], "frag_pot": np.full(len(pairs), np.nan), **{"ref_" + k: v for k, v in ref.items()}, **{"rec_" + k: v for k, v in rec.items()}}
                doubled = {g: int(len(k) - len(np.unique(k, axis=0))) for g, k in (("ref", np.stack([ref[c] for c in INTS], 1)), ("rec", np.stack([rec[c] for c in INTS + ["slice"]], 1)))}
                meta = {"source_name": os.path.basename(r["path"]), "source_bytes": int(r["bytes"]) or os.stat(r["path"]).st_size, "version": version, "sample": sample, "period": period,
                        "rows_read": {"frag": len(pairs), "ref": n2, "rec": n}, "rows_written": {"frag": len(pairs), "ref": len(ref["run"]), "rec": len(rec["run"])}, "doubled_keys": doubled,
                        "nan_counts": {k: int(np.isnan(v).sum()) for k, v in cols.items() if v.dtype == np.float64}, "program_sha256": program, "cuts": ["cut_" + c for c in CUTS]}
                sound(r["name"], cols, pot)
                to = Path(out, r["use"], r["name"] + ".npz")
                with open(to, "xb") as fh:
                    np.savez_compressed(fh, **cols, file_pot=np.float64(pot), meta=np.array(json.dumps(meta, sort_keys=True)))
                odd = sorted(set(pairs[:, 0].tolist()) ^ {int(r["run"])})
                lg.write(json.dumps({"table": r["name"], "file_pot": pot, **meta}, sort_keys=True) + "\n")
                if odd:
                    print(f"NOTE {r['name']}: its rows and its file name don't agree on the runs {odd}")
    print(f"TABLES {version} {period}: all written")


def bits(a, names):
    return np.stack([np.asarray(a[n], np.float64) for n in names], 1).view(np.int64)


def same(tables, ordinary):
    """Version 2's ordinary output drops doubled events and simulated events whose truth tree says something else, and has no numbers of its rows.  So: data and true signal events have to be
    equal row by row; every selected simulated row of version 2 has to be in the table as often as there."""
    import uproot
    with uproot.open(tables) as t, uproot.open(ordinary) as o:
        d, v = t["rec_data"].arrays(library="np"), o["data"].arrays(library="np")
        k = d["selected"]
        if not np.array_equal(bits({n: d[n][k] for n in ("mu_pt", "mu_pz", "eavail", "q3", "w_had")}, ("mu_pt", "mu_pz", "eavail", "q3", "w_had")), bits(v, ["measured", "measured_pz", "measured_eavail", "measured_q3", "measured_W"])):
            stop("data: the selected rows aren't version 2's")
        a, v = t["ref"].arrays(library="np"), o["mc_truth_denom"].arrays(library="np")
        s = np.flatnonzero(a["is_signal"])
        s = s[np.sort(np.unique(np.stack([a[c][s] for c in INTS], 1), axis=0, return_index=True)[1])]
        if not np.array_equal(bits({n: a[n][s] for n in a if n.startswith("true_") or n == "w_truth"}, ("true_pt", "true_pz", "true_eavail", "true_q3", "true_w", "w_truth")),
                              bits(v, ["MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "w_truth"])):
            stop("true events: the signal rows aren't version 2's")
        m, sig, bkg = t["rec_mc"].arrays(library="np"), o["mc_signal_reco"].arrays(library="np"), o["mc_background"].arrays(library="np")
        keep = sig["sim_pass"].astype(bool)
        two = np.concatenate([bits({n: x[keep] for n, x in sig.items() if x.dtype != object}, ["sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W", "w_reco"]),
                              bits(bkg, ["sim_background", "sim_background_pz", "sim_background_eavail", "sim_background_q3", "sim_background_W", "w_bkg"])])
        ours = bits({n: m[n][m["selected"]] for n in ("mu_pt", "mu_pz", "eavail", "q3", "w_had", "w")}, ("mu_pt", "mu_pz", "eavail", "q3", "w_had", "w"))
        u, c = np.unique(np.concatenate([ours, two]), axis=0, return_inverse=True)
        c = c.reshape(-1)
        if not len(two) or (np.bincount(c[len(ours):], minlength=len(u)) > np.bincount(c[:len(ours)], minlength=len(u))).any():
            stop("simulation: a selected row of version 2 isn't in the table")
        if len(ours) > 1.05 * len(two):
            stop("simulation: the table has over 5% more selected rows than version 2")
    print("SAME AS VERSION 2: data and true signal events row by row, every selected simulated event with its weight")


def times(files, record):
    now = {r["path"]: [(s := os.stat(r["path"])).st_atime_ns, s.st_mtime_ns, s.st_size] for r in listed(files) if r["version"] == "old"}
    if not os.path.exists(record):
        Path(record).write_text(json.dumps(now))
        print(f"times of {len(now)} of our event files written down")
        return
    moved = [p for p, t in json.loads(Path(record).read_text()).items() if now[p] != t]
    if moved:
        stop(f"the times of {len(moved)} of our event files moved, the first: {moved[0]}")
    print(f"times of {len(now)} of our event files unchanged")


def columns(log, names, reading):
    import importlib.util
    spec = importlib.util.spec_from_file_location("reading", reading)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    have, got = json.loads(Path(names).read_text()), m.used(Path(log).read_text(errors="replace"))
    for which, (kind, tree) in m.PLACE.items():
        print(f"COLUMNS {which}: {len(got[which])} used in a whole file, not in the slim copies' list: {sorted(got[which] - set(have[kind][tree]))}")


def sums(out, files, to):
    want = {f"{r['use']}/{r['name']}.npz" for r in listed(files)}
    got = {str(p.relative_to(out)) for p in Path(out).rglob("*") if not p.is_dir()}
    if want != got:
        stop(f"tables missing: {sorted(want - got)[:5]}, too many: {sorted(got - want)[:5]}")
    with open(to, "x") as fh:
        for n in sorted(want):
            fh.write(f"{hashlib.sha256(Path(out, n).read_bytes()).hexdigest()}  {os.path.getsize(Path(out, n))}  {n}\n")
    print(f"TABLES COMPLETE: {len(want)}")


if __name__ == "__main__":
    calls = {"make": (make, 7), "same": (same, 2), "times": (times, 2), "lists": (lists, 5), "columns": (columns, 3), "sums": (sums, 3)}
    if len(sys.argv) < 2 or sys.argv[1] not in calls or len(sys.argv) != 2 + calls[sys.argv[1]][1]:
        stop("usage: make | same | times | lists | columns | sums, see the top of this file")
    calls[sys.argv[1]][0](*sys.argv[2:])
