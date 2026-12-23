"""B1's size when the Flux block is summed from files that differ from the fine ones by rounding: version 1's own 100 flux universes."""
import sys
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[4]
ND = R / "nd-unfolding"
sys.path.insert(0, str(ND))
import s1_assemble as sa  # noqa: E402
import v2_profile as M  # noqa: E402

V1 = R / M.V1
con = R / next(v for k, v in M.MOVED.items() if k.endswith("IMD.txt"))
w = sa.flux_weights(con)
U = sa.functional_matrix(sa.fine_map(ND / "pv-ladder/readouts/h2_definition.json"))
X = np.array([np.load(V1 / f"s1/readout/s1_assembly/S1_Flux_{i}.npz", allow_pickle=False)["xsec_flat"] for i in range(100)])
x = X @ U.T
C = sa.mat_cov(x, w)
m = np.abs(C).max()
r = np.sqrt(np.diag(C)) / x.mean(0)
print("relative flux sigma per cell: min %.4f median %.4f max %.4f" % (r.min(), np.median(r), r.max()))
p = w / w.sum()
z = x - p @ x
amp = np.abs(np.einsum("u,ui,uj->uij", p, x, np.abs(z)).sum(0)); amp = (amp + amp.T).max() / m
print("worst case, every fine cell of a universe off by e with the worst sign: B1 = %.1f e" % amp)
rng = np.random.default_rng(1)
for e in (6.7e-16, 3.62e-14, 1e-12):
    b = [np.abs(sa.mat_cov((X * (1 + e * rng.uniform(-1, 1, X.shape))) @ U.T, w) - C).max() / m for _ in range(20)]
    c = [np.abs(sa.mat_cov(x * (1 + e * rng.choice([-1, 1], x.shape)), w) - C).max() / m for _ in range(200)]
    print("e %.2e: bound %.1e; every fine cell random, largest of 20: %.1e; every one of the 16 cells off by e as a whole, random sign, largest of 200: %.1e" % (e, amp * e, max(b), max(c)))
