#!/usr/bin/env python3
"""Are moved_dump's new files the same events as the saved ones? Exact comparisons, with one
exception: the saved true E_avail was corrected to the charged pion's mass 139.57 MeV afterwards, so it may differ by one float32 step.

  python3 -B check_moved.py CONFIG.json OUT.json 1A=/…/1A.root [1B=/…/1B.root …]

CONFIG: {"periods": ["1A", …], "bkg": "/…/bkg_dump.npz", "bank": {"Flux_0": "/…/Flux_0_bkgw.npy", …}, "shifted": {"Beam_Angle_X_0": "/…/lat_…_bkg.npz", …},
         "signal": "/…/of_inputs_5d_v2.npz", "sha256": {path: sum of each saved file}}      every sum is recorded; a saved file without its sum is refused
The POT ratio is the one in bkg_dump.npz's own record.
The run periods' order in the saved file isn't assumed: each period's rows must be one block, and the blocks must fill the file. With only some of
CONFIG's periods the report says "partial": then the rest of the file, and the number of the shifted versions' rows, can't be compared.

  bkg       coordinates (float32) and weight x POT ratio (float64) of every background row in the reported range of the measured muon
  bank      the same rows' weight in each of the 175 variations, for the rows that may move (float32)
  shifted   the ten shifted muon versions: the number of all rows, and each written row found in order, with coordinates and weight
  signal    every 100th signal row found in the event file: measured and true coordinates, both weights

It prints and writes counts only. Exit 0: everything agrees; 1: something doesn't; 2: refused."""
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

AXES = ("pt", "pz", "eavail", "q3", "W")
RANGE = ((0.0, 4.5), (1.5, 60.0))


def stop(why):
    print(f"refusing: {why}", file=sys.stderr)
    raise SystemExit(2)


def read(path, sums, pins):
    """The bytes of a saved file with the pinned sum, without touching its access time."""
    fd = os.open(path, os.O_RDONLY | os.O_NOATIME)
    with open(fd, "rb") as fh:
        h = hashlib.file_digest(fh, "sha256")
        sums[str(path)] = h.hexdigest()
        if pins.get(str(path)) != h.hexdigest():
            stop(f"{path} isn't the pinned file")
        fh.seek(0)
        return io.BytesIO(fh.read())


def tree(path, name, columns=None):
    import ROOT
    f = ROOT.TFile.Open(str(path))
    if not f or f.IsZombie() or not f.Get(name):
        stop(f"{path} has no {name}")
    d = ROOT.RDataFrame(name, str(path)).AsNumpy(columns)
    return {k: np.asarray([ord(x) if isinstance(x, str) else x for x in v]) if v.dtype == object else np.asarray(v) for k, v in d.items()}


def values(path, names):
    import ROOT
    f = ROOT.TFile.Open(str(path))
    return [(o.GetTitle() if o.InheritsFrom("TNamed") and not o.InheritsFrom("TParameter<Long64_t>") else o.GetVal()) if (o := f.Get(n)) else stop(f"{path} has no {n}")
            for n in names]


def kept(t):
    """collect_bkg_nd's rule: finite, weight in [0, 1e6), the measured muon in the closed range."""
    c = np.column_stack([t[f"reco_{a}"] for a in AXES])
    ok = np.isfinite(c).all(1) & np.isfinite(t["w_reco"]) & (t["w_reco"] >= 0) & (t["w_reco"] < 1e6)
    for j, (lo, hi) in enumerate(RANGE):
        ok &= (c[:, j] >= lo) & (c[:, j] <= hi)
    return ok


def keys(*columns):
    """One bytes key per row of float columns, so that equal means equal bit for bit (-0.0 counts as 0.0)."""
    a = np.ascontiguousarray(np.column_stack([np.asarray(c, np.float64) for c in columns]) + 0.0)
    return a.view(np.dtype((np.void, a.dtype.itemsize * a.shape[1]))).ravel()


def in_order(want, have):
    """For each of ``want``'s rows its place in ``have``, in the same order; -1 if it can't be found."""
    first = lambda a: a.view(np.uint64).reshape(len(a), -1)[:, 0]
    maybe = np.flatnonzero(np.isin(first(have), first(want)))      # the first column alone leaves few of them to sort
    order = maybe[np.argsort(have[maybe], kind="stable")]
    s = have[order]
    lo, hi = np.searchsorted(s, want, "left"), np.searchsorted(s, want, "right")
    at, out = -1, []
    for a, b in zip(lo, hi):
        places = order[a:b]
        k = np.searchsorted(places, at, "right")
        if k == len(places):
            out.append(-1)
        else:
            at = places[k]
            out.append(at)
    return np.array(out, int)


def short(name):
    """The bank's name of a variation: GENIE_D2_MaRES_0 is MaRES_0 there."""
    return re.sub("^GENIE_(D2_|EP_)?", "", name)


def f32(x):
    return np.asarray(x, np.float32)


def blocks(files, saved, partial):
    """{period: first row in the saved file}: each period's rows are one block there, and together they fill it."""
    n = len(saved)
    at = {}
    for p, k in files.items():
        if not len(k):
            stop(f"{p} has no background row")
        starts = [i for i in np.flatnonzero(saved[: n - len(k) + 1] == k[0]) if np.array_equal(saved[i:i + len(k)], k)]
        if len(starts) != 1:
            return None, f"{p}: its {len(k)} rows are at {len(starts)} places in the saved file"
        at[p] = int(starts[0])
    if partial:
        return at, None
    end = 0
    for p in sorted(at, key=at.get):
        if at[p] != end:
            return None, f"{p} starts at row {at[p]}, not {end}"
        end += len(files[p])
    return (at, None) if end == n else (None, f"{end} rows, but the saved file has {n}")


def check(cfg, files):
    if not files or not set(files) <= set(cfg["periods"]):
        stop(f"the periods are {cfg['periods']}, not {list(files)}")
    partial = set(files) < set(cfg["periods"])
    sums, out, bad = {}, {"partial": partial}, []
    periods, pins = list(files), cfg["sha256"]
    for p, path in files.items():
        name, all_, got, pion = values(path, ["playlist", "n_entries", "n_read", "eavail_mass_pion_MeV"])
        if name != p or all_ != got or pion != "139.57":
            stop(f"{path} is of {name}, read {got} of {all_} entries, pion mass {pion}")
        with open(path, "rb") as fh:
            sums[str(path)] = hashlib.file_digest(fh, "sha256").hexdigest()

    with np.load(read(cfg["bkg"], sums, pins), allow_pickle=False) as z:
        old = keys(*(z["bkg_reco"][:, j] for j in range(5)), z["bkg_w"])
        record = json.loads(str(z["meta"]))["check"]
    pot = record["data_pot"] / record["mc_pot"]

    # the background rows
    t = {p: tree(files[p], "bkg", [*(f"reco_{a}" for a in AXES), "w_reco", "entry", "may_move"]) for p in periods}
    ok = {p: kept(t[p]) for p in periods}
    new = {p: keys(*(f32(t[p][f"reco_{a}"][ok[p]]) for a in AXES), t[p]["w_reco"][ok[p]] * pot) for p in periods}
    at, why = blocks(new, old, partial)
    out["bkg"] = {"rows": len(old), "new_rows": sum(map(len, new.values())), "first_row": at}
    if why:
        return {**out, "sha256": sums}, [f"bkg: {why}"]

    # the variations' weights of the rows that may move
    moved = {p: tree(files[p], "moved") for p in periods}
    names = sorted(k[len("w_reco_"):] for k in moved[periods[0]] if k.startswith("w_reco_"))
    where = []
    for p in periods:
        may = t[p]["may_move"] == 1
        if not np.array_equal(moved[p]["entry"], t[p]["entry"][may]):
            bad.append(f"moved: {p} doesn't hold the marked rows")
            return {**out, "sha256": sums}, bad
        inside = ok[p][may]
        where.append((p, inside, at[p] + (np.cumsum(ok[p]) - 1)[may][inside]))
    out["bank"] = {"variations": len(names), "rows": int(sum(len(w[2]) for w in where)), "different": {}}
    if sorted(map(short, names)) != sorted(cfg["bank"]) or len(set(cfg["bank"].values())) != 175:
        stop(f"the {len(names)} variations of the files aren't the 175 of the configuration")
    for n in names:
        a = np.load(read(cfg["bank"][short(n)], sums, pins), allow_pickle=False)
        if a.shape != (len(old),) or a.dtype != np.float32:
            stop(f"the bank's {n} has {a.shape} values of {a.dtype}")
        d = sum(int((~((x := f32(moved[p][f"w_reco_{n}"][inside] * pot)) == (y := a[rows])) & ~(np.isnan(x) & np.isnan(y))).sum()) for p, inside, rows in where)
        if d:
            out["bank"]["different"][n] = d
            bad.append(f"bank: {n} differs in {d} rows")

    # the shifted muon versions, in the periods' order of the saved file
    order = sorted(periods, key=at.get)
    lat = {p: tree(files[p], "lat", [*(f"reco_{a}" for a in AXES), "w_reco", "u"]) for p in periods}
    label = values(files[order[0]], ["lateral_names"])[0].split(",")
    if sorted(label) != sorted(cfg["shifted"]) or any(values(files[p], ["lateral_names"])[0].split(",") != label for p in periods):
        stop("the shifted versions of the files aren't those of the configuration")
    out["shifted"] = {}
    for u, n in enumerate(label):
        with np.load(read(cfg["shifted"][n], sums, pins), allow_pickle=False) as z:
            saved = keys(*(z["bkg_reco"][:, j] for j in range(5)), z["bkg_w"])
        rows = sum(values(files[p], [f"n_window_{n}"])[0] for p in periods)
        want = []
        for p in order:
            m = (lat[p]["u"] == u) & kept(lat[p])
            want.append(keys(*(f32(lat[p][f"reco_{a}"][m]) for a in AXES), lat[p]["w_reco"][m] * pot))
        want = np.concatenate(want)
        lost = int((in_order(want, saved) < 0).sum())
        out["shifted"][n] = {"rows": len(saved), "new_rows": int(rows), "written": len(want), "not_found": lost}
        if (rows > len(saved) if partial else rows != len(saved)) or lost:
            bad.append(f"shifted: {n} has {rows} rows for {len(saved)}, and {lost} of {len(want)} aren't found")

    # the sample of signal rows
    s = {p: tree(files[p], "sig", [*(f"{x}_{a}" for x in ("reco", "true") for a in AXES), "w_reco", "w_truth"]) for p in order}
    col = lambda k: np.concatenate([s[p][k] for p in order])
    inside = np.concatenate([kept(s[p]) for p in order])
    with np.load(read(cfg["signal"], sums, pins), allow_pickle=False) as z:
        gen = z["MCgen"]
        saved = keys(*z["MCreco"].T, *np.delete(gen, 2, 1).T, z["w_reco"], z["w_truth"])
        saved_ea = gen[:, 2]
    want = keys(*(f32(col(f"{x}_{a}")[inside]) for x in ("reco", "true") for a in AXES if (x, a) != ("true", "eavail")), *((col(k)[inside] * pot) for k in ("w_reco", "w_truth")))
    place = in_order(want, saved)
    lost = int((place < 0).sum())
    a, b = f32(col("true_eavail")[inside])[place >= 0], saved_ea[place[place >= 0]]
    near = (a == np.nextafter(b, f32(np.inf))) | (a == np.nextafter(b, f32(-np.inf)))
    far = int((~near & (a != b)).sum())
    out["signal"] = {"sample": len(want), "not_found": lost, "true_eavail_one_step": int(near.sum()), "true_eavail_further": far}
    if lost or far or not len(want):
        bad.append(f"signal: {lost} of {len(want)} aren't found, and {far} have another true E_avail")
    return {**out, "sha256": sums}, bad


def main(argv):
    files = dict(x.split("=", 1) for x in argv[2:] if "=" in x)
    if len(argv) < 3 or len(files) != len(argv) - 2:
        stop(__doc__.split("\n\n")[1].strip())
    out, bad = check(json.loads(Path(argv[0]).read_text()), files)
    out["pass"], out["wrong"] = not bad, bad
    with open(argv[1], "x") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(json.dumps({k: v for k, v in out.items() if k != "sha256"}, indent=1))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
