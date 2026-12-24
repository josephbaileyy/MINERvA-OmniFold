#!/usr/bin/env python3
"""Four regional shares of the 139.57 MeV cross section against MINERvA Tune v1's (the note, Sec. 5.3). PRELIMINARY.

Method, fixed before the run (director-note and the director, 2026-12-23):
  region  the definitions of regcov-20261205/regions-2/regions.json: a E_avail < 0.4, q3 0.4 to 1.2; a1 q3 0.4 to 0.6; a2 q3 0.6 to 1.2;
          b E_avail >= 1.5, W >= 1.8. a, a1 and a2 are sums of bins of the view J-Eav-q3, b of the view J-Eav-W;
  share   the region's integral over the sum of its own view, for our result and for Tune v1;
  sigma   the view's reported covariance V, propagated to the share to first order. It includes the inflation, which version 1's shares left out,
          so it is wider and the two versions' z values must not be compared. Tune v1 gets no uncertainty: its finite-simulation error is left out;
  z       (our share - Tune v1's) / sigma. Reporting threshold |z| >= 2 (regcov-20261205/shape/DESIGN.md, section 6). Not a calibrated significance.
All four regions are written, whatever they are. Any failed control writes nothing.

usage: v2_regional_shares.py REPOSITORY OUT.json
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

RECORD = "docs/orchestration/state/v2-5d-20261222/projection/projection/"
PINS = {"projection.npz": "70266061cb7c7eb26819b1ad74d95706da730f9aae2cd7903302869a6161c481",
        "projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2"}
UNIT = "cm^2 per nucleon, integrated over each bin"
EAV = [0, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 100]
Q3 = [0, 0.2, 0.4, 0.6, 0.8, 1.2, 2, 100]
W = [0, 1.1, 1.4, 1.8, 2.2, 3, 100]
VIEWS = {"J-Eav-q3": ("q3", Q3), "J-Eav-W": ("W", W)}
REGIONS = {"a": ("J-Eav-q3", (0, 0.4), (0.4, 1.2)), "a1": ("J-Eav-q3", (0, 0.4), (0.4, 0.6)),
           "a2": ("J-Eav-q3", (0, 0.4), (0.6, 1.2)), "b": ("J-Eav-W", (1.5, 100), (1.8, 100))}
THRESHOLD = 2.0


class Refused(ValueError):
    """A control failed; nothing may be written."""


def need(ok, what: str) -> None:
    if not bool(ok):
        raise Refused(what)


def near(x, y, rel: float) -> bool:
    x, y = np.asarray(x, float), np.asarray(y, float)
    return x.shape == y.shape and bool(np.all(np.abs(x - y) <= rel * np.maximum(np.abs(x), np.abs(y))))


def mask(region: str, labels: list) -> np.ndarray:
    """The view's bins inside the region, from their labels "eavail<i>/<axis><j>". Both limits must be bin edges."""
    view, e, o = REGIONS[region]
    axis, edges = VIEWS[view]
    (e0, e1), (o0, o1) = (EAV.index(e[0]), EAV.index(e[1])), (edges.index(o[0]), edges.index(o[1]))
    inside = {f"eavail{i}/{axis}{j}" for i in range(e0, e1) for j in range(o0, o1)}
    return np.array([x in inside for x in labels])


def share(x: np.ndarray, m: np.ndarray) -> float:
    return float(x[m].sum() / x.sum())


def gradient(x: np.ndarray, m: np.ndarray) -> np.ndarray:
    """d share / d x_i = (1 if i is in the region, else 0, minus the share) / total."""
    return (m.astype(float) - share(x, m)) / x.sum()


def sigma(x: np.ndarray, V: np.ndarray, m: np.ndarray) -> float:
    d = gradient(x, m)
    return float(np.sqrt(d @ V @ d))


def check_view(name: str, a: dict, j: dict, total: dict) -> dict:
    """The arrays agree with the JSON, are integrals, and add up to the total without the events that have no true q3 or W."""
    axis, edges = VIEWS[name]
    n = len(a["g"])
    allowed = [f"eavail{i}/{axis}{k}" for i in range(len(EAV) - 1) for k in range(len(edges) - 1)]
    need(len(j["labels"]) == n == len(set(j["labels"])) and set(j["labels"]) <= set(allowed), f"{name}: labels")
    need([allowed.index(x) for x in j["labels"]] == [int(c) for c in a["cells"]], f"{name}: the labels are not the bins of the arrays")
    need(all(near(a[k], j[q], 1e-12) for k, q in (("f", "f_B"), ("prior", "prior_tune_v1"))), f"{name}: arrays and JSON differ")  # g: next line
    need(near(a["f"], a["g"], 1e-12), f"{name}: f holds events that g does not")
    V = a["V"]
    need(V.shape == (n, n) and near(np.sqrt(np.diag(V)), j["sigma"], 1e-9), f"{name}: covariance")
    need(np.all(np.abs(V - V.T) <= 1e-9 * np.outer(j["sigma"], j["sigma"])), f"{name}: the covariance is not symmetric")
    need(np.all(a["g"] >= 0) and np.all(a["prior"] >= 0), f"{name}: a negative bin")
    need(near(a["g"].sum(), total["g"][0], 1e-9), f"{name}: the bins do not add up to the total")
    off = float(a["prior"].sum() / total["prior"][0] - 1)
    need(abs(off) <= 2e-4, f"{name}: Tune v1's bins do not add up to its total")
    return {"sum_over_total_minus_1": float(a["g"].sum() / total["g"][0] - 1), "tune_v1_sum_over_total_minus_1": off}


def one(x: np.ndarray, V: np.ndarray, prior: np.ndarray, m: np.ndarray) -> dict:
    s, p, err = share(x, m), share(prior, m), sigma(x, V, m)
    need(near(s, share(1.07 * x, m), 1e-12) and near(err, sigma(1.07 * x, 1.07 ** 2 * V, m), 1e-9), "a common scale does not cancel")
    # The share of the region's sum against the rest is smooth, so central differences must give the same first-order uncertainty.
    num = np.empty(len(x))
    step = 1e-5 * x.sum()
    for i in range(len(x)):
        up, down = x.copy(), x.copy()
        up[i] += step
        down[i] -= step
        num[i] = (share(up, m) - share(down, m)) / (2 * step)
    need(near(np.sqrt(num @ V @ num), err, 1e-6), "the derivatives disagree with finite differences")
    z = (s - p) / err
    return {"share": s, "sigma": err, "share_tune_v1": p, "ratio_to_tune_v1": s / p, "sigma_of_ratio": err / p, "z": z,
            "at_or_beyond_threshold": bool(abs(z) >= THRESHOLD), "bins": int(m.sum())}


def compute(arrays: dict, js: dict) -> dict:
    need(js["schema"] == "v2-projection/1" and js["definition"] == "139" and js["unit"] == UNIT, "not the 139.57 MeV integrals")
    total, jt = arrays["TOT"], js["views"]["TOT"]
    need(near(total["f"], jt["f_B"], 1e-12) and near(total["g"], jt["g_B"], 1e-12) and near(total["prior"], jt["prior_tune_v1"], 1e-12), "TOT")
    # added_share is the added events' part of f. The record's sums agree to single precision only (1.4e-9 of the total).
    need(near(total["f"][0] * (1 - jt["added_share"][0]), total["g"][0], 1e-7), "TOT: the added events")
    checks = {v: check_view(v, arrays[v], js["views"][v], total) for v in VIEWS}
    out = {}
    for r, (view, _, _) in REGIONS.items():
        a = arrays[view]
        out[r] = {"view": view, **one(a["g"], a["V"], a["prior"], mask(r, js["views"][view]["labels"]))}
    for k in ("share", "share_tune_v1"):
        need(near(out["a"][k], out["a1"][k] + out["a2"][k], 1e-12), "a is not a1 plus a2")
    need(out["a"]["bins"] == out["a1"]["bins"] + out["a2"]["bins"] and min(x["bins"] for x in out.values()) > 0, "bins of the regions")
    t = float(total["f"][0] / total["prior"][0])
    err = float(np.sqrt(total["V"][0, 0]) / total["prior"][0])
    need(near(t, jt["ratio_to_prior"][0], 1e-12) and near(err, jt["ratio_to_prior_sigma"][0], 1e-9), "TOT: ratio to Tune v1")
    return {"regions": out, "total_over_tune_v1": {"ratio": t, "sigma": err, "where": "the 205 reported muon bins"}, "checks": checks}


def load(folder: Path) -> tuple[dict, dict]:
    for name, pin in PINS.items():
        need(hashlib.sha256((folder / name).read_bytes()).hexdigest() == pin, f"{name} is not the committed file")
    with np.load(folder / "projection.npz", allow_pickle=False) as z:
        arrays = {v: {k: z[f"{v}/{k}"] for k in ("f", "g", "prior", "V", "cells")} for v in ("TOT", *VIEWS)}
    return arrays, json.loads((folder / "projection.json").read_text())


def main(argv: list) -> int:
    if len(argv) != 2 or argv[0].startswith("-"):
        print(__doc__)
        return 2
    root, out = Path(argv[0]), Path(argv[1])
    need(not out.exists(), f"{out} exists")
    result = compute(*load(root / RECORD))
    doc = {"schema": "v2-regional-shares/1", "status": "PRELIMINARY", "definition": "139", "inputs_sha256": PINS,
           "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "threshold": THRESHOLD,
           "notes": {"uncertainty": "the reported covariance, with the inflation; version 1's shares left it out, so the z values must not be compared",
                     "tune_v1": "no uncertainty: its finite-simulation error is left out", "z": "not a calibrated significance",
                     "definitions": {r: {"view": v, "E_avail_GeV": e, VIEWS[v][0]: o} for r, (v, e, o) in REGIONS.items()}}, **result}
    text = json.dumps(doc, indent=1) + "\n"
    with open(out, "x") as f:
        f.write(text)
    print("controls: PASS")
    print("written:", out.name, hashlib.sha256(text.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
