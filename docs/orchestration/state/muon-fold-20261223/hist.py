#!/usr/bin/env python3
"""T1, step 1: sums per muon bin from the event files. Rules: T1-RULES.md beside this file.

    python -I hist.py --out NAME.npz [--weights]        (written beside this file)

Opens only the literal paths in FILES, read-only, each after its sha256 was checked, and only the members named in the code (no pickle). It lists no folder. Writes sums per (pT, p||) bin, never an event.
For each of the two edge sets, "old" (our 0.07/0.33/0.47) and "minerva" (0.075/0.325/0.475), bin = pT index * 16 + p|| index, 224 bins:
  N, B, VB     measured events; simulated background, and its sum of squared weights
  N5, B5       the same for events inside the five-observable window that the unfolding cuts the data to (s5n_pseudo.fid_mask)
  T            simulated signal before selection, by true bin (w_truth)
  M, VM        selected signal [reconstructed bin, true bin] (w_reco), and the sum of squared weights
  S            selected signal by reconstructed bin, summed without the matrix (control 4)
  X, XN        selected events that have no true bin (pass_truth false, or a true muon outside the 224 bins): their w_reco and their number. They are in no fold (control 9)
  flux, exposure   the flux per old pT bin and nucleons * protons on target, for the scale of the simulation (control 5)
With --weights (final weight * w_truth per event, rows = the pass_truth rows in order):
  TW           unfolded signal by true bin
  FW, VFW      selected signal by reconstructed bin, each event with its own final weight, and the sum of squares
  FA, VFA      the same with the average final weight of the event's fine true cell (each bin cut into 8 x 8)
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
PZ = np.array([1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60])
PT = {"old": np.array([0, .07, .15, .25, .33, .40, .47, .55, .70, .85, 1.00, 1.25, 1.50, 2.50, 4.50]),
      "minerva": np.array([0, .075, .15, .25, .325, .40, .475, .55, .70, .85, 1.00, 1.25, 1.50, 2.50, 4.50])}
NB, SUB = 224, 8


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def index(edges, x):
    """Bin of x in edges, lower edge included, last upper edge included; -1 outside (as ibu-chi's gidx and numpy's histogram)."""
    i = np.searchsorted(edges, x, side="right") - 1
    i[x == edges[-1]] = len(edges) - 2
    i[~((x >= edges[0]) & (x <= edges[-1]))] = -1
    return i


def cell(pt_edges, pt, pz):
    i, j = index(pt_edges, pt), index(PZ, pz)
    return np.where((i >= 0) & (j >= 0), i * 16 + j, -1)


def split(edges):
    return np.concatenate([np.linspace(a, b, SUB + 1)[:-1] for a, b in zip(edges[:-1], edges[1:])] + [edges[-1:]])


def fine_cell(pt_edges, pt, pz):
    i, j = index(split(pt_edges), pt), index(split(PZ), pz)
    return np.where((i >= 0) & (j >= 0), i * (16 * SUB) + j, -1)


def total(idx, w=None, n=NB):
    keep = idx >= 0
    return np.bincount(idx[keep], None if w is None else w[keep], n).astype(float)


def window(x, edges):
    m = np.ones(len(x), bool)
    for k, e in enumerate(edges):
        m &= (x[:, k] >= e[0]) & (x[:, k] < e[-1])
    return m


def sums(ev, bk, w=None):
    """ev: MCgen, MCreco, pass_reco, pass_truth, w_truth, w_reco, measured, edges. bk: bkg_reco, bkg_w. w: final weight * w_truth, 0 where pass_truth is false."""
    out = {"flux": ev["flux"], "exposure": ev["exposure"]}
    d5, b5 = window(ev["measured"], ev["edges"]), window(bk["bkg_reco"], ev["edges"])
    sel, wt, wr, wb = ev["pass_reco"], ev["w_truth"], ev["w_reco"], bk["bkg_w"]
    if w is not None:
        push = np.divide(w, wt, out=np.zeros(len(wt)), where=wt > 0)
    for name, pt in PT.items():
        o = {}
        d, b = cell(pt, ev["measured"][:, 0], ev["measured"][:, 1]), cell(pt, bk["bkg_reco"][:, 0], bk["bkg_reco"][:, 1])
        o["N"], o["N5"] = total(d), total(d[d5])
        o["B"], o["VB"], o["B5"] = total(b, wb), total(b, wb ** 2), total(b[b5], wb[b5])
        t = np.where(ev["pass_truth"], cell(pt, ev["MCgen"][:, 0], ev["MCgen"][:, 1]), -1)
        r = np.where(sel, cell(pt, ev["MCreco"][:, 0], ev["MCreco"][:, 1]), -1)
        o["T"] = total(t, wt)
        both = np.where((r >= 0) & (t >= 0), r * NB + t, -1)
        o["M"], o["VM"] = (total(both, v, NB * NB).reshape(NB, NB) for v in (wr, wr ** 2))
        rt = np.where(t >= 0, r, -1)
        o["S"] = total(rt, wr)
        lost = np.where(t < 0, r, -1)
        o["X"], o["XN"] = total(lost, wr), total(lost)
        if w is not None:
            o["TW"] = total(t, w)
            o["FW"], o["VFW"] = total(rt, wr * push), total(rt, (wr * push) ** 2)
            f = np.where(ev["pass_truth"], fine_cell(pt, ev["MCgen"][:, 0], ev["MCgen"][:, 1]), -1)
            n = 224 * SUB * SUB
            up, down = total(f, w, n), total(f, wt, n)
            mean = np.append(np.divide(up, down, out=np.zeros(n), where=down > 0), 0.0)   # the last entry serves index -1
            o["FA"], o["VFA"] = total(rt, wr * mean[f]), total(rt, (wr * mean[f]) ** 2)
        out.update({f"{name}_{k}": v for k, v in o.items()})
    return out


def stop(text):
    sys.exit("STOP " + text)


def load(weights):
    for k in ("events", "background") + (("weights",) if weights else ()):
        if sha(FILES[k]) != SHA[k]:
            stop(f"{k}: another sha256")
    with np.load(FILES["events"], allow_pickle=False) as z:
        ev = {"edges": [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]}
        ev["pass_truth"], ev["pass_reco"] = z["pass_truth"].astype(bool), z["pass_reco"].astype(bool)
        ev["flux"], ev["exposure"] = np.asarray(z["flux"], float), np.array(float(z["n_nucleons"]) * float(z["data_pot"]))
        for k in ("MCgen", "MCreco"):
            ev[k] = np.asarray(z[k][:, :2], float)
        for k in ("w_truth", "w_reco"):
            ev[k] = np.asarray(z[k], float)
        ev["measured"] = np.asarray(z["measured"], float)
    with np.load(FILES["background"], allow_pickle=False) as z:
        bk = {k: np.asarray(z[k], float) for k in ("bkg_reco", "bkg_w")}
    if len(ev["edges"]) != 5 or ev["measured"].shape[1] != 5 or bk["bkg_reco"].shape[1] != 5:
        stop("not five observables")
    for k in ("MCgen", "w_truth", "w_reco"):
        if not np.isfinite(ev[k]).all():
            stop(f"{k}: a value that is not finite")
    if min(ev["w_truth"].min(), ev["w_reco"].min(), bk["bkg_w"].min()) < 0:
        stop("a weight below zero")
    if not (np.isfinite(ev["measured"]).all() and np.isfinite(bk["bkg_reco"]).all() and np.isfinite(bk["bkg_w"]).all()):
        stop("measured or background: a value that is not finite")
    w = None
    if weights:
        with np.load(FILES["weights"], allow_pickle=False) as z:
            own = np.asarray(z["w"], float)
        if own.shape != (int(ev["pass_truth"].sum()),) or not np.isfinite(own).all():
            stop("weights: another number of rows, or a value that is not finite")
        w = np.zeros(len(ev["w_truth"]))
        w[ev["pass_truth"]] = own
        if np.any((ev["w_truth"] == 0) & (w != 0)):
            stop("weights: not zero where w_truth is zero")
    return ev, bk, w


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--weights", action="store_true", help="also read the event weights (T1b)")
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    if a.out != os.path.basename(a.out) or not a.out.endswith(".npz"):
        stop("--out is a file name ending in .npz, not a path")
    a.out = os.path.join(HERE, a.out)
    if os.path.lexists(a.out):
        stop("the output exists already")
    ev, bk, w = load(a.weights)
    out = sums(ev, bk, w)
    meta = {"schema": "science-t1-hist/1", "status": "PRELIMINARY", "inputs_sha256": {k: SHA[k] for k in SHA if k != "weights" or a.weights}, "program_sha256": sha(os.path.abspath(__file__)),
            "rows": {"signal": len(ev["w_truth"]), "with pass_truth": int(ev["pass_truth"].sum()), "selected": int(ev["pass_reco"].sum()), "measured": len(ev["measured"]), "background": len(bk["bkg_w"])}, "weights": a.weights}
    with open(a.out, "xb") as f:
        np.savez_compressed(f, meta=json.dumps(meta), **out)
    print(json.dumps(meta))
    print("totals", json.dumps({k: round(float(v.sum()), 3) for k, v in out.items()}))


if __name__ == "__main__":
    main()
