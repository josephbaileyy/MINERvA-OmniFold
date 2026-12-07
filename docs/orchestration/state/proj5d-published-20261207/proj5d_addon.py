#!/usr/bin/env python3
"""PROJ5D-ADDON (2026-12-07): does the shape difference against MINERvA appear in the 5D projection too?

PROVISIONAL side product, from one lane with no second read. Central values only, with no statement of significance.

Usage: python3 -I proj5d_addon.py <inputs dir> <proj5d-out.json> <out json>

(i)  On OUR grid, the 5D central result against the adopted 2D-only result E_R.
     E_R is partb/out/ER/xsec.root, sha256 a5c13fc3..., adopted by DECISION-20261024-joseph-adopt-re2-2d-refined.
     The 5D side is the committed xsec_flat x volume, summed over the three hadronic axes, divided by our dpT dp||.
     Compared: E_R's reported cells only, the 205 non-zero ones.
(ii) On the PUBLISHED grid:
     - 5D/MINERvA - 1 is taken from proj5d-out.json, which this script checks by sha256;
     - 2D-only/MINERvA - 1 uses E, the 2D unfolding on the published pT edges: tier1/units/e/er.root, sha256
       5171c7b8..., committed in 1e0d2ee5d. It is the note's Sec. 5.1 central-value comparison and Fig. 2's markers
       (note-fig2bars-20261129 README:49; check_sec4 evw2d_refs). E is on the published edges, so all 205 bins are
       compared and none is dropped or interpolated at the shifted edges.
     The script reports the Pearson and Spearman correlations of the two per-bin relative differences, and each pT
     row's share of sum |Delta sigma| (|d2sigma difference| x bin area, cm^2/nucleon), for both.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import uproot

PINS = {
    "constants.npz": "d2aac0664f8677b29414a0be9cfdf570af54f3df80a851297ccef21ebdf98e01",
    "ER_xsec.root": "a5c13fc38d64242bc9ee459fac87568a2f97fddf7a3ac97cc6f91eb4c2a31cef",
    "E_pubedges_er.root": "5171c7b8ecacda6090e242349dd622218c1c38885c60ef8b91027033a8c4b780",
    "release.root": "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3",
}
OUT1_SHA = "f56248ca188c8486a977af7b3111dc745148f520cc709b50ec0abd975a99d31b"
OUR_PT = np.array([0.0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5])
PUB_PT = np.array([0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5])
PZ = np.array([1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0])


class Stop(Exception):
    pass


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def h2(path: Path, pt_edges) -> np.ndarray:
    h = uproot.open(path)["hXSec2D"]
    if not (np.allclose(h.axis(0).edges(), pt_edges, rtol=0, atol=1e-12) and
            np.allclose(h.axis(1).edges(), PZ, rtol=0, atol=1e-12)):
        raise Stop(f"C-AX FAIL {path.name}: axes {h.axis(0).edges()} {h.axis(1).edges()}")
    return np.asarray(h.values(), float)  # (14 pT, 16 p||)


def rank(a):
    r = np.empty(a.size)
    r[np.argsort(a, kind="stable")] = np.arange(a.size)
    return r


def label(e, ip, iz):
    return f"pT [{e[ip]:g},{e[ip + 1]:g}) x p|| [{PZ[iz]:g},{PZ[iz + 1]:g})"


def main(inp: Path, out1: Path, out: Path) -> int:
    lines = []
    for n, want in PINS.items():
        if sha(inp / n) != want:
            raise Stop(f"C0 FAIL {n}")
    if sha(out1) != OUT1_SHA:
        raise Stop("C0 FAIL proj5d-out.json")
    lines.append("C0 PASS: constants.npz, E_R a5c13fc3, E 5171c7b8, release 6c6dce72 and proj5d-out.json equal their pins")

    # (i) our grid
    c = np.load(inp / "constants.npz")
    shape = c["completeness"].shape
    sig = (c["xsec_flat"] * c["volume"]).reshape(shape).sum(axis=(2, 3, 4))  # (14, 16) cm^2/nucleon
    area_our = np.outer(np.diff(OUR_PT), np.diff(PZ))
    d5_our = sig / area_our
    if not (np.array_equal(c["edges_0"], OUR_PT) and np.array_equal(c["edges_1"], PZ)):
        raise Stop("C-AX FAIL: constants.npz edges are not our (pT, p||) grid")
    ER = h2(inp / "ER_xsec.root", OUR_PT)
    rep = ER != 0
    if int(rep.sum()) != 205:
        raise Stop(f"C-REP FAIL: E_R has {int(rep.sum())} non-zero cells")
    if np.any(d5_our[~rep] != 0):
        lines.append(f"    note: 5D is non-zero in {int((d5_our[~rep] != 0).sum())} of E_R's unreported cells "
                     f"(not compared)")
    r_i = d5_our[rep] / ER[rep] - 1
    tot5, tot2 = float((d5_our * area_our)[rep].sum()), float((ER * area_our)[rep].sum())
    lines.append(f"(i) our grid, 5D/E_R - 1 over E_R's 205 reported cells: median {np.median(r_i):+.4f}, "
                 f"median |.| {np.median(np.abs(r_i)):.4f}, max |.| {np.max(np.abs(r_i)):.4f}; "
                 f"integral ratio {tot5 / tot2:.4f}")
    idx = np.argwhere(rep)
    for k in np.argsort(-np.abs(r_i))[:5]:
        ip, iz = idx[k]
        lines.append(f"  top {label(OUR_PT, ip, iz)}: {r_i[k]:+.4f} (5D {d5_our[ip, iz]:.4e}, E_R {ER[ip, iz]:.4e})")

    # (ii) published grid
    o1 = json.loads(out1.read_text())
    E = h2(inp / "E_pubedges_er.root", PUB_PT)
    pub = np.asarray(uproot.open(inp / "release.root")["pt_pl_cross_section"].values(), float).T
    area_pub = np.outer(np.diff(PUB_PT), np.diff(PZ))
    bins = o1["bins"]
    if len(bins) != 205:
        raise Stop("C-REP FAIL: proj5d-out.json bins")
    ours = np.zeros((14, 16))
    mask = np.zeros((14, 16), bool)
    for b in bins:
        ours[b["ip"] - 1, b["iz"] - 1] = b["ours"]
        mask[b["ip"] - 1, b["iz"] - 1] = True
    if not np.array_equal(mask, E != 0) or not np.array_equal(mask, pub != 0):
        raise Stop("C-REP FAIL: the 205-bin masks of 5D, E and MINERvA differ")
    r5 = ours[mask] / pub[mask] - 1
    r2 = E[mask] / pub[mask] - 1
    pear = float(np.corrcoef(r5, r2)[0, 1])
    spear = float(np.corrcoef(rank(r5), rank(r2))[0, 1])
    lines.append(f"(ii) published grid, 205 bins (every reported bin; E is on the published edges, nothing dropped): "
                 f"5D/MINERvA-1 median {np.median(r5):+.4f} med|.| {np.median(np.abs(r5)):.4f}; "
                 f"E(2D-only)/MINERvA-1 median {np.median(r2):+.4f} med|.| {np.median(np.abs(r2)):.4f}")
    lines.append(f"     correlation across bins of the two relative differences: Pearson {pear:+.3f}, "
                 f"Spearman {spear:+.3f}; same sign in {int((np.sign(r5) == np.sign(r2)).sum())} of 205")
    a5 = np.abs(ours - pub) * area_pub
    a2 = np.abs(E - pub) * area_pub
    a5[~mask] = 0
    a2[~mask] = 0
    s5, s2 = a5.sum(axis=1) / a5.sum(), a2.sum(axis=1) / a2.sum()
    lines.append(f"     sum |Delta sigma| (cm^2/nucleon): 5D {a5.sum():.4e}, 2D-only {a2.sum():.4e}; "
                 f"share by pT row (5D | 2D-only):")
    for ip in range(14):
        lines.append(f"       pT [{PUB_PT[ip]:g},{PUB_PT[ip + 1]:g}): {s5[ip]:.3f} | {s2[ip]:.3f}")
    rows5 = (ours * area_pub).sum(axis=1) / (pub * area_pub).sum(axis=1) - 1
    rows2 = (E * area_pub).sum(axis=1) / (pub * area_pub).sum(axis=1) - 1
    lines.append("     per pT row, integrated over p|| (row/MINERvA - 1), 5D | 2D-only: " + "; ".join(
        f"[{PUB_PT[i]:g},{PUB_PT[i + 1]:g}) {rows5[i]:+.4f}|{rows2[i]:+.4f}" for i in range(14)))
    lines.append(f"     integral/MINERvA: 5D {(ours * area_pub)[mask].sum() / (pub * area_pub)[mask].sum():.4f}, "
                 f"2D-only {(E * area_pub)[mask].sum() / (pub * area_pub)[mask].sum():.4f}")
    out.write_text(json.dumps({"schema": "proj5d-addon/1", "status": "PROVISIONAL side product; central values only",
                               "pins": PINS, "input_paths": {n: str((inp / n).resolve()) for n in PINS}, "proj5d_out_sha256": OUT1_SHA, "lines": lines,
                               "r5_pub": r5.tolist(), "r2_pub": r2.tolist(), "r_i": r_i.tolist()}, indent=1) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])))
    except Stop as e:
        print(str(e))
        sys.exit(3)
