#!/usr/bin/env python3
"""Conditioning and printed-precision stability of Ascencio et al.'s published 44x44 covariance.

Input: 3d-unfolding/genie/ascencio_2110.13372_supplemental.txt (arXiv:2110.13372 source tarball, Tables II+III).
It is parsed exactly as nd-unfolding/compare_ascencio_fullcov.py:parse_supplemental parses it.

MEASURES, for the Ascencio declaration's sec. 6:
1. cond(C_Asc), the eigenvalue range and the correlation-matrix conditioning;
2. the cond of C_Asc + diag((f x)^2) for f = 0.05 and 0.10, a diagonal stand-in for our covariance (not ours);
3. how far the smallest eigenvalues move when every entry is perturbed uniformly within +-1/2 of its last
   printed digit, symmetrically, over 500 seeded draws.

CANNOT AUTHORIZE: any chi2 or reading. Our covariance does not exist yet; the stand-in is only an illustration.

usage: python3 -I asc_cov_cond.py <supplemental.txt>
"""
import hashlib
import re
import sys

import numpy as np

SEED = 1
DRAWS = 500


def parse(txt):
    t2 = txt.split("Table II")[1].split("Table III")[0]
    pat = re.compile(r"^\s*(\d+)\s+Eavail:\s*\[([\d.]+)\s*-\s*([\d.]+)\),\s*"
                     r"q3:\s*\[([\d.]+)\s*-\s*([\d.]+)\),\s*cross section:\s*([\d.eE+-]+)", re.M)
    xs = []
    for m in pat.finditer(t2):
        if int(m.group(1)) != len(xs):
            raise SystemExit(f"REFUSED: non-contiguous index {m.group(1)}")
        xs.append(float(m.group(6)))
    n = len(xs)
    t3 = txt.split("Table III")[1]
    tok = [ln.split() for ln in t3.splitlines() if re.match(r"^\s*[\d-]", ln) and len(ln.split()) == n]
    if len(tok) != n or n != 44:
        raise SystemExit(f"REFUSED: expected 44 cells and a 44x44 table, got {n} cells and {len(tok)} rows")
    return np.asarray(xs), tok


def half_last_digit(s):
    mant, _, exp = s.lower().partition("e")
    mant = mant.lstrip("+-")
    dec = len(mant.split(".")[1]) if "." in mant else 0
    return 0.5 * 10.0 ** (-dec) * 10.0 ** int(exp or 0)


def main(path):
    raw = open(path, "rb").read()
    print(f"input {path} sha256 {hashlib.sha256(raw).hexdigest()}")
    xs, tok = parse(raw.decode())
    C = np.array([[float(v) for v in r] for r in tok])
    H = np.array([[half_last_digit(v) for v in r] for r in tok])
    asym = np.abs(C - C.T).max() / np.abs(C).max()
    print(f"cells {xs.size}; table asymmetry {asym:.1e}")
    if asym != 0.0:
        raise SystemExit("REFUSED: the published table is not exactly symmetric")
    w = np.linalg.eigvalsh(C)
    print(f"C_Asc eigenvalues: min {w[0]:.4e} max {w[-1]:.4e}; non-positive {(w <= 0).sum()}; "
          f"cond {w[-1] / w[0]:.4e}")
    print("5 smallest / largest: " + " ".join(f"{v:.3e}" for v in w[:5] / w[-1]))
    s = np.sqrt(np.diag(C))
    R = C / np.outer(s, s)
    wr = np.linalg.eigvalsh(R)
    off = np.abs(R - np.eye(xs.size)).max()
    print(f"correlation matrix: min eig {wr[0]:.4e} max eig {wr[-1]:.4e} cond {wr[-1] / wr[0]:.4e}; "
          f"max |off-diagonal| {off:.4f}")
    rel = s / xs
    print(f"Ascencio relative sigma: median {np.median(rel):.4f} min {rel.min():.4f} max {rel.max():.4f}")
    for f in (0.05, 0.10):
        wv = np.linalg.eigvalsh(C + np.diag((f * xs) ** 2))
        print(f"stand-in V = C_Asc + diag(({f:.2f} x)^2): cond {wv[-1] / wv[0]:.4e}")
    print(f"median relative half-last-digit {np.median(H / np.abs(C)):.3e}")
    rng = np.random.default_rng(SEED)
    mins, chg, neg = [], [], 0
    for _ in range(DRAWS):
        D = np.triu(rng.uniform(-1.0, 1.0, C.shape) * H)
        D = D + np.triu(D, 1).T
        wp = np.linalg.eigvalsh(C + D)
        neg += int(wp[0] <= 0)
        mins.append(wp[0])
        chg.append(np.abs(wp[:5] - w[:5]) / w[:5])
    mins = np.asarray(mins)
    chg = np.asarray(chg)
    print(f"rounding draws {DRAWS} (seed {SEED}): lambda_min min {mins.min():.4e} median {np.median(mins):.4e} "
          f"max {mins.max():.4e}; draws with lambda_min <= 0: {neg}")
    print("relative change of the 5 smallest eigenvalues, p95: "
          + " ".join(f"{v:.3f}" for v in np.percentile(chg, 95, axis=0)))
    print("relative change of the 5 smallest eigenvalues, max: "
          + " ".join(f"{v:.3f}" for v in chg.max(axis=0)))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: asc_cov_cond.py <supplemental.txt>")
    main(sys.argv[1])
