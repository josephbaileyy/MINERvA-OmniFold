"""POST HOC, descriptive only (not part of the bound check (d'); written after its record was read, 2026-11-30).

Two looks to inform the director's design decision after (d') PERSISTS:
  1. Is the (d') difference d = mean(E) - mean(R) X_T explained by LL5D's own "predicted offset of the un-centred
     draws" (LL5D-DECLARATION.md:493; readout field predicted_offset_uncentred_draws)? chi2 of d, d - o, d + o and o
     under the (d') covariance, and their cosine in that metric.
  2. Is F1's truth (M16 . xtrue_flat of the F1 closure product) the same distribution as LL5D's X_T? Per-cell ratio.
Inputs are the committed files the bound check pinned. Usage: python3 -I -B posthoc_dcheck.py <repo>
"""
import json
import sys
from pathlib import Path

import numpy as np

W = Path(sys.argv[1])
FD = W / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
SEL = W / "docs/orchestration/state/ben-b-20261124/selection-20261124/record/selection"
sys.path.insert(0, str(W / "nd-unfolding"))
import s1_assemble as sa  # noqa: E402

M16 = sa.functional_matrix(sa.fine_map(W / "nd-unfolding/pv-ladder/readouts/h2_definition.json"))
tab = np.load(SEL / "fd_f1_experiments.npz", allow_pickle=False)
print("== 1. (d') difference against LL5D's predicted offset of the un-centred draws (X = LL5D's X_T)")
for t in ("g18", "ar23"):
    R = tab["r_F1_genie_v3_" + t]
    ev = json.loads((FD / f"receipts-ll5d/readout/node/readout-{t}.json").read_text())["evaluations"]
    for rd in ("minus2", "all"):
        cap = np.load(FD / f"regrade-crep-20261121/run16/capture/capture_{t}_{rd}.npz", allow_pickle=False)
        E, X = cap["E"], cap["X_T"]
        V = np.cov(E, rowvar=False, ddof=1) / 300 + np.cov(R, rowvar=False, ddof=1) / 20 * np.outer(X, X)
        d = E.mean(0) - R.mean(0) * X
        o = np.asarray(ev[f"{t}/{rd}"]["readouts"]["predicted_offset_uncentred_draws"], float)
        q = lambda v: float(v @ np.linalg.solve(V, v))  # noqa: E731
        cos = float(d @ np.linalg.solve(V, o) / np.sqrt(q(d) * q(o)))
        print(f"{t}/{rd}: chi2(d) {q(d):.1f}  chi2(d-o) {q(d - o):.1f}  chi2(d+o) {q(d + o):.1f}  chi2(o) {q(o):.1f}"
              f"  cos_V(d, o) {cos:+.3f}")
print("== 2. F1's truth integrals over LL5D's X_T, per cell R00-R15")
for t in ("g18", "ar23"):
    X1 = M16 @ np.load(SEL / f"f1_closure_genie_v3_{t}.npz", allow_pickle=False)["xtrue_flat"]
    XT = np.load(FD / f"regrade-crep-20261121/run16/capture/capture_{t}_minus2.npz", allow_pickle=False)["X_T"]
    r = X1 / XT
    print(f"{t}: " + " ".join(f"{v:.3f}" for v in r)
          + f" | mean {r.mean():.4f} sd {r.std(ddof=1):.4f} ratio of sums {X1.sum() / XT.sum():.4f}")
