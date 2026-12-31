#!/usr/bin/env python3
"""Test C6a: turn the event program's 12 ROOT files into one .npz with the extra columns, and check them.

  c6a_columns.py playlist <name> <file.root> <C1 events .npz> <C1 background .npz> <out folder>
  c6a_columns.py merge <out folder> <C1 events .npz> <C1 background .npz>

`playlist` keeps the events that C1's files keep. Signal: the filter from before commit 07c18aee0, with which of_inputs_5d.npz was made (read_signal_legacy in
eavail139_patch.py): the true values don't matter, and an undefined E_avail, q3 or W is stored as -9999. Background: collect_bkg_nd in
unfold_nd_omnifold_unbinned.py, which drops an event with an undefined value. It does checks 1 to 3 for one playlist, and writes <name>.npz and <name>.json. Check 1 needs one place in C1's file where the whole playlist
stands, row for row. `merge` joins the 12 in C1's order, repeats check 1 for the whole file, and writes c6a-columns.npz and
c6a-receipt.json as in C6A-INTERFACE.md. Exit code 0 only if every check passed; prints counts and largest deviations only, never an event.
C1's files are opened with O_NOATIME.
`W_total` and `KE_n` aren't used by C6a: if one has a value that can't be right in any playlist, `merge` leaves it out, for signal and background, and says so."""
import hashlib, json, math, os, sys

import numpy as np

PLAYLISTS = ["1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P"]   # C1's order (run_merge_bkgaware.sh)
PT, PZ = (0.0, 4.5), (1.5, 60.0)                                                       # GeV/c, the outer edges of the measurement
TOL = 1e-6
COLUMNS = ["q0", "A_low", "A_mid", "A_high", "A_ecal", "P_low", "P_mid", "P_high", "P_ecal", "P", "vtx_z"]
OPTIONAL = ["W_total", "KE_n"]     # columns that C6a doesn't use: a bad one is left out of the file, and stops nothing
DEVIATIONS = {"check 2": ["dev_tracker", "dev_ecal"], "check 3": ["dev_P", "dev_P_ecal", "dev_proton"]}
UNSET = -9999.0
NO_TOTAL = -5000.0    # MeV: below it, a tracker or ECAL total can only be the file's default, -9999
TREES = {   # tree, x5, selected, central weight, stem of the two neutron weights (0 = +1 sigma, 1 = -1 sigma), upper limit of the weight
    "signal": ("mc_signal_reco", ["sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W"], "sim_pass", "w_reco", "w_reco_GEANT_Neutron_", 1e4),
    "background": ("mc_background", ["sim_background" + s for s in ("", "_pz", "_eavail", "_q3", "_W")], "sim_background_pass", "w_bkg", "w_bkg_GEANT_Neutron_", 1e6)}


class Refused(Exception):
    pass


def noatime(path):
    return os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME), "rb")


def sha256(path):
    h = hashlib.sha256()
    with noatime(path) as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def c1_rows(events, background):
    """x5 and weight of the selected events in C1's two files, with C1's own number of bytes."""
    with noatime(events) as f, np.load(f, allow_pickle=False) as z:
        ok = z["pass_reco"].astype(bool)
        sig = z["MCreco"][ok], z["w_reco"][ok]
    with noatime(background) as f, np.load(f, allow_pickle=False) as z:
        bkg = z["bkg_reco"], z["bkg_w"]
    for x, w in (sig, bkg):
        if x.ndim != 2 or x.shape[1] != 5 or w.shape != (len(x),):
            raise Refused("C1's file doesn't have the expected shape")
    return {"signal": sig, "background": bkg}


def select(b, which):
    """The rows that C1's files keep as selected."""
    _, xs, passed, w, _, limit = TREES[which]
    ok = (b[passed] != 0) & np.isfinite(b[w]) & (b[w] >= 0) & (b[w] < limit)
    for k in xs if which == "background" else xs[:2]:
        ok &= np.isfinite(b[k])
    if which == "signal":
        ok &= np.isfinite(b["w_truth"]) & (b["w_truth"] >= 0) & (b["w_truth"] < limit)
    return ok & (b[xs[0]] >= PT[0]) & (b[xs[0]] <= PT[1]) & (b[xs[1]] >= PZ[0]) & (b[xs[1]] <= PZ[1])


def read_part(path, which):
    import uproot
    tree, xs, passed, w, g, _ = TREES[which]
    own = [f"c6a_{c}" for c in COLUMNS + OPTIONAL + ["raw"] + sum(DEVIATIONS.values(), [])]
    names = xs + [passed, w, g + "0", g + "1"] + own + (["w_truth"] if which == "signal" else [])
    keep = xs + [w, g + "0", g + "1"] + own
    parts = {k: [] for k in keep}
    with uproot.open(path) as f:
        t = f[tree]
        missing = [n for n in names if n not in t.keys()]
        if missing:
            raise Refused(f"{tree} has no {', '.join(missing)}")
        for b in t.iterate(names, library="np", step_size=500_000):
            ok = select(b, which)
            for k in keep:
                parts[k].append(np.asarray(b[k][ok], np.float64))
    c = {k: np.concatenate(v) if v else np.empty(0) for k, v in parts.items()}
    out = {k: c[f"c6a_{k}"] for k in COLUMNS + OPTIONAL}
    out["x5"] = np.column_stack([np.where(np.isfinite(c[k]), c[k], UNSET) for k in xs])
    zero = c[w] == 0
    for name, i in (("G_up", "0"), ("G_down", "1")):
        out[name] = np.where(zero, 1.0, c[g + i] / np.where(zero, 1.0, c[w]))
    return out, c[w], c["c6a_raw"], {k: c[f"c6a_{k}"] for d in DEVIATIONS.values() for k in d}


def as_bytes(x):
    x = np.ascontiguousarray(x)
    return x.view(f"u{x.dtype.itemsize}")


def places(x, c1):
    """Every place in C1's rows where all rows of x stand one after the other, bit for bit."""
    a, b = as_bytes(x.astype(c1.dtype)), as_bytes(c1)
    if not len(a) or len(a) > len(b):
        return []
    first = np.flatnonzero((b[:len(b) - len(a) + 1] == a[0]).all(1))
    return [int(i) for i in first if np.array_equal(b[i:i + len(a)], a)]


def weights_agree(w, c1w):
    """C1's weights are ours times one number, the ratio of the exposures. Returns that number and the largest relative deviation."""
    if not (w.sum() > 0 and c1w.sum(dtype=np.float64) > 0):
        return 0.0, math.inf
    scale = c1w.sum(dtype=np.float64) / w.sum()
    c = c1w.astype(np.float64)
    if ((w == 0) != (c == 0)).any():
        return scale, math.inf
    ok = c != 0
    return scale, float(np.abs(w[ok] * scale / c[ok] - 1).max())


def largest(d):
    return float(np.max(np.where(np.isnan(d), np.inf, d))) if len(d) else 0.0


def unset_totals(cols):
    """Events whose tracker or ECAL total is the file's default. The existing file's E_avail contains it, so the event can't be left out; the shares of
    neutrons and ECAL have no meaning there. Tracker part of E_avail = E_avail - A_ecal, both without the muon's extra energy."""
    e = cols["x5"][:, 2]
    tracker = np.where(e == UNSET, 0.0, 1000 * e - cols["A_ecal"])
    return int(((cols["A_ecal"] < NO_TOTAL) | (tracker < NO_TOTAL)).sum())


def check_part(cols, w, raw, dev, c1):
    """All checks of one part of one playlist: a small record with counts and deviations."""
    r = {"events": len(w), "without recoil energy": int((raw <= 0).sum()), "with weight 0": int((w == 0).sum()),
         "with an undefined value": int((cols["x5"] == UNSET).any(1).sum()), "with an unset recoil total": unset_totals(cols)}
    at = places(cols["x5"], c1[0])
    r["places in C1's file"], r["first row there"] = len(at), at[0] if at else None
    r["exposure ratio"], r["weights, largest deviation"] = weights_agree(w, c1[1][at[0]:at[0] + len(w)]) if len(at) == 1 else (0.0, math.inf)
    r["check 1"] = len(at) == 1 and r["weights, largest deviation"] <= TOL
    for check, names in DEVIATIONS.items():
        for n in names:
            r[n] = largest(dev[n])
            r[n + ", events above the limit"] = int((~(dev[n] <= TOL)).sum())
        r[check] = all(r[n] <= TOL for n in names)
    r["not finite"] = int(sum((~np.isfinite(cols[k])).sum() for k in COLUMNS + ["G_up", "G_down"]))
    r["not filled"] = int(sum((cols[k] == UNSET).sum() for k in COLUMNS))
    r["negative neutron weight"] = int((cols["G_up"] < 0).sum() + (cols["G_down"] < 0).sum())
    r["neutron weight differs from 1"] = int((cols["G_up"] != 1).sum())
    x = cols["W_total"]
    r["W_total: 0"], r["W_total: below 0"], r["W_total: not finite"], r["W_total: above 100"] = int((x == 0).sum()), int((x < 0).sum()), int((~np.isfinite(x)).sum()), int((x > 100).sum())
    r["W_total: differs from 1"], r["W_total: average"] = int((x != 1).sum()), float(np.average(x, weights=w)) if w.sum() > 0 else math.nan
    r["W_total good"] = not (r["W_total: below 0"] or r["W_total: not finite"]) and r["W_total: differs from 1"] > 0
    x = cols["KE_n"]
    r["KE_n: below 0 or not finite"], r["KE_n: above 0"] = int((~(np.isfinite(x) & (x >= 0))).sum()), int((x > 0).sum())
    r["KE_n good"] = not r["KE_n: below 0 or not finite"] and r["KE_n: above 0"] > 0
    r["columns filled"] = not (r["not finite"] or r["not filled"] or r["negative neutron weight"]) and r["neutron weight differs from 1"] > 0
    return r


CHECKS = ["check 1", "check 2", "check 3", "columns filled"]


def write_json(path, d):
    # infinity isn't JSON: write it as text
    clean = lambda o: {k: clean(v) for k, v in o.items()} if isinstance(o, dict) else str(o) if isinstance(o, float) and not math.isfinite(o) else o
    with open(path, "x") as f:
        json.dump(clean(d), f, indent=1, allow_nan=False)
        f.write("\n")


def playlist(name, root, events, background, out):
    if name not in PLAYLISTS:
        raise Refused(f"unknown playlist {name}")
    c1, arrays, rec = c1_rows(events, background), {}, {"playlist": name}
    for which in TREES:
        cols, w, raw, dev = read_part(root, which)
        rec[which] = check_part(cols, w, raw, dev, c1[which])
        arrays.update({f"{which}_{k}": v for k, v in cols.items()})
        arrays[f"{which}_w"] = w
    path = os.path.join(out, name + ".npz")
    with open(path, "xb") as f:
        np.savez(f, **arrays)
    rec["npz_sha256"], rec["passed"] = sha256(path), all(rec[p][c] for p in TREES for c in CHECKS)
    write_json(os.path.join(out, name + ".json"), rec)
    print(json.dumps({k: str(v) if isinstance(v, float) else v for p in TREES for k, v in {f"{p}: {a}": b for a, b in rec[p].items()}.items()}, indent=1))
    print(name, "PASSED" if rec["passed"] else "FAILED")
    return rec["passed"]


def merge(out, events, background):
    c1, recs, parts = c1_rows(events, background), [], []
    for p in PLAYLISTS:
        with open(os.path.join(out, p + ".json")) as f:
            r = json.load(f)
        path = os.path.join(out, p + ".npz")
        if r["playlist"] != p or r["passed"] is not True or not all(r[k][c] is True for k in TREES for c in CHECKS):
            raise Refused(f"{p} hasn't passed")
        if r["npz_sha256"] != sha256(path):
            raise Refused(f"{p}.npz isn't the file that was checked")
        recs.append(r)
        parts.append(np.load(path, allow_pickle=False))
    good = [c for c in OPTIONAL if all(r[k][c + " good"] is True for r in recs for k in TREES)]
    names = [k for k in parts[0].files if not k.endswith("_w") and k.split("_", 1)[1] not in set(OPTIONAL) - set(good)]
    whole = {k: np.concatenate([z[k] for z in parts]) for k in names}
    rec = {"schema": "c6a-checks/1", "optional columns": good}
    ok = {}
    for which in TREES:
        x, w = c1[which]
        ok[which] = np.array_equal(as_bytes(whole[which + "_x5"].astype(x.dtype)), as_bytes(x))
        rec[f"{which}: exposure ratio"], d = weights_agree(np.concatenate([z[which + "_w"] for z in parts]), w) if ok[which] else (0.0, math.inf)
        rec[f"{which}: weights, largest deviation"] = d
        ok[which] = ok[which] and d <= TOL
        for k in ("events", "without recoil energy", "with weight 0", "with an undefined value", "with an unset recoil total"):
            rec[f"{which}: {k}"] = sum(r[which][k] for r in recs)
        for k in sum(DEVIATIONS.values(), []):
            rec[f"{which}: {k}, largest"] = max(r[which][k] for r in recs)
        for k in ("W_total: 0", "W_total: below 0", "W_total: not finite", "W_total: above 100", "W_total: differs from 1", "KE_n: below 0 or not finite", "KE_n: above 0"):
            rec[f"{which}: {k}"] = sum(r[which][k] for r in recs)
    if any(v.dtype != np.float64 for v in whole.values()):
        raise Refused("a column doesn't have 8 bytes per value")
    path = os.path.join(out, "c6a-columns.npz")
    with open(path, "xb") as f:
        np.savez(f, **whole)
    rec.update({"columns_sha256": sha256(path), "check 1": all(ok.values()), "check 2": True, "check 3": True, "playlists": PLAYLISTS})
    write_json(os.path.join(out, "c6a-receipt.json"), rec)
    print(json.dumps({k: str(v) if isinstance(v, float) else v for k, v in rec.items()}, indent=1))
    return rec["check 1"]


def main(a):
    try:
        if len(a) == 6 and a[0] == "playlist":
            return 0 if playlist(*a[1:]) else 1
        if len(a) == 4 and a[0] == "merge":
            return 0 if merge(*a[1:]) else 1
        raise Refused("usage: see the first lines of this file")
    except Refused as e:
        print("REFUSED:", e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
