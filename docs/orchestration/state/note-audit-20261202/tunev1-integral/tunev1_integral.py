#!/usr/bin/env python3
"""The Tune v1 prediction's integrated cross section as a fraction of the published one.

Reads the two released tables of Ref. [7] (Phys. Rev. D 104, 092007), the measured d2sigma/(dpT dp||) and the
GENIE 2.12.6 MINERvA Tune v1 prediction, over the 205 reported cells. Both tables are densities, "divided by bin
areas(width)" (the release README, line 10). The integrated ratio is therefore

    R_area = sum_c (tune_c * A_c) / sum_c (data_c * A_c),   A_c = dpT_c * dp||_c.

It also prints the unweighted ratio sum_c tune_c / sum_c data_c, which is the quantity
2d-unfolding/compare_to_models.py:116-123 computes ("model MINERvA_Tune_v1: sigma_tot/data = 0.9124" in
2d-unfolding/model_comp_report.txt), and the cross-check from the regenA4 Fig. 2 projections (our prior and the
published result, each already integrated over the other axis).

Cell areas use the published pT edges 0, 0.075, ..., 0.325, 0.40, 0.475, ... (EDGES-CONFIRMED,
docs/orchestration/state/ibu-chi2-20261123/edges/root_axis.out), with bin_mapping.txt's two-decimal edges as a
variant. The released values have three significant figures, so the script also gives the extreme ratios that
the rounding allows: each value moved by half a unit in its last printed digit, in the direction that moves the
ratio furthest.

Usage: python3 tunev1_integral.py [--repo ROOT] [--out out/tunev1_integral.json]
Exit status 0 only when every input matches its pinned sha256 and every control passes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

ANC = "2d-unfolding/minerva_paper_anc"
INPUTS = {
    "data": (f"{ANC}/data_result_ptpl_2D_minerva_inclusive_6GeV.txt",
             "02153e7af054a98254ddfc42cce65fc7520f95032c544dbc33555ac60376c2f3"),
    "tune": (f"{ANC}/model_ptpl_minerva_inclusive_6GeV_MINERvA_Tune_v1.txt",
             "222317522662b7001e8d4fcc155c1ec0b28b85f2cd868ab10206a7e7f6bf8240"),
    "bin_mapping": (f"{ANC}/bin_mapping.txt",
                    "d21a41eb746fea64e5c37a69b87bff93318e7997252686b8880e10b35bf4e12a"),
    "release_readme": (f"{ANC}/README",
                       "715fd56e53d61bf07565dac4195b1f7d71d2f6453ea014f19144d1965a6ffe2a"),
    "root_axis": ("docs/orchestration/state/ibu-chi2-20261123/edges/root_axis.out",
                  "8e74fe14d5878fda64a77db5f315505fedbd8015c263d5c054802d608874dd77"),
    "regenA4_projections": ("docs/orchestration/state/ibu-chi2-20261123/regenA4/out/a4b/e/compose_fig2_pubratio.json",
                            "bc7cd7ce80b9945312073b2a8a820b71c72838772a42a6a15fccbe0c32a67d40"),
    "model_comp_report": ("2d-unfolding/model_comp_report.txt",
                          "8e3a0bc3fbd58e5ae4aa4990278daf96acec3ffb3c43af12f52d579c767d0afc"),
}
N_REPORTED = 205
SIG_PAPER = 3.039e-38  # values.tex \sigTwoDpaper, the published integral from the release's ROOT histogram


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_table(path: Path) -> dict[tuple[int, int], str]:
    """(p|| bin, pT bin) -> the third column, kept as the printed string."""
    rows = path.read_text().splitlines()
    out = {}
    for line in rows[1:]:
        if line.strip():
            f = line.split(",")
            out[(int(f[0]), int(f[1]))] = f[2].strip()
    return out


def read_axes(root_axis: Path) -> tuple[list[float], list[float]]:
    """The published p|| and pT edges from the release histogram's axes."""
    pz = pt = None
    for line in root_axis.read_text().splitlines():
        if line.startswith("X p_{||}"):
            pz = json.loads(line[line.index("["):])
        elif line.startswith("Y p_{t}"):
            pt = json.loads(line[line.index("["):])
    if pz is None or pt is None:
        raise SystemExit("root_axis.out: axis lines not found")
    return pz, pt


def mapping_edges(bin_mapping: Path) -> tuple[list[float], list[float]]:
    """The two-decimal edges printed in bin_mapping.txt."""
    pz, pt = {}, {}
    for line in bin_mapping.read_text().splitlines()[1:]:
        if line.strip():
            _, b_pz, b_pt, z0, z1, t0, t1 = line.split(",")
            pz[int(b_pz)] = (float(z0), float(z1))
            pt[int(b_pt)] = (float(t0), float(t1))
    return ([pz[1][0]] + [pz[k][1] for k in sorted(pz)], [pt[1][0]] + [pt[k][1] for k in sorted(pt)])


def half_unit(s: str) -> float:
    """Half a unit in the last printed digit of s."""
    return float(Decimal(5) * Decimal(10) ** (Decimal(s).as_tuple().exponent - 1))


def ratios(data: dict, tune: dict, cells: list, pz: list[float], pt: list[float]) -> dict[str, float]:
    """The area-weighted ratio, its rounding extremes, the unweighted ratio and the data integral."""
    area = {c: (pz[c[0]] - pz[c[0] - 1]) * (pt[c[1]] - pt[c[1] - 1]) for c in cells}
    num = sum(float(tune[c]) * area[c] for c in cells)
    den = sum(float(data[c]) * area[c] for c in cells)
    dn = sum(half_unit(tune[c]) * area[c] for c in cells)
    dd = sum(half_unit(data[c]) * area[c] for c in cells)
    return {"area_weighted": num / den,
            "area_weighted_rounding_low": (num - dn) / (den + dd),
            "area_weighted_rounding_high": (num + dn) / (den - dd),
            "unweighted": sum(float(tune[c]) for c in cells) / sum(float(data[c]) for c in cells),
            "data_integral": den, "tune_integral": num}


def projection_check(proj: dict) -> dict[str, dict[str, float]]:
    """Our prior / published and OmniFold / published from each regenA4 projection, with and without widths."""
    out = {}
    for name, p in sorted(proj.items()):
        w = [b - a for a, b in zip(p["edges"], p["edges"][1:])]
        integ = {k: sum(x * dw for x, dw in zip(p[k], w)) for k in ("prior", "published", "omnifold")}
        out[name] = {"prior_over_published_width_weighted": integ["prior"] / integ["published"],
                     "omnifold_over_published_width_weighted": integ["omnifold"] / integ["published"],
                     "prior_over_published_unweighted": sum(p["prior"]) / sum(p["published"])}
    return out


def compute(repo: Path) -> tuple[dict, bool]:
    shas = {k: sha256(repo / p) for k, (p, _) in INPUTS.items()}
    inputs_ok = all(shas[k] == want for k, (_, want) in INPUTS.items())
    data = read_table(repo / INPUTS["data"][0])
    tune = read_table(repo / INPUTS["tune"][0])
    cells = sorted(c for c, v in data.items() if float(v) != 0.0)  # "exactly 0.00E+00 are unreported bins"
    pz, pt = read_axes(repo / INPUTS["root_axis"][0])
    pz_m, pt_m = mapping_edges(repo / INPUTS["bin_mapping"][0])
    published = ratios(data, tune, cells, pz, pt)
    two_dp = ratios(data, tune, cells, pz_m, pt_m)
    proj = projection_check(json.loads((repo / INPUTS["regenA4_projections"][0]).read_text()))
    report = (repo / INPUTS["model_comp_report"][0]).read_text()
    report_line = [ln for ln in report.splitlines() if ln.startswith("model MINERvA_Tune_v1: sigma_tot/data = ")]
    report_value = float(report_line[0].split("= ")[1]) if len(report_line) == 1 else float("nan")
    readme = (repo / INPUTS["release_readme"][0]).read_text().splitlines()
    controls = {
        "inputs_pinned": inputs_ok,
        "n_reported_205": len(cells) == N_REPORTED,
        "tune_nonzero_on_every_reported_cell": all(float(tune[c]) != 0.0 for c in cells),
        "tables_on_the_same_224_cells": set(data) == set(tune) and len(data) == 224,
        "release_readme_says_densities": "divided by bin areas" in readme[9],
        "pz_edges_agree": pz == pz_m,
        "pt_edges_differ_only_at_0.075_0.325_0.475": [i for i, (a, b) in enumerate(zip(pt, pt_m)) if a != b] == [1, 4, 6],
        # the published integral from these tables reproduces \sigTwoDpaper (3.039e-38) at its printed 4 figures
        "data_integral_reproduces_sigTwoDpaper": abs(published["data_integral"] - SIG_PAPER) <= 0.0005e-38,
        # the unweighted ratio from the tables reproduces the report's 0.9124 to the tables' 3-figure precision
        "unweighted_reproduces_model_comp_report": abs(published["unweighted"] - report_value) < 0.001,
        "projections_agree_with_each_other": abs(proj["MEFHC_5iter_xsec_proj_pt"]["prior_over_published_width_weighted"]
                                                 - proj["MEFHC_5iter_xsec_proj_pz"]["prior_over_published_width_weighted"]) < 1e-12,
    }
    out = {"inputs": {k: {"path": INPUTS[k][0], "sha256": shas[k]} for k in INPUTS},
           "n_reported": len(cells),
           "published_edges": {"pz": pz, "pt": pt},
           "tune_over_published": {"published_pt_edges": published, "bin_mapping_two_decimal_edges": two_dp},
           "model_comp_report_unweighted": report_value,
           "regenA4_projections": proj,
           "controls": controls,
           "reading": "PASS" if all(controls.values()) else "FAIL"}
    return out, all(controls.values())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[5])
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "out" / "tunev1_integral.json")
    args = ap.parse_args()
    out, ok = compute(args.repo)
    args.out.write_text(json.dumps(out, indent=1) + "\n")
    t = out["tune_over_published"]["published_pt_edges"]
    print(f"reported cells: {out['n_reported']}")
    print(f"Tune v1 / published, area-weighted, published edges: {t['area_weighted']:.4f} "
          f"(rounding extremes {t['area_weighted_rounding_low']:.4f}-{t['area_weighted_rounding_high']:.4f})")
    print(f"Tune v1 / published, area-weighted, bin_mapping edges: "
          f"{out['tune_over_published']['bin_mapping_two_decimal_edges']['area_weighted']:.4f}")
    print(f"Tune v1 / published, unweighted: {t['unweighted']:.4f} (model_comp_report.txt {out['model_comp_report_unweighted']})")
    print(f"published integral from the tables: {t['data_integral']:.4e} (sigTwoDpaper {SIG_PAPER:.3e})")
    for name, p in out["regenA4_projections"].items():
        print(f"regenA4 {name}: prior/published {p['prior_over_published_width_weighted']:.4f} width-weighted, "
              f"{p['prior_over_published_unweighted']:.4f} unweighted; OmniFold/published "
              f"{p['omnifold_over_published_width_weighted']:.4f}")
    for k, v in out["controls"].items():
        print(f"  {'ok ' if v else 'FAIL'} {k}")
    print(f"TUNEV1-INTEGRAL :: {out['reading']}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
