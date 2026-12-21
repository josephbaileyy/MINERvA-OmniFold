"""Item (4) under DIR-RULING-KI113-ITEM4-RULE-1221: the ruled metrics of the fixed V_EW against the shipped one
(note-exec, 2026-12-21).

item4_cz.py computes dV = M (C_stat_fixed - C_stat_produced) M^T from the 100 bootstrap_nd replicas and writes per-cell
sigma changes. The ruling also asks for the Frobenius ratio and a PSD test, which item4_cz.py does not write. This
driver recomputes dV the same way, on the same inputs, cross-checks its per-cell sigma_EW_fixed against item4_cz.py's
out JSON (rtol 1e-12), and writes:
  max_rel_dsigma    max over cells of |sigma_fixed - sigma_shipped| / sigma_shipped
  frobenius_ratio   ||V_fixed - V_shipped||_F / ||V_shipped||_F  (= ||dV||_F / ||V||_F)
  min_eig, trace    of V_fixed; psd = min_eig >= -1e-12 * trace
It does not compare with the reproduction floor: the floor route is the director's (SKELETON.md section 5.3), and that
comparison is added once the route is set. It decides no verdict.

usage: item4_rule.py <repo> <boot_dir> <input_npz> <input_sha256> <item4_json> <out_json>
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild_lib as L  # noqa: E402

repo, bdir, inp_path, inp_sha, j4, out = (Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4],
                                          Path(sys.argv[5]), sys.argv[6])
sys.path.insert(0, str(repo / "nd-unfolding"))
import project_cov_nd as P  # noqa: E402

REL = repo / "docs/analysis-note/release-package-20260922/covariance_eavailW.npz"
AXES = ("pt", "pz", "eavail", "q3", "W")
PSD_REL = 1e-12

o4 = json.loads(j4.read_text())
found = {p.name: p for p in bdir.rglob("res_boot_*.npz")}
want = [f"res_boot_{k}.npz" for k in range(1, 101)]
if [n for n in want if n not in found]:
    raise L.Refused("replicas missing")
for n in want:
    if L.sha256(found[n]) != o4["replica_sha256"][n]:
        raise L.Refused(f"{n} is not the file item4_cz.py read")
inp = L.Input(inp_path, inp_sha)
X0, X1 = [], []
for n in want:
    with np.load(found[n], allow_pickle=True) as z:
        y, b = np.asarray(z["xsec_flat"], float), int(z["seed"])
    X0.append(y)
    X1.append(y * inp.ratio(b))
X0, X1 = np.array(X0), np.array(X1)

rel = np.load(REL, allow_pickle=False)
V = np.asarray(rel["C_eavailW"], float)
row_index = np.asarray(rel["row_index"], np.int64)
dst_shape = (len(P.AXIS_EDGES["eavail"]) - 1, len(P.AXIS_EDGES["W"]) - 1)
dst_index_of = -np.ones(int(np.prod(dst_shape)), np.int64)
dst_index_of[row_index] = np.arange(row_index.size)
M, dropped = P.build_projection(list(AXES), ["eavail", "W"], np.arange(inp.ncell), inp.shape, dst_shape, dst_index_of)
if dropped:
    raise L.Refused(f"projection dropped {dropped} source cells")
dV = np.cov(X1 @ M.T, rowvar=False, ddof=1) - np.cov(X0 @ M.T, rowvar=False, ddof=1)
Vf = V + dV
sig, sigf = np.sqrt(np.diag(V)), np.sqrt(np.diag(Vf))
if not np.allclose(sigf, np.asarray(o4["readings"]["sigma_EW_fixed"], float), rtol=1e-12, atol=0):
    raise L.Refused("sigma_EW_fixed differs from item4_cz.py's: not the same computation")
rd = np.abs(sigf / sig - 1)
eig = np.linalg.eigvalsh(Vf)
tr = float(np.trace(Vf))
rec = {
    "rule": "DIR-RULING-KI113-ITEM4-RULE-1221",
    "cross_check": "sigma_EW_fixed = item4_cz.py's, rtol 1e-12",
    "max_rel_dsigma": float(rd.max()), "argmax_row": int(np.argmax(rd)),
    "frobenius_ratio": float(np.linalg.norm(dV) / np.linalg.norm(V)),
    "min_eig": float(eig[0]), "trace": tr, "psd_threshold": -PSD_REL * tr, "psd": bool(eig[0] >= -PSD_REL * tr),
    "shipped_min_eig": float(np.linalg.eigvalsh(V)[0]),
    "floor": "not compared: route per SKELETON.md section 5.3",
}
json.dump(rec, open(out, "w"), indent=1)
print(json.dumps(rec, indent=1))
