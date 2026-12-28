#!/usr/bin/env python3
"""Limits B to F of the plan of 26 December, for newbins.py's results on the packed files against version 2's own numbers.

    python3 check_strict.py THEIRS CONSTANTS.json COMPARISON REFS

THEIRS       newbins.py's ten results, named like the comparison files
CONSTANTS, COMPARISON   this folder's constants.json and comparison/; sums below
REFS         p.npz (projection), muon_blocks.npz, hm_assembly.npz, hm_cresp.npz, vf_block.npz of the accepted covariance; sums in PINS
B            each unfolding's value: the 2,000 replicas in the 16 cells and the 205 muon bins, 1e-10 relative. The references keep no single value of the
             other 203 unfoldings; for those D holds, band by band.
C            the central value, 1e-10 relative
D            every element of every matrix that a reference holds, over the two bins' total uncertainties, 1e-9
E            each source's own uncertainty where it is above 1e-4 of the bin, 1e-4 relative
F            both totals, as D
Exit 0: all within the limits. The largest differences are printed, no value of the measurement.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

PINS = {"p.npz": "c1b5257fbf3ed2c8300acbf23f54afd66fdfa3230b14f17fd96cf9241151a748", "vf_block.npz": "910a17fa1e25359f793b9415a8e9a2e927b43b9b7244c44933a93b6247674ee7",
        "muon_blocks.npz": "c8fff8cb38c75990cad43fbed39eba64558554d12a94fc3b0d81a3ab604d837c",
        "hm_assembly.npz": "baa84719c39329a03403f5d8ee6e603c145e23f94f1c96a63dff4341c31a3509", "hm_cresp.npz": "809c8507bbbf2814547b20586dc376c07fbc8ac5dc7db13513df4206b9e83753"}
CONSTANTS = "3fcde11480f70e4d6e4e322cb00ebbced76f49e70b78ff6bba3f1133f38ea714"
COMPARISON = "ef885fdd98b6c550c18e458b9ac4084c53d08273b6a67b4b05950ce3349b6b1b"      # of the ten sums and names, as in listing()
LIMIT = {"B": 1e-10, "C": 1e-10, "D": 1e-9, "E": 1e-4, "F": 1e-9}
MUON = {"pt_pz": "M205", "pt": "P-pT", "pz": "P-pz", "total": "TOT"}
NAMES = (*MUON, "eavail", "q3", "W", "eavail_q3", "eavail_W", "sixteen")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def listing(folder):
    return "".join(f"{sha((Path(folder) / f'{n}.npz').read_bytes())}  {n}\n" for n in NAMES).encode()


def band(x, weights=None):
    w = np.full(len(x), 1 / len(x)) if weights is None else np.asarray(weights, float) / np.sum(weights)
    d = x - w @ x
    return np.einsum("i,ij,ik->jk", w, d, d)


class Check:
    def __init__(self):
        self.worst, self.bad = {}, []

    def __call__(self, limit, where, d, need=1):
        d = np.atleast_1d(np.asarray(d, float))
        m = float(np.max(np.abs(d))) if d.size and np.all(np.isfinite(d)) else np.inf
        n, w, at = self.worst.get(limit, (0, -1.0, ""))
        self.worst[limit] = (n + d.size, *max((w, at), (m, where)))
        if d.size < need or not m <= LIMIT[limit]:
            self.bad.append(f"{limit} {where}: {m:.1e}")


def names_of(k, term):
    return k["groups"][term]


def one(name, z, k, ours, refs, check):
    b = ours["bins"]
    at = np.ix_(b, b)
    f = ours["f"]
    total = np.sqrt(np.diag(ours["V_total"]))
    o = np.outer(total, total)
    row = {str(n): i for i, n in enumerate(z["names"])}
    check("C", name, z["f"][b] / f - 1, b.size)
    check("F", name + " total", (z["V_total"][at] - ours["V_total"]) / o)
    check("F", name + " without the scaling", (z["V_without_scaling"][at] - ours["V_without_scaling"]) / o)
    for s in (x[6:] for x in ours if x.startswith("sigma_")):
        want, got = ours["sigma_" + s], np.sqrt(np.diag(z["V_" + s])[b])
        use = want > 1e-4 * f
        if use.any():
            check("E", f"{name} {s}", got[use] / want[use] - 1)
        check("D", f"{name} {s}, diagonal", (got ** 2 - want ** 2) / total ** 2)
    X = z["X"][:, b]
    s = f / X[row["central"]] if name in MUON else np.ones(b.size)        # every source but flux and interaction carries this factor
    want = {}
    if name in MUON:
        v = MUON[name]
        want |= {("flux" if q == "Flux" else "interaction", q): refs["muon_blocks.npz"][f"{v}/C_band_{q}"] for q in [*names_of(k, "flux"), *names_of(k, "interaction")]}
    if name == "pt_pz":
        x = refs["p.npz"]["M205/X_stat"]
        check("B", name, X[[row[n] for n in names_of(k, "statistics")]] * s / x - 1, x.size)
        check("D", name + " statistics", (z["V_statistics"][at] - refs["p.npz"]["M205/V_stat"]) / o)
    if name == "sixteen":
        a, r, v = refs["hm_assembly.npz"], refs["hm_cresp.npz"], refs["vf_block.npz"]
        check("B", name, X[[row[n] for n in names_of(k, "statistics")]] / a["X_stat"] - 1, a["X_stat"].size)
        for t in ("flux", "interaction", "detector", "shifted_kinematics"):
            want |= {(t, q): a[("C_lat_" if t == "shifted_kinematics" else "C_band_") + q] for q in names_of(k, t)}
        want |= {("response", q): r["C_resp_" + q] for q in names_of(k, "response")}
        whole = {"statistics": a["C_stat"], "normalization": a["C_normalization"], "starting_shape": a["C_model_abs"], "response": r["C_resp"], "scaling": v["DeltaC_e"],
                 "run_periods": v["C_resp_plus_C_PL5D_plus_DeltaC_e"] - v["C_resp_plus_DeltaC_e"]}
        for t, m in whole.items():
            check("D", f"{name} {t}", (z["V_" + t][at] - m) / o)
    for t in ("flux", "interaction", "detector", "shifted_kinematics", "response"):
        parts = {q: band(X[[row[n] for n in ms]] * (1 if t in ("flux", "interaction") else s), k["flux_weights"] if t == "flux" else None) for q, ms in names_of(k, t).items()}
        check("D", f"{name} {t}, sum of the bands", (sum(parts.values()) - z["V_" + t][at]) / o)      # ties the values X to the matrix that newbins.py gives
        for (u, q), m in want.items():
            if u == t:
                check("D", f"{name} {q}", (parts[q] - m) / o)


def main(theirs, constants, comparison, refs):
    if sha(Path(constants).read_bytes()) != CONSTANTS:
        raise SystemExit("STOP: constants.json isn't the one in this folder")
    if sha(listing(comparison)) != COMPARISON:
        raise SystemExit("STOP: the comparison files aren't those in this folder")
    k, r = json.loads(Path(constants).read_text()), {}
    for n, want in PINS.items():
        if sha((Path(refs) / n).read_bytes()) != want:
            raise SystemExit(f"STOP: {n} isn't the accepted one")
        r[n] = np.load(Path(refs) / n, allow_pickle=False)
    check = Check()
    for n in NAMES:
        z, ours = (dict(np.load(Path(d) / f"{n}.npz", allow_pickle=False)) for d in (theirs, comparison))
        one(n, z, k, ours, r, check)
        if z["X"].shape[0] != 2204 or len(set(map(str, z["names"]))) != 2204:
            check.bad.append(f"{n}: not 2,204 unfoldings")
    return report(check)


def report(check):
    for limit, (n, w, at) in sorted(check.worst.items()):
        print(f"{limit}: {n} numbers, largest difference {w:.1e} (limit {LIMIT[limit]:.0e}), in {at}")
    print("\n".join(["NOT WITHIN THE LIMITS", *check.bad]) if check.bad else "ALL WITHIN THE LIMITS")
    return int(bool(check.bad))


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    sys.exit(main(*sys.argv[1:]))
