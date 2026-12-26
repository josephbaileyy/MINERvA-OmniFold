#!/usr/bin/env python3
"""Simulated data for the comparison of the three unfolding programs.

Takes simulated events (named arrays only; the real data in the event file are never opened), splits them into two
separate samples and writes ROOT files in the form both older programs read:
  sample A  the simulation the programs unfold with, and the truth denominator;
  sample B  the source of the pseudo-data: whole events, drawn with a changed truth, plus drawn background events.
The background events are split the same way (template and source).
Coordinates get a random shift of less than half a single-precision step, so that they are real doubles, as in the
event loop's files, and still round to the stored single-precision value.
MEASURES: nothing. CANNOT AUTHORIZE: opening real data."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

FORBIDDEN = ("measured", "measured_weights")


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


class Named:
    """An npz of which only the declared arrays can be read."""

    def __init__(self, path, allowed):
        bad = set(allowed) & set(FORBIDDEN)
        if bad:
            raise ValueError(f"the settings ask for real data: {sorted(bad)}")
        self._z, self._ok = np.load(path, allow_pickle=False), frozenset(allowed)

    def __getitem__(self, key):
        if key not in self._ok or key in FORBIDDEN:
            raise KeyError(f"array {key!r} is not on the list of arrays that may be read")
        return self._z[key]


def truth_factor(pt, pz, c):
    return (1.0 + c["amplitude"] * np.exp(-((pt - c["pt0"]) / c["sigma"]) ** 2)) * (pz / c["pz_ref"]) ** c["alpha"]


def weight_factor(pt, c):
    return 1.0 + c["amplitude"] * np.exp(-((pt - c["pt0"]) / c["sigma"]) ** 2)


def as_doubles(x32, rng):
    """Doubles that round to x32, shifted by less than half a single-precision step."""
    x32 = np.asarray(x32, np.float32)
    x = x32.astype(np.float64) * (1.0 + rng.uniform(-0.9, 0.9, x32.shape) * 2.0 ** -25)
    if not np.array_equal(x.astype(np.float32), x32):
        raise RuntimeError("a shifted coordinate no longer rounds to its stored value")
    return x


def two_samples(n, n_each, rng):
    """Two separate samples of row numbers, each sorted."""
    if 2 * n_each > n:
        raise ValueError(f"cannot take two samples of {n_each} from {n}")
    p = rng.permutation(n)[: 2 * n_each]
    return np.sort(p[:n_each]), np.sort(p[n_each:])


def in_window(pt, pz, edges):
    """The programs' reconstructed window: both ends included."""
    return (pt >= edges[0][0]) & (pt <= edges[0][-1]) & (pz >= edges[1][0]) & (pz <= edges[1][-1])


def without_a_true_value(gen, p_t, p_r, w_t, edges):
    """The truth-passing events of the WHOLE event file that lack a true value in one of the variables, and their share
    of the true weight in each (pT, p_parallel) bin."""
    lost = p_t & (gen < -9000).any(axis=1)
    part, total = (np.histogram2d(gen[m, 0].astype(float), gen[m, 1].astype(float), bins=edges[:2], weights=w_t[m])[0]
                   for m in (lost, p_t))
    share = np.divide(part, total, out=np.zeros_like(part), where=total > 0)
    return {"events": int(lost.sum()), "selected": int((lost & p_r).sum()),
            "share_of_all": float(w_t[lost].sum() / w_t[p_t].sum()), "share_per_bin": share.ravel(order="C").tolist()}


def build(ev, bk, cfg):
    """The ROOT trees (pT and p_parallel) and the 5D program's files (all five variables), from the same events."""
    rng = np.random.default_rng(cfg["seed"])
    edges = [np.asarray(ev[f"edges_{i}"], float) for i in range(5)]
    gen, reco = np.asarray(ev["MCgen"], np.float32), np.asarray(ev["MCreco"], np.float32)
    p_t, p_r = np.asarray(ev["pass_truth"], bool), np.asarray(ev["pass_reco"], bool)
    w_t, w_r = np.asarray(ev["w_truth"], float), np.asarray(ev["w_reco"], float)
    rows = np.flatnonzero(p_t)
    a, b = two_samples(rows.size, cfg["n_mc"], rng)
    a, b = rows[a], rows[b]
    share = cfg["n_mc"] / rows.size
    bkg, bkg_w = np.asarray(bk["bkg_reco"], np.float32), np.asarray(bk["bkg_w"], float)
    t, s = two_samples(bkg_w.shape[0], int(round(share * bkg_w.shape[0])), rng)

    g = as_doubles(gen[a, :2], rng)
    ok = in_window(g[:, 0], g[:, 1], edges) & (np.arctan2(g[:, 0], g[:, 1]) < np.radians(20.0))
    a, g = a[ok], g[ok]                                  # a shift can carry an event over the edge of the phase space
    r = as_doubles(reco[a, :2], rng)
    tb = as_doubles(bkg[t, :2], rng)

    sel = b[p_r[b]]
    change = truth_factor(gen[sel, 0].astype(float), gen[sel, 1].astype(float), cfg["truth_change"])
    n_sig, n_b = rng.poisson(w_r[sel] * change), rng.poisson(bkg_w[s])
    obs = np.concatenate([np.repeat(reco[sel], n_sig, axis=0), np.repeat(bkg[s], n_b, axis=0)])
    obs = obs[rng.permutation(obs.shape[0])]
    od = as_doubles(obs[:, :2], rng)
    keep = in_window(od[:, 0], od[:, 1], edges)
    obs, od = obs[keep], od[keep]

    scale, v, pot = cfg["pot_scale"], cfg["weight_variation"], share * float(ev["data_pot"])
    fac, tag = weight_factor(g[:, 0], v), f"{v['band']}_{v['idx']}"
    trees, files = {}, {}
    for name, k in (("cv", 1.0), ("momentum", cfg["momentum_variation"]["reco_scale"])):
        rk, tk = r * k, tb * k
        pr = p_r[a] & in_window(rk[:, 0], rk[:, 1], edges)
        rk = np.where(pr[:, None], rk, -9999.0)
        tw = in_window(tk[:, 0], tk[:, 1], edges)
        sig = {"MC": g[:, 0], "MC_pz": g[:, 1], "sim": rk[:, 0], "sim_pz": rk[:, 1], "sim_pass": pr.astype(np.uint8),
               "w_truth": w_t[a] / scale, "w_reco": w_r[a] / scale,
               f"w_truth_{tag}": w_t[a] * fac / scale, f"w_reco_{tag}": w_r[a] * fac / scale}
        trees[name] = {
            "mc_signal_reco": sig,
            "mc_truth_denom": {c: sig[c] for c in ("MC", "MC_pz", "w_truth", f"w_truth_{tag}")},
            "mc_background": {"sim_background": tk[tw, 0], "sim_background_pz": tk[tw, 1],
                              "sim_background_pass": np.ones(int(tw.sum()), np.uint8), "w_bkg": bkg_w[t][tw] / scale,
                              f"w_bkg_{tag}": bkg_w[t][tw] * v["background"] / scale},
            "data": {"measured": od[:, 0], "measured_pz": od[:, 1], "measured_pass": np.ones(od.shape[0], np.uint8)}}
        reco5 = reco[a].copy()
        reco5[:, :2] = rk
        reco5[~pr] = -9999.0
        bkg5 = bkg[t][tw]
        bkg5[:, :2] = tk[tw]

        def denominator(w):
            return np.histogramdd(gen[a], bins=edges, weights=w)[0]

        files[name] = (
            {"axes": np.array(["eavail", "q3", "W"], dtype=object), "MCgen": gen[a], "MCreco": reco5, "measured": obs,
             "pass_reco": pr, "pass_truth": np.ones(a.size, bool), "w_truth": w_t[a], "w_reco": w_r[a],
             "measured_weights": np.full(obs.shape[0], np.nan), "denom_nd": denominator(w_t[a]),
             "flux": np.asarray(ev["flux"], float), "data_pot": pot, "n_nucleons": float(ev["n_nucleons"]), "nedges": 5,
             **{f"edges_{i}": e for i, e in enumerate(edges)}},
            {"bkg_reco": bkg5, "bkg_w": bkg_w[t][tw], "bkg_nd": np.zeros(1)})
        if name == "cv":
            files["weight"] = {"wt": (w_t[a] * fac).astype(np.float32), "wr": (w_r[a] * fac).astype(np.float32),
                               "denom_nd": denominator(w_t[a] * fac),          # from doubles, as s5p_input_dumps
                               "bkgw": (bkg_w[t][tw] * v["background"]).astype(np.float32)}
    per_bin = np.histogram2d(g[:, 0], g[:, 1], bins=edges[:2])[0]
    info = {"events_per_bin": per_bin.astype(int).ravel(order="C").tolist(), "mc_rows": int(a.size), "source_rows": int(b.size), "template_rows": int(t.size),
            "pseudo_data_events": int(obs.shape[0]), "drawn_background": int(n_b.sum()), "share": share,
            "left_out_selected_but_outside_the_true_phase_space": int(np.count_nonzero(p_r & ~p_t)),
            "without_a_true_value": without_a_true_value(gen, p_t, p_r, w_t, edges)}
    return trees, files, pot, info


def write_root(path, trees, data_pot, scale):
    import ROOT
    ROOT.gROOT.SetBatch(True)
    opt = ROOT.RDF.RSnapshotOptions()
    if hasattr(opt, "fOutputFormat"):
        opt.fOutputFormat = ROOT.RDF.ESnapshotOutputFormat.kTTree
    for i, (name, cols) in enumerate(trees.items()):
        opt.fMode = "RECREATE" if i == 0 else "UPDATE"
        ROOT.RDF.FromNumpy({k: np.ascontiguousarray(x) for k, x in cols.items()}).Snapshot(
            name, str(path), list(cols), opt)
    f = ROOT.TFile.Open(str(path), "UPDATE")
    f.cd()
    ROOT.TParameter("double")("dataPOTUsed", data_pot).Write()
    ROOT.TParameter("double")("mcPOTUsed", data_pot / scale).Write()
    ROOT.TParameter("int")("hasTruthOnlyMisses", 1).Write()
    ROOT.TParameter("int")("nTruthOnlyMisses", 0).Write()
    f.Close()
    f = ROOT.TFile.Open(str(path), "READ")
    for name, cols in trees.items():
        n = next(iter(cols.values())).shape[0]
        if f.Get(name).GetEntries() != n:
            raise RuntimeError(f"{path}: {name} holds {f.Get(name).GetEntries()} rows, expected {n}")
    f.Close()


def write_flux(path, flux, edges):
    import ROOT
    from array import array
    f = ROOT.TFile.Open(str(path), "RECREATE")
    h = ROOT.TH1D("pTmu_reweightedflux_integrated", "flux", len(edges) - 1, array("d", edges))
    for i, x in enumerate(flux, start=1):
        h.SetBinContent(i, float(x))
    h.Write()
    f.Close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--settings", type=Path, required=True)
    ap.add_argument("--events", type=Path, required=True)
    ap.add_argument("--background", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="a new folder")
    a = ap.parse_args(argv)
    st = json.loads(a.settings.read_text())
    if a.out.exists():
        print(f"STOP: {a.out} exists", file=sys.stderr)
        return 3
    for key, path in (("events", a.events), ("background", a.background)):
        if sha256(path) != st["inputs"][key]["sha256"]:
            print(f"STOP: {key} is not the declared file", file=sys.stderr)
            return 4
    ev, bk = (Named(p, st["inputs"][k]["read"]) for k, p in (("events", a.events), ("background", a.background)))
    from programs import PT_EDGES, PZ_EDGES
    if [list(ev[f"edges_{i}"]) for i in (0, 1)] != [[float(x) for x in e] for e in (PT_EDGES, PZ_EDGES)]:
        print("STOP: the event file has other pT or p_parallel bins", file=sys.stderr)
        return 4
    if float(ev["n_nucleons"]) != st["sim"]["n_nucleons"]:       # the 2D driver uses its own number, not a file's
        print("STOP: the event file has another number of nucleons than the 2D driver", file=sys.stderr)
        return 4
    trees, files, pot, info = build(ev, bk, st["sim"])
    a.out.mkdir(parents=True)
    write_flux(a.out / "flux.root", ev["flux"], PT_EDGES)
    names = ["flux.root"]
    for n in ("cv", "momentum"):
        write_root(a.out / f"{n}.root", trees[n], pot, st["sim"]["pot_scale"])
        np.savez(a.out / f"{n}-events.npz", **files[n][0])
        np.savez(a.out / f"{n}-background.npz", **files[n][1])
        names += [f"{n}.root", f"{n}-events.npz", f"{n}-background.npz"]
    np.savez(a.out / "weight.npz", **files["weight"])
    info["sha256"] = {n: sha256(a.out / n) for n in names + ["weight.npz"]}
    info["settings_sha256"] = sha256(a.settings)
    (a.out / "sim.json").write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info))
    return 0


if __name__ == "__main__":
    sys.exit(main())
