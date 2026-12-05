#!/usr/bin/env python3
"""QUAD4-PUB: the sixteen-cell result against MINERvA's published 2D, per muon quadrant.

Implements DESIGN.md in this directory (sha256 770197571dde20ee…, approved by the director on 2026-12-05 with both
section 8 defaults). It reads only the committed files pinned in PINS, checks the section 6 controls, and writes
quad4.json and stdout.txt to --out. Any failed control raises Stop, which exits with rc 3 after writing what it has.

Usage: python3 -I quad4_pub.py --repo <clean worktree at the bound head> --out <fresh directory>

v1.1 (2026-12-05, after the two-family read r1, with the director's order): C-CORNER checks corner rows AND columns;
C-AX requires printed zeros to be exact zeros, and exactly 224 x 224 unique, in-range covariance entries; RULE and SIG
are pinned; each unreported box's share is printed. The computation is unchanged.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import sys
from pathlib import Path

import numpy as np
import uproot

FD = "docs/orchestration/state/measurement-paper/5d-community-20261024"

# DESIGN.md section 1, digests computed by command at main 90f67978 (not typed).
PINS = {
    "DP": (f"{FD}/fd/with-vf/data-product/fd_data_product_vf.json",
            "1a37b0820017f9e515f6e46dbf4009d0a76ef8f542975654d0c61e0a015d84e8"),
    "CR": (f"{FD}/fd/with-vf/p2/cr.vf.json",
            "f58bc91280436c83d5cadf8a123c8184d66068f66208ff04a3e89d6cf5d849f1"),
    "H2": ("nd-unfolding/pv-ladder/readouts/h2_definition.json",
            "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"),
    "PUB": ("docs/orchestration/state/precharge-20261125/inputs/replay/release.root",
            "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3"),
    "PUBTXT": ("2d-unfolding/minerva_paper_anc/data_result_ptpl_2D_minerva_inclusive_6GeV.txt",
            "02153e7af054a98254ddfc42cce65fc7520f95032c544dbc33555ac60376c2f3"),
    "PUBCOV": ("2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV_total.txt",
            "39ef5b72117d65392ff9c7b323261b0ea55cd0e355188344a8d282afdda83a38"),
    "TUNE": ("2d-unfolding/minerva_paper_anc/model_ptpl_minerva_inclusive_6GeV_MINERvA_Tune_v1.txt",
            "222317522662b7001e8d4fcc155c1ec0b28b85f2cd868ab10206a7e7f6bf8240"),
    "RULE": (f"{FD}/FD-GENCMP-DECLARATION.md",
            "393c37f895c3a03a15de79e8d5d4224765a318c157c34b28b54a55ec834438f1"),
    "SIG": ("docs/analysis-note/sec2_method.tex",
            "4e5b1ae36935c253e8ec20333c6a76d47fc27d3fda7cbe62725e13d474655773"),
    "TOT": ("2d-unfolding/2D_OMNIFOLD_STUDY_STATUS.md",
            "21845105044b9409dae609d7a35ed79f9f88627eeb106ce37ac4ced3ccdbf185"),
}

# DESIGN.md section 2 and GENCMP step C's table.
QUADRANTS = {
    "QA": {"pt": (0.0, 0.7), "pz": (1.5, 4.5)},
    "QB": {"pt": (0.0, 0.7), "pz": (4.5, 60.0)},
    "QC": {"pt": (0.7, 4.5), "pz": (1.5, 4.5)},
    "QD": {"pt": (0.7, 4.5), "pz": (4.5, 60.0)},
}
EXPECT_CELLS = {"QA": ["R00", "R01", "R02", "R03"], "QB": ["R04", "R05", "R06", "R07"],
                "QC": ["R08", "R09", "R10", "R11"], "QD": ["R12", "R13", "R14", "R15"]}
EXPECT_BOXES = {"QA": ["2", "6"], "QB": ["10", "14"], "QC": [], "QD": []}
PUB_PT_EDGES = (0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5)
PUB_PZ_EDGES = (1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0)
N_PT, N_PZ = 14, 16
N_CORNERS = 19
TOT_RECORDED = "3.039e-38"  # 2D_OMNIFOLD_STUDY_STATUS.md:103, to four figures
THETA_MAX_DEG = 20.0        # sec2_method.tex:21
REP = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"   # C_rep,5D (make_values_fived16.py:210)
NOPL = "C_total_plus_C_resp_plus_DeltaC_e"               # printed only
REL_S16, REL_SIG16 = 1e-12, 1e-9


class Stop(Exception):
    """A section 6 control failed."""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_pins(repo: Path) -> dict[str, Path]:
    """C-IN: every input's sha256 equals its pin, before it is opened for reading."""
    paths = {}
    for key, (rel, want) in PINS.items():
        p = repo / rel
        if not p.is_file():
            raise Stop(f"C-IN {key}: missing {rel}")
        got = sha256(p)
        if got != want:
            raise Stop(f"C-IN {key}: sha256 {got} != pin {want}")
        paths[key] = p
    return paths


# ------------------------------------------------------------------------------------------------ published side


def gidx(ip: int, iz: int) -> int:
    """PUB's global index: (pT bin) * 16 + (p|| bin), both 0-based."""
    return ip * N_PZ + iz


def load_pub(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """x[224] (density, cm^2/(GeV/c)^2/nucleon) and V[224, 224] from the release ROOT file (C-AX: axes)."""
    f = uproot.open(path)
    h = f["pt_pl_cross_section"]
    ex, ey = tuple(float(e) for e in h.axis(0).edges()), tuple(float(e) for e in h.axis(1).edges())
    if ex != PUB_PZ_EDGES or ey != PUB_PT_EDGES:
        raise Stop(f"C-AX: axes X={ex} Y={ey} are not (p||, pT) on the declared edges")
    vals = np.asarray(h.values(), float)  # shape (16 p||, 14 pT), no flow
    if vals.shape != (N_PZ, N_PT):
        raise Stop(f"C-AX: TH2D shape {vals.shape}")
    x = np.array([vals[iz, ip] for ip in range(N_PT) for iz in range(N_PZ)])
    tm = f["TotalCovariance"]
    n = int(tm.member("fNrows"))
    if n != N_PT * N_PZ or int(tm.member("fNcols")) != n:
        raise Stop(f"C-AX: TotalCovariance is {n} x {tm.member('fNcols')}")
    V = np.asarray(tm.member("fElements"), float).reshape(n, n)
    return x, V


def printed_tol(s: str) -> float:
    """Half a unit in the last printed digit of a value written as d.ddde±NN."""
    mant, exp = s.strip().lower().split("e")
    decimals = len(mant.split(".")[1]) if "." in mant else 0
    return 0.5 * 10.0 ** (int(exp) - decimals) * (1 + 1e-9)


def check_pub_text(x: np.ndarray, V: np.ndarray, data_txt: Path, cov_txt: Path) -> dict:
    """C-AX: every value and covariance element equals the release's text tables to their printed precision,
    under the (pT bin) * 16 + (p|| bin) layout, and the total-uncertainty column equals sqrt(diag V)."""
    rows = [r.split(",") for r in data_txt.read_text().split()[1:]]
    if len(rows) != N_PT * N_PZ:
        raise Stop(f"C-AX: {len(rows)} data rows")
    seen = set()
    for pzb, ptb, xs, _stat, tot in rows:
        i = gidx(int(ptb) - 1, int(pzb) - 1)
        seen.add(i)
        if float(xs) == 0.0 and x[i] != 0.0:
            raise Stop(f"C-AX: value at (pt {ptb}, pz {pzb}) {x[i]!r} is not the printed exact zero")
        if abs(x[i] - float(xs)) > printed_tol(xs):
            raise Stop(f"C-AX: value at (pt {ptb}, pz {pzb}) {x[i]!r} != text {xs}")
        if abs(math.sqrt(max(V[i, i], 0.0)) - float(tot)) > printed_tol(tot):
            raise Stop(f"C-AX: sqrt(V_ii) at (pt {ptb}, pz {pzb}) != total_uncertainty {tot}")
    if len(seen) != N_PT * N_PZ:
        raise Stop("C-AX: data rows do not cover the 224 bins once each")
    n_el, pairs, n = 0, set(), N_PT * N_PZ
    for line in cov_txt.read_text().split()[1:]:
        a, b, c = line.split(",")
        i, j = int(a), int(b)
        if not (0 <= i < n and 0 <= j < n) or (i, j) in pairs:
            raise Stop(f"C-AX: covariance text entry ({i},{j}) out of range or repeated")
        pairs.add((i, j))
        if float(c) == 0.0 and V[i, j] != 0.0:
            raise Stop(f"C-AX: V[{i},{j}] {V[i, j]!r} is not the printed exact zero")
        if abs(V[i, j] - float(c)) > printed_tol(c):
            raise Stop(f"C-AX: V[{i},{j}] {V[i, j]!r} != text {c}")
        n_el += 1
    if n_el != n * n:
        raise Stop(f"C-AX: {n_el} covariance text entries, not {n * n}")
    return {"pass": True, "data_rows": len(rows), "cov_elements_checked": n_el}


def bin_area(ip: int, iz: int) -> float:
    return (PUB_PT_EDGES[ip + 1] - PUB_PT_EDGES[ip]) * (PUB_PZ_EDGES[iz + 1] - PUB_PZ_EDGES[iz])


def check_corners(x: np.ndarray, V: np.ndarray, tune_txt: Path) -> tuple[dict, set]:
    """C-CORNER: zero diagonal == zero value == wholly outside theta < 20 deg == TUNE zero, 19 bins."""
    t = math.tan(math.radians(THETA_MAX_DEG))
    zero_diag = {i for i in range(x.size) if not V[i, i] > 0}
    zero_val = {i for i in range(x.size) if x[i] == 0.0}
    excluded = {gidx(ip, iz) for ip in range(N_PT) for iz in range(N_PZ)
                if PUB_PT_EDGES[ip] >= t * PUB_PZ_EDGES[iz + 1]}
    tune_zero = set()
    for r in tune_txt.read_text().split()[1:]:
        pzb, ptb, m = r.split(",")
        if float(m) == 0.0:
            tune_zero.add(gidx(int(ptb) - 1, int(pzb) - 1))
    margin = min(abs(PUB_PT_EDGES[ip] - t * PUB_PZ_EDGES[iz + 1]) for ip in range(N_PT) for iz in range(N_PZ))
    ok = zero_diag == zero_val == excluded == tune_zero and len(excluded) == N_CORNERS
    if not ok:
        raise Stop(f"C-CORNER: zero-diag {len(zero_diag)}, zero-value {len(zero_val)}, excluded {len(excluded)}, "
                   f"tune-zero {len(tune_zero)}, not one set of {N_CORNERS}")
    if any(V[i, j] != 0.0 or V[j, i] != 0.0 for i in excluded for j in range(x.size)):
        raise Stop("C-CORNER: a corner bin has a non-zero covariance row or column")
    return {"pass": True, "n": len(excluded), "bins_pt_pz_1based": sorted(
        [divmod(i, N_PZ)[0] + 1, divmod(i, N_PZ)[1] + 1] for i in excluded),
        "min_margin_pt_lo_minus_tan_pz_hi_GeV": margin}, excluded


def check_total(x: np.ndarray, corners: set) -> dict:
    """C-TOT: the 205-bin integral reproduces the recorded total to four figures."""
    s = sum(x[gidx(ip, iz)] * bin_area(ip, iz) for ip in range(N_PT) for iz in range(N_PZ)
            if gidx(ip, iz) not in corners)
    if f"{s:.3e}" != TOT_RECORDED:
        raise Stop(f"C-TOT: {s:.6e} does not reproduce {TOT_RECORDED}")
    return {"pass": True, "n_bins": N_PT * N_PZ - len(corners), "total": s, "recorded": TOT_RECORDED}


def quadrant_bins(q: dict) -> list[tuple[int, int]]:
    """PUB's bins wholly inside the quadrant; their areas must tile it exactly."""
    out = [(ip, iz) for ip in range(N_PT) for iz in range(N_PZ)
           if q["pt"][0] <= PUB_PT_EDGES[ip] and PUB_PT_EDGES[ip + 1] <= q["pt"][1]
           and q["pz"][0] <= PUB_PZ_EDGES[iz] and PUB_PZ_EDGES[iz + 1] <= q["pz"][1]]
    area = sum(bin_area(ip, iz) for ip, iz in out)
    want = (q["pt"][1] - q["pt"][0]) * (q["pz"][1] - q["pz"][0])
    if not math.isclose(area, want, rel_tol=1e-12):
        raise Stop(f"C-AX: quadrant {q} bins cover {area}, not {want}")
    return out


def published_side(x: np.ndarray, V: np.ndarray, corners: set) -> dict:
    B = np.zeros((4, x.size))
    info = {}
    for k, (name, q) in enumerate(QUADRANTS.items()):
        bins = quadrant_bins(q)
        for ip, iz in bins:
            B[k, gidx(ip, iz)] = bin_area(ip, iz)
        cb = [gidx(ip, iz) for ip, iz in bins if gidx(ip, iz) in corners]
        corner_sum = float(sum(x[i] * B[k, i] for i in cb))  # central value 0 by the signal definition
        if corner_sum != 0.0:
            raise Stop(f"C-CORNER: {name}'s corner bins sum to {corner_sum}")
        info[name] = {"n_bins": len(bins), "n_corner_bins": len(cb), "corner_share": 0.0}
    S = B @ x
    C4 = B @ V @ B.T
    for k, name in enumerate(QUADRANTS):
        info[name].update({"S": float(S[k]), "sigma": float(math.sqrt(C4[k, k]))})
    return {"quadrants": info, "cov4": C4}


# ------------------------------------------------------------------------------------------------ sixteen-cell side


def sixteen_side(dp: dict, h2: dict, cr: dict) -> dict:
    """S16 and its 4x4 covariance from C_rep,5D, plus QA/QB's unreported boxes at P5's value, +-100 % (C-16)."""
    names = [c["cell"] for c in dp["cells"]]
    if names != [f"R{i:02d}" for i in range(16)]:
        raise Stop(f"C-16: cells {names}")
    f = np.asarray(dp["f"], float)
    Crep = np.asarray(dp["matrices"][REP], float)
    Cnopl = np.asarray(dp["matrices"][NOPL], float)
    if f.shape != (16,) or Crep.shape != (16, 16) or Cnopl.shape != (16, 16):
        raise Stop("C-16: shapes")
    unrep = sorted(str(b[0]) for b in h2["unreported_boxes"])
    if unrep != ["10", "14", "2", "6"] or sorted(str(b[0]) for b in dp["h2"]["unreported_boxes"]) != unrep:
        raise Stop(f"C-16: unreported boxes {unrep}")
    A = np.zeros((4, 16))
    box_val = np.zeros(4)
    box_var = np.zeros(4)
    info = {}
    for k, name in enumerate(QUADRANTS):
        q = QUADRANTS[name]
        cells = [c["cell"] for c in dp["cells"]
                 if tuple(c["box"]["pt"]) == q["pt"] and tuple(c["box"]["pz"]) == q["pz"]]
        if cells != EXPECT_CELLS[name] or cr["quadrants"][name]["cells"] != cells:
            raise Stop(f"C-16: {name} cells {cells}")
        boxes = cr["quadrants"][name]["unreported_boxes_P5"]
        if sorted(boxes, key=int) != EXPECT_BOXES[name]:
            raise Stop(f"C-16: {name} boxes {sorted(boxes)}")
        for c in cells:
            A[k, names.index(c)] = 1.0
        vals = [float(boxes[b]) for b in EXPECT_BOXES[name]]
        box_val[k] = sum(vals)
        box_var[k] = sum(v * v for v in vals)
        info[name] = {"cells": cells, "unreported_boxes_P5": {b: float(boxes[b]) for b in EXPECT_BOXES[name]}}
    S = A @ f + box_val
    C4 = A @ Crep @ A.T + np.diag(box_var)
    C4n = A @ Cnopl @ A.T + np.diag(box_var)
    for k, name in enumerate(QUADRANTS):
        s, sig, sign = float(S[k]), float(math.sqrt(C4[k, k])), float(math.sqrt(C4n[k, k]))
        crq = cr["quadrants"][name]
        if not math.isclose(s, crq["S16"], rel_tol=REL_S16, abs_tol=0.0):
            raise Stop(f"C-16: {name} S16 {s!r} != CR {crq['S16']!r}")
        if not math.isclose(sig, crq["sigma16_reported"], rel_tol=REL_SIG16, abs_tol=0.0):
            raise Stop(f"C-16: {name} sigma16 {sig!r} != CR {crq['sigma16_reported']!r}")
        info[name].update({
            "S16": s, "sigma16": sig, "sigma16_without_C_PL5D": sign,
            "unreported_share": float(box_val[k] / s),
            "unreported_box_share": {b: float(info[name]["unreported_boxes_P5"][b] / s) for b in EXPECT_BOXES[name]},
            "label": "includes unreported boxes at their central value, +-100%" if EXPECT_BOXES[name] else "complete",
            "printed_only_check_sigma16_without_C_PL5D_matches_CR": math.isclose(
                sign, crq["sigma16_without_C_PL5D"], rel_tol=REL_SIG16, abs_tol=0.0)})
    return {"quadrants": info, "cov4": C4, "cov4_without_C_PL5D": C4n}


# ------------------------------------------------------------------------------------------------ the rule


def rule(d: float, s16: float, slow: float) -> dict:
    """GENCMP step C's rule over rho in [0, 1], as nd-unfolding/fd_gencmp.py:430-444 (dd91578f) states it."""
    lo, hi = 2 * abs(s16 - slow), 2 * np.sqrt(s16 ** 2 + slow ** 2)
    rho_star = (s16 ** 2 + slow ** 2 - d * d / 4) / (2 * s16 * slow)
    if abs(d) <= lo:
        out = "agree"
    elif abs(d) <= hi:
        out = "agree below a correlation"
    else:
        out = "differ"
    return {"outcome": out, "bound_any_rho": float(lo), "bound_rho0": float(hi), "rho_star": float(rho_star),
            "z_rho0": float(d / np.sqrt(s16 ** 2 + slow ** 2))}


def psd(name: str, C: np.ndarray) -> dict:
    """C-PSD: symmetric to 1e-12 relative and positive eigenvalues."""
    scale = float(np.max(np.abs(C)))
    if float(np.max(np.abs(C - C.T))) > 1e-12 * scale:
        raise Stop(f"C-PSD: {name} not symmetric")
    ev = np.linalg.eigvalsh(C)
    if not np.all(ev > 0):
        raise Stop(f"C-PSD: {name} eigenvalues {ev}")
    return {"pass": True, "eigenvalues": [float(e) for e in ev]}


def corr(C: np.ndarray) -> list[list[float]]:
    s = np.sqrt(np.diag(C))
    return (C / np.outer(s, s)).tolist()


# ------------------------------------------------------------------------------------------------ main


def run(repo: Path) -> dict:
    out: dict = {"schema": "quad4-pub/1", "design": f"{FD}/fd/quad4-pub-20261205/DESIGN.md", "controls": {}}
    paths = check_pins(repo)
    out["inputs_sha256"] = {k: PINS[k][1] for k in PINS}
    out["controls"]["C-IN"] = {"pass": True}
    dp = json.loads(paths["DP"].read_text())
    cr = json.loads(paths["CR"].read_text())
    h2 = json.loads(paths["H2"].read_text())
    x, V = load_pub(paths["PUB"])
    out["controls"]["C-AX"] = check_pub_text(x, V, paths["PUBTXT"], paths["PUBCOV"])
    out["controls"]["C-CORNER"], corners = check_corners(x, V, paths["TUNE"])
    out["controls"]["C-TOT"] = check_total(x, corners)
    six = sixteen_side(dp, h2, cr)
    out["controls"]["C-16"] = {"pass": True, "rel_S16": REL_S16, "rel_sigma16": REL_SIG16}
    pub = published_side(x, V, corners)
    out["controls"]["C-PSD"] = {"sixteen": psd("sixteen", six["cov4"]), "published": psd("published", pub["cov4"])}
    rows = {}
    for name in QUADRANTS:
        a, b = six["quadrants"][name], pub["quadrants"][name]
        d = a["S16"] - b["S"]
        r = rule(d, a["sigma16"], b["sigma"])
        rn = rule(d, a["sigma16_without_C_PL5D"], b["sigma"])
        rows[name] = {"sixteen": a, "published": b, "d": d, "d_pct": 100 * d / b["S"], **r,
                      "printed_only_without_C_PL5D": rn,
                      "context_2D_vs_16_from_CR": {"d": cr["quadrants"][name]["2D"]["d"],
                                                   "d_pct": cr["quadrants"][name]["2D"]["d_pct"],
                                                   "outcome": cr["quadrants"][name]["2D"]["outcome"]}}
    s16t = sum(rows[q]["sixteen"]["S16"] for q in rows)
    spt = sum(rows[q]["published"]["S"] for q in rows)
    out["quadrants"] = rows
    out["total_over_quadrants"] = {"S16": s16t, "S_pub": spt, "d": s16t - spt, "d_pct": 100 * (s16t - spt) / spt,
                                   "outcome": "none (printed only)"}
    out["cov4"] = {"sixteen_C_rep": six["cov4"].tolist(), "sixteen_corr": corr(six["cov4"]),
                   "published_V_pub": pub["cov4"].tolist(), "published_corr": corr(pub["cov4"])}
    out["rule"] = ("GENCMP step C: agree |d| <= 2|s16 - spub|; agree below a correlation |d| <= 2 sqrt(s16^2 + spub^2), "
                   "rho* printed; differ otherwise (to the director before any text). No joint statistic.")
    out["outcomes"] = {q: rows[q]["outcome"] for q in rows}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists() and any(a.out.iterdir()):
        print("out directory is not empty", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    env = {"python": platform.python_version(), "numpy": np.__version__, "uproot": uproot.__version__,
           "code_sha256": sha256(Path(__file__))}
    try:
        res = run(a.repo.resolve())
        rc = 0
    except Stop as e:
        res = {"schema": "quad4-pub/1", "stop": str(e)}
        rc = 3
    res["environment"] = env
    res["argv"] = sys.argv
    (a.out / "quad4.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    lines = [f"QUAD4-EXIT rc={rc}" + ("" if rc == 0 else f" STOP {res['stop']}")]
    if rc == 0:
        for q, r in res["quadrants"].items():
            lines.append(f"{q} S16={r['sixteen']['S16']:.6e} sigma16={r['sixteen']['sigma16']:.4e} "
                         f"Spub={r['published']['S']:.6e} sigmapub={r['published']['sigma']:.4e} "
                         f"d={r['d']:+.4e} ({r['d_pct']:+.3f}%) rho*={r['rho_star']:.4f} -> {r['outcome']}")
    (a.out / "stdout.txt").write_text("\n".join(lines) + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
