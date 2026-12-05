#!/usr/bin/env python3
"""Where in pT the Tune v1 deficit lies, and whether the unfolded results share it (sec3_twod.tex:9).

Reads the same pinned inputs as tunev1_integral.py (Ref. [7]'s released data and GENIE 2.12.6 MINERvA Tune v1
tables, the published edges, and the regenA4 Fig. 2 projections). For each published pT bin it integrates the
released densities over p|| with the cell areas, which gives dsigma/dpT for the data and for Tune v1, and

    share_b = (data_b - tune_b) * dpT_b / sum_b' (data_b' - tune_b') * dpT_b'

the bin's part of the integrated deficit. The shares sum to 1, and the summed tune/data must reproduce
tunev1_integral.json's area-weighted 0.8946... exactly (control). It also gives the extremes the three-figure
rounding allows for the share of a pT range: every released value moved by half a unit in its last printed digit,
in the direction that moves the share furthest.

The second part compares this work's OmniFold pT projection (regenA4 compose_fig2_pubratio.json, the projection
Fig. 2 draws) with the same Tune v1 projection, so the next sentence's "the same excess" can be read per bin.

Usage: python3 pt_profile.py [--repo ROOT] [--out out/pt_profile.json]
Exit status 0 only when every input matches its pinned sha256 and every control passes.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("tunev1_integral", HERE / "tunev1_integral.py")
ti = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ti)

INTEGRAL_JSON = HERE / "out" / "tunev1_integral.json"
RANGE = (0.55, 1.25)   # GeV/c: the pT peak bin's low edge to the upper edge of the bin with the largest share
LOW = 0.15             # GeV/c: below this edge the prediction exceeds the data


def profile(data: dict, tune: dict, cells: list, pz: list[float], pt: list[float]) -> list[dict]:
    nb = len(pt) - 1
    d = [0.0] * nb; m = [0.0] * nb; dd = [0.0] * nb; dm = [0.0] * nb
    for c in cells:
        a = (pz[c[0]] - pz[c[0] - 1]) * (pt[c[1]] - pt[c[1] - 1])
        d[c[1] - 1] += float(data[c]) * a
        m[c[1] - 1] += float(tune[c]) * a
        dd[c[1] - 1] += ti.half_unit(data[c]) * a
        dm[c[1] - 1] += ti.half_unit(tune[c]) * a
    tot = sum(d) - sum(m)
    out = []
    for b in range(nb):
        w = pt[b + 1] - pt[b]
        out.append({"pt_lo": pt[b], "pt_hi": pt[b + 1], "data_dsigma_dpt": d[b] / w, "tune_dsigma_dpt": m[b] / w,
                    "tune_over_data": m[b] / d[b], "deficit_share": (d[b] - m[b]) / tot,
                    "_d": d[b], "_m": m[b], "_dd": dd[b], "_dm": dm[b]})
    return out


def range_share(prof: list[dict], lo: float, hi: float) -> dict[str, float]:
    """The share of the deficit at lo <= pT < hi, and its rounding extremes."""
    inside = [p for p in prof if p["pt_lo"] >= lo - 1e-9 and p["pt_hi"] <= hi + 1e-9]
    outside = [p for p in prof if p not in inside]
    s_in = sum(p["_d"] - p["_m"] for p in inside)
    s_out = sum(p["_d"] - p["_m"] for p in outside)
    e_in = sum(p["_dd"] + p["_dm"] for p in inside)
    e_out = sum(p["_dd"] + p["_dm"] for p in outside)
    return {"share": s_in / (s_in + s_out),
            "rounding_low": (s_in - e_in) / ((s_in - e_in) + (s_out + e_out)),
            "rounding_high": (s_in + e_in) / ((s_in + e_in) + (s_out - e_out)),
            "bins": [[p["pt_lo"], p["pt_hi"]] for p in inside]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=HERE.parents[4])
    ap.add_argument("--out", type=Path, default=HERE / "out" / "pt_profile.json")
    a = ap.parse_args()
    repo = a.repo
    shas = {k: ti.sha256(repo / p) for k, (p, _) in ti.INPUTS.items()}
    checks = {"inputs_pinned": all(shas[k] == want for k, (_, want) in ti.INPUTS.items())}
    data = ti.read_table(repo / ti.INPUTS["data"][0])
    tune = ti.read_table(repo / ti.INPUTS["tune"][0])
    cells = sorted(c for c, v in data.items() if float(v) != 0.0)
    pz, pt = ti.read_axes(repo / ti.INPUTS["root_axis"][0])
    checks["n_reported_205"] = len(cells) == ti.N_REPORTED
    prof = profile(data, tune, cells, pz, pt)
    total = sum(p["_m"] for p in prof) / sum(p["_d"] for p in prof)
    ref = json.loads(INTEGRAL_JSON.read_text())["tune_over_published"]["published_pt_edges"]["area_weighted"]
    checks["total_reproduces_tunev1_integral"] = total == ref
    checks["shares_sum_to_one"] = abs(sum(p["deficit_share"] for p in prof) - 1.0) < 1e-12
    peak = max(range(len(prof)), key=lambda b: prof[b]["data_dsigma_dpt"])
    top = max(range(len(prof)), key=lambda b: prof[b]["deficit_share"])
    checks["range_starts_at_peak_bin"] = abs(prof[peak]["pt_lo"] - RANGE[0]) < 1e-9
    checks["range_ends_at_largest_share_bin"] = abs(prof[top]["pt_hi"] - RANGE[1]) < 1e-9
    low = [p for p in prof if p["pt_hi"] <= LOW + 1e-9]
    above = [p for p in prof if p["pt_lo"] >= LOW - 1e-9]
    checks["tune_exceeds_data_below_low"] = bool(low) and all(p["tune_over_data"] > 1 for p in low)
    checks["tune_below_data_from_low_up"] = all(p["tune_over_data"] < 1 for p in above)

    proj = json.loads((repo / ti.INPUTS["regenA4_projections"][0]).read_text())["MEFHC_5iter_xsec_proj_pt"]
    checks["regenA4_edges_are_published"] = all(abs(x - y) < 1e-12 for x, y in zip(proj["edges"], pt)) \
        and len(proj["edges"]) == len(pt)
    unf = []
    for b, p in enumerate(prof):
        unf.append({"pt_lo": p["pt_lo"], "pt_hi": p["pt_hi"],
                    "omnifold_over_tune": proj["omnifold"][b] / p["tune_dsigma_dpt"],
                    "published_over_tune": 1.0 / p["tune_over_data"],
                    "omnifold_over_published": proj["ratio_to_published"][b]})
    w = [p["pt_hi"] - p["pt_lo"] for p in prof]
    ex_o = [(proj["omnifold"][b] - prof[b]["tune_dsigma_dpt"]) * w[b] for b in range(len(prof))]
    ex_p = [(prof[b]["data_dsigma_dpt"] - prof[b]["tune_dsigma_dpt"]) * w[b] for b in range(len(prof))]
    inr = [b for b, p in enumerate(prof) if p["pt_lo"] >= RANGE[0] - 1e-9 and p["pt_hi"] <= RANGE[1] + 1e-9]
    excess = {"omnifold_share_in_range": sum(ex_o[b] for b in inr) / sum(ex_o),
              "published_share_in_range": sum(ex_p[b] for b in inr) / sum(ex_p)}

    res = {"inputs": {k: {"path": p, "sha256": shas[k]} for k, (p, _) in ti.INPUTS.items()},
           "integral_json_area_weighted": ref, "total_tune_over_data": total,
           "peak_bin": [prof[peak]["pt_lo"], prof[peak]["pt_hi"]],
           "largest_share_bin": [prof[top]["pt_lo"], prof[top]["pt_hi"]],
           "range": list(RANGE), "range_share": range_share(prof, *RANGE), "low_edge": LOW,
           "profile": [{k: v for k, v in p.items() if not k.startswith("_")} for p in prof],
           "unfolded_vs_tune": unf, "excess_share_in_range": excess,
           "checks": checks, "reading": "PASS" if all(checks.values()) else "FAIL"}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1) + "\n")
    print(f"reported cells: {len(cells)}; total tune/data {total!r} (tunev1_integral.json {ref!r})")
    print(f"peak bin {res['peak_bin']}; largest share {res['largest_share_bin']}")
    rs = res["range_share"]
    print(f"share of the deficit at {RANGE[0]} <= pT < {RANGE[1]}: {rs['share']:.4f} "
          f"(rounding extremes {rs['rounding_low']:.4f}-{rs['rounding_high']:.4f})")
    print("pT bin           data dsig/dpT   tune/data  share   OmniFold/tune  published/tune  OmniFold/published")
    for p, u in zip(res["profile"], unf):
        print(f"[{p['pt_lo']:.3f},{p['pt_hi']:.3f})  {p['data_dsigma_dpt']:.4e}   {p['tune_over_data']:.4f}  "
              f"{p['deficit_share']:+.4f}  {u['omnifold_over_tune']:.4f}         {u['published_over_tune']:.4f}"
              f"          {u['omnifold_over_published']:.4f}")
    print(f"excess over Tune v1 in range: OmniFold {excess['omnifold_share_in_range']:.4f}, "
          f"published {excess['published_share_in_range']:.4f}")
    for k, v in checks.items():
        print(f"  {'ok ' if v else 'FAIL'} {k}")
    print(f"reading: {res['reading']}")
    return 0 if res["reading"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
