#!/usr/bin/env python3
"""Second calculation for FEATURES-139 (RULES.md 57cd4380, section 9): every number again from the saved cross sections, without the first program's code.

    second.py PRODUCTS_DIR muon_bins_205.json        prints nothing but the largest difference from numbers.json and what disagrees; SECOND.json holds the numbers

It reads xsec_flat and xtrue_flat of the ten products and numbers.json. The edges are typed here from the W test's declaration and program. CANNOT AUTHORIZE: a sentence of the note."""
import json, sys
from pathlib import Path
import numpy as np
E = {"pT": [0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5], "pparallel": [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
     "eavail": [0, .1, .2, .4, .8, 1.5, 3, 100], "q3": [0, .2, .4, .6, .8, 1.2, 2, 100], "W": [0, 1.1, 1.4, 1.8, 2.2, 3, 100]}
FEATURES = {"pT": "muon205", "pparallel": "muon205", "Eavail": "eavail", "q3": "q3", "W": "W"}
RES, W_TEST, TOL = ("res005", "res010", "res030"), 0.17932859807569795, 1e-9


def spectra(flat, muon):
    w = [np.diff(np.array(v, float)) for v in E.values()]
    n = np.einsum("abcde,a,b,c,d,e->abcde", np.asarray(flat, float).reshape([len(x) for x in w]), *w)
    m = np.einsum("abcde->ab", n)
    keep = np.zeros(m.size, bool); keep[muon] = True
    m205 = np.where(keep.reshape(m.shape), m, 0.0)
    return {"muon205": m.ravel()[keep], "pT": m205.sum(1), "pparallel": m205.sum(0), "eavail": np.einsum("abcde->c", n), "q3": np.einsum("abcde->d", n), "W": np.einsum("abcde->e", n),
            "eavail_q3": np.einsum("abcde->cd", n), "eavail_W": np.einsum("abcde->ce", n)}


def rel(a, b):
    out = np.full(np.shape(a), np.nan); ok = np.asarray(b) > 0
    out[ok] = (a[ok] - b[ok]) / b[ok]
    return out


def rms(x): return float(np.sqrt(np.mean(np.square(x))))


def biggest(x):
    k = np.unravel_index(np.nanargmax(np.abs(x)), x.shape)
    return {"value": float(x[k]), "bin": [int(i) for i in k]}


def feature(name, got, true, nominal):
    s = FEATURES[name]; ok = (true[s] > 0) & (nominal[s] > 0)
    added = np.zeros(ok.shape); added[ok] = np.abs(rel(true[s], nominal[s])[ok])
    here = ok & (added > rms(added[ok]))
    rest = rel(got[s], true[s])
    out = {"ratio": rms(rest[here]) / rms(added[here]), "residual_rms": rms(rest[here]), "feature_rms": rms(added[here]), "feature_bins": np.flatnonzero(here).tolist(), "unfolded_over_true": rest + 1,
           "median_absolute_residual": float(np.nanmedian(np.abs(rest))), "largest_residual": {k: biggest(rel(got[k], true[k])) for k in ("pT", "pparallel", "eavail", "q3", "W")}}
    if name in ("Eavail", "q3", "W"):
        out |= {f"residuals_{k}": rel(got[k], true[k]) for k in ("eavail_q3", "eavail_W")}
    return out | ({"ratio_minus_W_test": out["ratio"] - W_TEST} if name == "W" else {})


def moved(a, b):
    return {"median_absolute_muon205": float(np.nanmedian(np.abs(rel(a["muon205"], b["muon205"])))), "largest": {k: biggest(rel(a[k], b[k])) for k in ("muon205", "eavail", "q3", "W")}}


def compare(mine, theirs, path=""):
    """(largest difference, where they disagree) over everything in mine."""
    if isinstance(mine, dict):
        r = [compare(v, theirs[k], f"{path}/{k}") for k, v in mine.items()]
        return max([x[0] for x in r], default=0.0), [w for x in r for w in x[1]]
    a, b = np.array(mine, float), np.array(theirs, float)
    if a.shape != b.shape or not np.array_equal(np.isnan(a), np.isnan(b)):
        return float("inf"), [path]
    d = float(np.nanmax(np.abs(a - b))) if a.size else 0.0
    return d, [path] if d > TOL else []


def main(folder, muon_file):
    folder = Path(folder); muon = np.array(json.loads(Path(muon_file).read_text())["cells"]); assert len(set(muon.tolist())) == 205
    first = json.loads((folder / "numbers.json").read_text()); small = first["too_small"]; S = {}
    for n in ("control1", "control2", *FEATURES, *RES):
        if n in small:
            continue
        with np.load(folder / f"{n}.npz", allow_pickle=False) as z:
            S[n] = [spectra(z[k], muon) for k in ("xsec_flat", "xtrue_flat")]; raw = (z["xsec_flat"].tobytes(), z["xtrue_flat"].tobytes())
        if n == "control1": c1 = raw
        if n == "control2": assert raw == c1, "the controls differ"; true2 = raw[1]
        if n in RES: assert raw[1] == true2, f"{n}: the truth changed"
    base = S["control2"]
    mine = {"features": {n: feature(n, *S[n], base[1]) for n in FEATURES if n in S}, "resolution": {n: {"residual": moved(*S[n]), "shift": moved(S[n][0], base[0])} for n in ("control2", *RES)}}
    d, bad = compare(mine, first)
    with open(folder / "SECOND.json", "x") as f:
        json.dump(mine, f, indent=1, default=lambda x: [[None if np.isnan(v) else float(v) for v in r] for r in x] if x.ndim > 1 else [None if np.isnan(v) else float(v) for v in x])
    print(f"largest difference from the first program: {d:.1e}; disagree: {', '.join(bad) or 'nothing'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
