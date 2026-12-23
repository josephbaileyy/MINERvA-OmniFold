#!/usr/bin/env python3
"""Run the independent check (v2_projection_check.py) on the shared MADE-UP inputs and write one npz of outputs.

    python3 v2_projection_check_run.py <shared-inputs.npz> <out.npz>

The input is held to its sha256, so no other file can go in. The covariance blocks are written here from s1_assemble.py's
recipe and the declaration, not from the version-2 assembler, so the two programs share only s1's grid helpers.

MEASURES: arithmetic on made-up numbers. CANNOT AUTHORIZE: a version-2 projected value, a claim or note text.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v2_projection_check as V  # noqa: E402

INPUT_SHA256 = "4cfad6f1706219fad5ed63771f772ba9f237582d2e12edbf8b1ec89a0ed157dd"
OUT_NAME = {"P-ppar": "P-pz"}
DETECTOR = ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton", "MinosEfficiency")
LATERAL = ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", "Muon_Energy_MINOS")


def band(x, w=None) -> np.ndarray:
    """Mean-centred, over the sum of the weights (1/N without weights)."""
    x = np.asarray(x, float)
    w = np.ones(len(x)) if w is None else np.asarray(w, float)
    d = x - (w @ x) / w.sum()
    return (d.T * w) @ d / w.sum()


def blocks_at(z, cell_map, take, map16) -> dict:
    """Every covariance block at the kept bins, around g_B."""
    def g(member, scale=None):
        x = np.asarray(member, float).ravel() * V.VOLUME
        return V.total(cell_map, x if scale is None else x * scale)[take]
    g0 = g(z["central"])
    out = {"stat": np.cov(np.array([g(m) for m in z["stat"]]), rowvar=False, ddof=1),
           "seed": np.cov(np.array([np.mean([g(m) for m in s], axis=0) for s in z["seed"]]), rowvar=False, ddof=1)}
    out = {k: np.atleast_2d(v) for k, v in out.items()}
    zero = np.zeros((g0.size, g0.size))
    out |= {"flux": zero, "interaction": zero, "detector": zero, "lateral": zero}
    for k in (k for k in getattr(z, "files", z) if k.startswith("universe/")):
        b = k.split("/", 1)[1]
        kind = "flux" if b == "Flux" else "detector" if b in DETECTOR else "interaction"
        out[kind] = out[kind] + band([g(m) for m in z[k]], z["flux_weights"] if b == "Flux" else None)
    for b in LATERAL:
        scale = [z["minos_scale"][i][V.PARENT_PT] if b == "Muon_Energy_MINOS" else None for i in (0, 1)]
        if scale[0] is not None:
            scale = [np.broadcast_to(np.asarray(s).reshape(-1, 1, 1, 1, 1), V.SHAPE).ravel() for s in scale]
        out["lateral"] = out["lateral"] + band([g(m, s) for m, s in zip(z[f"lateral/{b}"], scale)])
    out["normalization"] = float(z["normalization"]) ** 2 * np.outer(g0, g0)
    out["C_model"] = V.c_model(g0, {m: g(z[f"model/{m}"]) for m in ("tune_v1", *V.VERTICES)})[1]
    out["C_resp"] = V.c_resp({s: (g(z[f"cresp/{s}_m1"]), g(z[f"cresp/{s}_p1"])) for s in V.SPECIES})
    P = V.PERIODS
    out["C_PL5D"] = V.c_periods({p: g(z[f"period/{p}"]) for p in P}, {p: g(z[f"period_truth/{p}"]) for p in P},
                                {p: float(z[f"exposure_share/{p}"]) for p in P}, g0)
    W = V.spread_matrix(cell_map, map16, z["central"])[take]
    out["inflation"] = V.inflation(W, z["C_e_infl"] - z["C_e"])
    return out


def control1(union_xsec, xsec_flat) -> float:
    """The union histogram re-summed to fine cells against the fine histogram: the worst relative difference."""
    idx = np.unravel_index(np.arange(V.N_UNION), V.SHAPE)
    fine = np.ravel_multi_index((V.PARENT_PT[idx[0]], *idx[1:]), tuple(e.size - 1 for e in V.FINE))
    want = np.asarray(xsec_flat, float) * V.common.volume(V.FINE).ravel()
    got = np.bincount(fine, weights=np.asarray(union_xsec, float).ravel() * V.VOLUME, minlength=want.size)
    V.need(np.all(got[want == 0] == 0), "control 1: content where the fine histogram has none")
    worst = float(np.max(np.abs(got[want != 0] / want[want != 0] - 1)))
    V.need(worst <= 1e-12, f"control 1: the union histogram does not re-sum to the fine one ({worst:.3e})")
    return worst


def neighbours(cells, shape) -> np.ndarray:
    """Every two of the bins ``cells`` that share an edge: (n, 2) bin numbers, the smaller first, sorted."""
    where = np.array(np.unravel_index(cells, shape)).T
    return np.array(sorted((int(a), int(b)) for i, a in enumerate(cells) for j, b in enumerate(cells)
                           if a < b and np.abs(where[i] - where[j]).sum() == 1)).reshape(-1, 2)


def views(z) -> tuple[dict, dict, dict]:
    """Every binning's arrays from the members and the events, the log, and what the statistics need. ``z`` holds the arrays by
    name: the shared made-up ones, or the real files' (v2_projection_check_read.py)."""
    out, log = {}, {}
    for i, e in enumerate(V.UNION):
        V.need(np.array_equal(z[f"union_edges_{i}"], e), f"axis {i} is not the union grid's")
    V.need(np.array_equal(z["published_pt"], V.PUB_PT), "the published pT edges differ")
    reported = np.arange(V.MUON[1])[None, :] >= z["first_reported_pz"][:, None]
    V.check_mask(reported)
    muon_no = np.flatnonzero(reported.ravel())
    xyz, w, prior = z["event_xyz"], z["event_w"], z["event_prior"]
    pt, pz = xyz[:, 0], xyz[:, 1]
    has = V.has_hadronic(xyz)
    V.need(np.array_equal(has, z["event_fine_index"] >= 0), "an event with a fine cell has no union cell, or the reverse")
    factor = V.event_factor(pt, z["flux"], float(z["n_nucleons"]), float(z["data_pot"]))
    map16 = z["cell16_of_union"]

    kept = {}
    for name in V.BINNINGS:
        m, key = V.union_map(name, reported), OUT_NAME.get(name, name)
        g_all = V.project(m, z["central"])
        empty = V.empty_bins(name, reported, xyz, prior)
        take = np.flatnonzero(g_all > 0)
        number = muon_no if name == "M205" else np.arange(g_all.size)
        g = g_all[take]
        f = V.f_events(name, reported, pt, pz, w, factor)[take] if name in V.MASKED else g
        r = V.ratio(f, g)
        B = {k: V.rescale(c, r) for k, c in blocks_at(z, m, take, map16).items()}
        C = sum(B.values())
        log[f"{key} smallest/largest eigenvalue"] = V.control7(C, key)
        out |= {f"{key}/cells": number[take], f"{key}/empty": number[np.flatnonzero(empty)], f"{key}/f": f, f"{key}/g": g, f"{key}/V": C}
        out |= {f"{key}/sigma/{k}": np.sqrt(np.diag(c)) for k, c in B.items()}
        if name in V.MASKED:
            out[f"{key}/added_share"] = V.f_events(name, reported, pt, pz, w, factor, keep=~has)[take] / f
            out[f"{key}/prior"] = V.f_events(name, reported, pt, pz, prior, factor)[take]
        if name in V.HADRONIC:
            b = V._looked_up(m, xyz)
            out[f"{key}/prior"] = np.bincount(b[b >= 0], weights=(prior * factor)[b >= 0], minlength=g_all.size)[take]
            pairs = neighbours(take, [V.SHAPE[a] for a in V.HADRONIC[name]])
            at = np.searchsorted(take, pairs)
            s = np.sqrt(np.diag(C))
            rho = C[at[:, 0], at[:, 1]] / (s[at[:, 0]] * s[at[:, 1]])
            out |= {f"{key}/neighbour_pairs": pairs, f"{key}/neighbour_correlation": rho, f"{key}/neighbour_median": np.median(rho)}
        kept[name] = (take, f, C)

    in_muon = V.s5e_trace.flat_index(np.column_stack([pt, pz]).astype(float), [V.PUB_PT, V.PUB_PZ]) >= 0
    c = w * factor
    out["left_out_share"] = c[in_muon & ~has].sum() / c[in_muon].sum()

    f16 = V.project(map16, z["central"])
    C16 = sum(blocks_at(z, map16, np.arange(16), map16).values())
    out |= {"f16": f16, "C16_total": C16}
    return out, log, {"kept": kept, "f16": f16, "C16": C16, "reported": reported, "muon_no": muon_no, "map16": map16}


def run(z) -> tuple[dict, dict]:
    out, log, c = views(z)
    kept, f16, C16, reported, muon_no, map16 = (c[k] for k in ("kept", "f16", "C16", "reported", "muon_no", "map16"))

    fi, usable = z["old/fine_index"], z["old/usable"].ravel()
    keep = np.zeros(fi.size, bool)
    keep[fi >= 0] = usable[fi[fi >= 0]]
    comp = np.ones(fi.size)
    comp[keep] = z["old/completeness"].ravel()[fi[keep]]
    of = V.event_factor(z["old/pt"], z["old/flux"], float(z["n_nucleons"]), float(z["data_pot"]), comp)
    area = np.outer(np.diff(V.PUB_PT), np.diff(V.PUB_PZ))[reported]
    out["old/values"] = V.f_events("M205", reported, z["old/pt"], z["old/pz"], z["old/w"], of, keep=keep) / area
    one = np.ones(fi.size)
    whole = V.f_events("M205", reported, z["old/pt"], z["old/pz"], z["old/w"], one)
    lost = V.f_events("M205", reported, z["old/pt"], z["old/pz"], z["old/w"], one, keep=fi < 0)
    out["old/left_out_share"] = np.divide(lost, whole, out=np.zeros_like(lost), where=whole != 0)

    take, f, C = kept["M205"]
    cells = muon_no[take]
    m, Vm = z["pub/m"][cells], z["pub/V"][np.ix_(cells, cells)]
    sm = np.sqrt(np.diag(Vm))
    pull = (f - m) / sm
    out["stat/distance_per_bin"] = V.distance(f, m, Vm)
    out["stat/shape_chi2_M205"] = V.primary_chi2(f, m, Vm)["chi2"]
    out["stat/ratio_mean_pull"] = np.array([f.sum() / m.sum(), np.mean(np.abs(f / m - 1) <= 0.1), pull.mean(), pull.std(ddof=1)])
    a = V.agreement(f, z["pub/other_2d"][cells], C)
    out["stat/agreement"] = np.array([a["integral"], a["bins_over_1_sigma"], a["bins_over_2_sigma"]], float)
    grid = np.zeros(V.MUON)
    grid.ravel()[cells] = m
    out["stat/closer_of_30"] = sum(V.closer_than_prior(kept[n][1], grid.sum(ax)[kept[n][0]], out[f"{OUT_NAME.get(n, n)}/prior"])
                                   for n, ax in (("P-pT", 1), ("P-ppar", 0)))
    out["stat/low_eavail"] = np.array(V.low_eavail_share(kept["P-Eav"][1], kept["P-Eav"][2]))
    idx = np.unravel_index(np.arange(V.N_UNION), V.SHAPE)
    low_pt, low_pz = V.UNION[0][1:][idx[0]] <= 0.7, V.UNION[1][1:][idx[1]] <= 4.5
    mpt, mpz = np.repeat(V.PUB_PT[1:] <= 0.7, V.MUON[1]), np.tile(V.PUB_PZ[1:] <= 4.5, V.MUON[0])
    rows = []
    for lp in (True, False):
        for lz in (True, False):
            q = np.unique(map16[(map16 >= 0) & (low_pt == lp) & (low_pz == lz)])
            V.need(set(np.unique(map16[~((low_pt == lp) & (low_pz == lz))])).isdisjoint(q), "a reporting cell crosses a quadrant's edge")
            s, t = np.isin(np.arange(16), q).astype(float), ((mpt == lp) & (mpz == lz)).astype(float)
            P = t @ z["pub/m"]
            rows.append([s @ f16 / P - 1, np.sqrt(s @ C16 @ s) / P, np.sqrt(t @ z["pub/V"] @ t) / P])
    out["stat/quadrants"] = np.array(rows)

    f, m, rest, X = z["shape/f"], z["shape/m"], z["shape/V_rest"], z["shape/X_stat"]
    p = V.primary_chi2(f, m, z["shape/V_m"])
    k = int(np.argmax(f))
    J = V.shape_jacobian(f, k)
    d, F, Y = V.shape_difference(f, m, k), J @ rest @ J.T, X @ J.T
    def cov(y):
        return np.cov(y, rowvar=False, ddof=1)
    S, half = cov(Y), len(Y) // 2
    plain = V.chi2(d, F + S)
    rho = np.array([V.rho(d, F, S, len(Y)), V.rho(d, F, S, half)])
    cal = plain / rho[0]
    out |= {"shape/chi2_primary": p["chi2"], "shape/chi2_plain": plain, "shape/eigenvalue_ratios": np.array([p["eigenvalue_ratio"], V.eig_ratio(F + S)]),
            "drawn/rho": rho, "drawn/chi2_calibrated": cal,
            "drawn/half_over_all": np.array([V.chi2(d, F + cov(y)) / rho[1] / cal for y in (Y[:half], Y[half:])])}
    # the library's own gated path must give the same two numbers, or refuse for a stated reason
    s = V.secondary_chi2(f, m, rest, X)
    log["secondary_chi2 verdict"] = s["verdict"]
    if s["verdict"] == "evaluated":
        V.need(np.allclose([s["chi2_plain"], s["chi2_calibrated"]], [plain, cal], rtol=1e-12, atol=0), "the two paths to chi2 differ")

    try:
        control1(z["refused/union_xsec"], z["refused/xsec_flat"])
    except V.Stop as e:
        log["refused/"] = f"REFUSED by {e}"
    V.need("refused/" in log, "the universe that must be refused was accepted")
    return out, log


def main(argv) -> int:
    src, dst = Path(argv[0]), Path(argv[1])
    V.need(hashlib.sha256(src.read_bytes()).hexdigest() == INPUT_SHA256, "not the shared made-up inputs")
    V.need(not dst.exists(), "the output exists")
    with np.load(src, allow_pickle=False) as z:
        V.need(len(z.files) == 104, "not 104 arrays")
        out, log = run(Cached(z))
    np.savez_compressed(dst, **out)
    log["arrays"] = len(out)
    dst.with_suffix(".log.json").write_text(json.dumps(log, indent=1) + "\n")
    print(json.dumps(log, indent=1))
    return 0


class Cached:
    """An npz read each array once."""
    def __init__(self, z):
        self.files, self._z, self._d = z.files, z, {}

    def __getitem__(self, k):
        if k not in self._d:
            self._d[k] = self._z[k]
        return self._d[k]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
