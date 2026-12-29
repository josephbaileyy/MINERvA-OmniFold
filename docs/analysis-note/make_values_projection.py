#!/usr/bin/env python3
r"""The version-2 projected-result values of the note: the \fvval{vp-...} keys, from the projection's readouts.

    python3 make_values_projection.py --self-test
    python3 make_values_projection.py --keys FILE [FILE ...]     the vp- keys these sources print that no rule here makes
    python3 make_values_projection.py --claims                   once the readouts are pinned: which claims of the abstract and introduction may stay

Readouts (nd-unfolding/v2_projection.py and v2_projection_compare.py, DECLARATION V2-PROJ rev 2, sha256 b73eef13...):
  projection.json   f_B, sigma, sigma_by_block, the correlation and the prior, per binning
  agreement.json    section 6: the summed result against the separate 2D result
  comparison.json   section 5: MINERvA's result, the low-recoil result, the share below 0.8 GeV, the muon quadrants
  figures.json      nd-unfolding/v2_note_figures.py: the 2p2h numbers. Without this file they are not made
All must carry status PRELIMINARY, their schema, and one controls.json between them.

``values`` returns {key: text}. Where a sentence depends on how the numbers come out, its words for every outcome are here, fixed
before any version-2 projected value existed (OTHER-OUTCOMES.md and tier3-design's answer to it, ad1f8990..., 2026-12-22). The sixteen cells'
own values did exist, and OTHER-OUTCOMES.md says what the rules' authors had seen of them. It refuses (AssertionError) only a wrong or inconsistent file. A key it cannot make is left out, and \fvval stops the build at
an unknown key, so nothing is printed in its place. ``CHOICES`` holds two passages that depend on tests, not on these numbers.

make_values_fived16.py calls ``from_committed``. While ``PINS`` is empty, that adds no key. Once the readouts are on main, their
paths and sha256 go into ``PINS``, all five files at once; nothing else here or there changes. The sixteen-cell sentences are then made
from the data product and the Stage G readout that make_values_fived16.py pins, if they belong to the same measurement. CANNOT AUTHORIZE: a projected number, a statement of agreement, coverage.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import statistics
import sys
import tempfile
from pathlib import Path

# {name: (path from the repository root, sha256)} of the committed readouts: empty, or all of NAMES
V2_5D = "docs/orchestration/state/v2-5d-own-weights-20261227/projection/"
PINS: dict = {
    "controls": (V2_5D + "projection/controls.json",
        "633363d8b18131f9e96315bf640fda76a5ea84a3324b816c1fc48a4e03d823c8"),
    "projection": (V2_5D + "projection/projection.json",
        "704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7"),
    "agreement": (V2_5D + "comparison/agreement.json",
        "6c1bfaba99585bd1ba32c4150eada7ffc307d9b5eac36a3b70ac86577bd32640"),
    "comparison": (V2_5D + "comparison/comparison.json",
        "2c077d6355b54d2e65094e2918f2373e3b3e6d53bc9370a26e19543c007bdc5a"),
    "figures": (V2_5D + "note-figures/figures.json.txt",
        "19767a6bea28e9ef8a90dc2e4d479b82568c14a5f207b1f9fa5e4c7fad2e64e5"),
}
NAMES = ("controls", "projection", "agreement", "comparison", "figures")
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
# our integrated flux over the one Ref. [7] quotes, both in 1e-8 per cm^2 per proton on target: docs/orchestration/state/2d-closeout/
# stageA/REPORT.md:158 and stageB/diagnostics/c07prime/DETERMINATION.md:23, the inputs of check_sec4_receipts.py's N2 record
OURS_OVER_REF7_FLUX = 6.2433433768512 / 6.32
# passages that depend on work outside the readouts: tier3-design's wording, set on 2026-12-22. None would leave the key unmade
# (tier3-design's final words of 2026-12-23, after the pseudo-experiments of PR 2757)
CHOICES = {"vp-PASSAGE-closer-to-truth": r"We tested whether our result or muon-only OmniFold is closer to the truth with pseudo-experiments made with the \SI{135}{MeV} version of this analysis, at two GENIE tunes that the analysis does not use. We call one result less accurate in a bin if, at both tunes, the size of its mean bias exceeds the other's by more than a quarter of our result's uncertainty and by more than three standard errors. Our result is less accurate in 2 of the 198 bins tested ($p_T$ $0.15$--$0.25~\mathrm{GeV}/c$ with $p_\parallel$ $20$--$40$ and $40$--$60~\mathrm{GeV}/c$), by up to $3.3\%$ of the cross section. It is more accurate in none. The other seven bins are not judged, because these pseudo-experiments leave out events with no defined $q_3$ or $W$, which matter there. All the pseudo-experiments share one simulated sample, and we have not bounded the bias this adds. The test does not show which result is closer to the truth in the data.",
           "vp-PASSAGE-summed-closure": r"The tests of the sixteen cells do not show how well the muon cross section is covered, so we test it separately, with pseudo-experiments from the \SI{135}{MeV} version at the held-out tunes. This does not test the uncertainty scaling, which was derived from these pseudo-experiments, or the energy-response and run-period terms, which they do not vary. The error bars fall short in 2 of the 198 bins that this test can judge, and the joint region for all 205 bins never contains the truth. Section~\ref{sec:hadronic-coverage} gives the hadronic spectra."}


# version 1 (135 MeV): bins where the summed result and the separate 2D one differ by more than MINERvA's uncertainty. Recomputed on 2026-12-23
# from docs/orchestration/state/proj5d-published-20261207/proj5d-out.json (f56248ca...) and proj5d-addon-out.json (bd180e0c...), as in
# DECLARATION.md:12. That projection left out the events with no true q3 or W: the shares of a bin in the agree passage are the largest in
# proj5d-published-r2-20261210/sentinel-out.json (939f5fa5...), lost weight over the bin's full weight
V1_BINS = 22
# MINERvA's relative uncertainty on its integral over the 205 bins, from its full covariance (release.root, 6c6dce72..., v2_projection_compare.py)
MINERVA_INTEGRAL = 0.04609435836578013


# "Neighboring bins are strongly correlated" (tier3-design's rule, 2026-12-22, fixed before any version-2 correlation existed):
# a hadronic binning counts if the median correlation between filled bins that share an edge is at least 0.7
STRONG = 0.7
EAVAIL = r"E_{\mathrm{avail}}"
HADRONIC = {"P-Eav": ((7,), r"$E_{\mathrm{avail}}$"), "P-q3": ((7,), "$q_3$"), "P-W": ((6,), "$W$"),
            "J-Eav-q3": ((7, 7), r"$(E_{\mathrm{avail}},q_3)$"), "J-Eav-W": ((7, 6), r"$(E_{\mathrm{avail}},W)$")}


def up(x: float, n: int) -> str:
    """x rounded up at n decimals, for "within" and "at most"."""
    return f"{math.ceil(round(x * 10 ** n, 9)) / 10 ** n:.{n}f}"


def power(x: float) -> str:
    m, e = f"{x:.3e}".split("e")
    return rf"{m}\times10^{{{int(e)}}}"


# bins with fewer than 100 simulated events, {bin: events}, from ens-build's
# docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-projection-20261222/run-139/bin-counts.json (PR 2659). The note calls their values
# poorly determined (tier3-design, 2026-12-22, before any version-2 projected value). So the q3 sentence neither quotes one nor
# rests on one, and a muon bin that is named says so. No other view has any; the smallest (E_avail, W) bin has 1,227
THIN = {"J-Eav-q3": {14: 39, 22: 87, 31: 36}, "M205": {216: 29}}


def hatched_bin(m: dict) -> str:
    """The caption's words on the hatched bin of the map of differences from MINERvA. The map prints no numbers, so the caption gives
    that bin's value if it lies beyond the color scale (the director's condition on the figures, 2026-12-22). The scale is
    v2_note_figures.py's: it ends at 3 or at the largest difference in the other bins, whichever is larger."""
    (cell,), d = THIN["M205"], m["difference_over_minerva_sigma"]
    each = d["each"]
    assert len(each) == len(m["cells"]) == 205 and abs(statistics.fmean(each) - d["mean"]) < 1e-9, "the 205 differences are not the ones summarized"
    k = m["cells"].index(cell)
    end = max(3.0, *(abs(x) for i, x in enumerate(each) if i != k))
    t = "The hatched bin holds fewer than 100 simulated events, so our projected value there is poorly determined."
    if abs(each[k]) <= end:
        return t
    # one decimal, or as many more as it takes to read as beyond the end of the scale
    s = next((s for s in (f"{each[k]:.{n}f}" for n in range(1, 12)) if abs(float(s)) > end), None)
    assert s, "the hatched bin's difference and the end of the color scale cannot be told apart"
    return t + f" Its difference, ${s}$, lies beyond the color scale."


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


# T1h (2026-12-23, muon-fold and fold-hadronic records): our result misses the measured counts in these cells by more than half of the reported uncertainty, in %.
# The guard compares the five numbers with the record (FOLD-30).
CELL_MISFIT = {"R02": 8.39, "R03": 12.18, "R07": 8.35, "R10": 11.42, "R11": 14.74}
# The regions in words: the note's text names no region by its code (Joseph, 2026-12-28). By quadrant, then by the hadronic limits; checked against the data product's boxes.
REGION_QUADRANTS = (r"at low $p_T$ and low $p_\parallel$", r"at low $p_T$ and high $p_\parallel$", r"at high $p_T$ and low $p_\parallel$", r"at high $p_T$ and high $p_\parallel$")
REGION_LIMITS = ({"eavail": "<", "q3": "<"}, {"q3": ">", "W": ">"}, {"eavail": ">", "q3": "<", "W": "<"}, {"eavail": ">", "q3": "<", "W": ">"},
                 {"eavail": "<", "q3": "<"}, {"q3": ">", "W": ">"}, {"eavail": ">", "q3": "<", "W": "<"}, {"eavail": ">", "q3": "<", "W": ">"},
                 {"eavail": "<", "W": "<"}, {"W": ">"}, {"eavail": ">", "q3": "<", "W": "<"}, {"eavail": ">", "q3": ">", "W": "<"},
                 {"eavail": "<", "q3": "<"}, {"q3": ">", "W": "<"}, {"q3": ">", "W": ">"}, {"eavail": ">", "q3": "<"})
REGION_AXES = {"eavail": (r"E_{\mathrm{avail}}", 0.8), "q3": ("q_3", 2), "W": ("W", 1.8)}


def hadronic_words(k: int) -> str:
    """Low and high for every observable (Joseph, 2026-12-29); Sec. 5.3 gives the threshold of each."""
    x = [f"{'low' if way == '<' else 'high'} ${REGION_AXES[a][0]}$" for a, way in REGION_LIMITS[k].items()]
    return x[0] if len(x) == 1 else " and ".join(x) if len(x) == 2 else ", ".join(x[:-1]) + ", and " + x[-1]


def region_words(k: int) -> str:
    return f"{REGION_QUADRANTS[k // 4]} with {hadronic_words(k)}"


def check_region_words(cells: list) -> None:
    """The words against the boxes of the data product: one limit for each side that is not open."""
    top = {"eavail": 100, "q3": 100, "W": 100}
    for k, c in enumerate(cells):
        b = c["box"]
        for a in REGION_AXES:
            lo, hi = b[a]
            way = "<" if (lo, hi) == (0, REGION_AXES[a][1]) else ">" if (lo, hi) == (REGION_AXES[a][1], top[a]) else None
            assert way or (lo, hi) == (0, top[a]), f"{c['cell']}: {a} from {lo} to {hi}"
            assert way == REGION_LIMITS[k].get(a), f"{c['cell']}: the words on {a}"
        assert (b["pt"][0] == 0.7, b["pz"][0] == 4.5) == (k // 4 in (2, 3), k // 4 in (1, 3)), f"{c['cell']}: the quadrant"


MEC_MISFIT = "both differences are smaller than our result's mismatch with the measured counts (see below), so it says nothing about the MEC contribution."


def mec_misfit(moved: list[int], f: list, gcv: list, gmec: list, misfit: dict) -> str:
    """tier3-design's sentence on R07 (FILLED-T1h.md 53e52204, row 9), printed only if R07 is the one counted cell of the five in which both differences
    are smaller than the misfit to the counts."""
    small = [c for c, m in misfit.items() if (k := int(c[1:])) in moved and max(abs(gcv[k] / f[k] - 1), abs(gmec[k] / f[k] - 1)) * 100 < m]
    assert small in ([], ["R07"]), f"the sentence on Valencia MEC names R07 only, but these regions qualify: {small}"
    if not small:
        return ""
    closer = [k for k in moved if abs(gmec[k] - f[k]) < abs(gcv[k] - f[k])]
    return f" In one of the ${len(closer)}$ regions where it moves closer, {MEC_MISFIT}" if 7 in closer else f" In one of these ${len(moved) - len(closer)}$, {MEC_MISFIT}"


def agreement_passage(agr: dict) -> str:
    """The two passages: tier3-design's, with the closing words of the reader's ANSWER.md. The declared limits decide which one, on the unrounded numbers.
    The first sentence said "agrees with" and "within limits" until 2026-12-23. It was fixed before the result was known and was
    changed because of a later check (state/muon-fold-20261223; tier3-design's words, the director's approval)."""
    # two decimals, or as many more as it takes to read on the right side of the limit
    i = next((t for t in (f"{100 * abs(agr['integral_difference']):.{n}f}" for n in range(2, 12)) if (float(t) <= 0.5) == agr["holds"]["a"]), None)
    assert i, "the integral difference and its verdict disagree"
    n1, n2 = agr["n_over_1_sigma"], agr["n_over_2_sigma"]
    head = "Our result "
    nums = rf"The integrals differ by ${i}\%$ (limit $0.5\%$), ${n1}$ of the 205 bins {'differs' if n1 == 1 else 'differ'} by more than our result's uncertainty (limit 10), "
    if agr["agree"]:
        return (head + "differs from muon-only OmniFold by no more than the limits we set in advance. " + nums + "and none by more than twice it. "
                "This uncertainty includes the flux and normalization, which the two unfoldings share, so these limits are easier to meet than limits on the "
                "independent parts alone. We set them before computing this result, but after seeing how the two compared in the "
                rf"\SI{{135}}{{MeV}} version. There, ${V1_BINS}$ of the 205 bins differed by more than the uncertainty of Ref.~\cite{{MINERvA:2021owq}}, "
                r"which is not the scale we use here. Our result in that version also left out events with no defined $q_3$ or $W$, which it now includes. "
                r"They made up as much as $28\%$ of a bin below $p_T=0.075~\mathrm{GeV}/c$, up to $5.7\%$ from $0.075$ to $0.15~\mathrm{GeV}/c$, and at most $0.3\%$ "
                rf"above that; these three ranges hold $7$, $1$, and $14$ of the ${V1_BINS}$ bins.")
    d = agr["difference_over_sigma"]
    top = sorted((k for k in range(len(d)) if abs(d[k]) > 1), key=lambda k: -abs(d[k]))[:3]      # tier3-design's rule, 2026-12-22
    where = []
    for k in sorted(top, key=lambda k: agr["cells"][k]):
        a, b = divmod(agr["cells"][k], 16)
        where.append(rf"${PT[a]:g}\leq p_T<{PT[a + 1]:g}$, ${PZ[b]:g}\leq p_\parallel<{PZ[b + 1]:g}~\mathrm{{GeV}}/c$"
                     + (f", a bin with only {THIN['M205'][agr['cells'][k]]} simulated events" if agr["cells"][k] in THIN["M205"] else ""))
    places = where[0] if len(where) == 1 else "; ".join(where[:-1]) + "; and " + where[-1] if where else ""
    verb = "difference, in units of our result's uncertainty, is" if len(where) == 1 else "differences, in units of our result's uncertainty, are"
    largest = rf"The largest {verb} at {places} (Fig.~\ref{{fig:muon-four-way}}). " if where else ""
    return (head + "differs from muon-only OmniFold by more than the limits we set in advance. " + nums
            + rf"and ${n2}$ by more than twice it (limit none). " + largest + r"The two unfoldings use the same data, flux and detector model, so the difference comes from "
            "how the unfolding is done, including which observables it uses. We have not added it to the quoted uncertainty. We set these limits before computing this result, "
            r"but after seeing how the two compared in the \SI{135}{MeV} version.")


# tier3-design's caution (2026-12-23, PR 2757; the director: in Sec. 5.1), printed only next to a chi2 with our own covariance
CAUTION = r"In pseudo-experiments made with the \SI{135}{MeV} version, at two GENIE tunes and with one simulated sample, the joint region of our covariance never covers the truth, so a large value with ours need not mean that the two results disagree."


def shape_passage(s: dict) -> str:
    tail = "The two results share data and much of the flux model, and their correlation is not known, so "
    if s["secondary"]["printed"] is True:
        return (rf"With ours it is ${s['secondary']['chi2_calibrated']:.0f}$, corrected for the finite number of statistical replicas. "
                + tail + "neither value is a probability. " + CAUTION)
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


def sum_sigma(view: dict, cells) -> float:
    """Our uncertainty of the sum of these bins, correlations included."""
    k = [view["cells"].index(c) for c in cells]
    return math.sqrt(max(0.0, sum(view["sigma"][i] * view["sigma"][j] * view["correlation"][i][j] for i in k for j in k)))


def percent(x: float) -> str:
    """One decimal, or as many more as it takes not to print a zero."""
    return next((t for t in (f"{100 * x:.{n}f}" for n in range(1, 9)) if float(t) != 0), "0.0")


def with_sigma(x: float, sigma: float) -> str:
    """x and its uncertainty in percent, both positive, with one decimal, or as many more as it takes to print no zero and to show on
    which side of twice the uncertainty x lies."""
    for n in range(1, 12):
        a, b = f"{100 * x:.{n}f}", f"{100 * sigma:.{n}f}"
        if float(a) and float(b) and (float(a) > 2 * float(b)) == (x > 2 * sigma):
            return rf"${a}\pm{b}\%$"
    raise AssertionError("a difference and twice its uncertainty cannot be told apart")


def ratios(view: dict, shape: tuple) -> dict:
    """{grid cell: (ratio to the prior, our uncertainty of it, the excess)}; the readout's own ratios must be the same."""
    assert len(view["prior_tune_v1"]) == len(view["cells"]) and all(x > 0 for x in view["prior_tune_v1"])
    for a, own in (("f_B", "ratio_to_prior"), ("sigma", "ratio_to_prior_sigma")):
        assert all(abs(x / q / y - 1) < 1e-9 for x, q, y in zip(view[a], view["prior_tune_v1"], view[own], strict=True)), f"{own} is not {a} over the prior"
    return {divmod(c, shape[1]) if len(shape) == 2 else c: (f / p, s / p, f - p)
            for c, f, s, p in zip(view["cells"], view["f_B"], view["sigma"], view["prior_tune_v1"])}


def hadronic(views: dict) -> dict:
    """Sec. 5.2's ratios to the prior. The rows and bins were fixed here before any version-2 projected value existed."""
    v = {}
    r = ratios(views["P-Eav"], (7,))
    v["vp-eav-r-first"], v["vp-eav-r-first-unc"] = f"{r[0][0]:.2f}", f"{r[0][1]:.2f}"
    for key, bins in (("mid", (2, 3)), ("high", (5, 6))):           # 0.2 to 0.8 GeV; above 1.5 GeV
        x = sorted(r[b][0] for b in bins)
        v[f"vp-eav-r-{key}-lo"], v[f"vp-eav-r-{key}-hi"] = f"{x[0]:.2f}", f"{x[1]:.2f}"
    ends, inner = [r[b][0] for b in (0, 5, 6)], [r[b][0] for b in (1, 2, 3, 4)]
    both_ends = all(r[b][0] - 1 > r[b][1] for b in (0, 5, 6)) and min(ends) > max(r[b][0] for b in (2, 3)) and max(ends) > max(inner)
    per_gev = [x / (EAV[c + 1] - EAV[c]) for c, x in zip(views["P-Eav"]["cells"], views["P-Eav"]["f_B"], strict=True)]
    low_peak = per_gev.index(max(per_gev)) in (0, 1, 2)               # below 0.4 GeV
    b = max(r, key=lambda k: r[k][0])
    largest = rf"${r[b][0]:.2f}\pm{r[b][1]:.2f}$, at ${interval(EAVAIL, EAV[b], EAV[b + 1], 'GeV')}$."
    v["vp-PASSAGE-eav-shape"] = {
        (True, True): "The available-energy spectrum peaks at low recoil, but in central value its ratio to the prior is highest toward both ends.",
        (True, False): "The available-energy spectrum peaks at low recoil. Its largest ratio to the prior is " + largest,
        (False, True): "In central value, the ratio of the available-energy spectrum to the prior is highest toward both ends.",
        (False, False): "The largest ratio to the prior in the available-energy spectrum is " + largest}[low_peak, both_ends]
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
    # the size of the rise beside its uncertainty: added on 2026-12-25, after the values were seen, on the director's word; the rule above is unchanged
    # (review, the same day: the last bins may print the same ratio, so the rise is taken to each of them, and the range they cover is named)
    top = len(x) - 1
    while top > 1 and f"{x[top - 1]:.2f}" == f"{x[-1]:.2f}":
        top -= 1
    size = []
    for k in range(top, len(x)):
        c = views["J-Eav-q3"]["correlation"][at[0]][views["J-Eav-q3"]["cells"].index(21 + filled[k])]
        size.append((x[k] - x[0]) / math.sqrt(a * a + row[k][1] ** 2 - 2 * c * a * row[k][1]))
    v["vp-q3-r-high"], v["vp-q3-bin-high"] = f"{x[-1]:.2f}", interval("q_3", Q3[filled[top]], Q3[filled[-1] + 1], "GeV") + "/c"
    v["vp-q3-rise-min"], v["vp-q3-rise-max"] = f"{min(size):.2f}", f"{max(size):.2f}"                      # in units of its uncertainty
    v["vp-WORD-q3-size"] = ("no rise" if min(size) <= 0 else "about as large as its uncertainty" if 0.5 <= min(size) and max(size) <= 1.5
                            else "small beside its uncertainty" if max(size) < 0.5 else "large beside its uncertainty" if min(size) > 1.5 else "not the same in all of these bins")
    v["vp-WORD-q3-trend"] = "and rises from there" if rises and clear else "and falls from there" if falls and clear else "with no clear trend"
    r = ratios(views["J-Eav-W"], (7, 6))
    excess = [sum(r[i, j][2] for i in range(3) if (i, j) in r) for j in range(6)]
    j = max(range(6), key=lambda k: excess[k])                        # the W bin that holds most of the excess below 0.4 GeV
    x = [r[i, j][0] for i in range(3) if (i, j) in r]
    at = rf"\mbox{{${interval('W', W[j], W[j + 1], 'GeV')}$}}"
    where = rf"where the ratio is ${min(x):.2f}$ to ${max(x):.2f}$ below ${EAVAIL}=0.4~\mathrm{{GeV}}$."
    ours = "the five-observable result, summed over the other observables,"
    # the reader's rule (ANSWER.md, Part 1): more than twice its own uncertainty before the text says where it lies, and the numbers are printed
    low = [6 * i + j for i, j in r if i < 3]
    total, unc = sum(excess), sum_sigma(views["J-Eav-W"], low)
    base = sum(p for c, p in zip(views["J-Eav-W"]["cells"], views["J-Eav-W"]["prior_tune_v1"]) if c in low)
    amount = rf"Below ${EAVAIL}=0.4~\mathrm{{GeV}}$, our result is {with_sigma(abs(total) / base, unc / base)} {'above' if total > 0 else 'below'} the prior"
    if total <= 2 * unc:
        text = amount + (". This is less than twice its uncertainty, so we do not say where in hadronic mass it lies." if total > 0
                         else ", so there is no low-recoil excess to locate.")
        cap = rf"{ours[0].upper()}{ours[1:]} compared with the MINERvA Tune v1 prior under the simulated response."
    elif excess[j] > 0.5 * sum(x for x in excess if x > 0):
        text = f"{amount}. Under the simulated response, the low-recoil excess lies mainly at {at} in hadronic mass, {where}"
        cap = f"Under the simulated response, {ours} places the low-recoil excess over the MINERvA Tune v1 prior mainly at {at}."
    else:
        text = (f"{amount}. Under the simulated response, no single interval in hadronic mass holds most of the low-recoil excess. "
                f"The largest part lies at {at}, {where}")
        cap = ("Under the simulated response, no single interval in hadronic mass holds most of the low-recoil excess of "
               f"{ours} over the MINERvA Tune v1 prior.")
    v["vp-PASSAGE-w-low-recoil"], v["vp-PASSAGE-w-caption"] = text, cap
    i, j = max((c for c in r if c[0] in (5, 6)), key=lambda c: r[c][0])
    v["vp-w-range-max"], v["vp-w-r-max"], v["vp-w-r-max-unc"] = interval("W", W[j], W[j + 1], "GeV"), f"{r[i, j][0]:.2f}", f"{r[i, j][1]:.2f}"
    return v


def two_p_two_h(figs: dict, proj: dict, agr: dict) -> dict:
    """The 2p2h sentences of Sec. 5.2 and the caption of fig:modedecomp, from the figures.json of nd-unfolding/v2_note_figures.py.
    Every number is worked out again from its three spectra. If the sentences on the gap do not hold, the note gives the ratios alone."""
    assert (figs.get("schema"), figs.get("what"), figs.get("status")) == ("v2-note-figures/1", "projected", "PRELIMINARY"), "not a real figures.json"
    assert figs["inputs_sha256"]["projection/controls.json"] == agr["controls_sha256"], "the figures were drawn from another projection"
    d = figs["two_p_two_h"]
    low, ours, cv, tot = d["below_0.4_GeV"], d["ours"], d["genie"], d["genie_mec"]
    assert ours == proj["views"]["P-Eav"]["f_B"] and len(cv) == len(tot) == 7, "the 2p2h figure's result is not the readout's E_avail spectrum"
    gap = [100 * (a / b - 1) for a, b in zip(ours[:3], cv)]
    left = [100 * (a / b - 1) for a, b in zip(ours[:3], tot)]
    share, k = 100 * (sum(tot[:3]) - sum(cv[:3])) / (sum(ours[:3]) - sum(cv[:3])), left.index(max(left))
    hold = min(gap) > 0 and 0 <= share <= 100
    assert low["sentences_hold"] is hold and bool(low["why_not"]) is not hold, "the figure's flag on the 2p2h sentences is not what its spectra give"
    rest = 100 * ours[6] / sum(ours)
    top = low["largest_remaining_gap"]
    assert top["bin_edges_GeV"] == EAV[k:k + 2] and all(abs(a - b) < 1e-7 for a, b in (
        (low["smallest_excess_percent"], min(gap)), (low["largest_excess_percent"], max(gap)), (low["share_closed_percent"], share),
        (top["percent"], left[k]), (d["share_of_ours_in_3_to_100_GeV_percent"], rest))), "a 2p2h number is not what its spectra give"
    below, ours_is = rf"below ${EAVAIL}=0.4~\mathrm{{GeV}}$", "the five-observable result, summed over the other observables,"
    more, unc = sum(ours[:3]) - sum(cv[:3]), sum_sigma(proj["views"]["P-Eav"], (0, 1, 2))
    clear = more > 2 * unc                                                    # ANSWER.md, Part 1: more than twice its own uncertainty
    if hold and clear and 1 <= float(f"{share:.0f}") <= 99:
        part = "about half" if 45 <= share <= 55 else rf"about ${share:.0f}\%$"
        remains = (more - (sum(tot[:3]) - sum(cv[:3]))) / unc                 # director, 2026-12-23: what 2p2h leaves of the gap, in our uncertainties
        what_remains = (". What remains of the gap is less than our uncertainty." if remains < 0.5 else
                        ". What remains of the gap is about the size of our uncertainty." if remains <= 1.5 else ", so the origin of the rest is undetermined.")
        text = (rf"Adding 2p2h to the model closes {part} of the low-recoil gap. B{below[1:]}, the data exceed GENIE 2.12.10 by "
                rf"${min(gap):.1f}\%$ to ${max(gap):.1f}\%$, and adding the Valencia 2p2h contribution closes ${share:.0f}\%$ of the gap in the cross section "
                rf"integrated over this range (Fig.~\ref{{fig:modedecomp}}). These are central values. The gap is {with_sigma(more / sum(cv[:3]), unc / sum(cv[:3]))} "
                "of the GENIE 2.12.10 prediction. In this range, the largest remaining gap, relative to "
                rf"the prediction, is at ${interval(EAVAIL, EAV[k], EAV[k + 1], 'GeV')}$. In the \SI{{135}}{{MeV}} version of this analysis, we varied two GENIE pion "
                r"final-state-interaction parameters, for inelastic scattering and for absorption, one at a time by one standard deviation. Each moved the "
                r"prediction there by less than $1\%$" + what_remains)
        cap = f"Adding the Valencia 2p2h contribution to GENIE 2.12.10 closes {part} of the gap between {ours_is} and the central prediction, integrated {below}."
    else:
        x, y = ([a / b for a, b in zip(ours[:3], q)] for q in (cv, tot))
        text = (rf"B{below[1:]}, the ratio of our result to GENIE 2.12.10 is ${min(x):.2f}$ to ${max(x):.2f}$, and with the Valencia 2p2h contribution "
                rf"added it is ${min(y):.2f}$ to ${max(y):.2f}$ (Fig.~\ref{{fig:modedecomp}}). These are central values.")
        cap = f"{ours_is[0].upper()}{ours_is[1:]} compared with GENIE 2.12.10 without and with the Valencia 2p2h contribution."
    return {"vp-PASSAGE-2p2h": text, "vp-PASSAGE-2p2h-caption": cap, "vp-mec-overflow": f"{rest:.1f}"}


def sixteen(f: list, sigma: list, gcv: list, gmec: list, tune: list, nuwro: list, printed: list, misfit: dict | None = None) -> dict:
    """The sentences on the sixteen cells (R00 to R15) for any outcome, from their integrals, our uncertainties and the four hydrocarbon predictions:
    GENIE, GENIE with MEC, the prior, NuWro. ``printed`` holds the integrals as the table prints them. R00-R03 are the cells at low pT and low
    p-parallel, R04-R07 low and high, R08-R15 high pT; the first of each four is the low-recoil cell and the second the high-q3, high-W one."""
    assert all(len(x) == 16 for x in (f, sigma, gcv, gmec, tune, nuwro, printed)) and all(x > 0 for x in (*f, *sigma, *gcv, *gmec, *tune, *nuwro)), "not sixteen filled cells"
    hi = f.index(max(f))
    v = {}
    even = min(f[0], f[1]) > max(f[2], f[3]) and min(f[0], f[1]) >= 0.8 * max(f[0], f[1])
    n = f[4] / max(f[5:8])
    times = f"{n:.1f}" if n < 3 else f"{n:.0f}"
    first, times = "the first of these", f"holds ${printed[4]}$ in the same units, about ${times}$ times as much as the next." if even else f"holds about ${times}$ times as much as the next."
    v["vp-PASSAGE-r16-split"] = " ".join(x for ok, x in (
        (even, f"At low $p_T$ and low $p_\\parallel$, the two largest regions are the one with {hadronic_words(0)} and the one with {hadronic_words(1)}, at ${printed[0]}$ and ${printed[1]}\\times10^{{-40}}~\\mathrm{{cm}}^2$ per nucleon."),
        (n >= 1.5, rf"At low $p_T$ and high $p_\parallel$, {first if even else 'the region with ' + hadronic_words(4)} {times}")) if ok)
    below = sum(g[k] < f[k] for g in (gcv, gmec, tune, nuwro) for k in range(8, 16))
    some = rf"the four hydrocarbon predictions fall below our result in ${below}$ of $32$ comparisons in the eight high-$p_T$ regions"
    v["vp-PASSAGE-r16-below"] = "In central value, " + (r"all four hydrocarbon predictions lie below our result in every high-$p_T$ region" if below == 32 else some)
    v["vp-PASSAGE-r16-below-caption"] = "In central value, " + (
        r"all four hydrocarbon predictions lie below the unfolded integrals in every high-$p_T$ region" if below == 32 else some)
    v["vp-PASSAGE-r16-below-conclusions"] = (
        r"All four hydrocarbon generator predictions lie below the unfolded central values in every high-$p_T$ region" if below == 32 else "In central value, " + some)
    far = sorted((k for k in range(16) if all(abs(g[k] - f[k]) > 2 * sigma[k] for g in (gcv, gmec, tune, nuwro))), key=lambda k: -f[k])
    says = [("the region with the largest cross section, " if k == hi else "") + region_words(k) for k in far]
    scale = " by more than twice our uncertainty there, which we use as a scale rather than a significance claim."
    v["vp-PASSAGE-r16-far"] = ("In no region do all four miss" + scale if not far else f"All four miss one region{scale} It is {says[0]}." if len(far) == 1 else
                               f"All four miss two regions{scale} One is {says[0]}. The other is {says[1]}." if len(far) == 2 else
                               f"All four miss {len(far)} of the sixteen regions{scale} They are: {'; '.join(says[:-1])}; and {says[-1]}.")
    moved = [k for k in range(16) if abs(gmec[k] - gcv[k]) >= 0.1 * sigma[k]]                  # ANSWER.md, C6: less can't matter here
    closer = sum(abs(gmec[k] - f[k]) < abs(gcv[k] - f[k]) for k in moved)
    v["vp-PASSAGE-r16-mec"] = (f"Adding Valencia MEC moves the GENIE prediction closer to our result in ${closer}$ of the sixteen regions and farther from it "
                               f"in ${len(moved) - closer}$." + mec_misfit(moved, f, gcv, gmec, misfit or {}) + (f" In the remaining ${16 - len(moved)}$, it changes the prediction by less than a tenth of our uncertainty."
                                                               if len(moved) < 16 else ""))
    return v


def values(proj: dict, agr: dict, comp: dict, choices: dict = CHOICES, flux_ratio: float | None = OURS_OVER_REF7_FLUX,
           figs: dict | None = None) -> dict:
    check(proj, agr, comp)
    views, v = proj["views"], {}
    tot, m = views["TOT"], comp["with_minerva_M205"]
    f, s, prior, ratio = tot["f_B"][0], tot["sigma"][0], tot["prior_tune_v1"][0], m["integral_ratio"]
    v["vp-int"], v["vp-int-unc"] = power(f), f"{100 * s / f:.2f}"
    v["vp-int-dpct"], v["vp-int-dpct-within"] = f"{100 * abs(ratio - 1):.1f}", up(100 * abs(ratio - 1), 1)
    v["vp-int-dpct-whole"] = f"{100 * abs(ratio - 1):.0f}"                                    # Sec. 1's "to about N%"
    if flux_ratio is not None:
        v["vp-int-ratio-fluxcorr"] = f"{ratio * flux_ratio:.3f}"
    assert f / ratio > prior, "Ref. [7]'s total is not above the prior, and both are published inputs"
    above = f > prior
    v["vp-PASSAGE-over-prior"] = rf"exceeds the prior by ${percent(f / prior - 1)}\%$" if above else rf"is ${percent(1 - f / prior)}\%$ below the prior"
    v["vp-WORD-prior-gap"], v["vp-pub-over-prior-pct"] = "the excess" if above else "these differences", f"{100 * (f / ratio / prior - 1):.1f}"
    # the projections: the edge bins are the lowest and highest pT and the two highest p-parallel, as in the 135 MeV version
    one = comp["with_minerva_1D"]
    pt, pz = ([abs(x - 1) for x in one[k]["ratio"]] for k in ("P-pT", "P-pz"))
    inner, edge = max(pt[1:-1] + pz[:-2]), max(pt[0], pt[-1], *pz[-2:])
    assert (len(pt), len(pz)) == (14, 16)
    at_edge = {("p_T", PT[0], PT[1]): pt[0], ("p_T", PT[-2], PT[-1]): pt[-1], (r"p_\parallel", PZ[-3], PZ[-2]): pz[-2], (r"p_\parallel", PZ[-2], PZ[-1]): pz[-1]}
    v["vp-proj-edge-bin"] = interval(*max(at_edge, key=at_edge.get), "GeV") + "/c"
    v["vp-proj-peak-max"], v["vp-proj-edge-max"] = up(100 * inner, 1), up(100 * edge, 1)
    assert one["closer_of_30"] == one["P-pT"]["closer_to_minerva_than_to_the_prior"] + one["P-pz"]["closer_to_minerva_than_to_the_prior"] <= 30
    v["vp-slices-closer"] = str(one["closer_of_30"])
    v["vp-bins10"] = f"{100 * m['share_within_10_percent']:.0f}"
    p = m["difference_over_minerva_sigma"]
    v["vp-pull-mean"], v["vp-pull-sd"] = f"{p['mean']:.2f}", f"{p['spread']:.2f}"
    v["vp-PASSAGE-pull-hatched"] = hatched_bin({**m, "cells": comp["cells"]})
    assert m["distance_per_bin"]["bins"] == 205
    v["vp-dist-pub"] = f"{m['distance_per_bin']['value']:.2f}"
    shape = comp["shape_only"]
    assert (shape["bins"], shape["ndf"], shape["primary"]["covariance"]) == (len(views["M205"]["cells"]), shape["bins"] - 1, "MINERvA's"), "the degrees of freedom"
    v["vp-shape-ndf"] = str(shape["ndf"])
    v["vp-shape-chi2-pub"] = f"{shape['primary']['chi2']:.0f}"
    v["vp-PASSAGE-shape-ours"], v["vp-PASSAGE-agreement"] = shape_passage(shape), agreement_passage(agr)
    lr = comp["with_low_recoil"]
    assert lr["cells"] == [0, 1]
    side = ["higher" if x > 1 else "lower" for x in lr["ratio"]]                                  # both ratios are over MINERvA's value
    off = [rf"${100 * abs(x - 1):.1f}\pm{100 * u:.1f}\%$" for x, u in zip(lr["ratio"], lr["sigma_ours"], strict=True)]
    v["vp-PASSAGE-asc"] = f"{off[0]} and {off[1]} {side[0]}" if side[0] == side[1] else f"{off[0]} {side[0]} and {off[1]} {side[1]}"
    v["vp-asc-lo-ref"], v["vp-asc-hi-ref"] = (f"{100 * w:.1f}" for w in lr["sigma_minerva"])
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


# the sixteen cells' muon quadrants as v2_projection_compare.py names them, with each one's pT and p-parallel range and first cell
QUADRANTS = {"pT<0.7, p||<4.5": ([0.0, 0.7], [1.5, 4.5], 0), "pT<0.7, p||>4.5": ([0.0, 0.7], [4.5, 60.0], 4),
             "pT>0.7, p||<4.5": ([0.7, 4.5], [1.5, 4.5], 8), "pT>0.7, p||>4.5": ([0.7, 4.5], [4.5, 60.0], 12)}
NUMBER = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "all sixteen")
REPORTED = ("C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e", "C_total + C_resp + C_PL5D + DeltaC_e")           # in the data product, in Stage G


# the sixteen cells' uncertainty groups: (where, the key there, the words)
SOURCES = (("s1", "flux", "the flux"), ("s1", "interaction", "the interaction model"), ("s1", "detector", "the detector response"),
           ("s1", "lateral", "the muon kinematics"), ("s1", "normalization", "the normalization"), ("s1", "stat", "the statistics"),
           ("dp", "C_model_abs", "the starting shape"), ("dp", "C_resp", "the energy response"), ("dp", "C_PL5D", "the run periods"),
           ("dp", "DeltaC_e", "the scaling to the spread of the pseudo-experiments"))


def cell_sources(dp: dict, s1: dict) -> dict:
    """Sec. 5.3's words on the largest sources of the sixteen regions' uncertainty: the largest median and, if another source is the largest one in more
    regions, that one (Joseph and the director, 2026-12-28; before, every group with at least half of the largest median)."""
    cells = [f"R{k:02d}" for k in range(16)]
    rel = {"s1": s1["relative_sigma"], "dp": dp["relative_sigma"]}
    group = {w: [x[c] for c in cells] if isinstance(x, dict) else x for w, x in ((w, rel[at][k]) for at, k, w in SOURCES)}
    assert max(rel["s1"]["seed"]) == 0, "the training-seed term is not zero, and no group holds it"
    for k, total in enumerate(rel["dp"][REPORTED[0]]):
        assert abs(sum(x[k] ** 2 for x in group.values()) / total ** 2 - 1) < 1e-9, f"R{k:02d}: the groups do not add up to the total"
    med = {w: 100 * statistics.median(x) for w, x in group.items()}
    top = max(med, key=med.get)
    lead = [max(group, key=lambda w: group[w][k]) for k in range(16)]                         # the largest source in each region
    often = max(group, key=lambda w: (lead.count(w), med[w]))
    text = rf"{top[0].upper()}{top[1:]} has the largest median of all sources, ${med[top]:.2f}\%$"
    if often != top and lead.count(often) > lead.count(top):
        text += (f", but {often} is the largest source in {NUMBER[lead.count(often)]} regions, "
                 rf"where it reaches ${100 * max(group[often][k] for k in range(16) if lead[k] == often):.1f}\%$.")
    else:
        text += f", and it is the largest source in {NUMBER[lead.count(top)]} regions." if lead.count(top) > 1 else "."
    return {"vp-PASSAGE-r16-sources": text}


def neighbor_differences(cells: list, d: list) -> float:
    """The correlation between the differences from MINERvA in neighboring muon bins: the mean product over all pairs of bins that share an edge, of the
    differences less their mean, over their variance. Not the correlation of our covariance, which ``neighbors`` gives."""
    mean, at = statistics.fmean(d), {divmod(c, 16): x for c, x in zip(cells, d, strict=True)}
    pair = [(x - mean) * (at[n] - mean) for (i, j), x in at.items() for n in ((i + 1, j), (i, j + 1)) if n in at]
    return statistics.fmean(pair) / statistics.pvariance(d)


def chi2_limit(ndf: int) -> float:
    """The 95% point of chi2 with ``ndf`` degrees of freedom (Wilson and Hilferty's formula: within 0.01 of the exact 238.3 at 204)."""
    a = 2 / (9 * ndf)
    return ndf * (1 - a + 1.644854 * math.sqrt(a)) ** 3


def frozen_claims(proj: dict, comp: dict, figs: dict, dp: dict, g: dict) -> dict:
    """The six claims of the abstract and introduction, each with whether it may stay and the numbers that decide (ANSWER.md, Part 4). Nothing here
    is printed in the note and no claim is reworded here: one that fails goes to Joseph with its numbers.
    Claims 1, 2 and 5 are the sentences that Joseph approved on 2026-12-23 (DECISION-20261223-joseph-abstract-intro-v2.md), after the numbers were known.
    So their conditions only say whether the sentences are true of these files. They are not a test that was set in advance."""
    m, chi2, ndf = comp["with_minerva_M205"], comp["shape_only"]["primary"]["chi2"], comp["shape_only"]["ndf"]
    each = m["difference_over_minerva_sigma"]["each"]
    over, limit = [sum(abs(x) > k for x in each) for k in (1, 2)], chi2_limit(ndf)
    f, C, high = dp["f"], dp["matrices"][REPORTED[0]], range(8, 16)
    pred = {p["name"]: p["g"] for p in g["predictions"]}
    four = {n: pred[n] for n in ("genie_cv", "genie_mec", "mnvtune_v1", "nuwro")}
    below = sum(x[k] < f[k] for x in four.values() for k in high)
    unc = math.sqrt(sum(C[i][j] for i in high for j in high))
    summed = {n: sum(f[k] - x[k] for k in high) / unc for n, x in four.items()}
    least = min((f[k] - x[k]) / math.sqrt(C[k][k]) for x in four.values() for k in high)
    off, lag = abs(m["integral_ratio"] - 1), neighbor_differences(comp["cells"], each)
    e = figs["two_p_two_h"]
    (ours, cv, mec), low = (sum(e[k][:3]) for k in ("ours", "genie", "genie_mec")), sum_sigma(proj["views"]["P-Eav"], (0, 1, 2))
    share = e["below_0.4_GeV"]["share_closed_percent"]
    return {
        "1 the integral within 1% of MINERvA's, the shape off by more than their uncertainty": (off < 0.01 and chi2 > limit, {
            "difference of the integrals": off, "shape-only chi2 with MINERvA's covariance": chi2, "ndf": ndf, "95% limit": limit,
            "bins beyond MINERvA's uncertainty": over[0], "beyond twice it": over[1]}),
        "2 all four hydrocarbon predictions below our central values at high pT, in each of the eight regions": (below == 32, {
            "comparisons below the data, of 32": below, "summed over R08-R15, in our uncertainty": summed, "smallest of the 32, in our uncertainty": least}),
        "3 the integrated cross section to about N%": (off <= MINERVA_INTEGRAL and f"{100 * off:.0f}" != "0", {
            "difference of the integrals": off, "MINERvA's uncertainty": MINERVA_INTEGRAL, "N": f"{100 * off:.0f}"}),
        "4 a correlated shape difference of undetermined origin": (chi2 > ndf and lag > 0.14, {
            "shape-only chi2": chi2, "ndf": ndf, "correlation of the differences in neighboring bins": lag, "also needed": "no test has found the origin"}),
        "5 2p2h closes more than half of the gap below 0.4 GeV": (bool(e["below_0.4_GeV"]["sentences_hold"]) and 50 < share <= 100 and ours - cv > 2 * low, {
            "share closed, percent": share, "gap in our uncertainty": (ours - cv) / low, "remaining gap in our uncertainty": (ours - mec) / low}),
        "6 all four below in every high-pT cell, no calibrated significance": (below == 32, {
            "comparisons below the data, of 32": below, "also needed": "no calibrated test at 139.57 MeV exists"})}


def sixteen_of(dp: dict, g: dict, comp: dict, printed: dict, misfit: dict | None = None) -> dict:
    """``sixteen`` for the pinned data product and Stage G readout. Both must have the reported covariance, the predictions must be in the
    analysis definitions and on hydrocarbon, and the four quadrants' uncertainties must be the ones the projection found."""
    name = [f"R{k:02d}" for k in range(16)]
    assert [c["cell"] for c in dp["cells"]] == name, "the data product's cells are not R00 to R15"
    f, C = dp["f"], dp["matrices"][REPORTED[0]]
    assert set(comp["muon_quadrants"]) == set(QUADRANTS), "the projection's muon quadrants"
    for q, (pt, pz, k) in QUADRANTS.items():
        assert all((c["box"]["pt"], c["box"]["pz"]) == (pt, pz) for c in dp["cells"][k:k + 4]), f"{q}: the cells are not that quadrant's"
        own = math.sqrt(sum(C[i][j] for i in range(k, k + 4) for j in range(k, k + 4))) / sum(f[k:k + 4])
        there = comp["muon_quadrants"][q]
        assert abs(there["sigma_ours"] / (1 + there["difference"]) / own - 1) < 1e-8, f"{q}: the data product and the projection are not the same measurement"
    pred = {p["name"]: p for p in g["predictions"]}
    for n, words in (("genie_cv", "; CH, analysis definitions"), ("genie_mec", "; CH, analysis definitions"), ("mnvtune_v1", "the analysis MC truth: prior"),
                     ("nuwro", "; CH, run directly on hydrocarbon; analysis definitions")):
        p = pred[n]
        assert words in p["label"], f"{n}: the readout's label lacks '{words}'"
        assert p["reported_covariance"] == REPORTED[1] and p["cells"] == name, f"{n}: another covariance, or not the sixteen cells"
        assert all(abs(a / b - 1) < 1e-12 for a, b in zip(p["f"], f, strict=True)), f"{n}: compared with other integrals than the data product's"
    if "q3" in dp["cells"][0]["box"]:                                                       # the made-up cells have no hadronic limits
        check_region_words(dp["cells"])
    return sixteen(f, [math.sqrt(C[i][i]) for i in range(16)], *(pred[n]["g"] for n in ("genie_cv", "genie_mec", "mnvtune_v1", "nuwro")),
                   [printed[f"f-{n}"] for n in name], misfit)


def read_pinned(root: Path, pins: dict) -> dict:
    """The five readouts, each at its pinned sha256 and all of one projection."""
    assert tuple(sorted(pins)) == tuple(sorted(NAMES)), f"pinned: {sorted(pins)}; all of {sorted(NAMES)} are needed"
    d = {}
    for name, (path, sha) in pins.items():
        raw = (Path(root) / path).read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        assert got == sha, f"{path} has sha256 {got}, pinned {sha}"
        d[name] = json.loads(raw)
    c = d["controls"]
    assert (c["schema"], c["status"], c["pass"], c["failed"]) == ("v2-projection-controls/1", "PRELIMINARY", True, []), "the projection's controls did not all pass"
    assert c["outputs_sha256"]["projection.json"] == pins["projection"][1], "projection.json is not the one these controls are for"
    assert d["agreement"]["controls_sha256"] == pins["controls"][1], "the agreement and the comparison are of another projection"
    return d


def from_committed(root: Path, dp: dict, g: dict, s1: dict, printed: dict, pins: dict | None = None) -> dict:
    """What make_values_fived16.py adds to its values: nothing while no readout is pinned, otherwise every vp- key. ``dp``, ``g`` and ``s1`` are
    its own data product, Stage G readout and assembly readout, ``printed`` its values."""
    pins = PINS if pins is None else pins
    if not pins:
        return {}
    d = read_pinned(root, pins)
    v = values(d["projection"], d["agreement"], d["comparison"], figs=d["figures"])
    s = {**sixteen_of(dp, g, d["comparison"], printed, CELL_MISFIT if pins is PINS else None), **cell_sources(dp, s1)}
    assert not set(v) & set(s) and not (set(v) | set(s)) & set(printed), "a key made twice"
    return {**v, **s}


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
                                  "difference_over_minerva_sigma": {"mean": 0.123, "spread": 0.456, "each": [0.123] * 205}},
            "shape_only": {"bins": 205, "ndf": 204, "primary": {"covariance": "MINERvA's", "chi2": 432.1}, "secondary": {"printed": False}},
            "with_minerva_1D": {**one, "closer_of_30": 28},
            "with_low_recoil": {"cells": [0, 1], "ratio": [1.08, 1.05], "sigma_ours": [0.06, 0.05], "sigma_minerva": [0.07, 0.04]},
            "share_of_E_avail_below_0.8": {"share": 0.5, "sigma": 0.012},
            "muon_quadrants": {k: {"difference": x, "sigma_ours": 0.05 * (1 + x)} for k, x in zip(QUADRANTS, (0.021, -0.011, 0.004, 0.002))}}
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


def made_up_cells() -> tuple[dict, dict, dict, dict]:
    """A data product, a Stage G readout, an assembly readout and the printed integrals for the made-up quadrants: the four cells of a quadrant are fully correlated."""
    f = [q * 1e-40 for q in (2.0, 1.8, 0.3, 0.4, 5.0, 1.0, 0.5, 0.2, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 8.0, 1.0)]
    C = [[0.05 ** 2 * a * b if i // 4 == j // 4 else 0.0 for j, b in enumerate(f)] for i, a in enumerate(f)]
    name = [f"R{k:02d}" for k in range(16)]
    where = [(pt, pz) for pt, pz, _ in QUADRANTS.values() for _ in range(4)]
    dp = {"cells": [{"cell": n, "box": {"pt": pt, "pz": pz}} for n, (pt, pz) in zip(name, where)], "f": f, "matrices": {REPORTED[0]: C}}
    share = [0.6, 0.4, 0.3, 0.3, 0.3, 0.3, 0.2, 0.2, 0.1]
    share.append(math.sqrt(1 - sum(x * x for x in share)))
    rel = {"s1": {"seed": [0.0] * 16}, "dp": {REPORTED[0]: [0.05] * 16}}
    for (at, k, _), a in zip(SOURCES, share):
        rel[at][k] = [0.05 * a] * 16
    dp["relative_sigma"] = rel["dp"]
    g = {"predictions": [{"name": n, "label": t, "reported_covariance": REPORTED[1], "cells": name, "f": list(f), "g": [x * q for q in f]} for n, t, x in (
        ("genie_cv", "GENIE 2.12.10 CV, no MEC; CH, analysis definitions", 0.9), ("genie_mec", "GENIE 2.12.10 + Valencia MEC; CH, analysis definitions", 0.95),
        ("mnvtune_v1", "MINERvA Tune v1, the analysis MC truth: prior (not an independent prediction)", 0.92),
        ("nuwro", "NuWro 21.09; CH, run directly on hydrocarbon; analysis definitions", 0.93))]}
    return dp, g, {"relative_sigma": rel["s1"]}, {f"f-{n}": f"{q / 1e-40:.2f}" for n, q in zip(name, f)}


def source_and_claim_test(say) -> None:
    """The words on the largest sources of the cells' uncertainty, and the conditions on the frozen claims."""
    def sources(*share):
        dp, _, s1, _ = made_up_cells()
        rest = math.sqrt((1 - sum(x * x for x in share)) / (len(SOURCES) - len(share)))
        for (at, k, _), a in zip(SOURCES, [*share, *[rest] * (len(SOURCES) - len(share))]):
            (s1 if at == "s1" else dp)["relative_sigma"][k] = [0.05 * a] * 16
        return cell_sources(dp, s1)["vp-PASSAGE-r16-sources"]
    say(sources(0.95) == r"The flux has the largest median of all sources, $4.75\%$, and it is the largest source in all sixteen regions.", "one source largest everywhere")
    dp, _, s1, _ = made_up_cells()                                                          # the flux leads in the median, the starting shape in more regions
    for k in range(16):
        flux, shape = (0.7, 0.1) if k < 4 else (0.6, 0.65) if k < 9 else (0.6, 0.5)
        others = math.sqrt((1 - flux ** 2 - shape ** 2) / (len(SOURCES) - 2))
        for i, (at, key, w) in enumerate(SOURCES):
            alone = others if k < 9 else (0.61 if i == 1 + k % 5 else math.sqrt((1 - 0.6 ** 2 - 0.5 ** 2 - 0.61 ** 2) / (len(SOURCES) - 3)))
            (s1 if at == "s1" else dp)["relative_sigma"][key][k] = 0.05 * (flux if w == "the flux" else shape if w == "the starting shape" else alone)
    say(cell_sources(dp, s1)["vp-PASSAGE-r16-sources"] == r"The flux has the largest median of all sources, $3.00\%$, but the starting shape is the largest source in five regions, where it reaches $3.2\%$.",
        "another source is the largest one in more regions")
    for what, plant in (("a group missing from the total", lambda dp, s1: s1["relative_sigma"].update(stat=[0.0] * 16)),
                        ("a training-seed term", lambda dp, s1: s1["relative_sigma"].update(seed=[0.001] * 16))):
        dp, _, s1, _ = made_up_cells()
        plant(dp, s1)
        try:
            cell_sources(dp, s1)
            say(False, f"{what} was accepted")
        except AssertionError as exc:
            say(True, f"{what} is refused: {exc}")

    def claims(change=lambda proj, comp, dp, g: None, **kw):
        proj, _, comp = made_up()
        dp, g, _, _ = made_up_cells()
        for p in g["predictions"]:
            p["g"] = [0.8 * q for q in dp["f"]]
        each(comp, [0.2 * (-1) ** (c // 16 + c % 16) for c in comp["cells"]])
        comp["with_minerva_M205"].update(integral_ratio=1.008)
        change(proj, comp, dp, g)
        return "".join("NY"[ok] for ok, _ in frozen_claims(proj, comp, made_up_figures(proj, **{"below": (1.5, 1.5, 1.5), "closed": 0.6, **kw}), dp, g).values())

    def each(comp, x):
        comp["with_minerva_M205"]["difference_over_minerva_sigma"]["each"] = x
    row = [0.3 if c // 16 < 7 else -0.3 for c in made_up()[2]["cells"]]
    def shape(chi2):
        return lambda p, c, *_: c["shape_only"]["primary"].update(chi2=chi2)

    def total(ratio):
        return lambda p, c, *_: c["with_minerva_M205"].update(integral_ratio=ratio)
    say(abs(chi2_limit(204) - 238.32) < 0.01 and abs(chi2_limit(16) - 26.30) < 0.02, "the 95% point of chi2")
    say(claims() == "YYYNYY", "the claims on made-up numbers, with a shape chi2 above its limit and differences that alternate in sign")
    say(claims(shape(150.0)) == claims(shape(230.0)) == "NYYNYY", "a shape chi2 below its limit, also one above its degrees of freedom: claim 1 may not stay")
    say(claims(shape(245.0)) == "YYYNYY", "a shape chi2 just above its limit")
    say(claims(lambda p, c, *_: each(c, row)) == "YYYYYY", "differences that share a sign with their neighbors: claim 4 may stay")
    say(claims(lambda p, c, *_: (shape(150.0)(p, c), each(c, row))) == "NYYNYY", "the same with a small shape chi2: claims 1 and 4 may not")
    say(claims(lambda p, c, dp, g: g["predictions"][1]["g"].__setitem__(9, 1.1e-40)) == "YNYNYN", "one comparison above the data")
    say(claims(lambda p, c, dp, g: g["predictions"][1]["g"].__setitem__(9, 0.95e-40)) == "YYYNYY", "one below the data by less than twice our uncertainty: claim 2 may stay, it is about central values")
    say(claims(total(1.012)) == claims(total(0.988)) == "NYYNYY", "an integral 1.2% off, on either side: claim 1 may not stay, claim 3 may")
    say(claims(total(1.05)) == "NYNNYY" and claims(total(1.004)) == "YYNNYY", "an integral farther off than MINERvA's uncertainty, or an N of 0")
    say(claims(closed=0.7) == claims(closed=0.51) == "YYYNYY", "2p2h closes 70% or 51%: claim 5 may stay")
    say(claims(closed=0.48) == claims(closed=1.2) == claims(below=(1.02, 1.02, 1.02)) == "YYYNNY", "2p2h closes 48% or 120%, or the gap is small: it may not")
    cells = made_up()[2]["cells"]
    say(abs(neighbor_differences(cells, [(-1) ** (c // 16 + c % 16) for c in cells]) + 1) < 0.01 and neighbor_differences(cells, row) > 0.8, "the neighbor correlation: a checkerboard gives -1")


def hook_test(say) -> None:
    """``from_committed`` on made-up files in a temporary folder."""
    def run(change=lambda d, dp, g, printed, s1: None, after=lambda pins, folder: None):
        proj, agr, comp = made_up()
        d = {"projection": proj, "agreement": agr, "comparison": comp, "figures": made_up_figures(proj),
             "controls": {"schema": "v2-projection-controls/1", "status": "PRELIMINARY", "pass": True, "failed": [], "outputs_sha256": {}}}
        dp, g, s1, printed = made_up_cells()
        change(d, dp, g, printed, s1)
        with tempfile.TemporaryDirectory() as folder:
            pins = {}
            for name in ("projection", "controls", "agreement", "comparison", "figures"):        # each names the sha256 of the ones before it
                if name == "controls":
                    d[name]["outputs_sha256"].setdefault("projection.json", pins["projection"][1])
                elif name in ("agreement", "comparison") and d[name]["controls_sha256"] == "c":
                    d[name]["controls_sha256"] = pins["controls"][1]
                elif name == "figures":
                    d[name]["inputs_sha256"]["projection/controls.json"] = pins["controls"][1]
                raw = json.dumps(d[name], sort_keys=True).encode()
                (Path(folder) / f"{name}.json").write_bytes(raw)
                pins[name] = (f"{name}.json", hashlib.sha256(raw).hexdigest())
            after(pins, Path(folder))
            return from_committed(Path(folder), dp, g, s1, printed, pins)
    proj, agr, comp = made_up()
    dp, g, s1, printed = made_up_cells()
    c = [g["predictions"][k]["g"] for k in (0, 1, 2, 3)]
    want = {**values(proj, agr, comp, figs=made_up_figures(proj)),
            **sixteen(dp["f"], [0.05 * q for q in dp["f"]], *c, [printed[f"f-R{k:02d}"] for k in range(16)]), **cell_sources(dp, s1)}
    say(run() == want, "from files: the values of the three readouts, of the figures and of the sixteen cells")
    say(from_committed(Path("/nonexistent"), {}, {}, {}, {}, {}) == {}, "no pins: no file is read and no key is made")
    for what, change, after in (
            ("four of the five files", None, lambda p, _: p.pop("figures")), ("a wrong sha256", None, lambda p, _: p.update(agreement=(p["agreement"][0], "0" * 64))),
            ("a file changed after it was pinned", None, lambda _, f: (f / "comparison.json").write_text("{}")),
            ("controls that failed", lambda d, *_: d["controls"].update({"pass": False, "failed": ["4"]}), None),
            ("controls of another projection.json", lambda d, *_: d["controls"]["outputs_sha256"].update({"projection.json": "0" * 64}), None),
            ("an agreement and comparison of another projection", lambda d, *_: [d[k].update(controls_sha256="e") for k in ("agreement", "comparison")], None),
            ("a data product with another covariance", lambda d, dp, *_: dp["matrices"][REPORTED[0]][5].__setitem__(5, 1e-79), None),
            ("a data product with another integral", lambda d, dp, *_: dp["f"].__setitem__(14, 7e-40), None),
            ("cells in another order", lambda d, dp, *_: dp["cells"].reverse(), None),
            ("a cell of another quadrant", lambda d, dp, *_: dp["cells"][3]["box"].update(pz=[4.5, 60.0]), None),
            ("GENIE in its own definitions", lambda d, dp, g, *_: g["predictions"][0].update(label="GENIE 2.12.10 CV, no MEC"), None),
            ("a prediction compared with version 1's covariance", lambda d, dp, g, *_: g["predictions"][1].update(reported_covariance="C_total"), None),
            ("a prediction compared with other integrals", lambda d, dp, g, *_: g["predictions"][2]["f"].__setitem__(0, 1.9e-40), None),
            ("a vp- key that exists already", lambda d, dp, g, printed, _: printed.update({"vp-int": "1"}), None)):
        try:
            run(*(x for x in (change or (lambda *_: None), after or (lambda *_: None))))
            say(False, f"{what} was accepted")
        except AssertionError as exc:
            say(True, f"{what} is refused: {str(exc)[:110]}")
        except Exception as exc:                                              # a crash is not a refusal
            say(False, f"{what}: {type(exc).__name__}: {exc}")


def self_test() -> int:
    ok = True

    def say(good, what):
        nonlocal ok
        ok = ok and bool(good)
        print(f"  {'ok  ' if good else 'FAIL'} {what}")
    text = {k: "x" for k in CHOICES}
    v = values(*made_up(), choices=text, flux_ratio=0.988)
    want = {"vp-int": r"2.993\times10^{-38}", "vp-int-unc": "5.00", "vp-int-dpct": "1.0", "vp-int-dpct-within": "1.1", "vp-int-dpct-whole": "1", "vp-int-ratio-fluxcorr": "0.998",
            "vp-PASSAGE-over-prior": r"exceeds the prior by $10.0\%$", "vp-WORD-prior-gap": "the excess", "vp-pub-over-prior-pct": "8.9", "vp-proj-peak-max": "4.0", "vp-proj-edge-max": "7.0", "vp-proj-edge-bin": r"p_T<0.075~\mathrm{GeV}/c", "vp-slices-closer": "28",
            "vp-bins10": "95", "vp-pull-mean": "0.12", "vp-pull-sd": "0.46", "vp-dist-pub": "2.35", "vp-shape-chi2-pub": "432", "vp-shape-ndf": "204", "vp-prior-control": "passed", "vp-asc-lo-ref": "7.0", "vp-asc-hi-ref": "4.0",
            "vp-PASSAGE-asc": r"$8.0\pm6.0\%$ and $5.0\pm5.0\%$ higher", "vp-eav-below08": "50.0",
            "vp-eav-below08-unc": "1.2", "vp-quad-pub-max": "2.1", "vp-med-total": "5.00", "vp-med-flux": "3.00", "vp-med-lead": "3.00",
            "vp-WORD-med-lead": "the flux", "vp-eav-r-first": "1.20", "vp-eav-r-first-unc": "0.06", "vp-eav-r-mid-lo": "1.00", "vp-eav-r-mid-hi": "1.05",
            "vp-eav-r-high-lo": "1.15", "vp-eav-r-high-hi": "1.25", "vp-q3-r-low": "0.70", "vp-q3-bin-low": r"q_3<0.2~\mathrm{GeV}/c", "vp-WORD-q3-trend": "and rises from there",
            "vp-PASSAGE-eav-shape": "The available-energy spectrum peaks at low recoil, but in central value its ratio to the prior is highest toward both ends.",
            "vp-PASSAGE-w-low-recoil": r"Below $E_{\mathrm{avail}}=0.4~\mathrm{GeV}$, our result is $4.9\pm3.2\%$ above the prior. This is less than twice its uncertainty, "
            "so we do not say where in hadronic mass it lies.", "vp-w-range-max": r"W<1.1~\mathrm{GeV}"}
    for k, x in want.items():
        say(v.get(k) == x, f"{k} = {x}" + ("" if v.get(k) == x else f", not {v.get(k)}"))
    say("by no more than the limits we set in advance" in v["vp-PASSAGE-agreement"] and "none by more than twice" in v["vp-PASSAGE-agreement"]
        and v["vp-PASSAGE-agreement"].endswith(r"There, $22$ of the 205 bins differed by more than the uncertainty of Ref.~\cite{MINERvA:2021owq}, "
            "which is not the scale we use here. Our result in that version also left out events with no defined $q_3$ or $W$, which it now includes. They made up as much as $28\\%$ of a bin below $p_T=0.075~\\mathrm{GeV}/c$, up to $5.7\\%$ from $0.075$ to $0.15~\\mathrm{GeV}/c$, and at most $0.3\\%$ above that; these three ranges hold $7$, $1$, and $14$ of the $22$ bins."), "the agree passage")
    far = made_up()
    far[2]["with_minerva_M205"].update(integral_ratio=0.976)
    say(values(*far, choices=text, flux_ratio=0.988)["vp-int-dpct-whole"] == "2", "an integral 2.4% below Ref. [7]'s: about 2%")
    say("We give no value with our own" in v["vp-PASSAGE-shape-ours"] and "never covers" not in v["vp-PASSAGE-shape-ours"], "no chi2 with our covariance, and no caution, when its test failed")

    def differ(p, a, d1, d2):
        d = [2.5] * d2 + [1.5] * (d1 - d2) + [0.4] * (205 - d1)
        h = {"a": abs(a) <= 0.005, "b": d1 <= 10, "c": d2 == 0}
        p[1].update(integral_difference=a, difference_over_sigma=d, n_over_1_sigma=d1, n_over_2_sigma=d2, holds=h, agree=all(h.values()))
        return p
    for a, d1, d2 in ((0.006, 0, 0), (0.0, 11, 0), (0.0, 1, 1)):
        t = agreement_passage(differ(made_up(), a, d1, d2)[1])
        say("differs from muon-only OmniFold by more" in t and f"${d1}$ of the 205" in t and f"and ${d2}$ by more than twice" in t, f"one missed limit gives the differ passage {a, d1, d2}")
    t = agreement_passage(differ(made_up(), 0.006, 0, 0)[1])
    say("is done, including which observables it uses. We have not added it to the quoted uncertainty. We set these limits before" in t, "the differ passage's end")
    say("The largest" not in t, "no bin over one unit of uncertainty: no sentence on the largest differences")
    t = agreement_passage(differ(made_up(), 0.0, 1, 1)[1])
    say("The largest difference, in units of our result's uncertainty, is at $0" in t and ";" not in t, "one such bin: one is named")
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
    say(shape_passage(q).endswith("neither value is a probability. " + CAUTION), "the caution follows our chi2")
    say(v["vp-PASSAGE-pull-hatched"].endswith("poorly determined."), "a hatched bin within the color scale: no value")
    for x, other, shown in ((-4.23, 2.0, "-4.2"), (3.5, 5.0, None), (3.0, 2.0, None), (3.02, 2.0, "3.02"), (-5.04, -5.01, "-5.04"), (6.3, -5.0, "6.3")):
        c = made_up()[2]
        q, k = c["with_minerva_M205"]["difference_over_minerva_sigma"], c["cells"].index(216)
        q["each"] = [other if i == 7 else x if i == k else 0.0 for i in range(205)]
        q["mean"] = statistics.fmean(q["each"])
        t = hatched_bin({**c["with_minerva_M205"], "cells": c["cells"]})
        say(t.endswith(f"Its difference, ${shown}$, lies beyond the color scale.") if shown else t.endswith("poorly determined."),
            f"hatched bin at {x}, largest other {other}: " + (f"prints {shown}" if shown else "no value"))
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
    say("vp-int-ratio-fluxcorr" not in values(*made_up(), flux_ratio=None), "no flux ratio: no key")
    say(f"{100 * (1 - OURS_OVER_REF7_FLUX):.1f}" == "1.2" and x["vp-int-ratio-fluxcorr"] == "0.998", "our flux is 1.2% below Ref. [7]'s, as the note says")
    say(x["vp-PASSAGE-closer-to-truth"].startswith("We tested whether our result or muon-only OmniFold is closer to the truth with pseudo-experiments") and x["vp-PASSAGE-summed-closure"].startswith("The tests of the sixteen cells do not show how well the muon cross section is covered"), "the two set passages")
    y = made_up()
    z = values(*y, figs=made_up_figures(y[0]))
    t = z["vp-PASSAGE-2p2h"]
    say(t.startswith(r"Adding 2p2h to the model closes about half of the low-recoil gap. Below $E_{\mathrm{avail}}=0.4~\mathrm{GeV}$, the data exceed GENIE 2.12.10 by $10.0\%$ to $25.0\%$")
        and r"closes $50\%$ of the gap" in t and r"is at $E_{\mathrm{avail}}<0.1~\mathrm{GeV}$" in t and "undetermined" in t and z["vp-mec-overflow"] == "20.0"
        and re.search(r"These are central values\. The gap is \$[\d.]+\\pm[\d.]+\\%\$ of the GENIE 2\.12\.10 prediction\. In this range", t), "the 2p2h paragraph")
    say(z["vp-PASSAGE-2p2h-caption"] == "Adding the Valencia 2p2h contribution to GENIE 2.12.10 closes about half of the gap between the five-observable result, summed over "
        r"the other observables, and the central prediction, integrated below $E_{\mathrm{avail}}=0.4~\mathrm{GeV}$.", "the 2p2h caption")
    say(r"about $70\%$ of the low-recoil" in two_p_two_h(made_up_figures(y[0], closed=0.7), y[0], y[1])["vp-PASSAGE-2p2h"], "a share of 70% is not called half")
    for closed, remains, end in ((0.9, 0.35, ". What remains of the gap is less than our uncertainty."),
                                 (0.7, 1.05, ". What remains of the gap is about the size of our uncertainty."),
                                 (0.5, 1.75, ", so the origin of the rest is undetermined.")):
        g = made_up_figures(y[0], closed=closed)
        d = g["two_p_two_h"]
        left = (sum(d["ours"][:3]) - sum(d["genie_mec"][:3])) / sum_sigma(y[0]["views"]["P-Eav"], (0, 1, 2))
        say(abs(left - remains) < 0.01 and two_p_two_h(g, y[0], y[1])["vp-PASSAGE-2p2h"].endswith(r"moved the prediction there by less than $1\%$" + end),
            f"2p2h leaves {remains} of our uncertainty: the sentence for that")
    for what, kw in (("ours below GENIE in one bin", {"below": (1.25, 1.2, 0.95)}), ("2p2h closes more than the gap", {"closed": 1.2}), ("a share that rounds to 0%", {"closed": 0.004}),
                     ("a gap within its uncertainty", {"below": (1.03, 1.03, 1.03)})):
        u = two_p_two_h(made_up_figures(y[0], **kw), y[0], y[1])
        say(u["vp-PASSAGE-2p2h"].startswith(r"Below $E_{\mathrm{avail}}=0.4~\mathrm{GeV}$, the ratio of our result to GENIE 2.12.10 is $") and "undetermined" not in u["vp-PASSAGE-2p2h"]
            and "closes" not in u["vp-PASSAGE-2p2h-caption"], f"2p2h, {what}: the ratios alone")
    say(not [k for k in x if "mec" in k or "2p2h" in k], "no figures.json: no 2p2h number, so the build stops")

    def low(g):
        return g["two_p_two_h"]["below_0.4_GeV"]
    for what, kw, spoil in (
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

    def rise(ratios_of_row, sigma, rho=0.0):              # the same row with these uncertainties of its ratios and this correlation
        p = made_up()
        v = views(p, "J-Eav-q3")
        prior(p, "J-Eav-q3", [f / ratios_of_row[c - 21] if 21 <= c < 28 else q for c, f, q in zip(v["cells"], v["f_B"], v["prior_tune_v1"])])
        for k, c in enumerate(v["cells"]):
            if 21 <= c < 28:
                v["ratio_to_prior_sigma"][k], v["sigma"][k] = sigma[c - 21], sigma[c - 21] * v["prior_tune_v1"][k]
        v["correlation"] = [[1.0 if i == j else rho for j in range(49)] for i in range(49)]
        h = hadronic(p[0]["views"])
        return tuple(h[f"vp-{k}"] for k in ("q3-r-low", "q3-r-high", "q3-bin-high", "q3-rise-min", "q3-rise-max", "WORD-q3-size", "WORD-q3-trend"))
    up_a_little = [1.0, 1.01, 1.02, 1.03, 1.04, 1.05, 1.06]
    for row, rho, words, what in (
            ([0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3], None, "and rises from there", "every step up, by enough"),
            ([1.3, 1.2, 1.1, 1.0, 0.9, 0.8, 0.7], None, "and falls from there", "every step down, by enough"),
            ([0.7, 0.8, 0.9, 1.0, 0.95, 1.2, 1.3], None, "with no clear trend", "one step the other way"),
            (up_a_little, None, "with no clear trend", "every step up, but too little in all"),
            (up_a_little, 0.99, "and rises from there", "the same small rise between strongly correlated bins"),
            (up_a_little[::-1], None, "with no clear trend", "every step down, but too little in all")):
        say(trend(row, rho) == words, f"q3 trend, {what}: '{words}'")
    last, two, flat = r"q_3\geq2~\mathrm{GeV}/c", r"q_3\geq1.2~\mathrm{GeV}/c", "with no clear trend"
    for row, sigma, words, what in (                      # 0.1 and 0.1 give 0.1414 on a difference, 0.1 and 0.2 give 0.2236
            ([1.0, 1.0, 1.0, 1.1, 1.3, 1.25, 1.2], [0.1] * 7, ("1.00", "1.20", last, "1.41", "1.41", "about as large as its uncertainty", flat), "the last bin not the highest, and between one and two uncertainties up"),
            ([1.0, 1.0, 1.0, 1.1, 1.3, 1.2, 1.2], [0.1] * 5 + [0.2, 0.1], ("1.00", "1.20", two, "0.89", "1.41", "about as large as its uncertainty", flat), "two last bins with one printed ratio"),
            ([1.0, 1.0, 1.0, 1.1, 1.3, 1.3, 1.3], [0.1] * 5 + [0.5, 0.1], ("1.00", "1.30", r"q_3\geq0.8~\mathrm{GeV}/c", "0.59", "2.12", "not the same in all of these bins", flat), "three last bins that differ in size"),
            ([1.0, 1.0, 1.0, 1.1, 1.3, 1.2, 1.05], [0.1] * 7, ("1.00", "1.05", last, "0.35", "0.35", "small beside its uncertainty", flat), "a small rise"),
            ([1.0, 1.0, 1.0, 1.1, 1.05, 1.2, 1.25], [0.1] * 7, ("1.00", "1.25", last, "1.77", "1.77", "large beside its uncertainty", flat), "a rise beyond the limit"),
            ([1.0, 1.0, 1.0, 1.1, 1.3, 1.2, 0.9], [0.1] * 7, ("1.00", "0.90", last, "-0.71", "-0.71", "no rise", flat), "a last bin below the first")):
        got = rise(row, sigma)
        say(got == words, f"q3 rise, {what}: {got}")
    got = [rise([1.0, 1.0, 1.0, 1.1, 1.3, 1.2, 1.1], [0.1] * 7, rho)[3:6] for rho in (0.5, -0.5)]     # 0.1 up; the difference has 0.1, and 0.1732
    say(got == [("1.00", "1.00", "about as large as its uncertainty"), ("0.58", "0.58", "about as large as its uncertainty")], f"q3 rise, the correlation counts, with its sign: {got}")
    e_low = [views(made_up(), "P-Eav")["f_B"][0], *views(made_up(), "P-Eav")["prior_tune_v1"][1:]]
    peaks = "The available-energy spectrum peaks at low recoil"
    outcomes = (                                                                # {what: (a change, the key, how its text must start)}
        ("ours below the prior", lambda p: (p[2]["with_minerva_M205"].update(integral_ratio=0.9), prior(p, "TOT", [1.05 * views(p, "TOT")["f_B"][0]])),
         "vp-PASSAGE-over-prior", r"is $4.8\%$ below the prior"),
        ("an inner bin above the edges", lambda p: p[2]["with_minerva_1D"]["P-pT"]["ratio"].__setitem__(5, 1.3), "vp-proj-edge-max", "7.0"),
        ("the highest p-parallel bin the farthest off", lambda p: p[2]["with_minerva_1D"]["P-pz"]["ratio"].__setitem__(15, 0.8), "vp-proj-edge-bin", r"40\leq p_\parallel<60~\mathrm{GeV}/c"),
        ("low-recoil bins on two sides", lambda p: p[2]["with_low_recoil"].update(ratio=[1.05, 0.95]), "vp-PASSAGE-asc", r"$5.0\pm6.0\%$ higher and $5.0\pm5.0\%$ lower"),
        ("both low-recoil bins below", lambda p: p[2]["with_low_recoil"].update(ratio=[0.95, 0.95]), "vp-PASSAGE-asc", r"$5.0\pm6.0\%$ and $5.0\pm5.0\%$ lower"),
        ("no excess at the low end", lambda p: prior(p, "P-Eav", e_low), "vp-PASSAGE-eav-shape", peaks + r". Its largest ratio to the prior is $1.25\pm0.06$, at $E_{\mathrm{avail}}\geq3"),
        ("a middle ratio above one end's", lambda p: eav_ratio(p, 3, 1.18), "vp-PASSAGE-eav-shape", peaks + r". Its largest ratio to the prior is $1.25\pm0.06$, at $E_{\mathrm{avail}}\geq3"),
        ("the largest ratio at 0.8 to 1.5 GeV", lambda p: eav_ratio(p, 4, 1.3), "vp-PASSAGE-eav-shape", peaks + r". Its largest ratio to the prior is $1.30\pm"),
        ("a spectrum that peaks at 0.4 to 0.8 GeV", peak, "vp-PASSAGE-eav-shape", "In central value, the ratio of the available-energy spectrum to the prior is highest toward both ends."),
        ("neither a low peak nor an excess at the ends", lambda p: (peak(p), eav_ratio(p, 4, 1.3)), "vp-PASSAGE-eav-shape", "The largest ratio to the prior in the available-energy"),
        ("a low-recoil excess spread over W", lambda p: prior(p, "J-Eav-W", [x / 1.2 for x in views(p, "J-Eav-W")["f_B"]]), "vp-PASSAGE-w-low-recoil",
         r"Below $E_{\mathrm{avail}}=0.4~\mathrm{GeV}$, our result is $20.0\pm3.7\%$ above the prior. Under the simulated response, no single interval"),
        ("a low-recoil excess mainly at low W", lambda p: prior(p, "J-Eav-W", [x / (2 if c % 6 == 0 else 1.01) for c, x in enumerate(views(p, "J-Eav-W")["f_B"])]), "vp-PASSAGE-w-low-recoil",
         r"Below $E_{\mathrm{avail}}=0.4~\mathrm{GeV}$, our result is $10.1\pm3.4\%$ above the prior. Under the simulated response, the low-recoil excess lies mainly at \mbox{$W<1.1"),
        ("the same in the caption", lambda p: prior(p, "J-Eav-W", [x / 1.2 for x in views(p, "J-Eav-W")["f_B"]]), "vp-PASSAGE-w-caption", "Under the simulated response, no single interval"),
        ("a low-recoil excess within its uncertainty: the caption", lambda p: prior(p, "J-Eav-W", [x / 1.02 for x in views(p, "J-Eav-W")["f_B"]]), "vp-PASSAGE-w-caption",
         "The five-observable result, summed over the other observables, compared with"),
        ("no low-recoil excess at all: the caption", lambda p: prior(p, "J-Eav-W", [x / 0.9 for x in views(p, "J-Eav-W")["f_B"]]), "vp-PASSAGE-w-caption",
         "The five-observable result, summed over the other observables, compared with"),
        ("a difference of 0.503%", lambda p: differ(p, 0.00503, 0, 0), "vp-PASSAGE-agreement",
         r"Our result differs from muon-only OmniFold by more than the limits we set in advance. The integrals differ by $0.503\%$"))
    for what, change, key, start in outcomes:
        p = made_up()
        change(p)
        t = values(*p)[key]
        say(t.startswith(start), f"{what}: '{t[:110]}'")
    p = made_up()
    prior(p, "J-Eav-W", [x / 0.9 for x in views(p, "J-Eav-W")["f_B"]])
    say(values(*p)["vp-PASSAGE-w-low-recoil"].endswith(r"\%$ below the prior, so there is no low-recoil excess to locate."), "no low-recoil excess at all: said, and no place named")
    for r, end in ((1.04, "This is less than twice its uncertainty, so we do not say where in hadronic mass it lies."), (1.3, "prior")):
        p = made_up()
        prior(p, "J-Eav-W", [x / r for x in views(p, "J-Eav-W")["f_B"]])
        t = values(*p)["vp-PASSAGE-w-low-recoil"]
        say((end in t) and ("no single interval" in t) == (r == 1.3), f"an excess of {100 * (r - 1):.0f}%: '{t[:150]}'")
    say(with_sigma(0.0204, 0.01) == r"$2.04\pm1.00\%$" and with_sigma(0.2, 0.03) == r"$20.0\pm3.0\%$", "an excess just above twice its uncertainty prints so")
    say("$1$ of the 205 bins differs by" in agreement_passage(differ(made_up(), 0.0, 1, 1)[1]), "one bin differs, two bins differ")
    f = [2.0, 1.8, 0.3, 0.4, 5.0, 1.0, 0.5, 0.2, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 8.0, 1.0]
    text16 = [f"{q:.2f}" for q in f]

    def cells(f=f, a=0.9, b=0.95, c=0.92, sig=0.05, d=0.93, misfit=None):
        return sixteen(f, [sig * q for q in f], [a * q for q in f], [b * q for q in f], [c * q for q in f], [d * q for q in f], text16, misfit)
    t = cells()
    say(r"at $2.00$ and $1.80\times10^{-40}~\mathrm{cm}^2$ per nucleon." in t["vp-PASSAGE-r16-split"] and "holds $5.00$ in the same units, about $5$ times" in t["vp-PASSAGE-r16-split"], "both sentences on the split")
    u = cells([2.0, 1.5, *f[2:]])["vp-PASSAGE-r16-split"]
    say(u.startswith(r"At low $p_T$ and high $p_\parallel$, the region with low $E_{\mathrm{avail}}$ and low $q_3$ holds") and "largest" not in u and "units" not in u, "R01 below 80% of R00: that sentence goes")
    say("largest" not in cells([2.0, 1.8, 1.9, 0.4, *f[4:]])["vp-PASSAGE-r16-split"], "a third cell between them: the same")
    say("about $1.5$ times" in cells([*f[:4], 1.52, *f[5:]])["vp-PASSAGE-r16-split"], "a ratio below 3 keeps one decimal")
    say(cells([2.0, 1.0, 0.3, 0.4, 1.2, *f[5:]])["vp-PASSAGE-r16-split"] == "", "neither: no sentence")
    say(all("every high-$p_T$ region" in t[k] for k in ("vp-PASSAGE-r16-below", "vp-PASSAGE-r16-below-caption", "vp-PASSAGE-r16-below-conclusions")), "all 32 below")
    say("in $24$ of $32$ comparisons" in cells(d=1.05)["vp-PASSAGE-r16-below"] and "All four" not in cells(d=1.05)["vp-PASSAGE-r16-below-conclusions"], "NuWro alone above our result")
    say(cells(sig=0.02, d=0.97)["vp-PASSAGE-r16-far"].startswith("In no region do all four miss"), "NuWro alone within twice our uncertainty")
    u = cells(b=1.05)
    say(all("fall below our result in $24$ of $32$ comparisons" in u[k] for k in ("vp-PASSAGE-r16-below", "vp-PASSAGE-r16-below-caption", "vp-PASSAGE-r16-below-conclusions")), "24 of 32 below")
    say(t["vp-PASSAGE-r16-far"].startswith("In no region do all four miss") and cells(sig=0.02)["vp-PASSAGE-r16-far"].startswith("All four miss 16 of the sixteen regions"), "cells that all four miss by more than twice our uncertainty")
    one = sixteen(f, [0.02 * q if k == 8 else q for k, q in enumerate(f)], *([x * q for q in f] for x in (0.9, 0.95, 0.92, 0.93)), text16)["vp-PASSAGE-r16-far"]
    say(one.startswith("All four miss one region by more") and one.endswith("It is " + region_words(8) + "."), "one such region")
    two = sixteen(f, [0.02 * q if k in (8, 14) else q for k, q in enumerate(f)], *([x * q for q in f] for x in (0.9, 0.95, 0.92, 0.93)), text16)["vp-PASSAGE-r16-far"]
    say("One is the region with the largest cross section, " + region_words(14) + ". The other is " + region_words(8) + "." in two, "two such regions, the larger first")
    boxes = [{"cell": f"R{k:02d}", "box": {**{a: ({"<": [0, v[1]], ">": [v[1], 100], None: [0, 100]}[REGION_LIMITS[k].get(a)]) for a, v in REGION_AXES.items()},
                                           "pt": [0.7, 4.5] if k > 7 else [0, 0.7], "pz": [4.5, 60] if k // 4 in (1, 3) else [1.5, 4.5]}} for k in range(16)]
    check_region_words(boxes)
    boxes[3]["box"]["W"] = [0, 1.8]
    try:
        check_region_words(boxes); say(False, "words that are not the box's are refused")
    except AssertionError as e:
        say("R03" in str(e), "words that are not the box's are refused")
    say("in $16$ of the sixteen regions and farther from it in $0$." in t["vp-PASSAGE-r16-mec"] and "in $0$ of the sixteen regions and farther from it in $16$." in cells(b=1.2)["vp-PASSAGE-r16-mec"]
        and "In the remaining" not in t["vp-PASSAGE-r16-mec"], "MEC closer or farther")
    say(MEC_MISFIT in cells(misfit={"R07": 10.1})["vp-PASSAGE-r16-mec"], "both differences in R07 smaller than the misfit: the sentence")
    say(MEC_MISFIT not in cells(misfit={"R07": 9.9})["vp-PASSAGE-r16-mec"] and MEC_MISFIT not in cells(b=0.904, misfit={"R07": 10.1})["vp-PASSAGE-r16-mec"],
        "one difference in R07 larger, or R07 not counted: no sentence")
    try:
        cells(misfit={"R07": 10.1, "R10": 10.1}); say(False, "a second such cell is refused")
    except AssertionError as e:
        say("names R07 only" in str(e), "a second such cell is refused")
    say(cells(b=0.904)["vp-PASSAGE-r16-mec"].endswith("in $0$. In the remaining $16$, it changes the prediction by less than a tenth of our uncertainty."), "MEC changes almost nothing")
    source_and_claim_test(say)
    say(percent(0.0004) == "0.04" and percent(0.1) == "10.0", "a percentage never prints as 0.0 when it isn't zero")
    plants = (
        ("another schema", lambda p: p[0].update(schema="x")), ("the 135 MeV definition", lambda p: p[0].update(definition="135")),
        ("two different projections", lambda p: p[1].update(controls_sha256="d")), ("a missing binning", lambda p: p[0]["views"].pop("LR")),
        ("204 muon bins", lambda p: [x.pop() for x in (views(p, "M205")["cells"], views(p, "M205")["f_B"], views(p, "M205")["sigma"], p[1]["cells"], p[2]["cells"])]),
        ("a blank projection bin", lambda p: views(p, "P-pT").update(cells=[*range(13), 14])),
        ("a total that is not the bins' sum", lambda p: views(p, "TOT").update(f_B=[4e-38])),
        ("a verdict against its numbers", lambda p: p[1].update(agree=False)),
        ("a bin count against its bins", lambda p: p[1].update(n_over_1_sigma=3)),
        ("a prior above Ref. [7]'s total", lambda p: views(p, "TOT").update(prior_tune_v1=[9e-38])),
        ("203 degrees of freedom", lambda p: p[2]["shape_only"].update(ndf=203)),
        ("a starting-shape term without its label", lambda p: p[0]["notes"].update(C_model="positive control: None")),
        ("a share that is not the spectrum's", lambda p: p[2]["share_of_E_avail_below_0.8"].update(share=0.4)),
        ("a mean that is not the 205 differences'", lambda p: p[2]["with_minerva_M205"]["difference_over_minerva_sigma"].update(mean=0.2)),
        ("204 differences from MINERvA", lambda p: p[2]["with_minerva_M205"]["difference_over_minerva_sigma"]["each"].pop()),
        ("a seed term", lambda p: views(p, "M205")["sigma_by_block"]["seed"].__setitem__(4, 1e-42)),
        ("an unknown group", lambda p: views(p, "M205")["sigma_by_block"].update(new=[0.0] * 205)),
        ("groups that miss part of the total", lambda p: views(p, "M205")["sigma_by_block"].update(stat=[0.0] * 205)),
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
    hook_test(say)
    print(f"VALUES-PROJECTION SELF-TEST :: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    if argv[:1] == ["--keys"] and argv[1:]:
        y = made_up()
        made = {**values(*y, flux_ratio=1.0, figs=made_up_figures(y[0])), **sixteen(*([1.0] * 16 for _ in range(6)), ["1"] * 16),
                **cell_sources(*made_up_cells()[0:3:2])}
        for k in missing([Path(p).read_text(encoding="utf-8") for p in argv[1:]], made):
            print(k)
        return 0
    if argv == ["--claims"]:
        if not PINS:
            print("no readout is pinned")
            return 1
        import make_values_note as mvn                                 # the note's own data product and Stage G readout, at 139.57 MeV
        d, own = read_pinned(mvn.ROOT, PINS), mvn.load(mvn.ROOT, mvn.PINS)
        sixteen_of(own["dp"], own["g"], d["comparison"], {f"f-R{k:02d}": "" for k in range(16)})             # one measurement
        for claim, (stays, why) in frozen_claims(d["projection"], d["comparison"], d["figures"], own["dp"], own["g"]).items():
            print(f"{'may stay' if stays else 'FAILS: to Joseph, with the numbers'}: {claim}: {json.dumps(why)}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
