#!/usr/bin/env python3
"""T1h, step 1: sums per box of the reconstructed variables from the event files. Rules: T1h-RULES.md beside this file.

    python -I hist_h.py --out NAME.npz        (written beside this file)

Opens only the three literal paths of T1's hist.py, read-only, each after its sha256 was checked, and only the members named in the code (no pickle). It lists no folder. Writes sums, never an event.
A box is one combination of: pT below or above 0.7, p|| below or above 4.5, 7 E_avail, 7 q3 and 6 W bins (reconstructed; lower edge included, upper edge not) = 1176 boxes. All sets of the rules are sums of boxes.
  N; B, VB     measured events; simulated background and its sum of squared weights
  S, VS        selected simulated signal before unfolding (w_reco), and the sum of squares
  F, VF        the same, each event with the final weight of version 2's central result
  A, VA        the same with the average final weight of the event's fine true muon cell (as in T1b)
  U            the part of F from events whose true q3 or W is undefined or outside the grid
  *_out        [the reconstructed muon is in T1's bins but the event is in no box, the reconstructed muon is outside T1's bins]: N_out, B_out, F_out, and the number of simulated events, S_out
"""
import argparse, hashlib, json, os, sys
import numpy as np

FILES = {"events": "/home/agent/ibu-chi-data/ki113-rebuild/stage0/of_inputs_5d.npz",
         "background": "/home/agent/ibu-chi-data/ki113-rebuild/stage0/bkg_dump.npz",
         "weights": "/home/agent/ibu-chi-data/copyhome/central-20261222T053427Z/unpacked/ensemble-refree-leg-20261211/main/r1/product/ensemble-columns/data_b-_j-.w.npz"}
SHA = {"events": "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f",
       "background": "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955",
       "weights": "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5"}
HERE = os.path.dirname(os.path.abspath(__file__))
EDGES = [np.array(e, float) for e in ([0, .7, 4.5], [1.5, 4.5, 60], [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100])]
SHAPE = tuple(len(e) - 1 for e in EDGES)
NBOX = int(np.prod(SHAPE))
PT = np.array([0, .075, .15, .25, .325, .40, .475, .55, .70, .85, 1.00, 1.25, 1.50, 2.50, 4.50])      # T1's muon bins, for the fine true cells and for control 2
PZ = np.array([1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60])
SUB = 8


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def stop(text):
    sys.exit("STOP " + text)


def box(x):
    """Box of every row of x (5 columns), -1 for a value that is undefined or outside the grid."""
    out, ok = np.zeros(len(x), np.int64), np.ones(len(x), bool)
    for k, e in enumerate(EDGES):
        v = np.asarray(x[:, k], float)
        ok &= (v >= e[0]) & (v < e[-1])                    # false for nan
        out = out * SHAPE[k] + np.searchsorted(e, v, side="right") - 1
    return np.where(ok, out, -1)


def index(edges, x):
    """As T1's index: the last upper edge belongs to the last bin; -1 outside."""
    i = np.searchsorted(edges, x, side="right") - 1
    i[x == edges[-1]] = len(edges) - 2
    i[~((x >= edges[0]) & (x <= edges[-1]))] = -1
    return i


def split(edges):
    return np.concatenate([np.linspace(a, b, SUB + 1)[:-1] for a, b in zip(edges[:-1], edges[1:])] + [edges[-1:]])


def total(idx, w=None, n=NBOX):
    keep = idx >= 0
    return np.bincount(idx[keep], None if w is None else w[keep], n).astype(float)


def outside(i, x, w=None):
    """[muon in T1's bins but no box, muon outside T1's bins]"""
    lost = i < 0
    muon = (index(PT, np.asarray(x[lost, 0], float)) >= 0) & (index(PZ, np.asarray(x[lost, 1], float)) >= 0)
    v = np.ones(lost.sum()) if w is None else w[lost]
    return np.array([v[muon].sum(), v[~muon].sum()], float)


def sums(ev, bk, w):
    """ev: measured; and for the selected simulated events only: reco, wr, push; and for all simulated events: gen_muon, wt; pick = rows of the selected ones; true_ok = true q3 and W inside the grid."""
    o = {}
    d, b, r = box(ev["measured"]), box(bk["bkg_reco"]), box(ev["reco"])
    wb, wr = bk["bkg_w"], ev["wr"]
    o["N"], o["B"], o["VB"], o["S"], o["VS"] = total(d), total(b, wb), total(b, wb ** 2), total(r, wr), total(r, wr ** 2)
    push = np.divide(w, ev["wt"], out=np.zeros(len(w)), where=ev["wt"] > 0)
    own = wr * push[ev["pick"]]
    o["F"], o["VF"] = total(r, own), total(r, own ** 2)
    o["U"] = total(np.where(ev["true_ok"], -1, r), own)
    i, j = index(split(PT), ev["gen_muon"][:, 0]), index(split(PZ), ev["gen_muon"][:, 1])
    f, n = np.where((i >= 0) & (j >= 0) & ev["pass_truth"], i * (16 * SUB) + j, -1), 224 * SUB * SUB
    up, down = total(f, w, n), total(f, ev["wt"], n)
    mean = np.append(np.divide(up, down, out=np.zeros(n), where=down > 0), 0.0)                           # the last entry serves index -1
    avg = wr * mean[f[ev["pick"]]]
    o["A"], o["VA"] = total(r, avg), total(r, avg ** 2)
    o["N_out"], o["B_out"], o["F_out"], o["S_out"] = outside(d, ev["measured"]), outside(b, bk["bkg_reco"], wb), outside(r, ev["reco"], own), outside(r, ev["reco"])
    return o


def load():
    for k in FILES:
        if sha(FILES[k]) != SHA[k]:
            stop(f"{k}: another sha256")
    ev = {}
    with np.load(FILES["events"], allow_pickle=False) as z:
        grid = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
        ev["pass_truth"], sel = z["pass_truth"].astype(bool), z["pass_reco"].astype(bool)
        ev["pick"] = np.flatnonzero(sel)
        ev["wt"], ev["wr"] = np.asarray(z["w_truth"], float), np.asarray(z["w_reco"], float)[sel]
        ev["measured"] = np.asarray(z["measured"], float)
        ev["reco"] = z["MCreco"][sel]
        gen = z["MCgen"]
        ev["gen_muon"] = np.asarray(gen[:, :2], float)
        q = gen[ev["pick"], 3:5].astype(float)
        del gen
    if len(grid) != 5 or ev["measured"].shape[1] != 5 or ev["reco"].shape[1] != 5:
        stop("not five observables")
    for k, e in enumerate(EDGES):                                                                          # control 3
        if grid[k][0] != e[0] or grid[k][-1] != e[-1] or not all(np.any(np.abs(grid[k] - x) < 1e-12) for x in e):
            stop(f"control 3: the event file's grid lacks an edge of variable {k}")
    ev["true_ok"] = (q[:, 0] >= EDGES[3][0]) & (q[:, 0] < EDGES[3][-1]) & (q[:, 1] >= EDGES[4][0]) & (q[:, 1] < EDGES[4][-1])
    with np.load(FILES["background"], allow_pickle=False) as z:
        bk = {k: np.asarray(z[k], float) for k in ("bkg_reco", "bkg_w")}
    if bk["bkg_reco"].shape[1] != 5:
        stop("not five observables")
    for name, x in (("w_truth", ev["wt"]), ("w_reco", ev["wr"]), ("bkg_w", bk["bkg_w"])):
        if not np.isfinite(x).all() or x.min() < 0:
            stop(f"{name}: a value below zero or not finite")
    with np.load(FILES["weights"], allow_pickle=False) as z:
        own = np.asarray(z["w"], float)
    if own.shape != (int(ev["pass_truth"].sum()),) or not np.isfinite(own).all():
        stop("weights: another number of rows, or a value that is not finite")
    w = np.zeros(len(ev["wt"]))
    w[ev["pass_truth"]] = own
    if np.any((ev["wt"] == 0) & (w != 0)):
        stop("weights: not zero where w_truth is zero")
    return ev, bk, w


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    if a.out != os.path.basename(a.out) or not a.out.endswith(".npz"):
        stop("--out is a file name ending in .npz, not a path")
    a.out = os.path.join(HERE, a.out)
    if os.path.lexists(a.out):
        stop("the output exists already")
    ev, bk, w = load()
    out = sums(ev, bk, w)
    meta = {"schema": "science-t1h-hist/1", "status": "PRELIMINARY", "inputs_sha256": SHA, "program_sha256": sha(os.path.abspath(__file__)),
            "rows": {"signal": len(ev["wt"]), "selected": len(ev["wr"]), "measured": len(ev["measured"]), "background": len(bk["bkg_w"])}}
    with open(a.out, "xb") as f:
        np.savez_compressed(f, meta=json.dumps(meta), **out)
    print(json.dumps(meta))                                                                                # no sum is printed here: read_h.py reads them under the rules


if __name__ == "__main__":
    main()
