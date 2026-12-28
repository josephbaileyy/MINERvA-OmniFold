"""CLOSURE-139, hadronic spectra of the five generator truths: review's own calculation (FIVE-TRUTHS-AMENDMENT-2.md d6e8c223..., ruling in RECORD.md).

    recalc-finer.py <root of the 80 files> <list of 80> <today's projection.json> <new, scaled> <new, unscaled> <new output file>
    recalc-finer.py --self-test

Opens those files only, each against its sum. Prints no value: it writes one JSON file and prints that file's sum. Written from the text, not from cover_generators.py.
"""
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

SUMS = {"list": "33a2954b61e6577b8d8aac441b2b13c185929783ccfb4b931947afe0f284122b",
        "today": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2",
        "scaled": "704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7",
        "unscaled": "b88eeb2d459de545ef9101f8a8f0e32babf00876905d9760f2303d58daf80112"}
SEED = {"mnvtune_v1": 2170000, "genie_cv": 2170100, "genie_mec": 2170200, "nuwro_cv": 2170300, "gibuu_cv": 2170400}
E = [[0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5],
     [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
     [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]]
VIEW = {"J-Eav-W": (2, 4), "J-Eav-q3": (2, 3), "P-Eav": (2,), "P-q3": (3,), "P-W": (4,)}
NBIN = {"J-Eav-W": 42, "J-Eav-q3": 34, "P-Eav": 7, "P-q3": 7, "P-W": 6}
FIRST = {42: (13, 2), 34: (10, 1), 7: (2, 0), 6: (1, 0)}
SECOND = {42: (18, 4), 34: (15, 4), 7: (4, 1), 6: (4, 1)}
THIN = {2 * 7 + 0, 3 * 7 + 1, 4 * 7 + 3}                             # E_avail bin * 7 + q3 bin
SHARE = {"S1": ("P-Eav", [0, 1, 2, 3]), "S2": ("J-Eav-W", [e * 6 + w for e in (5, 6) for w in (3, 4, 5)]),
         "S3": ("J-Eav-q3", [e * 7 + 2 for e in (0, 1, 2)]), "S4": ("J-Eav-q3", [e * 7 + q for e in (0, 1, 2) for q in (3, 4)])}
REGION = [5, 11, 17]                                                 # (E_avail, W): below 0.4 GeV, above 3 GeV


def stop(ok, what):
    if not ok:
        raise SystemExit("STOP, nothing reported: " + what)


def read(path, want):
    raw = Path(path).read_bytes()
    stop(hashlib.sha256(raw).hexdigest() == want, f"{Path(path).name} has another sum")
    return raw


SHAPE = tuple(len(e) - 1 for e in E)
VOL = np.ones(SHAPE)
for _k, _e in enumerate(E):
    VOL = VOL * np.diff(np.array(_e, float)).reshape([-1 if j == _k else 1 for j in range(5)])


def spectra(flat, low=False):
    """The cross section in every bin of the five spectra (E_avail runs slowest)."""
    x = flat.reshape(SHAPE) * VOL
    if low:
        x = x[:, :12]                                                # p-parallel below 10 GeV/c
    return {v: x.sum(axis=tuple(k for k in range(5) if k not in a)).ravel() for v, a in VIEW.items()}


def uncertainty(doc):
    out = {}
    for v, n in NBIN.items():
        w = doc["views"][v]
        f, s, m = (np.array(q, float) for q in (w["f_B"], w["sigma"], w["sigma_by_block"]["C_model"]))
        c, R = np.array(w["cells"], int), np.array(w["correlation"], float)
        stop(len(c) == n == len(set(c.tolist())) and f.shape == s.shape == m.shape == (n,) and R.shape == (n, n) and (f > 0).all() and (s > 0).all(), f"{v}: the bins")
        stop(np.allclose(np.diag(R), 1) and np.allclose(R, R.T) and (s ** 2 - m ** 2 > 0).all(), f"{v}: correlation or blocks")
        out[v] = {"cells": c, "f": f, "rel": s / f, "model": m / f, "rest": np.sqrt(s ** 2 - m ** 2) / f, "C": R * np.outer(s, s), "prior": np.array(w["prior_tune_v1"], float)}
    for name, (v, sel) in SHARE.items():
        w = out[v]
        m = np.isin(w["cells"], sel).astype(float)
        g = m / w["f"].sum() - m @ w["f"] / w["f"].sum() ** 2
        out[name] = float(np.sqrt(g @ w["C"] @ g))
    return out


def errors(U, T):
    """Both errors of every bin and their standard errors; U and T are 16 x bins. NaN: left out. inf: only the unfolded mean is zero."""
    n = len(U)
    bad = ((U <= 0) | (T <= 0)).any(axis=0)
    u, t = U.mean(axis=0), T.mean(axis=0)
    with np.errstate(all="ignore"):
        a, b = U / T - 1, 1 - T / U
        e = [np.where(bad, u / t - 1, a.mean(axis=0)), np.where(bad, 1 - t / u, b.mean(axis=0))]
        s = [np.where(bad, np.nan, x.std(axis=0, ddof=1) / np.sqrt(n)) for x in (a, b)]
    gone, none = t <= 0, (u <= 0) & (t > 0)
    for x in e:
        x[gone] = np.nan
        x[none] = np.inf
    return e, s, bad, gone


def count(e, sig, keep):
    r = np.abs(e[keep]) / sig[keep]
    r = r[~np.isnan(r)]
    return [int((r > 1).sum()), int((r > 2).sum())]


def grade(U, T, w):
    n = len(w["cells"])
    e, s, bad, gone = errors(U[:, w["cells"]], T[:, w["cells"]])
    every, cells = np.ones(n, bool), w["cells"].tolist()
    mt, mu, tot = T.mean(axis=0), U.mean(axis=0), T.mean(axis=0).sum()
    out = {"zero_bins": [cells[i] for i in np.flatnonzero(bad)], "left_out": [cells[i] for i in np.flatnonzero(gone)]}
    for name, x, se in (("first", e[0], s[0]), ("second", e[1], s[1])):
        r = np.abs(x) / w["rel"]
        c = count(x, w["rel"], every)
        k, k2 = int(np.nanargmax(np.abs(x))), int(np.nanargmax(r))
        less = np.maximum(np.abs(x) - np.nan_to_num(se), 0)
        a, b = FIRST[n]
        out[name] = {"above_1": c[0], "above_2": c[1], "error": x.tolist(), "standard_error": se.tolist(),
                     "largest_error": [float(x[k]), cells[k]], "largest_in_sigma": [float(r[k2]), cells[k2]],
                     "bins_above_2": {str(cells[i]): [float(mu[cells[i]] / mt[cells[i]]), float(mt[cells[i]] / tot)] for i in np.flatnonzero(r > 2)},
                     "reading": "covered" if c[0] == 0 else "as often" if c[0] <= a and c[1] <= b else "not covered",
                     "beyond": bool(c[0] > SECOND[n][0] or c[1] > SECOND[n][1]),
                     "model_only": count(x, w["model"], every), "without_model": count(x, w["rest"], every), "lowered": count(less, w["rel"], every)}
        if n == 34:
            out[name]["without_thin"] = count(x, w["rel"], np.array([c not in THIN for c in cells]))
    return out


def calculate(data, unc):
    res = {}
    for t, d in data.items():
        S = {k: {v: np.array([x[v] for x in d[k]]) for v in VIEW} for k in ("u", "t", "ulow", "tlow")}
        o = {"spectra": {v: grade(S["u"][v], S["t"][v], unc[v]) for v in VIEW}, "shares": {}}
        for name, (v, sel) in SHARE.items():
            u, y = S["u"][v].mean(axis=0), S["t"][v].mean(axis=0)
            x = u[sel].sum() / u.sum() - y[sel].sum() / y.sum()
            o["shares"][name] = {"difference": float(x), "in_sigma": float(x / unc[name]), "shifted": bool(abs(x) > unc[name])}
        u, y = S["u"]["J-Eav-W"].mean(axis=0)[REGION], S["t"]["J-Eav-W"].mean(axis=0)[REGION]
        o["region"] = {"bins": (u / y).tolist(), "sum": float(u.sum() / y.sum())}
        o["distance"] = {v: float(np.nanmax(np.abs(S["t"][v].mean(axis=0)[unc[v]["cells"]] / unc[v]["prior"] - 1) / unc[v]["rel"])) for v in VIEW}
        if t == "gibuu_cv":
            o["below_10"] = {v: grade(S["ulow"][v], S["tlow"][v], unc[v]) for v in VIEW}
        o["named"] = any(g[k]["above_2"] for g in o["spectra"].values() for k in ("first", "second")) or any(x["shifted"] for x in o["shares"].values())
        res[t] = o
    return res


def main(argv, sums=SUMS):
    root, lst, today, scaled, unscaled, out = map(Path, argv)
    stop(not out.exists(), f"{out} exists")
    rows = [ln.split("  ") for ln in read(lst, sums["list"]).decode().splitlines()]
    want = [f"run/pairs/{t}-half/pair_{t}_half_s{s + i}.npz" for t, s in SEED.items() for i in range(16)]
    stop(len(rows) == 80 and {n for _, n in rows} == set(want), "the list isn't the 80 declared files")
    sha = {n: h for h, n in rows}
    unc = {k: uncertainty(json.loads(read(p, sums[k]))) for k, p in (("today", today), ("scaled", scaled), ("unscaled", unscaled))}
    for k in ("scaled", "unscaled"):
        for v in VIEW:
            stop(all(np.allclose(unc[k][v][q], unc["today"][v][q], rtol=1e-12, atol=0) for q in ("cells", "f", "prior", "model")), f"{k}, {v}: more than the uncertainty changed")
    data = {}
    for t, s in SEED.items():
        data[t] = {k: [] for k in ("u", "t", "ulow", "tlow")}
        for i in range(16):
            n = f"run/pairs/{t}-half/pair_{t}_half_s{s + i}.npz"
            with np.load(io.BytesIO(read(root / n, sha[n])), allow_pickle=False) as z:
                stop({"xsec_flat", "xtrue_flat"} <= set(z.files), n + ": an array is missing")
                x, y = np.array(z["xsec_flat"], float), np.array(z["xtrue_flat"], float)
            stop(x.shape == y.shape == (VOL.size,) and np.isfinite(x).all() and np.isfinite(y).all(), n + ": size or values")
            for k, a, l in (("u", x, False), ("t", y, False), ("ulow", x, True), ("tlow", y, True)):
                data[t][k].append(spectra(a, l))
    res = {k: calculate(data, u) for k, u in unc.items()}
    raw = (json.dumps({"program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "counts": res}, indent=1) + "\n").encode()
    with open(out, "xb") as fh:
        fh.write(raw)
    print("written:", out, hashlib.sha256(raw).hexdigest())
    return 0


def self_test():
    """Made-up files with planted errors, through main()."""
    rng = np.random.default_rng(1)
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        base = rng.uniform(1, 2, SHAPE)
        for c in set(range(49)) - set(OKQ):
            base[:, :, c // 7, c % 7] = 0
        f, sums = spectra(base.ravel()), {}
        doc = {"views": {}}
        for v, n in NBIN.items():
            c = np.array(sorted(OKQ)) if n == 34 else np.arange(n)
            s = 0.1 * f[v][c]
            doc["views"][v] = {"cells": c.tolist(), "f_B": f[v][c].tolist(), "sigma": s.tolist(), "sigma_by_block": {"C_model": (0.6 * s).tolist()}, "correlation": np.eye(n).tolist(), "prior_tune_v1": f[v][c].tolist()}
        for k in ("today", "scaled", "unscaled"):
            doc["n"] = k
            (d / k).write_text(json.dumps(doc))
            sums[k] = hashlib.sha256((d / k).read_bytes()).hexdigest()
        lines = []
        for t, s in SEED.items():
            for i in range(16):
                u = base * (1 + 0.001 * rng.normal())
                if t == "nuwro_cv":
                    u[:, :, 0, :, 5] *= 1.25                         # one (E_avail, W) bin 25% high: above 2 sigma in both? 1-1/1.25 = 0.2
                    u[:, :, 1, :, 5] *= 0.82                         # -0.18 in the first, -0.2195 in the second
                if t == "genie_mec":
                    u[:, :, 0, :, 0] = 0                             # only the unfolded value is zero
                if t == "gibuu_cv":
                    u[:, 12:] *= 1.5                                 # only above 10 GeV/c
                n = f"run/pairs/{t}-half/pair_{t}_half_s{s + i}.npz"
                (d / n).parent.mkdir(parents=True, exist_ok=True)
                np.savez(d / n, xsec_flat=u.ravel(), xtrue_flat=base.ravel())
                lines.append(hashlib.sha256((d / n).read_bytes()).hexdigest() + "  " + n)
        (d / "list").write_text("\n".join(lines) + "\n")
        sums["list"] = hashlib.sha256((d / "list").read_bytes()).hexdigest()
        main([d, d / "list", d / "today", d / "scaled", d / "unscaled", d / "out"], sums)
        r = json.loads((d / "out").read_text())["counts"]["today"]
        a = r["nuwro_cv"]["spectra"]["J-Eav-W"]
        assert set(a["first"]["bins_above_2"]) == {"5"} and "11" in a["second"]["bins_above_2"] and a["first"]["above_1"] == 2 and a["first"]["without_model"][1] == 2, a["first"]
        assert r["mnvtune_v1"]["named"] is False and all(g[k]["reading"] == "covered" for g in r["mnvtune_v1"]["spectra"].values() for k in ("first", "second"))
        b = r["genie_mec"]["spectra"]["J-Eav-W"]
        assert b["zero_bins"] == [0] and all("0" in b[k]["bins_above_2"] for k in ("first", "second")) and not b["left_out"]
        g = r["gibuu_cv"]
        assert g["spectra"]["J-Eav-W"]["first"]["above_1"] == 42 and g["below_10"]["J-Eav-W"]["first"]["above_1"] == 0
        assert not any(x["shifted"] for x in g["shares"].values()) and r["genie_mec"]["shares"]["S1"]["difference"] < 0
        try:
            main([d, d / "list", d / "scaled", d / "scaled", d / "unscaled", d / "out2"], sums)
        except SystemExit as err:
            assert "another sum" in str(err)
        else:
            raise AssertionError("a wrong file was taken")
    print("self-test OK")


OKQ = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 22, 23, 24, 25, 26, 27, 31, 32, 33, 34, 40, 41, 48]      # version 2's 34 bins of (E_avail, q3)
if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        sys.exit(main(sys.argv[1:]))
