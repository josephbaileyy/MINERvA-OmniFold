#!/usr/bin/env python3
"""Test A at 139.57 MeV, rules in B-RULES.md: REF-G1-139's five-observable IBU (32 true cells, five iterations), made once more, passed back through the simulated detector and compared with the measured counts; beside it our own result of the same version, event by event.

    python -I b.py --out NAME.json          (written beside this file; NAME.npz holds the 32 factors and stays private)

The IBU is made by the committed functions in code/ (commit in code-commit.txt), unchanged. The steps of 24 December are taken from ../a/a.py, the comparison from ../t1h/read_h.py, both unchanged. Reads events, prints sums only.
"""
import argparse, csv, hashlib, importlib.util, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
UP, CODE = os.path.dirname(HERE), os.path.join(HERE, "code")
HOME = "/home/agent/ibu-chi-data/"
FILES = {"events": HOME + "copyhome/events139-unpacked/of_inputs_5d_v2.npz", "background": HOME + "ki113-rebuild/stage0/bkg_dump.npz",
         "weights": HOME + "copyhome/central-20261222T053427Z/unpacked/ensemble-refree-leg-20261211/main/r1/product/ensemble-columns/data_b-_j-.w.npz",
         "a.py": UP + "/a/a.py", "t1h sums": UP + "/t1h/hist-h-1.npz", "t1h result": UP + "/t1h/read-1.json", "t1h program": UP + "/t1h/read_h.py", "t1h step 1": UP + "/t1h/hist_h.py",
         "readout": HERE + "/in/readout-139.json", "with, cells": HERE + "/in/with-cells.csv", "with, views": HERE + "/in/with-projection.json", "without, cells": HERE + "/in/without-cells.csv", "without, views": HERE + "/in/without-projection.json"}
SHA = {"events": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f", "background": "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955", "weights": "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5",
       "a.py": "c162f9492d00658d0f51f6b6cda5005c667fe6bb19ca187768d60f9d288af0b5", "t1h sums": "605a10a9dcd45235a0e74f2811749e224e085e6bfe98dd954d60c1082920d1bf", "t1h result": "9a2891af760fefcb0e906d7afd9bba064364db57b893221fc86dce1f7d43a4e4",
       "t1h program": "4e5a30685b64371f66c8f2b185553fc71af6e832aa9a6810fc3be5ffb25293a7", "t1h step 1": "553c038a1357fc87dbdf314a1bca86ac7ab5670c30dbdf5b3c1afff004d973a2", "readout": "722f4207664f4f320ad7efbb6b3a29e266de0f15bdf65fb80ea9a75ff007fab5",
       "with, cells": "aac9e77eeaab54d0c02d5f8ac050f37712460876b904986cb3b40c8390ab4063", "with, views": "704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7",
       "without, cells": "191a56fa293248de91fce567311dabee0c069078d8753d4e50a0b4ff20a63b02", "without, views": "b88eeb2d459de545ef9101f8a8f0e32babf00876905d9760f2303d58daf80112"}
CODE_LIST = "9c53486de08ff60ad02fa577d20e5a8a4317b1a97a4e3ae9b37eb050aba33ec9"                                                  # sha256 of code-sums.txt, which names every file in code/
ARRAYS = {"bkg_reco": "951bc82fc78447d14e1e2d35aeb5f7ef9fbb37b735c7cf368b670bfbdd77ceaf", "bkg_w": "632299d09cc0e7445c523e04f9392ba87c62cc3a732b6f3f1b90f79fae57f047"}
SETS, REPEATS, SEED, NEAR, AGREE = ("with", "without"), 1000, 13957, .02, 1e-6
PRINTED = {"sixteen": 2, "spectra": 2}                                     # what the note prints for our own result


def stop(why):
    sys.exit("STOP " + why)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def module(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def committed():
    """ref_g1_139.py with its own configuration; every file in code/ has the sum in code-sums.txt"""
    if sha(os.path.join(HERE, "code-sums.txt")) != CODE_LIST:
        stop("code-sums.txt: another sha256")
    for line in open(os.path.join(HERE, "code-sums.txt")):
        want, rel = line.split()
        if sha(os.path.join(CODE, rel)) != want:
            stop(f"{rel}: another sha256")
    for d in ("pv-ladder", "", "ibu1", "ref_g1_139"):
        sys.path.insert(0, os.path.join(CODE, "nd-unfolding", d))
    import ref_g1_139
    with open(os.path.join(CODE, "nd-unfolding/ref_g1_139/config.json")) as f:
        cfg = json.load(f)
    return ref_g1_139, cfg, ref_g1_139.Lib(cfg)


def load(lib):
    """the committed loader for the events; of the background only the two arrays that are used, each at version 2's sum"""
    inputs = lib.s5c.load_inputs(FILES["events"])
    with np.load(FILES["background"], allow_pickle=False) as z:
        bkg = {k: z[k] for k in ARRAYS}
    for k, want in ARRAYS.items():
        if hashlib.sha256(bkg[k].tobytes()).hexdigest() != want:
            stop(f"{k}: not version 2's background")
    with np.load(FILES["weights"], allow_pickle=False) as z:
        own = np.asarray(z["w"], float)
    return inputs, bkg, own


def push_of(own, inputs):
    """our result's weight of every simulated event over its weight before unfolding"""
    pt, wt = inputs["pass_truth"].astype(bool), np.asarray(inputs["w_truth"], float)
    if own.shape != (int(pt.sum()),) or not np.isfinite(own).all():
        stop("weights: another number of rows, or a value that is not finite")
    w = np.zeros(len(wt))
    w[pt] = own
    if np.any((wt == 0) & (w != 0)):
        stop("weights: not zero where w_truth is zero")
    return w, np.divide(w, wt, out=np.zeros_like(w), where=wt > 0)


def middles(edges):
    """one point inside every fine bin, in the committed order (last variable fastest)"""
    m = np.meshgrid(*[(np.asarray(e[:-1], float) + np.asarray(e[1:], float)) / 2 for e in edges], indexing="ij")
    return np.stack([x.ravel() for x in m], 1)


def look(T, sets, base, s):
    """second calculation: {set: (used, misfit, statistical error, reported uncertainty)}, relative to the fold, without T1h's functions"""
    y, v = base["N"] - base["B"], base["N"] + base["VB"] + s["VF"]
    out = {}
    for name, (bins, names, sig) in sets.items():
        on = bins >= 0
        add = lambda x: np.bincount(bins[on], x[on], len(names))
        f = add(s["F"])
        with np.errstate(divide="ignore", invalid="ignore"):
            out[name] = add(base["N"]) >= 1000, add(y) / f - 1, np.sqrt(add(v)) / f, np.asarray(sig)
    return out


def misses(seen):
    """bins missed by more than the reported uncertainty and by more than three statistical errors"""
    return {k: use & (np.abs(m) > sig) & (np.abs(m) > 3 * e) for k, (use, m, e, sig) in seen.items()}


def two(x):
    """[cells, bins of the spectra]"""
    return [int(x["sixteen"].sum()), int(sum(v.sum() for k, v in x.items() if k != "sixteen"))]


def close(seen, sets):
    """bins whose status would change if a limit moved by 2%"""
    out = []
    for k, (use, m, e, sig) in seen.items():
        a = np.abs(m)
        now = (a > sig) & (a > 3 * e)
        lo, hi = ((a > sig * x) & (a > 3 * e * x) for x in (1 - NEAR, 1 + NEAR))
        out += [f"{k}: {sets[k][1][i]}: {100 * m[i]:.2f}% of {100 * sig[i]:.2f}%" for i in np.flatnonzero(use & ((lo != now) | (hi != now)))]
    return out


def outcome(ibu, us):
    """director-note's outcomes 1 to 4"""
    (A, B), (a, b) = ibu, us
    if (A, B) == (a, b):
        return 3
    return 1 if A <= a and B <= b else 2 if A >= a and B >= b else 4


def made_up(did, kept, boxes, table, sets, base, T, expected, real, rng, repeats=REPEATS):
    """The same IBU on counts drawn from a known truth: how many cells and bins it misses when nothing is wrong.

    kept: the committed response, known term and prior; expected: mean counts (signal and background) in every fine reconstructed bin;
    table: simulated weight and its square, by box and true cell (the last column: events without a true bin)"""
    R, b, prior, alive = kept
    one, two_ = table
    out = {k: [] for k in sets}
    often = {k: {n: np.zeros(len(s[1]), int) for n, s in sets[k].items()} for k in sets}
    for i in range(repeats + 1):
        y = expected if i == 0 else rng.poisson(expected).astype(float)      # number 0: the mean counts themselves
        res = did.ibu(R, y, b, prior, 5, maps=np.eye(len(prior)), record=(5,))
        f = np.ones(one.shape[1])
        f[np.flatnonzero(alive)] = np.divide(res.final, prior, out=np.ones_like(prior), where=prior > 0)
        s = {"F": one @ f, "VF": two_ @ f ** 2}
        N = np.bincount(boxes, y, len(base["B"]))
        for k in sets:
            m = misses(look(T, sets[k], {**base, "N": N}, s))
            out[k].append(two(m))
            if i:
                for n in m:
                    often[k][n] += m[n]
    text = {}
    for k in sets:
        x = np.array(out[k][1:])
        text[k] = {"on the mean counts [cells, bins]": out[k][0], "mean": [round(float(v), 2) for v in x.mean(0)], "middle 95%": [[int(np.quantile(x[:, j], q, method="inverted_cdf")) for q in (.025, .975)] for j in (0, 1)],
                   "share of the repeats with at least as many as on the real counts": [round(float((x[:, j] >= real[k][j]).mean()), 3) for j in (0, 1)],
                   "missed in at least half of the repeats": [f"{n}: {sets[k][n][1][i]}" for n in often[k] for i in np.flatnonzero(2 * often[k][n] >= repeats)],
                   "reading": ["above what this IBU misses when nothing is wrong" if real[k][j] > np.quantile(x[:, j], .975, method="inverted_cdf") else "no more than this IBU can miss when nothing is wrong" for j in (0, 1)]}
    return text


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
    A, T = module("a_prog", FILES["a.py"]), module("read_h", FILES["t1h program"])
    H = T.H
    ref, cfg, lib = committed()
    ibu1, did = ref.ibu1, lib.prod.did
    contract = json.load(open(os.path.join(CODE, lib.ibu1_cfg["contract"]["path"])))
    inputs, bkg, own = load(lib)
    world = ref.worlds(lib, cfg, inputs, contract)[1]
    ctl = {}

    # the boxes, the counts and the fine bins
    r = H.box(inputs["MCreco"])
    r[~inputs["pass_reco"].astype(bool)] = -1
    wr, wb = np.asarray(inputs["w_reco"], float), np.asarray(bkg["bkg_w"], float)
    old = np.load(FILES["t1h sums"], allow_pickle=False)
    base = {k: old[k] for k in ("N", "B", "VB", "S", "VS")}
    boxes = H.box(middles(inputs["edges"]))
    y = world.reco_hist(inputs["measured"], np.ones(len(inputs["measured"])))
    tmpl = world.reco_hist(bkg["bkg_reco"], wb)
    ctl["1 counts, background and simulation in every box as in T1h; the fine bins add up to the boxes"] = one = [float(np.abs(H.total(H.box(np.asarray(inputs["measured"], float))) - old["N"]).max()), float(np.abs(H.total(H.box(np.asarray(bkg["bkg_reco"], float)), wb) - old["B"]).max()),
        float(np.abs(H.total(r, wr) - old["S"]).max() / old["S"].max()), int((boxes < 0).sum()), float(np.abs(np.bincount(boxes[boxes >= 0], y[boxes >= 0], H.NBOX) - old["N"]).max())]

    # the IBU, once
    seen, original = [], did.ibu

    def keep(R, y_, b, prior, n, **kw):
        seen.append((R, y_, b, prior))
        return original(R, y_, b, prior, n, **kw)
    did.ibu = keep
    try:
        sixteen, cell, fold = A.unfold(ref, lib, world, inputs, bkg)
    finally:
        did.ibu = original
    R, y_used, b, prior = seen[0]
    ok, wt = world.tflat >= 0, np.asarray(inputs["w_truth"], float)
    alive = np.bincount(world.coarse_of[world.tflat[ok]], weights=wt[ok], minlength=world.n_coarse) > 0
    w, push = push_of(own, inputs)
    u, v = (np.bincount(world.tflat[ok], weights=x[ok], minlength=world.n_fine) for x in (wt, w))
    ours = ibu1.extract(world, v, u)                                        # our sixteen cells from the weights, by the committed extraction
    delta = np.array(json.load(open(FILES["readout"]))["printed_beside_R1"]["every_k_and_variant_delta_over_e"]["fold_K5"])
    ctl["2a the sixteen cells of the IBU come back, largest relative difference"] = c2a = float(np.abs(sixteen / (ours * (1 + delta)) - 1).max())
    printed = np.array([float(x["f_cm2_per_nucleon"]) for x in csv.DictReader(open(FILES["with, cells"]))])
    ctl["2b our own sixteen cells come back, largest relative difference"] = c2b = float(np.abs(ours / printed - 1).max())
    fe = A.factors(world, cell[world.coarse_of])
    mine = np.bincount(world.rflat[world.rflat >= 0], weights=(wr * fe)[world.rflat >= 0], minlength=world.n_fine)
    ctl["3 event weights give the IBU's own fold, largest difference over the largest bin"] = c3 = float(np.abs(mine - fold).max() / fold.max())
    ctl["4 our result's weights give T1h's fold and its sum of squares, largest difference over the largest box"] = c4 = A.direct(H, r, wr, push, old)

    # the comparison, with both uncertainties
    sets, known = {}, {k: sorted(x["above the whole"]) for k, x in json.load(open(FILES["t1h result"]))["sets"].items()}
    for k in SETS:
        with open(FILES[k + ", cells"]) as f:
            sets[k], _, ix = T.grids(list(csv.DictReader(f)))
        sets[k].update(T.spectra(ix, json.load(open(FILES[k + ", views"]))["views"]))
    folds = {"IBU": A.box_sums(H, r, wr, fe, world.tflat), "ours": A.box_sums(H, r, wr, push, world.tflat)}
    full, ways, same, sees = {}, {}, {}, {}
    for k in SETS:
        for who in folds:
            res, ok5 = A.compare(T, sets[k], base, folds[who])
            mine_ = misses(look(T, sets[k], base, folds[who]))
            full[f"{who}, {k}"], ways[f"{who}, {k}"] = res, two(mine_)
            same[f"{who}, {k}"] = {n: sorted(sets[k][n][1][i] for i in np.flatnonzero(mine_[n])) for n in mine_} == A.which(res)
            sees[f"{who}, {k}"] = all(ok5.values())
    ctl["5 the simulation misfits and a planted 1% is seen, in every set"] = sees
    ctl["6 the second count gives the same cells and bins, by name"] = same

    # the short way for made-up counts gives the same factors and folds as the long way
    cells33 = np.append(world.coarse_of, 32)[world.tflat]
    inside = r >= 0
    table = [np.bincount(r[inside] * 33 + cells33[inside], weights=x[inside], minlength=H.NBOX * 33).reshape(H.NBOX, 33) for x in (wr, wr ** 2)]
    again = original(R, y, b, prior, 5, maps=np.eye(len(prior)), record=(5,))
    f33 = np.ones(33)
    f33[np.flatnonzero(alive)] = np.divide(again.final, prior, out=np.ones_like(prior), where=prior > 0)
    ctl["7 the short way for made-up counts gives the same factors and folds"] = c7 = [float(np.abs(f33[:32] / cell - 1).max()), float(np.abs(table[0] @ f33 - folds["IBU"]["F"]).max() / folds["IBU"]["F"].max()), float(np.abs(table[1] @ f33 ** 2 - folds["IBU"]["VF"]).max() / folds["IBU"]["VF"].max())]

    hard = {"1": one[0] == 0 and one[1] < 1e-6 and one[2] < 1e-9 and one[3] == 0 and one[4] == 0, "2a": c2a <= AGREE, "2b": c2b <= AGREE, "3": c3 <= 1e-9, "4": max(c4) <= 1e-9, "5": all(sees.values()), "6": all(same.values()), "7": max(c7) <= 1e-9}
    print("controls", json.dumps(ctl), json.dumps(hard))
    if not all(hard.values()):
        stop("a control failed, no result is printed")
    for k in SETS:
        if ways[f"ours, {k}"] != [PRINTED["sixteen"], PRINTED["spectra"]] or A.which(full[f"ours, {k}"]) != known:
            print(json.dumps({k: A.which(full[f"ours, {k}"])}))
            stop(f"our own result, {k} the scaling, misses other cells or bins than the note prints: tell the director first")

    # made-up counts with a known truth
    real = {k: ways[f"IBU, {k}"] for k in SETS}
    in_ = world.rflat >= 0
    truths = {"our result as the truth": push, "the simulation as the truth": np.ones(len(wt))}
    made = {}
    for i, (name, g) in enumerate(truths.items()):
        mean = np.bincount(world.rflat[in_], weights=(wr * g)[in_], minlength=world.n_fine) + tmpl
        made[name] = made_up(did, (R, b, prior, alive), boxes, table, sets, base, T, mean, real, np.random.default_rng([SEED, i]))

    out = {"schema": "science-b/1", "status": "PRELIMINARY", "program_sha256": sha(os.path.abspath(__file__)), "rules_sha256": sha(os.path.join(HERE, "B-RULES.md")), "inputs_sha256": SHA, "code_list_sha256": CODE_LIST, "controls": ctl,
           "missed [regions, bins of the spectra]": ways, "outcome of director-note's page": {k: outcome(real[k], ways[f"ours, {k}"]) for k in SETS},
           "missed, by name": {k: A.which(x) for k, x in full.items()}, "within 2% of the limit": {f"{who}, {k}": close(look(T, sets[k], base, folds[who]), sets[k]) for who in folds for k in SETS},
           "above half of the reported uncertainty [regions, bins]": {k: list(A.missed(x, "above half of the reported uncertainty").values()) for k, x in full.items()},
           "made-up counts, nothing wrong": made, "repeats and seed": [REPEATS, SEED], "true cells with simulated events": int(alive.sum()), "sets": full}
    with open(target, "x") as f:
        json.dump(out, f, indent=1)
    with open(target[:-5] + ".npz", "xb") as f:
        np.savez_compressed(f, factor=cell)
    print(json.dumps({k: out[k] for k in ("missed [regions, bins of the spectra]", "outcome of director-note's page", "missed, by name", "within 2% of the limit", "made-up counts, nothing wrong")}, indent=1))


if __name__ == "__main__":
    main()
