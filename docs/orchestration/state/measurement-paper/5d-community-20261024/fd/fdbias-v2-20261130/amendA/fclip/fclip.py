#!/usr/bin/env python3
"""F-CLIP: Amendment A rev 2 §7's pre-spend forecast (local, descriptive only; it changes no threshold).

From LL5D's committed G18 and AR23 captures (fd/regrade-crep-20261121/run16/capture/, each npz pinned by its sha256 in
capture-manifest.json), for each tune and reading:
- e_k = E_k / X_T, cell by cell: the k-th toy's error in relative form. E is absolute (ll5d_b.toy_errors:
  e = x_hat - U T_D); X_T is the capture's reporting truth.
- b = the mean of e_k over the toys used; S = their sample covariance (ddof 1); N = S / n.
- ratio(n) = tr(N) / (b . b), the proxy (§7) for how much of b b^T - N is negative off b. A ratio near or above 1
  says the clip is likely to bind at that n.
Reported for n = 300 (all toys) and n = 100 (two readings of n = 100: S/100 from all 300 toys, and b and S from the first
100 toys in seed order). Also, descriptively: the cells where b_c^2 < N_cc (the diagonal of b b^T - N is negative).
Prints one JSON object. Run: python3 -I -B fclip.py --repo <worktree>
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

CAP = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/regrade-crep-20261121/run16/capture"
TUNES, READINGS = ("g18", "ar23"), ("minus2", "all")


def stats(e: np.ndarray, n: int) -> dict:
    b = e.mean(axis=0)
    S = np.cov(e, rowvar=False, ddof=1)
    N = S / n
    bb = float(b @ b)
    neg = [int(c) for c in np.flatnonzero(b * b < np.diag(N))]
    return {"toys_used": int(e.shape[0]), "n": n, "b_dot_b": bb, "tr_N": float(np.trace(N)),
            "ratio_trN_over_bb": float(np.trace(N) / bb) if bb > 0 else None,
            "cells_b2_below_Ncc": neg, "count_b2_below_Ncc": len(neg)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    a = ap.parse_args(argv)
    cap = a.repo.resolve() / CAP
    man = json.loads((cap / "capture-manifest.json").read_text())
    out = {"schema": "fdbias-fclip/1", "capture_dir": CAP, "relative_form": "E / X_T per cell", "cases": {}}
    for t in TUNES:
        for rd in READINGS:
            name = "capture_%s_%s.npz" % (t, rd)
            raw = (cap / name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != man["outputs"][name]:
                raise SystemExit("%s is not the manifest's %s" % (name, man["outputs"][name]))
            z = np.load(cap / name, allow_pickle=False)
            E, X_T = np.asarray(z["E"], float), np.asarray(z["X_T"], float)
            if E.shape != (300, 16) or X_T.shape != (16,) or not np.all(X_T > 0) or not np.all(np.isfinite(E)):
                raise SystemExit("%s: E %s, X_T %s, or not finite and positive" % (name, E.shape, X_T.shape))
            e = E / X_T
            out["cases"]["%s/%s" % (t, rd)] = {"sha256": man["outputs"][name],
                                               "n300_all": stats(e, 300), "n100_all": stats(e, 100),
                                               "n100_first100": stats(e[:100], 100)}
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
