"""Error of the whole low-recoil share (E_avail < 0.4 GeV, 0.4 <= q3 < 1.2 GeV/c), the sum of the shares S3 and S4 of FIVE-TRUTHS-AMENDMENT-2.md,
and the part of each true change that the unfolding finds. Calculated on 30 December 2026, after S1 to S4 had been read; no rule fixed beforehand covers it.
Inputs, both committed: the unrounded shares in result-scaled.json.txt, and the reported uncertainty with its correlations in projection.json.
usage: python3 -I -B low_recoil_share.py <result-scaled.json.txt> <projection.json>"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

RESULT = "b63cb4e5ad4116e8eb43cb1160fea8be2fd15d89855b9728f1c883d743b9ed72"
PROJECTION = "704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7"
CELLS = {"S1": ("P-Eav", range(4)), "S3": ("J-Eav-q3", (2, 9, 16)), "S4": ("J-Eav-q3", (3, 4, 10, 11, 17, 18))}
CELLS["S3+S4"] = ("J-Eav-q3", CELLS["S3"][1] + CELLS["S4"][1])
NAMES = {"mnvtune_v1": "Tune v1", "genie_cv": "GENIE without MEC", "genie_mec": "GENIE with MEC", "nuwro_cv": "NuWro", "gibuu_cv": "GiBUU hybrid"}


def pinned(path, want):
    data = Path(path).read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        raise SystemExit(f"STOP: {path} has sha256 {got}, not {want}")
    return json.loads(data)


def share(view, cells):
    """Value, uncertainty (the total in the denominator varies too) and the prior's value of one share."""
    f, s, p = (np.array(view[k], float) for k in ("f_B", "sigma", "prior_tune_v1"))
    m = np.isin(view["cells"], list(cells))
    if m.sum() != len(cells):
        raise SystemExit("STOP: a bin of the share is missing")
    g = m / f.sum() - f[m].sum() / f.sum() ** 2
    return f[m].sum() / f.sum(), float(np.sqrt(g @ (np.array(view["correlation"]) * np.outer(s, s)) @ g)), p[m].sum() / p.sum()


def calculate(result, projection):
    if set(result["truths"]) != set(NAMES):
        raise SystemExit("STOP: not the five truths")
    out = {}
    for name, (view, cells) in CELLS.items():
        value, sigma, prior = share(projection["views"][view], cells)
        rows = {}
        for truth in NAMES:
            parts = [result["truths"][truth]["shares"][x] for x in name.split("+")]
            u, t = (sum(x[k] for x in parts) for k in ("unfolded", "true"))
            shift = (u - t) / sigma
            if len(parts) == 1 and abs(shift - parts[0]["shift_over_uncertainty"]) > 1e-6:
                raise SystemExit(f"STOP: {name}, {truth}: {shift} is not the committed {parts[0]['shift_over_uncertainty']}")
            rows[truth] = {"unfolded": u, "true": t, "shift": shift, "from_prior": (u - prior) / sigma, "found": None if truth == "mnvtune_v1" else (u - prior) / (t - prior)}
        out[name] = {"data": value, "sigma": sigma, "prior": prior, "data_from_prior": (value - prior) / sigma, "truths": rows}
    return out


def text(out):
    lines = []
    for name, r in out.items():
        lines.append(f"{name}: our result {100*r['data']:.2f}%, prior {100*r['prior']:.2f}%, uncertainty {100*r['sigma']:.3f} points, our result - prior {r['data_from_prior']:+.2f} of the uncertainty")
        for truth, x in r["truths"].items():
            found = "" if x["found"] is None else f", unfolded - prior {x['from_prior']:+.1f} of it, part of the true difference from the prior that is found {x['found']:.2f}"
            lines.append(f"   {NAMES[truth]:18s} unfolded {100*x['unfolded']:.2f}%, true {100*x['true']:.2f}%, error {x['shift']:+.2f} of the uncertainty{found}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(text(calculate(pinned(sys.argv[1], RESULT), pinned(sys.argv[2], PROJECTION))))
