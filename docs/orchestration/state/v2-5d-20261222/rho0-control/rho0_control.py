#!/usr/bin/env python3
"""Control K3 of RHO-SCAN-139-1223: the full distance d^T (Q + V)^-1 d between version 2's projection and Ref. [7] at rho = 0, over the 205 bins.

    python3 -I -B nd-unfolding/v2_run_zen.py rho0_control.py --test
    python3 -I -B nd-unfolding/v2_run_zen.py rho0_control.py PROJECTION.npz RELEASE.root NEW_rho0.json

Written by limitation-resolver from DECLARATION.md (sections 3 and 4) alone, without the scan's code or value; it uses no function of the scan or of
v2_projection*.py. Densities: f and Q are integrals per bin, so f is divided by the release's bin areas and Q by them on both sides. Eigenvalues of
Q + V at or below 1e-15 of the largest are left out. --test uses made-up numbers only. A control, not a result: no p-value, no significance.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

CUT = 1e-15
PIN = {"projection.npz": "70266061cb7c7eb26819b1ad74d95706da730f9aae2cd7903302869a6161c481",
       "release.root": "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3"}


def distance(f, Q, m, V, area):
    """f, Q: integrals per bin; m, V: densities. Returns the total, the rank kept, and two numbers that say how safe it is."""
    n = f.size
    if not (Q.shape == V.shape == (n, n) and m.shape == area.shape == (n,) and (area > 0).all()):
        raise SystemExit("STOP: shapes")
    if not all(np.isfinite(x).all() for x in (f, Q, m, V, area)):
        raise SystemExit("STOP: not finite")
    S = Q / np.outer(area, area) + V
    if abs(S - S.T).max() > 1e-12 * abs(S).max():
        raise SystemExit("STOP: not symmetric")
    d = f / area - m
    w, U = np.linalg.eigh((S + S.T) / 2)
    keep = w > CUT * w[-1]
    p = U.T @ d
    total = float((p[keep] ** 2 / w[keep]).sum())
    s = np.sqrt(np.diag(S))                                     # second way, no cutoff: scaled to unit diagonal, solved by Cholesky
    second = None                                               # not defined when a mode is missing
    if keep.all():
        y = np.linalg.solve(np.linalg.cholesky(S / np.outer(s, s)), d / s)
        second = float(y @ y)
    return total, int(keep.sum()), float(w[0] / w[-1]), second


def test():
    r = np.random.default_rng(1)
    n = 205
    area = r.uniform(.01, 3, n)
    m = 10 ** r.uniform(-41, -38, n)
    B, D = r.normal(size=(2, n, 400)) * m[:, None] * .05
    V, Qd = B @ B.T / 400, D @ D.T / 400
    f = (m + r.multivariate_normal(np.zeros(n), np.eye(n)) * m * .07) * area
    Q = Qd * np.outer(area, area)
    total, rank, low, second = distance(f, Q, m, V, area)
    x = (f / area - m) / m                                      # the truth by a third way: relative units, well conditioned
    true = x @ np.linalg.inv((Qd + V) / np.outer(m, m)) @ x
    assert rank == n and abs(total / true - 1) < 1e-6 and abs(second / true - 1) < 1e-9, (rank, total / true, second / true)
    # a mode with zero variance is left out and counted, and the rest is unchanged
    q = np.diag(np.arange(1., 6)); q[0, 0] = 0
    t, k, _, none = distance(np.arange(5.), q, np.zeros(5), np.zeros((5, 5)), np.ones(5))
    assert k == 4 and none is None and abs(t - (1 / 2 + 4 / 3 + 9 / 4 + 16 / 5)) < 1e-12
    # the scale matters: forgetting the areas in Q, or in f, must give another number
    assert abs(distance(f, Qd, m, V, area)[0] / true - 1) > 1e-3 and abs(distance(f * area, Q, m, V, area)[0] / true - 1) > 1e-3
    for bad in ((f[:-1], Q, m, V, area), (f * np.nan, Q, m, V, area), (f, Q + np.triu(Q, 1), m, V, area)):
        try:
            distance(*bad)
        except SystemExit:
            continue
        raise AssertionError("not refused")
    print(f"tests OK: made-up numbers, eigenvalues {total / true - 1:.1e}, Cholesky {second / true - 1:.1e} from the truth")


def main(argv):
    if argv == ["--test"]:
        return test()
    import uproot
    proj, release, out = map(Path, argv)
    if out.exists():
        raise SystemExit("STOP: the output exists")
    sha = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (proj, release)}
    if sha[proj.name] != PIN["projection.npz"] or sha[release.name] != PIN["release.root"]:
        raise SystemExit("STOP: an input is not at its sha256")
    h = uproot.open(release)
    x = h["pt_pl_cross_section"]
    pz, pt = x.axis(0).edges(), x.axis(1).edges()               # cell = 16 x pT row + p-parallel column
    area = np.outer(np.diff(pt), np.diff(pz)).ravel()
    V = np.array(h["TotalCovariance"].member("fElements")).reshape(area.size, area.size)
    c = np.flatnonzero(np.diag(V) > 0)
    with np.load(proj, allow_pickle=False) as z:
        cells, f, Q = z["M205/cells"], z["M205/f"], z["M205/V"]
    if c.size != 205 or not np.array_equal(cells, c):
        raise SystemExit("STOP: the 205 bins differ")
    total, rank, low, second = distance(f, Q, x.values().T.ravel()[c], V[np.ix_(c, c)], area[c])
    out.write_text(json.dumps({
        "schema": "rho0-control/1", "label": "PRELIMINARY control of RHO-SCAN-139-1223 (K3); no p-value, no significance", "full_distance": total, "rank": rank, "bins": 205,
        "scale": "densities: f / area, Q / (area area^T), the release's own bin areas", "cutoff": CUT, "smallest_over_largest_eigenvalue": low,
        "second_way_cholesky_no_cutoff": second, "inputs_sha256": sha, "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "numpy": np.__version__}, indent=1) + "\n")
    print(f"written {out.name}")


if __name__ == "__main__":
    main(sys.argv[1:])
