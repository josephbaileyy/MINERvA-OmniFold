#!/usr/bin/env python3
"""How much of the V_F band factors (1.09, 1.29, 2.98) could come from noise in a 50-replica statistical block?

MEASURES: the band factors expected if the reference matrix were noisy only through its statistical block, from the
committed 135 MeV covariance and per-cell statistical uncertainties. Synthetic normal draws; no toy, member or data file.
CANNOT AUTHORIZE: a change of the factors, a run, or note text. NOT CITABLE FOR the size of the pion-mass effect on them.

Parts (each with the generator seed it was first run with):
  limit   every mode purely statistical, 50 replicas: an upper limit on this effect (seed 2)
  noise   the committed statistical share of each cell, 50 and 2,000 replicas, three assumed correlations (seed 1)
  noise16 the same with the statistical variance raised by 1.6 (seed 1)

Run: python3 -I -B phi_checks.py    (reads the two inputs beside the repository root, and refuses other digests)
"""
import csv
import hashlib
import io
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024"
INPUTS = {
    "s1": (f"{FD}/s1/readout/s1_assembly.json", "81e5ef3fe8e7b055360dc43b8a8240c9b5c39c8aa6e7c507b3211d305b326b21"),
    "C_e": (f"{FD}/fd/with-cpl/data-product/fd_data_product_cpl_C_e.csv",
            "222c4dd4efef0780c408b82caa8d360723bc8b73b784885789f374a624e6c715"),
}


def read(key):
    rel, want = INPUTS[key]
    data = (ROOT / rel).read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        raise SystemExit(f"REFUSED: {rel} is {got}, not {want}")
    return data.decode()


def bands(v):
    return [v[:4].mean(), v[4:8].mean(), v[8:].mean()]


def limit():
    rng, f = np.random.default_rng(2), []
    for _ in range(1000):
        w = np.linalg.eigvalsh(np.cov(rng.standard_normal((50, 16)).T))[::-1]
        f.append(bands(1 / w))
    print("limit: mean", np.mean(f, 0).round(3), "p95", np.percentile(f, 95, 0).round(3))


def noise(name, factor):
    rows = [r for r in csv.reader(io.StringIO(read("C_e"))) if r and r[0].startswith("R")]
    C = np.array([[float(x) for x in r[1:]] for r in rows])
    rel = json.loads(read("s1"))["relative_sigma"]
    if C.shape != (16, 16):
        raise SystemExit(f"REFUSED: C_e is {C.shape}")
    stat = np.array(rel["stat"], float) / np.array(rel["C_e"], float) * np.sqrt(np.diag(C))
    scale = 1 / np.mean(np.diag(C))
    C, ss = C * scale, stat * np.sqrt(scale) * np.sqrt(factor)
    rng = np.random.default_rng(1)
    for rho in (0.0, -0.2, 0.3):
        R = (1 - rho) * np.eye(16) + rho * np.ones((16, 16))
        if np.linalg.eigvalsh(R)[0] <= 0:                  # a common negative correlation is impossible: neighbours only
            R = np.eye(16) + rho * (np.eye(16, k=1) + np.eye(16, k=-1))
        Cs = R * np.outer(ss, ss)
        base, ch = C - Cs, np.linalg.cholesky(Cs)
        print(f"{name}: rho {rho}, smallest eigenvalue of C_e - C_stat (scaled) {np.linalg.eigvalsh(base)[0]:.3g}")
        for n in (50, 2000):
            f = []
            for _ in range(400):
                w, V = np.linalg.eigh(base + np.cov((rng.standard_normal((n, 16)) @ ch.T).T))
                w, V = w[::-1], V[:, ::-1]
                f.append(bands(np.einsum("ij,ik,kj->j", V, C, V) / w))
            print(f"   n {n}: mean", np.mean(f, 0).round(4), "max", np.max(f, 0).round(3))


if __name__ == "__main__":
    limit()
    noise("noise", 1.0)
    noise("noise16", 1.6)
