#!/usr/bin/env python3
"""The audit's key numbers for version 1 and version 2 side by side, and the ratios that the report quotes. Reads four committed readouts.

    python3 -I -B compare_with_v1.py V1_AUDIT V1_5B V2_AUDIT V2_5B
"""
import json
import sys

A1, B1, A2, B2 = (json.load(open(p)) for p in sys.argv[1:])
PER = ("PA", "PB", "PC")


def facts(a, b):
    i1, i2, i3, i4 = (a[k] for k in ("item1_overlap", "item2_stability", "item3_5a_vs_5b", "item4_rank_two"))
    c = i1["identification"]["candidates"]
    top = max(c, key=lambda x: min(x["PB"]["E"], x["PC"]["E"]))
    pair = i1["identification"]["best_pair_in_DR"]
    lam = i1["OV"]["all"]["lambda"]
    pat = i1["OV_pattern"]["all"]["lambda"]
    s = i1["noise_vs_stat"]["floor_over_stat_sigma_summary"]
    m = sorted(100 * x for x in i2["replica_median_sigma"])
    ts = i2["replica_trace_share"]
    jk = i2["jackknife"]
    flux = {x["candidate"]: x for x in c}["band:Flux#1"]
    yield "O: largest min(E_PB, E_PC)", f"{min(top['PB']['E'], top['PC']['E']):.3f} (`{top['candidate']}`)"
    yield "O: that candidate's amplitudes, PB and PC", f"{top['PB']['a'][0]:+.1f}σ, {top['PC']['a'][0]:+.1f}σ"
    yield "candidates with E ≥ 0.5 in PB or PC", ", ".join(f"`{x['candidate']}`" for x in c if max(x["PB"]["E"], x["PC"]["E"]) >= .5) or "none"
    yield "largest E in PB; in PC", "; ".join(f"{max(x[X]['E'] for x in c):.3f} (`{max(c, key=lambda x: x[X]['E'])['candidate']}`)" for X in ("PB", "PC"))
    yield "N: s_med", f"{i2['s_med']:.4f}"
    yield "R: median R_k (range)", f"{i4['plane_retention_median']:.4f} ({min(i4['plane_retention']):.4f}–{max(i4['plane_retention']):.4f})"
    yield "median σ of the block", f"{100 * b['C_PL5D']['sigma_rel_summary']['median']:.3f}%"
    yield "median σ of the ten replica blocks", f"{m[0]:.3f}%–{m[-1]:.3f}%"
    yield "block's trace share of M + P", f"{b['C_PL5D']['trace_share']:.4f}"
    yield "replica blocks' trace share: range, mean", f"{min(ts):.4f}–{max(ts):.4f}, {sum(ts) / len(ts):.4f}"
    yield "noise E[χ²_M] (SE): PB/PA, PC/PA, PC/PB", ", ".join(f"{jk['expected_chi2_M'][k]:.3f} ({jk['expected_chi2_M_se'][k]:.3f})" for k in ("dr_PB/PA", "dr_PC/PA", "dr_PC/PB"))
    yield "noise-dominated cells", ", ".join(i2["noise_dominated_cells"])
    yield "their σ(floor)/σ(P)", ", ".join(f"{i2['floor_sigma_over_P_sigma'][a['cells'].index(k)]:.3f}" for k in i2["noise_dominated_cells"])
    yield "largest σ(floor)/σ(P) in the other cells", max(f"{x:.3f} ({k})" for k, x in zip(a["cells"], i2["floor_sigma_over_P_sigma"]) if k not in i2["noise_dominated_cells"])
    yield "√diag(mean P^(k))/σ(P) − 1 outside them", (lambda v: f"{100 * min(v):+.1f}% to {100 * max(v):+.1f}%")([x for k, x in zip(a["cells"], i2["mean_block_sigma_over_P_sigma_minus_1"]) if k not in i2["noise_dominated_cells"]])
    d = i2["debiased"]["sigma_over_P_sigma"]
    yield "debiased σ / σ(P)", f"{min(d):.4f}–{max(d):.4f}"
    yield "floor σ / C_stat σ: median (range)", f"{s['median']:.3f} ({s['min']:.3f}–{s['max']:.3f})"
    yield "floor's share of tr P", f"{100 * i1['noise_vs_stat']['floor_trace_share_of_P']:.2f}%"
    yield "mean offset PB: 5B, 5A", f"{100 * i3['periods']['PB']['mean_offset']['5B']:+.3f}%, {100 * i3['periods']['PB']['mean_offset']['5A']:+.3f}%"
    yield "mean offset PC: 5B, 5A", f"{100 * i3['periods']['PC']['mean_offset']['5B']:+.3f}%, {100 * i3['periods']['PC']['mean_offset']['5A']:+.3f}%"
    yield "uniform share: 5B, 5A", f"{i3['uniform_share']['5B']:.3f}, {i3['uniform_share']['5A']:.3f}"
    yield "pattern part's trace, 5B over 5A", f"{i3['trace_uniform_removed']['5B'] / i3['trace_uniform_removed']['5A']:.2f}"
    yield "pattern correlation 5B with 5A: PA, PB, PC", ", ".join(f"{i3['periods'][X]['pattern_correlation']:.3f}" for X in PER)
    yield "Σ(Δ/σ_comb)² over 16 cells: PA, PB, PC", ", ".join(f"{i3['periods'][X]['difference_chi2_combined_diagonal']:.1f}" for X in PER)
    yield "best pair in DR", " + ".join(f"`{x}`" for x in pair["candidates"])
    yield "its E: PA, PB, PC", ", ".join(f"{pair[X]['E']:.3f}" for X in PER)
    yield "its residual χ²: PA, PB, PC (95% quantile of χ²₁₄ is 23.685)", ", ".join(f"{pair[X]['chi2_res']:.1f}" for X in PER)
    yield "its largest \\|a\\|", f"{max(abs(x) for X in PER for x in pair[X]['a']):.2f}"
    yield "OV of flux on P; on P's pattern part", f"{i1['OV']['flux']['OV']:.3f}; {i1['OV_pattern']['flux']['OV']:.3f}"
    yield "best flux mode's E: PA, PB, PC", ", ".join(f"{flux[X]['E']:.3f}" for X in PER)
    yield "flux variance along P's first mode, over its λ", f"{i1['OV']['flux']['b'][0] / lam[0]:.2f}"
    yield "P's λ₂ over tr P", f"{100 * lam[1] / sum(lam):.2f}%"
    yield "pattern part's λ", f"{pat[0]:.3e}, {pat[1]:.3e}"
    yield "principal angles, planes of 5A and 5B", ", ".join(f"{x:.1f}°" for x in i3["planes"]["principal_angles_deg"])
    ang = i4["replica_principal_angles_deg"]
    yield "principal angles to the replica planes: first, second", "; ".join(f"{min(x[k] for x in ang):.1f}–{max(x[k] for x in ang):.1f}°" for k in (0, 1))
    yield "whitened eigenvalues λ̃", ", ".join(f"{x:.4f}" for x in i4["whitened_eigenvalues"])
    yield "largest possible χ² fall", f"{100 * i4['largest_chi2_fall_fraction']:.2f}%"
    yield "ν_eff; 68% interval on σ_true/σ̂", f"{i2['three_periods']['nu_eff']:.4f}; [{i2['three_periods']['sigma_ratio_68'][0]:.4f}, {i2['three_periods']['sigma_ratio_68'][1]:.4f}]"


print("| | version 1 | version 2 (PRELIMINARY) |\n|---|---|---|")
for (k, x), (k2, y) in zip(facts(A1, B1), facts(A2, B2), strict=True):
    assert k == k2
    print(f"| {k} | {x} | {y} |")
same = {n: a["stop_condition"]["thresholds"] for n, a in (("v1", A1), ("v2", A2))}
assert same["v1"] == same["v2"]
print("\nThe four thresholds are equal in both readouts.")
