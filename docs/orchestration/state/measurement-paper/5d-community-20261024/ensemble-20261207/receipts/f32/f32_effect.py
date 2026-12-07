#!/usr/bin/env python3
"""Measure the effect of storing w_unfolded in float32 instead of float64 on the 16 cells (f_R) and on xsec_flat.

Usage: python3 -I f32_effect.py <inputs dir>   (the proj5d inputs: weights.npz, constants.npz, constants.json)
Reads the same files proj5d_published.py reads, by the same per-row formula. Prints dtypes, bytes per column, and the
max relative change of f_R (16 cells) and of xsec_flat (non-zero fine cells) under a float32 round trip of w_unfolded.
"""
import hashlib, json, sys, zipfile
from pathlib import Path
import numpy as np

PINS = {"weights.npz": "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6",
        "constants.npz": "d2aac0664f8677b29414a0be9cfdf570af54f3df80a851297ccef21ebdf98e01",
        "constants.json": "8f009d828163161418e94997428c80a8c723fa3a015fcb63165861aa3312c3aa"}

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()

inp = Path(sys.argv[1])
for n, pre in PINS.items():
    s = sha(inp / n)
    if s != pre:
        print(f"C0 FAIL {n} {s}"); sys.exit(3)
print("C0 PASS: weights.npz, constants.npz and constants.json equal their full sha256 pins")
with zipfile.ZipFile(inp / "weights.npz") as z:
    for i in z.infolist():
        print(f"  member {i.filename}: stored {i.compress_size} B, raw {i.file_size} B")
cj = json.loads((inp / "constants.json").read_text())
c = np.load(inp / "constants.npz"); w = np.load(inp / "weights.npz")
for k in w.files:
    print(f"  weights.npz[{k}] dtype {w[k].dtype} shape {w[k].shape}")
comp = c["completeness"].ravel(); good = c["good"].ravel(); vol = c["volume"].astype(float)
f2c = c["fine_to_cell"]; xs = c["xsec_flat"]; shape = c["completeness"].shape
flux = np.asarray(cj["flux_per_m2_per_POT_by_pt_bin"], float)
N, POT, CM2 = float(cj["n_nucleons"]), float(cj["data_pot"]), float(cj["cm2_per_m2"])
ptb = np.unravel_index(np.arange(comp.size), shape)[0]
fi = w["fine_index"].astype(np.int64)
inside = fi >= 0
rg = np.zeros(fi.size, bool); rg[inside] = good[fi[inside]]
fg = fi[rg]
def cells(wu):
    contrib = CM2 * wu[rg] / (comp[fg] * flux[ptb[fg]] * N * POT)
    per_f = np.bincount(fg, weights=contrib, minlength=comp.size)
    d5 = np.zeros(comp.size); d5[good] = per_f[good] / vol[good]
    return d5, np.array([per_f[(f2c == k) & good].sum() for k in range(16)])
w64 = w["w_unfolded"].astype(np.float64)
w32 = w["w_unfolded"].astype(np.float32).astype(np.float64)
d64, f64 = cells(w64); d32, f32 = cells(w32)
nz = d64 != 0
print(f"w_unfolded float32 round trip: max |rel| per row {np.max(np.abs(w32[w64 != 0] / w64[w64 != 0] - 1)):.3e}")
r16 = f32 / f64 - 1
print(f"f_R (16 cells): max |rel| {np.max(np.abs(r16)):.3e}; per cell " + " ".join(f"{x:+.2e}" for x in r16))
print(f"xsec_flat ({int(nz.sum())} non-zero fine cells): max |rel| {np.max(np.abs(d32[nz] / d64[nz] - 1)):.3e}")
fR_rec = np.asarray(cj["f_cm2_per_nucleon"], float)
print(f"float64 f_R vs recorded f_cm2_per_nucleon: max |rel| {np.max(np.abs(f64 / fR_rec - 1)):.3e}")
