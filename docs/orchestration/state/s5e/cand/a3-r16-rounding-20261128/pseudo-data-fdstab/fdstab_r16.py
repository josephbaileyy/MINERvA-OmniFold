#!/usr/bin/env python3
"""Records-only: FD-STAB's per-R-cell rounding SD (control (e), GiBUU-like pseudo-data) over the reported C_rep diagonal.
Run from a checkout of origin/main b9d49379: python3 -I fdstab_r16.py <repo>"""
import json, sys, hashlib
from pathlib import Path
import numpy as np
R = Path(sys.argv[1])
P = R / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf/data-product/fd_data_product_vf.json"
S = R / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r/readout/readout-2/fd_stab.json"
d, s = json.loads(P.read_text()), json.loads(S.read_text())
K = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"   # = C_rep (the record's labels.covariance)
f, C = np.array(d["f"]), np.array(d["matrices"][K])
rel = np.sqrt(np.diag(C)) / f
assert np.allclose(rel, d["relative_sigma"][K], rtol=1e-12, atol=0)
sd = np.array(s["cell_sd"]["control"])             # relative: SD of X/X_base over base + 51 jitters (ddof 1)
r = sd / rel
cells = [c["cell"] for c in d["cells"]]
out = {"inputs_sha256": {"data_product": hashlib.sha256(P.read_bytes()).hexdigest(),
                         "fd_stab": hashlib.sha256(S.read_bytes()).hexdigest()},
       "cells": cells, "rounding_sd_rel": sd.tolist(), "total_sigma_rel": rel.tolist(), "ratio": r.tolist(),
       "summary": {"ratio_median": float(np.median(r)), "ratio_max": float(r.max()), "ratio_argmax": cells[int(r.argmax())],
                   "sd_rel_pct_median": float(100 * np.median(sd)), "sd_rel_pct_max": float(100 * sd.max()),
                   "sd_argmax": cells[int(sd.argmax())]}}
json.dump(out, sys.stdout, indent=1)
