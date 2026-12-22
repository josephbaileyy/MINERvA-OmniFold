#!/usr/bin/env python3
r"""The version-2 projected-result values of the note: the \fvval{vp-...} keys, from the projection's readouts.

    python3 make_values_projection.py --self-test
    python3 make_values_projection.py --keys FILE [FILE ...]     the vp- keys these sources print that no rule here makes

Readouts (nd-unfolding/v2_projection.py and v2_projection_compare.py, DECLARATION V2-PROJ rev 2, sha256 b73eef13...):
  projection.json   f_B, sigma, sigma_by_block, the correlation and the prior, per binning
  agreement.json    section 6: the summed result against the separate 2D result
  comparison.json   section 5: MINERvA's result, the low-recoil result, the share below 0.8 GeV, the muon quadrants
  figures.json      nd-unfolding/v2_note_figures.py: the 2p2h numbers. Without this file they are not made
All must carry status PRELIMINARY, their schema, and one controls.json between them.

``values`` returns {key: text}. It refuses (AssertionError) when a sentence of the note would be false as worded: two numbers
that no longer point the same way, or a trend that is not one. A key it cannot make is left out, and \fvval stops the build at
an unknown key, so nothing is printed in its place. ``CHOICES`` holds the passages that a person picks, not a number.

make_values_fived16.py does not call this file yet. No pin of a real readout is here: they are added, with their sha256, once
the readouts are on main. CANNOT AUTHORIZE: a projected number, a statement of agreement, coverage.
"""
from __future__ import annotations

import json
import math
import re
import statistics
import sys
from pathlib import Path

PT = [0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]            # MINERvA's edges
PZ = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0]
EAV = [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0]
Q3 = [0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0]
W = [0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0]
VIEWS = ("M205", "P-pT", "P-pz", "TOT", "P-Eav", "P-q3", "P-W", "J-Eav-q3", "J-Eav-W", "LR")
# the budget table's rows: the note's key for each of the projection's uncertainty groups, with the words for the largest
GROUPS = {"flux": ("flux", "the flux"), "interaction": ("model", "the interaction model"), "detector": ("detector", "the detector response"),
          "lateral": ("muon", "the muon kinematics"), "normalization": ("norm", "the normalization"), "stat": ("stat", "the statistics"),
          "C_model": ("prior", "the starting shape"), "C_resp": ("resp", "the energy response"), "C_PL5D": ("runs", "the run periods"),
          "inflation": ("scale", "the scaling")}
# our flux integral over the one Ref. [7] quotes; bound by check_sec4_receipts.py's N2 record (1.2% below, READINGS.md:29)
OURS_OVER_REF7_FLUX = None
# passages a person picks: tier3-design's wording (NOTE-2D-WORDING.md 117183a0). None leaves the key unmade
CHOICES = {"vp-PASSAGE-closer-to-truth": None, "vp-PASSAGE-summed-closure": None}


# "Neighboring bins are strongly correlated" (tier3-design's rule, 2026-12-22, fixed before any version-2 correlation existed):
# a hadronic binning counts if the median correlation between filled bins that share an edge is at least 0.7
STRONG = 0.7
HADRONIC = {"P-Eav": ((7,), r"$E_{\mathrm{avail}}$"), "P-q3": ((7,), "$q_3$"), "P-W": ((6,), "$W$"),
            "J-Eav-q3": ((7, 7), r"$(E_{\mathrm{avail}},q_3)$"), "J-Eav-W": ((7, 6), r"$(E_{\mathrm{avail}},W)$")}


def up(x: float, n: int) -> str:
    """x rounded up at n decimals, for "within" and "at most"."""
    return f"{math.ceil(round(x * 10 ** n, 9)) / 10 ** n:.{n}f}"


def power(x: float) -> str:
    m, e = f"{x:.3e}".split("e")
    return rf"{m}\times10^{{{int(e)}}}"


# bins with fewer than 100 simulated events, {bin: events}, from ens-build's run-139/bin-counts.json (PR 2659). The note calls their
# values poorly determined (tier3-design, 2026-12-22, before any version-2 projected value). So the q3 sentence neither quotes one nor
# rests on one, and a muon bin that is named says so. No other view has any; the smallest (E_avail, W) bin has 1,227
THIN = {"J-Eav-q3": {14: 39, 22: 87, 31: 36}, "M205": {216: 29}}


def neighbors(views: dict) -> dict:
    """The sentence on correlations, and the five medians, which are recorded whatever they are."""
    v, strong = {}, []
    for name, (shape, words) in HADRONIC.items():
        cells, C = views[name]["cells"], views[name]["correlation"]
        assert len(C) == len(cells) and all(len(r) == len(cells) and abs(r[i] - 1) < 1e-9 for i, r in enumerate(C)), f"{name}: the correlation matrix"
        at = [divmod(c, shape[1]) if len(shape) == 2 else (0, c) for c in cells]
        x = [C[i][j] for i in range(len(at)) for j in range(i) if abs(at[i][0] - at[j][0]) + abs(at[i][1] - at[j][1]) == 1]
        med = statistics.median(x)
        assert abs(med - views[name]["neighbours"]["median"]) < 1e-9, f"{name}: the readout's own median correlation is another one"
        v[f"vp-neighbor-median-{name}"] = f"{med:.3f}"
        if med >= STRONG:
            strong.append(words)
    head = "Neighboring bins are strongly correlated"
    if len(strong) == len(HADRONIC):
        text = head + "."
    elif strong:
        text = f"{head} in " + (strong[0] if len(strong) == 1 else ", ".join(strong[:-1]) + " and " + strong[-1]) + "."
    else:
        text = ""
    return {**v, "vp-PASSAGE-neighbor-correlation": text}


def interval(name: str, lo: float, hi: float, unit: str) -> str:
    """A bin as the note writes it: open below at a zero edge, open above at the last edge of 100."""
    if lo == 0:
        return rf"{name}<{hi:g}~\mathrm{{{unit}}}"
    if hi == 100:
        return rf"{name}\geq{lo:g}~\mathrm{{{unit}}}"
    return rf"{lo:g}\leq {name}<{hi:g}~\mathrm{{{unit}}}"


def check(proj: dict, agr: dict, comp: dict) -> None:
    for d, schema in ((proj, "v2-projection/1"), (agr, "v2-projection-agreement/1"), (comp, "v2-projection-comparison/1")):
        assert d.get("schema") == schema and d.get("status") == "PRELIMINARY", f"not a {schema} readout"
    assert proj["definition"] == "139", "not the 139.57 MeV definition"
    assert agr["controls_sha256"] == comp["controls_sha256"], "the two comparisons are not of one projection"
    assert sorted(proj["views"]) == sorted(VIEWS), "the binnings are not the declared ones"
    for name, v in proj["views"].items():
        n = len(v["cells"])
        assert n and all(len(v[k]) == n for k in ("f_B", "sigma")) and all(x > 0 for x in (*v["f_B"], *v["sigma"])), name
    m = proj["views"]["M205"]
    assert m["cells"] == agr["cells"] == comp["cells"] and len(m["cells"]) == 205, "the muon bins are not the 205"
    for name, n in (("P-pT", 14), ("P-pz", 16), ("TOT", 1), ("LR", 2), ("P-Eav", 7)):
        assert proj["views"][name]["cells"] == list(range(n)), f"{name}: a bin is blank"
    # the two files describe the same projection: MINERvA's total comes out the same from both sides
    assert abs(sum(m["f_B"]) / proj["views"]["TOT"]["f_B"][0] - 1) < 1e-9, "the 205 bins do not sum to the total"
    d = [abs(x) for x in agr["difference_over_sigma"]]
    assert (sum(x > 1 for x in d), sum(x > 2 for x in d)) == (agr["n_over_1_sigma"], agr["n_over_2_sigma"]), "the bin counts"
    want = {"a": abs(agr["integral_difference"]) <= 0.005, "b": agr["n_over_1_sigma"] <= 10, "c": agr["n_over_2_sigma"] == 0}
    assert agr["holds"] == want and agr["agree"] == all(want.values()), "the verdict does not follow from its three numbers"


def agreement_passage(agr: dict) -> str:
    """tier3-design's two passages. The declared limits decide which one, on the unrounded numbers."""
    i = f"{100 * abs(agr['integral_difference']):.2f}"
    assert (float(i) <= 0.5) == agr["holds"]["a"], "the rounded integral difference reads on the other side of its limit"
    n1, n2 = agr["n_over_1_sigma"], agr["n_over_2_sigma"]
    head = "Summed over the hadronic observables, the five-observable result "
    nums = rf"The integrals differ by ${i}\%$ (limit $0.5\%$), ${n1}$ of the 205 bins differ by more than the summed result's uncertainty (limit 10), "
    if agr["agree"]:
        return (head + "agrees with the separate 2D unfolding within limits we set in advance. " + nums + "and none by more than twice it. "
                r"We set these limits before computing this result, but after seeing how the two compared in the \SI{135}{MeV} version.")
    d = agr["difference_over_sigma"]
    top = sorted((k for k in range(len(d)) if abs(d[k]) > 1), key=lambda k: -abs(d[k]))[:3]      # tier3-design's rule, 2026-12-22
    where = []
    for k in sorted(top, key=lambda k: agr["cells"][k]):
        a, b = divmod(agr["cells"][k], 16)
        where.append(rf"${PT[a]:g}\leq p_T<{PT[a + 1]:g}$, ${PZ[b]:g}\leq p_\parallel<{PZ[b + 1]:g}~\mathrm{{GeV}}/c$"
                     + (f", a bin with only {THIN['M205'][agr['cells'][k]]} simulated events" if agr["cells"][k] in THIN["M205"] else ""))
    places = where[0] if len(where) == 1 else "; ".join(where[:-1]) + "; and " + where[-1] if where else ""
    verb = "difference, in units of the summed result's uncertainty, is" if len(where) == 1 else "differences, in units of the summed result's uncertainty, are"
    largest = rf"The largest {verb} at {places} (Fig.~\ref{{fig:muon-four-way}}). " if where else ""
    return (head + "differs from the separate 2D unfolding by more than the limits we set in advance. " + nums
            + rf"and ${n2}$ by more than twice it (limit none). " + largest + r"The two unfoldings use the same data, flux and detector model, so the difference comes from "
            "how the unfolding is done, and the quoted uncertainty does not include it. We set these limits before computing this result, "
            r"but after seeing how the two compared in the \SI{135}{MeV} version.")


def shape_passage(s: dict) -> str:
    tail = "The two results share data and much of the flux model, and their correlation is not known, so "
    if s["secondary"]["printed"] is True:
        return (rf"With ours it is ${s['secondary']['chi2_calibrated']:.0f}$, corrected for the finite number of statistical replicas. "
                + tail + "neither value is a probability.")
    assert "chi2_calibrated" not in s["secondary"], "a value that failed its test is in the readout"
    return ("We give no value with our own covariance, because the matrix is too close to singular for a stable one. " + tail
            + "this value is not a probability.")


def budget(m: dict) -> dict:
    """The table's two columns for each group and the total: the median of the binwise fractional uncertainties (%), and the
    square root of the trace in 1e-39 cm^2 per nucleon per (GeV/c)^2, so each integral is divided by its bin's area."""
    by = dict(m["sigma_by_block"])
    assert max(by.pop("seed")) == 0, "the training-seed term is not zero, and the table has no row for it"
    assert sorted(by) == sorted(GROUPS), f"the uncertainty groups changed: {sorted(set(by) ^ set(GROUPS))}"
    area = [(PT[c // 16 + 1] - PT[c // 16]) * (PZ[c % 16 + 1] - PZ[c % 16]) for c in m["cells"]]
    for j, s in enumerate(m["sigma"]):
        q = sum(by[g][j] ** 2 for g in by)
        assert abs(q / s ** 2 - 1) < 1e-9, "the groups do not add up to the total"
    v, med = {}, {}
    for key, sig in [*((GROUPS[g][0], by[g]) for g in GROUPS), ("total", m["sigma"])]:
        med[key] = 100 * statistics.median(a / b for a, b in zip(sig, m["f_B"]))
        v[f"vp-med-{key}"] = f"{med[key]:.2f}"
        v[f"vp-tr-{key}"] = f"{1e39 * math.sqrt(sum((a / w) ** 2 for a, w in zip(sig, area))):.3f}"
    lead = max((k for k in med if k != "total"), key=med.get)
    v["vp-med-lead"], v["vp-WORD-med-lead"] = v[f"vp-med-{lead}"], next(w for k, w in GROUPS.values() if k == lead)
    return v


def ratios(view: dict, shape: tuple) -> dict:
    """{grid cell: (ratio to the prior, our uncertainty of it, the excess)}; the readout's own ratios must be the same."""
    assert len(view["prior_tune_v1"]) == len(view["cells"]) and all(x > 0 for x in view["prior_tune_v1"])
    for a, own in (("f_B", "ratio_to_prior"), ("sigma", "ratio_to_prior_sigma")):
        assert all(abs(x / q / y - 1) < 1e-9 for x, q, y in zip(view[a], view["prior_tune_v1"], view[own], strict=True)), f"{own} is not {a} over the prior"
    return {divmod(c, shape[1]) if len(shape) == 2 else c: (f / p, s / p, f - p)
            for c, f, s, p in zip(view["cells"], view["f_B"], view["sigma"], view["prior_tune_v1"])}


def hadronic(views: dict) -> dict:
    """Sec. 5.2's ratios to the prior. The rows and bins are fixed here, before any number exists."""
    v = {}
    r = ratios(views["P-Eav"], (7,))
    v["vp-eav-r-first"], v["vp-eav-r-first-unc"] = f"{r[0][0]:.2f}", f"{r[0][1]:.2f}"
    for key, bins in (("mid", (2, 3)), ("high", (5, 6))):           # 0.2 to 0.8 GeV; above 1.5 GeV
        x = sorted(r[b][0] for b in bins)
        v[f"vp-eav-r-{key}-lo"], v[f"vp-eav-r-{key}-hi"] = f"{x[0]:.2f}", f"{x[1]:.2f}"
    assert r[0][0] - 1 > r[0][1] and all(r[b][0] - 1 > r[b][1] for b in (5, 6)), \
        "the note says the excess lies at both ends of the available-energy spectrum"
    ends, inner = [r[b][0] for b in (0, 5, 6)], [r[b][0] for b in (1, 2, 3, 4)]
    assert min(ends) > max(r[b][0] for b in (2, 3)), "a middle bin's ratio to the prior is as large as one at the ends"
    assert max(ends) > max(inner), "the largest ratio to the prior is not at an end of the available-energy spectrum"
    per_gev = [x / (EAV[c + 1] - EAV[c]) for c, x in zip(views["P-Eav"]["cells"], views["P-Eav"]["f_B"], strict=True)]
    assert per_gev.index(max(per_gev)) in (0, 1, 2), "the note says the spectrum peaks at low recoil (below 0.4 GeV, per GeV)"
    r = ratios(views["J-Eav-q3"], (7, 7))
    filled = [j for j in range(7) if (3, j) in r and 21 + j not in THIN["J-Eav-q3"]]     # 0.4 <= E_avail < 0.8 GeV
    row = [r[3, j] for j in filled]
    v["vp-q3-bin-low"] = interval("q_3", Q3[filled[0]], Q3[filled[0] + 1], "GeV") + "/c"
    x = [a[0] for a in row]
    rises, falls = all(a < b for a, b in zip(x, x[1:])), all(a > b for a, b in zip(x, x[1:]))
    assert len(x) >= 3, "fewer than three q3 bins to speak of a trend"
    # tier3-design's rule (2026-12-22, before any version-2 projected value): a trend is claimed only if every step goes the same way and the
    # last bin differs from the first by more than twice the uncertainty of that difference, correlation included. The factor is never printed
    at = [views["J-Eav-q3"]["cells"].index(21 + j) for j in (filled[0], filled[-1])]
    rho, a, b = views["J-Eav-q3"]["correlation"][at[0]][at[1]], row[0][1], row[-1][1]
    clear = abs(x[-1] - x[0]) > 2 * math.sqrt(max(0.0, a * a + b * b - 2 * rho * a * b))
    v["vp-q3-r-low"], v["vp-q3-r-low-unc"] = f"{x[0]:.2f}", f"{row[0][1]:.2f}"
    v["vp-WORD-q3-trend"] = "and rises from there" if rises and clear else "and falls from there" if falls and clear else "with no clear trend"
    r = ratios(views["J-Eav-W"], (7, 6))
    excess = [sum(r[i, j][2] for i in range(3) if (i, j) in r) for j in range(6)]
    j = max(range(6), key=lambda k: excess[k])                        # the W bin that holds most of the excess below 0.4 GeV
    assert excess[j] > 0.5 * sum(x for x in excess if x > 0), "no single W bin holds most of the low-recoil excess"
    x = [r[i, j][0] for i in range(3) if (i, j) in r]
    v["vp-w-range-low"], v["vp-w-r-lo"], v["vp-w-r-hi"] = interval("W", W[j], W[j + 1], "GeV"), f"{min(x):.2f}", f"{max(x):.2f}"
    i, j = max((c for c in r if c[0] in (5, 6)), key=lambda c: r[c][0])
    v["vp-w-range-max"], v["vp-w-r-max"], v["vp-w-r-max-unc"] = interval("W", W[j], W[j + 1], "GeV"), f"{r[i, j][0]:.2f}", f"{r[i, j][1]:.2f}"
    return v


def two_p_two_h(figs: dict, proj: dict, agr: dict) -> dict:
    """The 2p2h sentences of Sec. 5.2 and the caption of fig:modedecomp, from the figures.json of nd-unfolding/v2_note_figures.py.
    Every number is worked out again from its three spectra. If the sentences do not hold, nothing is made and the build stops."""
    assert (figs.get("schema"), figs.get("what"), figs.get("status")) == ("v2-note-figures/1", "projected", "PRELIMINARY"), "not a real figures.json"
    assert figs["inputs_sha256"]["projection/controls.json"] == agr["controls_sha256"], "the figures were drawn from another projection"
    d = figs["two_p_two_h"]
    low, ours, cv, tot = d["below_0.4_GeV"], d["ours"], d["genie"], d["genie_mec"]
    assert ours == proj["views"]["P-Eav"]["f_B"] and len(cv) == len(tot) == 7, "the 2p2h figure's result is not the readout's E_avail spectrum"
    assert low["sentences_hold"] is True and low["why_not"] == [], "the 2p2h sentences do not hold: " + "; ".join(low["why_not"] or ["no reason given"])
    gap = [100 * (a / b - 1) for a, b in zip(ours[:3], cv)]
    left = [100 * (a / b - 1) for a, b in zip(ours[:3], tot)]
    share, k = 100 * (sum(tot[:3]) - sum(cv[:3])) / (sum(ours[:3]) - sum(cv[:3])), left.index(max(left))
    assert min(gap) > 0 and 0 < share < 100 and left[k] > 0, "the 2p2h sentences do not hold on the spectra themselves"
    rest = 100 * ours[6] / sum(ours)
    top = low["largest_remaining_gap"]
    assert top["bin_edges_GeV"] == EAV[k:k + 2] and all(abs(a - b) < 1e-7 for a, b in (
        (low["smallest_excess_percent"], min(gap)), (low["largest_excess_percent"], max(gap)), (low["share_closed_percent"], share),
        (top["percent"], left[k]), (d["share_of_ours_in_3_to_100_GeV_percent"], rest))), "a 2p2h number is not what its spectra give"
    return {"vp-mec-gap-lo": f"{min(gap):.1f}", "vp-mec-gap-hi": f"{max(gap):.1f}", "vp-mec-share": f"{share:.0f}",
            "vp-WORD-mec-share": "about half" if 45 <= share <= 55 else rf"about ${share:.0f}\%$",
            "vp-mec-gap-bin": interval(r"E_{\mathrm{avail}}", EAV[k], EAV[k + 1], "GeV"), "vp-mec-overflow": f"{rest:.1f}"}


def values(proj: dict, agr: dict, comp: dict, choices: dict = CHOICES, flux_ratio: float | None = OURS_OVER_REF7_FLUX,
           figs: dict | None = None) -> dict:
    check(proj, agr, comp)
    views, v = proj["views"], {}
    tot, m = views["TOT"], comp["with_minerva_M205"]
    f, s, prior, ratio = tot["f_B"][0], tot["sigma"][0], tot["prior_tune_v1"][0], m["integral_ratio"]
    v["vp-int"], v["vp-int-unc"] = power(f), f"{100 * s / f:.2f}"
    v["vp-int-dpct"], v["vp-int-dpct-within"] = f"{100 * abs(ratio - 1):.1f}", up(100 * abs(ratio - 1), 1)
    if flux_ratio is not None:
        v["vp-int-ratio-fluxcorr"] = f"{ratio * flux_ratio:.3f}"
    assert f > prior and f / ratio > prior, "the note says both results exceed the prior"
    v["vp-over-prior-pct"], v["vp-pub-over-prior-pct"] = f"{100 * (f / prior - 1):.1f}", f"{100 * (f / ratio / prior - 1):.1f}"
    # the projections: the edge bins are the lowest and highest pT and the two highest p-parallel, as in the 135 MeV version
    one = comp["with_minerva_1D"]
    pt, pz = ([abs(x - 1) for x in one[k]["ratio"]] for k in ("P-pT", "P-pz"))
    inner, edge = max(pt[1:-1] + pz[:-2]), max(pt[0], pt[-1], *pz[-2:])
    assert (len(pt), len(pz)) == (14, 16) and edge > inner, "an inner bin differs from Ref. [7] by more than the edge bins do"
    v["vp-proj-peak-max"], v["vp-proj-edge-max"] = up(100 * inner, 1), up(100 * edge, 1)
    assert one["closer_of_30"] == one["P-pT"]["closer_to_minerva_than_to_the_prior"] + one["P-pz"]["closer_to_minerva_than_to_the_prior"] <= 30
    v["vp-slices-closer"] = str(one["closer_of_30"])
    v["vp-bins10"] = f"{100 * m['share_within_10_percent']:.0f}"
    p = m["difference_over_minerva_sigma"]
    v["vp-pull-mean"], v["vp-pull-sd"] = f"{p['mean']:.2f}", f"{p['spread']:.2f}"
    assert m["distance_per_bin"]["bins"] == 205
    v["vp-dist-pub"] = f"{m['distance_per_bin']['value']:.2f}"
    shape = comp["shape_only"]
    assert (shape["bins"], shape["ndf"], shape["primary"]["covariance"]) == (len(views["M205"]["cells"]), shape["bins"] - 1, "MINERvA's"), "the degrees of freedom"
    v["vp-shape-ndf"] = str(shape["ndf"])
    v["vp-shape-chi2-pub"] = f"{shape['primary']['chi2']:.0f}"
    v["vp-PASSAGE-shape-ours"], v["vp-PASSAGE-agreement"] = shape_passage(shape), agreement_passage(agr)
    lr = comp["with_low_recoil"]
    assert lr["cells"] == [0, 1] and len({x > 1 for x in lr["ratio"]}) == 1, "the two low-recoil bins lie on different sides"
    for k, x, u, w in zip(("lo", "hi"), lr["ratio"], lr["sigma_ours"], lr["sigma_minerva"]):      # both are over MINERvA's value
        v[f"vp-asc-{k}"], v[f"vp-asc-{k}-unc"], v[f"vp-asc-{k}-ref"] = f"{100 * abs(x - 1):.1f}", f"{100 * u:.1f}", f"{100 * w:.1f}"
    v["vp-WORD-asc-higher-lower"] = "higher" if lr["ratio"][0] > 1 else "lower"
    e, pe = comp["share_of_E_avail_below_0.8"], views["P-Eav"]["f_B"]
    assert abs(sum(pe[:4]) / sum(pe) / e["share"] - 1) < 1e-9, "the share below 0.8 GeV is not the spectrum's"
    v["vp-eav-below08"], v["vp-eav-below08-unc"] = f"{100 * e['share']:.1f}", f"{100 * e['sigma']:.1f}"
    q = comp["muon_quadrants"]
    assert len(q) == 4
    v["vp-quad-pub-max"] = up(100 * max(abs(x["difference"]) for x in q.values()), 1)
    v.update(budget(views["M205"]))
    label = re.fullmatch(r"positive control: (PASS|FAIL|NOT_POWERED)", proj["notes"]["C_model"])
    assert label, "the starting-shape term has no control label"
    v["vp-prior-control"] = {"PASS": "passed", "FAIL": "failed", "NOT_POWERED": "had too little power to decide"}[label[1]]
    v.update(neighbors(views))
    v.update(hadronic(views))
    if figs is not None:
        v.update(two_p_two_h(figs, proj, agr))
    assert set(choices) == set(CHOICES)
    v.update({k: t for k, t in choices.items() if t is not None})
    return v


def missing(sources: list[str], v: dict) -> list[str]:
    used = {k for s in sources for k in re.findall(r"\\fvval\{(vp-[A-Za-z0-9-]+)\}", s)}
    return sorted(used - set(v))


# ------------------------------------------------------------------------------------------------- made-up readouts

def made_up() -> tuple[dict, dict, dict]:
    """Three readouts in the programs' format, with invented numbers. None is a measurement."""
    first = [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 5, 8]
    cells = [16 * i + j for i, a in enumerate(first) for j in range(a, 16)]

    def view(cells, f, rel=0.05, prior=None):
        d = {"cells": list(cells), "f_B": list(f), "sigma": [rel * x for x in f]}
        n = len(d["cells"])
        d["correlation"] = [[0.8 ** abs(i - j) for j in range(n)] for i in range(n)] if n < 50 else None
        d["neighbours"] = {"median": 0.8}
        return {**d, **({"prior_tune_v1": list(prior), "ratio_to_prior": [a / b for a, b in zip(f, prior)],
                         "ratio_to_prior_sigma": [rel * a / b for a, b in zip(f, prior)]} if prior is not None else {})}
    f = [3.0e-38 / 205 * (1 + (k % 7 - 3) / 10) for k in range(205)]
    t = sum(f)
    m = view(cells, f, prior=[x / 1.1 for x in f])
    share = [0.6, 0.4, 0.3, 0.3, 0.3, 0.3, 0.2, 0.2, 0.1]
    share.append(math.sqrt(1 - sum(x * x for x in share)))
    m["sigma_by_block"] = {**{g: [a * s for s in m["sigma"]] for g, a in zip(GROUPS, share)}, "seed": [0.0] * 205}
    eav = [t * x for x in (0.15, 0.1, 0.1, 0.15, 0.15, 0.15, 0.2)]
    q3 = view(range(49), [t / 49] * 49, prior=[t / 49 / (0.7 + 0.1 * (c % 7)) for c in range(49)])
    w = view(range(42), [t / 42] * 42, prior=[t / 42 / (1.3 if c % 6 == 0 else 1.01) for c in range(42)])
    views = {"M205": m, "P-pT": view(range(14), [t / 14] * 14), "P-pz": view(range(16), [t / 16] * 16), "TOT": view([0], [t], prior=[t / 1.1]),
             "P-Eav": view(range(7), eav, prior=[x / r for x, r in zip(eav, (1.2, 1.1, 1.05, 1.0, 1.1, 1.15, 1.25))]),
             "P-q3": view(range(7), [t / 7] * 7), "P-W": view(range(6), [t / 6] * 6), "J-Eav-q3": q3, "J-Eav-W": w, "LR": view([0, 1], [t / 9, t / 8])}
    views["J-Eav-q3"]["neighbours"]["median"], views["J-Eav-W"]["neighbours"]["median"] = (0.8 + 0.8 ** 7) / 2, 0.8 ** 6     # 42 and 42 pairs; 35 and 36
    proj = {"schema": "v2-projection/1", "status": "PRELIMINARY", "definition": "139", "views": views, "notes": {"C_model": "positive control: PASS"}}
    d = [0.4] * 205
    agr = {"schema": "v2-projection-agreement/1", "status": "PRELIMINARY", "controls_sha256": "c", "cells": cells, "integral_difference": 0.003,
           "difference_over_sigma": d, "n_over_1_sigma": 0, "n_over_2_sigma": 0, "holds": {"a": True, "b": True, "c": True}, "agree": True}
    one = {k: {"ratio": [first] + [1.01] * (n - 2) + [1.04], "closer_to_minerva_than_to_the_prior": n - 1} for k, n, first in (("P-pT", 14, 1.07), ("P-pz", 16, 1.04))}     # P-pz's first bin is an inner one
    comp = {"schema": "v2-projection-comparison/1", "status": "PRELIMINARY", "controls_sha256": "c", "cells": cells,
            "with_minerva_M205": {"integral_ratio": 1.0101, "share_within_10_percent": 0.95, "distance_per_bin": {"value": 2.345, "bins": 205},
                                  "difference_over_minerva_sigma": {"mean": 0.123, "spread": 0.456}},
            "shape_only": {"bins": 205, "ndf": 204, "primary": {"covariance": "MINERvA's", "chi2": 432.1}, "secondary": {"printed": False}},
            "with_minerva_1D": {**one, "closer_of_30": 28},
            "with_low_recoil": {"cells": [0, 1], "ratio": [1.08, 1.05], "sigma_ours": [0.06, 0.05], "sigma_minerva": [0.07, 0.04]},
            "share_of_E_avail_below_0.8": {"share": 0.5, "sigma": 0.012},
            "muon_quadrants": {str(k): {"difference": x} for k, x in enumerate((0.021, -0.011, 0.004, 0.002))}}
    return proj, agr, comp


def made_up_figures(proj: dict, below=(1.25, 1.2, 1.1), closed: float = 0.5) -> dict:
    """A figures.json for that made-up projection: ours over GENIE below 0.4 GeV, and the part of each bin's gap that 2p2h closes."""
    ours = list(proj["views"]["P-Eav"]["f_B"])
    cv = [x / q for x, q in zip(ours, (*below, 1.05, 1.0, 1.0, 1.0))]
    tot = [c + closed * (x - c) for c, x in zip(cv, ours)]
    gap, left = ([100 * (a / b - 1) for a, b in zip(ours[:3], y)] for y in (cv, tot))
    share = 100 * (sum(tot[:3]) - sum(cv[:3])) / (sum(ours[:3]) - sum(cv[:3]))
    k = left.index(max(left))
    why = [t for bad, t in ((min(gap) <= 0, "ours is not above GENIE 2.12.10 in all three bins"), (not 0 <= share <= 100, "the share")) if bad]
    return {"schema": "v2-note-figures/1", "what": "projected", "status": "PRELIMINARY", "inputs_sha256": {"projection/controls.json": "c"},
            "two_p_two_h": {"ours": ours, "genie": cv, "genie_mec": tot, "share_of_ours_in_3_to_100_GeV_percent": 100 * ours[6] / sum(ours),
                            "below_0.4_GeV": {"sentences_hold": not why, "why_not": why, "smallest_excess_percent": min(gap), "largest_excess_percent": max(gap),
                                              "share_closed_percent": share, "largest_remaining_gap": {"bin_edges_GeV": EAV[k:k + 2], "percent": left[k]}}}}


def self_test() -> int:
    ok = True

    def say(good, what):
        nonlocal ok
        ok = ok and bool(good)
        print(f"  {'ok  ' if good else 'FAIL'} {what}")
    text = {k: "x" for k in CHOICES}
    v = values(*made_up(), choices=text, flux_ratio=0.988)
    want = {"vp-int": r"2.993\times10^{-38}", "vp-int-unc": "5.00", "vp-int-dpct": "1.0", "vp-int-dpct-within": "1.1", "vp-int-ratio-fluxcorr": "0.998",
            "vp-over-prior-pct": "10.0", "vp-pub-over-prior-pct": "8.9", "vp-proj-peak-max": "4.0", "vp-proj-edge-max": "7.0", "vp-slices-closer": "28",
            "vp-bins10": "95", "vp-pull-mean": "0.12", "vp-pull-sd": "0.46", "vp-dist-pub": "2.35", "vp-shape-chi2-pub": "432", "vp-shape-ndf": "204", "vp-prior-control": "passed", "vp-asc-lo-ref": "7.0", "vp-asc-hi-ref": "4.0", "vp-asc-lo": "8.0",
            "vp-asc-hi": "5.0", "vp-asc-lo-unc": "6.0", "vp-asc-hi-unc": "5.0", "vp-WORD-asc-higher-lower": "higher", "vp-eav-below08": "50.0",
            "vp-eav-below08-unc": "1.2", "vp-quad-pub-max": "2.1", "vp-med-total": "5.00", "vp-med-flux": "3.00", "vp-med-lead": "3.00",
            "vp-WORD-med-lead": "the flux", "vp-eav-r-first": "1.20", "vp-eav-r-first-unc": "0.06", "vp-eav-r-mid-lo": "1.00", "vp-eav-r-mid-hi": "1.05",
            "vp-eav-r-high-lo": "1.15", "vp-eav-r-high-hi": "1.25", "vp-q3-r-low": "0.70", "vp-q3-bin-low": r"q_3<0.2~\mathrm{GeV}/c", "vp-WORD-q3-trend": "and rises from there",
            "vp-w-range-low": r"W<1.1~\mathrm{GeV}", "vp-w-r-lo": "1.30", "vp-w-r-hi": "1.30", "vp-w-range-max": r"W<1.1~\mathrm{GeV}"}
    for k, x in want.items():
        say(v.get(k) == x, f"{k} = {x}" + ("" if v.get(k) == x else f", not {v.get(k)}"))
    say("agrees with the separate" in v["vp-PASSAGE-agreement"] and "none by more than twice" in v["vp-PASSAGE-agreement"], "the agree passage")
    say("We give no value with our own" in v["vp-PASSAGE-shape-ours"], "no chi2 with our covariance when its test failed")

    def differ(p, a, d1, d2):
        d = [2.5] * d2 + [1.5] * (d1 - d2) + [0.4] * (205 - d1)
        h = {"a": abs(a) <= 0.005, "b": d1 <= 10, "c": d2 == 0}
        p[1].update(integral_difference=a, difference_over_sigma=d, n_over_1_sigma=d1, n_over_2_sigma=d2, holds=h, agree=all(h.values()))
        return p
    for a, d1, d2 in ((0.006, 0, 0), (0.0, 11, 0), (0.0, 1, 1)):
        t = agreement_passage(differ(made_up(), a, d1, d2)[1])
        say("differs from the separate" in t and f"${d1}$ of the 205" in t and f"and ${d2}$ by more than twice" in t, f"one missed limit gives the differ passage {a, d1, d2}")
    t = agreement_passage(differ(made_up(), 0.006, 0, 0)[1])
    say("The largest" not in t, "no bin over one unit of uncertainty: no sentence on the largest differences")
    t = agreement_passage(differ(made_up(), 0.0, 1, 1)[1])
    say("The largest difference, in units of the summed result's uncertainty, is at $0" in t and ";" not in t, "one such bin: one is named")
    w = made_up()[0]["views"]
    say(neighbors(w)["vp-PASSAGE-neighbor-correlation"] == "Neighboring bins are strongly correlated in $E_{\\mathrm{avail}}$, $q_3$ and $W$.", "strong neighbors in three of five binnings")
    for name in HADRONIC:
        n = len(w[name]["cells"])
        w[name]["correlation"] = [[1.0 if i == j else STRONG for j in range(n)] for i in range(n)]
        w[name]["neighbours"]["median"] = STRONG
    say(neighbors(w)["vp-PASSAGE-neighbor-correlation"] == "Neighboring bins are strongly correlated.", "all five at the limit itself: the plain sentence")
    for name in HADRONIC:
        n = len(w[name]["cells"])
        w[name]["correlation"] = [[1.0 if i == j else 0.69 for j in range(n)] for i in range(n)]
        w[name]["neighbours"]["median"] = 0.69
    say(neighbors(w)["vp-PASSAGE-neighbor-correlation"] == "" and neighbors(w)["vp-neighbor-median-P-W"] == "0.690", "none: no sentence, and the medians are still recorded")
    c = [[1.0 if i == j else 0.0 for j in range(42)] for i in range(42)]
    for i in range(42):
        for j in range(42):
            c[i][j] = 0.9 if abs(i - j) == 6 or (abs(i - j) == 1 and i // 6 == j // 6) else c[i][j]
    w["J-Eav-W"].update(correlation=c, neighbours={"median": 0.9})
    say(neighbors(w)["vp-neighbor-median-J-Eav-W"] == "0.900", "bins that share an edge: across each row and column, never around a row's end")
    say("$0\\leq p_T<0.075$, $1.5\\leq p_\\parallel<2" in agreement_passage(differ(made_up(), 0.0, 3, 1)[1]), "the largest differences are named by their bins")
    q = made_up()[2]["shape_only"]
    q["secondary"] = {"printed": True, "chi2_calibrated": 654.3}
    say("With ours it is $654$" in shape_passage(q), "our chi2 is the calibrated one")
    p = differ(made_up(), 0.0, 1, 1)
    p[1]["difference_over_sigma"].insert(p[1]["cells"].index(216), p[1]["difference_over_sigma"].pop(0))
    t = agreement_passage(p[1])
    say("is at $2.5\\leq p_T<4.5$, $6\\leq p_\\parallel<7~\\mathrm{GeV}/c$, a bin with only 29 simulated events (Fig." in t, "a named muon bin with few simulated events says so")
    w = made_up()[0]["views"]
    q = w["J-Eav-q3"]                                       # the real pattern in this row: q3 bin 0 blank, bin 1 thin, here far off the trend
    q["prior_tune_v1"][22] /= 9
    q["ratio_to_prior"][22], q["ratio_to_prior_sigma"][22] = 9 * q["ratio_to_prior"][22], 9 * q["ratio_to_prior_sigma"][22]
    for k in ("cells", "f_B", "sigma", "prior_tune_v1", "ratio_to_prior", "ratio_to_prior_sigma"):
        del q[k][21]
    q["correlation"] = [[c for j, c in enumerate(row) if j != 21] for i, row in enumerate(q["correlation"]) if i != 21]
    h = hadronic(w)
    say((h["vp-q3-r-low"], h["vp-q3-bin-low"], h["vp-WORD-q3-trend"]) == ("0.90", r"0.4\leq q_3<0.6~\mathrm{GeV}/c", "and rises from there"), "a bin with few simulated events is neither quoted nor part of the trend")
    x = values(*made_up())
    say(not [k for k in x if k.startswith(("vp-PASSAGE-closer", "vp-PASSAGE-summed", "vp-int-ratio"))], "no choice, no flux ratio: no key")
    y = made_up()
    z = values(*y, figs=made_up_figures(y[0]))
    say({k: t for k, t in z.items() if "mec" in k} == {"vp-mec-gap-lo": "10.0", "vp-mec-gap-hi": "25.0", "vp-mec-share": "50", "vp-WORD-mec-share": "about half",
        "vp-mec-gap-bin": r"E_{\mathrm{avail}}<0.1~\mathrm{GeV}", "vp-mec-overflow": "20.0"}, "the 2p2h numbers")
    say(two_p_two_h(made_up_figures(y[0], closed=0.7), y[0], y[1])["vp-WORD-mec-share"] == r"about $70\%$", "a share of 70% is not called half")
    say(not [k for k in x if "mec" in k], "no figures.json: no 2p2h number, so the build stops")

    def low(g):
        return g["two_p_two_h"]["below_0.4_GeV"]
    for what, kw, spoil in (
        ("a bin where ours is below GENIE", {"below": (1.25, 1.2, 0.95)}, None), ("2p2h that closes more than the gap", {"closed": 1.2}, None),
        ("a flag that says no", {}, lambda g: low(g).update(sentences_hold=False, why_not=["a reason"])),
        ("a flag that says yes against its spectra", {"below": (1.25, 1.2, 0.95)}, lambda g: low(g).update(sentences_hold=True, why_not=[])),
        ("a share that is not integrated", {}, lambda g: low(g).update(share_closed_percent=52.0)),
        ("another bin with the largest gap", {}, lambda g: low(g)["largest_remaining_gap"].update(bin_edges_GeV=[0.1, 0.2])),
        ("figures from made-up numbers", {}, lambda g: g.update(status="MADE-UP NUMBERS")),
        ("figures from another projection", {}, lambda g: g["inputs_sha256"].update({"projection/controls.json": "d"})),
        ("another spectrum in the figure", {}, lambda g: g["two_p_two_h"]["ours"].__setitem__(5, 1e-39))):
        g = made_up_figures(y[0], **kw)
        if spoil:
            spoil(g)
        try:
            values(*y, figs=g)
            say(False, f"{what} was accepted")
        except AssertionError as exc:
            say(True, f"{what} is refused: {exc}")
    say(missing([r"\fvval{vp-int} \fvval{vp-mec-gap-lo} \fvval{other}"], x) == ["vp-mec-gap-lo"], "a printed key without a value is listed")

    def views(p, name):
        return p[0]["views"][name]

    def eav_ratio(p, k, x):
        v = views(p, "P-Eav")
        prior(p, "P-Eav", [v["f_B"][k] / x if c == k else q for c, q in enumerate(v["prior_tune_v1"])])

    def peak(p):                                          # the same share below 0.8 GeV and the same ratios to the prior
        v = views(p, "P-Eav")
        r, t = v["ratio_to_prior"], sum(v["f_B"])
        v["f_B"][:4] = [t * x for x in (0.01, 0.01, 0.02, 0.46)]
        v["sigma"] = [0.05 * x for x in v["f_B"]]
        prior(p, "P-Eav", [a / b for a, b in zip(v["f_B"], r)])

    def prior(p, name, x):
        v = views(p, name)
        v.update(prior_tune_v1=x, ratio_to_prior=[a / b for a, b in zip(v["f_B"], x)], ratio_to_prior_sigma=[a / b for a, b in zip(v["sigma"], x)])

    def trend(ratios_of_row, rho=None):                   # the words for these seven ratios at 0.4 <= E_avail < 0.8 GeV
        p = made_up()
        v = views(p, "J-Eav-q3")
        prior(p, "J-Eav-q3", [f / ratios_of_row[c - 21] if 21 <= c < 28 else q for c, f, q in zip(v["cells"], v["f_B"], v["prior_tune_v1"])])
        if rho is not None:
            v["correlation"] = [[1.0 if i == j else rho for j in range(49)] for i in range(49)]
        return hadronic(p[0]["views"])["vp-WORD-q3-trend"]
    up_a_little = [1.0, 1.01, 1.02, 1.03, 1.04, 1.05, 1.06]
    for row, rho, words, what in (
            ([0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3], None, "and rises from there", "every step up, by enough"),
            ([1.3, 1.2, 1.1, 1.0, 0.9, 0.8, 0.7], None, "and falls from there", "every step down, by enough"),
            ([0.7, 0.8, 0.9, 1.0, 0.95, 1.2, 1.3], None, "with no clear trend", "one step the other way"),
            (up_a_little, None, "with no clear trend", "every step up, but too little in all"),
            (up_a_little, 0.99, "and rises from there", "the same small rise between strongly correlated bins"),
            (up_a_little[::-1], None, "with no clear trend", "every step down, but too little in all")):
        say(trend(row, rho) == words, f"q3 trend, {what}: '{words}'")
    plants = (
        ("another schema", lambda p: p[0].update(schema="x")), ("the 135 MeV definition", lambda p: p[0].update(definition="135")),
        ("two different projections", lambda p: p[1].update(controls_sha256="d")), ("a missing binning", lambda p: p[0]["views"].pop("LR")),
        ("204 muon bins", lambda p: [x.pop() for x in (views(p, "M205")["cells"], views(p, "M205")["f_B"], views(p, "M205")["sigma"], p[1]["cells"], p[2]["cells"])]),
        ("a blank projection bin", lambda p: views(p, "P-pT").update(cells=[*range(13), 14])),
        ("a total that is not the bins' sum", lambda p: views(p, "TOT").update(f_B=[4e-38])),
        ("a verdict against its numbers", lambda p: p[1].update(agree=False)),
        ("a bin count against its bins", lambda p: p[1].update(n_over_1_sigma=3)),
        ("a rounded difference across its limit", lambda p: differ(p, 0.00503, 0, 0)),
        ("a prior above the result", lambda p: views(p, "TOT").update(prior_tune_v1=[9e-38])),
        ("an inner bin above the edges", lambda p: p[2]["with_minerva_1D"]["P-pT"]["ratio"].__setitem__(5, 1.3)),
        ("203 degrees of freedom", lambda p: p[2]["shape_only"].update(ndf=203)),
        ("a starting-shape term without its label", lambda p: p[0]["notes"].update(C_model="positive control: None")),
        ("low-recoil bins on two sides", lambda p: p[2]["with_low_recoil"].update(ratio=[1.05, 0.95])),
        ("a share that is not the spectrum's", lambda p: p[2]["share_of_E_avail_below_0.8"].update(share=0.4)),
        ("a seed term", lambda p: views(p, "M205")["sigma_by_block"]["seed"].__setitem__(4, 1e-42)),
        ("an unknown group", lambda p: views(p, "M205")["sigma_by_block"].update(new=[0.0] * 205)),
        ("groups that miss part of the total", lambda p: views(p, "M205")["sigma_by_block"].update(stat=[0.0] * 205)),
        ("no excess at the low end", lambda p: prior(p, "P-Eav", [views(p, "P-Eav")["f_B"][0], *views(p, "P-Eav")["prior_tune_v1"][1:]])),
        ("a low-recoil excess spread over W", lambda p: prior(p, "J-Eav-W", [x / 1.2 for x in views(p, "J-Eav-W")["f_B"]])),
        ("a middle ratio above one end's", lambda p: eav_ratio(p, 3, 1.18)),
        ("the largest ratio at 0.8 to 1.5 GeV", lambda p: eav_ratio(p, 4, 1.3)),
        ("a spectrum that peaks at 0.4 to 0.8 GeV", peak),
        ("another median correlation in the readout", lambda p: views(p, "P-q3")["neighbours"].update(median=0.5)),
        ("a ratio that is not f_B over the prior", lambda p: views(p, "P-Eav")["ratio_to_prior"].__setitem__(3, 1.5)))
    for what, plant in plants:
        p = made_up()
        plant(p)
        try:
            values(*p)
            say(False, f"{what} was accepted")
        except AssertionError as exc:
            say(True, f"{what} is refused: {exc}")
        except Exception as exc:                                              # a crash is not a refusal
            say(False, f"{what}: {type(exc).__name__}: {exc}")
    print(f"VALUES-PROJECTION SELF-TEST :: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    if argv[:1] == ["--keys"] and argv[1:]:
        y = made_up()
        made = values(*y, choices={k: "x" for k in CHOICES}, flux_ratio=1.0, figs=made_up_figures(y[0]))
        for k in missing([Path(p).read_text(encoding="utf-8") for p in argv[1:]], made):
            print(k)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
