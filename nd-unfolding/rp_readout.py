#!/usr/bin/env python3
"""RP-READOUT: three per-run-period readings on committed records, at 0 node-h.

Declaration: docs/orchestration/state/rp-readout-20261128/DECLARATION.md (sha256 30153c2a, accepted by the director
2026-11-28). Every operand, reading, class and control below is that declaration's; the section numbers cite it.

usage: python3 -I nd-unfolding/rp_readout.py [--out DIR]

Reads only the nine operands of section 1 (each asserted at its sha256), writes rp_readout.json and rp_readout.txt
into DIR (default: the record's run/ directory). A failed control STOPs its item: the item's record then holds only
the control's name and detail, and the exit status is 2. A failed operand sha256 STOPs everything (exit 3).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
STATE = REPO / "docs" / "orchestration" / "state"
RECORD = STATE / "rp-readout-20261128"
FD = "measurement-paper/5d-community-20261024/fd"
OPERANDS = {  # section 1
    "counts": ("precharge-20261125/playlist-counts.csv",
               "ccbe18caa8d5babe483af5969f97690c56ad465929bc547eee954631d531c76d"),
    "pot": ("precharge-20261125/inputs/replay/playlists.npz",
            "eebc2b88cfd307d2d5abaeb989630915c49390d717a7e659d8c87d9edc8bf92a"),
    "merged": ("precharge-20261125/merged-all.csv",
               "9d51b446022648ae14a74fd21306021ddd2f1132c719e95e021b8474c9911375"),
    "validation": ("precharge-20261125/validation-all.csv",
                   "18fa53894261201c50a1eb1181db4bd52f595ed2b2c455550188c879d6d6589f"),
    "control_fit": ("precharge-20261125/inputs/control/results.json",
                    "3e083b83cb898b5553d461aeb5f43b6b5b645e2825db3052f6e0136b05d36cda"),
    "periods": (f"{FD}/readout/fd_ct_5b_periods.json",
                "a5b17895b1189543d773e94717e14cd9b1409535e366c96788f94bf6f40759db"),
    "g": (f"{FD}/with-vf/readout/vf-with-E/fd_g_readout.json",
          "7034a08ec8f4d95f3b189d6faa3bd8a24ef3672f36dd04ccce513ff25272fdad"),
    "dp": (f"{FD}/with-vf/data-product/fd_data_product_vf.json",
           "1a37b0820017f9e515f6e46dbf4009d0a76ef8f542975654d0c61e0a015d84e8"),
    "fig": ("2d-closeout/stageF/methods/note-vffigs-20261126/figs/fived16_genresidual_values.json",
            "bb901af8109066f21c806992f9d32638db418c0ace42badd5d6f183257ed0176"),
}
GROUPS = {"A": ["1A", "1B", "1C", "1D", "1E", "1F"], "B": ["1G", "1L", "1M"], "C": ["1N", "1O", "1P"]}  # section 0
PERIOD_KEY = {"A": "PA", "B": "PB", "C": "PC"}
PLAYLISTS = [p for g in GROUPS.values() for p in g]
SIGNS = ("-", "+")
HIGH = (2, 3)
FIELDS = ("tune_weight", "fold", "fold_w2")
README_HIGH_DATA = {(2, "-"): 2495.0, (2, "+"): 228.0, (3, "-"): 415.0, (3, "+"): 147.0}  # README.md:11-12
CELLS = [f"R{i:02d}" for i in range(16)]
HIGH_PT = CELLS[8:]
MEC_CELLS = ("R02", "R06")
HYDRO = ("genie_cv", "genie_mec", "mnvtune_v1")
C_REP = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"
RTOL = 1e-9   # the declaration's "relative 1e-9" (C2-MERGED, C2-INDIV); a zero must be matched exactly


class Stop(Exception):
    """A failed control: its item stops and prints only this."""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def close(a: float, b: float, rtol: float = RTOL) -> bool:
    """Relative agreement; False for any non-finite operand (NaN compares False, so it must not reach a <=)."""
    if not (math.isfinite(a) and math.isfinite(b)):
        return False
    return a == b or abs(a - b) <= rtol * abs(b)


# ---------------------------------------------------------------- item 2 (section 2)

def read_rows(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def pot_ratios(pot: dict, playlists: list[str]) -> dict[str, float]:
    """C2-POT: <pl>_pot = (data POT, MC POT), shape (2,), finite and positive, for every playlist."""
    out, bad = {}, []
    for pl in playlists:
        key = f"{pl}_pot"
        if key not in pot:
            bad.append(f"{key} missing")
            continue
        a = np.asarray(pot[key], dtype=float)
        if a.shape != (2,) or not np.all(np.isfinite(a)) or not np.all(a > 0):
            bad.append(f"{key} = {a.tolist()}")
            continue
        out[pl] = (float(a[0]), float(a[1]))
    if bad:
        raise Stop("C2-POT: POT NOT COMMITTED: " + "; ".join(bad))
    return out


def check_playlists(rows: list[dict]) -> None:
    """C2-PL: exactly the 12 playlists, bands 0-3, samples Data and MC."""
    pls = {r["playlist"] for r in rows}
    bands = {int(r["band"]) for r in rows}
    samples = {r["sample"] for r in rows}
    if pls != set(PLAYLISTS) or bands != {0, 1, 2, 3} or samples != {"Data", "MC"}:
        raise Stop(f"C2-PL: playlists {sorted(pls)}, bands {sorted(bands)}, samples {sorted(samples)}")


def scaled_sums(rows: list[dict], playlists: list[str], scale: dict[str, float]) -> dict:
    """Sums by (band, sign, sample) over the given playlists, signs - and +; MC rows times scale[pl] (w2 squared)."""
    out: dict = {}
    keep = set(playlists)
    for r in rows:
        if r["playlist"] not in keep or r["sign"] not in SIGNS:
            continue
        k = (int(r["band"]), r["sign"], r["sample"])
        s = 1.0 if r["sample"] == "Data" else scale[r["playlist"]]
        acc = out.setdefault(k, dict.fromkeys(FIELDS, 0.0))
        for fld in FIELDS:
            v = float(r[fld])
            if not math.isfinite(v):
                raise Stop(f"C2-PL: non-finite {fld} in {r['playlist']} {k}")
            acc[fld] += v * (s * s if fld.endswith("w2") else s)
    return out


def compare_table(sums: dict, table: list[dict], name: str) -> None:
    """C2-MERGED / C2-INDIV: every (band, sign in -/+, sample) row of score.py's table, reproduced field by field."""
    seen, bad = set(), []
    for r in table:
        if r["sign"] not in SIGNS:
            continue
        k = (int(r["band"]), r["sign"], r["sample"])
        seen.add(k)
        got = sums.get(k)
        if got is None:
            bad.append(f"{k} absent")
            continue
        for fld in FIELDS:
            if not close(got[fld], float(r[fld])):
                bad.append(f"{k} {fld} {got[fld]!r} vs {float(r[fld])!r}")
    extra = set(sums) - seen
    if extra:
        bad.append(f"rows not in the table: {sorted(extra)}")
    if bad:
        raise Stop(f"{name}: " + "; ".join(bad[:6]))


def ratio(rows: list[dict], playlists: list[str], bands: tuple, scale: dict[str, float]) -> dict:
    """R = D/P with sigma_R = R sqrt(1/D + V_P/P^2), per-playlist scaled (section 2's definitions)."""
    s = scaled_sums(rows, playlists, scale)
    D = sum(v["tune_weight"] for (b, _, smp), v in s.items() if b in bands and smp == "Data")
    P = sum(v["fold"] for (b, _, smp), v in s.items() if b in bands and smp == "MC")
    V = sum(v["fold_w2"] for (b, _, smp), v in s.items() if b in bands and smp == "MC")
    if not (math.isfinite(D) and math.isfinite(P) and math.isfinite(V)) or D <= 0 or P <= 0 or V < 0:
        raise Stop(f"item 2: empty or non-finite count for {playlists} bands {bands}: D={D}, P={P}, V_P={V}")
    R = D / P
    return {"D": D, "P": P, "V_P": V, "R": R, "sigma": R * math.sqrt(1.0 / D + V / P**2)}


def excess_class(R: float, sigma: float) -> str:
    z = (R - 1.0) / sigma
    return "EXCESS PRESENT" if z >= 3 else "DEFICIT" if z <= -3 else "NOT RESOLVED"


def pair_class(ra: float, sa: float, rb: float, sb: float) -> tuple[float, str]:
    """z = (R_G - R_H)/sqrt(sigma_G^2 + sigma_H^2); DIFFER at |z| >= 3."""
    z = (ra - rb) / math.hypot(sa, sb)
    return z, ("DIFFER" if abs(z) >= 3 else "NOT SEPARATED")


def item2(rows, pot, merged, validation, validation_pls) -> dict:
    pots = pot_ratios(pot, PLAYLISTS)
    check_playlists(rows)
    md = sum(p[0] for p in pots.values()) / sum(p[1] for p in pots.values())
    compare_table(scaled_sums(rows, PLAYLISTS, dict.fromkeys(PLAYLISTS, md)), merged, "C2-MERGED")
    indiv = {pl: d / m for pl, (d, m) in pots.items()}
    if not set(validation_pls) <= set(PLAYLISTS) or not validation_pls:
        raise Stop(f"C2-INDIV: validation playlists {validation_pls}")
    compare_table(scaled_sums(rows, list(validation_pls), indiv), validation, "C2-INDIV")
    msum = scaled_sums(rows, PLAYLISTS, dict.fromkeys(PLAYLISTS, md))
    bad = [(k, msum.get((k[0], k[1], "Data"), {}).get("tune_weight"), v) for k, v in README_HIGH_DATA.items()
           if msum.get((k[0], k[1], "Data"), {}).get("tune_weight") != v]
    if bad:
        raise Stop(f"C2-README: {bad}")
    out = {"controls_passed": ["C2-POT", "C2-PL", "C2-MERGED", "C2-INDIV", "C2-README"], "groups": {}}
    allr = ratio(rows, PLAYLISTS, HIGH, indiv)
    out["ALL"] = allr   # the reference for DR; the declaration gives ALL no class
    out["sigma_DR_note"] = ("sigma_DR treats R_G and R_ALL as independent, although G is inside ALL: "
                            "it overstates the uncertainty (declared, not corrected)")
    for g, pls in GROUPS.items():
        r = ratio(rows, pls, HIGH, indiv)
        dr = r["R"] / allr["R"]
        out["groups"][g] = {
            **r, "class": excess_class(r["R"], r["sigma"]), "z_vs_1": (r["R"] - 1) / r["sigma"],
            "R_20_40": ratio(rows, pls, (0,), indiv)["R"], "R_40_60": ratio(rows, pls, (1,), indiv)["R"],
            "DR": dr, "sigma_DR": dr * math.hypot(r["sigma"] / r["R"], allr["sigma"] / allr["R"]),
        }
    out["pairs"] = {}
    for a, b in (("A", "B"), ("A", "C"), ("B", "C")):
        ga, gb = out["groups"][a], out["groups"][b]
        z, cls = pair_class(ga["R"], ga["sigma"], gb["R"], gb["sigma"])
        out["pairs"][f"{a}-{b}"] = {"z": z, "class": cls}
    return out


# ---------------------------------------------------------------- items 3 and 4 (sections 3 and 4)

def pick(g: dict, name: str) -> dict:
    hits = [p for p in g["predictions"] if p["name"] == name]
    if len(hits) != 1:
        raise Stop(f"C3-CELLS: prediction {name} appears {len(hits)} times")
    return hits[0]


def finite(x: np.ndarray, positive: bool = False) -> bool:
    x = np.asarray(x, dtype=float)
    return bool(np.all(np.isfinite(x)) and (not positive or np.all(x > 0)))


def controls_3(periods, g, dp, fig) -> dict:
    """C3-CELLS, C3-F, C3-RESID, C3-SIGMA, C3-SUM and C3-POOLED: every control that stops items 3 AND 4.

    Returns the arrays items 3 and 4 use. Every comparison is preceded by a finiteness check, since a NaN compares
    False against any tolerance and would otherwise pass."""
    dp_cells = [c["cell"] if isinstance(c, dict) else c for c in dp["cells"]]
    fig_cells = list(fig["relative_sigma_reported_pct"])
    if periods["cells"] != CELLS or dp_cells != CELLS or fig_cells != CELLS:
        raise Stop(f"C3-CELLS: periods {periods['cells']}, dp {dp_cells}, fig {fig_cells}")
    f = np.asarray(dp["f"], dtype=float)
    if f.shape != (16,) or not finite(f, positive=True):
        raise Stop("C3-F: dp f is not 16 finite positive values")
    preds, series = {}, {s["name"]: s for s in fig["series"]}
    for n in HYDRO:
        p = pick(g, n)
        if p["cells"] != CELLS:
            raise Stop(f"C3-CELLS: {n} cells {p['cells']}")
        if p["f"] != dp["f"]:
            raise Stop(f"C3-F: {n}'s f differs from dp f")
        gp = np.asarray(p["g"], dtype=float)
        own = np.asarray(p["g_over_f_minus_1"], dtype=float)
        st = np.asarray(p["sigma_total_over_f"], dtype=float)
        if n not in series or list(series[n]["residual_pct"]) != CELLS:
            raise Stop(f"C3-RESID: {n} not in the figure's series with 16 cells")
        figr = np.array([series[n]["residual_pct"][c] for c in CELLS], dtype=float) / 100.0
        if not (finite(gp) and finite(own) and finite(figr)) or own.shape != (16,) or gp.shape != (16,):
            raise Stop(f"C3-RESID: {n}: non-finite or misshapen g, g/f - 1 or figure residual")
        if np.max(np.abs(own - (gp / f - 1))) > 1e-12 or np.max(np.abs(own - figr)) > 1e-12:
            raise Stop(f"C3-RESID: {n}: recomputed {np.max(np.abs(own - (gp / f - 1))):.3g}, "
                       f"figure {np.max(np.abs(own - figr)):.3g}")
        if st.shape != (16,) or not finite(st, positive=True):
            raise Stop(f"C3-SIGMA: {n}'s sigma_total_over_f is not 16 finite positive values")
        preds[n] = {"gf": own, "sig_tot": st}
    C = np.asarray(dp["matrices"][C_REP], dtype=float)
    if C.shape != (16, 16) or not finite(np.diag(C), positive=True):
        raise Stop("C3-SIGMA: C_rep is not 16 x 16 with a finite positive diagonal")
    srep = np.sqrt(np.diag(C)) / f
    rec = np.asarray(dp["relative_sigma"][C_REP], dtype=float)
    figs = np.array([fig["relative_sigma_reported_pct"][c] for c in CELLS], dtype=float) / 100.0
    if not (finite(rec) and finite(figs)):
        raise Stop("C3-SIGMA: non-finite recorded or figure sigma")
    if np.max(np.abs(srep - rec)) > 1e-9 or np.max(np.abs(srep - figs)) > 1e-9:
        raise Stop(f"C3-SIGMA: record {np.max(np.abs(srep - rec)):.3g}, figure {np.max(np.abs(srep - figs)):.3g}")
    e = periods["constants"]["exposure_share"]
    per = periods["g_vs_5A"]["periods"]
    gX = {X: np.asarray(per[PERIOD_KEY[X]]["g_5b"], dtype=float) for X in GROUPS}
    sX = {X: np.asarray(per[PERIOD_KEY[X]]["g_5b_noise_sigma"], dtype=float) for X in GROUPS}
    ev = [e.get(PERIOD_KEY[X]) for X in GROUPS]
    if (not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in ev)
            or not all(gX[X].shape == (16,) and finite(gX[X]) for X in GROUPS)
            or not all(sX[X].shape == (16,) and finite(sX[X], positive=True) for X in GROUPS)):
        raise Stop("C3-SUM: exposure shares, offsets or their noise sigma not finite (and positive where required)")
    tot = sum(e[PERIOD_KEY[X]] * gX[X] for X in GROUPS)
    if np.max(np.abs(tot)) > 1e-9:
        raise Stop(f"C3-SUM: max |sum e g| = {np.max(np.abs(tot)):.3g}")
    ix = [CELLS.index(c) for c in HIGH_PT]
    bad = {n: [CELLS[i] for i in ix if not preds[n]["gf"][i] < 0] for n in HYDRO}   # "not < 0" also catches NaN
    if any(bad.values()):
        raise Stop(f"C3-POOLED: pooled margin not negative in {bad}")
    st_minus_rep = max(float(np.max(np.abs(preds[n]["sig_tot"] - srep))) for n in HYDRO)
    return {"preds": preds, "srep": srep, "gX": gX, "sX": sX, "sig_tot_minus_sig_rep_max": st_minus_rep}


def margin(a: dict, n: str, X: str | None) -> np.ndarray:
    """mu_{p,X,c} = (g_p/f - 1) - g_X; X None is the pooled margin."""
    gf = a["preds"][n]["gf"]
    return gf if X is None else gf - a["gX"][X]


def cell_flags(m: float, s: float, sr: float) -> dict:
    """Section 3: below if mu < 0 (mu >= 0 is not below); within period noise if |mu| < 2s; within the reported
    sigma if |mu| < sigma_rep (both strict)."""
    return {"below": m < 0, "within_2s": abs(m) < 2 * s, "within_sigma_rep": abs(m) < sr}


def item3(a: dict) -> dict:
    ix = [CELLS.index(c) for c in HIGH_PT]
    out = {"controls_passed": ["C3-CELLS", "C3-F", "C3-RESID", "C3-SIGMA", "C3-SUM", "C3-POOLED"],
           "pooled": {n: {CELLS[i]: float(margin(a, n, None)[i]) for i in ix} for n in HYDRO}, "groups": {},
           "sigma_tot_note": ("sigma_tot is g's sigma_total_over_f, the declared field; for these predictions it differs "
                              f"from sigma_rep by at most {a['sig_tot_minus_sig_rep_max']:.3g} (the declaration's "
                              "parenthetical 'C_rep plus V_g' does not describe this field)")}
    for X in GROUPS:
        gx = {"predictions": {}}
        for n in HYDRO:
            mu = margin(a, n, X)
            cells = {}
            for i in ix:
                m, s, sr, st = float(mu[i]), float(a["sX"][X][i]), float(a["srep"][i]), float(a["preds"][n]["sig_tot"][i])
                cells[CELLS[i]] = {"mu": m, "mu_over_s": m / s, "mu_over_sigma_rep": m / sr, "mu_over_sigma_tot": m / st,
                                   **cell_flags(m, s, sr)}
            failing = [c for c, v in cells.items() if not v["below"]]
            gx["predictions"][n] = {"class": "ALL BELOW" if not failing else "NOT ALL BELOW",
                                    "not_below": failing, "cells": cells}
        fails = [(n, c) for n in HYDRO for c in gx["predictions"][n]["not_below"]]
        gx["sentence"] = "HOLDS" if not fails else "FAILS"
        if fails and all(gx["predictions"][n]["cells"][c]["within_sigma_rep"] for n, c in fails):
            gx["sentence_note"] = "no failing margin exceeds the reported per-cell sigma"
        out["groups"][X] = gx
    return out


def mec_reading(mu_cv: float, mu_mec: float) -> str:
    return "HOLDS" if (mu_mec > 0 and mu_mec > mu_cv) else "FAILS"


def item4(a: dict) -> dict:
    ix = {c: CELLS.index(c) for c in MEC_CELLS}
    pooled = {c: mec_reading(float(margin(a, "genie_cv", None)[i]), float(margin(a, "genie_mec", None)[i]))
              for c, i in ix.items()}
    if any(v != "HOLDS" for v in pooled.values()):
        raise Stop(f"C4-POOLED: {pooled}")
    out = {"controls_passed": ["C4-POOLED"], "pooled": pooled, "groups": {},
           "note": "mu_mec - mu_cv = (g_mec - g_cv)/f does not depend on the group; the group enters only through mu_mec > 0"}
    for X in GROUPS:
        out["groups"][X] = {}
        for c, i in ix.items():
            cv, mec = float(margin(a, "genie_cv", X)[i]), float(margin(a, "genie_mec", X)[i])
            out["groups"][X][c] = {"mu_cv": cv, "mu_mec": mec, "reading": mec_reading(cv, mec)}
    return out


# ---------------------------------------------------------------- run

def run_item(fn, *args) -> tuple[dict, bool]:
    try:
        return fn(*args), True
    except Stop as e:
        return {"STOP": str(e)}, False


def items34(periods, g, dp, fig) -> tuple[dict, dict, bool]:
    """Items 3 and 4. A failed C3 control (C3-POOLED included) stops BOTH; C4-POOLED stops item 4 only."""
    a, ok = run_item(controls_3, periods, g, dp, fig)
    if not ok:
        return a, a, False
    i3, ok3 = run_item(item3, a)
    i4, ok4 = run_item(item4, a)
    return i3, i4, ok3 and ok4


def summary(res: dict) -> str:
    L = ["RP-READOUT (DECLARATION.md 30153c2a): readings", ""]
    i2 = res["item2"]
    L.append("item 2: high-p_parallel (>=60 GeV/c) data/prediction, per-playlist POT, statistical errors only")
    if "STOP" in i2:
        L.append(f"  STOP: {i2['STOP']}")
    else:
        a = i2["ALL"]
        L.append(f"  ALL  R = {a['R']:.4f} +- {a['sigma']:.4f}  (D {a['D']:.0f}, P {a['P']:.1f})  (reference for DR; no class)")
        for g, v in i2["groups"].items():
            L.append(f"  {g}    R = {v['R']:.4f} +- {v['sigma']:.4f}  (D {v['D']:.0f}, P {v['P']:.1f})  z {v['z_vs_1']:+.4f}  "
                     f"{v['class']};  DR {v['DR']:.4f} +- {v['sigma_DR']:.4f};  beside: R(20-40) {v['R_20_40']:.4f}, "
                     f"R(40-60) {v['R_40_60']:.4f}")
        L.append("  pairs: " + ", ".join(f"{k} z {v['z']:+.4f} {v['class']}" for k, v in i2["pairs"].items()))
        L.append(f"  note: {i2['sigma_DR_note']}")
    it = res["item3"]
    L += ["", "item 3: sign of (prediction - x_X), R08-R15; mu = (g/f - 1) - g_X"]
    if "STOP" in it:
        L.append(f"  STOP: {it['STOP']}")
    else:
        L.append("  pooled mu (%): " + "; ".join(f"{n} " + " ".join(f"{c} {v*100:+.2f}" for c, v in d.items())
                                               for n, d in it["pooled"].items()))
        L.append(f"  note: {it['sigma_tot_note']}")
        for X, v in it["groups"].items():
            L.append(f"  {X}: sentence {v['sentence']}" + (f" ({v['sentence_note']})" if "sentence_note" in v else ""))
            for n, p in v["predictions"].items():
                L.append(f"    {n}: {p['class']}")
                for c, w in p["cells"].items():
                    L.append(f"      {c} mu {w['mu']*100:+.3f}%  {w['mu_over_s']:+.3f} s  {w['mu_over_sigma_rep']:+.4f} "
                             f"sigma_rep  {w['mu_over_sigma_tot']:+.4f} sigma_tot  {'below' if w['below'] else 'NOT BELOW'}"
                             f"{'  within 2s' if w['within_2s'] else ''}{'  within sigma_rep' if w['within_sigma_rep'] else ''}")
    it = res["item4"]
    L += ["", "item 4: MEC in R02, R06 (HOLDS if mu_mec > 0 and mu_mec > mu_cv)"]
    if "STOP" in it:
        L.append(f"  STOP: {it['STOP']}")
    else:
        L.append("  pooled: " + ", ".join(f"{c} {r}" for c, r in it["pooled"].items()))
        L.append(f"  note: {it['note']}")
        for X, v in it["groups"].items():
            L.append(f"  {X}: " + "; ".join(f"{c} {w['reading']} (mu_cv {w['mu_cv']*100:+.2f}%, mu_mec "
                                           f"{w['mu_mec']*100:+.2f}%)" for c, w in v.items()))
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=RECORD / "run")
    args = ap.parse_args(argv)
    paths, bad, measured = {}, [], {}
    for k, (rel, want) in OPERANDS.items():
        p = STATE / rel
        got = sha256(p) if p.is_file() else "missing"
        paths[k], measured[k] = p, got
        if got != want:
            bad.append(f"{k}: {rel} {got} != {want}")
    if bad:
        print("STOP: operand sha256\n  " + "\n  ".join(bad), file=sys.stderr)
        return 3
    rows = read_rows(paths["counts"])
    with np.load(paths["pot"], allow_pickle=False) as z:
        pot = {k: z[k] for k in z.files if k.endswith("_pot")}
    vpls = json.loads(paths["control_fit"].read_text())["validation"]
    res: dict = {"schema": "rp-readout/1", "declaration": "docs/orchestration/state/rp-readout-20261128/DECLARATION.md",
                 "operands_sha256": measured, "code_sha256": sha256(Path(__file__).resolve())}
    res["item2"], ok2 = run_item(item2, rows, pot, read_rows(paths["merged"]), read_rows(paths["validation"]), vpls)
    j = {k: json.loads(paths[k].read_text()) for k in ("periods", "g", "dp", "fig")}
    res["item3"], res["item4"], ok34 = items34(j["periods"], j["g"], j["dp"], j["fig"])
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "rp_readout.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    (args.out / "rp_readout.txt").write_text(summary(res))
    print(summary(res), end="")
    return 0 if (ok2 and ok34) else 2


if __name__ == "__main__":
    sys.exit(main())
