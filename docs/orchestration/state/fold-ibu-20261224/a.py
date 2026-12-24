#!/usr/bin/env python3
"""Test A, rules in A-RULES.md: REF-G1's five-observable IBU (32 true cells, five iterations, 135 MeV version), made once more, passed back through the simulated detector and compared with the measured counts; beside it our own result of that version.

    python -I a.py --out NAME.json          (written beside this file; NAME.npz holds the 32 factors and stays private)

The IBU is made by the committed functions in code/ (commit in code-commit.txt, digests checked by them), unchanged. This program only keeps the spectrum that they throw away. Reads events, prints sums only.
"""
import argparse, csv, hashlib, importlib.util, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(HERE, "code")
STAGE = "/home/agent/ibu-chi-data/ki113-rebuild/stage0/"
FILES = {"events": STAGE + "of_inputs_5d.npz", "background": STAGE + "bkg_dump.npz", "ours": STAGE + "data_b-_j-.npz",
         "weights": "/home/agent/ibu-chi-data/copyhome/central-20261222T053427Z/unpacked/ensemble-refree-leg-20261211/main/r1/product/ensemble-columns/data_b-_j-.w.npz",
         "t1h sums": os.path.join(HERE, "../t1h/hist-h-1.npz"), "t1h result": os.path.join(HERE, "../t1h/read-1.json"), "t1h program": os.path.join(HERE, "../t1h/read_h.py"), "t1h step 1": os.path.join(HERE, "../t1h/hist_h.py"),
         "cells": os.path.join(HERE, "../t1h/in/cells.csv"), "views": os.path.join(HERE, "../t1h/in/projection.json"),
         "readout": os.path.join(CODE, "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/a1-read/readout.json")}
SHA = {"events": "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f", "background": "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955",
       "ours": "fb5cc6798b97b5902ad8f0fecbc49990271f7772f98d3063c1dc8596340e680c", "weights": "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5",
       "t1h sums": "605a10a9dcd45235a0e74f2811749e224e085e6bfe98dd954d60c1082920d1bf", "t1h result": "9a2891af760fefcb0e906d7afd9bba064364db57b893221fc86dce1f7d43a4e4", "t1h program": "4e5a30685b64371f66c8f2b185553fc71af6e832aa9a6810fc3be5ffb25293a7", "t1h step 1": "553c038a1357fc87dbdf314a1bca86ac7ab5670c30dbdf5b3c1afff004d973a2",
       "cells": "6a4a4430f4f96014e6fa5163a81943a6481f87a05046666d9db27547d0443017", "views": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2",
       "readout": "4db170d36cffa0be2aeb53926e94158ef4e5e2e1d88fa50dd29baeace8ed6fd7"}
STEPS, AGREE = 5, 1e-6


def stop(why):
    sys.exit("STOP " + why)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def committed():
    """the committed modules, as REF-G1's own program loads them"""
    for d in ("pv-ladder", "", "ibu1", "ref_g1"):
        sys.path.insert(0, os.path.join(CODE, "nd-unfolding", d))
    import ref_g1
    with open(os.path.join(CODE, "nd-unfolding/ref_g1/config.json")) as f:
        cfg = json.load(f)
    return ref_g1, cfg, ref_g1.Lib(cfg)


def t1h():
    s = importlib.util.spec_from_file_location("read_h", FILES["t1h program"])
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def unfold(ref_g1, lib, world, inputs, bkg, steps=STEPS):
    """REF-G1's central(), main variant kept; returns its sixteen cells, the factor of each true cell, and the committed fold in every reconstructed bin"""
    did, seen = lib.prod.did, []
    original = did.ibu

    def keep(R, y, b, prior, n_iter, **kw):
        res = original(R, y, b, prior, n_iter, **kw)
        seen.append((R, y, b, prior, res))
        return res
    did.ibu = keep
    try:
        half = ref_g1.full_half(inputs["MCgen"].shape[0], inputs["w_truth"], inputs["w_reco"])
        arrays, _ = ref_g1.unfold_experiment(world, half, lib.s5n.build_data(inputs, bkg), [steps])
    finally:
        did.ibu = original
    R, y, b, prior, res = seen[0]                                        # n_variants gives "fold" first, "sub" second
    if len(seen) != 2 or not np.array_equal(res.trajectory[0], res.final):
        stop("the committed functions ran in another order than expected")
    ok = world.tflat >= 0                                                # the committed grid drops true cells without simulated events (did.make_grid) and numbers the others anew
    kept = np.bincount(world.coarse_of[world.tflat[ok]], weights=np.asarray(inputs["w_truth"], float)[ok], minlength=world.n_coarse) > 0
    if kept.sum() != len(prior):
        stop("the committed grid kept other true cells than expected")
    factor = np.ones(world.n_coarse)
    factor[kept] = np.divide(res.final, prior, out=np.ones_like(prior), where=prior > 0)
    tmpl = world.reco_hist(bkg["bkg_reco"], np.asarray(bkg["bkg_w"], float))       # the main variant adds the background to the prediction; here only the signal is wanted
    return arrays["F_fold"][0], factor, R @ res.final + b - tmpl


def factors(world, cells):
    """one factor per event: its true cell's; 1 for events whose true values lie outside the grid, as in the IBU's fixed term"""
    return np.append(cells, 1.0)[world.tflat]


def ours(ibu1, world, inputs, xsec):
    """our result over the simulation in every fine true bin. Both go through the committed cross section, so the normalisation cancels"""
    ok = world.tflat >= 0
    u = np.bincount(world.tflat[ok], weights=inputs["w_truth"][ok], minlength=world.n_fine)
    dn = inputs["denom_nd"]
    comp = np.divide(u.reshape(world.shape), dn, out=np.zeros(world.shape), where=dn > 0)
    xs, _ = world.prod.xsec_nd.extract_cross_section_nd(u.reshape(world.shape), comp, inputs["flux"], float(inputs["data_pot"]), float(inputs["n_nucleons"]), world.edges)
    xs = xs.ravel()
    if xsec.shape != xs.shape:
        stop("our result has other bins")
    if np.any(xsec[xs <= 0] > 0):
        stop("our result has a value where the simulation has none")
    return np.divide(xsec, xs, out=np.ones_like(xs), where=xs > 0)


def box_sums(H, r, wr, f, tflat):
    own = wr * f
    return {"F": H.total(r, own), "VF": H.total(r, own ** 2), "U": H.total(np.where(tflat < 0, r, -1), own)}


def compare(T, sets, base, s):
    """T1h's own reading for every set; its description with muon weights is left out"""
    h = {**base, **s, "A": s["F"], "VA": s["VF"]}
    out, controls = {}, {}
    for name, (bins, names, sig) in sets.items():
        res, ctl = T.one(h, bins, names, sig, False)
        res.pop("description, muon weights only")
        out[name], controls[name] = res, all(bool(c[0]) for c in ctl)
    return out, controls


def which(res, key="above the whole"):
    return {k: sorted(v[key]) for k, v in res.items()}


def direct(H, r, wr, push, old):
    """control 4a: the largest difference from T1h's fold and its sum of squares, over the largest box, through box_sums"""
    s = box_sums(H, r, wr, push, np.zeros(len(r), int))
    return [float(np.abs(s[k] - old[k]).max() / old[k].max()) for k in ("F", "VF")]


def missed(res, key="above the whole"):
    return {"sixteen": len(res["sixteen"][key]), "spectra": sum(len(v[key]) for k, v in res.items() if k != "sixteen")}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    a = p.parse_args()
    if a.out != os.path.basename(a.out) or not a.out.endswith(".json"):
        stop("--out is a file name ending in .json")
    target = os.path.join(HERE, a.out)
    if os.path.lexists(target) or os.path.lexists(target[:-5] + ".npz"):
        stop("the output exists already")
    for k in FILES:
        if sha(FILES[k]) != SHA[k]:
            stop(f"{k}: another sha256")
    ref_g1, cfg, lib = committed()
    ibu1, T = ref_g1.ibu1, t1h()
    H = T.H
    contract = json.load(open(os.path.join(CODE, lib.ibu1_cfg["contract"]["path"])))
    inputs, bkg = ibu1.load_inputs(lib.prod, lib.ibu1_cfg, FILES["events"], FILES["background"])
    world = ref_g1.worlds(lib, cfg, inputs, contract)[1]
    ctl = {}

    r = H.box(inputs["MCreco"])
    r[~inputs["pass_reco"].astype(bool)] = -1
    wr = np.asarray(inputs["w_reco"], float)
    old = np.load(FILES["t1h sums"], allow_pickle=False)
    base = {k: old[k] for k in ("N", "B", "VB", "S", "VS")}
    ctl["1 the same boxes as in T1h: counts, background, simulation"] = [float(np.abs(H.total(H.box(np.asarray(inputs["measured"], float))) - old["N"]).max()), float(np.abs(H.total(H.box(np.asarray(bkg["bkg_reco"], float)), np.asarray(bkg["bkg_w"], float)) - old["B"]).max()),
                                                                     float(np.abs(H.total(r, wr) - old["S"]).max() / old["S"].max())]
    ok1 = ctl["1 the same boxes as in T1h: counts, background, simulation"]

    sixteen, cell, fold = unfold(ref_g1, lib, world, inputs, bkg)
    with np.load(FILES["ours"], allow_pickle=False) as z:
        xsec = np.asarray(z["xsec_flat"], float)
    delta = json.load(open(FILES["readout"]))["printed_beside_R1"]["every_k_and_variant_delta_over_e"]["fold_K5"]
    want = (world.U @ xsec) * (1 + np.array(delta))
    ctl["2 the sixteen committed cells come back, largest relative difference"] = float(np.abs(sixteen / want - 1).max())

    fe = factors(world, cell[world.coarse_of])
    mine = np.bincount(world.rflat[world.rflat >= 0], weights=(wr * fe)[world.rflat >= 0], minlength=world.n_fine)
    ctl["3 event weights give the IBU's own fold, largest difference over the largest bin"] = float(np.abs(mine - fold).max() / fold.max())

    with open(FILES["cells"]) as f:
        sets, hits, ix = T.grids(list(csv.DictReader(f)))
    sets.update(T.spectra(ix, json.load(open(FILES["views"]))["views"]))
    results, seen = {}, {}
    results["IBU"], seen["IBU"] = compare(T, sets, base, box_sums(H, r, wr, fe, world.tflat))
    results["ours"], seen["ours"] = compare(T, sets, base, box_sums(H, r, wr, factors(world, ours(ibu1, world, inputs, xsec)), world.tflat))

    with np.load(FILES["weights"], allow_pickle=False) as z:               # control 4: version 2's weights, by event and averaged in the same fine bins
        w = np.zeros(len(inputs["w_truth"]))
        w[inputs["pass_truth"].astype(bool)] = np.asarray(z["w"], float)
    wt, ok = np.asarray(inputs["w_truth"], float), world.tflat >= 0
    push = np.divide(w, wt, out=np.zeros_like(w), where=wt > 0)
    up, down = (np.bincount(world.tflat[ok], weights=x[ok], minlength=world.n_fine) for x in (w, wt))
    ctl["4a version 2's weights by event give T1h's fold and its sum of squares, largest difference over the largest box"] = four = direct(H, r, wr, push, old)
    averaged, _ = compare(T, sets, base, box_sums(H, r, wr, factors(world, np.divide(up, down, out=np.ones_like(up), where=down > 0)), world.tflat))
    known = {k: sorted(v["above the whole"]) for k, v in json.load(open(FILES["t1h result"]))["sets"].items()}
    ctl["4b version 2's weights averaged in the fine true bins: cells and bins above the reported uncertainty, and T1h's"] = [which(averaged), known]
    ctl["5 the simulation misfits and a planted 1% is seen, in every set"] = seen

    hard = {"1": ok1[0] == 0 and ok1[1] < 1e-6 and ok1[2] < 1e-9, "2": ctl["2 the sixteen committed cells come back, largest relative difference"] <= AGREE,
            "3": ctl["3 event weights give the IBU's own fold, largest difference over the largest bin"] <= 1e-9, "4a": max(four) <= 1e-9,
            "5": all(all(v.values()) for v in seen.values())}
    average_ok = which(averaged) == known
    print("controls", json.dumps(ctl), json.dumps(hard), "averaging allowed:", average_ok)
    if not all(hard.values()):
        stop("a control failed, nothing is printed")
    a_, c_ = missed(results["IBU"]), missed(results["ours"])
    text = {"A": a_["sixteen"], "B": a_["spectra"], "C": c_["sixteen"], "D": c_["spectra"]}
    if not average_ok:
        text["C"] = text["D"] = None
    out = {"schema": "science-a/1", "status": "PRELIMINARY", "program_sha256": sha(os.path.abspath(__file__)), "rules_sha256": sha(os.path.join(HERE, "A-RULES.md")), "inputs_sha256": SHA, "controls": ctl, "for the sentence": text,
           "above half of the reported uncertainty": {k: missed(v, "above half of the reported uncertainty") for k, v in results.items()},
           "bins above the reported uncertainty, set by set": {k: which(v) for k, v in results.items()}, "number of them, set by set": {k: {n: len(x) for n, x in which(v).items()} for k, v in results.items()}, "C and D": "from factors averaged in the fine true bins", "true cells with simulated events": int(np.count_nonzero(np.bincount(world.coarse_of[world.tflat[world.tflat >= 0]], minlength=world.n_coarse))), "sentences after the numbers": sentences(text), "sets": results, "version 2, averaged (control 4b)": {k: v["chi2"] for k, v in averaged.items()}}
    with open(target, "x") as f:
        json.dump(out, f, indent=1)
    with open(target[:-5] + ".npz", "xb") as f:
        np.savez_compressed(f, factor=cell)
    print(json.dumps({k: out[k] for k in ("for the sentence", "number of them, set by set", "above half of the reported uncertainty", "sentences after the numbers")}, indent=1))


def sentences(t):
    if t["C"] is None:
        return ["C and D are left out, and with them both conditional sentences"]
    return (["Inside these wide bins, its spectra keep the shape of the simulation."] if t["B"] > t["D"] else []) + (["Agreement with the counts does not show which of the two is closer to the truth."] if t["A"] < t["C"] else [])


if __name__ == "__main__":
    main()
