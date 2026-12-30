#!/usr/bin/env python3
"""Purity and stability in the 65,856 five-observable fine bins, two coarser grids, and the sixteen regions, at 139.57 MeV. SIMULATION ONLY.

    python3 -B pv-ladder/bin_migration_139.py --npz <event file> --out NEW_FILE.json

The definitions and weights of h2_definition.py (signal only, w_reco):
  stability  of the signal that originates in a bin and passes the truth and the reconstruction selections, the fraction reconstructed in the same bin;
  purity     of the signal reconstructed in a bin, the fraction that passes the truth selection and originates in it.
"overall" is the sum of the numerators over the sum of the denominators, all bins together, nearly empty ones too.
The median and the 16% and 84% points are over bins, each bin weighted by its own denominator: the smallest value at which the weight of the bins up to it
reaches that share. Support rule for them: a bin counts if its denominator has at least MIN_EVENTS effective simulated events, (sum w)^2 / sum w^2. The share
of the signal in the bins left out is written down. The same numbers without the rule, and with 100 events, stand beside them.
"filling": the signal expected in each reconstructed bin at the data's exposure (w_reco is scaled to it; no background, no data). Filled bins hold at least one
simulated event; how many of them, and which share of the signal, expect fewer than 10 and fewer than 20 events.
Each grid is given twice: over the whole range, and over the fine bins that belong to the sixteen regions ("in_regions"), so that all grids see the same bins.

CONTROL, or nothing is written: the regions' purity and stability equal the committed ones at 139.57 MeV (sec2_counts_139.json), relative 1e-9.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import h2_counts_139 as counts  # noqa: E402
import h2_definition as h2  # noqa: E402

s1 = h2.s1
REGIONS = counts.REPO / "docs/orchestration/state/v2-20261130/sec2-139-20261223/sec2_counts_139.json"
REGIONS_SHA = "47adc862e787425e9866d29561cb94f254179f59826302a5f9223f11fdfd5157"
MIN_EVENTS = 10
QUANTILES = (0.16, 0.5, 0.84)
FEW = (10, 20)


def grids(readout: dict) -> dict:
    """name: (fine bin -> bin of this grid or -1, number of bins)"""
    n_fine = int(np.prod(s1.fine_shape()))
    muon = {k: s1.FINE[k] for k in ("pt", "pz")}
    box, _ = s1.coarse_map(s1.H2_EDGES)
    return {"fine": (np.arange(n_fine), n_fine), "muon_3x3x3": s1.coarse_map({**s1.J_EDGES, **muon}), "muon_2x2x2": s1.coarse_map({**s1.H2_EDGES, **muon}),
            "regions": (np.array(readout["h2_to_reporting_cell"])[box], readout["n_reporting_cells"])}


def spread(value, weight, use) -> dict:
    v, w = value[use], weight[use]
    if not v.size:
        return {"bins": 0}
    o = np.argsort(v, kind="stable")
    c = np.cumsum(w[o]) / w.sum()
    return {"bins": int(v.size), "share_of_signal": float(w.sum() / weight.sum()),
            **{f"q{int(100 * q)}": float(v[o][min(np.searchsorted(c, q - 1e-12), v.size - 1)]) for q in QUANTILES}}


def figures(same, total, square) -> dict:
    ok = total > 0
    value = np.divide(same, total, out=np.zeros(total.size), where=ok)
    events = np.divide(total ** 2, square, out=np.zeros(total.size), where=square > 0)
    return {"overall": float(same.sum() / total.sum()), "signal": float(total.sum()), "bins_with_signal": int(ok.sum()),
            f"at_least_{MIN_EVENTS}": spread(value, total, ok & (events >= MIN_EVENTS)), "at_least_100": spread(value, total, ok & (events >= 100)),
            "every_bin_with_signal": spread(value, total, ok)}, value


def filling(total) -> dict:
    ok = total > 0
    return {"filled_bins": int(ok.sum()), "signal": float(total.sum()), "mean_per_filled_bin": float(total[ok].mean()), "median_per_filled_bin": float(np.median(total[ok])),
            **{f"below_{m}": {"bins": int((ok & (total < m)).sum()), "share_of_signal": float(total[total < m].sum() / total.sum())} for m in FEW}}


def measure(ft, fr, pr, pt, w, cmap, n: int):
    ct, cr = (np.where(f >= 0, cmap[np.maximum(f, 0)], -1) for f in (ft, fr))
    origin, reco = pr & pt & (ct >= 0), pr & (cr >= 0)
    same = np.bincount(ct[origin & (ct == cr)], weights=w[origin & (ct == cr)], minlength=n)
    out, values = {}, {}
    for name, c, sel in (("stability", ct, origin), ("purity", cr, reco)):
        total, square = (np.bincount(c[sel], weights=x[sel], minlength=n) for x in (w, w * w))
        out[name], values[name] = figures(same, total, square)
        if name == "purity":
            out["filling"] = filling(total)
    return out, values


def everything(sim, readout: dict, known: dict) -> dict:
    ft, fr = (s1.fine_index(np.asarray(sim[k], float)) for k in ("MCgen", "MCreco"))
    pr, pt, w = np.asarray(sim["pass_reco"], bool), np.asarray(sim["pass_truth"], bool), np.asarray(sim["w_reco"], float)
    maps = grids(readout)
    inside, out = maps["regions"][0] >= 0, {}
    for name, (cmap, n) in maps.items():
        whole, values = measure(ft, fr, pr, pt, w, cmap, n)
        if name == "regions":
            for k in ("purity", "stability"):
                if counts.far(values[k], [c[f"{k}_139"] for c in known["cells"]]):
                    raise counts.Stop(f"CONTROL FAILED: the regions' {k} isn't the committed one")
            out[name] = {"bins": n, "in_regions": whole, "values": {k: v.tolist() for k, v in values.items()}}
        else:
            out[name] = {"bins": n, "whole_range": whole, "in_regions": measure(ft, fr, pr, pt, w, np.where(inside, cmap, -1), n)[0]}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--npz", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.out.exists():
            raise counts.Stop(f"refusing to overwrite {a.out}")
        _, readout = counts.committed()
        if counts.file_sha(REGIONS) != REGIONS_SHA:
            raise counts.Stop(f"{REGIONS.name} is not the committed file")
        if counts.file_sha(a.npz) != counts.EVENTS_SHA:
            raise counts.Stop("the event file is not version 2's")
        sim = counts.Simulation(a.npz)
        res = everything(sim, readout, json.loads(REGIONS.read_text()))
    except counts.Stop as e:
        print(f"STOP: {e}")
        return 1
    rec = {"schema": "bin-migration-139/1", "simulation_only": True, "events_sha256": counts.EVENTS_SHA, "arrays_read": sim.opened,
           "program_sha256": counts.file_sha(Path(__file__).resolve()), "control": "the regions equal sec2_counts_139.json", "grids": res}
    with open(a.out, "x") as f:
        f.write(json.dumps(rec, indent=1) + "\n")
    print(f"PASS {a.out.name} {counts.file_sha(a.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
