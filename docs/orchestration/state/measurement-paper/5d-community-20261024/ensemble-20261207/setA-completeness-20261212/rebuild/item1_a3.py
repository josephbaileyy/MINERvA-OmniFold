"""Item (1), App. A's "1.43": A3-r16 R4 rebuilt with KI-113-fixed data-bootstrap replicas (ibu-chi, 2026-12-12).

R4 (a3r16_analyze.py:19, :206-232): d_jc = |M16 f_jit,j - M16 f_up|_c / sigma_data,c, sigma_data = SD (ddof 1) over
the 100 boots of M16 f_boot; per cell the max over j = 1, 2; summary median / max / argmax over R00-R15.
Pre-set tolerances: median 0.3, max 1.0 (ens1-bar-median / ens1-bar-max).

Controls, all before any fixed number is reported:
  C-PIN    every one of the 103 files equals its sha256 and size in a3_rounding_shifts.json "inputs";
  C-REPRO  the UNFIXED boots reproduce A3-r16's committed record.json per-cell R4 (rtol 1e-12) and its summary;
  C-INPUT  every boot was made on the given input (meta input_npz_sha256) as a whole-input data bootstrap.
The jitter products (no bootstrap) are untouched by the fix, so Delta is unchanged.

usage: item1_a3.py <repo> <a3_dir> <input_npz> <input_sha256> <out_json>
  <a3_dir> holds data_R_upcast.npz, data_R_jitteredge{1,2}.npz and boot/boot_b{1..100}.npz (any subdirs; found by name)
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild_lib as L  # noqa: E402

repo, a3dir, inp_path, inp_sha, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
sys.path.insert(0, str(repo / "nd-unfolding"))
import s1_assemble  # noqa: E402

A3_JSON = repo / "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json"
RECORD = repo / "docs/orchestration/state/s5e/cand/a3-r16-rounding-20261128/receipts/run2/record.json"
H2 = repo / "nd-unfolding/pv-ladder/readouts/h2_definition.json"
CELLS = [f"R{c:02d}" for c in range(16)]

pins = json.loads(A3_JSON.read_text())["inputs"]
found = {p.name: p for p in a3dir.rglob("*.npz")}
files = {}
for pth, v in pins.items():
    name = Path(pth).name
    if name not in found:
        raise L.Refused(f"C-PIN: {name} not fetched")
    q = found[name]
    if q.stat().st_size != v["bytes"] or L.sha256(q) != v["sha256"]:
        raise L.Refused(f"C-PIN: {name} differs from its pin")
    files[name] = q
rec = {"controls": {"C-PIN": {"files": len(files)}}}

M16 = s1_assemble.functional_matrix(s1_assemble.fine_map(H2))
f_up = M16 @ s1_assemble.xs(files["data_R_upcast.npz"])
f_jit = [M16 @ s1_assemble.xs(files[f"data_R_jitteredge{j}.npz"]) for j in (1, 2)]
delta = np.array([fj - f_up for fj in f_jit])
boots = [files[f"boot_b{b}.npz"] for b in range(1, 101)]


def r4(sig):
    dc = (np.abs(delta) / sig).max(axis=0)
    i = int(np.argmax(dc))
    return dc, {"median": float(np.median(dc)), "max": float(dc.max()), "argmax": CELLS[i]}


f0 = np.array([M16 @ s1_assemble.xs(p) for p in boots])
sig0 = f0.std(axis=0, ddof=1)
dc0, s0 = r4(sig0)
R = json.loads(RECORD.read_text())["readings"]
want = np.asarray(R["per_cell_max_over_j"]["over_sigma_data"], float)
if not np.allclose(dc0, want, rtol=1e-12, atol=0):
    raise L.Refused(f"C-REPRO: unfixed R4 differs from record.json by {float(np.max(np.abs(dc0 / want - 1)))!r} rel")
rec["controls"]["C-REPRO"] = {"record_summary": R["R4_over_sigma_data"], "mine": s0,
                              "max_rel_diff": float(np.max(np.abs(dc0 / want - 1)))}

inp = L.Input(inp_path, inp_sha)
fixed, info = [], []
for p in boots:
    y, i = L.fixed_product(p, inp)
    fixed.append(M16 @ y)
    info.append(i)
rec["controls"]["C-INPUT"] = {"boots": len(info), "input_sha256": inp.sha,
                              "cells_cb_zero_range": [min(i["cells_cb_zero"] for i in info),
                                                      max(i["cells_cb_zero"] for i in info)]}
f1 = np.array(fixed)
sig1 = f1.std(axis=0, ddof=1)
dc1, s1 = r4(sig1)
rec["readings"] = {
    "cells": CELLS,
    "sigma_data_produced": sig0.tolist(), "sigma_data_fixed": sig1.tolist(),
    "sigma_ratio_fixed_over_produced": (sig1 / sig0).tolist(),
    "sigma_ratio_summary": {"min": float((sig1 / sig0).min()), "median": float(np.median(sig1 / sig0)),
                            "max": float((sig1 / sig0).max())},
    "R4_produced": {"per_cell": dc0.tolist(), **s0},
    "R4_fixed": {"per_cell": dc1.tolist(), **s1},
    "tolerances": {"median": 0.3, "max": 1.0},
    "verdict_fixed": {"median_fails": s1["median"] > 0.3, "max_fails": s1["max"] > 1.0,
                      "fails_both": s1["median"] > 0.3 and s1["max"] > 1.0},
}
json.dump(rec, open(out, "w"), indent=1)
print(json.dumps({"controls": rec["controls"], "sigma_ratio": rec["readings"]["sigma_ratio_summary"],
                  "R4_produced": s0, "R4_fixed": s1, "verdict_fixed": rec["readings"]["verdict_fixed"]}, indent=1))
