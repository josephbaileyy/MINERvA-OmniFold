#!/usr/bin/env python3
"""The comparisons of the version-2 views: DECLARATION V2-PROJ (rev 2), sections 5, 6 and the numbers of 6a's figure.

    python3 v2_projection_compare.py --projection DIR --expect-controls-sha256 SHA --out NEW_DIR

DIR is ``v2_projection.py measure``'s output. Its ``controls.json`` must be committed, unchanged, at HEAD of the checkout that
holds it, and every control must have passed. NEW_DIR gets ``agreement.json`` (section 6), ``comparison.json`` (section 5) and
``four-results.json`` (section 6a). It appears once: nothing is computed twice into one place.

No p-value and no significance is computed here. No truncation, smoothing or pseudo-inverse replaces a failed test.

MEASURES: the declared differences and distances. CANNOT AUTHORIZE: an agreement claim beyond section 6's sentence, coverage.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import v2_projection as pj  # noqa: E402
from v2_union_cells import pinned_bytes, refuse, strict_json, v2_proj_binnings  # noqa: E402

REPO = _ND.parent
committed = pj.committed
T1 = "docs/orchestration/state/ibu-chi2-20261123/tier1/"
PINS = {"separate_2d": (T1 + "units/e/er.root", "5171c7b8ecacda6090e242349dd622218c1c38885c60ef8b91027033a8c4b780"),
        "ibu_2d": (T1 + "signed/signed_data.npz", "d2b7013ad2c3ca883cf639585ac3661ff52d291db32f770087599b82728a30c1"),
        "minerva": ("docs/orchestration/state/precharge-20261125/inputs/replay/release.root",
                    "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3"),
        "low_recoil": ("3d-unfolding/genie/ascencio_2110.13372_supplemental.txt",
                       "748afa9235f7e06b6415f213109106011ea6afa70ba8738d30e90c78a2fbde5a")}
SEED, DRAWS, MIN_EIGEN, MAX_CHANGE = 20261222, 1000, 1e-10, 0.10
IBU_ITERATIONS = 10
CONTROLS = ["1", "2", "3", "4", "5", "7", "seed"]               # every control that ``measure`` writes; 6 is the replay
OWN = sorted([*CONTROLS, "8"])                                  # and with the missed events' own weights
# section 1's `cr` comparison: the muon quadrants, (pT range, p-parallel range), and their reporting cells
QUADRANTS = {"pT<0.7, p||<4.5": ((0.0, 0.7), (1.5, 4.5), range(0, 4)), "pT<0.7, p||>4.5": ((0.0, 0.7), (4.5, 60.0), range(4, 8)),
             "pT>0.7, p||<4.5": ((0.7, 4.5), (1.5, 4.5), range(8, 12)), "pT>0.7, p||>4.5": ((0.7, 4.5), (4.5, 60.0), range(12, 16))}


# ------------------------------------------------------------------------------------------------------- inputs

def load_projection(folder: Path, expect_sha256: str) -> tuple[dict, dict]:
    raw = committed(folder / "controls.json")
    if pj.sha(raw) != expect_sha256:
        refuse("controls.json is not the expected one")
    c = strict_json(raw, "controls.json")
    if (c.get("schema"), c.get("pass"), c.get("failed")) != ("v2-projection-controls/1", True, []) \
            or not all(v.get("pass") is True for v in c["controls"].values()):
        refuse("the controls did not all pass")
    if sorted(c["controls"]) != (OWN if "muon_blocks.npz" in (c.get("outputs_sha256") or {}) else CONTROLS):
        refuse(f"controls.json has the controls {sorted(c['controls'])}, not {CONTROLS}")
    if c.get("status") != pj.STATUS:
        refuse(f"the projection's status is {c.get('status')!r}, not {pj.STATUS!r}")
    if c["code_sha256"] != pj.code_digests():
        refuse("the projection was made by other code")
    a = pj.arrays_of(folder / "projection.npz", c["outputs_sha256"]["projection.npz"], "projection.npz")
    p = strict_json(pinned_bytes({"path": "projection.json", "sha256": c["outputs_sha256"].get("projection.json")}, folder,
                                 "projection.json"), "projection.json")
    if (p.get("schema"), p.get("status"), p.get("inputs_file_sha256")) != ("v2-projection/1", pj.STATUS, c["inputs_file_sha256"]):
        refuse("projection.json is not this projection's: another schema, status or inputs file")
    return c, a


def read_minerva() -> dict:
    """MINERvA's published result on the 224 bins, as bin integrals: values, total covariance."""
    import uproot
    with uproot.open(io.BytesIO(pinned_bytes({"path": PINS["minerva"][0], "sha256": PINS["minerva"][1]}, REPO, "MINERvA's result"))) as f:
        h, n = f["pt_pl_cross_section"], pj.AREA.size
        if not (np.array_equal(h.axis(0).edges(), pj.PZ) and np.array_equal(h.axis(1).edges(), pj.PT)):
            refuse("MINERvA's result is not on the declared edges")
        x = np.asarray(h.values(flow=False), float).T.ravel()
        V, S = (np.asarray(f[k].member("fElements"), float).reshape(n, n) for k in ("TotalCovariance", "StatOnlyCovariance"))
    if np.flatnonzero(np.diag(S) > 0).tolist() != v2_proj_binnings()["M205"]["reported"]:
        refuse("MINERvA's reported bins are not the declared 205")
    return {"x": x * pj.AREA, "V": V * np.outer(pj.AREA, pj.AREA)}


def read_2d() -> tuple[np.ndarray, np.ndarray]:
    """The separate 2D result and the 2D IBU at ten iterations, on MINERvA's edges, as bin integrals."""
    import uproot
    with uproot.open(io.BytesIO(pinned_bytes({"path": PINS["separate_2d"][0], "sha256": PINS["separate_2d"][1]}, REPO, "er.root"))) as f:
        h = f["hXSec2D"]
        if not (np.array_equal(h.axis(0).edges(), pj.PT) and np.array_equal(h.axis(1).edges(), pj.PZ)):
            refuse("er.root is not on the declared edges")
        er = np.asarray(h.values(flow=False), float).ravel()
    z = pj.arrays_of(REPO / PINS["ibu_2d"][0], PINS["ibu_2d"][1], "the 2D IBU")
    if z["cells"].tolist() != v2_proj_binnings()["M205"]["reported"] or not np.array_equal(z["er"], er):
        refuse("the 2D IBU file is not on the bins of er.root")
    k = np.flatnonzero(z["ks"] == IBU_ITERATIONS)
    if k.size != 1:
        refuse(f"the 2D IBU file has no single row of {IBU_ITERATIONS} iterations")
    return er * pj.AREA, np.asarray(z["refined_xsec"][k[0]], float) * pj.AREA


def read_low_recoil() -> tuple[np.ndarray, np.ndarray]:
    """MINERvA's low-recoil result summed over the two LR bins: (values, covariance)."""
    text = pinned_bytes({"path": PINS["low_recoil"][0], "sha256": PINS["low_recoil"][1]}, REPO, "the low-recoil table").decode()
    two, three = text.split("Table III:")
    number = r"\s*([\d.]+)\s*"
    row = re.compile(rf"^\s*(\d+)\s+Eavail:\s*\[{number}-{number}\),\s*q3:\s*\[{number}-{number}\),\s*cross section:\s*(\S+)", re.M)
    m = [tuple(map(float, r)) for r in row.findall(two)]
    cov = [list(map(float, ln.split())) for ln in three.splitlines() if len(ln.split()) == len(m) and re.match(r"^\s*[-\d]", ln)]
    if [r[0] for r in m] != list(range(len(m))) or np.shape(cov) != (len(m), len(m)):
        refuse("the low-recoil table was not read whole")
    lr = v2_proj_binnings()["LR"]["edges"]
    A = np.zeros((2, len(m)))
    for i, (q0, q1) in enumerate(zip(lr["q3"], lr["q3"][1:])):
        for j, (_, e0, e1, p0, p1, _) in enumerate(m):
            if e0 >= lr["eavail"][0] and e1 <= lr["eavail"][1] and p0 >= q0 and p1 <= q1:
                A[i, j] = (e1 - e0) * (p1 - p0)
        if abs(A[i].sum() - (lr["eavail"][1] - lr["eavail"][0]) * (q1 - q0)) > 1e-9:
            refuse("the low-recoil cells do not tile an LR bin")
    return A @ np.array([r[5] for r in m]), A @ np.array(cov) @ A.T


# --------------------------------------------------------------------------------------------------- the statistics

def chi2(d: np.ndarray, C: np.ndarray) -> float:
    return float(d @ np.linalg.solve(C, d))


def shape(x: np.ndarray, V: np.ndarray, drop: int) -> tuple[np.ndarray, np.ndarray]:
    """x / sum(x) and its covariance, propagated through the division, without the dropped bin."""
    y, keep = x / x.sum(), np.arange(x.size) != drop
    J = ((np.eye(x.size) - np.outer(y, np.ones(x.size))) / x.sum())[keep]
    return y[keep], J @ V @ J.T


def eigen_ratio(C: np.ndarray) -> float:
    """Smallest over largest eigenvalue, in correlation form."""
    s = np.sqrt(np.diag(C))
    e = np.linalg.eigvalsh(C / np.outer(s, s))
    return float(e[0] / e[-1])


def rho(n: int, d: np.ndarray, stat: np.ndarray, rest: np.ndarray, draws: int = DRAWS) -> float:
    """The mean chi2 over covariances rebuilt from n Gaussian draws of the statistical block, over chi2 with the assembled one."""
    L, rng = np.linalg.cholesky(stat), np.random.default_rng(SEED)
    got = [chi2(d, np.cov(rng.standard_normal((n, d.size)) @ L.T, rowvar=False, ddof=1) + rest) for _ in range(draws)]
    return float(np.mean(got) / chi2(d, stat + rest))


def shape_test(f, V, V_stat, X_stat, m, Vm) -> dict:
    """Section 5's shape-only chi2: MINERvA's covariance first, ours only behind its two conditions."""
    drop = int(np.argmax(f))
    y, C = shape(f, V, drop)
    ym, Cm = shape(m, Vm, drop)
    d = y - ym
    out = {"bins": int(f.size), "dropped_bin": drop, "ndf": int(d.size),
           "primary": {"covariance": "MINERvA's", "chi2": chi2(d, Cm), "eigenvalue_ratio": eigen_ratio(Cm)}}
    ratio, half = eigen_ratio(C), X_stat.shape[0] // 2
    ours = {"covariance": "ours", "eigenvalue_ratio": ratio, "printed": False}
    out["secondary"] = ours
    out["correlation_scan_eligible"] = bool(min(ratio, out["primary"]["eigenvalue_ratio"]) >= MIN_EIGEN)
    ours["text"] = "not evaluated: the matrix is too nearly singular"
    if ratio < MIN_EIGEN:
        return out
    stat = shape(f, V_stat, drop)[1]
    rest = C - stat
    try:
        r_all, r_half = rho(2 * half, d, stat, rest), rho(half, d, stat, rest)
        whole = chi2(d, C) / r_all
        halves = [chi2(d, shape(f, np.cov(X, rowvar=False, ddof=1), drop)[1] + rest) / r_half for X in (X_stat[:half], X_stat[half:])]
    except np.linalg.LinAlgError:
        ours["reason"] = "the statistical block has no Cholesky factor"
        return out
    change = [h / whole - 1 for h in halves]
    ours["change_with_half_the_replicas"] = change
    if max(map(abs, change)) <= MAX_CHANGE:
        ours.update(printed=True, chi2_plain=chi2(d, C), chi2_calibrated=whole, rho_all=r_all, rho_half=r_half)
        del ours["text"]
    return out


def agreement(f, sigma, other) -> dict:
    """Section 6: the projection against the separate 2D result."""
    d = f - other
    a, b, c = float(f.sum() / other.sum() - 1), np.abs(d) > sigma, np.abs(d) > 2 * sigma
    ok = {"a": abs(a) <= 0.005, "b": int(b.sum()) <= 10, "c": not c.any()}
    return {"integral_difference": a, "bins_over_1_sigma": np.flatnonzero(b).tolist(), "bins_over_2_sigma": np.flatnonzero(c).tolist(),
            "n_over_1_sigma": int(b.sum()), "n_over_2_sigma": int(c.sum()), "holds": {k: bool(v) for k, v in ok.items()},
            "agree": bool(all(ok.values())), "difference_over_sigma": (d / sigma).tolist()}


def with_minerva(f, m, sigma) -> dict:
    r, p = f / m, (f - m) / sigma
    return {"integral_ratio": float(f.sum() / m.sum()), "ratio": r.tolist(), "share_within_10_percent": float(np.mean(np.abs(r - 1) <= 0.1)),
            "difference_over_minerva_sigma": {"mean": float(p.mean()), "spread": float(p.std(ddof=1)), "each": p.tolist()}}


def closer(f, m, prior) -> int:
    return int(np.sum(np.abs(f - m) < np.abs(f - prior)))


def low_eavail_share(f, V, cells) -> dict:
    """The share of the cross section with E_avail below 0.8 GeV, from P-Eav's first four bins."""
    edges = v2_proj_binnings()["P-Eav"]["edges"]["eavail"]
    if edges[4] != 0.8:
        refuse("P-Eav's fourth bin does not end at 0.8 GeV")
    low = (cells < 4).astype(float)
    s = float(low @ f / f.sum())
    g = (low - s) / f.sum()
    return {"share": s, "sigma": float(np.sqrt(g @ V @ g))}


def quadrants(f16, C16, m, Vm) -> dict:
    """Section 1's `cr` comparison: differences only, no verdict."""
    ip, iz = np.unravel_index(np.arange(m.size), (pj.PT.size - 1, pj.PZ.size - 1))
    out = {}
    for name, ((p0, p1), (z0, z1), cells) in QUADRANTS.items():
        b = ((pj.PT[ip] >= p0) & (pj.PT[ip + 1] <= p1) & (pj.PZ[iz] >= z0) & (pj.PZ[iz + 1] <= z1)).astype(float)
        c = np.isin(np.arange(16), list(cells)).astype(float)
        ours, pub = float(c @ f16), float(b @ m)
        out[name] = {"difference": ours / pub - 1, "sigma_ours": float(np.sqrt(c @ C16 @ c) / pub), "sigma_minerva": float(np.sqrt(b @ Vm @ b) / pub)}
    return out


# ----------------------------------------------------------------------------------------------------------- the run

def compare(a: dict) -> dict[str, dict]:
    cells = a["M205/cells"]
    f, V = a["M205/f"], a["M205/V"]
    sigma = np.sqrt(np.diag(V))
    er, ibu = read_2d()
    first = {"schema": "v2-projection-agreement/1", "section": "6", "compares": "the projection with the separate 2D result, our own sigma",
             "cells": cells.tolist(), **agreement(f, sigma, er[cells])}
    pub = read_minerva()
    m, Vm = pub["x"][cells], pub["V"][np.ix_(cells, cells)]
    sm = np.sqrt(np.diag(Vm))
    sums = pj.muon_views(pub["x"], {k: a[f"{k}/cells"] for k in pj.MUON})
    one_d = {k: {"cells": a[f"{k}/cells"].tolist(), "ratio": (a[f"{k}/f"] / sums[k]).tolist(),
                 "sigma": (np.sqrt(np.diag(a[f"{k}/V"])) / sums[k]).tolist(),
                 "closer_to_minerva_than_to_the_prior": closer(a[f"{k}/f"], sums[k], a[f"{k}/prior"]), "bins": int(sums[k].size)}
             for k in ("P-pT", "P-pz")}
    d = f - m
    lr, Vlr = read_low_recoil()
    at = a["LR/cells"]
    second = {
        "schema": "v2-projection-comparison/1", "section": "5", "cells": cells.tolist(),
        "with_minerva_M205": {**with_minerva(f, m, sm), "distance_per_bin": {
            "value": chi2(d, Vm) / d.size, "bins": int(d.size), "label": "a description only: MINERvA's covariance alone"}},
        "shape_only": shape_test(f, V, a["M205/V_stat"], a["M205/X_stat"], m, Vm),
        "with_minerva_1D": {**one_d, "count_note": "a count only; no significance",
                            "closer_of_30": sum(one_d[k]["closer_to_minerva_than_to_the_prior"] for k in one_d)},
        "with_low_recoil": {"cells": at.tolist(), "ratio": (a["LR/f"] / lr[at]).tolist(), "sigma_ours": (np.sqrt(np.diag(a["LR/V"])) / lr[at]).tolist(),
                            "sigma_minerva": (np.sqrt(np.diag(Vlr))[at] / lr[at]).tolist(), "note": "no combined chi2"},
        "share_of_E_avail_below_0.8": low_eavail_share(a["P-Eav/f"], a["P-Eav/V"], a["P-Eav/cells"]),
        "muon_quadrants": quadrants(a["f16"], a["C16_total"], pub["x"], pub["V"]),
        "note": "no p-value and no significance: the correlation between the two results is not known"}
    third = {"schema": "v2-projection-four-results/1", "section": "6a", "cells": cells.tolist(), "ratios_to": "MINERvA's result",
             "minerva_sigma": (sm / m).tolist(), "projection": (f / m).tolist(), "projection_sigma": (sigma / m).tolist(),
             "separate_2d": (er[cells] / m).tolist(), "ibu_2d": (ibu[cells] / m).tolist(), "ibu_iterations": IBU_ITERATIONS}
    return {"agreement.json": first, "comparison.json": second, "four-results.json": third}


def run(folder: Path, expect_sha256: str, out: Path) -> dict:
    if pj.os.path.lexists(out):
        refuse(f"{out} exists: each comparison is run once")
    _, a = load_projection(Path(folder), expect_sha256)
    head = {"status": pj.STATUS, "controls_sha256": expect_sha256, "inputs_sha256": {k: s for k, (_, s) in PINS.items()},
            "code_sha256": {**pj.code_digests(), Path(__file__).name: pj.sa.sha256(Path(__file__).resolve())}}
    return pj.write_dir(out, {k: pj.dump({**v, **head}) for k, v in compare(a).items()})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--projection", type=Path, required=True)
    ap.add_argument("--expect-controls-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    print(json.dumps({"wrote": run(a.projection, a.expect_controls_sha256, a.out)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
