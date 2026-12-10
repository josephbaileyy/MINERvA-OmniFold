"""The two -9999 sentinel populations in the EVW5D central weights (q3 undefined; W undefined): counts, weight shares,
and muon / E_avail quantiles. Usage: sentinel_populations.py INPUTS  (reads INPUTS/weights.npz; pins its sha256)."""
import hashlib, sys
from pathlib import Path
import numpy as np
PIN = "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6"
inp = Path(sys.argv[1])
h = hashlib.sha256()
with open(inp / "weights.npz", "rb") as f:
    for b in iter(lambda: f.read(1 << 24), b""):
        h.update(b)
if h.hexdigest() != PIN:
    print("C0 FAIL: weights.npz is", h.hexdigest()); sys.exit(3)
print("C0 ok: weights.npz", PIN)
w = np.load(inp / "weights.npz")
pt, pz, ea, q3, W, wu, wp, fi = (w[k] for k in ("truth_pt", "truth_pz", "truth_eavail", "truth_q3", "truth_W", "w_unfolded", "w_prior", "fine_index"))
n = len(pt); sq, sw = q3 == -9999, W == -9999
print(f"rows {n}; q3 sentinel {int(sq.sum())}; W sentinel {int(sw.sum())}; both {int((sq & sw).sum())}; E_avail sentinel {int((ea == -9999).sum())}")
print(f"fine_index<0 {int((fi < 0).sum())}; equal to (q3 or W sentinel): {bool(np.array_equal(fi < 0, sq | sw))}")
print(f"other non-finite or negative truth values: q3<0 & not sentinel {int(((q3 < 0) & ~sq).sum())}, W<0 & not sentinel {int(((W < 0) & ~sw).sum())}, "
      f"non-finite any {int((~np.isfinite(np.stack([pt, pz, ea, q3, W]))).any(axis=0).sum())}")
print(f"row share {(sq | sw).mean():.3e}")
for name, m in (("q3 undefined", sq), ("W undefined", sw)):
    th = np.degrees(np.arctan2(pt[m], pz[m]))
    print(f"[{name}] n={int(m.sum())} prior-weight share {wp[m].sum() / wp.sum():.3e} unfolded share {wu[m].sum() / wu.sum():.3e}")
    q = lambda a: np.percentile(a, [5, 50, 95]).round(4)
    print(f"   pT 5/50/95% {q(pt[m])}  p|| {q(pz[m])}  theta_mu deg {q(th)}  min p|| {pz[m].min():.3f}")
    other = W[m] if name.startswith("q3") else q3[m]
    print(f"   E_avail {q(ea[m])}  the other hadronic axis {q(other)}")
    print(f"   share E_avail==0 {(ea[m] == 0).mean():.4f}; pT<0.15 {(pt[m] < 0.15).mean():.4f}; p||>=10 {(pz[m] >= 10).mean():.4f}")
print(f"total sentinel unfolded share {wu[sq | sw].sum() / wu.sum():.3e}; prior share {wp[sq | sw].sum() / wp.sum():.3e}")
