#!/usr/bin/env python3
"""W-redundancy check (the director, 12-03; item 5 before posting): how much does truth W carry beyond (pT, p||, q3)?

usage: w_redundancy.py NPZ EXPECT_SHA256 OUT_JSON [--n 1000000] [--seed 20261203]

Input: run1's A1 output of_inputs_5d_v2.npz (local copy; manifest #1658). Only MCgen, pass_truth, w_truth, edges_0..4,
nedges and axes are read; axes is checked from its pickle OPCODES (never unpickled). MCgen's columns are
[pt, pz, *axes] (nd-unfolding/eavail139_patch.py: np.column_stack([truth_pt, truth_pz, *truth_extras])).

Truth definitions (MINERvA101/.../event/CVUniverse.h; 3d-unfolding/genie/gen_to_xsec5d.py):
  q3 = PlotUtils Getq3True = |k - k'| with the generator neutrino direction;
  W  = GetTrueExperimentersW = sqrt(M^2 + 2 M (Enu - Emu) - Q2exp), Q2exp = 4 Enu Emu sin^2(theta/2), M = struck nucleon;
  pT, p|| = GetMuonPTTrue/PzTrue (theta from the beam axis).
Hypothesis: Enu = p|| + sqrt(q3^2 - pT^2) (neutrino along the beam axis), so W ~ f(pT, p||, q3; Mbar).

S1  W_pred against the recorded W (two forms: the CVU experimenters form, and (Mbar + nu)^2 - q3^2).
S2  in the 5D reporting grid and the sixteen-cell (H2) grid: W variance explained by the (pT, p||, q3) cell; the
    within-cell W width against the W bin width; W boundaries each cell's central 98% straddles; and, in the binning,
    the conditional entropy H(W bin | cell) / H(W bin) (the fraction of the W-bin information NOT fixed by the cell).
S3  the same S2 for E_avail (positive control: it should NOT be determined).
All statistics are w_truth-weighted over a uniform subsample of pass_truth events inside the fine grid.
"""
import argparse
import hashlib
import io
import json
import pickletools
import sys
import zipfile
from pathlib import Path

import numpy as np
from numpy.lib import format as npf

FINE = {  # nd-unfolding/s5p_stage1_inspect.py FINE; checked against the file's edges_0..4
    "pt": [0.0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5],
    "pz": [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0],
    "eavail": [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0],
    "q3": [0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0],
    "W": [0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0],
}
H2_EDGES = {"pt": [0.0, 0.7, 4.5], "pz": [1.5, 4.5, 60.0], "eavail": [0.0, 0.8, 100.0],  # s5p_stage1_inspect.H2_EDGES
            "q3": [0.0, 2.0, 100.0], "W": [0.0, 1.8, 100.0]}
AXES = ("pt", "pz", "eavail", "q3", "W")
M_N, M_P = 0.93956536, 0.938272013            # GeV, CVUniverse.h M_n, M_p
M_BAR = (1.5 * M_N + M_P) / 2.5               # CVUniverse.h M_nucleon
M_MU = 0.1056583755                           # GeV
MIN_CELL = 50                                 # subsampled events for a cell's width / straddle statistics


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def axes_from_opcodes(npz):
    """The axes strings, read from the pickle's opcodes without unpickling."""
    with zipfile.ZipFile(npz) as z, z.open("axes.npy") as f:
        v = npf.read_magic(f)
        npf._read_array_header(f, v)
        data = f.read()
    s = [arg for op, arg, _ in pickletools.genops(io.BytesIO(data)) if op.name in ("BINUNICODE", "SHORT_BINUNICODE")]
    if s[:2] != ["O8", "|"]:
        raise SystemExit(f"REFUSED: unexpected axes pickle strings {s}")
    return s[2:]


def bin_index(x, e):
    """histogramdd semantics: right-open, last edge closed; -1 outside."""
    e = np.asarray(e)
    i = np.searchsorted(e, x, side="right") - 1
    i = np.where(x == e[-1], len(e) - 2, i)
    return np.where((i >= 0) & (i < len(e) - 1), i, -1)


def wq(x, w, q):
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return float(np.interp(q * c[-1], c, x[o]))


def wvar(x, w):
    m = np.average(x, weights=w)
    return float(np.average((x - m) ** 2, weights=w))


def entropy(p):
    p = p[p > 0]
    p = p / p.sum()
    return float(-(p * np.log2(p)).sum())


def cond_stats(y, w, cell, ybin, ny, yedges):
    """S2 for one target y in one grid: variance explained, width vs bin width, straddles, H(ybin | cell) / H(ybin)."""
    vt = wvar(y, w)
    cells = np.unique(cell)
    within, wtot = 0.0, w.sum()
    joint = np.zeros((len(cells), ny))
    width_rows, straddle = [], []
    interior = np.asarray(yedges[1:-1])
    for j, c in enumerate(cells):
        s = cell == c
        ws, ys = w[s], y[s]
        within += ws.sum() * (wvar(ys, ws) if s.sum() > 1 else 0.0)
        np.add.at(joint[j], ybin[s], ws)
        if s.sum() >= MIN_CELL:
            lo, med, hi = wq(ys, ws, 0.01), wq(ys, ws, 0.5), wq(ys, ws, 0.99)
            q16, q84 = wq(ys, ws, 0.16), wq(ys, ws, 0.84)
            kb = bin_index(np.array([med]), yedges)[0]
            bw = yedges[kb + 1] - yedges[kb]
            width_rows.append((ws.sum(), q84 - q16, bw, (q84 - q16) / bw))
            straddle.append((ws.sum(), int(((interior > lo) & (interior < hi)).sum())))
    py = joint.sum(0)
    hy = entropy(py)
    hcond = sum(joint[j].sum() / joint.sum() * entropy(joint[j]) for j in range(len(cells)) if joint[j].sum() > 0)
    modal = joint.max(1).sum() / joint.sum()
    wr = np.array(width_rows)
    st = np.array(straddle)
    counts = {int(k): float(st[st[:, 1] == k, 0].sum() / st[:, 0].sum()) for k in np.unique(st[:, 1])}
    return {
        "n_cells_occupied": int(len(cells)), "n_cells_ge_min": int(len(wr)),
        "variance_explained": 1.0 - within / wtot / vt,
        "H_bin_bits": hy, "H_bin_given_cell_bits": hcond, "info_fraction_not_fixed_by_cell": hcond / hy,
        "modal_bin_fraction": float(modal),
        "median_cell_width_68": wq(wr[:, 1], wr[:, 0], 0.5), "median_width_over_binwidth": wq(wr[:, 3], wr[:, 0], 0.5),
        "boundaries_straddled_by_central98_weight_fraction": counts,
        "mean_boundaries_straddled": float(np.average(st[:, 1], weights=st[:, 0])),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("npz")
    ap.add_argument("expect_sha256")
    ap.add_argument("out")
    ap.add_argument("--n", type=int, default=1_000_000)
    ap.add_argument("--seed", type=int, default=20261203)
    a = ap.parse_args()
    if Path(a.npz).name == "of_inputs_5d.npz":
        raise SystemExit("REFUSED: of_inputs_5d.npz is the protected original")
    if Path(a.out).exists():
        raise SystemExit(f"REFUSED: {a.out} exists")
    got = sha256(a.npz)
    if got != a.expect_sha256:
        raise SystemExit(f"REFUSED: sha256 {got} != {a.expect_sha256}")
    names = ["pt", "pz"] + axes_from_opcodes(a.npz)
    if names != list(AXES):
        raise SystemExit(f"REFUSED: columns {names}, need {list(AXES)}")
    z = np.load(a.npz, allow_pickle=False)
    if int(z["nedges"]) != 5:
        raise SystemExit("REFUSED: nedges != 5")
    for k, ax in enumerate(AXES):
        if not np.array_equal(np.asarray(z[f"edges_{k}"], float), np.asarray(FINE[ax])):
            raise SystemExit(f"REFUSED: edges_{k} differ from FINE[{ax}]")
    G = np.asarray(z["MCgen"])
    pt_ok = np.asarray(z["pass_truth"])
    wt = np.asarray(z["w_truth"])
    n_all = G.shape[0]
    fine = np.stack([bin_index(G[:, k].astype(np.float64), FINE[ax]) for k, ax in enumerate(AXES)], 1)
    pool = np.flatnonzero(pt_ok & (fine >= 0).all(1) & np.isfinite(G).all(1))
    rng = np.random.default_rng(a.seed)
    sel = np.sort(rng.choice(pool, size=min(a.n, len(pool)), replace=False))
    X = G[sel].astype(np.float64)
    w = wt[sel]
    fb = fine[sel]
    pT, pz, ea, q3, W = (X[:, k] for k in range(5))
    del G

    # ---- S1
    p = np.hypot(pT, pz)
    emu = np.sqrt(p * p + M_MU * M_MU)
    rad = q3 * q3 - pT * pT
    ok_rad = rad >= 0
    enu = pz + np.sqrt(np.where(ok_rad, rad, np.nan))
    nu = enu - emu
    cos = pz / p
    q2exp = 2.0 * enu * emu * (1.0 - cos)
    w2_cvu = M_BAR ** 2 + 2.0 * M_BAR * nu - q2exp
    w2_q3 = (M_BAR + nu) ** 2 - q3 * q3
    s1 = {"n": int(len(W)), "q3_lt_pT_fraction": float(1 - ok_rad.mean())}
    for form, w2 in (("cvu_experimenters", w2_cvu), ("mbar_plus_nu_sq_minus_q3sq", w2_q3)):
        good = ok_rad & (w2 >= 0)
        wp = np.sqrt(np.where(good, w2, np.nan))
        g, d = good, (wp - W)
        ww = w[g]
        dd, Wg = d[g], W[g]
        r2 = 1.0 - np.sum(ww * dd ** 2) / np.sum(ww * (Wg - np.average(Wg, weights=ww)) ** 2)
        core = Wg < 3.0
        same_fine = bin_index(wp[g], FINE["W"]) == bin_index(Wg, FINE["W"])
        same_h2 = bin_index(wp[g], H2_EDGES["W"]) == bin_index(Wg, H2_EDGES["W"])
        s1[form] = {
            "defined_fraction": float(good.mean()),
            "rms_dW_GeV": float(np.sqrt(np.average(dd ** 2, weights=ww))),
            "mean_dW_GeV": float(np.average(dd, weights=ww)),
            "p99_abs_dW_GeV": wq(np.abs(dd), ww, 0.99),
            "p50_abs_dW_GeV": wq(np.abs(dd), ww, 0.50),
            "R2": float(r2),
            "rms_dW_GeV_W_lt_3": float(np.sqrt(np.average(dd[core] ** 2, weights=ww[core]))),
            "p99_abs_dW_GeV_W_lt_3": wq(np.abs(dd[core]), ww[core], 0.99),
            "same_fine_W_bin_fraction": float(np.average(same_fine, weights=ww)),
            "same_h2_W_side_fraction": float(np.average(same_h2, weights=ww)),
        }

    # ---- S2 / S3: cells in (pT, p||, q3)
    cell5 = np.ravel_multi_index((fb[:, 0], fb[:, 1], fb[:, 3]), (14, 16, 7))
    h2 = np.stack([bin_index(X[:, k], H2_EDGES[ax]) for k, ax in enumerate(AXES)], 1)
    cell16 = np.ravel_multi_index((h2[:, 0], h2[:, 1], h2[:, 3]), (2, 2, 2))
    out = {"S2_W": {}, "S3_eavail": {}}
    for gname, cell, edges in (("5d_reporting_grid", cell5, FINE), ("sixteen_cell_h2_grid", cell16, H2_EDGES)):
        for key, k, ax in (("S2_W", 4, "W"), ("S3_eavail", 2, "eavail")):
            yb = bin_index(X[:, k], edges[ax])
            out[key][gname] = cond_stats(X[:, k], w, cell, yb, len(edges[ax]) - 1, np.asarray(edges[ax], float))
    # sixteen-cell detail: each (pT, p||, q3) H2 box, its W<1.8 weight fraction and central-98% W range
    detail = []
    for c in range(8):
        s = cell16 == c
        i, j, k = np.unravel_index(c, (2, 2, 2))
        row = {"pt": H2_EDGES["pt"][i:i + 2], "pz": H2_EDGES["pz"][j:j + 2], "q3": H2_EDGES["q3"][k:k + 2],
               "n": int(s.sum())}
        if s.sum() >= MIN_CELL:
            row.update({"weight_fraction": float(w[s].sum() / w.sum()),
                        "W_lt_1p8_fraction": float(np.average(W[s] < 1.8, weights=w[s])),
                        "Eavail_lt_0p8_fraction": float(np.average(ea[s] < 0.8, weights=w[s])),
                        "W_p01_p99": [wq(W[s], w[s], 0.01), wq(W[s], w[s], 0.99)]})
        detail.append(row)
    rec = {
        "schema": "w-redundancy/1",
        "input": {"path_basename": Path(a.npz).name, "sha256": got, "rows": int(n_all), "pool": int(len(pool)),
                  "columns": names, "keys_read": ["axes (opcodes only)", "nedges", "edges_0..4", "MCgen", "pass_truth",
                                                  "w_truth"]},
        "code_sha256": sha256(__file__), "seed": a.seed, "n_requested": a.n, "n_used": int(len(sel)),
        "constants_GeV": {"M_bar": M_BAR, "M_mu": M_MU}, "min_cell_events": MIN_CELL,
        "S1": s1, **out, "sixteen_cell_boxes": detail,
    }
    Path(a.out).write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
