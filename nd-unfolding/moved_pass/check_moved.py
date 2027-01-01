#!/usr/bin/env python3
"""Are moved_dump's new files the same events as the saved ones? Exact comparisons, with one
exception: the saved true E_avail was corrected to the charged pion's mass 139.57 MeV afterwards, so it may differ by one float32 step.

  python3 -B check_moved.py CONFIG.json OUT.json 1A=/…/1A.root [1B=/…/1B.root …]

CONFIG: {"periods": ["1A", …], "bkg": "/…/bkg_dump.npz", "bank": {"Flux_0": "/…/Flux_0_bkgw.npy", …}, "shifted": {"Beam_Angle_X_0": "/…/lat_…_bkg.npz", …},
         "signal": "/…/of_inputs_5d_v2.npz", "counts": {"1A": [entries, background rows], …}, "sha256": {path: sum of each saved file}}      every sum is recorded; a saved file without its sum is refused
The POT ratio is the one in bkg_dump.npz's own record.
Each saved array must have the number format that its program writes (SAVED); another one is refused.
The run periods' order in the saved file isn't assumed: each period's rows must be one block, and the blocks must fill the file. With only some of
CONFIG's periods the report says "partial": then the rest of the file can't be compared.

  counts    each period's entries and background rows, inside the range or not, against the pass of November 2026 (another program)
  marks     which rows may move, made again here from the true muon, the neutrino and the current; at least one in each period
  bkg       coordinates (float32) and weight x POT ratio (float64) of every background row in the reported range of the measured muon
  bank      the same rows' weight in each of the 175 variations, for the rows that may move (float32)
  shifted   the ten shifted muon versions: the same as bkg, so no row can be missing; their coordinates are saved in float64 and compared unrounded.
            If they differ, "apart" says whether the coordinates or the weights do, and between which limits saved over new weight lies. It still fails
  signal    the sampled signal rows found in the event file: measured and true coordinates, both weights
  new       what nobody saved before, for the rows that may move. The recoil energies: 1.17 (blob_all - fuzz) must be reco E_avail, and q0 + M must be
            sqrt(q3^2 + W^2) of the reco values where W > 0 (CVUniverse.h), both to 1e-9 GeV; all 18 are finite. Each row needs a finite true muon and a truth-mode weight
            wherever its reco-mode weight is finite. Only reported: how far the five blobs miss blob_all, and the rows in which q0 falls while the sum of the ten parts rises; rows without a finite true E_avail, q3 or W, and variations in which reco-mode over truth-mode weight isn't
            the central ratio. For flux and interaction it should be, because only detector corrections make the two differ

It prints and writes counts only, and that ratio of weights. Exit 0: everything agrees; 1: something doesn't; 2: refused."""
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
EAVAIL_SCALE, NUCLEON, SAME_GEV = 1.17, (1.5 * 0.93956536 + 0.938272013) / 2.5, 1e-9      # CVUniverse.h: NewEavail, M_nucleon (GeV)

# number formats in the saved files, from the programs that wrote them. The later steps for 139.57 MeV keep them
SAVED = {"bkg": {"bkg_reco": "float32", "bkg_w": "float64"},                                             # s5c_dump_bkg.py
         "shifted": {"bkg_reco": "float64", "bkg_w": "float64"},                                         # s5p_input_dumps.py, lateral(): not rounded
         "signal": {"MCreco": "float32", "MCgen": "float32", "w_reco": "float64", "w_truth": "float64"}}  # nn_dump_inputs.py


def stop(why):
    print(f"refusing: {why}", file=sys.stderr)
    raise SystemExit(2)


def read(path, sums, pins):
    """The bytes of a saved file with the pinned sum, without touching its access time."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOATIME)
    except OSError as e:
        stop(f"{path}: {e}")
    with open(fd, "rb") as fh:
        h = hashlib.file_digest(fh, "sha256")
        sums[str(path)] = h.hexdigest()
        if pins.get(str(path)) != h.hexdigest():
            stop(f"{path} isn't the pinned file")
        fh.seek(0)
        return io.BytesIO(fh.read())



def saved(kind, path, sums, pins):
    """The arrays of a saved file that are compared, refused if one has another number format than its program writes."""
    with np.load(read(path, sums, pins), allow_pickle=False) as z:
        d = {k: z[k] for k in SAVED[kind]} | ({"meta": z["meta"]} if kind == "bkg" else {})
    for k, want in SAVED[kind].items():
        if d[k].dtype != want:
            stop(f"{path}: {k} is {d[k].dtype}, not {want}")
    return d


def opened(path):
    import ROOT
    try:                                                         # newer versions of ROOT raise, older ones return nothing
        f = ROOT.TFile.Open(str(path))
    except OSError:
        f = None
    return f if f and not f.IsZombie() else stop(f"{path} can't be read")


def tree(path, name, columns=None):
    import ROOT
    f = opened(path)
    if not f.Get(name):
        stop(f"{path} has no {name}")
    d = ROOT.RDataFrame(name, str(path)).AsNumpy(columns)
    return {k: np.asarray([ord(x) if isinstance(x, str) else x for x in v]) if v.dtype == object else np.asarray(v) for k, v in d.items()}


def values(path, names):
    f = opened(path)
    return [(o.GetTitle() if o.InheritsFrom("TNamed") and not o.InheritsFrom("TParameter<Long64_t>") else o.GetVal()) if (o := f.Get(n)) else stop(f"{path} has no {n}")
            for n in names]


def kept(t):
    """collect_bkg_nd's rule: finite, weight in [0, 1e6), the measured muon in the closed range."""
    c = np.column_stack([t[f"reco_{a}"] for a in AXES])
    ok = np.isfinite(c).all(1) & np.isfinite(t["w_reco"]) & (t["w_reco"] >= 0) & (t["w_reco"] < 1e6)
    for j, (lo, hi) in enumerate(RANGE):
        ok &= (c[:, j] >= lo) & (c[:, j] <= hi)
    return ok


def moves(t):
    """The rows that may move, by the rule of moved_dump.cpp, from the saved columns."""
    ok = (t["nu_pdg"] == 14) & (t["current"] == 1)
    for a, (lo, hi) in zip(AXES, RANGE):
        ok &= (t[f"true_{a}"] >= lo) & (t[f"true_{a}"] <= hi)
    return ok


def keys(*columns):
    """One bytes key per row of float columns, so that equal means equal bit for bit (-0.0 counts as 0.0)."""
    a = np.ascontiguousarray(np.column_stack([np.asarray(c, np.float64) for c in columns]) + 0.0)
    return a.view(np.dtype((np.void, a.dtype.itemsize * a.shape[1]))).ravel()


def in_order(want, have):
    """For each of ``want``'s rows its place in ``have``, in the same order; -1 if it can't be found."""
    if not len(want) or not len(have):
        return np.full(len(want), -1)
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
        starts = [i for i in np.flatnonzero(saved[: max(0, n - len(k) + 1)] == k[0]) if np.array_equal(saved[i:i + len(k)], k)]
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



def apart(new, old, partial):
    """For a shifted version that differs: coordinates and weights each on its own. ``new``: {period: (coordinates, weights)}, ``old`` the same of the saved file."""
    first, why = blocks({p: keys(*c.T) for p, (c, _) in new.items()}, keys(*old[0].T), partial)
    out = {"coordinates": why or "agree", "weights": blocks({p: keys(w) for p, (_, w) in new.items()}, keys(old[1]), partial)[1] or "agree"}
    if first:                                                    # the same rows: how do the weights differ?
        a = np.concatenate([old[1][first[p]:first[p] + len(w)] for p, (_, w) in new.items()])
        b = np.concatenate([w for _, w in new.values()])
        out["weights_different"] = int((a != b).sum())
        r = a[b != 0] / b[b != 0]
        out["saved_over_new"] = [float(r.min()), float(r.max())] if len(r) else None
    return out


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
        if all_ != cfg["counts"][p][0]:
            bad.append(f"counts: {p} has {all_} entries, not {cfg['counts'][p][0]}")
        with open(path, "rb") as fh:
            sums[str(path)] = hashlib.file_digest(fh, "sha256").hexdigest()

    z = saved("bkg", cfg["bkg"], sums, pins)
    old = keys(*(z["bkg_reco"][:, j] for j in range(5)), z["bkg_w"])
    record = json.loads(str(z["meta"]))["check"]
    pot = record["data_pot"] / record["mc_pot"]

    # the background rows
    marks = ["true_pt", "true_pz", "nu_pdg", "current", "may_move"]
    t = {p: tree(files[p], "bkg", [*(f"reco_{a}" for a in AXES), "w_reco", "entry", "w_truth", "true_eavail", "true_q3", "true_W", *marks]) for p in periods}
    for p in periods:
        may = t[p]["may_move"] == 1
        if len(may) != cfg["counts"][p][1]:
            bad.append(f"counts: {p} has {len(may)} background rows, not {cfg['counts'][p][1]}")
        if not may.any() or not np.array_equal(may, moves(t[p])):
            bad.append(f"marks: {p} has {may.sum()} marked rows, and {moves(t[p]).sum()} may move")
    ok = {p: kept(t[p]) for p in periods}
    new = {p: keys(*(f32(t[p][f"reco_{a}"][ok[p]]) for a in AXES), t[p]["w_reco"][ok[p]] * pot) for p in periods}
    at, why = blocks(new, old, partial)
    out["bkg"] = {"rows": len(old), "new_rows": sum(map(len, new.values())), "first_row": at}
    if why:
        return {**out, "sha256": sums}, [*bad, f"bkg: {why}"]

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

    # what is new in the rows that may move
    out["new"] = {"rows": 0, "no_true_value": {a: 0 for a in AXES[2:]}, "other_ratio": {}, "recoil": {}}
    for p in periods:
        m, may = moved[p], t[p]["may_move"] == 1
        out["new"]["rows"] += int(may.sum())
        for a in AXES[2:]:
            out["new"]["no_true_value"][a] += int((~np.isfinite(t[p][f"true_{a}"][may])).sum())
        recoil = [k for k in m if k in ("q0", "fuzz") or k.startswith(("part_", "blob_"))]
        if len(recoil) != 18 or not all(np.isfinite(m[k]).all() for k in recoil):
            bad.append(f"new: {p} has {len(recoil)} recoil columns, not 18, or one isn't finite")
        elif may.any():
            ea, q3, W = (t[p][f"reco_{a}"][may] for a in AXES[2:])
            for name, d in (("blob_all and fuzz against reco E_avail", EAVAIL_SCALE * (m["blob_all"] - m["fuzz"]) / 1000 - ea),
                            ("q0 against reco q3 and W", (np.sqrt(q3 ** 2 + W ** 2) - m["q0"] / 1000 - NUCLEON)[W > 0])):
                if not (np.abs(d) <= SAME_GEV).all():
                    bad.append(f"new: {name}: {int((~(np.abs(d) <= SAME_GEV)).sum())} rows of {p}")
            r = out["new"]["recoil"][p] = {"rows without W": int((~(W > 0)).sum())}
            r["blobs_miss_blob_all_MeV"] = float(np.abs(sum(m[k] for k in m if k.startswith("blob_") and k != "blob_all") - m["blob_all"]).max())
            q = m["q0"][np.argsort(sum(m[k] for k in m if k.startswith("part_")), kind="stable")]
            r["q0_falls"] = int((q < np.maximum.accumulate(q)).sum())
        cv = t[p]["w_reco"][may], t[p]["w_truth"][may]
        for n in ["cv", *names]:
            wr, wt = cv if n == "cv" else (m[f"w_reco_{n}"], m[f"w_truth_{n}"])
            if (np.isfinite(wr) & ~np.isfinite(wt)).any():
                bad.append(f"new: {n} has rows without a truth-mode weight in {p}")
            with np.errstate(invalid="ignore"):
                d = int((np.abs(wr * cv[1] - wt * cv[0]) > 1e-9 * np.abs(wr * cv[1])).sum())
            if d:
                out["new"]["other_ratio"][n] = out["new"]["other_ratio"].get(n, 0) + d

    # the shifted muon versions
    order = sorted(periods, key=at.get)
    lat = {p: tree(files[p], "lat", [*(f"reco_{a}" for a in AXES), "w_reco", "u", *marks]) for p in periods}
    for p in periods:
        if not np.array_equal(lat[p]["may_move"] == 1, moves(lat[p])):
            bad.append(f"marks: the shifted rows of {p}")
    label = values(files[order[0]], ["lateral_names"])[0].split(",")
    if sorted(label) != sorted(cfg["shifted"]) or any(values(files[p], ["lateral_names"])[0].split(",") != label for p in periods):
        stop("the shifted versions of the files aren't those of the configuration")
    out["shifted"] = {}
    for u, n in enumerate(label):
        z = saved("shifted", cfg["shifted"][n], sums, pins)
        old = keys(*(z["bkg_reco"][:, j] for j in range(5)), z["bkg_w"])
        new, both = {}, {}
        for p in periods:
            m = (lat[p]["u"] == u) & kept(lat[p])
            both[p] = np.column_stack([lat[p][f"reco_{a}"][m] for a in AXES]), lat[p]["w_reco"][m] * pot
            new[p] = keys(*both[p][0].T, both[p][1])
        first, why = blocks(new, old, partial)
        out["shifted"][n] = {"rows": len(old), "new_rows": sum(map(len, new.values())), "first_row": first,
                             "may_move": int(sum(((lat[p]["u"] == u) & (lat[p]["may_move"] == 1)).sum() for p in periods))}
        if why:
            out["shifted"][n]["apart"] = apart(both, (z["bkg_reco"], z["bkg_w"]), partial)
            bad.append(f"shifted: {n}: {why}")

    # the sample of signal rows
    s = {p: tree(files[p], "sig", [*(f"{x}_{a}" for x in ("reco", "true") for a in AXES), "w_reco", "w_truth"]) for p in order}
    col = lambda k: np.concatenate([s[p][k] for p in order])
    inside = np.concatenate([kept(s[p]) for p in order])
    z = saved("signal", cfg["signal"], sums, pins)
    gen = z["MCgen"]
    old = keys(*z["MCreco"].T, *np.delete(gen, 2, 1).T, z["w_reco"], z["w_truth"])
    saved_ea = gen[:, 2]
    want = keys(*(f32(col(f"{x}_{a}")[inside]) for x in ("reco", "true") for a in AXES if (x, a) != ("true", "eavail")), *((col(k)[inside] * pot) for k in ("w_reco", "w_truth")))
    place = in_order(want, old)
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
