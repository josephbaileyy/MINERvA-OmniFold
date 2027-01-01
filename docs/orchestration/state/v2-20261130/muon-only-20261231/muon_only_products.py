#!/usr/bin/env python3
"""Table, macros, figure numbers and package files of the new muon-only OmniFold result, from cov2d.npz. PRELIMINARY.

    muon_only_products.py --cov2d F --readout F --minerva release.root --earlier er.root --earlier-own-edges cells.csv --out NEW_FOLDER

It reads only the files named, each at the sha256 below, and prints checksums and checks, no number of the result. NEW_FOLDER must be closed.
Rule for the two uncertainties: hub/scaling-2d-20261229/RULE.md (bd7453b7...): both are always written, side by side, with its two labels.
It compares the new result with the earlier muon-only result and with MINERvA's published one, to replace the numbers that the note prints now.
It compares it with no generator and not with our five-observable result, and gives no p-value.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

PINS = {"cov2d": "ed453afd8f73f60103114e8cb296db9898dbb15027003e8287da107a1fcd1f2e",
        "readout": "7531fb3372a5d4372f4919d53b6d94e7d5ab37738397d70130096c83892ea032",
        "minerva": "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3",
        "earlier": "5171c7b8ecacda6090e242349dd622218c1c38885c60ef8b91027033a8c4b780",
        "earlier_own_edges": "fa76ee81d3550a7e1e0015ac38049255abe39625805b204d05a72292e0b3c559"}
PT = np.array([0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1, 1.25, 1.5, 2.5, 4.5])
PZ = np.array([1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60])
NP, NZ, N = PT.size - 1, PZ.size - 1, 205
AREA = np.outer(np.diff(PT), np.diff(PZ)).ravel()
LABEL = {"without": "without scaling; coverage not tested", "with": "scaling carried over from the five-observable result, by assumption"}
# part in cov2d.npz -> (macro, the note's row name)
ROWS = {"flux": ("flux", "Flux"), "neutrino interaction and nuclear effects": ("model", "Interaction model"), "GEANT and MINOS efficiency": ("detector", "Detector"),
        "muon energy, angle and resolution": ("muon", "Muon kinematics"), "normalization": ("norm", "Normalization"), "statistics": ("stat", "Statistics"),
        "choice of generator": ("prior", "Starting shape"), "run periods": ("runs", "Run-period differences")}
SCALE = "scale factors"
OWN_LIMIT = "replicas' covariance"                # of the readout's two simulations, the one that takes the replicas' covariance as it is
FEW = 216                                       # the one bin with fewer than 100 simulated events (29), as in the note


class Stop(Exception):
    pass


def need(ok, why: str) -> None:
    if not ok:
        raise Stop(why)


def pinned(path: Path, want: str, what: str) -> bytes:
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == want, f"{what} is not the expected file")
    return raw


def close(a, b, scale, tol: float = 1e-12) -> bool:
    """|a - b| <= tol x scale, everywhere; no absolute allowance."""
    return bool(np.all(np.abs(np.asarray(a) - np.asarray(b)) <= tol * np.asarray(scale)))


# ------------------------------------------------------------------------------------------------------------------ the inputs

def read_result(raw: bytes, readout: dict) -> dict:
    """The arrays, after every check that the two files allow."""
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        a = {k: z[k] for k in z.files if not k.startswith(("X_stat", "block/", "S_generators"))}
    cells, f = a["bins"], a["f"]
    need(cells.shape == f.shape == (N,) and np.all(np.diff(cells) > 0) and 0 <= cells[0] and cells[-1] < NP * NZ, "not 205 bins in order")
    need(np.array_equal(a["edges_pt"], PT) and np.array_equal(a["edges_pz"], PZ), "not on the published edges")
    need(close(a["area"], AREA[cells], AREA[cells]), "the areas are not those of the edges")
    need(np.all(np.isfinite(f)) and np.all(f > 0), "a value is not positive")
    parts = {k[5:]: a[k] for k in a if k.startswith("part/")}
    need(set(parts) == {*ROWS, SCALE}, f"other parts than expected: {sorted(set(parts) ^ {*ROWS, SCALE})}")
    A, B = a["V_without"], a["V_with"]
    s = np.sqrt(np.outer(np.diag(A), np.diag(A)))
    for k, V in {"without": A, "with": B, **parts}.items():
        need(V.shape == (N, N) and np.all(np.isfinite(V)) and close(V, V.T, s), f"{k} is not a symmetric 205 x 205 matrix")
        w = np.linalg.eigvalsh((V + V.T) / 2 / np.outer(f, f))
        need(w[0] >= -1e-10 * w[-1], f"{k} has a negative eigenvalue")
    need(close(sum(parts[k] for k in ROWS), A, s), "the parts do not add up to the covariance without the scaling")
    need(close(A + parts[SCALE], B, s, 1e-10), "the scaling is not the difference of the two covariances")
    need(np.array_equal(a["generator_too_small"], PZ[cells % NZ] >= 10), "the marked bins are not those above 10 GeV/c")
    for name, V in (("total without the scale factors", A), ("total with the scale factors", B), *((k, parts[k]) for k in (*ROWS, SCALE))):
        r = 100 * np.sqrt(np.diag(V)) / f
        for key, v in (("median", np.median(r)), ("largest", r.max())):
            w = readout["percent_of_the_cross_section"][name][key]
            need(abs(v - w) <= 1e-9 * max(abs(w), 1e-300), f"{name}: the {key} is not the one in readout.json")
    return {"cells": cells, "f": f, "area": a["area"], "V": {"without": A, "with": B}, "parts": parts, "small": a["generator_too_small"]}


def read_minerva(raw: bytes) -> dict:
    """MINERvA's published values and covariances in 224 bins, integrated over each bin."""
    import uproot
    with uproot.open(io.BytesIO(raw)) as f:
        h = f["pt_pl_cross_section"]
        need(np.array_equal(h.axis(0).edges(), PZ) and np.array_equal(h.axis(1).edges(), PT), "MINERvA's result is on other edges")
        x = np.asarray(h.values(flow=False), float).T.ravel() * AREA
        V, S = (np.asarray(f[k].member("fElements"), float).reshape(NP * NZ, NP * NZ) * np.outer(AREA, AREA) for k in ("TotalCovariance", "StatOnlyCovariance"))
    return {"x": x, "V": V, "S": S}


def read_earlier(raw: bytes) -> np.ndarray:
    """The earlier muon-only result on the published edges, integrated over each of the 224 bins."""
    import uproot
    with uproot.open(io.BytesIO(raw)) as f:
        h = f["hXSec2D"]
        need(np.array_equal(h.axis(0).edges(), PT) and np.array_equal(h.axis(1).edges(), PZ), "the earlier result is on other edges")
        return np.asarray(h.values(flow=False), float).ravel() * AREA


def read_own_edges(raw: bytes, cells) -> np.ndarray:
    """The earlier result's relative uncertainty, bin by bin, on our own three pT edges."""
    rows = list(csv.DictReader(io.StringIO(raw.decode())))
    need([int(r["cell_id"]) for r in rows] == list(cells), "the earlier result has other bins")
    return np.array([float(r["sigma_QR_same_units"]) / float(r["d2sigma_dpt_dppar_cm2_per_(GeV/c)2_per_nucleon"]) for r in rows])


# ------------------------------------------------------------------------------------------------------------------ the numbers

def up(x: float, n: int) -> float:
    """Rounded up, for 'at most'."""
    return float(np.ceil(round(x * 10 ** n, 9)) / 10 ** n)


def budget(r: dict) -> dict:
    """Median of the fractional uncertainties in %, and the square root of the trace in 1e-39 cm^2 per nucleon per (GeV/c)^2, as in the note's table."""
    one = lambda V: (100 * float(np.median(np.sqrt(np.diag(V)) / r["f"])), 1e39 * float(np.sqrt(np.sum(np.diag(V) / r["area"] ** 2))))  # noqa: E731
    return {**{ROWS[k][0]: one(r["parts"][k]) for k in ROWS}, "scale": one(r["parts"][SCALE]), "without": one(r["V"]["without"]), "with": one(r["V"]["with"])}


def spectra(r: dict) -> dict:
    """Sums of the 205 bins over p-parallel, over pT, and over all; both covariances summed, never the formula applied again (rule 1)."""
    i, k = np.divmod(r["cells"], NZ)
    out = {}
    for name, J, edges in (("pT", (i == np.arange(NP)[:, None]) * 1.0, PT), ("p_parallel", (k == np.arange(NZ)[:, None]) * 1.0, PZ), ("total", np.ones((1, N)), None)):
        y = J @ r["f"]
        s = {c: np.sqrt(np.diag(J @ V @ J.T)) for c, V in r["V"].items()}
        w = np.ones(1) if edges is None else np.diff(edges)
        out[name] = {"value": (y / w).tolist(), "sigma_without_scaling": (s["without"] / w).tolist(), "sigma_with_scaling": (s["with"] / w).tolist(),
                     "share_of_the_bin_above_10_GeV_in_p_parallel": (J @ (r["f"] * r["small"]) / y).tolist(), **({} if edges is None else {"edges": edges.tolist()})}
    return out


def comparisons(r: dict, pub: dict, old: np.ndarray, own: np.ndarray) -> dict:
    c, f = r["cells"], r["f"]
    m, V, S, e = pub["x"][c], pub["V"][np.ix_(c, c)], pub["S"][np.ix_(c, c)], old[c]
    need(np.all(np.diag(S) > 0) and np.all(m > 0) and np.all(e > 0), "MINERvA's or the earlier result lacks a bin")
    sigma, sm = np.sqrt(np.diag(r["V"]["without"])), np.sqrt(np.diag(V))
    stat, sstat = np.sqrt(np.diag(r["parts"]["statistics"])), np.sqrt(np.diag(S))
    def to(x):
        d = x - m
        return {"distance_per_bin": float(d @ np.linalg.solve(V, d)) / N, "integral_difference_percent": 100 * float(x.sum() / m.sum() - 1), "bins_within_10_percent": int(np.sum(np.abs(x / m - 1) <= 0.1)),
                "bins_beyond_minerva_sigma": int(np.sum(np.abs(d) > sm)), "ratio": (x / m).tolist()}
    d = f / e - 1
    wide = (sigma / f) / own
    return {"to_minerva": {"new": to(f), "earlier": to(e), "note": "a description only: MINERvA's covariance alone; no significance"},
            "new_over_earlier": {"integral_percent": 100 * float(f.sum() / e.sum() - 1), "median_size_percent": 100 * float(np.median(np.abs(d))), "largest_size_percent": 100 * float(np.abs(d).max()),
                                 "largest_in_bin": int(c[np.abs(d).argmax()]), "largest_over_sigma": float((np.abs(f - e) / sigma).max()), "bins_beyond_half_sigma": int(np.sum(np.abs(f - e) > 0.5 * sigma)),
                                 "bins_beyond_sigma": int(np.sum(np.abs(f - e) > sigma)), "each_percent": (100 * d).tolist()},
            "statistics_new_over_minerva": {"median": float(np.median(stat / sstat)), "square_root_trace": float(np.sqrt(np.sum((stat / r["area"]) ** 2) / np.sum((sstat / r["area"]) ** 2)))},
            "relative_sigma_new_over_earlier": {"what": "without the scaling; the earlier one has no starting-shape term and three other pT edges", "smallest": float(wide.min()), "median": float(np.median(wide)), "largest": float(wide.max())}}


def ratio(r: dict) -> dict:
    q = np.sqrt(np.diag(r["V"]["with"]) / np.diag(r["V"]["without"])) - 1
    return {"typical_percent": 100 * float(np.median(q)), "largest_percent": 100 * float(q.max()), "smallest_percent": 100 * float(q.min()), "largest_in_bin": int(r["cells"][q.argmax()])}


def macros(b: dict, q: dict, s: dict, n: dict, x: dict) -> dict:
    v = {}
    for k, (med, tr) in b.items():
        v[f"mo-med-{k}"], v[f"mo-tr-{k}"] = f"{med:.2f}", f"{tr:.3f}"
    v["mo-ratio-typical"], v["mo-ratio-max"] = f"{q['typical_percent']:.1f}", f"{up(q['largest_percent'], 1):.1f}"
    t = s["total"]
    for k in ("without", "with"):
        v[f"mo-int-{k}"] = f"{100 * t[f'sigma_{k}_scaling'][0] / t['value'][0]:.2f}"
        for p in ("5%", "1%"):
            v[f"mo-limit{p[0]}-{k}"] = f"{n[k][OWN_LIMIT]['corrected_limit'][p]:.1f}"
    v["mo-dist-pub"] = f"{x['to_minerva']['new']['distance_per_bin']:.2f}"
    v["mo-stat-ratio-pub"] = f"{x['statistics_new_over_minerva']['median']:.3f}"
    return v


def table() -> str:
    f = lambda k: rf"\fvval{{mo-med-{k}}} & \fvval{{mo-tr-{k}}} \\"  # noqa: E731
    rows = [rf"    {name} & {f(key)}" for key, name in ROWS.values()]
    return "\n".join([r"\begin{tabular}{@{}lcc@{}}", r"    \toprule", r"    Source & Median (\%) & $\sqrt{\operatorname{tr}V}$ \\", r"    \midrule", *rows, r"    \midrule",
                      rf"    Combined, {LABEL['without']} & {f('without')}", rf"    Scaling, carried over & {f('scale')}", rf"    Combined, {LABEL['with']} & {f('with')}", r"    \bottomrule", r"\end{tabular}", ""])


# ------------------------------------------------------------------------------------------------------------------ the files

def text(header: list, rows) -> bytes:
    b = io.StringIO()
    w = csv.writer(b, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return b.getvalue().encode()


def package(r: dict) -> dict[str, bytes]:
    """Densities, like the package's other muon-only files, with their cell_id."""
    c, a = r["cells"], r["area"]
    i, k = np.divmod(c, NZ)
    s = {n: np.sqrt(np.diag(V)) / a for n, V in r["V"].items()}
    mark = [";".join(m for m, on in (("starting-shape term too small", r["small"][j]), ("fewer than 100 simulated events", c[j] == FEW)) if on) for j in range(N)]
    num = lambda x: repr(float(x))  # noqa: E731
    out = {"muon_only_values.csv": text(["cell_id", "pt_index", "ppar_index", "pt_lo_GeV/c", "pt_hi_GeV/c", "ppar_lo_GeV/c", "ppar_hi_GeV/c", "d2sigma_dpt_dppar_cm2_per_(GeV/c)2_per_nucleon",
                                         "sigma_without_scaling_same_units", "sigma_with_scaling_carried_over_same_units", "mark"],
                                        [[int(c[j]), int(i[j]), int(k[j]), *map(num, (PT[i[j]], PT[i[j] + 1], PZ[k[j]], PZ[k[j] + 1], r["f"][j] / a[j], s["without"][j], s["with"][j])), mark[j]] for j in range(N)])}
    both = {"covariance_without_scaling.csv": r["V"]["without"], "covariance_with_scaling_carried_over.csv": r["V"]["with"], **{f"term_{ROWS[p][0]}.csv": r["parts"][p] for p in ROWS}}
    for name, V in both.items():
        D = V / np.outer(a, a)
        out[name] = text(["cell_id", *map(int, c)], ([int(c[j]), *map(num, D[j])] for j in range(N)))
    return out


def run(raw: dict, out: Path) -> dict:
    readout = json.loads(raw["readout"])
    need(readout["status"] == "PRELIMINARY" and readout["replicas"] == 2000, "readout.json is not the real one")
    r = read_result(raw["cov2d"], readout)
    pub, old = read_minerva(raw["minerva"]), read_earlier(raw["earlier"])
    own = read_own_edges(raw["earlier_own_edges"], r["cells"])
    b, q, s, x = budget(r), ratio(r), spectra(r), comparisons(r, pub, old, own)
    v = macros(b, q, s, readout["joint_test_205_bins"], x)
    numbers = {"schema": "muon-only-products/1", "status": "PRELIMINARY", "labels": LABEL, "inputs_sha256": {k: hashlib.sha256(d).hexdigest() for k, d in raw.items()}, "program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "budget": {k: {"median_percent": m, "square_root_trace_1e-39": t} for k, (m, t) in b.items()}, "sigma_with_over_without": q, "corrected_limits": {k: {n: d["corrected_limit"] for n, d in w.items()} for k, w in readout["joint_test_205_bins"].items()},
               "spectra": s, "comparisons": x, "macros": v}
    files = {"numbers.json": (json.dumps(numbers, indent=1, allow_nan=False) + "\n").encode(), "table.tex": table().encode(),
             "macros.tex": "".join(rf"\@namedef{{fv@{k}}}{{{t}}}" + "\n" for k, t in v.items()).encode(), **{f"package/{n}": d for n, d in package(r).items()}}
    os.umask(0o077)
    out.mkdir()
    (out / "package").mkdir()
    for name, d in files.items():
        (out / name).write_bytes(d)
        print(hashlib.sha256(d).hexdigest(), name)
    print("all checks passed")
    return numbers


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for k in PINS:
        p.add_argument("--" + k.replace("_", "-"), type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        need(not os.path.lexists(a.out), f"{a.out} exists")
        run({k: pinned(getattr(a, k), want, k) for k, want in PINS.items()}, a.out)
    except Stop as e:
        print(f"STOP: {e}. Nothing was written.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
