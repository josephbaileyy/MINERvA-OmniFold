#!/usr/bin/env python3
"""PROJ5D-PUBLISHED (2026-12-07): the five-observable central result projected onto MINERvA's published (pT, p||) grid.

PROVISIONAL side product, from one lane with no second read. It covers central values only: there is no uncertainty
of ours at this binning, and no closure or coverage test at this binning. It is not a result of the note.

Usage: python3 -I proj5d_published.py <inputs dir> <out json>

Inputs, all in <inputs dir>; each sha256 is checked against its pin before the file is opened:
  weights.npz, constants.npz, constants.json  EVW5D central per-row weights (SHA256SUMS 31075af6..., itself pinned)
  release.root                                the published release, cov_ptpl_minerva_inclusive_6GeV.root (6c6dce72)
  data_result_ptpl_2D_minerva_inclusive_6GeV.txt  the release's value and uncertainty table (02153e7a)
  quad4-run2.json, cr.vf.json                 the recorded quadrant comparison (QUAD4-PUB run-2) and its CR input

Method:
- Per row r in fine cell f: c_r = 1e4 * w_unfolded_r / (completeness_f * flux[pT bin of f] * n_nucleons * data_pot),
  in cm^2/nucleon. This is constants.json's committed formula times volume_f. c_r = 0 unless the row's fine cell is in
  the saved good mask; rows outside the fine grid (fine_index < 0) are in no cell and also get 0.
- Ours per published bin: the sum of c_r over rows whose (truth_pt, truth_pz) fall in the bin, divided by the bin's
  area dpT * dp|| (GeV/c)^2. The result is d2sigma/dpT dp|| in cm^2/(GeV/c)^2/nucleon, the release's unit.
- The 5D sum runs over all of E_avail, q3 and W: their fine edges span 0-100 GeV, the whole axis.
Controls C0 (pins), C1 (reproduce xsec_flat and f_R) and C2 (reproduce the recorded quadrant comparison) run first.
If one fails, the script prints only that line and exits 3.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import uproot

PINS = {
    "weights.npz": "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6",
    "constants.npz": "d2aac0664f8677b29414a0be9cfdf570af54f3df80a851297ccef21ebdf98e01",
    "constants.json": "8f009d828163161418e94997428c80a8c723fa3a015fcb63165861aa3312c3aa",
    "SHA256SUMS": "31075af667c6cda13d76b0e09831a5e40180069615853a30ae34a325b8be8718",
    "release.root": "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3",
    "data_result_ptpl_2D_minerva_inclusive_6GeV.txt": "02153e7af054a98254ddfc42cce65fc7520f95032c544dbc33555ac60376c2f3",
    "quad4-run2.json": "a1288f09ca036880020825b5cf7f840b37a411edff7e09e915567f3bd6ef6240",
    "cr.vf.json": "f58bc91280436c83d5cadf8a123c8184d66068f66208ff04a3e89d6cf5d849f1",
}
PUB_PT = np.array([0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5])
PUB_PZ = np.array([1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0])
QUAD = {"QA": ((0.0, 0.7), (1.5, 4.5)), "QB": ((0.0, 0.7), (4.5, 60.0)),
        "QC": ((0.7, 4.5), (1.5, 4.5)), "QD": ((0.7, 4.5), (4.5, 60.0))}
QCELLS = {"QA": range(0, 4), "QB": range(4, 8), "QC": range(8, 12), "QD": range(12, 16)}
TOL_C1 = 1e-12     # relative, C1 (float64 sums of the same rows in a different order)
TOL_C2_S = 1e-6    # relative, C2 quadrant sums vs the record (its boxes add 8.9e-46 to QA, about 1e-7)
TOL_C2_PCT = 0.005 # percentage points, C2 d_pct vs the record (the note prints two decimals)


class Stop(Exception):
    pass


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def main(inp: Path, out: Path) -> int:
    lines: list[str] = []
    for name, want in PINS.items():
        got = sha(inp / name)
        if got != want:
            raise Stop(f"C0 FAIL {name}: sha256 {got} != pin {want}")
    sums = {l.split()[1]: l.split()[0] for l in (inp / "SHA256SUMS").read_text().splitlines() if l.strip()}
    for name in ("weights.npz", "constants.npz", "constants.json"):
        if sums.get(name) != PINS[name]:
            raise Stop(f"C0 FAIL {name}: not the SHA256SUMS line")
    lines.append("C0 PASS: 8 inputs equal their pins; weights/constants equal SHA256SUMS (31075af6...)")

    cj = json.loads((inp / "constants.json").read_text())
    c = np.load(inp / "constants.npz")
    w = np.load(inp / "weights.npz")
    comp = c["completeness"].ravel()
    good = c["good"].ravel()
    vol = c["volume"].astype(float)
    f2c = c["fine_to_cell"]
    xsec_flat = c["xsec_flat"]
    shape = c["completeness"].shape
    if int(np.prod(shape)) != vol.size or comp.size != xsec_flat.size:
        raise Stop("C1 FAIL: shapes")
    flux_pt = np.asarray(cj["flux_per_m2_per_POT_by_pt_bin"], float)
    if not np.array_equal(flux_pt, c["flux"]):
        raise Stop("C1 FAIL: constants.json flux != constants.npz flux")
    N, POT, CM2 = float(cj["n_nucleons"]), float(cj["data_pot"]), float(cj["cm2_per_m2"])
    ptbin_of_f = np.unravel_index(np.arange(comp.size), shape)[0]

    fi = w["fine_index"].astype(np.int64)
    wu = w["w_unfolded"].astype(float)
    tpt = w["truth_pt"].astype(float)
    tpz = w["truth_pz"].astype(float)
    n_rows = fi.size
    if n_rows != int(cj["n_rows"]):
        raise Stop(f"C1 FAIL: {n_rows} rows, constants.json says {cj['n_rows']}")
    inside = fi >= 0
    rowgood = np.zeros(n_rows, bool)
    rowgood[inside] = good[fi[inside]]
    contrib = np.zeros(n_rows)
    fg = fi[rowgood]
    contrib[rowgood] = CM2 * wu[rowgood] / (comp[fg] * flux_pt[ptbin_of_f[fg]] * N * POT)

    # C1: the same per-row machinery on OUR fine grid
    per_f = np.bincount(fg, weights=contrib[rowgood], minlength=comp.size)
    d5 = np.zeros(comp.size)
    d5[good] = per_f[good] / vol[good]
    scale = float(np.max(np.abs(xsec_flat)))
    dmax = float(np.max(np.abs(d5 - xsec_flat)))
    nz = xsec_flat != 0
    relmax = float(np.max(np.abs(d5[nz] / xsec_flat[nz] - 1)))
    if not (relmax <= TOL_C1 and np.all(d5[~nz] == 0.0)):
        raise Stop(f"C1 FAIL xsec_flat: max rel diff {relmax:.3e} > {TOL_C1:.0e}")
    fR = np.array([per_f[(f2c == k) & good].sum() for k in range(16)])
    fR_rec = np.asarray(cj["f_cm2_per_nucleon"], float)
    relR = float(np.max(np.abs(fR / fR_rec - 1)))
    if relR > TOL_C1:
        raise Stop(f"C1 FAIL f_R: max rel diff {relR:.3e} > {TOL_C1:.0e}")
    lines.append(f"C1 PASS xsec_flat: 65856 fine cells, max rel diff {relmax:.2e} (tol {TOL_C1:.0e}), "
                 f"max abs diff {dmax:.2e} (max |xsec_flat| {scale:.3e}); zero cells exactly zero")
    lines.append(f"C1 PASS f_R: 16 cells, max rel diff {relR:.2e} (tol {TOL_C1:.0e})")
    n_out = int((~inside).sum())
    n_bad = int((inside & ~rowgood).sum())
    lines.append(f"    rows {n_rows}: outside the fine grid {n_out}, in a fine cell outside the good mask {n_bad} "
                 f"(w_unfolded share {wu[inside & ~rowgood].sum() / wu.sum():.3e}); both get 0, as the formula does")

    # published side
    f = uproot.open(inp / "release.root")
    h = f["pt_pl_cross_section"]
    ex, ey = h.axis(0).edges(), h.axis(1).edges()
    if not (np.array_equal(ex, PUB_PZ) and np.array_equal(ey, PUB_PT)):
        raise Stop(f"C2 FAIL: release axes {ex} {ey}")
    X = np.asarray(h.values(), float).T  # (14 pT, 16 p||)
    tot = np.zeros_like(X)
    for r in (inp / "data_result_ptpl_2D_minerva_inclusive_6GeV.txt").read_text().split()[1:]:
        pzb, ptb, xs, _st, tu = r.split(",")
        ip, iz = int(ptb) - 1, int(pzb) - 1
        if abs(X[ip, iz] - float(xs)) > 0.5 * 10 ** (int(xs.split("e")[1]) - 2) * (1 + 1e-9):
            raise Stop(f"C2 FAIL: release value ({ptb},{pzb}) {X[ip, iz]} != text {xs}")
        tot[ip, iz] = float(tu)
    area = np.outer(np.diff(PUB_PT), np.diff(PUB_PZ))

    # ours on the published grid (rows with c_r = 0 drop out; truth outside 0-4.5 x 1.5-60 falls in no bin)
    H, _, _ = np.histogram2d(tpt[rowgood], tpz[rowgood], bins=[PUB_PT, PUB_PZ], weights=contrib[rowgood])
    ours = H / area

    # C2: the recorded quadrant comparison, by its own definition (quad4_pub.py: S16 = sum of the quadrant's 4 cells
    # + its unreported boxes at P5; Spub = sum of published density x area over the quadrant's bins)
    q4 = json.loads((inp / "quad4-run2.json").read_text())["quadrants"]
    cr = json.loads((inp / "cr.vf.json").read_text())["quadrants"]
    for qn, ((p0, p1), (z0, z1)) in QUAD.items():
        mrow = rowgood & (tpt >= p0) & (tpt < p1) & (tpz >= z0) & (tpz < z1)
        s_rows = float(contrib[mrow].sum())
        s_cells = float(sum(fR[k] for k in QCELLS[qn]))
        boxes = sum(float(v) for v in cr[qn]["unreported_boxes_P5"].values())
        ip = (PUB_PT[:-1] >= p0) & (PUB_PT[1:] <= p1)
        iz = (PUB_PZ[:-1] >= z0) & (PUB_PZ[1:] <= z1)
        s_pub = float((X * area)[np.ix_(ip, iz)].sum())
        rec = q4[qn]
        s16_rec, spub_rec, pct_rec = rec["sixteen"]["S16"], rec["published"]["S"], rec["d_pct"]
        s16 = s_cells + boxes
        pct = 100 * (s16 - s_pub) / s_pub
        pct_rows = 100 * (s_rows + boxes - s_pub) / s_pub
        ok = (abs(s16 / s16_rec - 1) <= TOL_C2_S and abs(s_pub / spub_rec - 1) <= 1e-12
              and abs(pct - pct_rec) <= TOL_C2_PCT and abs(pct_rows - pct_rec) <= TOL_C2_PCT)
        msg = (f"C2 {'PASS' if ok else 'FAIL'} {qn}: S16 {s16:.6e} (record {s16_rec:.6e}); rows-in-quadrant "
               f"{s_rows:.6e}; Spub {s_pub:.6e} (record {spub_rec:.6e}); d {pct:+.3f}% via cells, {pct_rows:+.3f}% "
               f"via rows (record {pct_rec:+.3f}%, tol {TOL_C2_PCT} pp)")
        if not ok:
            raise Stop(msg)
        lines.append(msg)

    # comparison per published bin
    cmp_rows, left = [], []
    for ip in range(14):
        for iz in range(16):
            e = f"pT [{PUB_PT[ip]:g},{PUB_PT[ip + 1]:g}) x p|| [{PUB_PZ[iz]:g},{PUB_PZ[iz + 1]:g})"
            if X[ip, iz] == 0.0 or tot[ip, iz] <= 0:
                left.append((e, "published value 0 (theta >= 20 deg corner)", float(ours[ip, iz])))
                continue
            r = ours[ip, iz] / X[ip, iz] - 1
            cmp_rows.append({"bin": e, "ip": ip + 1, "iz": iz + 1, "ours": float(ours[ip, iz]),
                             "pub": float(X[ip, iz]), "pub_total_unc": float(tot[ip, iz]), "rel": float(r),
                             "pull_pub": float((ours[ip, iz] - X[ip, iz]) / tot[ip, iz])})
    rel = np.array([d["rel"] for d in cmp_rows])
    pul = np.array([d["pull_pub"] for d in cmp_rows])
    lines.append(f"bins compared: {len(cmp_rows)} of 224; left out {len(left)}: published value is exactly 0 there "
                 f"(the theta >= 20 deg corners, outside the signal definition); our value in them: "
                 f"max {max(abs(l[2]) for l in left):.3e}")
    lines.append(f"rel = ours/published - 1: median {np.median(rel):+.4f}, median |rel| {np.median(np.abs(rel)):.4f}, "
                 f"max |rel| {np.max(np.abs(rel)):.4f}")
    lines.append(f"in published total-uncertainty units (ours - pub)/sigma_pub: median {np.median(pul):+.3f}, "
                 f"median |.| {np.median(np.abs(pul)):.3f}, max |.| {np.max(np.abs(pul)):.3f}; "
                 f"|.|>1: {int((np.abs(pul) > 1).sum())}, |.|>2: {int((np.abs(pul) > 2).sum())}")
    for d in sorted(cmp_rows, key=lambda d: -abs(d["rel"]))[:5]:
        lines.append(f"  top|rel| {d['bin']}: rel {d['rel']:+.4f}, pull_pub {d['pull_pub']:+.2f} "
                     f"(ours {d['ours']:.4e}, pub {d['pub']:.4e} +- {d['pub_total_unc']:.2e})")
    for d in sorted(cmp_rows, key=lambda d: -abs(d["pull_pub"]))[:5]:
        lines.append(f"  top|pull| {d['bin']}: pull_pub {d['pull_pub']:+.2f}, rel {d['rel']:+.4f}")
    tot_ours = float((ours * area)[X > 0].sum())
    tot_pub = float((X * area).sum())
    lines.append(f"integral over the 205 bins: ours {tot_ours:.4e}, published {tot_pub:.4e} cm^2/nucleon, "
                 f"ratio {tot_ours / tot_pub:.4f}")
    res = {"schema": "proj5d-published/1", "status": "PROVISIONAL side product; central values only",
           "pins": PINS, "input_paths": {n: str((inp / n).resolve()) for n in PINS}, "lines": lines, "bins": cmp_rows, "left_out": left}
    out.write_text(json.dumps(res, indent=1) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
    except Stop as e:
        print(str(e))
        sys.exit(3)
