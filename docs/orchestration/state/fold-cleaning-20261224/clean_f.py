#!/usr/bin/env python3
"""T1f, step 1: repeat only the cleaning of the background and sum the cleaned weights per bin. Rules: T1f-RULES.md beside this file.

    ~/venv-lgbm460/bin/python3 -I clean_f.py --out NAME.npz        (written beside this file)

Opens only two literal paths, read-only, each after its sha256 was checked, and only the members named in the code (no pickle). It lists no folder. Trains one classifier, doesn't save it, and writes sums, never an event.
  R_muon, R_box     cleaned weights per muon bin (T1's 224) and per box (T1h's 1176)
  N, B              measured events and background weight per muon bin, in the five-observable window
"""
import argparse, hashlib, importlib.util, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_p = os.path.join(HERE, "../t1h/hist_h.py")
HIST_H = "553c038a1357fc87dbdf314a1bca86ac7ab5670c30dbdf5b3c1afff004d973a2"
if hashlib.sha256(open(_p, "rb").read()).hexdigest() != HIST_H:
    sys.exit("STOP hist_h.py: another sha256")
_s = importlib.util.spec_from_file_location("hist_h", _p)
H = importlib.util.module_from_spec(_s)
_s.loader.exec_module(H)
FILES = {k: H.FILES[k] for k in ("events", "background")}
SHA = {k: H.SHA[k] for k in FILES}
TREES, SEED = 400, 45
PARAMS = dict(objective="binary", num_leaves=31, learning_rate=0.1, verbose=-1, random_state=SEED, deterministic=True, force_row_wise=True, bin_construct_sample_cnt=2 ** 31 - 1, num_threads=1)


def window(x, grid):
    """s5n_pseudo.fid_mask: lower edge included, upper edge not"""
    m = np.ones(len(x), bool)
    for k, e in enumerate(grid):
        m &= (x[:, k] >= e[0]) & (x[:, k] < e[-1])
    return m


def signed(measured, bkg_reco, bkg_w, grid):
    """s5n_pseudo.build_data and signed_sample: measured events at +1, background at -weight; rows without weight dropped"""
    d, b = measured[window(measured, grid)], window(bkg_reco, grid) & (bkg_w > 0)
    return np.concatenate([d, bkg_reco[b]]).astype(float), np.concatenate([np.ones(len(d)), -bkg_w[b]])


def clean(x, w, trees=TREES):
    """refine_stay_positive: |w| max(2g - 1, 0)"""
    import lightgbm as lgb
    y, a = (w > 0).astype(int), np.abs(w)
    m = lgb.train(PARAMS, lgb.Dataset(x, y, weight=a, params=PARAMS), num_boost_round=trees)
    g = np.clip(m.predict(x, num_threads=1), 1e-6, 1 - 1e-6)
    return a * np.clip(2 * g - 1, 0, None), int((g < .5).sum())


def muon(x):
    i, j = H.index(H.PT, x[:, 0]), H.index(H.PZ, x[:, 1])
    return np.where((i >= 0) & (j >= 0), i * 16 + j, -1)


def sums(measured, bkg_reco, bkg_w, grid, trees=TREES):
    x, w = signed(measured, bkg_reco, bkg_w, grid)
    r, zero = clean(x, w, trees)
    m = muon(x)
    out = {"R_muon": H.total(m, r, 224), "R_box": H.total(H.box(x), r), "N": H.total(m[w > 0], None, 224), "B": H.total(m[w < 0], -w[w < 0], 224)}
    return out, {"measured rows": int((w > 0).sum()), "background rows": int((w < 0).sum()), "cleaned weight on background rows": float(r[w < 0].sum()), "cleaned weight, total": float(r.sum()), "rows set to zero": zero}


def load():
    for k in FILES:
        if H.sha(FILES[k]) != SHA[k]:
            sys.exit(f"STOP {k}: another sha256")
    with np.load(FILES["events"], allow_pickle=False) as z:
        grid = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
        d = z["measured"]
    with np.load(FILES["background"], allow_pickle=False) as z:
        b, w = z["bkg_reco"], np.asarray(z["bkg_w"], float)
    if len(grid) != 5 or d.shape[1] != 5 or b.shape[1] != 5:
        sys.exit("STOP not five observables")
    if not np.isfinite(w).all() or w.min() < 0:
        sys.exit("STOP a background weight below zero or not finite")
    return d, b, w, grid


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    if a.out != os.path.basename(a.out) or not a.out.endswith(".npz"):
        sys.exit("STOP --out is a file name ending in .npz, not a path")
    a.out = os.path.join(HERE, a.out)
    if os.path.lexists(a.out):
        sys.exit("STOP the output exists already")
    import lightgbm
    if lightgbm.__version__ != "4.6.0":
        sys.exit("STOP LightGBM is not 4.6.0")
    out, rows = sums(*load())
    meta = {"schema": "science-t1f-clean/1", "status": "PRELIMINARY", "inputs_sha256": SHA, "program_sha256": H.sha(os.path.abspath(__file__)), "trees": TREES, "params": PARAMS, "lightgbm": lightgbm.__version__, **rows}
    with open(a.out, "xb") as f:
        np.savez_compressed(f, meta=json.dumps(meta), **out)
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
