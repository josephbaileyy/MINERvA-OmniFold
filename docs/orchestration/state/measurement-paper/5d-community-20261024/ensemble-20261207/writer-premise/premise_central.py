#!/usr/bin/env python3
"""Real-input premise test of ensemble_common on the EVW5D central weights (laptop, read-only inputs).

Usage: python3 -I premise_central.py <nd-unfolding dir> <proj5d inputs dir> <proj5d-out.json>
Checks: C-UNION (a) on the central result; C-UNION (b): the published-grid projection of the union histogram equals
proj5d_published.py's per-row projection ("ours", 205 bins) to 1e-12; C-F of a float32 and a float64 column; make_column
and check_row on the real entry column. Prints one PASS/FAIL line per check and exits 0 only if all pass.
"""
import json, sys, hashlib
from pathlib import Path
import numpy as np

nd, inp, out1 = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(nd)); sys.path.insert(0, str(nd / "ensemble"))
import ensemble_common as ec
import s5e_trace

PINS = {"weights.npz": "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6",
        "constants.npz": "d2aac0664f8677b29414a0be9cfdf570af54f3df80a851297ccef21ebdf98e01",
        "constants.json": "8f009d828163161418e94997428c80a8c723fa3a015fcb63165861aa3312c3aa"}
for n, pin in PINS.items():
    if ec.sha256_file(inp / n) != pin:
        print(f"C0 FAIL {n}"); sys.exit(3)
if ec.sha256_file(out1) != "f56248ca188c8486a977af7b3111dc745148f520cc709b50ec0abd975a99d31b":
    print("C0 FAIL proj5d-out.json"); sys.exit(3)
print("C0 PASS: inputs and proj5d-out.json equal their pins")
c = np.load(inp / "constants.npz"); w = np.load(inp / "weights.npz"); cj = json.loads((inp / "constants.json").read_text())
fe = [c[f"edges_{i}"] for i in range(5)]
coords = np.column_stack([w[k] for k in ("truth_pt", "truth_pz", "truth_eavail", "truth_q3", "truth_W")])
fi = w["fine_index"].astype(np.int64); wu = w["w_unfolded"].astype(np.float64)
xs = c["xsec_flat"]; good = c["good"].ravel(); fm = c["fine_to_cell"]; vol = c["volume"].astype(float)
ok = True
# the fine index from s5e_trace equals the stored one (the convention the union grid also uses)
same_fi = np.array_equal(np.asarray(s5e_trace.flat_index(coords, fe), np.int64), fi)
print(("PASS" if same_fi else "FAIL") + ": s5e_trace.flat_index on the stored truth coordinates equals the stored fine_index"); ok &= same_fi
H, ue = ec.union_histogram(coords, wu, fi, xs, fe, s5e_trace.flat_index, good)
ca = ec.check_union(H, ue, xs, fe)
print(("PASS" if ca["pass"] else "FAIL") + f": C-UNION (a) max rel {ca['max_rel']:.3e} over {ca['n_nonzero_fine_cells']} cells; "
      f"sliver pairs {ca['sliver_pairs_max_rel']}; zero cells exact {ca['zero_cells_exact']}"); ok &= ca["pass"]
P = ec.project_pt_pz(H, ue, ec.PUB_PT)
o1 = json.loads(out1.read_text())
rel = [abs(P[b['ip'] - 1, b['iz'] - 1] / b['ours'] - 1) for b in o1["bins"]]
cb = max(rel) <= ec.UNION_RTOL and len(rel) == 205
print(("PASS" if cb else "FAIL") + f": C-UNION (b) published-grid projection vs proj5d per-row 'ours', 205 bins, max rel {max(rel):.3e}"); ok &= cb
# C-F of stored columns, by the committed per-row formula
comp = c["completeness"].ravel(); flux = np.asarray(cj["flux_per_m2_per_POT_by_pt_bin"], float)
N, POT, CM2 = float(cj["n_nucleons"]), float(cj["data_pot"]), float(cj["cm2_per_m2"])
ptb = np.unravel_index(np.arange(comp.size), c["completeness"].shape)[0]
inside = fi >= 0; rg = np.zeros(fi.size, bool); rg[inside] = good[fi[inside]]; fg = fi[rg]
den = comp[fg] * flux[ptb[fg]] * N * POT
def rehist(col):
    per = np.bincount(fg, weights=CM2 * col[rg] / den, minlength=comp.size)
    x = np.zeros(comp.size); x[good] = per[good] / vol[good]; return x
def cells(x):
    return np.array([(x * vol)[(fm == k) & good].sum() for k in range(16)])
entry = w["entry"]
for dt in ("float64", "float32"):
    col = ec.make_column(entry, entry, wu, dt)
    meta = ec.column_meta(entry, entry, dt)
    ec.check_row(meta, entry)
    r = ec.check_f(col, dt, rehist, xs, cells)
    print(("PASS" if r["pass"] else "FAIL") + f": C-F {dt}: fine max rel {r['fine_max_rel']:.3e} (tol {r['rtol_fine']:g}), "
          f"16 cells {r['cells16_max_rel']:.3e} (tol {r['rtol_16']:g}); C-ROW PASS"); ok &= r["pass"]
try:
    ec.check_row({**meta, "entry_sha256": "0" * 64}, entry); print("FAIL: C-ROW accepted a wrong digest"); ok = False
except ec.Refused:
    print("PASS: C-ROW refuses a wrong entry digest")
print("PREMISE " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
