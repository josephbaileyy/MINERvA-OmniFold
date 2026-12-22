#!/usr/bin/env python3
"""The two programs' comparison steps on one MADE-UP projection near the published values, with the real published files.

    python3 made_up_comparison.py <checkout with ens-build's v2_projection_compare.py> [draws]

Prints only how far apart the two are, in units of the limits. The projection is drawn from a fixed seed, so no number here is a result.
"""
import sys
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[6] / "nd-unfolding"
theirs, draws = Path(sys.argv[1]) / "nd-unfolding", int(sys.argv[2]) if len(sys.argv) > 2 else 1000
sys.path.insert(0, str(theirs))
import v2_projection_compare as pc  # noqa: E402
sys.path.insert(0, str(ND))
import v2_projection_check_read as T  # noqa: E402
V = T.V

p = T.published(T.Files())
cell16 = T.cells16((ND / "pv-ladder/readouts/h2_definition.json").read_bytes(), "930326a3a7c0852d4047b5468d8ea3b63d046b896e4a4de1557e29f95102e18c")


def made_up(seed, noise, off, singular=""):
    """2,000 statistical replicas, a rank-3 systematic part and a normalization, on every binning that the comparisons read."""
    r, a = np.random.default_rng(seed), {}
    m205 = np.flatnonzero(p["m"])
    grid = p["m"].reshape(V.MUON)
    centre = {"M205": (m205, p["m"][m205]), "P-pT": (np.arange(14), grid.sum(1)), "P-pz": (np.arange(16), grid.sum(0)), "LR": (np.arange(2), p["lr"]),
              "P-Eav": (np.arange(7), p["m"].sum() * np.array([.2, .1, .1, .1, .2, .2, .1])), "16": (np.arange(16), p["m"].sum() * np.full(16, 1 / 16))}
    for k, (cells, c) in centre.items():
        f = c * (1 + off * r.normal(size=c.size))
        X = f * (1 + noise * r.normal(size=(2000, c.size)))
        if singular:
            X[:, 1] = X[:, 0] * (f[1] / f[0] if singular == "singular" else 1)
        S = np.cov(X, rowvar=False, ddof=1)
        sys_ = f * 0.03 * r.normal(size=(3, c.size))
        a |= {f"{k}/cells": cells, f"{k}/f": f, f"{k}/V": S + (0 if singular else sys_.T @ sys_) + 0.014 ** 2 * np.outer(f, f), f"{k}/prior": c * (1 + 0.1 * r.normal(size=c.size))}
        if k == "M205":
            a |= {"M205/V_stat": S, "M205/X_stat": X}
    return a | {"TOT/cells": np.arange(1), "f16": a["16/f"], "C16_total": a["16/V"]}


for name, seed, noise, off, singular in (("near", 1, 0.02, 0.02, ""), ("far", 2, 0.01, 0.2, ""), ("nearly singular", 3, 0.02, 0.02, "nearly"), ("singular", 4, 0.02, 0.02, "singular")):
    a = made_up(seed, noise, off, singular)
    with mock.patch.object(pc, "DRAWS", draws), mock.patch.object(pc.rho, "__defaults__", (draws,)):
        out = pc.compare(a)
    here = {k: {**v, "controls_sha256": "x"} for k, v in out.items()}
    with mock.patch.object(Path, "read_bytes", lambda self: T.json.dumps(here[self.name]).encode()):
        got = T.their_comparisons(Path("."), "x")
    mine = T.comparisons(a, p, cell16, draws)
    worst, near = T.over_limit_2(mine, got, T.full_ratio(a, p))
    print(f"{name}: {len(worst)} numbers or lists, our own chi2 printed: {bool(mine['shape/secondary_printed'])}; over a limit: {({k: float(f'{v:.2g}') for k, v in worst.items() if not v <= 1})}")
    print("   closest:", sorted(((float(f"{v:.2g}"), k) for k, v in worst.items() if v <= 1), reverse=True)[:4])
    for k, v in near.items():
        print(f"   {k}: ratio {v['eigenvalue_ratio']:.2g}, usual limit {v['usual_limit']:.1g}, limit {v['limit']:.1g}, difference {v['difference']:.1g}, wider limit needed: {v['wider_limit_needed']}")
