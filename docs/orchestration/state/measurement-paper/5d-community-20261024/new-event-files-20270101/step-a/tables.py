#!/usr/bin/env python3
"""From the event program's table file (StepATables.h) to one .npz per event file, and the checks around it.  numpy and uproot, no ROOT.

  tables.py make TABLES.root FILES.tsv VERSION PERIOD OUT LOG PROGRAM_SHA256   one .npz per event file below OUT/A or OUT/step0, one line of JSON each in LOG;
                                                                an old file of step 0 without usable exposure gets OUT/../no-exposure/<name>.json instead
  tables.py same TABLES.root ORDINARY.root                      the tables' rows against version 2's ordinary output from the same files
  tables.py times FILES.tsv RECORD                              first call: access and change times of our own files; later calls: are they the same?
  tables.py lists FILES.tsv VERSION PERIOD FOLDER NEWFOLDER     data.txt and mc.txt for the event program
  tables.py columns LOG COLUMNS.json READING.py                 the columns that a run of the event program used: are they all in the slim copies' list?
  tables.py sums OUT FILES.tsv TO                               every table there, or its file in no-exposure, none too many; name, bytes, sha256

make and same: the job keeps their words in a file on scratch, and its log gets only the lines "CODE <word>", which have no digits. So numbers of events stay in LOG, in the tables, and in that file."""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

CUTS = ["tracker_z", "apothem", "muon_angle", "minos_match", "deadtime", "muon_charge"]
INTS = ["run", "subrun", "event"]
NUMBERS = ["vtx_x", "vtx_y", "vtx_z", "ann_x", "ann_y", "ann_z", "mu_pt", "mu_pz", "mu_theta", "recoil", "recoil_tracker", "recoil_ecal", "recoil_hcal", "recoil_nucl", "recoil_od", "recoil_fuzz_tracker",
           "recoil_fuzz_ecal", "eavail", "q3", "w_had"]
TYPES = {"frag_run": np.int64, "frag_subrun": np.int64, "frag_pot": np.float64, **{"ref_" + c: np.int64 for c in INTS}, **{"rec_" + c: np.int64 for c in [*INTS, "slice", "use"]},
         **{"rec_" + c: np.bool_ for c in ["selected", "minos_match", "in_vol_vtx", "in_vol_ann", *("cut_" + c for c in CUTS)]}, **{"rec_" + c: np.float64 for c in NUMBERS}}
MC_TYPES = {"ref_is_signal": np.bool_, **{"ref_" + c: np.float64 for c in ("true_pt", "true_pz", "true_eavail", "true_q3", "true_w", "w_truth")}, "rec_w": np.float64, "rec_w_minos": np.float64}


def stop(why, code=None):
    if code:
        print(f"CODE {code}", flush=True)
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
        stop(f"{name}: the event program read other files, or in another order", "other-files")
    end = np.cumsum(n["rows"])
    if t.num_entries != end[-1]:
        stop(f"{name}: {t.num_entries} rows, the files have {end[-1]}", "number-of-rows")
    for i, e in enumerate(end):
        a = t.arrays(entry_start=int(e - n["rows"][i]), entry_stop=int(e), library="np")
        if not (a.pop("file") == i).all():
            stop(f"{name}: rows of another file", "rows-of-another-file")
        yield a, float(n["pot"][i]), int(n["rows"][i])


def agree(a):
    """The cut by cut answers against version 2's own answer, and our volume cut against version 2's."""
    every = np.logical_and.reduce([a["cut_" + c] for c in CUTS])
    for what, x, y in (("all cuts together", every, a["selected"]), ("volume cut", a["cut_tracker_z"] & a["cut_apothem"], a["in_vol_vtx"]), ("MINOS match", a["cut_minos_match"], a["minos_match"])):
        if not np.array_equal(x, y):
            stop(f"{what}: another answer than version 2's in {int((x != y).sum())} rows", "cuts-differ-from-version-two")


def usable(pot):
    return bool(np.isfinite(pot) and pot > 0)


def sound(name, sample, cols, pot, exposure=True):
    """What both comparison programs need (STEP-A-COUNTING-4.md, section 1): exactly these columns, each group of one length, and a use that fits the selection."""
    want = {**TYPES, **(MC_TYPES if sample == "mc" else {})}
    if set(cols) != set(want):
        stop(f"{name}: missing or unknown columns {sorted(set(cols) ^ set(want))}", "other-columns")
    for g in ("frag_", "ref_", "rec_"):
        if len({np.shape(v) for k, v in cols.items() if k.startswith(g)}) != 1 or np.ndim(cols[g + "run"]) != 1:
            stop(f"{name}: the columns {g} differ in length", "column-length")
    for k, v in cols.items():
        if v.dtype != want[k]:
            stop(f"{name}: column {k} has the type {v.dtype}", "column-type")
        if k in ("rec_w", "ref_w_truth") and not np.isfinite(v).all():
            stop(f"{name}: a weight in {k} isn't a number", "weight-not-a-number")
    use, top = cols["rec_use"], 4 if sample == "mc" else 1
    if not (((use > 0) == cols["rec_selected"]) & (use >= 0) & (use <= top)).all():
        stop(f"{name}: a use that doesn't fit the selection", "use-against-selection")
    if (cols["rec_slice"] < -1).any():      # -1 says that the row lists no slice
        stop(f"{name}: a slice below -1", "slice-below-minus-one")
    if exposure and not usable(pot):
        stop(f"{name}: no exposure", "no-exposure")
    parts = cols["frag_pot"]
    if len(parts) and abs(pot - parts.sum()) > 1e-4 * parts.sum():      # never true if a part is unknown
        stop(f"{name}: the file's exposure and the sum of its parts differ by more than 1e-4", "exposure-of-the-parts")


def make(root, files, version, period, out, log, program):
    import uproot
    if "_" in period:
        stop(f"a period's name has no _: {period}", "period-name")
    with uproot.open(root) as f, open(log, "x") as lg:
        for sample in ("mc", "data"):
            rows = chosen(files, version, period, sample)
            refs = table(f, "ref", rows, sample) if sample == "mc" else None
            for r, (rec, pot, n) in zip(rows, table(f, "rec_" + sample, rows, sample), strict=True):
                agree(rec)
                if sample == "mc":
                    ref, pot2, n2 = next(refs)
                    if pot2 != pot:
                        stop(f"{r['name']}: two exposures", "two-exposures")
                else:                                             # every gate with a reconstructed event, once, in the order of the file; the files have no list of empty gates
                    ids = np.stack([rec[c] for c in INTS], 1)
                    first = np.sort(np.unique(ids, axis=0, return_index=True)[1]) if len(ids) else np.zeros(0, int)
                    ref, n2 = {c: rec[c][first] for c in INTS}, len(first)      # the list of gates is made from the rows here, so this number can't show a loss; the check on rec does
                pairs = np.unique(np.concatenate([np.stack([x["run"], x["subrun"]], 1) for x in (ref, rec)]), axis=0)
                cols = {"frag_run": pairs[:, 0], "frag_subrun": pairs[:, 1], "frag_pot": np.full(len(pairs), np.nan), **{"ref_" + k: v for k, v in ref.items()}, **{"rec_" + k: v for k, v in rec.items()}}
                doubled = {g: int(len(k) - len(np.unique(k, axis=0))) for g, k in (("ref", np.stack([ref[c] for c in INTS], 1)), ("rec", np.stack([rec[c] for c in INTS + ["slice"]], 1)))}
                meta = {"source_name": os.path.basename(r["path"]), "source_bytes": int(r["bytes"]) or os.stat(r["path"]).st_size, "version": version, "sample": sample, "period": period,
                        "rows_read": {"frag": len(pairs), "ref": n2, "rec": n}, "rows_written": {"frag": len(pairs), "ref": len(ref["run"]), "rec": len(rec["run"])},
                        "nan_counts": {k: int(np.isnan(v).sum()) for k, v in cols.items() if v.dtype == np.float64}, "program_sha256": program, "cuts": CUTS}
                named = (version, sample, r["use"]) == ("old", "data", "step0") and not usable(pot)      # such a run goes out in both versions and is named; in A it stops the job
                sound(r["name"], sample, cols, pot, exposure=not named)
                line = {"file_pot": pot, "doubled_keys": doubled, "uses": np.bincount(rec["use"], minlength=5).tolist(), **meta}
                if named:
                    with open(Path(out).parent / "no-exposure" / (r["name"] + ".json"), "x") as fh:
                        fh.write(json.dumps({"no_table": r["name"], "run": int(r["run"]), "rows": n, **line}, sort_keys=True) + "\n")
                    print(f"CODE old-file-without-exposure-{'with' if n else 'no'}-rows")
                    continue
                to = Path(out, r["use"], r["name"] + ".npz")
                with open(to, "xb") as fh:
                    np.savez_compressed(fh, **cols, file_pot=np.float64(pot), meta=np.array(json.dumps(meta, sort_keys=True)))
                odd = sorted(set(pairs[:, 0].tolist()) ^ {int(r["run"])})
                lg.write(json.dumps({"table": r["name"], **line}, sort_keys=True) + "\n")
                if odd:
                    print(f"CODE runs-not-the-file-names\nNOTE {r['name']}: its rows and its file name don't agree on the runs {odd}")
    print(f"TABLES {version} {period}: all written")


def bits(a, names):
    return np.stack([np.asarray(a[n], np.float64) for n in names], 1).view(np.int64)


def same(tables, ordinary):
    """Row by row, in order, bit for bit: the selected data, the true signal events (the first of each key), and the simulated rows that the column "use" gives to version 2's signal and
    background.  The ordinary output has no numbers of its rows, so the order has to do."""
    import uproot
    with uproot.open(tables) as t, uproot.open(ordinary) as o:
        d, v = t["rec_data"].arrays(library="np"), o["data"].arrays(library="np")
        k = d["selected"]
        if not np.array_equal(bits({n: d[n][k] for n in ("mu_pt", "mu_pz", "eavail", "q3", "w_had")}, ("mu_pt", "mu_pz", "eavail", "q3", "w_had")), bits(v, ["measured", "measured_pz", "measured_eavail", "measured_q3", "measured_W"])):
            stop("data: the selected rows aren't version 2's", "data-rows-differ")
        a, v = t["ref"].arrays(library="np"), o["mc_truth_denom"].arrays(library="np")
        s = np.flatnonzero(a["is_signal"])
        s = s[np.sort(np.unique(np.stack([a[c][s] for c in INTS], 1), axis=0, return_index=True)[1])]
        if not np.array_equal(bits({n: a[n][s] for n in a if n.startswith("true_") or n == "w_truth"}, ("true_pt", "true_pz", "true_eavail", "true_q3", "true_w", "w_truth")),
                              bits(v, ["MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "w_truth"])):
            stop("true events: the signal rows aren't version 2's", "true-events-differ")
        m, sig, bkg = t["rec_mc"].arrays(library="np"), o["mc_signal_reco"].arrays(library="np"), o["mc_background"].arrays(library="np")
        keep = sig["sim_pass"].astype(bool)
        mine = ("mu_pt", "mu_pz", "eavail", "q3", "w_had", "w")
        for use, what, theirs in ((1, "signal", bits({n: sig[n][keep] for n in ("sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W", "w_reco")}, ["sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W", "w_reco"])),
                                  (2, "background", bits(bkg, ["sim_background", "sim_background_pz", "sim_background_eavail", "sim_background_q3", "sim_background_W", "w_bkg"]))):
            if not len(theirs) or not np.array_equal(bits({n: m[n][m["use"] == use] for n in mine}, mine), theirs):
                stop(f"simulation: the {what} rows aren't version 2's", f"simulated-{what}-rows-differ")
        print(f"rows of each use: {np.bincount(m['use'], minlength=5).tolist()}")
    print("SAME AS VERSION 2: data, true signal events, simulated signal and background, row by row")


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
    rows = {r["name"]: r for r in listed(files)}
    named = {p.stem: json.loads(p.read_text()) for p in sorted((Path(out).parent / "no-exposure").iterdir())}
    wrong = [k for k, v in named.items() if k not in rows or (rows[k]["version"], rows[k]["sample"], rows[k]["use"]) != ("old", "data", "step0") or v["no_table"] != k]
    if wrong:
        stop(f"named without exposure, but not an old data file of step 0 alone: {wrong[:5]}")
    want = {f"{r['use']}/{k}.npz" for k, r in rows.items() if k not in named}
    got = {str(p.relative_to(out)) for p in Path(out).rglob("*") if not p.is_dir()}
    if want != got:
        stop(f"tables missing: {sorted(want - got)[:5]}, too many: {sorted(got - want)[:5]}")
    with open(to, "x") as fh:
        for n in sorted(want):
            fh.write(f"{hashlib.sha256(Path(out, n).read_bytes()).hexdigest()}  {os.path.getsize(Path(out, n))}  {n}\n")
    for k, v in named.items():
        print(f"NO TABLE {k}: no exposure, {'with' if v['rows'] else 'no'} rows")
    print(f"TABLES COMPLETE: {len(want)} of {len(rows)}")


if __name__ == "__main__":
    calls = {"make": (make, 7), "same": (same, 2), "times": (times, 2), "lists": (lists, 5), "columns": (columns, 3), "sums": (sums, 3)}
    if len(sys.argv) < 2 or sys.argv[1] not in calls or len(sys.argv) != 2 + calls[sys.argv[1]][1]:
        stop("usage: make | same | times | lists | columns | sums, see the top of this file")
    calls[sys.argv[1]][0](*sys.argv[2:])
