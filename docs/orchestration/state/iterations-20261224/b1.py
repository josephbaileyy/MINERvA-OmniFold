#!/usr/bin/env python3
"""Test B1, rules in B1-RULES.md.   python -I b1.py > b1-1.json"""
import hashlib, json, os, sys
import numpy as np
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "operands.npz")


def lean(res, truth, prior):
    ok = (truth > 0) & (prior > 0)
    e, d = res[ok] / truth[ok] - 1, prior[ok] / truth[ok] - 1
    rho = float(e @ d / (d @ d))
    return {"rho": round(rho, 3), "share of the squared error described, %": round(100 * rho * float(e @ d) / float(e @ e), 1), "median error, %": round(100 * float(np.median(np.abs(e))), 2)}


def word(r):
    return "no clear lean left after five iterations" if r[5] <= .05 else "leans after five, and more iterations remove most of it" if r[20] <= r[5] / 2 else "leans after five, and up to 20 iterations don't remove most of it"


t = np.array([1., 2., 4., 5.]); p = t * [1.5, .8, 1.2, .7]
assert lean(p, t, p)["rho"] == 1 and lean(t + .3 * (p - t), t, p) == {"rho": .3, "share of the squared error described, %": 100.0, "median error, %": 7.5}
if hashlib.sha256(open(P, "rb").read()).hexdigest()[:8] != "61c32477":
    sys.exit("STOP operands.npz")
z, out = np.load(P, allow_pickle=False), {}
for name, c in (("32 wide cells", slice(151, 183)), ("E_avail x W", slice(0, 42))):
    for k in ("w3", "gibuu", "w1", "q3"):
        tr, truth, prior = z[f"trace_b0_{k}"][:, c], z[f"trace_b0_{k}_truth"][c], z["trace_b0_nominal_truth"][c]
        if np.allclose(truth, prior, rtol=1e-6, atol=0):
            continue
        r = {n: lean(tr[n - 1], truth, prior) for n in sorted({1, 2, 5, 10, 20, len(tr)})}
        out[f"{name}, {k}"] = {"reading": word({n: v["rho"] for n, v in r.items()}), "cells": int(((truth > 0) & (prior > 0)).sum()), "after": r}
json.dump(out, sys.stdout, indent=1)
