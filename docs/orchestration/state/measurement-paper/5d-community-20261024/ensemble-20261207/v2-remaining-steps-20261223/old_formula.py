"""The old formula of the shares on the rehearsal's events, in units of the checker's limit. Made-up numbers."""
import json, sys
from pathlib import Path
import numpy as np
D = Path(sys.argv[1]); sys.path.insert(0, str(D / "repo/nd-unfolding"))
import v2_projection as pj, v2_projection_check_read as cr
P = D / "repo/docs/orchestration/state/v2-5d-20261222/projection"; d = json.loads((P / "inputs.json.txt").read_text())
t = pj.read_table(P / d["central"]["table"]); w = np.load(P / d["central"]["weights"])["w"]
k = np.load(P / "check/check.npz"); new = json.loads((P / "projection/projection.json").read_text())
side = json.loads(str(np.load(sorted((D / "given/world/v2").rglob("data_b-_j-*.union.npz"))[0])["meta"]))
cell = pj.muon_cell(t["truth_pt"], t["truth_pz"]); phi = pj.va and __import__("test_v2_s1_assemble") if False else None
on = t["fine_index"] >= 0; pt = pj.bin_of(t["truth_pt"], pj.uc.FINE_EDGES[0])
sys.path.insert(0, str(D / "repo/nd-unfolding/tests")); import test_v2_s1_assemble as ta
f = 1 / np.asarray(ta.FLUX_CV, float)[pt]
al, og = pj.event_sums(cell, w, f), pj.event_sums(cell, w, f, on); cells = {b: k[f"{b}/cells"] for b in pj.MUON}
A, G = pj.muon_views(al, cells), pj.muon_views(og, cells)
def r(x, y): return float(np.max(np.abs(x - y) / np.maximum(1e-12 * np.maximum(abs(x), abs(y)), 1e-14 * abs(x).max())))
for b in pj.MUON:
    y = k[f"{b}/added_share"]; print(f"{b}/added_share: old formula {r(y, 1 - G[b] / A[b]):.2f}, new {r(y, np.array(new['views'][b]['added_share'])):.2f} of the limit")
y = np.atleast_1d(k["left_out_share"]); print(f"left_out_share: old formula {r(y, np.atleast_1d(1 - og.sum() / al.sum())):.2f}, new {r(y, np.atleast_1d(new['left_out_share_other_binnings'])):.2f}")
a = cr.over_limit({q: k[q] for q in k.files}, cr.theirs(P / "projection", json.loads((P / "projection/controls.json").read_text())["inputs_file_sha256"]))
print("largest of all", len(a), "arrays:", [(q, round(v, 3)) for q, v in sorted(a.items(), key=lambda z: -z[1])[:5]])
