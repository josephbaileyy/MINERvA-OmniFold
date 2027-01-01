#!/usr/bin/env python3
"""Tie the paper's Sec. IV printed values, and the note values moved from it, to their committed receipts (PRD release
audit ea939701, G11).

Each check finds one printed value in the note's values.tex, sec3_strategy.tex, sec5_xsec.tex, records_noteapp_supplementary.tex
and the other built sources it loads, or in the primer's primer_body.tex, recomputes it
from the committed receipt that backs it, and compares at the printed precision: |computed - printed| <= half a unit in
the printed last digit ("round"), or printed - one unit <= computed < printed ("below", for "below X%": true, and tight
to one unit). "round-3dp-source" is "round" for a record that prints only 3 dp: the whole interval the record's value
stands for (+-0.0005) must round to the printed value, so a record on a rounding boundary fails instead of guessing. LaTeX comments are removed first, so a sentence kept only in a comment is not found. A value that cannot
be located, or a receipt key that is missing, is a failure. Release-reproducible values are checked by
publication/release/figs/fig_numbers.py instead; this covers the Sec. IV values the release cannot recompute.

Register round r18 (DECISION-20261025-joseph-r18-history-to-note.md item 1) moved the history of the two superseded
2D statistical bands out of the paper. Its bound values were then found where they printed, in the note: the two-sigma
nominal of the earlier band's test in sec_validation.tex (erf(2/sqrt 2), as a fraction; its check was dropped on
2026-11-28 with that file, which no built document inputs and whose value prints nowhere built, DECISION-20261127
sec. 6); the post hoc rescoring against
the rebuilt band, in sec_validation.tex until the deep restructure (DECISION-20261118) moved it verbatim to App. I's
app:devhistory-band in app_devhistory.tex (move rows CV-VA02..VA04; the same receipt, rescore_vl169_toys_vl170.json, as
fractions), whose check was dropped on 2026-11-27 with that file, which no built document inputs (DECISION-20261127,
option (c)); and the earlier
band's C2 as \\covTwoDCTwo in values.tex (the macro the note prints; the paper's percent form is no longer printed).
The targeted round of 2026-11-03 moved the paper's background-closure paragraph (Sec. IV D) to the note, so its four
bound values (VL149, VL151, VL152) were found in sec_5d.tex's sec:val-negweight, with the residual of the other
(E_avail, W) cells. sec_5d.tex has not been built since the journal-voice rewrite, and the values print in App. B
(appB_negweight.tex), where these checks are re-anchored (DECISION-20261127 sec. 6, 2026-11-28); the restructure
(DECISION-20261207, PR #2) moved App. B verbatim into sec3_strategy.tex. The regularization
bias's sec_5d copy is dropped, because its App. C check remains.

The short paper (main_paper.tex, paper_body.tex) was retired on 2026-11-21 (docs/POST_PUBLICATION_REORG_PLAN.md, family
"short paper"). Its values bind where they still print, from the same receipts (the statistical block median left on
2026-12-23, when Table tab:uq became generated): the high-W regularization bias in sec:val-departure and the earlier
estimator's lowest 68% coverage under the rate reduction (s5c tier S) in sec:coverage-5d (records_noteapp_statmethods.tex); the
withheld-shape range and its "about half of the cells" in the primer (primer_body.tex).

  python3 check_sec4_receipts.py              # exit 0 only if every check passes
  python3 check_sec4_receipts.py --self-test  # each printed value perturbed by one unit must be rejected

The receipts live in the canonical repository (docs/orchestration/state/). In the canonical layout
(<repo>/docs/analysis-note/) a missing receipts directory is a FAILURE. Anywhere else (the standalone note repository,
where this file sits at the repository root) the check reports SKIP and exits 0; the canonical build enforces it.
"""
from __future__ import annotations

import ast
import functools
import gzip
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

import coverage139_rows

HERE = Path(__file__).resolve().parent
# Only the canonical layout <repo>/docs/analysis-note/ has receipts at <repo>/docs/orchestration/state/, and there they
# are required. Anywhere else (the standalone note repository) there is nothing to check, and no unrelated directory may
# be picked up instead.
CANONICAL = HERE.name == "analysis-note" and HERE.parent.name == "docs"
STATE = HERE.parents[1] / "docs/orchestration/state" if CANONICAL else HERE / ".no-receipts-outside-the-canonical-layout"


# Q1b (note-exec, 2026-12-09): the self-test evaluates the same records about a thousand times. Each parse below is
# cached on the CONTENT it parses (the text or bytes read on this call), never on a path: a plant that rewrites a file
# or a source string in place is a different key and is parsed afresh. A cached JSON object is shared between callers,
# who only read it (plants deep-copy first); test_check_sec4_receipts.py checks after a full self-test that every cached
# object still equals a fresh parse of its key.
_JSON_CACHE: dict = {}


def _json(raw):
    """json.loads(raw) for a str or bytes, cached on that content."""
    hit = _JSON_CACHE.get(raw)
    if hit is None:
        if len(_JSON_CACHE) >= 1024:
            _JSON_CACHE.clear()
        hit = _JSON_CACHE[raw] = json.loads(raw)
    return hit


@functools.lru_cache(maxsize=1024)
def _ws(s: str) -> str:
    """re.sub(r"\\s+", " ", s), cached on the string's content."""
    return re.sub(r"\s+", " ", s)


@functools.lru_cache(maxsize=256)
def _wsj(s: str) -> str:
    """" ".join(s.split()), cached on the string's content."""
    return " ".join(s.split())


def receipt(rel: str) -> dict:
    """A committed JSON receipt; a `.json.gz` one (the Stage F rebuild commits its budget gzipped) is read by suffix."""
    path = STATE / rel
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return json.load(fh)
    return _json(path.read_text())


# Q_R, the refined 2D covariance adopted with E_R (DECISION-20261024-joseph-adopt-re2-2d-refined.md item 1): RE-2 part C's
# budget, committed gzipped (RE2-PARTC-REPORT.md sec. 3; gunzip -c gives bbe13622..., as partc-r2/SHA256SUMS lists).
# Repointed at integration as RE2-DECLARATION-C sec. 6.4 says; before, the Stage F rebuild's Q budget
# (2d-closeout/stageF/rebuild/outputs/outA/budget_Q.json.gz).
# G2R (DECISION-20261114-joseph-d1-g2r-adopted.md; the director's ruling of 2026-11-15, re-key every printed Q_R value):
# repointed to RE-2-shapes run 2 (C_new), merged at main d58d0d18 by #1167; its SHA256SUMS lists ./outA/budget_Q.json
# (gunzip of the committed .gz gives 7ed733c6...); g2r-integration/README.md. Before, RE-2 part C's budget:
# 2d-closeout/stageF/methods/re2/run/partc_r2/partc-r2/outA/budget_Q.json.gz.
BUDGET_Q = "measurement-paper/5d-community-20261024/fd/receipts-cov2d/g2r/re2shapes/run2/g2r/outA/budget_Q.json.gz"


def ev(name: str) -> bool:
    return bool(re.fullmatch(r"EW\d+", name))


def highest_w(name: str) -> bool:  # the W catch column of the 7 x 6 (E_avail, W) grid: EW5, EW11, ..., EW41
    return ev(name) and int(name[2:]) % 6 == 5


def stat_median():
    # Q_R's statistical block (S1, 300 replicas at seed 42, refined arm), RE-2 part C
    return receipt(BUDGET_Q)["stat"]["median_pct"]


def total_median():
    # Q_R = S5_R total + C_PL_R (adopted 2026-10-24, DECISION-20261024-joseph-adopt-re2-2d-refined.md)
    return receipt(BUDGET_Q)["Q"]["median_pct"]


def total_integral():
    # Q_R's width-weighted total sigma on the integrated cross section (same definition as Q's, J3 C2, DECISION-20261018)
    return receipt(BUDGET_Q)["Q"]["integral_sigma_pct"]


def rescore(key):
    return 100.0 * receipt("ki84-rebuild-20261006/rescore_vl169_toys_vl170.json")["vl170"][key]


def interim(key):
    return receipt("coverage-2d-20261005/interim_score.json")["result"][key]


def purity_bias_range():  # VL149: purity-method nominal-truth bias, the highest-W column without its corner cell EW41
    worst = receipt("s5c/d1/d1_summary.json")["groups"]["split_F2"]["worst"]
    v = [abs(c["mean_rel_pct"]) for c in worst if highest_w(c["name"]) and c["name"] != "EW41"]
    assert len(v) == 6, "the receipt's worst list no longer holds the six other highest-W cells"
    return min(v), max(v)


def tilt_coverage68_min():  # s5c tier S (OUTCOME-20260925-s5c-tier-s-futility-fail.md): the E_avail tilt's lowest 68% coverage
    return next(g for g in receipt("s5c/tier_s/interim_400.json")["grid"] if g["truth"] == "eavail_tilt")["coverage68_min"]


def dev():
    return receipt("s5n/stage1/dev_receipt.json")


def negweight_highw_range():  # VL151: negative-weight treatment, the highest-W column (its corner cell included)
    v = [abs(c["mean_rel_pct"]) for c in dev()["grid"]["C3_nominal"]["high_W"].values()]
    return min(v), max(v)


def negweight_other_ew_max():  # VL151: negative-weight treatment, the other (E_avail, W) cells
    d = dev()
    pf, names = d["grid"]["C3_nominal"]["per_functional"]["mean_rel"], d["functional_names"]
    return max(100.0 * abs(v) for v, n in zip(pf, names) if ev(n) and not highest_w(n))


def negweight_joint_max():  # VL151: largest residual over the joint (J) cells; per_functional.mean_rel is a fraction
    d = dev()
    pf, names = d["grid"]["C3_nominal"]["per_functional"]["mean_rel"], d["functional_names"]
    hw = d["grid"]["C3_nominal"]["high_W"]
    i = names.index("EW41")
    assert abs(100.0 * pf[i] - hw["EW41"]["mean_rel_pct"]) < 1e-9, "per_functional.mean_rel is not a fraction"
    return max(100.0 * abs(v) for v, n in zip(pf, names) if n.startswith("J"))


def regularization_max():  # VL151: GiBUU/GENIE E_avail shape, largest high-W departure
    return max(abs(v["mean_rel_pct"]) for v in dev()["grid"]["C4_eavail_shape"]["high_W"].values())


def shapes_range():  # VL154 A4: worst (E_avail, W) cell for each withheld shape, joint-test estimator
    pts = receipt("s5e/cand/assess_receipt.json")["points"]
    v = [pts[w]["ew_max_abs_pct"] for w in ("W1", "W2", "W3")]
    return min(v), max(v)


def half_of_cells():  # VL154 A4: cells whose model dependence is within the adopted sigma, of 42
    return receipt("s5e/cand/assess_receipt.json")["A4"]["n_useful_cells"] / 42.0


# 2026-12-12 (Q12, note-exec; director-note's work order): Fig. bkg-residual-note's right-hand arm is the multidimensional
# refined estimator's nominal closure, s5e candidate R on 40 fresh background-inclusive experiments (assess_receipt.json
# points.nominal; OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md :52, :79). Its rows read the receipt only at the
# sha the figure was drawn from (note-q12-fig2-20261212, tools/make_fig2_final.py via m3_common.INPUTS); any other bytes
# give -1, which no printed value matches.
S5E_ASSESS_REL = "s5e/cand/assess_receipt.json"
S5E_ASSESS_SHA = "84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c"


def s5e_nominal(key: str) -> float:
    raw = (STATE / S5E_ASSESS_REL).read_bytes()
    if hashlib.sha256(raw).hexdigest() != S5E_ASSESS_SHA:
        return -1.0
    return json.loads(raw)["points"]["nominal"][key]


def _q12_final_meets(s: dict[str, str]) -> bool:  # no |t| > 3.6 for the final arm; the low-capacity arm has some, in J
    d = dev()
    pf, names = d["grid"]["C3_nominal"]["per_functional"], d["functional_names"]
    lowcap_j = sum(1 for n, m, e in zip(names, pf["mean_rel"], pf["se_rel"]) if n.startswith("J") and abs(m / e) > 3.6)
    return s5e_nominal("n_abs_t_gt_3.6") == 0 and s5e_nominal("n") == 40 and lowcap_j > 0


# Option (i) (Joseph, 2026-11-24): our 2D grid stays the analysis grid, and every comparison with the published result is
# made on the paper's pT edges (0.075/0.325/0.475). ibu-chi's regenA (PR #1322, merge 7c7a3cfb) regenerated those
# comparisons as records; READINGS.md maps each value to where the note prints it. The checks below bind the printed
# values to the regenA records of E (E_R on the paper's edges), so a later regeneration that moves one fails here.
REGEN_A = "ibu-chi2-20261123/regenA"


def regen_a_number(rel: str, pattern: str) -> float:
    """One number from a committed regenA text record: the pattern must match exactly once."""
    m = re.findall(pattern, (STATE / REGEN_A / rel).read_text())
    if len(m) != 1:
        raise ValueError(f"{REGEN_A}/{rel}: {pattern!r} matched {len(m)} times (expected 1)")
    return float(m[0])


def regen_a_pull(which: str) -> float:  # P1a: per-bin pull mean or RMS against the published TotalCovariance
    mean, rms = (regen_a_number("out/e_P1a_chi2_paperonly.log", r"pull mean / rms\s*:\s*([0-9.]+) / [0-9.]+"),
                 regen_a_number("out/e_P1a_chi2_paperonly.log", r"pull mean / rms\s*:\s*[0-9.]+ / ([0-9.]+)"))
    return {"mean": mean, "rms": rms}[which]


def regen_a_tension(pattern: str) -> float:  # P4: tension_report.txt (diagonal-only distance; norm/shape split)
    return regen_a_number("out/e/tension_report.txt", pattern)


def regen_a_windows() -> dict:  # P7: agreement_windows_receipt.py on E
    return receipt(f"{REGEN_A}/out/e/RECEIPT-agreement-windows.json")


def regen_a_median() -> float:
    """The median per-bin ratio at full precision. The P7 receipt stores it rounded to 4 dp, which sits on the 3-dp
    printing boundary (1.0075); receipts/median_fullprec.py recomputes it with the producer's definition and checks
    that its 4-dp rounding equals the stored value. Both are required here."""
    full = regen_a_number("receipts/median_fullprec.out", r"(?m)^e: median=([0-9.]+) ")
    stored = regen_a_windows()["results"]["median_bin_ratio"]
    if round(full, 4) != stored:
        raise ValueError(f"median_fullprec.out ({full}) does not round to the P7 receipt's {stored}")
    return full


def regen_a_within(pct: int) -> float:  # percent of the 205 reported bins within pct%, from the count (not the 1-dp %)
    w = regen_a_windows()["results"][f"within_{pct}_percent"]
    assert abs(100.0 * w["count"] / 205 - w["percent"]) < 0.05, "count and percent disagree in the P7 receipt"
    return 100.0 * w["count"] / 205


def regen_a_ratio_tot() -> float:  # P7: integral ratio ours/published over the reported cells (\ratioTot)
    return regen_a_windows()["headline_totals_oi130"]["values"]["ratio_integrals_reported"]


TUNEV1_JSON = "note-audit-20261202/tunev1-integral/out/tunev1_integral.json"
TUNEV1_SHA = "ef0ee6e54424711dc63f37629d946ede4b040087b512c03599646010bc564b93"


def tunev1_ratio() -> float:
    """Tune v1 / published, area-weighted over the 205 reported cells on the published pT edges (audit C1 #9).

    The receipt (state/note-audit-20261202/tunev1-integral/) reads Ref. [7]'s released Tune v1 and data tables. Its
    JSON is pinned here, and every input it names must still hash to the sha256 it records. The unweighted bin sum
    that compare_to_models.py prints as 0.9124 is a different quantity.
    """
    raw = (STATE / TUNEV1_JSON).read_bytes()
    if hashlib.sha256(raw).hexdigest() != TUNEV1_SHA:
        return -1.0
    r = json.loads(raw)
    shas_ok = all(hashlib.sha256((HERE.parents[1] / v["path"]).read_bytes()).hexdigest() == v["sha256"]
                  for v in r["inputs"].values())
    if r["reading"] != "PASS" or r["n_reported"] != 205 or not shas_ok:
        return -1.0
    return r["tune_over_published"]["published_pt_edges"]["area_weighted"]


def regen_a2_ratios() -> dict:
    """A2 (#1323): the 1D projection ratios ours/published on the paper's pT edges, compare_to_models.project()."""
    r = receipt("ibu-chi2-20261123/regenA2/out/e_projratio.json")
    assert r["n_reported"] == 205 and len(r["ratios"]["pt"]) == 14 and len(r["ratios"]["pz"]) == 16, "A2 shape changed"
    return r["ratios"]


def regen_a2_edge_ratios():  # the four edge bins the edge sentence (sec5_xsec.tex) names: lowest and highest pT, two highest p_par
    r = regen_a2_ratios()
    return r["pt"][0], r["pt"][-1], r["pz"][-2], r["pz"][-1]


def regen_a2_max_dev_pct() -> float:
    """Largest |ratio - 1| in percent over every projection bin except those four, computed from the bins (the stored
    max_abs_dev_other_bins is only cross-checked)."""
    r = regen_a2_ratios()
    other = r["pt"][1:-1] + r["pz"][:-2]
    dev = 100.0 * max(abs(x - 1.0) for x in other)
    stored = 100.0 * receipt("ibu-chi2-20261123/regenA2/out/e_projratio.json")["literals"]["max_abs_dev_other_bins"]
    assert abs(dev - stored) < 1e-9, f"computed {dev} != stored {stored}"
    return dev


def pt_edges() -> tuple[list[float], list[float]]:
    """(published, ours) muon pT bin edges in GeV/c. Published: the release's pt_pl_cross_section TH2D axis, as read
    in ibu-chi2-20261123/edges/root_axis.out (release sha256 6c6dce72...). Ours: MINERvA101's util/Binning.h."""
    txt = (STATE / "ibu-chi2-20261123/edges/root_axis.out").read_text()
    m = re.findall(r"(?m)^Y p_\{t\} \(GeV/c\) \[([0-9., ]+)\]$", txt)
    if len(m) != 1 or "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3" not in txt:
        raise ValueError("edges/root_axis.out: the release's pT axis (sha 6c6dce72...) not found exactly once")
    published = [float(x) for x in m[0].split(",")]
    h = (HERE.parents[1] / "MINERvA101/MINERvA-101-Cross-Section/util/Binning.h").read_text()
    o = re.findall(r"ptmu_bins = \{([0-9., \n]+)\};", h)
    if len(o) != 1:
        raise ValueError("Binning.h: ptmu_bins not found exactly once")
    ours = [float(x) for x in o[0].replace("\n", " ").split(",")]
    if len(published) != 15 or len(ours) != 15:
        raise ValueError("expected 14 pT bins on both grids")
    return published, ours


def pt_edges_that_differ() -> tuple[list[float], list[float]]:
    published, ours = pt_edges()
    i = [k for k in range(15) if abs(published[k] - ours[k]) > 1e-12]
    return [published[k] for k in i], [ours[k] for k in i]


def pt_edges_printed_exact(printed_ours: str, printed_published: str, printed_step: str) -> tuple[bool, str]:
    """The edge sentence (sec5_xsec.tex) prints our three differing pT edges, the published three and their difference. All must match
    the records exactly, and each pair must differ by exactly the printed step in decimal arithmetic (not float)."""
    from decimal import Decimal
    published, ours = pt_edges_that_differ()
    want_p = [Decimal(repr(x)) for x in published]
    want_o = [Decimal(repr(x)) for x in ours]
    got_o = [Decimal(x) for x in printed_ours]
    got_p = [Decimal(x) for x in printed_published]
    step = Decimal(printed_step)
    ok = (got_o == want_o and got_p == want_p and all(abs(p - o) == step for p, o in zip(want_p, want_o)))
    return ok, f"printed ours {printed_ours}, published {printed_published}, step {printed_step} | records ours {ours}, published {published}"


EDGE_SENTENCE = (r"Three of our \$p_T\$ edges \(([0-9.]+), ([0-9.]+), and \\SI\{([0-9.]+)\}\{GeV/c\}\) differ by "
                 r"\\SI\{([0-9.]+)\}\{GeV/c\} from its edges ([0-9.]+), ([0-9.]+), and ([0-9.]+)\.")
EDGE_STEP_APPC = r"with three interior \$p_T\$ edges \\SI\{([0-9.]+)\}\{GeV/c\} from those of Ref\.~\\cite\{MINERvA:2021owq\}"
# Every printed copy of the edge step: "$p_T$ edges", an optional parenthetical (sec3's edge list), an optional
# "differ by"/"shifted by", then the step. Pinned per file, so a reworded or dropped copy also fails.
EDGE_STEP_COPY = r"\$p_T\$ edges(?: \([^)]*\))?(?: differ by| differ from it by| shifted by)? \\SI\{([0-9.]+)\}\{GeV/c\}"
# 2026-12-23 (version 2): Sec. 5.1 compares on MINERvA's own edges and no longer prints the step. 2026-12-26: neither does Sec. 3.1, so
# two copies remain (App. A.1 and the records document).
EDGE_STEP_COPIES = {"records_noteapp_supplementary.tex": 1, "records_r21_202701.tex": 1}   # 2027-01-01: App. A.1 no longer prints it
EDGE_STEP_ALL = "pT edge step, both printed copies (records appC, appD) equal the records' edge sentence, exactly"

# EVW5D (#1353, #1355): App. D's paragraph on the 5D per-event weights in the release (DECISION-20261125b sec. 3;
# C-COMPLETE option (a), DECISION-20261126). Every number and claim in it is bound to EVW5D attempt 2's receipts and to
# eavail step 0b (the denominator's tuples equal the saved rows' as multisets).
EVW5D = "measurement-paper/5d-community-20261024/fd/evw5d-20261125/receipts/attempt2"
EVW5D_OVERRIDE = None  # the self-test plants altered receipts here
# The sources of the two App. D claims Joseph worded on 2026-11-26: the truth selection (in_truth_phase_space and the
# edges nn_dump_inputs.py defaults to), the command that built the input npz, the record naming it, and fine_index's rule
EVW5D_CODE = {"u2d": "2d-unfolding/unfold_2d_omnifold_unbinned.py", "dump": "nd-unfolding/nn_dump_inputs.py",
              "sbatch": "nd-unfolding/sbatch_nn_dump_5d.sh",
              "inputs": "docs/orchestration/state/measurement-paper/5d-community-20261024/FD-CT-5B-INPUTS.md",
              "decl": "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/evw5d-20261125/EVW5D-DECLARATION.md"}


def evw5d() -> dict:
    """run.json, constants.json and step0b.json. Until 2026-12-23 also the lane's readings of constants.npz, whose numbers App. D no longer
    prints: the note gives the 139.57 MeV weights' (weights139.json, _weights139)."""
    if EVW5D_OVERRIDE is not None:
        return EVW5D_OVERRIDE
    return {"run": receipt(f"{EVW5D}/post/evw5d/run.json"), "constants": receipt(f"{EVW5D}/post/evw5d/constants.json"),
            "step0b": receipt("eavail-switch-pricing-20261031/step0/step0b.json"),
            "code": {k: (HERE.parents[1] / v).read_text() for k, v in EVW5D_CODE.items()}, "sentinel": evw5d_sentinel()}


# The 2,801 rows outside the fine grid (printed App. A, appD_reproducibility.tex; corrected 2026-12-10): the sentinel trace (#1974) counts them in the
# central weights.npz. The older producer stored non-finite truth as -9999 (S0-S1-REPORT.md), which falls below every
# hadronic fine edge; the sha the trace checked is the one EVW5D-BINDING-3.md pins.
SENTINEL = "sentinel-trace-20261210/populations-console.txt"
SENTINEL_DOCS = {"binding": "measurement-paper/5d-community-20261024/fd/evw5d-20261125/EVW5D-BINDING-3.md",
                 "report": "measurement-paper/phase1/mp2/S0-S1-REPORT.md"}


def evw5d_sentinel() -> dict:
    """populations-console.txt's counts, and the two records the claim leans on. Raises if a line is missing."""
    con = (STATE / SENTINEL).read_text()
    pats = {"c0": r"^C0 ok: weights\.npz ([0-9a-f]{64})$",
            "rows": r"^rows (\d+); q3 sentinel (\d+); W sentinel (\d+); both (\d+); E_avail sentinel (\d+)$",
            "fine": r"^fine_index<0 (\d+); equal to \(q3 or W sentinel\): (True|False)$",
            "other": r"^other non-finite or negative truth values: q3<0 & not sentinel (\d+), W<0 & not sentinel (\d+), "
                     r"non-finite any (\d+)$"}
    m = {k: re.findall(p, con, re.M) for k, p in pats.items()}
    if any(len(v) != 1 for v in m.values()):
        raise ValueError(f"{SENTINEL}: line counts {({k: len(v) for k, v in m.items()})} (expected 1 each)")
    rows, q3, w, both, eav = (int(x) for x in m["rows"][0])
    return {"weights_sha256": m["c0"][0], "rows": rows, "q3": q3, "W": w, "both": both, "eavail": eav,
            "fine_neg": int(m["fine"][0][0]), "fine_equal": m["fine"][0][1] == "True",
            "other": tuple(int(x) for x in m["other"][0]),
            **{k: (STATE / v).read_text() for k, v in SENTINEL_DOCS.items()}}


def _edges_from_source(src: str) -> dict[str, list[float]]:
    """PT_EDGES and PZ_EDGES as unfold_2d_omnifold_unbinned.py assigns them (read with ast, not imported)."""
    return {k: list(v) for k, v in _edges_parsed(src)}


@functools.lru_cache(maxsize=16)
def _edges_parsed(src: str) -> tuple[tuple[str, tuple[float, ...]], ...]:
    """_edges_from_source's parse, cached on the source's content (Q1b)."""
    out = {}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], "id", "") in ("PT_EDGES", "PZ_EDGES"):
            out[node.targets[0].id] = tuple(float(x) for x in ast.literal_eval(node.value))
    return tuple(out.items())


def evw5d_outside_axes(d: dict, sources: dict[str, str]) -> bool:
    """The rows outside the fine grid can be outside only on E_avail, q3 or W: every row passes the truth selection
    (C-FLOW), whose pT and p_par limits are inclusive (in_truth_phase_space) and are the default edges' ends, which are the
    grid's outer edges (constants.json); fine_index includes the last edge, and the four edges are exact in float32."""
    c, flow, code = d["constants"]["edges"], d["run"]["controls"]["C-FLOW"], d["code"]
    e = _edges_from_source(code["u2d"])
    ends = (c["pt"][0], c["pt"][-1], c["pz"][0], c["pz"][-1])
    return (flow["pass"] is True and flow["n_rows_equal_pass_truth"] is True
            and "if not (pt_lo <= pt <= pt_hi and pz_lo <= pz <= pz_hi):" in code["u2d"]
            and "pt_lo, pt_hi, pz_lo, pz_hi = pt_edges[0], pt_edges[-1], pz_edges[0], pz_edges[-1]" in code["dump"]
            and "--pt-edges" not in code["sbatch"] and "--pz-edges" not in code["sbatch"]
            and (e["PT_EDGES"][0], e["PT_EDGES"][-1], e["PZ_EDGES"][0], e["PZ_EDGES"][-1]) == ends
            and all(struct.unpack("f", struct.pack("f", x))[0] == x for x in ends)
            and "last edge inclusive" in code["decl"])


def evw5d_undefined_truth(d: dict, sources: dict[str, str]) -> bool:
    """The 2,801 rows outside the fine grid are exactly the rows with an undefined (non-finite) true q3 or W: they are
    outside on no muon axis (evw5d_outside_axes), the trace's q3 and W sentinel rows (never both, none on E_avail) are
    the fine_index < 0 rows and add up to C-FLOW's count, no other negative or non-finite truth value exists, the trace
    read the bound weights, and the producer's sentinel stands for non-finite truth, in the report that counts exactly
    these rows (its one "N rows are affected (N NaN q3, N NaN W)" line equals the trace's three counts)."""
    s, c = d["sentinel"], d["run"]["controls"]
    return (evw5d_outside_axes(d, sources)
            and s["rows"] == c["C-KEY"]["n_rows"]
            and s["q3"] + s["W"] == s["fine_neg"] == c["C-FLOW"]["n_outside_grid"]
            and s["both"] == 0 and s["eavail"] == 0 and s["fine_equal"] is True and s["other"] == (0, 0, 0)
            and s["weights_sha256"] in s["binding"]
            and "stores non-finite truth as −9999.0" in s["report"]
            and re.findall(r"([0-9,]+) rows are affected \(([0-9,]+) NaN q3, ([0-9,]+) NaN W\)", s["report"])
            == [tuple(f"{n:,}" for n in (s["q3"] + s["W"], s["q3"], s["W"]))])


def evw5d_phase_space(d: dict, sources: dict[str, str]) -> bool:
    """The input npz (07fccc1a) was dumped without --full-phase-space, so the Sec. 2 truth phase space applies, theta_mu
    < 20 deg included, and Eq. (muon-fiducial) prints the grid's pT and p_par range."""
    code, c = d["code"], d["constants"]
    # p_T\le 4.5 since audit batch 4 B4-19 (M4-DEFINITIONS.md:24: MaxPtMu uses <=)
    eq = (r"\theta_\mu<20^\circ,\quad 1.5<p_\parallel<\SI{60}{GeV/c},\quad p_T\le\SI{4.5}{GeV/c} . \label{eq:muon-fiducial}"
          in text("sec2_datasets.tex", sources))
    return (c["input_npz_sha256"].startswith("07fccc1a")
            and "(`07fccc1a…`) was written by `nn_dump_inputs.py`" in code["inputs"]
            and "sbatch_nn_dump_5d.sh:13-15" in code["inputs"]
            and "nn_dump_inputs.py" in (cited := " ".join(code["sbatch"].splitlines()[12:15]))
            and "--axes eavail,q3,W --out of_inputs_5d.npz" in cited
            and "--full-phase-space" not in code["sbatch"]
            and "MAX_MUON_THETA_RAD = math.radians(20.0)" in code["u2d"]
            and "return math.atan2(pt, pz) < MAX_MUON_THETA_RAD" in code["u2d"]
            and eq and (c["edges"]["pz"][0], c["edges"]["pz"][-1], c["edges"]["pt"][-1]) == (1.5, 60.0, 4.5))


EVW5D_CLAIMS = (
    ("WEIGHTS139: bit for bit (weights139.json abda7890, the run that wrote the weights and its control)",
     "The run that wrote the weights reproduced the reported cross section bit for bit.", lambda d, s: bool(w := _weights139()) and w["bit_for_bit"]),
    ("WEIGHTS139: sixteen integrals from the float32 weights to single-precision rounding, below 2^-24 (weights139.json abda7890)",
     "Summed with the normalization, the weights reproduce the sixteen integrated cross sections to single-precision rounding.",
     lambda d, s: bool(w := _weights139()) and w["single"]),
    # The program that wrote the record stops unless each pair has exactly one event, in the cell with too much weight, whose true
    # variable equals the edge between the two cells in single precision (measure_weights.py, pairs()). So the record's sha256 of its
    # program, equal to the committed file's, supports the sentence for all 17 pairs.
    ("WEIGHTS139: one event for each of the 17 pairs, at the edge in single precision (weights139.json abda7890, measure_weights.py 067859fc)",
     "Each pair comes from one event whose true variable equals the cell edge in single precision.",
     lambda d, s: bool(w := _weights139()) and w["program"] and w["pairs"] == 17),
    ("EVW5D: completeness 1 in any binning (step0b tuple multisets equal; no unmatched fine cell)",
     "The deposited events are all simulated signal events in the truth phase space, so the weights need no further correction in any binning.",
     lambda d, s: d["step0b"]["c_tuple_multiset_equal"] is True
     and d["run"]["controls"]["C-COMPLETE"]["n_signal_without_denominator"] == 0
     and d["run"]["controls"]["C-COMPLETE"]["n_denominator_without_signal"] == 0),
    ("EVW5D: one integrated flux (constants.json, every pT bin's within 1e-15)",
     "The flux enters as a single integrated value,",
     lambda d, s: max(f := d["constants"]["flux_per_m2_per_POT_by_pt_bin"]) - min(f) <= 1e-15 * max(f)),
    ("EVW5D: the rows outside the grid are those with an undefined true q3 or W (sentinel trace #1974; muon limits are the grid's edges)",
     "have an undefined true $q_3$ or $W$ and enter no cell integral:", evw5d_undefined_truth),
    ("EVW5D: the Sec. 2 truth phase space applies (input npz dumped without --full-phase-space)",
     "Central values can therefore be formed in any binning inside the truth phase space of Sec.~\\ref{sec:selection} "
     "[Eq.~\\eqref{eq:muon-fiducial}], within the fine grid's range.", evw5d_phase_space),
)


def evw5d_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    t, d = text("records_r21_202701.tex", sources), evw5d()
    return [(lab, t.count(s) == 1 and fact(d, sources), f"sentence found {t.count(s)} time(s) | receipt {fact(d, sources)}")
            for lab, s, fact in EVW5D_CLAIMS]


# EVW2D (#1377, #1393): App. D's sentences on the 2D per-event weights (a PROPOSAL for Joseph, 2026-11-26). Every number
# and claim is bound to the run's receipts, the committed config and references it was bound to, and the records naming
# the two references: E_R (the adopted 2D refined result) and Tier 1's e (regenA's input on the published pT edges).
EVW2D = "2d-closeout/evw2d-20261124"
EVW2D_OVERRIDE = None  # the self-test plants altered receipts here
EVW2D_CODE = {"config": "2d-unfolding/evw2d/config.json",
              "decision": "docs/orchestration/DECISION-20261024-joseph-adopt-re2-2d-refined.md",
              "regenA": "docs/orchestration/state/ibu-chi2-20261123/regenA/README.md",
              "decl": "docs/orchestration/state/2d-closeout/evw2d-20261124/EVW2D-DECLARATION.md"}


def _npz_text(path: Path, name: str) -> str:
    """A 0-d unicode array of an .npz, read with zipfile and the .npy header (this checker does not import numpy)."""
    import zipfile
    with zipfile.ZipFile(path) as z:
        raw = z.read(f"{name}.npy")
    if raw[:6] != b"\x93NUMPY":
        raise ValueError(f"{path}:{name}.npy is not an .npy array")
    hl = struct.unpack("<H", raw[8:10])[0] if raw[6] == 1 else struct.unpack("<I", raw[8:12])[0]
    start = (10 if raw[6] == 1 else 12)
    header = ast.literal_eval(raw[start:start + hl].decode("latin1"))
    if not (header["descr"].startswith("<U") and header["shape"] == ()):
        raise ValueError(f"{path}:{name}.npy is not a 0-d little-endian unicode array: {header}")
    return raw[start + hl:].decode("utf-32-le").rstrip("\x00")


def evw2d() -> dict:
    """run.json and constants.json of the accepted run, the committed config and references.npz (its sha256 and meta),
    the deposit receipt, and the records naming the references."""
    if EVW2D_OVERRIDE is not None:
        return EVW2D_OVERRIDE
    out = f"{EVW2D}/receipts/run-20261126/post/out"
    ref = HERE.parents[1] / "2d-unfolding/evw2d/references.npz"
    return {"run": receipt(f"{out}/run.json"), "constants": receipt(f"{out}/constants.json"),
            "done": receipt(f"{out}/evw2d.done"),
            "deposit": (STATE / EVW2D / "receipts/deposit-20261126/README.md").read_text(),
            "same": (STATE / "release-zenodo-20261127/same-events/same_events.out").read_text(),
            "upload": (STATE / "release-zenodo-20261127/UPLOAD-MANIFEST.md").read_text(),
            "evw5d_hpss": (STATE / "measurement-paper/5d-community-20261024/fd/evw5d-20261125/receipts/attempt2-hpss/README.md").read_text(),
            "log": (STATE / EVW2D / "receipts/run-20261126/post/logs/evw2d-run-62022231.log").read_text(),
            "config_sha256": hashlib.sha256((HERE.parents[1] / EVW2D_CODE["config"]).read_bytes()).hexdigest(),
            "config": json.loads((HERE.parents[1] / EVW2D_CODE["config"]).read_text()),
            "ref_sha256": hashlib.sha256(ref.read_bytes()).hexdigest(), "ref_meta": json.loads(_npz_text(ref, "meta")),
            "code": {k: (HERE.parents[1] / v).read_text() for k, v in EVW2D_CODE.items()}}


def evw2d_refs(d: dict) -> bool:
    """The run used the committed config (by digest), which pins the committed references.npz, whose er is E_R's
    xsec.root a5c13fc3 (adopted, DECISION-20261024; regenA's OLD input) and whose paper is Tier 1's er.root 5171c7b8
    (regenA's E input, the unfolding on the published pT edges)."""
    m, code = d["ref_meta"], d["code"]
    return (d["run"]["config_sha256"] == d["config_sha256"] == d["constants"]["config_sha256"]
            and d["config"]["references"]["sha256"] == d["ref_sha256"]
            and m["er"]["sha256"].startswith("a5c13fc3") and m["er"]["histogram"] == "hXSec2D"
            and m["paper"]["sha256"].startswith("5171c7b8") and m["paper"]["histogram"] == "hXSec2D"
            and "adopt the refined 2D result E_R and Q_R" in code["decision"]
            and "partb/out/ER/xsec.root (a5c13fc3)" in code["regenA"]
            and "E: tier1/units_e/er.root (5171c7b8)." in code["regenA"])


def evw2d_exact(d: dict, key: str) -> bool:
    c = d["run"]["controls"][key]
    return c["pass"] is True and c["cells"] == 205 and c["zero_cells_zero"] is True and evw2d_refs(d)


def evw2d_pass(d: dict) -> bool:
    """The run's verdict and its acceptance: every control passed, with no finding."""
    r, done = d["run"], d["done"]
    return (r["controls_verdict"] == "PASS" and done["verdict"] == "PASS" and done["acceptance"]["pass"] is True
            and r["findings"] == [] and done["findings"] == [] and all(c["pass"] is True for c in r["controls"].values())
            and len(r["controls"]) == 12 and "ACCEPTED" in d["deposit"]
            and f"{r['files_sha256']['weights.npz']}  weights.npz" in d["deposit"])


def evw2d_same_rows(d: dict, sources: dict[str, str]) -> bool:
    """same_events.out (#1413): the verdict line, the T4 lines, and its JSON line; its T0 digests are the two runs'
    weights files; rows match exactly only after a float32 cast (so the text says single precision)."""
    lines = d["same"].splitlines()
    js = [ln[5:] for ln in lines if ln.startswith("JSON ")]
    if len(js) != 1:
        return False
    j = json.loads(js[0])
    n = d["run"]["rows"]
    t4 = j["T4"]
    return (lines.count("VERDICT SAME-ROWS-SAME-ORDER") == 1 and j["verdict"] == "SAME-ROWS-SAME-ORDER"
            and f"T4 truth_pt: exact {n}/{n} after float32 cast" in d["same"]
            and f"T4 truth_pz: exact {n}/{n} after float32 cast" in d["same"]
            and "T4 all rows exact in float32 (pT and p||): True" in lines
            and j["T2"]["pass"] is True and j["T2"]["n_evw2d"] == j["T2"]["n_evw5d"] == n
            and j["T3"]["entries_equal"] is True and j["T3"]["rows_differing"] == 0
            and t4["all_rows_exact_float32"] is True
            and all(t4[k]["exact_equal_float32"] == t4[k]["rows"] == n and t4[k]["rows_over_1_ulp"] == 0
                    and t4[k]["nan_evw2d"] == t4[k]["nan_evw5d"] == 0 for k in ("truth_pt", "truth_pz"))
            and max(t4[k]["max_abs_delta_float64"] for k in ("truth_pt", "truth_pz")) > 0
            and j["files"]["evw2d_weights"]["sha256"] == j["files"]["evw2d_weights"]["expected"]
            == d["run"]["files_sha256"]["weights.npz"]
            and j["files"]["evw5d_weights"]["sha256"] == j["files"]["evw5d_weights"]["expected"]
            and f"{j['files']['evw5d_weights']['sha256']}  weights.npz" in d["evw5d_hpss"])


def evw2d_deposited(d: dict, sources: dict[str, str]) -> bool:
    """The upload manifest (#1417) lists result_2d.npz as current, and its tie to E_R says the file's 205 central values
    equal references.npz's er bit for bit, through the config and references this run used (evw2d_refs). The deposit
    is RC12 since 2026-12-09 (the note's symbols as names): RC12's result_2d.npz is RC11's (RC10's) with its keys
    renamed and every array's bytes unchanged (rc12/check-rc12.log), so its sha256 differs and x is the same."""
    u, m = d["upload"], d["ref_meta"]
    return (evw2d_refs(d) and evw2d_exact(d, "C-EXACT-ER")
            and "| `package-rc12/result-products-2d/result_2d.npz` | "
                "`a0c5ef39a507f352381c2fe61252c1e07ba1d4a59cc3b4bf6b7ac8287cd1c701` | 2,696,230 | current |" in u
            and f"`2d-unfolding/evw2d/config.json` (sha256 `{d['config_sha256']}`) pins `references.npz` at "
                f"`{d['ref_sha256']}`;" in u
            and f"records its `er` vector as `hXSec2D` from `xsec.root` `{m['er']['sha256']}`" in u
            and "- `result_2d.npz` `x`, the 205 reported 2D central values, equals `er` at its 205 cells **bit for bit**: "
                "yes (`np.array_equal`);" in u)


EVW2D_CLAIMS = (
    ("EVW2D: the same rows, in the same order, as the 5D weights; pT and p_par exact in float32 (same_events.out)",
     "They are the same rows, in the same order, as those of the sixteen-region weights below, and their truth $p_T$ and $p_\\parallel$ agree exactly in single precision.", evw2d_same_rows),
    ("EVW2D: the deposited 2D refined central values are E_R bit for bit (UPLOAD-MANIFEST.md, #1417)",
     "they reproduce the deposited 2D refined central values in every bin", evw2d_deposited),
    ("EVW2D: keyed by the entry in the one input file, whose sha256 the weights file holds (constants.json key, C-KEY)",
     "Each event is keyed by its entry number in the input file, which the weights file identifies by its SHA-256 digest.",
     lambda d, s: (d["constants"]["key"]["column"] == "entry"
                   and d["constants"]["key"]["omnifile_sha256"] == d["run"]["inputs_sha256"]["CV"]
                   and d["run"]["controls"]["C-KEY"]["strictly_increasing"] is True
                   and d["run"]["controls"]["C-FILE"]["meta"] is True and evw2d_pass(d))),
    ("EVW2D: each row carries its prior weight (constants.json columns, C-FILE w_prior)",
     "It also carries its prior weight.",
     lambda d, s: "w_prior" in d["constants"]["columns"] and d["run"]["controls"]["C-FILE"]["w_prior"] is True),
    ("EVW2D: a rerun of E_R's driver, unchanged code and inputs (declaration sec. 2, C-PINS, inputs, argv)",
     "The weights come from a rerun of the two-dimensional unfolding with unchanged code and inputs.",
     lambda d, s: ("**One run of E_R's driver, unchanged:** E_R's argv, its 64 CPUs and thread environment, and its two "
                   "inputs." in d["code"]["decl"]
                   and d["run"]["controls"]["C-PINS"]["pass"] is True and d["run"]["controls"]["C-PINS"]["caches_after_run"] == []
                   and d["run"]["inputs_sha256"]["CV"].startswith("43f8cc16") and d["run"]["inputs_sha256"]["MC"].startswith("d40aea69")
                   and d["run"]["argv"] == d["constants"]["argv"] and evw2d_pass(d))),
    ("EVW2D: completeness 1 in any binning, one integrated flux (C-COMPLETE multisets, C-FLUX one ulp)",
     "They cover all simulated signal events in the truth phase space, so they need no further correction in any binning, and the flux is a "
     "single integrated value.",
     lambda d, s: (d["run"]["controls"]["C-COMPLETE"]["pass"] is True
                   and d["run"]["controls"]["C-COMPLETE"]["signal_rows"] == d["run"]["controls"]["C-COMPLETE"]["denominator_rows"]
                   == d["run"]["rows"] and d["run"]["findings"] == []
                   and d["run"]["controls"]["C-FLUX"]["pass"] is True
                   and d["run"]["controls"]["C-FLUX"]["spread"] <= d["run"]["controls"]["C-FLUX"]["ulp"]
                   and d["constants"]["constants"]["phi_m2_per_POT"] in d["constants"]["constants"]["flux_bins_m2_per_POT"])),
    ("EVW2D: binning in pT and p_par inside the Sec. 2 truth phase space (constants.json phase_space: 0-4.5, 1.5-60, 20 deg)",
     "Central values can therefore be formed in any binning in $p_T$ and $p_\\parallel$ inside the truth phase space of "
     "Sec.~\\ref{sec:selection} [Eq.~\\eqref{eq:muon-fiducial}].",
     lambda d, s: ((ps := d["constants"]["constants"]["phase_space"])["pt"] == [0, 4.5] and ps["pz"] == [1.5, 60.0]
                   and ps["theta_max_deg"] == 20.0
                   and (r"\theta_\mu<20^\circ,\quad 1.5<p_\parallel<\SI{60}{GeV/c},\quad p_T\le\SI{4.5}{GeV/c} . "  # B4-19
                        r"\label{eq:muon-fiducial}") in text("sec2_datasets.tex", s))),
    ("EVW2D: only the two grids compared with unfoldings (constants.json validity and validated_grids)",
     "Only these two grids were compared with full unfoldings.",
     lambda d, s: (sorted(d["constants"]["constants"]["validated_grids"]) == ["ours", "paper"]
                   and d["constants"]["constants"]["validity"]
                   == "the central value; validated for observables of (pT, p||) only, on the two grids above"
                   and [d["constants"]["constants"]["validated_grids"]["paper"][i] for i in (1, 4, 6)] == [0.075, 0.325, 0.475])),
    ("EVW2D: central values only",
     "The weights give central values only, so they give no uncertainty for a new binning.",
     lambda d, s: d["constants"]["constants"]["validity"].startswith("the central value;")),
)


# Sec. 2.3's clipping sentence (Joseph 2026-11-27): EVW2D reruns E_R's driver on the data with unchanged code and inputs
# (EVW2D_CLAIMS above), and its committed log prints the refinement's score range and clipped count.
def clip2d_gmin(d: dict) -> float:
    m = re.findall(r"Stay-Positive refine: [0-9]+ pos / [0-9]+ neg events; g in \[([0-9.]+),([0-9.]+)\]; "
                   r"clipped\(2g-1<0\) ([0-9]+) events;", d["log"])
    if len(m) != 1:
        raise ValueError(f"EVW2D log: {len(m)} refinement lines")
    return float(m[0][0]) if int(m[0][2]) == 0 and float(m[0][0]) > 0.5 else -1.0


CLIP2D_CLAIMS = (
    ("clip 2D: the score is at least 0.53 for every event (EVW2D log: g in [0.533, ...], a rerun of E_R)",
     "In the two-dimensional unfolding of the data, the sign classifier's score is at least 0.53 for every event,",
     lambda d: clip2d_gmin(d) >= 0.53 and f"{clip2d_gmin(d):.2f}" == "0.53" and evw2d_pass(d)),
    ("clip 2D: no weight is clipped (EVW2D log: clipped(2g-1<0) 0 events, clipped frac=0.0000)",
     "so no weight is clipped.",
     lambda d: clip2d_gmin(d) > 0.5 and d["log"].count("clipped frac=0.0000;") == 1 and evw2d_pass(d)),
)


def clip2d_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    # Trim round 2026-12-08: both sentences left the note with the Sec. 3.2 rewrite; bound to their verbatim records copy.
    t, d = text("records_r11_trim.tex", sources), evw2d()
    return [(lab, t.count(s) == 1 and fact(d), f"sentence found {t.count(s)} time(s) | log {fact(d)}")
            for lab, s, fact in CLIP2D_CLAIMS]


# Sec. 5.3.5's REGRADE-VF sentences (Joseph 2026-11-27): the bias/fluctuation split of the sixteen-cell held-out-tune
# closures under C_rep with C_e^infl (rule (i)) against REGRADE's C' without it ("before"), at the primary minus2
# evaluations. The note's first tune is AR23 and its second G18. The record's sha256 is read from the run's SHA256SUMS.
REGRADE_VF = "measurement-paper/5d-community-20261024/fd/regrade-vf-20261127"
REGRADE_VF_OVERRIDE = None


def regrade_vf() -> dict:
    if REGRADE_VF_OVERRIDE is not None:
        return REGRADE_VF_OVERRIDE
    run = STATE / REGRADE_VF / "run"
    sums = dict(reversed(l.split()) for l in (run / "SHA256SUMS").read_text().splitlines() if l.strip())
    return {"sha256": hashlib.sha256((run / "regrade_vf.json").read_bytes()).hexdigest(), "sums": sums,
            "rec": json.loads((run / "regrade_vf.json").read_text()),
            "decl": (STATE / REGRADE_VF / "REGRADE-VF-DECLARATION.md").read_text()}


def regrade_vf_ok(d: dict) -> bool:
    """The record is the committed run's (SHA256SUMS, and the director's 9f0e46e7 prefix), of declaration rev 1, with
    the two minus2 evaluations primary and every control within tolerance."""
    r = d["rec"]
    return (d["sha256"] == d["sums"]["regrade_vf.json"] and d["sha256"].startswith("9f0e46e7")
            and r["declaration"] == "REGRADE-VF-DECLARATION.md rev 1"
            and sorted(r["primary"]) == ["ar23/minus2", "g18/minus2"])


def rvf(d: dict, tune: str, rule: str) -> dict:
    return d["rec"]["evaluations"][f"{tune}/minus2"][rule]


def rvf_fall(d: dict, tune: str) -> float:
    return 1.0 - rvf(d, tune, "rule_i")["B"] / rvf(d, tune, "before")["B"]


def rvf_resolved(e: dict) -> bool:
    return e["readings"]["bias_resolved"] == "yes" and e["B"] > 3 * e["se_boot"]["B"]


def rvf_before_is_crep0(d: dict, sources: dict[str, str]) -> bool:
    """'this covariance' follows C_rep,0 on the same draws: "before"'s mean chi2/ndf at the two tunes are the printed
    rg-16-full-min/max."""
    v = dict(re.findall(r"\\@namedef\{fv@(rg-16-full-(?:min|max))\}\{([0-9.]+)\}", sources["values_fived16.tex"]))
    m = sorted(rvf(d, t, "before")["M_full"] for t in ("ar23", "g18"))
    return len(v) == 2 and f"{m[0]:.2f}" == v["rg-16-full-min"] and f"{m[1]:.2f}" == v["rg-16-full-max"]


REGRADE_VF_CLAIMS = (
    ("REGRADE-VF: the mean offset is still resolved at both tunes (bias_resolved yes, B > 3 SE_boot, rule (i))",
     "sec4_closure.tex", "A clear mean offset remains, so bias is part of the cause.",
     lambda d, s: regrade_vf_ok(d) and all(rvf_resolved(rvf(d, t, "rule_i")) for t in ("ar23", "g18"))),
    ("REGRADE-VF: offset larger than scatter at AR23, smaller at G18 (bias_vs_fluctuation, rule (i), 3 SE_boot)",
     "records_r12_sec4.tex", "It contributes more of the mean $\\chi^2/\\mathrm{ndf}$ than the scatter at the first tune, and less at the second.",
     lambda d, s: regrade_vf_ok(d)
     and rvf(d, "ar23", "rule_i")["readings"]["bias_vs_fluctuation"] == "bias larger"
     and rvf(d, "ar23", "rule_i")["B"] - rvf(d, "ar23", "rule_i")["F"] > 3 * rvf(d, "ar23", "rule_i")["se_boot"]["B_minus_F"]
     and rvf(d, "g18", "rule_i")["readings"]["bias_vs_fluctuation"] == "fluctuation larger"
     and rvf(d, "g18", "rule_i")["F"] - rvf(d, "g18", "rule_i")["B"] > 3 * rvf(d, "g18", "rule_i")["se_boot"]["B_minus_F"]),
    ("REGRADE-VF: B falls by about two thirds at AR23 and about half at G18 (rule (i) vs before, which is C_rep,0 on the same draws)",
     "records_noteapp_statmethods.tex", "With $\\CrepFiveD$, the offset's contribution to the mean $\\chi^2/\\mathrm{ndf}$ falls by about two thirds at the first tune and by about half at the second",
     lambda d, s: regrade_vf_ok(d) and 0.62 <= rvf_fall(d, "ar23") <= 0.71 and 0.45 <= rvf_fall(d, "g18") <= 0.58
     and rvf_before_is_crep0(d, s)),
    ("REGRADE-VF: circular by construction (declaration sec. 5: same draws; cannot show coverage of C_rep)",
     "records_r12_sec4.tex", "Because the inflation was chosen using these same tunes, this is a consistency check. An independent coverage test would need tunes not used to set the inflation.",
     lambda d, s: regrade_vf_ok(d) and "The draws here are the same draws C_e^infl was fitted to." in d["decl"]
     and "- Coverage or calibration of C_rep." in d["decl"]),
)


# Sec. 5.3.5's 2D mean-offset sentence (Joseph 2026-11-27: the mean-error term, not the shares, because the 2D toys
# lack simulation-statistics scatter). Record: T2A at G2R's C_T' (the covariance rebuilt at each tune, with the
# prior-shape term and without the run-period term), t2a_g2r_<T>.json, the files make_values_fived16.py pins.
T2A_G2R = "measurement-paper/5d-community-20261024/fd/receipts-cov2d/g2r/t2a/run"
T2A_OVERRIDE = None


def t2a_g2r() -> dict:
    if T2A_OVERRIDE is not None:
        return T2A_OVERRIDE
    return {t: json.loads((STATE / T2A_G2R / f"t2a_g2r_{t.upper()}.json").read_text()) for t in ("ar23", "g18")}


T2A_SENTENCE = ("Bias dominates: small biases line up across the bins and contribute \\fvval{t2a-bias-ndf-ar23} and "
                "\\fvval{t2a-bias-ndf-g18} to the average $\\chi^2/\\mathrm{ndf}$, where an unbiased result would give 0. The spread "
                "contributes \\fvval{t2a-spread-ndf-ar23} and \\fvval{t2a-spread-ndf-g18}, where a correct covariance would give at most "
                "about 1, so it is also larger than the covariance describes.")
# Sec. 4 rewrite 2026-12-08: the sentence above replaced "Under the covariance rebuilt at each tune, the mean offset from the
# truth alone gives ... at the first tune and ... at the second, so that covariance does not describe the estimator's bias
# at these tunes." (kept verbatim in records_r12_sec4.tex). The record and the covariance it uses are unchanged.
# Sec. 4 rewrite 2026-12-24 (tier3-design): "The per-bin biases are small but coherent" is now "Small biases line up across the
# bins", and the row also binds the sentence before it, which names the cause.
# Sec. 4 reordered later on 2026-12-24 (tier3-design; the director's yes): the test is in App. A.5, and the paragraph prints both
# parts of the mean chi2/ndf, from bias and from the spread, in place of "The cause is bias rather than errors that are too small."


# Sec. 3.2's C2 statistical-covariance sentences and Fig. c2-stat-spectra (Joseph 2026-11-27). Records: c2_corr.json and
# c2_eff.json (fd/c2-efficiency-20261127); all controls must pass and the record must be the committed one (a084016f).
C2_DIR = "measurement-paper/5d-community-20261024/fd/c2-efficiency-20261127"
C2_OVERRIDE = None


def c2_records() -> dict:
    if C2_OVERRIDE is not None:
        return C2_OVERRIDE
    raw = (STATE / C2_DIR / "run-corr/c2_corr.json").read_bytes()
    return {"sha256": hashlib.sha256(raw).hexdigest(), "corr": json.loads(raw),
            "eff": json.loads((STATE / C2_DIR / "run/c2_eff.json").read_text())}


def c2_ok(d: dict) -> bool:
    c, e = d["corr"], d["eff"]
    return (d["sha256"].startswith("a084016f") and c["status"] == "OK" and e["status"] == "OK" and c["cells"] == 205
            and all(v["pass"] for v in c["controls"].values()) and all(v["pass"] for v in c["c2_eff_controls"].values())
            and all(v["pass"] for v in e["controls"].values()) and e["n_replicas"] == 300 and e["primary_K"] == 10)


def c2_ranks(d: dict) -> tuple[bool, bool]:
    """(below IBU at every rank, below the published at every rank but the smallest and not at the smallest)."""
    s = d["corr"]["figure_spectra"]
    o, i, p = s["C_OF"], s["C_IBU_K10"], s["StatOnly"]
    n = len(o)
    return (n == len(i) == len(p) == 205 and all(a < b for a, b in zip(o, i)),
            all(o[k] < p[k] for k in range(n - 1)) and not o[n - 1] < p[n - 1])


C2_CLAIMS = (
    ("C2: IBU K=10 reproduces the published statistical covariance (sqrt-tr ratio 1.02, leading cosine 0.94, similar participation and neighbor rho)",
     "On the same bootstrap draws, our ten-iteration IBU reproduces the size, eigenvalue spectrum, and correlation pattern of that statistical covariance, with a square-root trace 1.02 times its value.",
     lambda d: c2_ok(d) and f"{d['corr']['headline']['r_b_k10_ibu_over_published']:.2f}" == "1.02"
     and d["corr"]["headline"]["leading_vector_cosine_ibu_k10_published"] >= 0.9
     and abs(d["corr"]["headline"]["participation_ratio_ibu_k10"] / d["corr"]["headline"]["participation_ratio_published"] - 1) < 0.2
     and max(d["corr"]["headline"]["neighbour_rho_ppar_ibu_k10"], d["corr"]["headline"]["neighbour_rho_pt_ibu_k10"]) < 0.15),
    ("C2: OmniFold smaller at every rank except the smallest, fewer modes (participation 16.7 vs 36.5/41.3), neighbor rho +0.34/+0.30",
     "The OmniFold statistical covariance is smaller at every eigenvalue rank except the smallest, concentrates its variance in fewer modes (Fig.~\\ref{fig:c2-stat-spectra}), and correlates neighboring bins positively.",
     lambda d: c2_ok(d) and all(c2_ranks(d))
     and d["corr"]["headline"]["participation_ratio_of"] < 0.6 * min(d["corr"]["headline"]["participation_ratio_ibu_k10"], d["corr"]["headline"]["participation_ratio_published"])
     and min(d["corr"]["headline"]["neighbour_rho_ppar_of"], d["corr"]["headline"]["neighbour_rho_pt_of"]) > 0.25),
    ("C2 caption: below the published and IBU covariances at every rank except the smallest; 300 shared draws",
     "The OmniFold statistical covariance has smaller eigenvalues than the statistical covariance of Ref.~\\cite{MINERvA:2021owq} and the ten-iteration IBU covariance at every rank except the smallest.",
     lambda d: c2_ok(d) and all(c2_ranks(d))),
)


# Trim round 2026-12-08: the three C2 sentences left the note with the Sec. 3.3 rewrite and are bound to their verbatim
# records copy. The rewritten Sec. 3.3 still states that IBU reproduces the published statistical covariance; that
# sentence gets its own row on the same record fact as the first C2 row.
C2_NOTE_CLAIMS = (
    ("C2 (trim 2026-12-08): Sec. 5.1 says the unfolding method makes the difference; ten-iteration IBU on the same inputs reproduces the published statistical covariance",
     "An earlier version of muon-only OmniFold, made from the same inputs as the IBU, has a ratio of 0.425, so the difference points to the unfolding method.",
     C2_CLAIMS[0][2]),
)


def c2_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    t, d = text("records_r11_trim.tex", sources), c2_records()
    n = text("sec5_xsec.tex", sources)
    return ([(lab, t.count(s) == 1 and fact(d), f"sentence found {t.count(s)} time(s) | record {fact(d)}")
             for lab, s, fact in C2_CLAIMS]
            + [(lab, n.count(s) == 1 and fact(d), f"sentence found {n.count(s)} time(s) | record {fact(d)}")
               for lab, s, fact in C2_NOTE_CLAIMS])


def t2a_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    """The four printed macros equal the record's two parts of the mean chi2 per ndf (e-bar' C+ e-bar at one decimal, tr(C+ S) at
    two), every control passed, and at both tunes the bias part is far above 1 and above the spread part, which is above 1."""
    t, d = text("appD_reproducibility.tex", sources), t2a_g2r()
    v = dict(re.findall(r"\\@namedef\{fv@(t2a-(?:bias|spread)-ndf-(?:ar23|g18))\}\{([0-9.]+)\}", sources["values_fived16.tex"]))
    def fact(k):
        x = d[k]
        b, f = x["split"]["ebar_Cplus_ebar_over_ndf"], x["split"]["trace_Cplus_S_over_ndf"]
        return (all(c["pass"] for c in x["controls"].values()) and f"{b:.1f}" == v.get(f"t2a-bias-ndf-{k}")
                and f"{f:.2f}" == v.get(f"t2a-spread-ndf-{k}") and b > 3 and b > f and f > 1)
    good = t.count(T2A_SENTENCE) == 1 and fact("ar23") and fact("g18")
    return [("T2A 2D, App. A.5: the parts of the mean chi2/ndf from bias and from the spread, bias the larger, under C_T' (t2a_g2r_<T>.json)", good,
             f"sentence found {t.count(T2A_SENTENCE)} time(s) | macros {v} | record {fact('ar23')}/{fact('g18')}")]


def regrade_vf_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = regrade_vf()
    return [(lab, text(f, sources).count(s) == 1 and fact(d, sources),
             f"{f}: sentence found {text(f, sources).count(s)} time(s) | record {fact(d, sources)}")
            for lab, f, s, fact in REGRADE_VF_CLAIMS]


def evw2d_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    t, d = text("records_r21_202701.tex", sources), evw2d()
    return [(lab, t.count(s) == 1 and fact(d, sources), f"sentence found {t.count(s)} time(s) | receipt {fact(d, sources)}")
            for lab, s, fact in EVW2D_CLAIMS]


# The high-p_par open issue in sec5_xsec.tex and appC_supplementary.tex (Joseph 2026-11-26, via the director; a PROPOSAL for his wording). Every
# number and reading is bound to the precharge study's committed outputs (state/precharge-20261125/). The sentence states
# no cause: the study's declarations make no cause determination.
PRECHARGE = "precharge-20261125"
HIGHPZ_OVERRIDE = None  # the self-test plants altered records here


def highpz() -> dict:
    """merged-comparison.csv and signed-qp.csv (reco yields), test1 (the E_vis table and the held-out fold), and the
    readings of tests A, B and C."""
    if HIGHPZ_OVERRIDE is not None:
        return HIGHPZ_OVERRIDE
    import csv
    base = STATE / PRECHARGE

    def rows(name):
        with open(base / name, newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))
    return {"merged": rows("merged-comparison.csv"), "signed": rows("signed-qp.csv"),
            "evis": (base / "test1/evis-by-pz.txt").read_text(),
            "evis_readme": (base / "test1/README.md").read_text(), "test1": receipt(f"{PRECHARGE}/test1/test1.json"),
            "testb": receipt(f"{PRECHARGE}/testAB/test-b.json"), "testc": receipt(f"{PRECHARGE}/testC/test-c.json"),
            "atxt": (base / "testAB/test-a.txt").read_text(), "btxt": (base / "testAB/test-b.txt").read_text(),
            "ctxt": (base / "testC/test-c.txt").read_text(), "cdecl": (base / "testC/DECLARATION.md").read_text(),
            "creadme": (base / "testC/README.md").read_text()}


def highpz_excess() -> float:
    """Data minus the fold at reco p_par >= 60 (the 60-80 and >=80 rows), both signs, before the charge requirement."""
    r = [x for x in highpz()["merged"] if x["reco_p_parallel_GeV_c"] in ("60–80", "≥80")]
    if sorted((x["reco_p_parallel_GeV_c"], x["sign"]) for x in r) != sorted(
            [("60–80", "-"), ("60–80", "+"), ("≥80", "-"), ("≥80", "+")]):
        raise ValueError(f"{PRECHARGE}/merged-comparison.csv: the reco >= 60 rows are not the four sign rows")
    return sum(float(x["data_minus_all_selected"]) for x in r)


def highpz_tails() -> float:
    """Data minus the fold in the |q/p| >= 1/60 (GeV/c)^-1 curvature cells of the reco >= 60 bands (2: 60-80, 3: >= 80)."""
    cells = {}
    for x in highpz()["signed"]:
        if x["band"] in ("2", "3") and (float(x["qp_high"]) <= -1 / 60 + 1e-12 or float(x["qp_low"]) >= 1 / 60 - 1e-12):
            cells.setdefault((x["band"], x["qbin"]), {})[x["sample"]] = float(x["fold"])
    if not cells or any(set(v) != {"Data", "MC"} for v in cells.values()):
        raise ValueError(f"{PRECHARGE}/signed-qp.csv: a tail cell lacks its Data or MC row")
    return sum(v["Data"] - v["MC"] for v in cells.values())


def highpz_b_share() -> float:
    """Test B's primary held-out epsilon prediction at 50-60 and 60-80 (S2), as a percentage of data minus the fold there
    (the fold from Test 1's primary held-out bands, the same six held-out playlists)."""
    d = highpz()
    b = [x for x in d["testb"] if x["direction"] == "primary"]
    f = [x for x in d["test1"] if x["train"] == b[0]["train"]] if b and "train" in b[0] else \
        [x for x in d["test1"] if x["train"] == ["1A", "1C", "1E", "1G", "1M", "1O"]]
    if len(b) != 1 or not f:
        raise ValueError(f"{PRECHARGE}: test B's primary direction or test 1's matching fold is missing")
    t, bands = b[0]["epsilon"]["terms"], f[0]["bands"]
    num = den = 0.0
    for k, band in (("S2|50", "-|all|50-60"), ("S2|60", "-|all|60-80")):
        data, eps = t[k][0], t[k][1]
        if data != bands[band][0]:
            raise ValueError(f"{PRECHARGE}: test B's {k} data {data} differs from test 1's {band} {bands[band][0]}")
        num += eps - bands[band][1]
        den += data - bands[band][1]
    return 100 * num / den


def highpz_rises(d: dict) -> bool:
    """test1/evis-by-pz.txt's data/fold table (good negative tracks, |sigma(q/p)/(q/p)| < 0.30, all playlists): in the
    20-40, 40-50, 50-60 and 60-80 bands, every listed cell exceeds the one before it along E_vis (at fixed p_par, rising
    E_vis is rising E_avail)."""
    if "(`evis_by_pz.py` → `evis-by-pz.txt`, good negative tracks, all playlists)" not in d["evis_readme"]:
        return False
    blk = d["evis"].split("data/fold (cells with fold >= 5)", 1)
    if len(blk) != 2:
        return False
    rows = {}
    for ln in blk[1].splitlines():
        m = re.match(r"\[(\d+\.\d), (\d+\.\d|inf)\)\s+(.*)$", ln.strip())
        if m:
            vals = [float(v) for v in m.group(3).split() if v != "NaN"]
            rows[(m.group(1), m.group(2))] = vals
    want = [("20.0", "40.0"), ("40.0", "50.0"), ("50.0", "60.0"), ("60.0", "80.0")]
    return all(k in rows and len(rows[k]) >= 2 and all(b > a for a, b in zip(rows[k], rows[k][1:])) for k in want)


HIGHPZ_CLAIMS = (
    ("high p_par: data/fold rises with visible energy, reco p_par + E_avail, in each reco band from 20 to 80 GeV/c",
     r"For negative tracks with well-measured curvature, the ratio of data to this prediction rises with visible energy, "
     r"$p_\parallel + E_{\mathrm{avail}}$, in each reconstructed $p_\parallel$ band from 20 to 80~GeV/$c$.",
     lambda d: highpz_rises(d) and "The fit variable is E_vis = reco p∥ + E_avail" in d["evis_readme"]),
    ("high p_par: A (one muon-independent recoil function) does not reproduce it",
     "A recoil-energy correction independent of the muon does not reproduce this rise.",
     lambda d: "primary: H_A (A1) contradicts" in d["atxt"] and "swap: H_A (A1) contradicts" in d["atxt"]),
    # C was fitted at reco p_par 20-40 and transferred upward. Its declaration leaves open a change where that fit has
    # no lever, such as one confined to true muon p_par >= 60 (DECLARATION.md "Contradicts", README.md "What follows").
    ("high p_par: C (a smooth true-E_nu rate change fitted at reco 20-40) does not, and a change where that fit has no "
     "lever stays open",
     r"Nor does a smooth dependence of the event rate on neutrino energy fitted at lower $p_\parallel$, although a "
     r"change confined to the highest muon momenta remains possible.",
     lambda d: (d["testc"]["reading"] == "contradicts"
                and "Reading for H_C (primary form, both directions): contradicts" in d["ctxt"]
                and "The fit sample is the training playlists, reco p∥ 20–40" in d["cdecl"]
                and "or that live where the 20–40 fit has no lever, such as an unanchored change confined to true ≥60"
                in d["cdecl"]
                and "**C** contradicts a smooth Eν rate change that is fitted at 20–40 and transferred upward"
                in d["creadme"]
                and "or that are confined to where 20–40 has no lever" in d["creadme"])),
    ("high p_par: B, a constant curvature offset, is inconclusive (it carries part of the excess, not all)",
     "A constant offset in the fitted curvature accounts for about",
     lambda d: "primary: H_B inconclusive" in d["btxt"] and "swap: H_B inconclusive" in d["btxt"]),
)


# OOFVC (#1420): the 2D distances under MINERvA's counting convention (a PROPOSAL for Joseph, 2026-11-27), bound to r3's
# score.json and the declaration's sec. 1.1 (the conventions) and sec. 2.3-2.4 (the operands at K = 10, the readings).
OOFVC = "oofv-convention-20261126"
OOFVC_OVERRIDE = None  # the self-test plants altered records here


def oofvc() -> dict:
    if OOFVC_OVERRIDE is not None:
        return OOFVC_OVERRIDE
    return {"score": json.loads((STATE / OOFVC / "receipts/attempt3-r3/score.json.txt").read_text()),
            "decl": (STATE / OOFVC / "OOFVC-DECLARATION.md").read_text()}


def _fv(sources: dict[str, str], name: str) -> str:
    """A values_fived16.tex macro's printed value ("<missing>" unless it is defined exactly once)."""
    m = _fv_table(sources["values_fived16.tex"]).get(name, ())
    return m[0] if len(m) == 1 else "<missing>"


@functools.lru_cache(maxsize=64)
def _fv_table(t: str) -> dict[str, tuple[str, ...]]:
    """Every \\@namedef{fv@<name>}{<value>} of one values_fived16.tex content: name -> its values, in file order
    (Q1b; before, _fv ran one findall over the whole file per lookup, 1.6 million times per self-test)."""
    out: dict[str, tuple[str, ...]] = {}
    for k, v in re.findall(r"\\@namedef\{fv@([^}]*)\}\{([^}]*)\}", t):
        out[k] = out.get(k, ()) + (v,)
    return out


def oofvc_ok(d: dict) -> bool:
    sc = d["score"]
    return sc["controls_pass"] is True and all(c["pass"] is True for c in sc["controls"].values())


def oofvc_before(d: dict, sources: dict[str, str]) -> bool:
    """The printed 'instead of' values are the production distances r3 reproduced (C-BASE), as the macros print them."""
    o = d["score"]["operands"]
    return (oofvc_ok(d) and _fv(sources, "c2c1-dibu") == f"{o['D_IBU_0']:.2f}" and _fv(sources, "c2c1-der") == f"{o['D_ER_0']:.2f}"
            and d["score"]["controls"]["C-BASE"]["D_IBU_vs_regenA3_max_rel"] < 1e-9
            and d["score"]["controls"]["C-BASE"]["D_ER_vs_tier1_rel"] < 1e-6
            and d["score"]["descriptive"]["D_IBU_every_K"]["R"]["10"] == o["D_IBU_R"]
            and d["score"]["descriptive"]["D_IBU_every_K"]["off"]["10"] == o["D_IBU_0"]
            and "- D_IBU^0 and D_IBU^R at K = 10;" in d["decl"])


OOFVC_CLAIMS = (
    ("OOFVC: the new sentences follow the existing IBU distance sentence (whose 0.54 is D_IBU_0)",
     "records_r13_sec5.tex",
     "Relative to Ref.~\\cite{MINERvA:2021owq}, ten-iteration IBU gives \\fvval{c2c1-dibu} per bin with the same metric, "
     "$V_{\\mathrm{pub}}$. MINERvA's released comparison code counts", lambda d, s: oofvc_before(d, s)),
    ("OOFVC: MINERvA's released comparison code (MAT's Cutter, CCInclusiveSignal.h, MINERvA-101) counts selected nu_mu "
     "CC events outside the phase space as signal, and non-nu_mu-CC events as background; the attribution is decl. "
     "1.1:47's, with no parity claim for the 2021 publication's histograms (decl. 1.1)",
     "records_r13_sec5.tex",
     "MINERvA's released comparison code counts the selected $\\nu_\\mu$ charged-current events that fall outside the "
     "truth phase space as signal.",
     lambda d, s: ("| selected ν_μ CC event failing the phase space (true vertex outside the fiducial volume, or θ_μ ≥ 20°, "
                   "or p∥ outside 1.5–60 GeV/c, or p_T ≥ 4.5 GeV/c) |" in d["decl"]
                   and "| **signal**: it fills the efficiency numerator at its true (p_T, p∥) and the migration |" in d["decl"]
                   and "| selected event that is not ν_μ CC (NC, ν̄_μ, ν_e) | background | background |" in d["decl"]
                   and "1. **`MAT/PlotUtils/Cutter.cxx` @ 0111c79de**" in d["decl"]
                   and "The exploratory README's caution stands: this is the convention of MINERvA's released comparison "
                   "code. Parity with\nthe 2021 publication's final production histograms has not been established." in d["decl"]
                   and oofvc_ok(d))),
    ("OOFVC: this analysis's production convention subtracts those events as background, where MINERvA's code counts "
     "them as signal (decl. 1.1's table, runEventLoopOmniFold.cpp:1453-1456 @ 57792e42); it defines PTMC's 'the "
     "production convention'",
     "records_r13_sec5.tex",
     "Our production convention instead subtracts these events as background.",
     lambda d, s: ("| | this analysis (production) | MINERvA's 2021 code |" in d["decl"]
                   and "| selected ν_μ CC event failing the phase space (true vertex outside the fiducial volume, or θ_μ ≥ 20°, "
                   "or p∥ outside 1.5–60 GeV/c, or p_T ≥ 4.5 GeV/c) | **background**, subtracted "
                   "(`runEventLoopOmniFold.cpp:1453-1456` @ 57792e42: `if(isSignal && inPS_bkg) continue;`) | **signal**: "
                   "it fills the efficiency numerator at its true (p_T, p∥) and the migration |" in d["decl"]
                   and oofvc_ok(d))),
    ("OOFVC: only those with a true muon in the reported range are counted (decl. 1.3 step 3); the two distances "
     "(operands at K = 10; the 'instead of' macros are the production ones)",
     "records_r13_sec5.tex",
     "If we count as signal those of these events whose true muon is in the reported $p_T$--$p_\\parallel$ range, "
     "the distance per bin falls from \\fvval{c2c1-dibu} to 0.20 for ten-iteration IBU and rises from \\fvval{c2c1-der} "
     "to 2.21 for the two-dimensional OmniFold result.",
     lambda d, s: (oofvc_before(d, s)
                   and "Only rows whose true muon is in the grid are included (step 3)." in d["decl"]
                   and d["score"]["controls"]["C-MOVE"]["pass"] is True)),
    ("OOFVC: so it does not account for the 2D shape difference (r_IBU LOWER, r_ER LITTLE CHANGE; decl. 2.4's statement)",
     "records_r13_sec5.tex", "This reclassification therefore does not account for the 2D shape difference with "
     "Ref.~\\cite{MINERvA:2021owq}.",
     lambda d, s: (oofvc_ok(d) and d["score"]["bands"]["r_IBU"] == "LOWER"
                   and d["score"]["bands"]["r_ER"] == "LITTLE CHANGE"
                   and d["score"]["ratios"]["r_IBU"] <= 0.80 and 0.95 <= d["score"]["ratios"]["r_ER"] <= 1 / 0.95
                   and d["score"]["statements"]["primary"] == "The reclassification moves the binned IBU's distance; at "
                   "this scale it does not move the OmniFold central value's"
                   and "| LOWER | LITTLE CHANGE or INTERMEDIATE | The reclassification moves the binned IBU's distance; at "
                   "this scale it does not move the OmniFold central value's |" in d["decl"])),
    ("OOFVC: the results-benchmarks sentence (r_ER LITTLE CHANGE; Sec. 6 no longer names it, re-bound 2026-12-07) names "
     "what was tested, Sec. 3.1's reclassification R, which only "
     "approximates the released code's convention (decl. 1.3 ruling 3, PTMC caveat (i)); no parity claim for the 2021 "
     "publication's histograms (decl. 1.1:47)", "records_r13_sec5.tex",
     "This reclassification therefore does not account for the 2D shape difference with "
     "Ref.~\\cite{MINERvA:2021owq}.",
     lambda d, s: (d["score"]["bands"]["r_ER"] == "LITTLE CHANGE" and oofvc_ok(d)
                   and "The exploratory README's caution stands: this is the convention of MINERvA's released comparison "
                   "code. Parity with\nthe 2021 publication's final production histograms has not been established." in d["decl"]
                   and "3. **Moved rows with a true muon outside the grid stay in the background** (the director's ruling 3)."
                   in d["decl"]
                   and "This is an approximation to MINERvA's truth-overflow handling." in d["decl"]
                   and "- (i) νμ CC rows whose true muon is outside the grid stay in the background, as an approximation "
                   "(OOFVC ruling 3);" in ptmc()["decl"])),
    # Retired 2026-12-23 (version 2): Sec. 6's two rows. Its sentence on the separate unfolding ("to about $1\%$, with a
    # correlated shape difference that depends partly on the unfolding method") is gone. Sec. 6 now gives the five-observable
    # result's integral as \fvval{vp-int-dpct-within}, which make_values_note.py --check binds.
)


def oofvc_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = oofvc()
    out = []
    for lab, f, sent, fact in OOFVC_CLAIMS:
        n = text(f, sources).count(sent)
        out.append((lab, n == 1 and fact(d, sources), f"sentence found {n} time(s) | record {fact(d, sources)}"))
    return out


# PTMC (v2 text; DECISION-20261201-ptmc-note-sentence.md): the paired test under R, OOFVC's counting, bound to the
# re-score's score.json (receipts/rescore-20261201, #1584) and to the declaration's sec. 0, 2.1, 4 and 5 rows. The
# test above's 75 modes are read-2's readout.json rank, the same record the c2c1 macros come from.
PTMC = "ptmc-20261127"
PTMC_OVERRIDE = None  # the self-test plants altered records here


def ptmc() -> dict:
    if PTMC_OVERRIDE is not None:
        return PTMC_OVERRIDE
    return {"score": json.loads((STATE / PTMC / "receipts/rescore-20261201/score.json.txt").read_text()),
            "decl": (STATE / PTMC / "PTMC-DECLARATION.md").read_text(),
            "c2c1": receipt("measurement-paper/5d-community-20261024/fd/receipts-ref-c2c1/step2/read-2/readout.json")}


def _1dp(x: float) -> str:
    return f"{x:.1f}"


def ptmc_ok(d: dict) -> bool:
    """Every control passes as the scorer recorded it, the disposition is formed and K = 10 is primary."""
    sc = d["score"]
    c = sc["controls"]
    plain = all(v["pass"] is True for k, v in c.items() if k not in ("disposition", "C-COUPLE", "C-D4"))
    couple = set(c["C-COUPLE"]) == {"p_off_c", "p_R_c"} and all(v["pass"] is True for v in c["C-COUPLE"].values())
    d4 = c["C-D4"] == {"absent": [], "mismatch": [], "skipped": []}
    return (plain and couple and d4 and c["disposition"] == "formed" and sc["disposition"] == "formed"
            and sc["primary_K"] == 10 and sc["schema"] == "ptmc-score/2")


def _arm(d: dict, k: str, reading: str) -> bool:
    x = d["score"]["readings"][k]
    rule = {"marginal": x["q95"] < x["T"] <= x["max"], "differ": x["T"] > x["max"]}[reading]
    return x["reading"] == reading and rule and x["n_replicas"] == 200 and x["rank"] == 50


PTMC_ROW2 = ("Under R (one shared refinement), the paired test reads marginal, where under the production convention in "
             "REF-C2C1's separate-refit protocol, on the same draws, N and rank, it reads differ. The two arms also differ "
             "in refinement protocol, so the change of reading is not isolated to the convention.")


def ptmc_row2(d: dict) -> bool:
    st = d["score"]["statement"]
    return (ptmc_ok(d) and d["score"]["PTMC-R1"] == "marginal" and d["score"]["PTMC-B"] == "differ"
            and st["row"] == 2 and st["text"] == PTMC_ROW2 and st["K"] == 10 and st["rank"] == 50
            and st["scope"] == "statistical detectability in the retained rank-50 modes, at K = 10"
            and "| marginal or agree | formed, differ |" in d["decl"]
            and "Every statement concerns **statistical detectability in the retained rank-50 modes, at K = 10.**" in d["decl"])


PTMC_CLAIMS = (
    # Amendment 1 (2026-12-01): the passage is seven sentences. Each row binds one sentence. The old three rows' record
    # facts are split across rows 1-5 unchanged, the caveat row is unchanged, and row 6 binds the new comparability
    # clause to the test above's N and rank differing from the arms'.
    ("PTMC: R is OOFVC's counting with one shared refinement, at K = 10 (decl. sec. 0, 2.1)",
     "records_noteapp_supplementary.tex",
     "We also ran the paired test at ten iterations with this reclassification and with one shared refinement of "
     "both unfoldings.",
     lambda d, s: (ptmc_row2(d) and "**R** is OOFVC's reclassification" in d["decl"]
                   and "- Here both methods consume one w̃, so δ carries no refit-to-refit noise." in d["decl"])),
    ("PTMC: R's T, q95, max at 1 dp, 200 replicas, rank 50 (score.json R_K10)",
     "records_noteapp_supplementary.tex",
     "It gives $T=128.5$, against 74.9 at the 95th percentile and 130.7 at the maximum of 200 paired replicas in the 50 "
     "retained modes.",
     lambda d, s: (ptmc_row2(d) and _arm(d, "R_K10", "marginal")
                   and [_1dp(d["score"]["readings"]["R_K10"][x]) for x in ("T", "q95", "max")] == ["128.5", "74.9", "130.7"])),
    ("PTMC: R reads marginal, q95 < T <= max (decl. sec. 4)",
     "records_noteapp_supplementary.tex",
     "This value is above the 95th percentile but not above the maximum.",
     lambda d, s: (ptmc_row2(d) and _arm(d, "R_K10", "marginal") and "| q̂₉₅ < T_R ≤ max̂ | **marginal** |" in d["decl"])),
    ("PTMC: B is the production convention in the separate refits of the T = c2c1-T (read 2, 382.8) test, T at 1 dp, "
     "from the same draws with the same N and rank (decl. sec. 0: 'at the same seeds, N and rank'; sec. 2.1; sec. 5: each arm has its own modes)",
     "records_noteapp_supplementary.tex",
     "With the production convention and the separate-refit protocol of the $T=\\fvval{c2c1-T}$ test, the paired test "
     "gives $T=129.1$ from the same bootstrap draws, with the same numbers of replicas and retained modes.",
     lambda d, s: (ptmc_row2(d) and _arm(d, "B_K10", "differ") and _1dp(d["score"]["readings"]["B_K10"]["T"]) == "129.1"
                   and _1dp(d["c2c1"]["K10"]["C2-R1"]["T"]) == _fv(s, "c2c1-T") == "382.8"
                   and "B's products were made the separate way." in d["decl"]
                   and "REF-C2C1's own products at the same seeds, N and rank" in d["decl"]
                   and "each arm has its own covariance, retained modes and\nbars." in d["decl"])),
    ("PTMC: B's q95 and max at 1 dp, and B reads differ, T > max (decl. sec. 4)",
     "records_noteapp_supplementary.tex",
     "Its 95th percentile is 76.9 and its maximum is 97.8, so this value is above the maximum.",
     lambda d, s: (ptmc_row2(d) and _arm(d, "B_K10", "differ")
                   and [_1dp(d["score"]["readings"]["B_K10"][x]) for x in ("q95", "max")] == ["76.9", "97.8"]
                   and "| T_R > max̂ | **differ** |" in d["decl"])),
    ("PTMC: the T = c2c1-T (read 2, 382.8) test's 300 replicas (c2c1-nrep) and 75 modes (read-2 rank) differ from both arms' 200 and 50, so "
     "its T is not comparable (DECISION-20261201-ptmc-note-sentence sec. 3)",
     "records_noteapp_supplementary.tex",
     "The $T=\\fvval{c2c1-T}$ test used \\fvval{c2c1-nrep} replicas and 75 modes, so its $T$ is not directly comparable "
     "with these values.",
     lambda d, s: (ptmc_row2(d) and d["c2c1"]["K10"]["C2-R1"]["rank"] == 75
                   and _1dp(d["c2c1"]["K10"]["C2-R1"]["T"]) == _fv(s, "c2c1-T") == "382.8"
                   and str(d["c2c1"]["K10"]["C2-R1"]["n_replicas"]) == _fv(s, "c2c1-nrep") == "300"
                   and all((d["score"]["readings"][k]["n_replicas"], d["score"]["readings"][k]["rank"]) != (300, 75)
                           for k in ("R_K10", "B_K10")))),
    ("PTMC: the caveat, deliberately narrower than decl. sec. 5 row 2's 'not isolated to the convention' (Amendment 1): "
     "the arms differ in refinement protocol, so the comparison cannot determine whether the convention changed the "
     "reading (decl. sec. 5 does not license attributing it to the convention, or the convention as the cause)",
     "records_noteapp_supplementary.tex",
     "The two arms also differ in refinement protocol, so this comparison cannot determine whether the counting "
     "convention changed the reading.",
     lambda d, s: (ptmc_row2(d) and "so the change of reading is not isolated to the convention." in d["decl"]
                   and '- "all else held fixed", or attributing a change of reading to the convention alone;' in d["decl"]
                   and "- that the convention is the cause of the IBU-OmniFold difference;" in d["decl"])),
)


def ptmc_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = ptmc()
    out = []
    for lab, f, sent, fact in PTMC_CLAIMS:
        n = text(f, sources).count(sent)
        out.append((lab, n == 1 and fact(d, sources), f"sentence found {n} time(s) | record {fact(d, sources)}"))
    return out


def highpz_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    t, d = text("records_noteapp_supplementary.tex", sources), highpz()
    return [(lab, t.count(s) == 1 and fact(d), f"sentence found {t.count(s)} time(s) | record {fact(d)}")
            for lab, s, fact in HIGHPZ_CLAIMS]



# Readability pass (Joseph's wording, 2026-11-28, via rewrite-helper and the director): verbal claims about the sixteen
# cells. Each fact is computed from the values_fived16.tex macros that print Table 3 (box edges), Table 4 (f-Rxx) and the
# H2 accounting, so a changed cell integral, box edge or count stops the build instead of leaving the words behind.
def _cell(s: dict[str, str], k: str) -> dict[str, str]:
    return {a: _fv(s, f"box-{k}-{a}") for a in ("pt", "pz", "eavail", "q3", "W")}


def _f(s: dict[str, str], k: str) -> float:
    try:
        return float(_fv(s, f"f-{k}"))
    except ValueError:
        return float("nan")


LOW_RECOIL = {"eavail": "0--0.8", "q3": "0--2"}
HIGH_Q3_W = {"q3": "2--100", "W": "1.8--100"}
LOW_PT, HIGH_PT, LOW_PZ, HIGH_PZ = {"pt": "0--0.7"}, {"pt": "0.7--4.5"}, {"pz": "1.5--4.5"}, {"pz": "4.5--60"}
CELLS16 = [f"R{i:02d}" for i in range(16)]


def _sel(s: dict[str, str], k: str, *want: dict[str, str]) -> bool:
    c = _cell(s, k)
    return all(c[a] == v for w in want for a, v in w.items())


def _quadrant(s: dict[str, str], *want: dict[str, str]) -> list[str]:
    return [k for k in CELLS16 if _sel(s, k, *want)]


def _about_equal_pair(s: dict[str, str]) -> bool:  # R00 and R01 hold most of their quadrant, within 25% of each other
    q = _quadrant(s, LOW_PT, LOW_PZ)
    a, b = _f(s, "R00"), _f(s, "R01")
    return (_sel(s, "R00", LOW_PT, LOW_PZ, LOW_RECOIL) and _sel(s, "R01", LOW_PT, LOW_PZ, HIGH_Q3_W) and len(q) == 4
            and 0.8 <= b / a <= 1.25 and (a + b) > 0.5 * sum(_f(s, k) for k in q))


def _five_times(s: dict[str, str]) -> bool:  # R04 is the low-recoil cell and about five times the next in its quadrant
    q = _quadrant(s, LOW_PT, HIGH_PZ)
    rest = [_f(s, k) for k in q if k != "R04"]
    return _sel(s, "R04", LOW_PT, HIGH_PZ, LOW_RECOIL) and len(q) == 4 and 4.5 <= _f(s, "R04") / max(rest) <= 5.5


def _r14_most(s: dict[str, str]) -> bool:  # R14 the largest, R07 the smallest, and each muon quadrant holds four cells
    quads = [_quadrant(s, a, b) for a in (LOW_PT, HIGH_PT) for b in (LOW_PZ, HIGH_PZ)]
    return (_sel(s, "R14", HIGH_PT, HIGH_PZ, HIGH_Q3_W) and max(CELLS16, key=lambda k: _f(s, k)) == "R14"
            and min(CELLS16, key=lambda k: _f(s, k)) == "R07" and sorted(sum(quads, [])) == CELLS16
            and all(len(q) == 4 for q in quads))


def _lowstab_selection(s: dict[str, str]) -> bool:  # three at low W, plus the one at any W in the high-pT, high-p_par quadrant
    high_e_low_q3 = {"eavail": "0.8--100", "q3": "0--2"}
    three = _quadrant(s, high_e_low_q3, {"W": "0--1.8"})
    fourth = _quadrant(s, HIGH_PT, HIGH_PZ, high_e_low_q3)
    named = _fv(s, "h2-lowstab-cells").replace(" and ", ", ").split(", ")
    return (len(three) == 3 and fourth == ["R15"] and _cell(s, "R15")["W"] == "0--100"
            and sorted(three + fourth) == sorted(named) and named[-1] == "R15")


def _h2_words(s: dict[str, str]) -> bool:  # "one unsupported box" and "the other four"; the counts close to sixteen
    try:
        n = {k: int(_fv(s, f"h2-{k}")) for k in ("nboxes", "nsupported", "nmerge", "nabsorbed", "nunreported")}
    except ValueError:
        return False
    return (n["nabsorbed"] == 1 and n["nunreported"] == 4 and n["nsupported"] + n["nabsorbed"] - n["nmerge"] == 16
            and n["nboxes"] - n["nsupported"] - n["nabsorbed"] == n["nunreported"])


KI113_A3 = ("measurement-paper/5d-community-20261024/ensemble-20261207/setA-completeness-20261212/rebuild/out-20261212/"
            "item1_a3.json")


def _ki113_r4_max() -> float:
    """item1_a3.json's KI-113-fixed R4 maximum (#2128's fix applied to A3R16 V1; Joseph approved 1.43 -> 1.45 via the
    director, 2026-12-16), admitted only when: the receipt reproduces the produced record exactly (C-REPRO max_rel_diff
    0.0), its produced maximum is the one H07 binds in record.json, the fixed maximum is R08's, and the fixed values
    fail both tolerances. Otherwise -1.0, which no printed value matches. R2 and R3 stay on record.json: the shift
    and the central cross section have no KI-113 path (the fix enters only the data-bootstrap replicas)."""
    d = receipt(KI113_A3)
    f, c = d["readings"]["R4_fixed"], d["controls"]["C-REPRO"]
    good = (c["max_rel_diff"] == 0.0 and d["readings"]["R4_produced"]["max"] == a3r16_v1(("R4_over_sigma_data", "max"))
            and f["argmax"] == "R08" and f["max"] == max(f["per_cell"])
            and d["readings"]["verdict_fixed"]["fails_both"] is True
            and f["median"] > d["readings"]["tolerances"]["median"] and f["max"] > d["readings"]["tolerances"]["max"])
    return f["max"] if good else -1.0


def _rounding_fails(s: dict[str, str]) -> bool:  # stab-max is A3's max, and both A3 values exceed the ENS1 bars
    a = receipt("s5e/cand/assess_receipt.json")["A3"]["data_rounding_probe_over_data_sigma"]
    lr = re.findall(r"\\@namedef\{lr@stab-max\}\{([^}]*)\}", s["values_landed.tex"])
    try:
        bars = float(_fv(s, "ens1-bar-median")), float(_fv(s, "ens1-bar-max"))
    except ValueError:
        return False
    return lr == [f"{a['max']:.1f}"] and a["median"] > bars[0] and a["max"] > bars[1]


_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}


def _lr(s: dict[str, str], name: str) -> str:
    m = re.findall(r"\\@namedef\{lr@" + re.escape(name) + r"\}\{([^}]*)\}", s["values_landed.tex"])
    return m[0] if len(m) == 1 else ""


def _abstract_coverage(s: dict[str, str]) -> bool:
    """Abstract (Joseph 2026-11-28): the printed "at most" count is AR23's and is the larger; the 2D joint counts are both 0
    ("never"); the sixteen-cell joint counts are at least 1 and below the minimum ("rarely"); every sixteen-cell mean bias
    is below its sigma (f1-bsig-ceil < 1, "within its quoted uncertainty")."""
    try:
        a, g = _WORDS[_lr(s, "cov2d-ar23-nflagged")], _WORDS[_lr(s, "cov2d-g18-nflagged")]
        j2 = (int(_lr(s, "cov2d-ar23-joint")), int(_lr(s, "cov2d-g18-joint")))
        lo, hi, kmin = int(_fv(s, "ll5d-njoint-min")), int(_fv(s, "ll5d-njoint-max")), int(_fv(s, "ll5d-kjoint-all"))
        bsig = float(_fv(s, "f1-bsig-ceil"))
    except (KeyError, ValueError):
        return False
    return a >= g and j2 == (0, 0) and 1 <= lo <= hi < kmin and bsig < 1 and _lr(s, "q-ncells") == "205"


def _sec4_joint_none(s: dict[str, str]) -> bool:
    """Sec. 4.1's "none" (Joseph 2026-12-08): both 2D joint counts are 0, the abstract row's j2 == (0, 0), over a
    positive printed ensemble size cov2d-ntoys."""
    try:
        j2 = (int(_lr(s, "cov2d-ar23-joint")), int(_lr(s, "cov2d-g18-joint")))
        n = int(_lr(s, "cov2d-ntoys"))
    except ValueError:
        return False
    return j2 == (0, 0) and n > 0


def a3r16_v1(*keys):
    """A3R16's V1 readings (record.json, #1499): the requested (reading, stat) values, or -1 unless every control passed,
    the argmax of R2, R3 and R4 is R08 and V1 fails both tolerances (0.3, 1.0), as the note states."""
    r = receipt("s5e/cand/a3-r16-rounding-20261128/receipts/run2/record.json")
    g = r["readings"]
    ok = (r["controls"]["C-FINITE"]["pass"] and all(g[k]["argmax"] == "R08" for k in
          ("R2_z_over_sigma_tot", "R3_pct_of_f", "R4_over_sigma_data"))
          and g["R4_over_sigma_data"]["median"] > 0.3 and g["R4_over_sigma_data"]["max"] > 1.0)
    vals = tuple(float(g[a][b]) for a, b in keys)
    if not ok:
        return -1.0 if len(vals) == 1 else tuple(-1.0 for _ in vals)
    return vals[0] if len(vals) == 1 else vals


# Sec. 4.2's sentences on the W injection test (E2; Joseph via desk 2026-12-19T10:25:56Z, "1 all 2 add 3 yes", relayed and
# verified by director-note). Re-bound 2026-12-24 (version 2, #2872): the test repeated at 139.57 MeV, five seeds, of which seed 42
# decides (w-injection-139-20261223/DECLARATION.md b83a50be, sections 4 and 5). The words are tier3-design's.
WINJ_REL = "v2-20261130/w-injection-139-result-20261224/result_139.json.txt"
WINJ_SHA = "ad376d1a7220b31aa8bd8226b1f980009a2f8bcbe6e56d0bc35cc9a8a3295757"
WINJ_OVERRIDE = None  # the self-test plants altered record bytes here
# The 135 MeV test (OUTCOME-20261013-5d-injected-w-closure-pass.md; job 59719296), still printed as "gave 0.180".
WREC_REL = "wclosure-5d-20261012/closure_5d_w_bottom_line.json"
WREC_SHA = "5141558b4541fb4d45f63a79fa4ad5073857f0101081e7b1830cd438193d6888"
WREC_OVERRIDE = None  # and here
W_LIMIT = 0.20


def _winj() -> list[dict] | None:
    """The five fits at 139.57 MeV, seed 42 first, or None. Residual and ratio are formed again from each fit's W spectrum."""
    raw = WINJ_OVERRIDE if WINJ_OVERRIDE is not None else (STATE / WINJ_REL).read_bytes()
    if hashlib.sha256(raw).hexdigest() != WINJ_SHA:
        return None
    d = json.loads(raw)
    fits, top = d["fits"], d["untrained"]["injected_minus_1_W"][1]
    good = (d["schema"] == "w-injection-139/1" and d["rule"] == "the ratio of seed 42 is below 0.2" and d["outcome"] == "meets its criterion"
            and [f["seed"] for f in fits] == [42, 52, 62, 72, 82] and d["untrained"]["feature_bins"] == [1]
            and all(f["feature_bins"] == [1] and len(f["unfolded_over_reference_W"]) == 6 and len(f["unfolded_over_reference_eavail_W"]) == 7
                    and abs(f["injected"] - top) < 1e-9 and abs(f["residual"] - (1 - f["unfolded_over_reference_W"][1])) < 1e-9
                    and abs(f["ratio"] - f["residual"] / f["injected"]) < 1e-9 for f in fits))
    return fits if good else None


def _wrec() -> dict | None:
    """The 135 MeV test's record, or None."""
    raw = WREC_OVERRIDE if WREC_OVERRIDE is not None else (STATE / WREC_REL).read_bytes()
    if hashlib.sha256(raw).hexdigest() != WREC_SHA:
        return None
    d = json.loads(raw)
    b = d["primary_bottom_line"]
    return d if b["verdict"] == "PASS" and b["tol"] == W_LIMIT and abs(b["residual"] / b["injected"] - b["ratio"]) < 1e-9 else None


def _w_recovery(s: dict[str, str]) -> bool:
    """0.179 for seed 42, below 0.20; 0.179 to 0.180 for the five seeds; 0.180 at 135 MeV."""
    fits, old = _winj(), _wrec()
    if fits is None or old is None:
        return False
    r = [f["ratio"] for f in fits]
    return (f"{r[0]:.3f}" == "0.179" and r[0] < W_LIMIT and f"{min(r):.3f}" == "0.179" and f"{max(r):.3f}" == "0.180"
            and f"{old['primary_bottom_line']['ratio']:.3f}" == "0.180")


W_DILUTE = "averages out in the $W$ projection"


def _w_peak(s: dict[str, str]) -> bool:
    """The peak bin, W from 1.1 to 1.4 GeV, with seed 42: the injection raised it by 23%, the unfolded W spectrum is 4.1% low there, 4.6% is
    allowed (the limit times the injected feature), and its neighbors are 3.1% and 2.6% high. All seven (E_avail, W) cells are low with
    every seed: by 2.2% to 9.2% with seed 42, by up to 9.4% with the others. The earlier claim, that the cells' shift averages out, stays
    out of the note. The 135 MeV record gives the W edges, which this one doesn't list."""
    fits, old = _winj(), _wrec()
    if fits is None or old is None:
        return False
    f, w = fits[0], fits[0]["unfolded_over_reference_W"]
    low = [[1 - row[1] for row in g["unfolded_over_reference_eavail_W"]] for g in fits]
    return (old["w_edges"][1:3] == [1.1, 1.4] and f"{100 * f['injected']:.0f}" == "23" and f"{100 * f['residual']:.1f}" == "4.1"
            and f"{100 * W_LIMIT * f['injected']:.1f}" == "4.6" and f["residual"] < W_LIMIT * f["injected"]
            and f"{100 * (w[0] - 1):.1f}" == "3.1" and f"{100 * (w[2] - 1):.1f}" == "2.6"
            and f"{100 * min(low[0]):.1f}" == "2.2" and f"{100 * max(low[0]):.1f}" == "9.2" and min(min(c) for c in low) > 0
            and f"{100 * max(max(c) for c in low[1:]):.1f}" == "9.4"
            and not any(W_DILUTE in text(f, s) for f in ("sec3_strategy.tex", "sec4_closure.tex", "sec5_xsec.tex", "sec6_conclusions.tex")))


def _quadrant_max(s: dict[str, str]) -> bool:  # the abstract prints |QC|, so QC must be the largest |difference|
    try:
        d = {q: abs(float(_fv(s, f"cr-Q{q}-dpct"))) for q in "ABCD"}
    except ValueError:
        return False
    return max(d, key=d.get) == "C"


# Sec. 3.2's IBU/OmniFold sentence (Joseph 2026-11-28, via the director): IBUB's matched comparison, #1460 (e2f68194),
# mse_ibub.json pinned by its README's sha256. The printed "about 5%" and "about 10%" are make_values_landed.py's
# ibumse-sd-pct and ibumse-mse-pct, derived from the same record.
IBUMSE_REL = "measurement-paper/5d-community-20261024/fd/receipts-ibub/xreview-mse-20261128/mse_ibub.json"
IBUMSE_SHA = "00fc379c271685a63fce14f62a41dd12abb2964a04252a9fcf10480c3b02599b"
IBUMSE_OVERRIDE = None  # the self-test plants an altered record here


def ibumse_record():
    if IBUMSE_OVERRIDE is not None:
        return IBUMSE_OVERRIDE
    path = STATE / IBUMSE_REL
    if not path.exists():
        return None
    raw = path.read_bytes()
    return json.loads(raw) if hashlib.sha256(raw).hexdigest() == IBUMSE_SHA else None


def _ibu_mse(s: dict[str, str]) -> bool:
    """Every median SD ratio in (1, 1.055], every median MSE ratio in (1, 1.105], IBU's median |bias| below OmniFold's at
    both tunes and K = 5, 10, and the printed percentages are the rounded maxima."""
    m = ibumse_record()
    if m is None:
        return False
    try:
        h = [(m[t]["headline"], k) for t in ("G18", "AR23") for k in (5, 10)]
        sd = [x[f"IBU{k}/OF"]["med_sd_ratio"] for x, k in h]
        mse = [x[f"IBU{k}/OF"]["med_mse_ratio"] for x, k in h]
        bias = all(x[f"IBU{k}"]["med_abs_bias_pct"] < x["OF"]["med_abs_bias_pct"] for x, k in h)
    except (KeyError, TypeError):
        return False
    return (all(1 < r <= 1.055 for r in sd) and all(1 < r <= 1.105 for r in mse) and bias
            and _lr(s, "ibumse-sd-pct") == str(round(100 * (max(sd) - 1)))
            and _lr(s, "ibumse-mse-pct") == str(round(100 * (max(mse) - 1))))



# App. C's run-period sentence (Joseph 2026-11-28, via the director): RP-READOUT item 2 (#1468), rp_readout.json pinned by
# its SHA256SUMS line, and the declaration pinned by the sha its readout prints. Groups A, B, C are the declaration's
# sec. 0 groups (5B's PA, PB, PC), the note's early, middle and late (Sec. 3.2's run-period paragraph).
RP_DIR = "rp-readout-20261128"
RP_SHA = "0d267f0ee5504ce765a91b5c8cfcf2becf133a232b2ae772af579f003578bcde"
RP_DECL_SHA = "30153c2a6c729e3bc9bbef6162beb9a1d58b9ab47d13b8609d887adda4353d34"
RP_PERIODS = "measurement-paper/5d-community-20261024/fd/readout/fd_ct_5b_periods.json"
RP_OVERRIDE = None  # the self-test plants an altered record here


def rp_record():
    if RP_OVERRIDE is not None:
        return RP_OVERRIDE
    raw, decl = (STATE / RP_DIR / "run/rp_readout.json").read_bytes(), (STATE / RP_DIR / "DECLARATION.md").read_bytes()
    if hashlib.sha256(raw).hexdigest() != RP_SHA or hashlib.sha256(decl).hexdigest() != RP_DECL_SHA:
        return None
    rec = json.loads(raw)
    per = json.loads((STATE / RP_PERIODS).read_bytes())
    if hashlib.sha256((STATE / RP_PERIODS).read_bytes()).hexdigest() != rec["operands_sha256"]["periods"]:
        return None
    return {"rec": rec, "decl": decl.decode(), "periods": per["constants"]["periods"]}


RP_RATIOS = ("1.60", "1.40", "1.53")


def _rp_groups(s: dict[str, str]) -> bool:
    """Every item-2 control passed; A, B, C (early, middle, late) print as 1.60, 1.40, 1.53 at two decimals, each EXCESS
    PRESENT with (R - 1)/sigma >= 3 (statistical errors only); the groups are 1A-1F, 1G 1L 1M, 1N-1P, and Sec. 3.2's
    run-period paragraph names them early (1A--1F), middle (1G--1M), and late (1N--1P)."""
    d = rp_record()
    if d is None:
        return False
    try:
        i2 = d["rec"]["item2"]
        g = [i2["groups"][k] for k in "ABC"]
        ok = (set(i2["controls_passed"]) == {"C2-POT", "C2-PL", "C2-MERGED", "C2-INDIV", "C2-README"}
              and tuple(f"{x['R']:.2f}" for x in g) == RP_RATIOS
              and all(x["class"] == "EXCESS PRESENT" and (x["R"] - 1) / x["sigma"] >= 3 and x["z_vs_1"] >= 3 for x in g))
    except (KeyError, TypeError, ZeroDivisionError):
        return False
    return (ok and d["periods"] == {"PA": "1A-1F", "PB": "1G 1L 1M", "PC": "1N-1P"}
            and "The three run-period groups are A = 1A–1F, B = 1G 1L 1M, C = 1N 1O 1P." in d["decl"]
            and "Signs are `-` and `+` together" in d["decl"] and "\"High p∥\" means bands 2 and 3." in d["decl"]
            and "early (1A--1F), middle (1G--1M), and late (1N--1P) groups" in s["records_r11_trim.tex"])  # trim 2026-12-08


# Sec. 5.4's first sentence (Joseph 2026-11-28, via the director), on the figure's own values file (the data product
# Fig. sixteen-cell-generator-residuals plots): every pooled high-pT margin (g - f)/f is negative for the three hydrocarbon
# predictions, and "In several cells the difference is much smaller than the reported uncertainty" means at least three distinct high-pT cells
# in which at least one of them is within half the reported per-cell sigma (|margin| < 0.5 sigma_rep).
# 2026-12-11 (Q10): the figure is now panel (b) of fived16_combined.pdf, and the record is its producer's values file,
# whose bands and residuals equal the retired fived16_genresidual_values.json (bb901af8) exactly, key for key
# (note-fig910-20261211/runs/CHECKS.txt). Was note-vffigs-20261126/figs/fived16_genresidual_values.json, bb901af8.
GENRESID_REL = "2d-closeout/stageF/methods/note-fig910-20261211/figs/fived16_combined_values.json"
GENRESID_SHA = "dba1868ace699bf3c5065be12c21623ce1199ac45b0ce0059fe3cfcaf61a20e5"
GENRESID_OVERRIDE = None  # the self-test plants an altered record here
HIGH_PT_CELLS = [f"R{i:02d}" for i in range(8, 16)]
HYDROCARBON = ("genie_cv", "genie_mec", "mnvtune_v1")


def genresid_record():
    if GENRESID_OVERRIDE is not None:
        return GENRESID_OVERRIDE
    raw = (STATE / GENRESID_REL).read_bytes()
    return json.loads(raw) if hashlib.sha256(raw).hexdigest() == GENRESID_SHA else None


def _highpt_margins(s: dict[str, str]) -> bool:
    d = genresid_record()
    if d is None:
        return False
    try:
        sig = d["relative_sigma_reported_pct"]
        ser = {x["name"]: x["residual_pct"] for x in d["series"]}
        m = {(p, c): ser[p][c] / sig[c] for p in HYDROCARBON for c in HIGH_PT_CELLS}
        hi_pt = all(_sel(s, c, HIGH_PT) for c in HIGH_PT_CELLS) and not any(_sel(s, c, HIGH_PT) for c in CELLS16[:8])
    except (KeyError, TypeError, ZeroDivisionError):
        return False
    close = {c for (p, c), r in m.items() if abs(r) < 0.5}
    return (hi_pt and d["covariance"] == "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"
            and all(r < 0 for r in m.values()) and len(close) >= 3)



# Sec. 5.2's per-playlist step sentences (Joseph 2026-11-28, via rewrite-helper and the director): RPD's R1 (fd_rpd.json,
# the same pin make_values_fived16.py's "rpd" readout uses), ranked on the unfolded t_X only. The reference form is
# FD-RPD-DECLARATION.md's R1: each early playlist against the exposure-weighted 1A-1F combination with itself left out.
RPD_REL = "measurement-paper/5d-community-20261024/fd/receipts-rpd/run/readout/fd_rpd.json"
RPD_SHA = "c0b06cfd2d11d99fc9226d054e68b951231f5d02e81ea3abc80cf7f89b624658"
RPD_DECL_REL = "measurement-paper/5d-community-20261024/FD-RPD-DECLARATION.md"
RPD_DECL_SHA = "b3413ffc06a9df935df649d22b6cbad505640fdb7df9d6fbae5650f2c29f92f5"
RPD_OVERRIDE = None  # the self-test plants an altered record here
RPD_EARLY, RPD_LATE = ["1A", "1B", "1C", "1D", "1E", "1F"], ["1N", "1O", "1P"]


def rpd_record():
    if RPD_OVERRIDE is not None:
        return RPD_OVERRIDE
    raw, decl = (STATE / RPD_REL).read_bytes(), (STATE / RPD_DECL_REL).read_bytes()
    if hashlib.sha256(raw).hexdigest() != RPD_SHA or hashlib.sha256(decl).hexdigest() != RPD_DECL_SHA:
        return None
    return {"rec": json.loads(raw), "decl": decl.decode()}


# 2026-12-21 (KI-113 item 2, director-note): Fig. 3(b)'s after-unfolding bars are now item2_rpd.json's sigma_fixed (the
# KI-113-fixed replicas), so "consistent with zero in the early playlists" must hold against those bars as well as R1's.
ITEM2_REL = ("measurement-paper/5d-community-20261024/ensemble-20261207/setA-completeness-20261212/rebuild/out-20261221/"
             "item2_rpd.json")
ITEM2_SHA = "6c853bb44790f6a6f4839b5521ef2f047ad2c5fbad3ff9d15366bba4fa1568da"


def item2_sigma_fixed():
    raw = (STATE / ITEM2_REL).read_bytes()
    return json.loads(raw)["readings"]["sigma_fixed"] if hashlib.sha256(raw).hexdigest() == ITEM2_SHA else None


def _rpd_playlists(s: dict[str, str]) -> bool:
    """1L and 1M are the two largest unfolded t_X; 1G and every late t_X lie below both; every early |t_X| is within
    2 sigma_X, both R1's and KI-113 item 2's sigma_fixed (Fig. 3(b)'s bars until 2026-12-22); R1 was computed (stage-0 SEES); and the
    declaration's R1 reference leaves X out of the 1A-1F mean."""
    d, sf = rpd_record(), item2_sigma_fixed()
    if d is None or sf is None:
        return False
    try:
        r1, br = d["rec"]["R1"], d["rec"]["stage0"]["branch"]
        tt, sg = r1["t"], r1["sigma"]
        rank = sorted(tt, key=tt.get, reverse=True)
        ok = (br == "SEES" and sorted(tt) == sorted(RPD_EARLY + ["1G", "1L", "1M"] + RPD_LATE)
              and set(rank[:2]) == {"1L", "1M"} and all(tt[x] < min(tt["1L"], tt["1M"]) for x in ["1G"] + RPD_LATE)
              and all(abs(tt[x]) < 2 * sg[x] and abs(tt[x]) < 2 * sf[x] for x in RPD_EARLY))
    except (KeyError, TypeError):
        return False
    return (ok and "**The reference** A*_X is the exposure-weighted combination of the 1A–1F playlists' D values." in d["decl"]
            and "over 1A–1F, leaving X out when X is in 1A–1F." in d["decl"])



# Sec. 3.2's window sentences (Joseph 2026-11-28, via rewrite-helper and the director): the step "compares the double
# ratio formed from yields integrated over 8--15 GeV/c with that over 1.5--8 GeV/c", and "the late group's double ratio is
# also 5--6% above unity in both windows". G4's committed make_runperiod_figure.py (sha-pinned) defines both: STEP_LO and
# STEP_HI, and ratio()'s qr, a ratio of window-summed (D - B)/S yields. Hosted CI has no numpy, so the window levels are
# recomputed here in stdlib Python from the script's own pinned inputs, and must reproduce the steps the script itself
# wrote to runperiod_values.json (PB and PC reco_step_pct) to 1e-9.
G4_DIR = "2d-closeout/stageF/methods/methods-short-20261109/lrows-g/g4-runperiod"
G4_SCRIPT_SHA = "b81c026c73a9b393261c4fe12ed06703340c22a3256715c09bbb91526ee22eba"
G4_VALUES_SHA = "f63074b1d8af178f6a1b14b48f5fb23ea42610e0a75c2c07d8b59b5e93ce0386"
G4_OVERRIDE = None  # the self-test plants altered levels here
G4_GROUPS = {"PA": ["1A", "1B", "1C", "1D", "1E", "1F"], "PB": ["1G", "1L", "1M"], "PC": ["1N", "1O", "1P"]}


def _npz_f8(zf, name: str) -> tuple[tuple[int, ...], list[float]]:
    """A little-endian float64 C-order array of an open .npz (zipfile), as (shape, flat values)."""
    raw = zf.read(f"{name}.npy")
    if raw[:6] != b"\x93NUMPY":
        raise ValueError(f"{name}.npy is not an .npy array")
    hl = struct.unpack("<H", raw[8:10])[0] if raw[6] == 1 else struct.unpack("<I", raw[8:12])[0]
    start = 10 if raw[6] == 1 else 12
    h = ast.literal_eval(raw[start:start + hl].decode("latin1"))
    if h["descr"] != "<f8" or h["fortran_order"]:
        raise ValueError(f"{name}.npy is not a C-order <f8 array: {h}")
    n = math.prod(h["shape"])
    return tuple(h["shape"]), list(struct.unpack(f"<{n}d", raw[start + hl:start + hl + 8 * n]))


def g4_levels():
    """{X: (q over 1.5-8, q over 8-15, step reproduced)} for PB and PC against PA, or None if a pin or a source line fails."""
    if G4_OVERRIDE is not None:
        return G4_OVERRIDE
    import zipfile
    base = STATE / G4_DIR
    src, vals = (base / "make_runperiod_figure.py").read_bytes(), (base / "runperiod_values.json").read_bytes()
    pins = json.loads((base / "inputs.json").read_text())
    if hashlib.sha256(src).hexdigest() != G4_SCRIPT_SHA or hashlib.sha256(vals).hexdigest() != G4_VALUES_SHA:
        return None
    code = src.decode()
    for line in ("STEP_LO, STEP_HI = (1.5, 8.0), (8.0, 15.0)",
                 "        a, b = (Dn - Bn) / Sn, (Dd - Bd) / Sd",
                 "        qr = lambda s: ((Dn[s].sum() - Bn[s].sum()) / Sn[s].sum()) / ((Dd[s].sum() - Bd[s].sum()) / Sd[s].sum())",
                 "        return q, eq, qr(hi) / qr(lo) - 1.0",
                 '        ax.errorbar(ctr * 0.97, qr, xerr=[lo_e * 0.97, hi_e * 0.97], yerr=eqr, fmt="o", ms=3, lw=.8, color="#1f4e8c",'):
        if line not in code:
            return None
    raw = {k: (STATE.parents[2] / pins[k]["path"]).read_bytes() for k in ("work_proxy", "proxy_meta")}
    if any(hashlib.sha256(raw[k]).hexdigest() != pins[k]["digest"] for k in raw):
        return None
    meta = json.loads(raw["proxy_meta"])
    import io
    with zipfile.ZipFile(io.BytesIO(raw["work_proxy"])) as zf:
        _, edges = _npz_f8(zf, "edges__ana__pz")
        arr = {}
        for p in meta:
            for c in "DSB":
                shp, v = _npz_f8(zf, f"{p}__ana__{c}")
                arr[p, c] = [sum(v[i * shp[1] + j] for i in range(shp[0])) for j in range(shp[1])]  # summed over p_T
    k = {p: meta[p]["pot_data"] / meta[p]["pot_mc"] for p in meta}

    def win(group, lo, hi):
        s = [j for j in range(len(edges) - 1) if edges[j] >= lo and edges[j + 1] <= hi]
        d = sum(arr[p, "D"][j] for p in group for j in s)
        b = sum(k[p] * arr[p, "B"][j] for p in group for j in s)
        si = sum(k[p] * arr[p, "S"][j] for p in group for j in s)
        return (d - b) / si

    panels, out = json.loads(vals)["panels"], {}
    for X in ("PB", "PC"):
        q = [win(G4_GROUPS[X], *w) / win(G4_GROUPS["PA"], *w) for w in ((1.5, 8.0), (8.0, 15.0))]
        out[X] = (q[0], q[1], abs(100 * (q[1] / q[0] - 1) - panels[X]["reco_step_pct"]) < 1e-9)
    return out


def _g4_windows(s: dict[str, str]) -> bool:
    """The steps reproduce the script's own; the printed rp-pb-reco and rp-pc-reco are those steps at two decimals; the
    late group's two window levels both round to 5 or 6 percent above unity."""
    d = g4_levels()
    if d is None:
        return False
    pb, pc = d["PB"], d["PC"]
    return (pb[2] and pc[2] and _fv(s, "rp-pb-reco") == f"{100 * (pb[1] / pb[0] - 1):.2f}"
            and _fv(s, "rp-pc-reco") == f"{100 * (pc[1] / pc[0] - 1):.2f}"
            and all(round(100 * (x - 1)) in (5, 6) for x in pc[:2]))



# Fig. 5's caption (Joseph 2026-11-28, via rewrite-helper and the director), on the installed redesign's record
# (note-fig5-rfinal-20261128, limitation-resolver): figures/runperiod_steps.pdf must be that record's PDF, and
# fig5_values.json (sha-pinned) must carry the inputs these claims already pin. "Persists at similar magnitude after
# unfolding" = for the middle group (G4's PB) and each middle playlist, the unfolded step is within 25% of the reconstructed
# one; "largest in the middle run periods" = every middle playlist's step exceeds every early and late playlist's, before
# and after unfolding. The right panel's unfolded points are RPD R1's t_X; the dashed levels are G4's window levels.
# 2026-12-12 (Q11a, director-note): the figure is now note-q11a-panels-20261212's column-width redraw with panel letters,
# drawn by make_fig3_col.py, whose computation is make_fig5_rfinal.py's byte for byte (derive_fig3_col.py); its
# fig5_values.json equals the earlier record's at every leaf but code_sha256 and one summation-order float, 3.7e-11
# (runs/CHECKS.txt).
# 2026-12-21 (KI-113 item 2, director-note; the director's request after #2484): the figure is now
# note-ki113-fig3b-20261221's redraw, make_fig3b_ki113.py = make_fig3_col.py with panel (b)'s after-unfolding bars from
# item2_rpd.json readings.sigma_fixed (KI-113-fixed replicas). Its fig5_values.json equals note-q11a-panels-20261212's at
# every leaf but the bars (exactly 100 x sigma_fixed), code_sha256 and an added item2_rpd input pin (runs/CHECKS.txt).
# 2026-12-22 (tier3-design's ruling 4, V2-GROUPD-1222): panel (b) shows the before-unfolding points only, because the
# after-unfolding ones are five-observable results of the 135 MeV version. The figure is note-fig3b-recoonly-20261222's;
# its fig5_values.json equals note-ki113-fig3b-20261221's at every leaf that stays (runs/CHECKS.txt). "Persists at similar
# magnitude after unfolding" left the caption, and "largest in the middle run periods" is now tested before unfolding only.
FIG5_DIR = "2d-closeout/stageF/methods/note-fig3b-recoonly-20261222"
FIG5_VALUES_SHA = "bc4418cda9543d4ed5e1c809e1082003d2cc43d28f4bfe17b1ef22e87cd26562"
FIG5_PDF_SHA = "9e9c0a1fcdf9cf9ac7034641ef9c1870a82632b12d7a74d519cfb19ef3b770bb"
FIG5_OVERRIDE = None  # the self-test plants an altered record here
FIG5_MIDDLE = ["1G", "1L", "1M"]


def fig5_record():
    if FIG5_OVERRIDE is not None:
        return FIG5_OVERRIDE
    raw = (STATE / FIG5_DIR / "fig5_values.json").read_bytes()
    pdfs = [HERE / "figures/runperiod_steps.pdf", STATE / FIG5_DIR / "figs/runperiod_steps.pdf"]
    if hashlib.sha256(raw).hexdigest() != FIG5_VALUES_SHA or any(
            not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != FIG5_PDF_SHA for p in pdfs):
        return None
    if f"{FIG5_PDF_SHA}  runperiod_steps.pdf" not in (STATE / FIG5_DIR / "figs/SHA256SUMS").read_text():
        return None
    return json.loads(raw)


def _fig5_caption(s: dict[str, str]) -> bool:
    d, g4 = fig5_record(), g4_levels()
    if d is None or g4 is None:
        return False
    try:
        pins, reco = d["inputs_sha256"], d["reco_step_pct"]
        others = RPD_EARLY + RPD_LATE
        same = (pins["fd_rpd"] == RPD_SHA and pins["runperiod_values"] == G4_VALUES_SHA
                and sorted(reco) == sorted(FIG5_MIDDLE + others)
                and not any(k.startswith("unfolded") for k in d)
                and abs(d["middle_reco_levels"]["L"] - g4["PB"][0]) < 1e-12
                and abs(d["middle_reco_levels"]["H"] - g4["PB"][1]) < 1e-12
                and _fv(s, "rp-pb-reco") == f"{d['middle_reco_step_pct']:.2f}")
        largest = min(reco[x] for x in FIG5_MIDDLE) > max(reco[y] for y in others)
    except (KeyError, TypeError, ValueError):
        return False
    return same and largest


# The 3D spectrum and anchor (sec5_xsec.tex sec:3d-spectrum and sec:3d-anchor; the director's tidy-up list,
# 2026-12-01). The 3D product is RE-1's P3, xsec_3d_p3.root (RE1-REPORT-2.md, rows 328, 329 and 343 of its printed-
# numbers table, with run2/f/numbers.json, run2/readouts/report2_extras.json and the modedecomp table of
# run2/f/new/f_redraw3d.log). The comparison with the 2D result is RE-2 part C's refined arm (values_table.tsv rows 30
# and 32, refined_value): the same P3 against E_R, the 2D result the note reports (values.tex's \sigTwoD is E_R's).
# purity_value is the same P3 against E_U and is not the printed comparison.
RE1_DIR = "2d-closeout/stageF/methods/re1"
RE2C_DIR = "2d-closeout/stageF/methods/re2/run/partc_r2/partc-r2"
P3_SHA = "c16b622b4970800121b1d92dad91407878e0f4546375bfe27cdd3257d46d8c63"
E_R_SHA = "a5c13fc38d64242bc9ee459fac87568a2f97fddf7a3ac97cc6f91eb4c2a31cef"
THREED_OVERRIDE = None  # the self-test plants altered records here


def threed() -> dict:
    if THREED_OVERRIDE is not None:
        return THREED_OVERRIDE
    vt = _json((STATE / RE2C_DIR / "values_table.json").read_text())["rows"]
    return {"numbers": _json((STATE / RE1_DIR / "run2/f/numbers.json").read_text()),
            "extras": _json((STATE / RE1_DIR / "run2/readouts/report2_extras.json").read_text()),
            "report": (STATE / RE1_DIR / "RE1-REPORT-2.md").read_text(),
            "log": (STATE / RE1_DIR / "run2/f/new/f_redraw3d.log").read_text(),
            "vt": {r["id"]: r for r in vt},
            "partc": _json((STATE / RE2C_DIR / "partc_numbers.json").read_text())}


def _report_row(d: dict, head: str) -> str:
    rows = [x for x in d["report"].splitlines() if x.startswith(head)]
    return rows[0] if len(rows) == 1 else ""


def threed_table(d: dict) -> list[tuple[float, float, float]]:
    """The modedecomp table's (low edge, high edge, data) rows, data from the P3 product (its [input] line)."""
    sec = d["log"].split("===== modedecomp =====", 1)[1].split("[integrated", 1)[0]
    return [(float(a), float(b), float(x)) for a, b, x in
            re.findall(r"^\s*\d+\s+\[([0-9.]+),([0-9.]+)\)\s+([0-9.]+e[-+][0-9]+)\s", sec, re.M)]


def threed_ok(d: dict) -> bool:
    """One product throughout: the P3 numbers agree with the report's P3 column, the table, and RE-2's refined arm."""
    p3 = d["numbers"]["p3"]
    t = threed_table(d)
    pc = d["partc"]["threeD_p3_vs_central"]
    return (len(t) == 7 and f"[input] {P3_SHA[:12]}  " in d["log"]
            and _report_row(d, "| 2.19e-38, first E_avail bin").endswith(f"| {p3['eavail_first']:.4e} | **2.18e-38** |")
            and _report_row(d, "| 6.8e-41, catch bin").endswith(f"| {p3['eavail_catch']:.3e} | **6.7e-41** |")
            and _report_row(d, "| data total 3.08e-38").endswith(f"| {d['extras']['total3d']['p3']:.4e} | **3.07e-38** |")
            and d["extras"]["inputs_sha256"]["p3"] == P3_SHA
            and f"{t[0][2]:.3e}" == f"{p3['eavail_first']:.3e}" and f"{t[-1][2]:.3e}" == f"{p3['eavail_catch']:.3e}"
            and d["partc"]["arm"] == "refined" and d["partc"]["inputs"]["p3"]["sha256"] == P3_SHA
            and d["partc"]["inputs"]["central"]["sha256"] == E_R_SHA and pc["n_cells"] == 205
            and d["vt"]["lit-3d-total-change"]["refined_value"] == pc["total_change_percent"]
            and d["vt"]["lit-3d-scatter"]["refined_value"] == pc["sd_ratio"])


def threed_value(key: str) -> float:
    d = threed()
    if not threed_ok(d):
        return -1.0
    return {"first": 1e38 * d["numbers"]["p3"]["eavail_first"], "catch": 1e41 * d["numbers"]["p3"]["eavail_catch"],
            "total": 1e38 * d["extras"]["total3d"]["p3"],
            "change": d["vt"]["lit-3d-total-change"]["refined_value"],
            "scatter": 100 * d["vt"]["lit-3d-scatter"]["refined_value"]}[key]


def threed_shares() -> tuple[float, float]:
    """Percent of the E_avail-integrated cross section below 0.8 GeV and in the [3,100] GeV bin (table content x width)."""
    d = threed()
    if not threed_ok(d):
        return (-1.0, -1.0)
    t = threed_table(d)
    tot = sum((b - a) * x for a, b, x in t)
    return (100 * sum((b - a) * x for a, b, x in t if b <= 0.8) / tot, 100 * (t[-1][1] - t[-1][0]) * t[-1][2] / tot)


THREED_CLAIMS = (
    ("3D spectrum: it falls monotonically, from the lowest bin [0, 0.1) (f_redraw3d.log modedecomp, P3)",
     "records_r13_sec5.tex", "The 3D available-energy spectrum peaks at low recoil. It falls monotonically from $",
     lambda d, s: (threed_ok(d) and threed_table(d)[0][:2] == (0.0, 0.1)
                   and all(a[2] > b[2] for a, b in zip(threed_table(d), threed_table(d)[1:])))),
    ("3D spectrum: the last bin is the wide [3, 100] GeV catch bin (f_redraw3d.log modedecomp, P3)",
     "records_r13_sec5.tex", "in the wide $[3,100]~\\mathrm{GeV}$ bin.",
     lambda d, s: (threed_ok(d) and threed_table(d)[-1][:2] == (3.0, 100.0)
                   and re.search(r"^\s*6\s+\[3\.00,100\.00\).*<-- catch bin$", d["log"], re.M) is not None)),
)


def threed_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = threed()
    out = []
    for lab, f, sent, fact in THREED_CLAIMS:
        n = text(f, sources).count(sent)
        out.append((lab, n == 1 and fact(d, sources), f"sentence found {n} time(s) | record {fact(d, sources)}"))
    return out


# The primer's corner paragraph (primer_body.tex, "Where the best estimates differ from the tuned simulation"; the
# director's tidy-up list, 2026-12-01). Corner = E_avail >= 0.8 GeV and W >= 1.8 GeV. The data/generator ratios are
# VL156 and VL157 (state/s5p/stage7/generator-context/eavailW_band_s5p_repaired-log.txt: the data's corner and total,
# printed to 5 significant figures). The E_nu >= 20 GeV shares and the GiBUU-supplied contrast are VL161
# (state/note-capgap-20261003/cap_share.json 1e4f3f66..., with its README), whose generator corners and totals the log
# reproduces. The six ratio literals are also values.tex's generator-context macros (checked by fig_numbers.py against
# the released figure arrays), so a macro that moves without the primer fails here.
CAPGAP_DIR = "note-capgap-20261003"
CAPGAP_SHA = "1e4f3f6626ebc171a14165790c3e6c763534b9189f4ccbc2d35a06888301933e"
GENCTX_LOG = "s5p/stage7/generator-context/eavailW_band_s5p_repaired-log.txt"
CAPGAP_GENS = {"GENIE-CV": "genie_cv", "GENIE+MEC": "genie_mec", "NuWro": "nuwro"}
CAPGAP_OVERRIDE = None  # the self-test plants altered records here


def capgap() -> dict:
    if CAPGAP_OVERRIDE is not None:
        return CAPGAP_OVERRIDE
    raw = (STATE / CAPGAP_DIR / "cap_share.json").read_bytes()
    return {"sha_ok": hashlib.sha256(raw).hexdigest() == CAPGAP_SHA, "cap": json.loads(raw),
            "readme": (STATE / CAPGAP_DIR / "README.md").read_text(), "log": (STATE / GENCTX_LOG).read_text()}


def capgap_band(d: dict) -> dict[str, tuple[float, float, float, float]]:
    """The log's [band] lines: name -> (generator total, data total, generator corner, data corner)."""
    return {n: tuple(float(v) for v in (t, dt, c, dc)) for n, t, dt, c, dc in re.findall(
        r"^\[band\] ([A-Za-z+-]+): total=([0-9.e+-]+) \(data ([0-9.e+-]+), ratio [0-9.]+\); hiE-hiW corner=([0-9.e+-]+) "
        r"\(data ([0-9.e+-]+), data/gen=[0-9.]+\)$", d["log"], re.M)}


def capgap_ok(d: dict) -> bool:
    """The pinned record, the corner's definition, and the log's generator values equal to cap_share.json's."""
    b = capgap_band(d)
    gens = d["cap"]["generators"]
    pairs = [(b[n], gens[k]["total_full"], gens[k]["corner_full"]) for n, k in CAPGAP_GENS.items() if n in b]
    pairs += [(b["GiBUU"], d["cap"]["gibuu_fluxfix"]["total"], d["cap"]["gibuu_fluxfix"]["corner"])] if "GiBUU" in b else []
    return (d["sha_ok"] and len(b) == 4 and len(pairs) == 4
            and "Corner = E_avail ≥ 0.8 GeV and W ≥ 1.8 GeV" in d["readme"]
            and d["cap"]["eavail_edges"][4] == 0.8 and d["cap"]["W_edges"][3] == 1.8 and d["cap"]["Ecut_GeV"] == 20.0
            and len({v[1] for v in b.values()}) == 1 and len({v[3] for v in b.values()}) == 1
            and all(f"{t:.4e}" == f"{bt[0]:.4e}" and f"{c:.4e}" == f"{bt[2]:.4e}" for bt, t, c in pairs))


def capgap_ratios(d: dict) -> dict[str, tuple[float, float]]:
    """Data/generator in the corner and in total, data from the log, generators from cap_share.json."""
    b = capgap_band(d)
    dt, dc = b["GiBUU"][1], b["GiBUU"][3]
    gens = d["cap"]["generators"]
    out = {k: (dc / gens[k]["corner_full"], dt / gens[k]["total_full"]) for k in CAPGAP_GENS.values()}
    out["gibuu"] = (dc / d["cap"]["gibuu_fluxfix"]["corner"], dt / d["cap"]["gibuu_fluxfix"]["total"])
    return out


def capgap_three() -> tuple[float, float, float, float]:
    d = capgap()
    if not capgap_ok(d):
        return (-1.0, -1.0, -1.0, -1.0)
    r = capgap_ratios(d)
    c = [100 * (r[k][0] - 1) for k in CAPGAP_GENS.values()]
    t = [100 * (r[k][1] - 1) for k in CAPGAP_GENS.values()]
    return (min(c), max(c), min(t), max(t))


def capgap_gibuu() -> tuple[float, float]:
    d = capgap()
    if not capgap_ok(d):
        return (-1.0, -1.0)
    r = capgap_ratios(d)["gibuu"]
    return (100 * (r[0] - 1), 100 * (r[1] - 1))


CAPGAP_ABOUT15 = (14.0, 15.5)  # "about 15%" of the corner, by range (the director's ruling, 2026-12-01)


def capgap_shares_ok(d: dict) -> bool:
    """The E_nu >= 20 GeV shares of the three generators (14.30, 14.46, 14.82% of the corner; 6.96, 6.79, 7.43% of the
    total). "About 15%" of the corner binds by range: every corner share in [14.0, 15.5]. The mean's rounding (14.52)
    is not the bind. "7%" of everything binds each share at the printed precision."""
    if not capgap_ok(d):
        return False
    g = [d["cap"]["generators"][k] for k in CAPGAP_GENS.values()]
    lo, hi = CAPGAP_ABOUT15
    return (all(lo <= 100 * x["share_ge20_corner"] <= hi for x in g)
            and all(abs(100 * x["share_ge20_total"] - 7) <= half_ulp("7") for x in g))


def capgap_supplied(d: dict) -> bool:
    """GiBUU with each other generator's E_nu >= 20 GeV shares: its corner/total contrast lies in the others' range at the
    README's two decimals ("a contrast of 1.06–1.07, inside the others' 1.01–1.07"), and the README reads it so.
    Accepted at 2 dp (the director's ruling, 2026-12-01). At full precision the supplied contrasts are 1.0681 (GENIE
    CV's shares), 1.0641 (GENIE+MEC's) and 1.0669 (NuWro's), against the others' 1.0062-1.0665. The GENIE CV case is
    0.0016 above GENIE+MEC's 1.0665, so it is "inside" only at the README's two decimals."""
    if not capgap_ok(d):
        return False
    r = capgap_ratios(d)
    gib = d["cap"]["gibuu_fluxfix"]
    b = capgap_band(d)
    dt, dc = b["GiBUU"][1], b["GiBUU"][3]
    sup = [(dc * (1 - g["share_ge20_corner"]) / gib["corner"]) / (dt * (1 - g["share_ge20_total"]) / gib["total"])
           for g in (d["cap"]["generators"][k] for k in CAPGAP_GENS.values())]
    others = [r[k][0] / r[k][1] for k in CAPGAP_GENS.values()]
    two = [round(x, 2) for x in sup]
    return (min(two) >= round(min(others), 2) and max(two) <= round(max(others), 2)
            and (f"{min(two):.2f}–{max(two):.2f}", f"{round(min(others), 2):.2f}–{round(max(others), 2):.2f}")
            == ("1.06–1.07", "1.01–1.07")
            and "a contrast of 1.06–1.07, inside the others' 1.01–1.07" in d["readme"]
            and "**Reading:** GiBUU's extra corner shortfall is its E_ν cap, not a corner-specific generator difference."
            in d["readme"])


def _macro(s: dict[str, str], name: str) -> float:
    m = re.findall(r"\\newcommand\{\\" + name + r"\}\{([0-9.]+)\}", s["values.tex"])
    return float(m[0]) if len(m) == 1 else float("nan")


PRIMER_THREE = (r"the data are \\SIrange\{([0-9]+)\}\{([0-9]+)\}\{\\percent\} above them in the corner and "
                r"\\SIrange\{([0-9]+)\}\{([0-9]+)\}\{\\percent\} above them overall")
PRIMER_GIBUU = (r"the data are \\SI\{([0-9]+)\}\{\\percent\} above it in the corner, \\SI\{([0-9]+)\}\{\\percent\} "
                r"overall")


def capgap_macros(s: dict[str, str]) -> bool:
    """The primer's six ratio literals equal values.tex's generator-context macros, as percent above 1."""
    a = re.findall(PRIMER_THREE, text("primer_body.tex", s))
    g = re.findall(PRIMER_GIBUU, text("primer_body.tex", s))
    if len(a) != 1 or len(g) != 1:
        return False
    want = [_macro(s, n) for n in ("genRatioCornerLo", "genRatioCornerHi", "genRatioTotGNLo", "genRatioTotGNHi",
                                   "gibuuCorner", "gibuuTotal")]
    return all(int(p) == round(100 * (w - 1)) for p, w in zip(a[0] + g[0], want))


PRIMER_CORNER_CLAIMS = (
    ("primer corner: E_nu >= 20 GeV share, 'about 15%' of the corner (every share in [14.0, 15.5]) and '7%' of "
     "everything (each share) (VL161, cap_share.json)", "primer_body.tex",
     "which in the other simulations make up about \\SI{15}{\\percent} of the corner and \\SI{7}{\\percent} of everything.",
     lambda d, s: capgap_shares_ok(d)),
    ("primer corner: with GiBUU supplied the others' E_nu >= 20 GeV shares, its corner contrast is theirs (VL161, "
     "cap_share.json and README)", "primer_body.tex",
     "With them supplied, GiBUU too falls short in the corner by about as much as overall.",
     lambda d, s: capgap_supplied(d)),
    ("primer corner: the six ratio literals equal values.tex's genRatioCorner*, genRatioTotGN*, gibuuCorner, gibuuTotal",
     "primer_body.tex", "so for them the corner is not a special place. GiBUU falls much further behind there",
     lambda d, s: capgap_macros(s)),
)


# Audit fix batch 1 (DECISION-20261202-note-stays-open-during-bens-read.md; the director's rulings, 2026-12-02; the
# read is state/note-audit-20261202/reads-batch1/). Each new sentence binds the record it rests on.
AUDIT1_OVERRIDE = None  # the self-test plants altered records here
AUDIT1_FILES = {"nuwro": "docs/orchestration/DECISION-20261020-joseph-nuwro-ch-claim.md",
                "h2code": "nd-unfolding/pv-ladder/h2_definition.py",
                "h2decl": "docs/orchestration/state/measurement-scoping/pv-ladder/H2-DEFINITION-DECLARATION.md",
                "genie": "3d-unfolding/genie/setup_genie.sh",
                "mp3b": "docs/orchestration/state/measurement-paper/phase1/mp3b/REPORT.md"}


def audit1() -> dict:
    if AUDIT1_OVERRIDE is not None:
        return AUDIT1_OVERRIDE
    return {k: (STATE.parents[2] / v).read_text() for k, v in AUDIT1_FILES.items()}


def _a1_rpd(d: dict) -> bool:
    """R2 CLUSTERED with N0's SIZE_BIAS_g false, and the declaration's licensed sentence (FD-RPD-DECLARATION.md:633;
    fd_rpd.json:336, :170)."""
    r = rpd_record()
    return (r is not None and r["rec"]["R2"]["outcome"] == "CLUSTERED" and r["rec"]["N0"]["SIZE_BIAS_g"] is False
            and "| **CLUSTERED** | the clause stays. One may be added: \"The offsets of the twelve playlists differ between "
            "the three period groups by more than their playlist-to-playlist scatter would give.\"" in r["decl"])


def _a1_nuwro(d: dict) -> bool:
    """Only NuWro's total-rate decision rests on the hydrocarbon correction (DECISION-20261020:7-10)."""
    return ("- **NuWro total:** stays rejected only through the Holm re-sort. At its frozen position it would be "
            "undetermined," in d["nuwro"] and "- **NuWro shape, and both GiBUU tests:** stay rejected." in d["nuwro"]
            and d["mp3b"].count("| **CH, frozen W** | 6759.8 (−3.83; 2.50) | 9333.1 (−0.37; 2.50) | 0.0257 (44) / 0.0040 (6) |") == 1
            and "B = 1751" in d["mp3b"] and round(1751 / 44) == 40)  # 44 of the 1,751 lie as far: 1 in 40


def _a1_stability(d: dict, s: dict[str, str]) -> bool:
    """Stability = same / tr: reconstruction weight of rows passing both selections, by truth cell, reconstructed in the
    same cell (h2_definition.py:72, :83, :86); the four cells' range is the declaration's 0.16-0.25 (:168)."""
    c = d["h2code"]
    return ('"stability": same / tr if tr > 0 else 0.0' in c and "both = pr & pt & (ct >= 0) & (cr >= 0)" in c
            and "M = np.bincount(ct[both] * n + cr[both], weights=wr[both], minlength=n * n)" in c
            and "s1.sums(cmap, n, ft, wr, pt & pr)" in c
            and "- **Low stability remains** in R02, R06, R10 and R15 (0.16–0.25)." in d["h2decl"]
            and (_fv(s, "h2-lowstab-min"), _fv(s, "h2-lowstab-max")) == ("0.16", "0.25"))


def _a1_genie(d: dict) -> bool:
    g = d["genie"]
    return ("export GENIE_VER=v2_12_10c                            # closest CVMFS ver to MINERvA 2.12.6" in g
            and "export GENIE_XSEC_VER=v2_12_10\n" in g and "export GENIE_TUNE=DefaultPlusValenciaMEC" in g)


AUDIT1_CLAIMS = (
    # Table tab:validity moved verbatim from sec6 to the end of Sec. 2 (readability R6 F-5, 2026-12-04), so these
    # two rows and their self-test plants read sec2_method.tex, and since the restructure (PR #2) its new file.
    # Gap 3 (2026-12-07, Ben's "avoid large tables"): the table became the prose paragraphs at sec:result-uses; the
    # rows bind the same facts in the prose.
    # Retired 2026-12-23 (version 2): item 1, sec:result-uses' sentences on the released 3D and 4D unfoldings. They are gone.
    ("audit 1 item 2: the twelve playlists' offsets differ between the period groups (R2 CLUSTERED)", "records_r11_trim.tex",
     "free to differ from zero. On the sixteen cells, the offsets of the twelve playlists also differ between the three "
     "period groups by more than their playlist-to-playlist scatter would give.", lambda d, s: _a1_rpd(d)),
    ("audit 1 item 4: sec:joint5d, after the hydrocarbon correction only NuWro with its normalization is uncertain, 1 time in 40 (DECISION-20261020:7-10; mp3b/REPORT.md)",
     "sec5_xsec.tex", "After a later correction to our hydrocarbon target, nine rejections hold, but that of NuWro with its normalization is no longer certain: if NuWro were true, data this far from it would turn up about 1 time in 40.", lambda d, s: _a1_nuwro(d)),
    ("audit 1 item 6: the four low-stability cells' stability population (h2_definition.py:72, :83, :86; H2 decl. :168)",
     "records_r11_trim.tex",
     "In these four cells, \\fvval{h2-lowstab-min}--\\fvval{h2-lowstab-max} of the reconstruction-weighted signal that "
     "originates in the cell and passes both the truth and reconstruction selections is reconstructed in the same cell, "
     "against \\fvval{h2-stab-rest-min}--\\fvval{h2-stab-rest-max} in the other twelve.", _a1_stability),
    ("audit 1 item 7b: Table 3's caption, the same stability population", "records_r11_trim.tex",
     "have a low fraction of their reconstruction-weighted signal reconstructed in the same cell.", _a1_stability),
    ("audit 1 item 5: the GENIE 2.12.10c build with 2.12.10 cross-section tables (setup_genie.sh:25, :27)",
     "records_r13_sec5.tex",
     "use the GENIE 2.12.10c build, the packaged release closest to the 2.12.6 of the analysis simulation, with the "
     "2.12.10 cross-section tables of the Valencia meson-exchange-current (MEC) configuration (DefaultPlusValenciaMEC)",
     lambda d, s: _a1_genie(d)),
    ("audit 1 item 13: E_avail is the visible recoil energy of protons, pions and photons (sec2_datasets.tex's definition)",
     "records_r13_sec5.tex", "estimates the visible recoil energy carried by protons, pions, and photons (Sec.",
     # trim round 2026-12-08: Sec. 2's definition read "...carried by protons, pions, and photons."
     # Ben's review round 2026-12-18 (Codex bcdd194, Joseph-approved 12-15): Sec. 2 now defines it term by term.
      # 139.57 since DECISION-20261222-joseph-sec2-pion-mass.md; was 135.
     lambda d, s: "At truth level, we define $E_{\\mathrm{avail}}$ as the sum of proton kinetic energy, charged-pion "
     "energy minus the charged-pion mass of \\SI{139.57}{MeV}~\\cite{ParticleDataGroup:2026mpi}, and the full energy of neutral pions and photons:" in text("sec2_datasets.tex", s)),
)


# The two sentences batch 1 deleted as unsupported must stay out of the built text.
AUDIT1_ABSENT = (
    ("audit 1 item 6: the deleted 'particularly sensitive to the simulated response' sentence stays out (no record)",
     "sec2_datasets.tex", "particularly sensitive to the simulated response"),
    ("audit 1 item 2: the deleted bootstrap-replica comparison stays out (R2 compares playlist-to-playlist scatter)",
     "sec3_strategy.tex", "by more than the variation among bootstrap replicas"),
)


# ABSENT scope (director, 2026-12-02): a withdrawn phrase must not come back ANYWHERE in what the posted documents
# build from, not only in the file it was withdrawn from. The scope is the \\input closure of each driver below,
# resolved by check_frozen_numbers.input_closure (the same list the build follows). The file an ABSENT row names is
# the phrase's home: the self-test re-inserts the phrase there, in its old home if it moved, and in one unrelated file.
ABSENT_DRIVERS = ("main_note", "main_primer")
# phrase -> ((file, reason), ...): a file where that phrase may legitimately appear, and why (a quotation in a records
# file, say). Every exemption is printed on each run, so no exception is silent, and an exemption whose phrase is no
# longer in its file is reported STALE on each run, so it is removed then.
ABSENT_EXEMPT: dict[str, tuple[tuple[str, str], ...]] = {
    # (empty since R8: B3-8's Sec. 1 form stood after Ben's marker, which DECISION-20261205 opened, and R8 rewrote it)
}
# ABSENT row label -> the file the phrase lived in before a structure move (the self-test re-inserts it there too).
ABSENT_MOVED_FROM: dict[str, str] = {
    # batch 3 (B3-12): the regions block moved from Sec. 4.2 to the start of Sec. 5
    "audit 1 item 6: the deleted 'particularly sensitive to the simulated response' sentence stays out (no record)":
        "sec5_xsec.tex",
}
ABSENT_UNRELATED = "primer_body.tex"  # the self-test's unrelated file: a different document, so the scope spans both
# The note's former Apps. A and C, moved by git mv into the records companion (PR #3, FAST-RESTRUCTURE-PLAN
# 2026-12-07). They stay in the ABSENT scope by name, so every ABSENT row and every label lookup covers exactly the
# text it covered before the cut (the closure of main_note and main_primer then included them). The rest of the
# records closure is NOT added: its history files print withdrawn forms on purpose. A missing file fails closed.
ABSENT_CUT_FILES = ("records_noteapp_statmethods.tex", "records_noteapp_supplementary.tex")


# The walk reads and comment-strips every scope file, and evaluate() asks for the scope on each ABSENT row and label
# lookup, so a self-test of a few hundred evaluations re-walked it tens of thousands of times (#1656's hosted check
# timed out). The walk is kept per (HERE, drivers) and reused only while every file it read has the same
# (st_mtime_ns, st_size) and every input it found missing is still missing; otherwise it walks again.
_SCOPE_CACHE: dict[tuple[str, tuple[str, ...]], tuple[list[Path], list[Path], tuple, list[str]]] = {}


def _stat(p: Path) -> tuple[int, int] | None:
    try:
        st = p.stat()
    except FileNotFoundError:
        return None
    return (st.st_mtime_ns, st.st_size)


def _scope_stamp(read: list[Path], missing: list[Path]) -> tuple:
    return (tuple((str(p), _stat(p)) for p in read), tuple((str(p), p.exists()) for p in missing))


def absent_scope() -> list[str]:
    import check_frozen_numbers  # the build's own input-closure walk
    key = (str(HERE), tuple(ABSENT_DRIVERS))
    hit = _SCOPE_CACHE.get(key)
    if hit is not None and _scope_stamp(hit[0], hit[1]) == hit[2]:
        return list(hit[3])
    names: list[str] = []
    read: list[Path] = []
    missing: list[Path] = []
    for driver in ABSENT_DRIVERS:
        for path in check_frozen_numbers.input_closure(HERE, driver, missing):
            read.append(path)
            if path.name not in names:
                names.append(path.name)
    for name in ABSENT_CUT_FILES:  # see ABSENT_CUT_FILES: the cut files keep their pre-cut coverage
        path = HERE / name
        (read if path.exists() else missing).append(path)
        if name not in names:
            names.append(name)
    _SCOPE_CACHE[key] = (read, missing, _scope_stamp(read, missing), names)
    return list(names)


def absent_row(lab: str, home: str, phrase: str, sources: dict[str, str]) -> tuple[str, bool, str]:
    """One ABSENT row: the phrase is in no scope file (comments stripped), except an exempted one. Fails closed if the
    scope is empty, if the home file is not in the scope (a stale file name after a move), or a scope file is unloaded."""
    scope = absent_scope()
    if not scope:
        return (lab, False, "the ABSENT scope is empty: no driver's input closure was found")
    if home not in scope:
        return (lab, False, f"its home file {home} is not in the scope of {ABSENT_DRIVERS}")
    missing = [f for f in scope if f not in sources]
    if missing:
        return (lab, False, f"scope files not loaded: {missing}")
    exempt = {f: why for f, why in ABSENT_EXEMPT.get(phrase, ())}
    hits = {f: n for f in scope if f not in exempt and (n := text(f, sources).count(phrase))}
    note = f"; exempt: {exempt}" if exempt else ""
    stale = [f for f in exempt if f in sources and not text(f, sources).count(phrase)]
    if stale:
        note += f"; STALE exemption: the phrase is no longer in {stale}, so remove its ABSENT_EXEMPT entry"
    return (lab, not hits, (f"phrase found in {hits}" if hits else f"phrase in none of {len(scope)} scope files") + note)


def audit1_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = audit1()
    out = []
    for lab, f, sent, fact in AUDIT1_CLAIMS:
        n = text(f, sources).count(sent)
        out.append((lab, n == 1 and fact(d, sources), f"sentence found {n} time(s) | record {fact(d, sources)}"))
    out += [absent_row(lab, f, phrase, sources) for lab, f, phrase in AUDIT1_ABSENT]
    return out


# Audit fix batch 2, the "draw" convention (the director's rulings, 2026-12-02; reads in
# state/note-audit-20261202/reads-batch2/). "Draw" is sampled per pseudo-experiment; "apply ... as surrogates" is a
# change to the unfolded output. Each new sentence binds the declaration rows it rests on. Records are compared with
# whitespace collapsed, so a re-wrap does not matter and a changed word does.
AUDIT2_OVERRIDE = None  # the self-test plants altered records here
AUDIT2_FILES = {"cov2d": "docs/orchestration/state/measurement-paper/5d-community-20261024/COV2D-DECLARATION.md",
                "ll5d": "docs/orchestration/state/measurement-paper/5d-community-20261024/LL5D-DECLARATION.md",
                "b5d": "docs/orchestration/state/ben-b-20261124/blocks5d-20261124/B5D-DECLARATION.md",
                "b5da1": "docs/orchestration/state/ben-b-20261124/blocks5d-20261124/B5D-AMENDMENT-A1.md",
                "b5dpy": "nd-unfolding/b5d/b5d_build.py",
                "cov2dpy": "2d-unfolding/cov2d/cov2d.py"}


def audit2() -> dict:
    if AUDIT2_OVERRIDE is not None:
        return AUDIT2_OVERRIDE
    return {k: _wsj((STATE.parents[2] / v).read_text()) for k, v in AUDIT2_FILES.items()}


def _a2_has(d: dict, key: str, *phrases: str) -> bool:
    return all(d[key].count(p) == 1 for p in phrases)


def _a2_cov2d_draws(d: dict) -> bool:
    """COV2D:132-134, 137: Flux, 2p2h and the 36 interaction, GEANT and MINOS-efficiency weight bands, and Poisson data."""
    return _a2_has(d, "cov2d", "| **Flux** | one of the 100 universes with probability w_u / Σw",
                   "| **2p2h** | one of its 3 universes",
                   "| **the 36 other bands** (interaction, GEANT and MINOS efficiency weight bands) | one endpoint, ½ each",
                   "| **statistical** | Poisson pseudo-data at data size")


def _a2_cov2d_surrogates(d: dict) -> bool:
    """COV2D:135-136, 170-171: the laterals and the normalization act on x-hat, and the error is taken after them; the
    five lateral bands are the muon-variable shifts (cov2d.py:42)."""
    return (_a2_has(d, "cov2d", "| **lateral** (5 bands) | the declared surrogate: x̂ += Σ_b s_b Δ_b(T)/2",
                    "| **normalization** | x̂ × (1 + 0.014 z), z ~ N(0, 1)",
                    "**The error** is e = x̂ − x_true on E_R's 205 reported cells (`hXSec2D > 0`, `re2c_rollup.py:169`), "
                    "after the lateral and normalization surrogates.")
            and _a2_has(d, "cov2dpy", 'LATERAL_BANDS = ("BeamAngleX", "BeamAngleY", "MuonResolution", '
                        '"Muon_Energy_MINERvA", "Muon_Energy_MINOS")'))


def _a2_ll5d_draws(d: dict) -> bool:
    """LL5D:156-158, 161: flux, interaction and detector universes, and Poisson data."""
    return _a2_has(d, "ll5d", "| **flux** | one of the 100 universes", "| **interaction** | each of the 33 bands at one of its universes",
                   "| **detector** | each of the 4 bands at either universe", "| **statistical** | Poisson pseudo-data at data size")


def _a2_ll5d_surrogates(d: dict) -> bool:
    """LL5D:159-160, 248: the laterals and the normalization act on x-hat, and the error is taken after them."""
    return _a2_has(d, "ll5d", "| **lateral** | the surrogate: x̂ += Σ_b s_b Δ_b(T)/2",
                   "| **normalization** | x̂ × (1 + 0.014 z), z ~ N(0, 1)",
                   "**The error** is e = U x̂ − U T_D on the 16 reporting cells, after the lateral and normalization surrogates.")


def _a2_ll5d_carried(d: dict) -> bool:
    """LL5D:277-279: the data result's (S1's) lateral blocks, carried in relative form and not tested."""
    return _a2_has(d, "ll5d", "at T, S1's lateral blocks are transferred in relative form,",
                   "the lateral block is carried at each truth, not tested.")


def _a2_not_drawn(d: dict) -> bool:
    """COV2D:173 and LL5D:272: neither draws the run-period term."""
    return (_a2_has(d, "cov2d", "**Not drawn:** C_PL_R, which comes from the data's run-period groups")
            and _a2_has(d, "ll5d", "**C_PL,5D:** it is built from the data's run-period groups."))


def _a2_resp_geant(d: dict) -> bool:
    """LL5D:271: C_resp not drawn; LL5D:116, 169-170: GEANT_Neutron and GEANT_Proton out of the primary (minus2) reading."""
    return _a2_has(d, "ll5d", "**C_resp:** the nominal-response scope.", "| **GEANT_Neutron, GEANT_Proton** |",
                   "**excluded from the primary reading** on both sides; drawn in the `all` reading",
                   "GEANT_Neutron's and GEANT_Proton's universes are dropped from the composition")


def _a2_b5d_reference(d: dict) -> bool:
    """B5D:113-117 and b5d_build.py:280-288: D = the reading's band covariances + the stat replicas, no laterals or
    normalization."""
    return (_a2_has(d, "b5d", "D = Σ_{band ∈ reading} C_band + C_stat:",
                    "The laterals, the normalization and C_model are **not** in D, because the toys do not draw them.")
            and _a2_has(d, "b5dpy", "return D + np.cov(R, rowvar=False, ddof=1)"))


def _a2_b5d_raw(d: dict) -> bool:
    """B5D:119 and b5d_build.py:291-299: the factors use the raw toy errors, with no surrogate."""
    return (_a2_has(d, "b5d", "**The errors:** e_s = U·xsec_flat_s − U·xtrue_flat_s per toy s. These are raw, with no surrogate.")
            and _a2_has(d, "b5dpy", 'E.append(cells(ll5d_dir, U, n) - cells(ll5d_dir, U, n, "xtrue_flat"))'))


def _a2_b5d_enlarges(d: dict) -> bool:
    """B5D:141, 144 and A1:41-42: V_F scales all of C_e, which holds the laterals and the normalization."""
    return (_a2_has(d, "b5d", "F_A^5D = the reported C_e (§2), the stat and universe part plus the laterals and normalization at the data.",
                    "V_F^5D = L F_A^5D Lᵀ.")
            and _a2_has(d, "b5da1", "**An active L acts on all of C_e in band R's modes.** That includes parts the toys do not "
                        "test: - the laterals and the normalization;"))


def _a2_b5d_primary(d: dict) -> bool:
    """B5D:106, 133 and b5d_build.py:33, 426-427: the factors are set from the primary (minus2) toys only."""
    return (_a2_has(d, "b5d", "**Primary:** LL5D's `minus2` toys at G18 and at AR23, N = 300 each.",
                    "**f̂_R = (1/2)(F̃_R(G18, minus2) + F̃_R(AR23, minus2))**")
            and _a2_has(d, "b5dpy", 'PRIMARY, SECONDARY = "minus2", "all"',
                        "prim = {k: v for k, v in ens.items() if k[1] == PRIMARY}", "f = fhat(prim, bands)"))


def _a2_b5d_enlarges_np(d: dict) -> bool:
    """A1:43-45: the scaling also rescales GEANT_Neutron and GEANT_Proton, which the primary toys omit."""
    return _a2_has(d, "b5da1", "- GEANT_Neutron and GEANT_Proton, absent from the primary `minus2` toys. "
                   "An inflation of V_F therefore rescales these too.")


def _a2_b5d_eigen(d: dict) -> bool:
    """B5D:142 and b5d_build.py:224-233: L scales C_e's own eigenmodes, so it rescales each source's share, not its size."""
    return (_a2_has(d, "b5d", "with P_R the projector onto band R's ranks of **C_e's** own eigenbasis")
            and _a2_has(d, "b5dpy", "w, V = eig_sorted(C_e)",
                        'P = V[:, idx] @ V[:, idx].T L = L + (np.sqrt(trig[r]["phi"]) - 1.0) * P',
                        "return L @ C_e @ L.T, L"))


AUDIT2_CLAIMS = (
    ("audit 2 S3a: the muon ensemble draws data statistics and the flux, interaction, GEANT and MINOS weight variations "
     "(COV2D:132-134, 137)", "records_r12_sec4.tex",
     "pseudo-experiments at each tune draw the data statistics and the flux, interaction-model, GEANT hadron-interaction, "
     "and MINOS-efficiency event-weight variations.", lambda d: _a2_cov2d_draws(d)),
    ("audit 2 S3b: it applies the muon-variable shifts and the normalization as surrogates on the unfolded result "
     "(COV2D:135-136, 170-171; cov2d.py:42)", "records_r12_sec4.tex",
     "They apply the shifts of the reconstructed muon variables and the normalization as surrogates on the unfolded result.",
     lambda d: _a2_cov2d_surrogates(d)),
    ("audit 2 A1: both ensembles draw data statistics and the flux, interaction and detector weight variations "
     "(COV2D:132-137; LL5D:156-161)", "records_noteapp_statmethods.tex",
     "Both ensembles draw the data statistics and the flux, interaction-model, and detector event-weight variations.",
     lambda d: _a2_cov2d_draws(d) and _a2_ll5d_draws(d)),
    ("audit 2 A2: both apply the normalization and shifts as surrogates on their unfolded outputs (COV2D:135-136, "
     "170-171; LL5D:159-160, 248)", "records_noteapp_statmethods.tex",
     "Both apply the normalization and shifts of reconstructed variables as surrogates on their unfolded outputs.",
     lambda d: _a2_cov2d_surrogates(d) and _a2_ll5d_surrogates(d)),
    ("audit 2 A3: for the muon cross section the shifts are the muon variables (cov2d.py:42)", "records_noteapp_statmethods.tex",
     "For the muon cross section these are the reconstructed muon variables.", lambda d: _a2_cov2d_surrogates(d)),
    ("audit 2 A4: for the sixteen cells the surrogate carries the data result's shifts, relative, untested "
     "(LL5D:277-279)", "records_noteapp_statmethods.tex",
     "For the sixteen cells they are the reconstructed observables, and the surrogate carries the data result's shifts "
     "in relative form without testing them.", lambda d: _a2_ll5d_surrogates(d) and _a2_ll5d_carried(d)),
    ("audit 2 A5: neither ensemble draws the run-period variations (COV2D:173; LL5D:272)", "records_r12_sec4.tex",
     "Neither ensemble draws the run-period variations.", lambda d: _a2_not_drawn(d)),
    ("audit 2 A6: the sixteen-cell ensemble omits C_resp, and its primary reading the GEANT neutron and proton bands "
     "(LL5D:116, 169-171, 271)", "records_r12_sec4.tex",
     "The sixteen-cell ensemble also omits the energy-response variations, and its primary reading omits the neutron "
     "and proton transport bands.", lambda d: _a2_resp_geant(d)),
    ("audit 2 A7: a fuller test would need those variations and tested shifts (LL5D:116, 271-272, 279)",
     "records_r12_sec4.tex", "A fuller coverage test would need these variations and tested shifts for the sixteen cells.",
     lambda d: _a2_not_drawn(d) and _a2_resp_geant(d) and _a2_ll5d_carried(d)),
    ("audit 2 A8: the inflation is from the primary toys' raw errors against their own truths, before the surrogates "
     "(B5D:106, 119, 133; b5d_build.py:33, 291-299, 426-427)", "records_r12_sec4.tex",
     "is estimated from the spread of the primary pseudo-experiments' raw errors relative to their own truths at these "
     "same tunes, before those surrogates.", lambda d: _a2_b5d_raw(d) and _a2_b5d_primary(d)),
    ("audit 2 B1: the reference is the drawn event-weight and statistical variations, no surrogate (B5D:113-117; "
     "b5d_build.py:280-288)", "records_r11_trim.tex",
     "The reference is rebuilt at each tune from the event-weight and statistical variations the pseudo-experiments "
     "draw, before any surrogate is applied.", lambda d: _a2_b5d_reference(d)),
    ("audit 2 B2: the factors are set from the raw errors, without the surrogates (B5D:119; b5d_build.py:291-299)",
     "records_r11_trim.tex",
     "The factors are set from the raw pseudo-experiment errors, without the surrogates for shifts to reconstructed "
     "observables and for the normalization.", lambda d: _a2_b5d_raw(d)),
    ("audit 2 B3: the scaling also rescales the covariance from those sources and from the GEANT neutron and proton "
     "bands the primary toys omit (B5D:141-144; A1:41-45; LL5D:89-90; b5d_build.py:224-233)", "records_r11_trim.tex",
     "The scaling also rescales the covariance contributions from those sources and from the neutron and proton "
     "transport bands omitted from the primary pseudo-experiments, so it does not establish coverage.",
     lambda d: _a2_b5d_enlarges(d) and _a2_b5d_enlarges_np(d) and _a2_resp_geant(d) and _a2_b5d_eigen(d)),
)

# The replaced wording, which called the surrogates draws, must stay out of the built text.
AUDIT2_ABSENT = (
    ("audit 2: sec3's old list of the surrogates as draws stays out", "sec4_closure.tex",
     "event-weight variations, the shifts of the reconstructed muon variables, and the normalization."),
    ("audit 2: 'the muon cross-section ensemble also draws the shifts' stays out", "sec4_closure.tex",
     "ensemble also draws the shifts"),
    ("audit 2: 'a complete coverage test would need all of these' stays out", "sec4_closure.tex",
     "a complete coverage test would need all of these"),
    ("audit 2: 'the spread of the draws at these same tunes' stays out", "sec4_closure.tex",
     "spread of the draws at these same tunes"),
    ("audit 2: 'sources the pseudo-experiments do not draw, such as' stays out", "sec3_strategy.tex",
     "sources the pseudo-experiments do not draw, such as"),
    ("audit 2: 'recoil energy-response variations' stays out (C_resp is the whole response term)", "sec4_closure.tex",
     "recoil energy-response variations"),
    ("audit 2: 'the spread of the raw unfolded results' stays out (the factors use errors against each toy's truth)",
     "sec4_closure.tex", "spread of the raw unfolded results"),
    ("audit 2: 'enlarges those sources, so' stays out (the scaling also enlarges the transport bands)",
     "sec3_strategy.tex", "enlarges those sources, so"),
    ("audit 2: 'also enlarges those sources and' stays out (L rescales C_e's modes, not each source)",
     "sec3_strategy.tex", "also enlarges those sources and"),
)


def audit2_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = audit2()
    out = []
    for lab, f, sent, fact in AUDIT2_CLAIMS:
        n = text(f, sources).count(sent)
        out.append((lab, n == 1 and fact(d), f"sentence found {n} time(s) | record {fact(d)}"))
    out += [absent_row(lab, f, phrase, sources) for lab, f, phrase in AUDIT2_ABSENT]
    return out

# BATCH 3 (structure moves, 2026-12-02; rewrite-helper's drafts, two-family meaning read): the new printed sentences.
# A pointer sentence ("as Appendix A.4.1 describes", "Section 3.3 gives ...") is bound by structure: its \label is
# defined once in the scope, in the expected file, and the content it points to follows that label with no sectioning
# command in between. Content clauses are bound to the same record facts as the rows they summarize.
_B3_SECTIONING = re.compile(r"\\(?:sub)*section\*?\{|\\appendix\b|\\part\*?\{")


def _b3_follows(sources: dict[str, str], label: str, file: str, target: str) -> bool:
    """`label` is defined once across the ABSENT scope, in `file`, and `target` occurs once in `file` after it, with no
    \\section, \\subsection, \\subsubsection, \\appendix or \\part between them."""
    tag = "\\label{" + label + "}"
    if sum(text(f, sources).count(tag) for f in absent_scope() if f in sources) != 1:
        return False
    t = text(file, sources)
    i, j = t.find(tag), t.find(target)
    return t.count(tag) == 1 and t.count(target) == 1 and 0 <= i < j and not _B3_SECTIONING.search(t[i:j])


# Sec. 4 rewrite 2026-12-08: a structural row whose sentence left the note checks the same structure in the verbatim
# records copy, where the note's labels are stripped: `head` (the text the label stood on) occurs once, and `target` once
# after it, with no earlier-wording heading (a demoted \\section/\\subsection/\\paragraph) between them.
_R12_TUNES_HEAD = "\\paragraph{Coverage at held-out tunes.}"


def _b3_in_subsection(sources: dict[str, str], label: str, file: str, target: str) -> bool:
    """As _b3_follows, but small \\subsubsection headings, which App. A.4 has since 31 December 2026, may stand between."""
    tag, t = "\\label{" + label + "}", text(file, sources)
    i, j = t.find(tag), t.find(target)
    return t.count(tag) == 1 and t.count(target) == 1 and 0 <= i < j and not re.search(r"\\(?:sub)?section\*?\{|\\appendix\b|\\part\*?\{", t[i:j])


def _r12_follows(sources: dict[str, str], head: str, target: str) -> bool:
    t = text("records_r12_sec4.tex", sources)
    i, j = t.find(head), t.find(target)
    return (t.count(head) == 1 and t.count(target) == 1 and 0 <= i < j
            and "(earlier wording).}" not in t[i + len(head):j] and "\\paragraph{" not in t[i + len(head):j])


_B3_A1 = "Both ensembles draw the data statistics and the flux, interaction-model, and detector event-weight variations."
_B3_A2 = "Both apply the normalization and shifts of reconstructed variables as surrogates on their unfolded outputs."
_B3_PTMC_R = "We also ran the paired test at ten iterations with this reclassification and with one shared refinement of"
_B3_PTMC_B = "With the production convention and the separate-refit protocol of the $T=\\fvval{c2c1-T}$ test, the paired test"
# Sec. 5 rewrite 2026-12-08: the benchmarks paragraph now names the released code's convention and its effect in two
# sentences (S5R-6, S5R-7 bind them to OOFVC's record); the earlier pair is kept verbatim in records_r13_sec5.tex.
_B3_OOFVC_SIG = "We subtract those events as background instead."
# 2026-12-23: the note names what the published efficiency shows (S5R-6) instead of the released code; the records keep the latter.
# 2026-12-23 (version 2): the sentence names the separate 2D unfolding, because the main result is now the five-observable one.
_B3_OOFVC_BKG = "Counting events outside the phase space as signal, as Ref.~\\cite{MINERvA:2021owq} appears to, lowers the first to 0.20."  # Sec. 5.1
# Sec. 4 rewrite 2026-12-08; "that version's" since 2026-12-22, because the tested covariance is the 135 MeV version's.
_B3_CT4 = "We tested the coverage of the sixteen regions with 300 pseudo-experiments at each of the held-out tunes, using the reported version."
_B3_CT = "This test asks whether the reported intervals contain the truth when the simulated truth is a held-out GENIE v3 tune"


def _b3_ptmc_k10(d: dict) -> bool:
    """PTMC decl: R is OOFVC's reclassification; the score holds both ten-iteration arms, R_K10 and B_K10."""
    return (ptmc_row2(d) and "**R** is OOFVC's reclassification" in d["decl"]
            and {"R_K10", "B_K10"} <= set(d["score"]["readings"]))


def _b3_oofvc_definition(d: dict) -> bool:
    """OOFVC decl 1.1 (selected nu_mu CC outside the phase space), 1.3 step 3 (true muon in the grid only), ruling 3."""
    return (oofvc_ok(d)
            and "| selected ν_μ CC event failing the phase space (true vertex outside the fiducial volume, or θ_μ ≥ 20°, "
                "or p∥ outside 1.5–60 GeV/c, or p_T ≥ 4.5 GeV/c) |" in d["decl"]
            and "Only rows whose true muon is in the grid are included (step 3)." in d["decl"]
            and "3. **Moved rows with a true muon outside the grid stay in the background** (the director's ruling 3)."
                in d["decl"])


BATCH3_CLAIMS = (
    ("batch 3 N3: both ensembles draw the statistics and the named weight variations and apply the surrogates on their "
     "outputs, as A.4.1 describes (COV2D:132-137; LL5D:156-161; the A.4.1 label heads A1 and A2)", "records_r12_sec4.tex",
     "Both ensembles draw the data statistics and the flux, interaction-model, and detector event-weight variations, and "
     "apply the normalization and shifts of reconstructed variables as surrogates on their unfolded outputs, as "
     "the records companion~\\cite{NoteRecords2026}, Interval diagnostics for closure tests, describes.",
     lambda s: (_a2_cov2d_draws(audit2()) and _a2_ll5d_draws(audit2()) and _a2_cov2d_surrogates(audit2())
                and _a2_ll5d_surrogates(audit2())
                and _b3_follows(s, "app:closure-interval-diagnostics", "records_noteapp_statmethods.tex", _B3_A1)
                and _b3_follows(s, "app:closure-interval-diagnostics", "records_noteapp_statmethods.tex", _B3_A2))),
    ("batch 3 N1: C.1 gives the ten-iteration paired tests under R and under the production convention (PTMC decl. "
     "sec. 0; score R_K10, B_K10; the C.1 label heads both arms)", "records_r13_sec5.tex",
     "The records companion~\\cite{NoteRecords2026}, Additional two-dimensional comparisons, gives the ten-iteration paired tests under this reclassification and "
     "under the production convention.",
     lambda s: (_b3_ptmc_k10(ptmc())
                and _b3_follows(s, "app:additional-2d-comparisons", "records_noteapp_supplementary.tex", _B3_PTMC_R)
                and _b3_follows(s, "app:additional-2d-comparisons", "records_noteapp_supplementary.tex", _B3_PTMC_B))),
    ("batch 3 C.1 lead-in 1: the note's App. A.4 considers an alternative to the production convention (its label heads the OOFVC "
     "signal and background sentences)", "records_noteapp_supplementary.tex",
     "Appendix~\\ref{app:muon-comparison-details} also considers an alternative to the production convention.",
     lambda s: (_b3_follows(s, "app:muon-comparison-details", "appD_reproducibility.tex", _B3_OOFVC_SIG)
                and text("sec5_xsec.tex", s).count(_B3_OOFVC_BKG) == 1)),
    ("batch 3 C.1 lead-in 2: R counts as signal the selected nu_mu CC events outside the phase space whose true muon is "
     "in the grid (OOFVC decl. 1.1, 1.3 step 3, ruling 3)", "records_noteapp_supplementary.tex",
     "It reclassifies as signal the selected $\\nu_\\mu$ charged-current events outside the truth phase space whose true "
     "muon is in the reported $p_T$--$p_\\parallel$ range.",
     lambda s: _b3_oofvc_definition(oofvc())),
    ("batch 3 A.4.1 lead-in: the 2D test (Sec. 3.3) and the sixteen-cell test (Sec. 5.x.3) each use pseudo-experiments at "
     "held-out tunes (COV2D, LL5D draw tables; each label heads its test)", "records_noteapp_statmethods.tex",
     "The muon cross-section test of Section~\\ref{sec:coverage-tunes} and the sixteen-cell test of "
     "Section~\\ref{sec:closure-interval-diagnostics} each use an ensemble of pseudo-experiments at held-out tunes.",
     lambda s: (_a2_cov2d_draws(audit2()) and _a2_ll5d_draws(audit2())
                and _b3_in_subsection(s, "app:closure-checks", "appD_reproducibility.tex", "\\lrval{cov2d-ntoys}")
                and _b3_follows(s, "sec:closure-interval-diagnostics", "sec4_closure.tex", _B3_CT4))),
    # Sec. 4.1's joint sentence (Joseph 2026-12-08) prints \lrval{cov2d-ntoys}, not the joint counts: the two
    # _b3_follows anchors on sec4_closure.tex read it after the label; _r12_follows still reads the records copy.
    ("batch 3 B3-10: Sec. 3.3 gives the muon cross section's per-bin and joint results (its label heads both)",
     "records_r12_sec4.tex", "Section~\\ref{sec:coverage-tunes} gives the per-bin and joint results for the muon cross section.",
     lambda s: (_r12_follows(s, _R12_TUNES_HEAD, "\\lrval{cov2d-ar23-nflagged}")
                and _r12_follows(s, _R12_TUNES_HEAD, "\\lrval{cov2d-ar23-joint}")
                and _b3_in_subsection(s, "app:closure-checks", "appD_reproducibility.tex", "\\lrval{cov2d-ntoys}"))),
)

# The AI disclosure's replay-appendix pointer row (batch 3 "AI") was retired on 2026-12-09: Joseph had the sentence
# removed ("doesn't really feel like a ai-disclosure fact"), so no pointer is left to bind. Its absent-twin below stays.
# The hard-coded pointer the label replaced (no section number is a hard pin; Joseph, 2026-12-02, item 7).
BATCH3_ABSENT = (
    ("batch 3: the hard-coded 'see Appendix D.1' stays out (a \\ref resolves it)", "main_note.tex", "see Appendix D.1"),
)


def batch3_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    out = []
    for lab, f, sent, fact in BATCH3_CLAIMS:
        n = text(f, sources).count(sent)
        ok = n == 1 and fact(sources)
        out.append((lab, ok, f"sentence found {n} time(s) | record and structure {fact(sources)}"))
    out += [absent_row(lab, f, phrase, sources) for lab, f, phrase in BATCH3_ABSENT]
    return out


# Batch 3 wording, B3-1..B3-8 and B3-7b (C1 #85, #9, #47, #61, #76, #91, #93; C10 #17; the director's B3-7 ruling (a)
# and B3-7b P1-P3; two-family reads in reads-20261202/b31-read/ and b37b-read/). Each changed sentence binds the
# record lines it rests on. Declarations are compared with whitespace collapsed, so a re-wrap does not matter and a
# changed word does. Printed values are recomputed here from the records at the printed precision, independently of
# make_values_fived16.py and make_values_landed.py.
_B3W_FD = "measurement-paper/5d-community-20261024"
_B3W_RG = f"{_B3W_FD}/fd/regrade-crep-20261121"
B3W_FILES = {
    "hidden": "2d-unfolding/uq/closure/closure_hidden_var.py",
    "blocks": "2d-unfolding/cov2d/cov2d_blocks.py",
    "regrade_py": f"docs/orchestration/state/{_B3W_RG}/regrade_crep.py",
    "decl": f"docs/orchestration/state/{_B3W_RG}/REGRADE-DECLARATION.md",
    "gencmp_e": f"docs/orchestration/state/{_B3W_FD}/FD-GENCMP-AMENDMENT-E-DECLARATION.md",
    "fig5py": "docs/orchestration/state/2d-closeout/stageF/methods/note-fig3b-recoonly-20261222/tools/make_fig3b_recoonly.py",
    "mecpy": "3d-unfolding/genie/compare_mec_eavail.py",
}
B3W_JSON = {  # name -> (path under STATE, sha256 prefix or None when the run directory pins it)
    "old_ar23": (f"{_B3W_FD}/fd/receipts-cov2d/readout/AR23/score_AR23.json", "fe5263e9"),  # REGRADE-DECLARATION.md:36
    "old_g18": (f"{_B3W_FD}/fd/receipts-cov2d/readout/G18/score_G18.json", "84976694"),
    "g2r_ar23": (f"{_B3W_FD}/fd/receipts-cov2d/g2r/readout/AR23/score_g2r_AR23.json", None),
    "g2r_g18": (f"{_B3W_FD}/fd/receipts-cov2d/g2r/readout/G18/score_g2r_G18.json", None),
    "rg_ar23": (f"{_B3W_RG}/run2d/regrade_2d.json", None),
    "rg_g18": (f"{_B3W_RG}/run2d-g18/regrade_2d_g18.json", None),  # REGRADE-AMENDMENT-1's rerun
    "rg16": (f"{_B3W_RG}/run16/capture/regrade16.json", None),
    "ll5d_g18": (f"{_B3W_FD}/fd/receipts-ll5d/readout/node/readout-g18.json", "7bd6d390"),
    "ll5d_ar23": (f"{_B3W_FD}/fd/receipts-ll5d/readout/node/readout-ar23.json", "5b3fbbf5"),
}
B3W_OVERRIDE = None  # the self-test plants altered records here


def b3w() -> dict:
    if B3W_OVERRIDE is not None:
        return B3W_OVERRIDE
    root = HERE.parents[1]
    d = {k: _ws((root / p).read_text()) if k in ("decl", "gencmp_e") else (root / p).read_text()
         for k, p in B3W_FILES.items()}
    for k, (p, sha) in B3W_JSON.items():
        raw = (STATE / p).read_bytes()
        d[k] = _json(raw) if sha is None or hashlib.sha256(raw).hexdigest().startswith(sha) else None
    d["log"] = threed()["log"]
    return d


@functools.lru_cache(maxsize=64)
def _b3w_values_t(fv: str, lr: str) -> tuple[tuple[str, str], ...]:
    """The fv@ and lr@ macros of two source texts, in order, cached on the texts' content."""
    return (tuple(re.findall(r"\\@namedef\{fv@([^{}]+)\}\{([^{}]*)\}", fv))
            + tuple(re.findall(r"\\@namedef\{lr@([^{}]+)\}\{([^{}]*)\}", lr)))


def _b3w_values(sources: dict[str, str]) -> dict[str, str]:
    return dict(_b3w_values_t(sources["values_fived16.tex"], sources["values_landed.tex"]))


def _b3w_hidden(d: dict) -> bool:
    """closure_hidden_var.py:141-143: the printed statistic is the median of |residual| over the reported bins."""
    t = d["hidden"]
    return "    abs_rel = np.abs(rel[reported])\n" in t and "    median = float(np.median(abs_rel))\n" in t


def _b3w_tunev1(sources: dict[str, str]) -> bool:
    m = re.findall(r"\\newcommand\{\\tuneVoneTot\}\{([0-9.]+)\}", text("values.tex", sources))
    return len(m) == 1 and m[0] == f"{tunev1_ratio():.2f}"


def _b3w_tunes(d: dict, kind: str) -> bool:
    """Both tunes' grades (the earlier one, or G2R's that the note prints) under-cover, with the joint count below its
    prespecified minimum."""
    return all(d[f"{kind}_{t}"] is not None and d[f"{kind}_{t}"]["grade"]["verdict"] == "UNDER-COVERS"
               and d[f"{kind}_{t}"]["grade"]["joint_count"] < d[f"{kind}_{t}"]["grade"]["k_joint"] for t in ("ar23", "g18"))


def _b3w_tested_cov(d: dict) -> bool:
    """The tested covariance has the prior-shape term (C_model_abs) and no run-period term (cov2d_blocks.py:144); the
    regrade adds C_run(T) as a block 'the original tests left out' (REGRADE-DECLARATION.md MEASURES)."""
    return ("    C_T = C_univ + C_lat + C_norm + C_stat + C08 + C_model_abs\n" in d["blocks"]
            and "graded against their tune's covariance plus the blocks the original tests left out: - 2D: C_T + C_run(T);"
                in d["decl"] and _b3w_tunes(d, "old") and _b3w_tunes(d, "g2r"))


def _b3w_bias(d: dict) -> bool:
    """Every flagged bin of both grades is attributed to bias (attribution R<c>.driven_by)."""
    return all(d[f"{k}_{t}"] is not None and d[f"{k}_{t}"]["grade"]["flagged_cells"]
               and all(d[f"{k}_{t}"]["grade"]["attribution"][f"R{c}"]["driven_by"] == "bias"
                       for c in d[f"{k}_{t}"]["grade"]["flagged_cells"])
               for k in ("old", "g2r") for t in ("ar23", "g18"))


def _b3w_fig5_bars(d: dict) -> bool:
    """Fig. 5 right panel: the reconstructed bars combine data and simulation statistics (a_sig: D, B2, S2), and no
    after-unfolding point is drawn (since 2026-12-22)."""
    f = d["fig5py"]
    return (fig5_record() is not None
            and "    return a, math.sqrt(D / S**2 + B2 / S**2 + a**2 * S2 / S**2)\n" in f
            and "eb_r = axr.errorbar(x, reco, yerr=reco_s, zorder=3, **RECO)" in f
            and f.count("axr.errorbar(") == 1)


def _b3w_rg2d(d: dict) -> dict | None:
    """The 2D regrade at each tune (AR23 from run2d, G18 from the amendment-1 rerun): done, read 'under-describes on
    average', its A0 control reproducing the earlier grading (same pseudo-experiments), and M_full = M' + tau."""
    out = {}
    for t, k in (("ar23", "rg_ar23"), ("g18", "rg_g18")):
        e = d[k]["evaluations"].get(t.upper()) if d[k] else None
        if not e or e.get("status") != "done" or e.get("C_MAP") != "pass":
            return None
        r, a0 = e["R_chi2"], e["A0"]
        if not (r["reading"] == "under-describes on average" and all(a0["a"].values()) and a0["b"]
                and all(a0["c"].values()) and a0["c_reading"] == "equal"
                and abs(r["M_full"] - (r["M_prime"] + r["tau"])) < 1e-9 * r["M_full"]):
            return None
        out[t] = r
    return out


def _b3w_printed_2d(d: dict, sources: dict[str, str]) -> bool:
    """Every 2D value the sentences print equals its record at two decimals, one tau serves both tunes, the printed
    M' + tau equals the printed M_full, and each M_full exceeds 1 by more than three SE of the stored mean."""
    r, v = _b3w_rg2d(d), _b3w_values(sources)
    if r is None or d["old_ar23"] is None or d["old_g18"] is None:
        return False
    want = {}
    for t in ("ar23", "g18"):
        want[f"rg-2d-{t}-mprime"] = f"{r[t]['M_prime']:.2f}"
        want[f"rg-2d-{t}-mprime-se"] = f"{r[t]['SE']:.2f}"
        want[f"rg-2d-{t}-tau"] = f"{r[t]['tau']:.2f}"
        want[f"rg-2d-{t}-full"] = f"{r[t]['M_full']:.2f}"
        want[f"cov2d-{t}-chi2ndf-earlier"] = f"{d[f'old_{t}']['grade']['chi2_mean_over_ndf']:.2f}"
    return (all(v.get(k) == w for k, w in want.items()) and want["rg-2d-ar23-tau"] == want["rg-2d-g18-tau"]
            and all(abs(float(want[f"rg-2d-{t}-mprime"]) + float(want[f"rg-2d-{t}-tau"])
                        - float(want[f"rg-2d-{t}-full"])) < 0.005 + 1e-9 for t in ("ar23", "g18"))
            and min((r[t]["M_full"] - 1) / r[t]["SE"] for t in ("ar23", "g18")) > 3)


_B3W_DECL_MODEL = ("Suppose the natures also varied along the added blocks, with r independent of e, E r = 0 and Cov r = "
                   "C_add(T).")
_B3W_DECL_NOT = "M_full is a conditional expectation, not a draw, and not a coverage fraction."
_B3W_DECL_UNTESTED = "the model for the added blocks is untested;"
_B3W_DECL_NOLAW = "for the run-period blocks there is no generative law at all"
_B3W_DECL_ANALOGUE = ("C′ is the tune-remade covariance (C_T(T), including C_model_abs) plus the carried blocks. It is the "
                      "analogue at the tune of the full reported covariance (Q_R for 2D; C_rep for the sixteen cells).")
_B3W_DECL_NOTDATA = "It is not the published matrix at the data."
_B3W_DECL_CARRY2D = "2D: C_run(T) = diag(x_T / x_R) · C_PL · diag(x_T / x_R);"
_B3W_DECL_CARRY16 = ("16 cells: C_PL,5D(T) = diag(X_T) · P_rel · diag(X_T) and C_resp(T) = diag(X_T / f) · C_resp · "
                     "diag(X_T / f).")
_B3W_DECL_F = "C_PL,5D = diag(f) P_rel diag(f) exactly"
_B3W_DECL_16 = "sixteen cells: C_T + C_resp(T) + C_PL,5D(T);"


def _b3w_model(d: dict) -> bool:
    return all(p in d["decl"] for p in (_B3W_DECL_MODEL, _B3W_DECL_NOT, _B3W_DECL_UNTESTED, _B3W_DECL_NOLAW))


def _b3w_carry2d(d: dict) -> bool:
    """C_run is carried by x_T / x_R on both sides, x_R is the Q file's x (a STOP otherwise), and Q_R's central value is
    E_R, the reported result (FD-GENCMP-AMENDMENT-E-DECLARATION.md:237)."""
    return (_B3W_DECL_CARRY2D in d["decl"] and _B3W_DECL_ANALOGUE in d["decl"] and _B3W_DECL_NOTDATA in d["decl"]
            and 'C_run = carry_frac(C_PL, B["x_T"], B["x_R"])' in d["regrade_py"]
            and 'np.array_equal(x_q, B["x_R"])' in d["regrade_py"]
            and "`Q_R`'s central value is `E_R`. Its key is still named `cells_x_EU`" in d["gencmp_e"])


def _b3w_rg16(d: dict) -> list[dict] | None:
    """The four sixteen-cell readings: done, 'under-describes on average', A0 equal, ndf 16 and n 300, M_full = M' +
    tau, each with LL5D's original grade (the one A0 reproduced)."""
    x = d["rg16"]
    if not x or x.get("schema") != "regrade-crep/16/1" or d["ll5d_g18"] is None or d["ll5d_ar23"] is None:
        return None
    out = []
    for t in ("g18", "ar23"):
        for rd in ("minus2", "all"):
            e = x["evaluations"].get(f"{t}/{rd}")
            if not e or e.get("status") != "done":
                return None
            q = e["R_chi2"]
            if not (q["reading"] == "under-describes on average" and q["ndf"] == 16 and q["n"] == 300
                    and all(e["A0"]["a"].values()) and e["A0"]["b"] and all(e["A0"]["c"].values())
                    and e["A0"]["c_reading"] == "equal"
                    and abs(q["M_full"] - (q["M_prime"] + q["tau"])) < 1e-9 * q["M_full"]):
                return None
            out.append({**q, "orig": d[f"ll5d_{t}"]["evaluations"][f"{t}/{rd}"]["grade"]["chi2_mean_over_ndf"]})
    return out


def _b3w_printed_16(d: dict, sources: dict[str, str]) -> bool:
    """The printed ranges are the records' at two decimals; the M' and M_full endpoints are the same readings; every
    reading's M' is below its original grade ('lowers'); each M_full exceeds 1 by more than three SE of its stored mean."""
    q, v = _b3w_rg16(d), _b3w_values(sources)
    if q is None:
        return False
    rng = lambda k: (f"{min(e[k] for e in q):.2f}", f"{max(e[k] for e in q):.2f}")
    want = {}
    for key, name in (("orig", "orig"), ("M_prime", "mprime"), ("SE", "mprime-se"), ("tau", "tau"), ("M_full", "full")):
        want[f"rg-16-{name}-min"], want[f"rg-16-{name}-max"] = rng(key)
    mp, full = [e["M_prime"] for e in q], [e["M_full"] for e in q]
    return (all(v.get(k) == w for k, w in want.items())
            and mp.index(min(mp)) == full.index(min(full)) and mp.index(max(mp)) == full.index(max(full))
            and all(e["M_prime"] < e["orig"] for e in q) and min((e["M_full"] - 1) / e["SE"] for e in q) > 3)


def _b3w_dip(d: dict) -> bool:
    """f_redraw3d.log's dip line (compare_mec_eavail.py, an unweighted sum over the dip bins) is 52%, 'about half'."""
    m = re.findall(r"^  in the dip \(Eavail<=0\.4\): MEC fills (\d+)% of the data-CV gap$", d["log"], re.M)
    return (len(m) == 1 and 45 <= int(m[0]) <= 55
            and "    dD = (data[:nb-1][dip] - cv[:nb-1][dip]); dM = (mec_tot[:nb-1][dip] - cv[:nb-1][dip])\n" in d["mecpy"]
            and 'print(f"  in the dip (Eavail<=0.4): MEC fills {100*dM.sum()/dD.sum():.0f}% "' in d["mecpy"])


_B3W_F1 = ("An earlier grading of the same pseudo-experiments gives a mean $\\chi^2/\\mathrm{ndf}$ of "
           "\\lrval{cov2d-ar23-chi2ndf-earlier} and \\lrval{cov2d-g18-chi2ndf-earlier}. Rescoring them with the run-period "
           "term added to that grading's covariance gives \\fvval{rg-2d-ar23-mprime} and \\fvval{rg-2d-g18-mprime}. For a "
           "test whose pseudo-experiments also varied along that term, the conditional expectation given these "
           "pseudo-experiments adds $\\tau=\\fvval{rg-2d-ar23-tau}$ at each tune and gives \\fvval{rg-2d-ar23-full} and "
           "\\fvval{rg-2d-g18-full}, still far above 1. It is not a new draw or a coverage fraction, and it rests on an "
           "untested model (the records companion~\\cite{NoteRecords2026}, Rescoring with the run-period term).")
_B3W_F2 = ("\\paragraph{Rescoring with the run-period term.}\\label{app:regrade-run-period} The run-period values in "
           "Sec.~\\ref{sec:coverage-tunes} rescore the same pseudo-experiments at each tune against $C'$, the earlier "
           "grading's covariance rebuilt at that tune plus the run-period term. The run-period term is carried to each "
           "tune by multiplying every row and every column by the ratio of that bin's central value at the tune to its "
           "reported central value. Against $C'$ the pseudo-experiments' mean $\\chi^2/\\mathrm{ndf}$ is "
           "$\\fvval{rg-2d-ar23-mprime}\\pm\\fvval{rg-2d-ar23-mprime-se}$ at the first tune and "
           "$\\fvval{rg-2d-g18-mprime}\\pm\\fvval{rg-2d-g18-mprime-se}$ at the second. For a test whose pseudo-experiments "
           "also varied along the run-period term, the conditional expectation given these pseudo-experiments adds "
           "$\\tau=\\fvval{rg-2d-ar23-tau}$ at each tune, which gives \\fvval{rg-2d-ar23-full} and \\fvval{rg-2d-g18-full}. "
           "Both exceed 1 by more than three standard errors of the stored mean. The model behind $\\tau$ takes those "
           "variations to be independent of the pseudo-experiments' errors, with zero mean and the carried run-period "
           "term as their covariance. This model is untested, and the run-period term has no generative law. The result "
           "is a conditional expectation, not a new draw and not a coverage fraction. $C'$ is the analogue at each tune "
           "of the reported covariance, not the matrix used for the data.")
_B3W_F3 = ("Rescoring the same draws against the analogue of $\\CrepFiveDzero$ at each tune lowers their mean "
           "$\\chi^2/\\mathrm{ndf}$ from \\fvval{rg-16-orig-min}--\\fvval{rg-16-orig-max} to "
           "\\fvval{rg-16-mprime-min}--\\fvval{rg-16-mprime-max}. That analogue adds the response and run-period terms, "
           "each carried to the tune by the same two-sided scaling with the ratio of central values. For a test whose "
           "draws also varied along those terms, the conditional expectation is "
           "\\fvval{rg-16-full-min}--\\fvval{rg-16-full-max}. At each reading that value is the stored mean plus $\\tau$, "
           "and $\\tau$ is \\fvval{rg-16-tau-min}--\\fvval{rg-16-tau-max}. Each conditional expectation exceeds 1 by more "
           "than three standard errors of its stored mean (\\fvval{rg-16-mprime-se-min}--\\fvval{rg-16-mprime-se-max}), so "
           "that analogue is still too small for these residuals. The model, its untested assumptions and the reading "
           "are those of the 2D rescoring above, with the response term added to the carried terms.")
_B3W_A1 = "The intervals on data use $\\CrepTwoD$ as defined in Eq.~\\eqref{eq:muon-covariance-block-sum}."

BATCH3W_CLAIMS = (
    ("B3-1 Sec. 3.3: the hidden-variable statistic is the median absolute fractional residual (closure_hidden_var.py:141-143)",
     "records_r12_sec4.tex",
     "A separate check of the effective response finds an approximately linear rise in the median absolute fractional "
     "residual, from $0.57\\%$ to $1.14\\%$ and $3.43\\%$ across the tested amplitudes (the records companion~\\cite{NoteRecords2026}, Validation-test inventory).",
     lambda d, s: _b3w_hidden(d)),
    ("B3-1 App. A: the hidden-variable fit uses the median absolute fractional residual (closure_hidden_var.py:141-143)",
     "records_noteapp_statmethods.tex",
     "Fitting the median absolute fractional residual versus $A$ gives the leakage of the hidden resolution deformation "
     "into the unfolded muon distribution.",
     lambda d, s: _b3w_hidden(d)),
    # B3-2's addendum: the RE-2 spec rows model-tune-ratio and model-tune-deficit (2d-unfolding/re2/partc/
    # re2c_values_spec.tsv:60-61) still cite N/sec_results.tex:275 with 0.91 and 9 (compare_to_models.py's unweighted
    # bin sum), on purpose: the spec is the sha-pinned frozen input of the bound run (RE2-BINDING-C-AMENDMENT-1..3) and
    # describes the note at its deploy, as the oo-q row below does. Neither key prints now; this row is the live binding.
    ("B3-2: the Tune v1 share prints the bound area-weighted \\tuneVoneTot (0.8946 -> 0.89), not a literal 0.91",
     "records_r13_sec5.tex",
     "The GENIE 2.12.6 prediction with MINERvA Tune v1 in Ref.~\\cite{MINERvA:2021owq} gives about "
     "$\\fpeval{100*\\tuneVoneTot}\\%$ of its integrated cross section.",
     lambda d, s: _b3w_tunev1(s)),
    ("B3-3: joint regions under-cover at both tunes under C_T rebuilt at each tune, with C_model_abs and without C_run "
     "(score_<T>.json and G2R verdicts; cov2d_blocks.py:144; REGRADE MEASURES)", "records_r11_trim.tex",
     "At two held-out tunes, joint regions fall short of the coverage criterion under a covariance rebuilt at each tune "
     "with the prior-shape term and without the run-period term (Sec.~\\ref{sec:coverage-tunes}).",
     lambda d, s: _b3w_tested_cov(d)),
    ("B3-5: Fig. 5 right: statistical uncertainties (data and simulation), before unfolding only "
     "(make_fig3b_recoonly.py a_sig)", "appD_reproducibility.tex",
     "(b)~The step $s$ for each run period before unfolding, with statistical uncertainties.",
     lambda d, s: _b3w_fig5_bars(d)),
    ("B3-6: every flagged bin's deficit is attributed to bias (attribution driven_by, both grades), as App. A states",
     "records_r12_sec4.tex",
     "The per-bin test flags \\lrval{cov2d-ar23-nflagged} and \\lrval{cov2d-g18-nflagged} of the \\lrval{q-ncells} bins, "
     "and attributes the coverage deficits to bias in those bins (the records companion~\\cite{NoteRecords2026}, Interval diagnostics for closure tests).",
     lambda d, s: (_b3w_bias(d) and _b3_follows(s, "app:closure-interval-diagnostics", "records_noteapp_statmethods.tex",
                                                 "with the deficits attributed to bias in those bins."))),
    ("B3-7b F1: earlier grading, M', tau and M_full at two decimals; a conditional expectation on an untested model "
     "(score_<T>.json; regrade_2d*.json R_chi2, A0; REGRADE-DECLARATION.md:87-113; the App. A label heads it)",
     "records_r12_sec4.tex", _B3W_F1,
     lambda d, s: (_b3w_printed_2d(d, s) and _b3w_model(d)
                   and _b3_follows(s, "app:regrade-run-period", "records_noteapp_statmethods.tex",
                                   "This model is untested, and the run-period term has no generative law."))),
    ("B3-7b F2: C' = earlier covariance plus C_run carried by x_T / x_R (x_R = E_R); M' +- SE, tau, M_full; more than "
     "three SE; the model, no generative law, not a draw or coverage fraction, not the data matrix", "records_noteapp_statmethods.tex",
     _B3W_F2,
     lambda d, s: (_b3w_printed_2d(d, s) and _b3w_model(d) and _b3w_carry2d(d)
                   and text("records_noteapp_statmethods.tex", s).count(_B3W_A1 + " " + _B3W_F2) == 1)),
    ("B3-7b F3: sixteen cells: orig -> M' -> M_full ranges at two decimals, endpoints paired, tau range, more than three "
     "SE; C' adds C_resp(T) and C_PL,5D(T) by the same two-sided carry (regrade16.json; LL5D readouts)",
     "records_noteapp_statmethods.tex", _B3W_F3,
     lambda d, s: (_b3w_printed_16(d, s) and _b3w_model(d) and _B3W_DECL_16 in d["decl"]
                   and _B3W_DECL_CARRY16 in d["decl"] and _B3W_DECL_F in d["decl"])),
    ("B3-8 Sec. 4: the 2p2h addition closes about half (52%, an unweighted dip sum) of the gap below 0.4 GeV",
     "records_r13_sec5.tex",
     "Adding the Valencia MEC contribution, which supplies two-particle--two-hole (2p2h) strength, raises the prediction "
     "in all three low-energy bins and closes about half of the gap below $0.4~\\mathrm{GeV}$ (Fig.~\\ref{fig:modedecomp}).",
     lambda d, s: _b3w_dip(d)),
    # Retired 2026-12-23 (version 2): Fig. modedecomp's caption row. The caption is generated (\fvval{vp-PASSAGE-2p2h-caption}).
    # appended (not inserted): the self-tests map the first rows by position
    ("B3-1 App. A.5 (Joseph 2026-12-24): the hidden-variable residual is the same statistic, 0.57%, 1.14% and 3.43% "
     "(closure_hidden_var.py:141-143), in records r19 since December 2026", "records_r19_sec2to6_20261231.tex",
     "We introduce a Gaussian enhancement centered at $\\Delta p_T=0.10~\\mathrm{GeV}/c$. For peak weight increases of $5\\%$, $10\\%$, and $30\\%$, the median absolute fractional residual across bins increases to $0.57\\%$, $1.14\\%$, and $3.43\\%$, respectively.",
     lambda d, s: _b3w_hidden(d) and _hidden_dpt() and "from $0.57\\%$ to $1.14\\%$ and $3.43\\%$" in text("records_r12_sec4.tex", s)),
    ("J0 records r20 (until 31 December 2026 in App. A.5) (Joseph 2026-12-08): at each held-out tune the muon joint region covers the truth in none of the pseudo-experiments (cov2d-ar23-joint and cov2d-g18-joint both 0, as the abstract row's j2 == (0, 0); cov2d-ntoys)",
     "records_r20_sec1to6_202701.tex",
     "At each held-out tune, the joint region of muon-only OmniFold contains the truth in none of them, so its coverage is unvalidated.",
     lambda d, s: _sec4_joint_none(s)),
)

# The withdrawn forms (B3-1..B3-8, B3-7b). Sec. 1's copy of the 52% sentence stood after Ben's marker; batch R8
# rewrote it (DECISION-20261205-joseph-ben-freeze-narrowed-to-marker), so its form now stays out everywhere.
BATCH3W_ABSENT = (
    ("J0: Sec. 4.1's counted form 'the joint regions cover the truth in only' stays out (Joseph 2026-12-08: 'none')",
     "sec4_closure.tex", "the joint regions cover the truth in only \\lrval{cov2d-ar23-joint}"),
    ("B3-1: 'median signed fractional residual' stays out (the statistic is |residual|)", "sec4_closure.tex",
     "median signed fractional residual"),
    ("B3-2: the literal Tune v1 share 0.91 (an unweighted sum) stays out", "sec5_xsec.tex", "\\fpeval{100*0.91}"),
    ("B3-3: 'The joint intervals of C_rep,2D fall short' stays out (the tested matrix is not C_rep,2D)", "sec3_strategy.tex",
     "The joint intervals of $\\CrepTwoD$ fall short"),
    ("B3-4: the unrecorded cause 'as expected for a more strongly smoothed estimator' stays out", "sec3_strategy.tex",
     "as expected for a more strongly smoothed estimator"),
    ("B3-6: 'attributes those deficits to method bias' stays out", "sec4_closure.tex", "attributes those deficits to method bias"),
    ("B3-7: 'Including the run-period term gives' (M_full without M' and tau) stays out", "sec4_closure.tex",
     "Including the run-period term gives"),
    ("B3-7 r1: 'Adding the run-period term to that grading gives' stays out", "sec4_closure.tex",
     "Adding the run-period term to that grading gives"),
    ("B3-7b F3: M_full as the rescored mean ('to rg-16-full, so that covariance is still too small') stays out",
     "records_noteapp_statmethods.tex", "to \\fvval{rg-16-full-min}--\\fvval{rg-16-full-max}, so that covariance is still too small"),
    ("B3-8: 'closes $52\\%$ of the integrated gap' (an unweighted dip sum, not an integral) stays out", "sec5_xsec.tex",
     "closes $52\\%$ of the integrated gap"),
    ("B3-8, Sec. 1's form: 'closes 52\\% of the integrated gap' stays out, sec_intro.tex included (R8)",
     "sec5_xsec.tex", "closes 52\\% of the integrated gap"),
)


def batch3w_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = b3w()
    out = []
    for lab, f, sent, fact in BATCH3W_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = fact(d, sources)
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as e:
            good = False
            print(f"  batch 3w record error in {lab!r}: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    out += [absent_row(lab, f, phrase, sources) for lab, f, phrase in BATCH3W_ABSENT]
    return out


# N1 (Sec. 2.2, the W sentence) and N2 (Sec. 3.1, the flux sentence), the director 2026-12-03. Each sentence binds the
# records its numbers rest on, recomputed here at the printed precision.
# N1: the W-redundancy check (#1667, merged 046b15a2), README.txt:23-28 S1 and both seeds' result JSONs, field
#   S1.cvu_experimenters. The primary seed 20261203 gives the printed values, and seed 20261204 must round to the same.
# N2: the integral ratio at a common flux is DERIVED, stored nowhere (the director's ruling, 2026-12-03):
#   ratioTot x (our flux / Ref. [7]'s) = 1.00978 x 6.2433/6.32 = 0.99753, printed 0.998. Its three inputs:
#   ratioTot 1.0097817 = regenA RECEIPT-agreement-windows.json (e) headline_totals_oi130.values.ratio_integrals_reported
#     (SHA256SUMS:11; READINGS.md:29), our flux 6.2433433768512e-4 m^-2/POT = stageA/REPORT.md:158, and Ref. [7]'s
#     6.32e-8 per cm^2 per POT = c07prime/DETERMINATION.md:23, as appD_reproducibility.tex:28-29 prints and annotates.
_N12_W = "v2-20261130/w-redundancy-20261203"
N12_FILES = {
    "w_readme": f"docs/orchestration/state/{_N12_W}/README.txt",
    "w_py": f"docs/orchestration/state/{_N12_W}/w_redundancy.py",
    "readings": "docs/orchestration/state/ibu-chi2-20261123/regenA/READINGS.md",
    "stageA": "docs/orchestration/state/2d-closeout/stageA/REPORT.md",
    "c07": "docs/orchestration/state/2d-closeout/stageB/diagnostics/c07prime/DETERMINATION.md",
}
N12_JSON = {  # name -> (path under STATE, sha256 prefix)
    "w03": (f"{_N12_W}/result-seed20261203.json.txt", "ffa65002"),  # as committed in #1667 (046b15a2)
    "w04": (f"{_N12_W}/result-seed20261204.json.txt", "e1984561"),
    "regenA_e": ("ibu-chi2-20261123/regenA/out/e/RECEIPT-agreement-windows.json", "ec2ade74"),  # regenA SHA256SUMS:11
}
N12_OVERRIDE = None  # the self-test plants altered records here
_N12_PHI_OURS = "**6.2433433768512e-4 m⁻²/POT**"  # stageA/REPORT.md:158
_N12_PHI_REF7 = '"6.32 × 10⁻⁸ ± 3.9% per cm² per proton on target"'  # c07prime/DETERMINATION.md:23
_N12_READ29 = ("| integral ratio, ours / published, reported cells | `\\ratioTot`, values.tex:10 (1.010) | 1.00978 | 1.00978 | "
               "P7 `headline_totals_oi130.values.ratio_integrals_reported` |")


def n12() -> dict:
    if N12_OVERRIDE is not None:
        return N12_OVERRIDE
    root = HERE.parents[1]
    d = {k: (root / p).read_text() for k, p in N12_FILES.items()}
    for k, (p, sha) in N12_JSON.items():
        raw = (STATE / p).read_bytes()
        d[k] = json.loads(raw) if hashlib.sha256(raw).hexdigest().startswith(sha) else None
    return d


_N1_CODE = (  # w_redundancy.py:173-183, :192, :196 and :203: Enu on the beam axis, the CVU form with M_bar, q3 < pT left undefined
    "    rad = q3 * q3 - pT * pT\n    ok_rad = rad >= 0\n    enu = pz + np.sqrt(np.where(ok_rad, rad, np.nan))\n",
    "    q2exp = 2.0 * enu * emu * (1.0 - cos)\n    w2_cvu = M_BAR ** 2 + 2.0 * M_BAR * nu - q2exp\n",
    '    s1 = {"n": int(len(W)), "q3_lt_pT_fraction": float(1 - ok_rad.mean())}\n',
    "        same_fine = bin_index(wp[g], FINE[\"W\"]) == bin_index(Wg, FINE[\"W\"])\n",
    # the bases N1 names (the director's ruling (b)): the RMS and the same-bin fraction are w_truth-weighted (:196,
    # :203), and the q3 < pT fraction is an unweighted event count (:183)
    '            "rms_dW_GeV": float(np.sqrt(np.average(dd ** 2, weights=ww))),\n',
    '            "same_fine_W_bin_fraction": float(np.average(same_fine, weights=ww)),\n',
)
_N1_README = (  # README.txt:25 and :47-49
    "(q3 < pT in 0.157%: the beam-axis vs generator-direction break)",
    "Pointwise, W_true is a function of (pT, p||, q3): with no new degree of freedom it reproduces W to 6 MeV RMS and puts "
    "99.5% of events in the same 5D W bin",
    "expected per-event-M / Q2exp / beam-axis breaks.",
)


def _n1_w(d: dict) -> bool:
    """Both seeds, the CVU form with M_bar: RMS dW 6 MeV, 99.5% in the same fine W bin (over the defined events), and
    q3 < pT (undefined) in 0.16%; the run's code is the committed w_redundancy.py, and README.txt says the same."""
    for k in ("w03", "w04"):
        if d[k] is None or d[k]["schema"] != "w-redundancy/1" or d[k]["n_used"] != 1000000:
            return False
        c = d[k]["S1"]["cvu_experimenters"]
        if (f"{1e3 * c['rms_dW_GeV']:.0f}", f"{100 * c['same_fine_W_bin_fraction']:.1f}",
                f"{100 * d[k]['S1']['q3_lt_pT_fraction']:.2f}") != ("6", "99.5", "0.16"):
            return False
    code = d["w03"]["code_sha256"]
    readme = re.sub(r"\s+", " ", d["w_readme"])
    return ((d["w03"]["seed"], d["w04"]["seed"]) == (20261203, 20261204) and d["w04"]["code_sha256"] == code
            and hashlib.sha256(d["w_py"].encode()).hexdigest() == code and f"CODE w_redundancy.py sha256 {code}" in readme
            and all(t in d["w_py"] for t in _N1_CODE) and all(t in readme for t in _N1_README))


def _n12_one(t: str, pat: str) -> str:
    m = re.findall(pat, t)
    if len(m) != 1:
        raise ValueError(f"{pat!r} found {len(m)} times")
    return m[0]


def _n2_flux(d: dict) -> tuple[float, str, str]:
    """(ratioTot, our flux in m^-2/POT, Ref. [7]'s in 1e-8 cm^-2/POT), each from its committed record, the fluxes as
    printed there."""
    if d["regenA_e"] is None:
        raise ValueError("regenA receipt sha")
    r = d["regenA_e"]["headline_totals_oi130"]["values"]["ratio_integrals_reported"]
    ours = _n12_one(d["stageA"], r"\*\*([0-9.]+e-4) m⁻²/POT\*\*")
    ref7 = _n12_one(d["c07"], r'"([0-9.]+) × 10⁻⁸ ± 3\.9% per cm² per proton on target"')
    return r, ours, ref7


def _n2_ratio(d: dict, s: dict) -> bool:
    """1.2% = 1 - ours/Ref. [7] and 0.998 = ratioTot x ours/Ref. [7], at the printed precision; READINGS.md:29 and
    \\ratioTot agree with the receipt; App. D prints the same flux and 1.2%, and its source comment the same inputs."""
    r, ours_s, ref7_s = _n2_flux(d)
    q = float(ours_s) * 1e-4 / (float(ref7_s) * 1e-8)  # ours in cm^-2 (1 m^-2 = 1e-4 cm^-2) over Ref. [7]'s
    raw = s["records_r21_202701.tex"]
    return (f"{100 * (1 - q):.1f}" == "1.2" and f"{r * q:.3f}" == "0.998"
            and f"{r:.5f}" == "1.00978" and _N12_READ29 in d["readings"]
            and re.findall(r"\\newcommand\{\\ratioTot\}\{([0-9.]+)\}", text("values.tex", s)) == [f"{r:.3f}"]
            and text("records_r21_202701.tex", s).count(
                f"${float(ours_s) * 1e4:.3f}\\times10^{{-8}}\\,\\mathrm{{cm}}^{{-2}}$ per POT, which is $1.2\\%$ below the "
                "value quoted in Ref.~\\cite{MINERvA:2021owq}") == 1
            and f"ours is {ours_s} m^-2/POT" in raw and f'"{ref7_s} x 10^-8 +- 3.9% per cm^2 per proton on target"' in raw)


N12_CLAIMS = (
    # N1's "The differences come from the per-event nucleon mass and from the small angle ..." is a derivation (the
    # director's ruling (a), 2026-12-03): W_pred's CVU form uses the truth definition's Q2exp (w_redundancy.py:180
    # against :12), so with M = M_bar and the neutrino on the beam axis the two are identical by algebra.
    ("N1 Sec. 2.2: W from (pT, p_par, q3) alone matches to 6 MeV RMS, 99.5% of the weight in the same fine W bin, 0.16% "
     "of the events (unweighted) undefined "
     "(w-redundancy README.txt:23-28, :47-49; result-seed20261203/4 S1, both seeds; w_redundancy.py:173-192)", "records_r11_trim.tex",
     
     "For a neutrino along the beam axis, $q_3^2=p_T^2+(E_\\nu-p_\\parallel)^2$. Taking the root with "
     "$E_\\nu>p_\\parallel$ gives $E_\\nu=p_\\parallel+(q_3^2-p_T^2)^{1/2}$, so $W^{\\mathrm{true}}$ is nearly "
     "a function of $p_T$, $p_\\parallel$, and $q_3^{\\mathrm{true}}$. The differences come from the "
     "per-event nucleon mass and from the small angle between the generator neutrino direction and the "
     "beam axis. In simulation, $W$ recomputed from those three with $\\bar M$ matches $W^{\\mathrm{true}}$ "
     "to 6~MeV RMS. It falls in the same fine $W$ bin (Table~\\ref{tab:reproducibility-bin-edges}) for "
     "99.5\\% of the simulated signal weight where it is defined. The recomputed value is undefined for "
     "0.16\\% of the simulated events, those with $q_3^{\\mathrm{true}}<p_T$, which occur because the "
     "neutrino direction differs from the beam axis. At truth level, $W$ is therefore not an independent "
     "variable.", lambda d, s: _n1_w(d)),
    ("N2 Sec. 3.1: our flux 1.2% below Ref. [7]'s; COMPUTED ratio at a common flux ratioTot x 6.2433/6.32 = 0.99753 -> "
     "0.998 (regenA receipt e ratio_integrals_reported, READINGS.md:29; stageA/REPORT.md:158; DETERMINATION.md:23; "
     "appD_reproducibility.tex:28-29)", "records_r13_sec5.tex", 
     "Our flux integral is $1.2\\%$ below the value quoted in Ref.~\\cite{MINERvA:2021owq}, within its "
     "quoted $3.9\\%$ uncertainty (Appendix~\\ref{app:release-weights-16}). Every bin is divided by the same"
     " integral, so using that value would give a ratio of about 0.998.", lambda d, s: _n2_ratio(d, s)),
)


def n12_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = n12()
    out = []
    for lab, f, sent, fact in N12_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = fact(d, sources)
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as e:
            good = False
            print(f"  N1/N2 record error in {lab!r}: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    return out


# Claims-audit batch 4 (C5-C9 items; FINAL-B4.md sha256 215ec714, two-family read agy gemini-4-hydrogen-xhigh +
# codex-school gpt-6.2-sol, reads-20261202/b4-read/). Each changed sentence binds the record lines it rests on, quoted
# here and compared with whitespace collapsed; each withdrawn form stays out. A4_TAG records are read with git show at
# the evidence tag, with the file's blob id pinned, and fail closed if the tag is missing.
A4_TAG = "evidence/prepublication-2026-08-20-0b329e8a"
A4_TAG_BLOBS = {"2d-unfolding/HANDOFF_bkg_negweight/bkg_negweight_state.md": "bea717d8787c165b5f062484c40982f8470f0b60",
                "nd-unfolding/ND_OMNIFOLD_RUN_LOG.md": "953a0c7fae22a5a40997d5a0f79f6087624e45d2"}
A4_PINS = {  # item -> ((path, cited line, quoted text), ...); a path 'tag:<p>' is <p> at A4_TAG
    # D03 (note accuracy, DIR-RULING-NOTE-ACCURACY-STANDING-OK-1219; the director's order "the check_sec4_receipts row
    # binding 1.84 and 1.1"). Sec. 4.2's two descriptive marginal residuals rest on prose records only: the ROOT
    # outputs (closure_3d_MEFHC_eavail_bump.root, closure_4d_q3bump.root) were never committed and no script output
    # was saved. 1.84% is the 3D bottom-line closure's feature-bin residual in VALIDATION_LEDGER.md (commit 5f50ae915);
    # 1.1% is the largest deviation from 1 of the per-q3-bin ratios of job 53925395 in ND_OMNIFOLD_RUN_LOG.md, removed
    # from main by df2214873 and read here at A4_TAG (an ancestor of main) with its blob pinned.
    "D03": (
        ("VALIDATION_LEDGER.md", 1846, "`bottom_line_test.py --dim 3 --mode closure`: **PASS**. Feature-bin residual "
                "is `1.8408%` vs injected `18.061%`, ratio `0.1019`."),
        ("tag:nd-unfolding/ND_OMNIFOLD_RUN_LOG.md", 566, "**Injected-q3-shape closure PASSES**: per-q3-bin ratios "
                "[1.007, 0.989, 1.005, 1.000, 1.000, 1.000, 1.000] track the injected mean factor 1.0142"),
    ),
    "B4-1": (
        ("2d-unfolding/unfold_2d_omnifold_unbinned.py", 1200, "return 1.0 + amplitude * np.exp(-((pt_arr - pt0) / sigma) ** 2)"),
        ("2d-unfolding/unfold_2d_omnifold_unbinned.py", 1202, "safe = np.clip(pz_arr, 1e-6, None)"),
        ("2d-unfolding/unfold_2d_omnifold_unbinned.py", 1203, "return (safe / pz_ref) ** alpha"),
    ),
    "B4-2": (
        ("docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md", 19, "N = 96, 10 pairs"),
        ("docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md", 22, "| estimator | mean median (SE) | mean max (SE) | passes |"),
        ("docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md", 24, "| E₉₆ | 0.0821 (0.0038) | 0.7586 (0.0723) | true |"),
        ("docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md", 28, "E₉₆'s worst single pair has a maximum of 1.0652, above the 1.0 bar."),
    ),
    "B4-3": (
        ("docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md", 31, '`BIAS_WORSE`, `worse = ["stage0c_gibuu"]`'),
        ("docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md", 38, "PASS: no worse at all 17 truths"),
        ("docs/analysis-note/make_values_fived16.py", 263, '"stage0c_gibuu": (r"the GiBUU $\\Eavail$ shape"'),
    ),
    "B4-4": (
        ("tag:2d-unfolding/HANDOFF_bkg_negweight/bkg_negweight_state.md", 608, "BLOWS UP by ~4-5 orders of magnitude across the entire iy=1 row"),
        ("tag:2d-unfolding/HANDOFF_bkg_negweight/bkg_negweight_state.md", 631, "iy=1 blow-up row: raw 36000-51000x  ->  refined 0.775-1.03x (cured)"),
        ("2d-unfolding/unfold_2d_omnifold_unbinned.py", 2220, 'make_th2d("hUnfold2D"'),
    ),
    "B4-5": (
        ("docs/analysis-note/records_r11_trim.tex", 196, "It identified negatively weighted simulated events as the natural in-method "
                "subtraction~\\cite{ATLAS:2024jets}."),
    ),
    "B4-6": (
        ("docs/orchestration/state/release-zenodo-20261127/rc11/README.md", 20, "the claim that the replay's Fig. 2 is the note's excess map byte for byte is dropped"),
        ("docs/orchestration/state/release-zenodo-20261127/rc11/README.md", 22, "Figs. 1-4 are named as the package's own output files."),
    ),
    "B4-7": (
        ("docs/orchestration/state/release-zenodo-20261127/UPLOAD-MANIFEST.md", 32, 'the release commit for the README\'s "[fixed release commit]"'),
        ("docs/analysis-note/appD_reproducibility.tex", 59, "% Cite the repository tag or commit once it exists."),
        ("docs/orchestration/state/release-zenodo-20261127/UPLOAD-MANIFEST.md", 115, "## F. Input-file identities"),
    ),
    "B4-8": (
        ("nd-unfolding/unbinned_gof.py", 13, "on a train split and measure its accuracy on a held-out test split."),
        ("VALIDATION_LEDGER.md", 1855, "calibrated because the OmniFold weights were not cross-fitted and the null does not repeat the "
                "full pipeline."),
    ),
    "B4-9": (
        ("docs/orchestration/state/2d-closeout/stageF/methods/re1/RE1-REPORT-2.md", 151, "14 cells exceed 1 σ_stat."),
        ("docs/analysis-note/records_r11_trim.tex", 168, "exceeds $1\\sigma_{\\mathrm{stat}}$ in 14 of the 205 bins"),
        ("docs/analysis-note/records_r11_trim.tex", 171, "does not show which lies closer to truth"),
    ),
    "B4-10": (
        ("docs/orchestration/state/2d-closeout/stageF/methods/re1/RE1-REPORT-2.md", 140, "C2 is a closure with 20 seeds. It is **not** a coverage test."),
    ),
    "B4-11": (
        ("docs/orchestration/OUTCOME-20260925-s5c-purity-background-bias-at-high-W.md", 42, "Consistent mechanism (inferred, not separately proven)"),
        ("docs/orchestration/OUTCOME-20260925-s5c-purity-background-bias-at-high-W.md", 93, "Amplification over five iterations is plausible and not shown."),
    ),
    "B4-12": (
        ("docs/analysis-note/records_r08_negweight.tex", 23, "A finite regularized classifier's behavior depends on the estimator."),
    ),
    "B4-13": (
        ("tag:2d-unfolding/HANDOFF_bkg_negweight/bkg_negweight_state.md", 464, "Ran the 2D driver --universe {purity,negweight} directly on the on-disk 5D"),
        ("tag:2d-unfolding/HANDOFF_bkg_negweight/bkg_negweight_state.md", 465, "universe omnifile (nd-unfolding/runEventLoopOmniFold_5D_1L_universes_full.root;"),
        ("tag:2d-unfolding/HANDOFF_bkg_negweight/bkg_negweight_state.md", 467, "1 iter, hist, seed 1"),
        ("docs/orchestration/RUNBOOK-20260807-gbdt-closeout.md", 95, "two-universe spot check at 1 iter / `hist`"),
    ),
    "B4-16": (
        ("docs/orchestration/state/release-zenodo-20261127/UPLOAD-MANIFEST.md", 113, "Its 2D check covers 18 printed values, and against main none differ."),
        ("docs/orchestration/state/release-zenodo-20261127/UPLOAD-MANIFEST.md", 21, "RC10's 2D check recomputes all 18 printed 2D values"),
    ),
    "B4-17": (
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 63, "## 3. Development (seeds 700000–702019"),
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 75, "## 4. Assessment (fresh seeds 800000–805019, withheld W1–W3"),
        ("docs/orchestration/state/2d-closeout/stageF/methods/r18/ledger.md", 42, "panel (b)'s seeds were separate when it was chosen, later used in development"),
        ("docs/orchestration/DECISION-20261025-joseph-r18-history-to-note.md", 51, "neither seed set was held out from the estimator's development."),
    ),
    "B4-18": (
        ("docs/analysis-note/records_r04_higherdim.tex", 56, "It uses no retraining."),
        ("docs/analysis-note/records_r04_higherdim.tex", 56, "The test is first order in the unfolding."),
        ("docs/EAVAIL_DEFINITION.md", 131, "so the step-2 retraining effect is not in it."),
    ),
    "B4-19": (
        ("docs/orchestration/state/2d-closeout/stageF/methods/M4-DEFINITIONS.md", 24, "pT ≤ 4.5 GeV/c (`MaxPtMu`, `<=`; `cuts/MaxPtMu.h:23`)"),
    ),
    "B4-20": (
        ("docs/orchestration/state/2d-closeout/stageF/methods/M4-DEFINITIONS.md", 53, "Dead time `phys_n_dead_discr_pair_upstream_prim_track_proj ≤ 1` (`NoDeadtime(1)`; CVU:131-133)."),
    ),
    "B4-21": (
        ("nd-unfolding/s1_assemble.py", 13, "``Flux`` carries the nu-e + IMD constraint weights"),
        ("nd-unfolding/unified_throw_cov.py", 719, "u = int(rng.integers(n_flux))"),
        ("nd-unfolding/unified_throw_cov.py", 1047, "C_flux = mat_covariance(np.asarray([flux_x[u] for u in sorted(flux_x)]))"),
    ),
    "B4-9b": (
        ("docs/orchestration/state/2d-closeout/stageF/methods/re1/RE1-REPORT-2.md", 149, "The rule is: FLAG if any cell's mean arm difference exceeds 1 σ_stat, or the integrated "
                "difference exceeds 0.5 %."),
        ("docs/orchestration/state/2d-closeout/stageF/methods/re1/RE1-REPORT-2.md", 151, "The largest is −5.45 σ_stat"),
        ("docs/orchestration/state/2d-closeout/stageF/methods/re1/RE1-REPORT-2.md", 152, "The integrated mean arm difference is −0.198 % of the integrated truth"),
    ),
    "B4-14": (
        ("docs/orchestration/state/2d-closeout/playlist-term/DESIGN.md", 40, "r_X = x_X / t_X, the unfolded data over that period's own MC truth."),
        ("docs/orchestration/state/2d-closeout/playlist-term/DESIGN.md", 57, "m = Σ_X e_X r_X, the exposure-weighted mean double ratio."),
        ("docs/orchestration/state/2d-closeout/playlist-term/DESIGN.md", 58, "g_X = r_X / m − 1, so that Σ_X e_X g_X = 0 exactly."),
        ("docs/orchestration/state/2d-closeout/playlist-term/DESIGN.md", 59, "V2 = Σ_X e_X², per cell"),
        ("docs/orchestration/state/2d-closeout/playlist-term/DESIGN.md", 60, "**C_PL = Σ_X [V2 / (1 − V2)] e_X (x ∘ g_X)(x ∘ g_X)ᵀ**"),
        ("nd-unfolding/fd_ct_periods.py", 422, "mbar = sum(e[P] * r[P] for P in PER)"),
        ("nd-unfolding/fd_ct_periods.py", 423, "g = {P: r[P] / mbar - 1.0 for P in PER}"),
        ("nd-unfolding/fd_ct_periods.py", 425, "k = V2 / (1.0 - V2)"),
        ("nd-unfolding/fd_ct_periods.py", 426, "C = k * sum(e[P] * np.outer(g[P], g[P]) for P in PER)"),
    ),
    "B4-15": (
        ("docs/orchestration/RECORD-20261005-s5p-joint-5d-inference-result.md", 26, "H0(G) is the SIMPLE fine-grid hybrid null that the calibration actually"),
        ("docs/orchestration/RECORD-20261005-s5p-joint-5d-inference-result.md", 28, "with MnvTune v1's shape and G's finite-MC fine-cell fluctuations below it"),
        ("docs/orchestration/RECORD-20261005-s5p-joint-5d-inference-result.md", 34, "the sub-fine-residual variants F +- 2 delta_M1 (kappa = 2"),
        ("publication/kappa/RECORD-20261008-kappa-breakdown.md", 5, "the size or direction of the true residual below the fine grid"),
        ("publication/kappa/RECORD-20261008-kappa-breakdown.md", 110, "only ±κ·δ_M1 along the frozen direction was scanned."),
    ),
    "B4-21p": (
        ("docs/orchestration/state/GRADE-20260920-cause3-two-member.json", 69, '"path": "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/mii/member_k001200/uq_5d/unified_throw_cov_5d.root", "role": "throw",'),
        ("docs/orchestration/state/GRADE-20260920-cause3-two-member.json", 128, '"path": "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/mii/member_k000000/uq_5d/unified_throw_cov_5d.root", "role": "throw",'),
        ("nd-unfolding/unified_throw_cov.py", 719, "u = int(rng.integers(n_flux))"),
        ("nd-unfolding/unified_throw_cov.py", 1047, "C_flux = mat_covariance(np.asarray([flux_x[u] for u in sorted(flux_x)]))"),
    ),
}
A4_OVERRIDE = None  # the self-test plants altered records here


def a4() -> dict:
    """Each pinned record, whitespace collapsed, keyed by path; the closure script's tilt defaults; the ens1 table."""
    if A4_OVERRIDE is not None:
        return A4_OVERRIDE
    import subprocess
    root = HERE.parents[1]
    d = {}
    for pins in A4_PINS.values():
        for p, _, _ in pins:
            if p in d:
                continue
            if p.startswith("tag:"):
                blob = subprocess.run(["git", "-C", str(root), "rev-parse", f"{A4_TAG}:{p[4:]}"], capture_output=True,
                                      text=True).stdout.strip()
                raw = subprocess.run(["git", "-C", str(root), "show", f"{A4_TAG}:{p[4:]}"], capture_output=True,
                                     text=True).stdout if blob == A4_TAG_BLOBS.get(p[4:]) else ""
            else:
                raw = (root / p).read_text()
            d[p] = _ws(raw)
    d["tilt_py"] = (root / "2d-unfolding/uq/closure/closure_truth_reweight.py").read_text()
    d["mv_py"] = (root / "docs/analysis-note/make_values_fived16.py").read_text()
    return d


def _a4_pins(d: dict, item: str) -> bool:
    return all(re.sub(r"\s+", " ", t) in d.get(p, "") for p, _, t in A4_PINS[item])


def _a4_tilt(d: dict, s: dict) -> bool:
    """B4-1: the tested weights printed from closure_truth_reweight.py's defaults (:88-92)."""
    a = dict(re.findall(r'ap\.add_argument\("--(amplitude|sigma|pt0|alpha|pz-ref)", type=float, default=([0-9.]+)\)',
                        d["tilt_py"]))
    if len(a) != 5:
        return False
    g = lambda k: f"{float(a[k]):g}"
    want = (f"The tested weights are $1+{g('amplitude')}\\exp[-((p_T-{g('pt0')})/{g('sigma')})^2]$ and "
            f"$(p_\\parallel/{g('pz-ref')})^{{{g('alpha')}}}$, with momenta expressed in $\\mathrm{{GeV}}/c$.")
    return text("records_noteapp_statmethods.tex", s).count(want) == 1


def _a4_ens1(d: dict, s: dict) -> bool:
    """B4-2: ens1-median/max print the record's mean median and mean max at .2f, from st['mean_median'/'mean_max']."""
    m = re.search(r"\| E₉₆ \| ([0-9.]+) \([0-9.]+\) \| ([0-9.]+) \([0-9.]+\) \| true \|",
                  d["docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md"])
    v = _b3w_values(s)
    return (m is not None and (v.get("ens1-median"), v.get("ens1-max")) == (f"{float(m[1]):.2f}", f"{float(m[2]):.2f}")
            and "v[\"ens1-median\"], v[\"ens1-max\"] = f\"{st['mean_median']:.2f}\", f\"{st['mean_max']:.2f}\"" in d["mv_py"])


def _a4_kappa(d: dict, s: dict) -> bool:
    """B4-15: the printed kappa (jtMoneKappa) is the calibration's claim-variant kappa (RECORD-20261005 :34)."""
    k = re.findall(r"\(kappa = ([0-9.]+);", d["docs/orchestration/RECORD-20261005-s5p-joint-5d-inference-result.md"])
    m = re.findall(r"\\newcommand\{\\jtMoneKappa\}\{([0-9.]+)\}", text("values_inference.tex", s))
    return len(k) == 1 and m == [k[0]]


def _d03(d: dict, s: dict) -> bool:
    """The printed 3D residual is the ledger's 3D feature-bin residual to two decimals, and the printed 4D bound is the
    run log's largest per-q3-bin deviation from 1, in percent to one decimal."""
    m = re.findall(r"`bottom_line_test\.py --dim 3 --mode closure`: \*\*PASS\*\*\. Feature-bin residual is `([0-9.]+)%`",
                   d["VALIDATION_LEDGER.md"])
    r = re.findall(r"per-q3-bin ratios \[([0-9., ]+)\] track the injected mean factor",
                   d["tag:nd-unfolding/ND_OMNIFOLD_RUN_LOG.md"])
    if len(m) != 1 or len(r) != 1:
        return False
    dev = max(abs(float(x) - 1.0) for x in r[0].split(","))
    want = (f"${float(m[0]):.2f}\\%$ for available energy in 3D and at most ${100 * dev:.1f}\\%$ for "
            "momentum transfer in 4D")
    return text("records_r18_sec3to6_20261228.tex", s).count(want) == 1


def _a4_gibuu(d: dict) -> bool:
    """B4-3: the failed truth is stage0c_gibuu, which the note prints as the GiBUU E_avail shape, not A7_gibuu."""
    return ('`worse = ["stage0c_gibuu"]`' in d["docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md"]
            and '"A7_gibuu"' not in d["docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md"].split(
                "BIAS_WORSE")[1][:80])


AUDIT4_CLAIMS = (
    ("B4-1 appA_methods: unfold_2d_omnifold_unbinned.py:1200; unfold_2d_omnifold_unbinned.py:1202; "
     "unfold_2d_omnifold_unbinned.py:1203",
     "records_noteapp_statmethods.tex",
     "The tested weights are $1+0.2\\exp[-((p_T-0.4)/0.1)^2]$ and $(p_\\parallel/5)^{0.1}$, with momenta"
     " expressed in $\\mathrm{GeV}/c$.",
     lambda d, s: _a4_pins(d, "B4-1") and _a4_tilt(d, s)),
    ("B4-2 appC_supplementary: OUTCOME-20261109-ens1-stab-pass-bias-worse.md:19; "
     "OUTCOME-20261109-ens1-stab-pass-bias-worse.md:22; "
     "OUTCOME-20261109-ens1-stab-pass-bias-worse.md:24; "
     "OUTCOME-20261109-ens1-stab-pass-bias-worse.md:28",
     "records_noteapp_supplementary.tex",
     "An ensemble-averaged variant passes the stability test on pseudo-data, with mean median and "
     "maximum shifts of \\fvval{ens1-median} and \\fvval{ens1-max}. It worsens closure for the GiBUU "
     "$E_{\\mathrm{avail}}$ shape and was therefore not adopted.",
     lambda d, s: _a4_pins(d, "B4-2") and _a4_ens1(d, s)),
    # Retired 2026-12-10 (Joseph, App. A round 1; DECISION-20261210-joseph-appA-round1.md): Table 5 became a short
    # paragraph of post-comparison changes, so its rows for B4-3 no longer print. The records keep each claim.
    ("B4-4 sec3_strategy: bkg_negweight_state.md:608; bkg_negweight_state.md:631; "
     "unfold_2d_omnifold_unbinned.py:2220",
     "records_r11_trim.tex",
     "With exact-split trees, the direct fit produced large excursions in the lowest $p_\\parallel$ bin"
     " that the refinement removed.",
     lambda d, s: _a4_pins(d, "B4-4")),
    ("B4-5 sec3_strategy: sec3_strategy.tex:211",
     "records_r11_trim.tex",
     "Subsequent guidance recommends this subtraction for nontrivial irreducible "
     "backgrounds~\\cite{Canelli:2025guide}.",
     lambda d, s: _a4_pins(d, "B4-5")),
    ("B4-6 appD_reproducibility: README.md:20; README.md:22",
     "records_r21_202701.tex",
     "It regenerates the package's $(E_{\\mathrm{avail}},W)$ excess-map figure.",
     lambda d, s: _a4_pins(d, "B4-6")),
    ("B4-7 appD_reproducibility: UPLOAD-MANIFEST.md:32; appD_reproducibility.tex:59; "
     "UPLOAD-MANIFEST.md:115",
     "records_r20_sec1to6_202701.tex",
     "The deposit's manifests record the input digests for replay and the five-axis products.",
     lambda d, s: _a4_pins(d, "B4-7")),
    ("B4-8 appA_methods: unbinned_gof.py:13; VALIDATION_LEDGER.md:1855",
     "records_noteapp_statmethods.tex",
     "Descriptive because the OmniFold weights were not cross-fitted and the null does not repeat the "
     "full unfolding",
     lambda d, s: _a4_pins(d, "B4-8")),
    ("B4-9 appA_methods: RE1-REPORT-2.md:151; sec3_strategy.tex:178; sec3_strategy.tex:181",
     "records_noteapp_statmethods.tex",
     "Differences exceed $1\\sigma_{\\mathrm{stat}}$ in 14 bins.",
     lambda d, s: _a4_pins(d, "B4-9")),
    ("B4-10 sec3_strategy: RE1-REPORT-2.md:140",
     "records_r11_trim.tex",
     "The 20 paired pseudo-experiments measure the difference between the two treatments' biases at "
     "nominal truth. This closure is not a coverage test.",
     lambda d, s: _a4_pins(d, "B4-10")),
    ("B4-11 sec3_strategy: OUTCOME-20260925-s5c-purity-background-bias-at-high-W.md:42; "
     "OUTCOME-20260925-s5c-purity-background-bias-at-high-W.md:93",
     "records_r11_trim.tex",
     "Purity subtraction corrects the reconstructed bin integral, while the unbinned learner can "
     "respond to background variation within the bin.",
     lambda d, s: _a4_pins(d, "B4-11")),
    ("B4-12 sec3_strategy: records_r08_negweight.tex:23",
     "records_r11_trim.tex",
     "How closely finite regularized classifiers follow this identity depends on the estimator.",
     lambda d, s: _a4_pins(d, "B4-12")),
    ("B4-13 sec3_strategy: bkg_negweight_state.md:464; bkg_negweight_state.md:465; "
     "bkg_negweight_state.md:467; RUNBOOK-20260807-gbdt-closeout.md:95",
     "records_r11_trim.tex",
     "The five-dimensional check is a spot check of two individual variations. It ran the "
     "two-dimensional unfolding driver on the five-dimensional input file for one run period, with one"
     " unfolding iteration and the scikit-learn histogram-based learner.",
     lambda d, s: _a4_pins(d, "B4-13")),
    ("B4-16 appD_reproducibility: UPLOAD-MANIFEST.md:113; UPLOAD-MANIFEST.md:21",
     "records_r21_202701.tex",
     "It also recomputes 18 benchmark values of muon-only OmniFold, from the deposited central values and covariance and the values and covariance of Ref.~\\cite{MINERvA:2021owq}. The values of this kind in Sec.~\\ref{sec:part-2d} are those of the five-observable result.",
     lambda d, s: _a4_pins(d, "B4-16")),
    # Retired 2026-12-10 (Joseph, App. A round 1; DECISION-20261210-joseph-appA-round1.md): Table 5 became a short
    # paragraph of post-comparison changes, so its rows for B4-17 no longer print. The records keep each claim.
    ("B4-18 sec2_datasets: records_r04_higherdim.tex:56; records_r04_higherdim.tex:56; "
     "EAVAIL_DEFINITION.md:131",
     "records_r11_trim.tex",
     "Using the charged-pion mass instead shifts the \\resSixteen{} (Sec.~\\ref{sec:fived16}) by at most"
     " \\fvval{eav-cellmax} standard deviations in any cell, to first order without retraining.",
     lambda d, s: _a4_pins(d, "B4-18")),
    # Retired 2026-12-10 (Joseph, App. A round 1; DECISION-20261210-joseph-appA-round1.md): Table 5 became a short
    # paragraph of post-comparison changes, so its rows for B4-18 no longer print. The records keep each claim.
    ("B4-19 sec2_datasets: M4-DEFINITIONS.md:24",
     "sec2_datasets.tex",
     "p_T\\le\\SI{4.5}{GeV/c} .",
     lambda d, s: _a4_pins(d, "B4-19")),
    ("B4-20 sec2_datasets: M4-DEFINITIONS.md:53",
     "records_r11_trim.tex",
     "We reject antineutrino candidates and events with more than one dead upstream discriminator pair"
     " along the projected primary track in every unfolding.",
     lambda d, s: _a4_pins(d, "B4-20")),
    ("B4-21 appA_methods: s1_assemble.py:13; unified_throw_cov.py:719; unified_throw_cov.py:1047",
     "records_noteapp_statmethods.tex",
     "For the 100 flux universes in the 2D and sixteen-cell covariances, they incorporate the "
     "neutrino--electron scattering and inverse-muon-decay constraints. Both the five-axis covariance "
     "$V_Z$ and the projection $V_{EW}$ built from it weight the flux universes equally.",
     lambda d, s: _a4_pins(d, "B4-21")),
    ("B4-9b appA_methods: RE1-REPORT-2.md:149; RE1-REPORT-2.md:151; RE1-REPORT-2.md:152",
     "records_noteapp_statmethods.tex",
     "Flag rule set in advance, raised by an absolute mean difference above $1\\sigma_{\\mathrm{stat}}$ "
     "in any bin or above 0.5\\% of the integrated truth",
     lambda d, s: _a4_pins(d, "B4-9b")),
    ("B4-14 appA_methods: DESIGN.md:40; DESIGN.md:57; DESIGN.md:58; DESIGN.md:59; DESIGN.md:60; "
     "fd_ct_periods.py:422; fd_ct_periods.py:423; fd_ct_periods.py:425; fd_ct_periods.py:426",
     "records_noteapp_statmethods.tex",
     "For each group $X$ we divide the unfolded result bin by bin by that group's simulated truth to "
     "form $r_X$. Its displacement vector is $d_X=x\\,(r_X/\\bar r-1)$, taken bin by bin, where $\\bar "
     "r=\\sum_Y e_Yr_Y$ is the mean ratio weighted by the exposure shares $e_Y$ and $x$ is the pooled "
     "central cross section. The covariance is $\\sum_X w_X\\,d_Xd_X^{\\mathsf T}$ with $w_X=e_X\\sum_Y "
     "e_Y^2/(1-\\sum_Y e_Y^2)$.",
     lambda d, s: _a4_pins(d, "B4-14")),
    ("B4-15 appA_methods: RECORD-20261005-s5p-joint-5d-inference-result.md:26; "
     "RECORD-20261005-s5p-joint-5d-inference-result.md:28; "
     "RECORD-20261005-s5p-joint-5d-inference-result.md:34; RECORD-20261008-kappa-breakdown.md:5; "
     "RECORD-20261008-kappa-breakdown.md:110",
     "records_noteapp_statmethods.tex",
     "\\item \\emph{Subcell composition.} The calibration simulates the MINERvA Tune~v1 composition "
     "below the fine grid and tests only shifts of $\\pm\\jtMoneKappa\\,\\delta_{\\mathrm{fine}}$ along the"
     " measured refinement direction. A rejection carries over to the generator prediction only if "
     "replacing that composition with the generator's shifts the result within "
     "$\\pm\\jtMoneKappa\\,\\delta_{\\mathrm{fine}}$ along that direction. The effect of a shift in another"
     " direction and the size of the true residual below the fine grid are not measured.",
     lambda d, s: _a4_pins(d, "B4-15") and _a4_kappa(d, s)),
    ("B4-21p primer_body: GRADE-20260920-cause3-two-member.json:69; "
     "GRADE-20260920-cause3-two-member.json:128; unified_throw_cov.py:719; unified_throw_cov.py:1047",
     "primer_body.tex",
     "We have built an uncertainty for the five-quantity result, and the two-quantity $(\\Eavail,W)$ "
     "version of that uncertainty. The five-quantity uncertainty, its $(\\Eavail,W)$ projection, and "
     "both test versions used below give equal weight to the 100 neutrino-flux variations, without "
     "applying the weights from neutrino--electron scattering and inverse muon decay.",
     lambda d, s: _a4_pins(d, "B4-21p")),
    ("B4-21p primer_body: GRADE-20260920-cause3-two-member.json:69; "
     "GRADE-20260920-cause3-two-member.json:128; unified_throw_cov.py:719; unified_throw_cov.py:1047",
     "primer_body.tex",
     "of their own uncertainty, in which the flux variations count equally;",
     lambda d, s: _a4_pins(d, "B4-21p")),
    ("B4-21p primer_body: GRADE-20260920-cause3-two-member.json:69; "
     "GRADE-20260920-cause3-two-member.json:128; unified_throw_cov.py:719; unified_throw_cov.py:1047",
     "primer_body.tex",
     "of their own uncertainty, in which the flux variations count equally.",
     lambda d, s: _a4_pins(d, "B4-21p")),
    ("D03 records_r18: VALIDATION_LEDGER.md:1846; ND_OMNIFOLD_RUN_LOG.md:566 (at the evidence tag)",
     "records_r18_sec3to6_20261228.tex",
     "The residuals are $1.84\\%$ for available energy in 3D and at most $1.1\\%$ for momentum transfer in 4D. For both, we set no limit in advance.",
     lambda d, s: _a4_pins(d, "D03") and _d03(d, s)),
)
AUDIT4_ABSENT = (
    ("D03: the withdrawn form stays out: each added observable's marginal is recovered", "sec4_closure.tex",
     "each added observable's marginal is recovered"),
    ("B4-1: the withdrawn form stays out: 1+0.1(p_\\parallel-5)", "records_noteapp_statmethods.tex", "1+0.1(p_\\parallel-5)"),
    ("B4-2: the withdrawn form stays out: at the median and \\fvval{ens1-max} at most", "records_noteapp_supplementary.tex", "at the median and \\fvval{ens1-max} at most"),
    ("B4-3: the withdrawn form stays out: no rule for weighing the closure trade-off", "appD_reproducibility.tex", "no rule for weighing the closure trade-off"),
    ("B4-4: the withdrawn form stays out: large excursions at low $p_T$", "sec3_strategy.tex", "large excursions at low $p_T$"),
    ("B4-5: the withdrawn form stays out: recommends this subtraction for nontrivial backgrounds", "sec3_strategy.tex", "recommends this subtraction for nontrivial backgrounds"),
    ("B4-6: the withdrawn form stays out: excess map (Fig.~\\ref{fig:eavailWexcess}) exactly", "appD_reproducibility.tex", "excess map (Fig.~\\ref{fig:eavailWexcess}) exactly"),
    ("B4-7: the withdrawn form stays out: The deposit identifies the code release", "appD_reproducibility.tex", "The deposit identifies the code release"),
    ("B4-8: the withdrawn form stays out: Descriptive because training and evaluation share the sample", "records_noteapp_statmethods.tex", "Descriptive because training and evaluation share the sample"),
    ("B4-9: the withdrawn form stays out: The refined result is closer to truth in those bins.", "records_noteapp_statmethods.tex", "The refined result is closer to truth in those bins."),
    ("B4-10: the withdrawn form stays out: too few to test interval coverage", "sec3_strategy.tex", "too few to test interval coverage"),
    ("B4-11: the withdrawn form stays out: the unbinned learner resolves background variation", "sec3_strategy.tex", "the unbinned learner resolves background variation"),
    ("B4-12: the withdrawn form stays out: Finite, regularized classifiers approximate this identity.", "sec3_strategy.tex", "Finite, regularized classifiers approximate this identity."),
    ("B4-13: the withdrawn form stays out: The five-dimensional systematic check covers two individual"
     " variations", "sec3_strategy.tex", "The five-dimensional systematic check covers two individual variations"),
    ("B4-16: the withdrawn form stays out: recomputes the two-dimensional benchmark numbers", "appD_reproducibility.tex", "recomputes the two-dimensional benchmark numbers"),
    ("B4-17: the withdrawn form stays out: reuse seed sets from estimator development", "appD_reproducibility.tex", "reuse seed sets from estimator development"),
    ("B4-19: the withdrawn form stays out: p_T<\\SI{4.5}{GeV/c}", "sec2_datasets.tex", "p_T<\\SI{4.5}{GeV/c}"),
    ("B4-20: the withdrawn form stays out: events overlapping detector dead time", "sec2_datasets.tex", "events overlapping detector dead time"),
    ("B4-21: the withdrawn form stays out: For the 100 flux universes, they incorporate", "records_noteapp_statmethods.tex", "For the 100 flux universes, they incorporate"),
    ("B4-9b: the withdrawn form stays out: Descriptive comparison at a common statistical scale, "
     "because no common criterion was set in advance", "records_noteapp_statmethods.tex", "Descriptive comparison at a common statistical scale, because no common criterion was set in "
     "advance"),
    ("B4-14: the withdrawn form stays out: subtract the exposure-weighted mean of the three ratios", "records_noteapp_statmethods.tex", "subtract the exposure-weighted mean of the three ratios"),
    ("B4-15: the withdrawn form stays out: must shift the result by at most twice the last measured "
     "refinement change", "records_noteapp_statmethods.tex", "must shift the result by at most twice the last measured refinement change"),
)


def audit4_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = a4()
    out = []
    for lab, f, sent, fact in AUDIT4_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = fact(d, sources)
        except (KeyError, TypeError, ValueError, IndexError) as e:
            good = False
            print(f"  audit 4 record error in {lab!r}: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    out += [absent_row(lab, f, phrase, sources) for lab, f, phrase in AUDIT4_ABSENT]
    return out


# Claims-audit batch 5 (FINAL-B5.md sha256 d17ce1b5, delta read agy gemini-4-hydrogen-xhigh + codex-school
# gpt-6.2-sol, reads-20261202/b5-read/): the s5e criteria were frozen (K1 before any candidate run; A1-A3,
# amendment 3), the assessment is A_FAIL on A3, and RE-1's sigma_stat sets the flag rule's per-bin threshold.
# The pins join A4_PINS, so a4() loads them; the s5e receipts are read here.
A4_PINS.update({
    "B5-1": (
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 57, "`R`'s development exit required K1 to pass and the departures not to worsen."),
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 58, 'frozen before any candidate run.'),
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 67, '| K1 nominal closure, 20 background-inclusive | **PASS**: max \\|t\\| 2.18, none beyond 3.6. B0 on the same seeds FAILS'),
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 77, '| criterion (frozen, amendment 3) | result | verdict |'),
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 79, '| A1: C3 on 40 fresh nominal background-inclusive experiments | max \\|t\\| 2.69, none beyond 3.6;'),
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 87, '**Verdict: A_FAIL** (A3).'),
    ),
    "B5-2": (
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 77, '| criterion (frozen, amendment 3) | result | verdict |'),
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 81, 'A3: stability'),
        ("docs/orchestration/OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md", 87, '**Verdict: A_FAIL** (A3).'),
        ("KNOWN_ISSUES.md", 65, "`R` is not adopted: its assessment failed on the estimator's numerical floor"),
    ),
    "B5-3": (
        ("docs/orchestration/state/2d-closeout/stageF/methods/re1/RE1-REPORT-2.md", 141, 'σ_stat: `sqrt(diag(stat))` of the S5 production covariance `6689d2fc'),
        ("docs/orchestration/state/2d-closeout/stageF/methods/re1/RE1-REPORT-2.md", 149, "The rule is: FLAG if any cell's mean arm difference exceeds 1 σ_stat, or the integrated difference exceeds 0.5 %."),
        ("docs/orchestration/state/2d-closeout/stageF/methods/re1/RE1-REPORT-2.md", 176, 'The FLAG rule uses σ_stat as declared.'),
    ),
})
A4_PINS["B5-1b"] = A4_PINS["B5-1"]
A5_RECEIPTS = ("docs/orchestration/state/s5e/cand/assess_receipt.json", "docs/orchestration/state/s5e/cand/dev_receipt.json")


def _a5_json(d: dict, i: int) -> dict:
    p = A5_RECEIPTS[i]
    if p not in d:
        d[p] = json.loads((HERE.parents[1] / p).read_text())
    return d[p]


def _a5_assess(d: dict) -> bool:
    """s5e: the fresh assessment is A_FAIL with 40 nominal experiments, and K1's B0 reference fails on the same seeds."""
    a, k = _a5_json(d, 0), _a5_json(d, 1)
    return a["verdict"] == "A_FAIL" and a["points"]["nominal"]["n"] == 40 and k["K1"]["B0_criterion"]["pass"] is False


def _a5_pull(d: dict) -> bool:
    """B5-1b: the printed pooled pull width 1.02 is assess_receipt.json A2.pooled_pull_sd at .2f."""
    return f"{_a5_json(d, 0)['A2']['pooled_pull_sd']:.2f}" == "1.02"


AUDIT5_CLAIMS = (
    ("B5-1 sec3_strategy: OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:57; "
     "OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:58; "
     "OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:67; "
     "OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:77; "
     "OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:79; "
     "OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:87",
     "records_r11_trim.tex",
     "The nominal closure criterion was set in advance for the paired development check of both "
     "refinements and for the fresh assessment of the sixteen-cell estimator. The overall assessment "
     "failed on numerical stability on data (the records companion~\\cite{NoteRecords2026}, Validation-test inventory).",
     lambda d, s: _a4_pins(d, "B5-1") and _a5_assess(d)),
    ("B5-1b appA_methods: OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:57; "
     "OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:58; "
     "OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:67; "
     "OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:77; "
     "OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:79; "
     "OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:87",
     "records_noteapp_statmethods.tex",
     "Prespecified nominal closure criterion for both refinements in paired development and for the "
     "sixteen-cell estimator in its fresh assessment & Negative weights reduce the high-$W$ bias. The "
     "sixteen-cell estimator passes nominal closure with a pooled pull width of 1.02. The overall "
     "assessment fails on numerical stability on data.",
     lambda d, s: _a4_pins(d, "B5-1b") and _a5_assess(d) and _a5_pull(d)),
    # Retired 2026-12-10 (Joseph, App. A round 1; DECISION-20261210-joseph-appA-round1.md): Table 5 became a short
    # paragraph of post-comparison changes, so its rows for B5-2 no longer print. The records keep each claim.
    ("B5-3 sec3_strategy: RE1-REPORT-2.md:141; RE1-REPORT-2.md:149; RE1-REPORT-2.md:176",
     "records_r11_trim.tex",
     "Here $\\sigma_{\\mathrm{stat}}$ is from the purity-based statistical covariance and sets the "
     "per-bin threshold of the flag rule set in advance.",
     lambda d, s: _a4_pins(d, "B5-3")),
    ("#3 main_records: the Part I section map (numbers by \\ref; the map itself is checked against both builds by "
     "check_note_records.py records-map --check-aux in build_all.sh)",
     "main_records.tex",
     "Part~I follows the note section by section: Sections~\\ref{recsec:intro}--\\ref{recsec:limitations} hold detail for the note's Sections~\\ref{sec:part-intro}--\\ref{sec:discussion-and-conclusions}, Section~\\ref{recsec:negweight} for its Section~\\ref{app:negative-weight-background}, and Section~\\ref{recsec:repro} for its Appendix~\\ref{app:reproducibility}. Sections~\\ref{recsec:methods} and~\\ref{recsec:supplementary} hold detail on the statistical methods and the detector response, and Part~III gives the note's former statistical-methods and supplementary appendices in full as Sections~\\ref{app:statistical-methods} and~\\ref{app:supplementary-results}.",
     lambda d, s: not re.search(r"(?:Sections?|Appendix|Appendices)[~ ](?!\\ref)[0-9A-Z]",
                                text("main_records.tex", s).split("Part~I follows the note", 1)[-1].split(". Part~II", 1)[0])),
)
AUDIT5_ABSENT = (
    ("B5-1: the withdrawn form stays out: The comparison is descriptive because no common criterion "
     "was set in advance", "sec3_strategy.tex", "The comparison is descriptive because no common criterion was set in advance"),
    ("B5-1b: the withdrawn form stays out: Descriptive, with no common prespecified criterion", "records_noteapp_statmethods.tex", "Descriptive, with no common prespecified criterion"),
    ("B5-2: the withdrawn form stays out: Descriptive because no common criterion was set in advance.", "appD_reproducibility.tex", "Descriptive because no common criterion was set in advance."),
    ("B5-3: the withdrawn form stays out: serves as a common reference scale for the descriptive "
     "comparison", "sec3_strategy.tex", "serves as a common reference scale for the descriptive comparison"),
)


def audit5_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = a4()
    out = []
    for lab, f, sent, fact in AUDIT5_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = fact(d, sources)
        except (KeyError, TypeError, ValueError, IndexError, OSError) as e:
            good = False
            print(f"  audit 5 record error in {lab!r}: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    out += [absent_row(lab, f, phrase, sources) for lab, f, phrase in AUDIT5_ABSENT]
    return out


# The Sec. 6.2 literature passage (FINAL-LIT-SENTENCE.md sha256 11cfdae2, read by Grok and codex-school2, 2026-12-04).
# It cites external papers, so the row binds what can drift: the passage text, its Search line naming the commit that
# holds the read records, and each new bib entry's DOI as checked against its INSPIRE record by arXiv number.
LIT_RECORDS = "docs/orchestration/state/note-readability-20261204/lit-reads"
LIT_SEARCH_SHA = "9de5910fb6ad"  # the commit that added LIT_RECORDS
LIT_DOIS = {  # texkey -> (arXiv number, DOI), from INSPIRE's records, 2026-12-04
    "T2K:2020jav": ("2004.05434", "10.1103/PhysRevD.101.112004"),
    "MicroBooNE:2021sfa": ("2110.14023", "10.1103/PhysRevLett.128.151801"),
    "NOvA:2024zmr": ("2410.05526", "10.1103/PhysRevD.111.052009"),
    "T2K:2025kdk": ("2503.06843", "10.1103/wcn1-4tyl"),
}
LIT_TITLES = {  # texkey -> title, converted from the APS (PRD) title in its INSPIRE record, fetched 2026-12-04
    "NOvA:2024zmr": 'Measurement of $d^{2}\\sigma/d|\\vec{q}|dE_{\\mathrm{avail}}$ in charged current $\\nu_{\\mu}$-nucleus interactions at $\\langle E_{\\nu}\\rangle=1.86\\,\\mathrm{GeV}$ using the NOvA Near Detector',
}
LIT_OVERRIDE = None  # the self-test plants an altered bib or record state here
_LIT_TEXT = ("Several recent accelerator neutrino cross-section measurements check their extraction methods with simulated data from alternative generators or modified simulations~\\cite{MINERvA:2021owq,MINERvA:2022incl,T2K:2020jav,MicroBooNE:2021sfa,NOvA:2024zmr}. The closest checks we found compare an extracted result with the known truth~\\cite{T2K:2020jav,MicroBooNE:2021sfa}, or compare simulated repetitions of a measurement with the errors from the fit~\\cite{T2K:2025kdk}. We also count how often the joint uncertainty region contains the true cross section across repeated pseudo-experiments at two alternative generator tunes (Secs.~\\ref{sec:summed-closure} to~\\ref{sec:5d}), a check we did not find in the measurements we examined.")


def lit() -> dict:
    if LIT_OVERRIDE is not None:
        return LIT_OVERRIDE
    root = HERE.parents[1]
    return {"bib": (HERE / "technote.bib").read_text(),
            "records": sorted(p.relative_to(root / LIT_RECORDS).as_posix() for p in (root / LIT_RECORDS).rglob("*.txt"))}


def _lit_fact(d: dict, s: dict) -> bool:
    """Each new entry occurs once with its arXiv number and INSPIRE DOI, and with its LIT_TITLES title; the read
    records are committed; and the passage's raw source carries the Search line ending in the records' commit."""
    for key, (eprint, doi) in LIT_DOIS.items():
        ent = re.findall(r"@article\{" + re.escape(key) + r",(.*?)\n\}", d["bib"], re.S)
        if len(ent) != 1 or f'eprint = "{eprint}"' not in ent[0] or f'doi = "{doi}"' not in ent[0]:
            return False
        if key in LIT_TITLES and 'title = "{' + LIT_TITLES[key] + '}"' not in ent[0]:
            return False
    need = {"lit-coverage/SUMMARY.txt", "lit-sentence/FINAL-LIT-SENTENCE.txt", "lit-sentence/grok/out.txt",
            "lit-sentence/codex2/out.txt", "lit-coverage/grok/out.txt", "lit-coverage/codex2/out.txt"}
    raw = s["sec6_conclusions.tex"]
    search = [ln for ln in raw.split("\n") if ln.startswith("% Search: coverage; containment; held-out generator")]
    return need <= set(d["records"]) and len(search) == 1 and search[0].endswith(f"@ {LIT_SEARCH_SHA}")


LIT_CLAIMS = (
    ("LIT Sec. 6: the literature passage, its Search line @ the read records' commit, and the four new bib entries' "
     "INSPIRE DOIs", "sec6_conclusions.tex", _LIT_TEXT, lambda d, s: _lit_fact(d, s)),
)


# Follow-ups to the 2026-12-04 Grok citation check of note/v1 (director-approved wording). B3-2b and B3-2c extend
# B3-2: where in pT the Tune v1 deficit lies and that both unfolded results share the excess, from
# tunev1-integral/pt_profile.py. ASC-1 and ASC-2 bind the comparison with the low-recoil measurement to its producer
# (nd-unfolding/compare_ascencio_fullcov.py), the published supplement's q3 bins, and RE-1's configuration (e) values.
# ASC-3 (the director's ruling of 2026-12-06, Joseph's CHOICE C short form via r5) binds the definition qualifier: the
# reference's open species list (EAVAIL_DEFINITION.md:55), the L7 disclosure (CLAIMS-20261005:123), and Eq. (1)'s
# closed four-term sum with the 139.57 MeV charged-pion constant (135 until 2026-12-22), read from the note itself. The pins are line-cited
# quotes, not sha pins, so the two living documents stay editable.
PTPROF_JSON = "note-audit-20261202/tunev1-integral/out/pt_profile.json"
PTPROF_SHA = "df487f87a951f2d891d72d5bd6d35ba42e1e7aef93c94c16f42ecc8dc0f77c67"
ASC_PY = "nd-unfolding/compare_ascencio_fullcov.py"
ASC_SUPP = "3d-unfolding/genie/ascencio_2110.13372_supplemental.txt"
ASC_RE1 = "docs/orchestration/state/2d-closeout/stageF/methods/re1/RE1-REPORT-2.md"
ASC_PINS = (  # (path, first cited line, quoted text, whitespace collapsed)
    (ASC_PY, 12, "phase space theta<20deg, 1.5<p_mu<20 GeV, q3<1.2 GeV."),
    (ASC_PY, 17, "q3 super-bins {0-0.2, 0.2-0.4, 0.4-0.6, 0.6-1.2} (exact merges of both sides);"),
    (ASC_PY, 53, "PZ_MU_MAX = 20.0 # their muon momentum cut (GeV); our pz edge aligns exactly"),
    (ASC_RE1, 342, "| 9.2 % and 6.3 % above Ascencio (`:493`) | `--only ascencio` | 9.2, 6.3 | yes | 9.2, 6.0 | **6.0** |"),
)
ASC_DEF = "docs/EAVAIL_DEFINITION.md"
ASC_CLAIMS = "docs/publication/CLAIMS-20261005-claim-to-evidence.md"
ASC_DEF_PINS = (  # (path, cited line, quoted text, whitespace collapsed)
    (ASC_DEF, 55, '| species list | **CLOSED** — five species | **OPEN** — "any other final state particles except neutrons" |'),
    (ASC_CLAIMS, 123, "| L7 / Ascencio | **Disclosure added.** The two analyses define true E_avail differently."),
)
CITE_OVERRIDE = None  # the self-test plants an altered record state here


def cite_records() -> dict:
    """The pinned pt_profile JSON (empty unless its sha, PASS and every input sha hold), the producer and RE-1 files
    by line, and the supplement's q3 bins."""
    if CITE_OVERRIDE is not None:
        return CITE_OVERRIDE
    root = HERE.parents[1]
    raw = (STATE / PTPROF_JSON).read_bytes()
    ptp = {}
    if hashlib.sha256(raw).hexdigest() == PTPROF_SHA:
        r = json.loads(raw)
        if r["reading"] == "PASS" and all(hashlib.sha256((root / v["path"]).read_bytes()).hexdigest() == v["sha256"]
                                          for v in r["inputs"].values()):
            ptp = r
    lines = {p: (root / p).read_text().split("\n") for p in (ASC_PY, ASC_RE1, ASC_DEF, ASC_CLAIMS)}
    supp = re.findall(r"q3:\s*\[([\d.]+)\s*-\s*([\d.]+)\)", (root / ASC_SUPP).read_text())
    return {"ptp": ptp, "lines": lines, "q3_bins": sorted({(float(a), float(b)) for a, b in supp})}


def _ptp_deficit(r: dict) -> bool:
    """About 70% of the deficit at 0.55 <= pT < 1.25 GeV/c, from the peak bin's low edge to the upper edge of the bin
    with the largest share; Tune v1 above the data below 0.15 GeV/c and below it from there up; the profile's total
    is B3-2's bound ratio."""
    if not r:
        return False
    lo, hi = r["range"]
    return ((lo, hi) == (0.55, 1.25) and r["peak_bin"][0] == lo and r["largest_share_bin"][1] == hi
            and round(100 * r["range_share"]["share"]) == 70 and r["low_edge"] == 0.15
            and all(p["tune_over_data"] > 1 for p in r["profile"] if p["pt_hi"] <= 0.15)
            and all(p["tune_over_data"] < 1 for p in r["profile"] if p["pt_lo"] >= 0.15)
            and r["total_tune_over_data"] == tunev1_ratio())


def _ptp_same(r: dict) -> bool:
    """In that range OmniFold/published is within [0.99, 1.02] in every bin, and the two results' shares of the
    excess over Tune v1 differ by less than 0.03."""
    if not r:
        return False
    lo, hi = r["range"]
    inr = [u for u in r["unfolded_vs_tune"] if u["pt_lo"] >= lo - 1e-9 and u["pt_hi"] <= hi + 1e-9]
    e = r["excess_share_in_range"]
    return (len(inr) == 4 and all(0.99 <= u["omnifold_over_published"] <= 1.02 for u in inr)
            and abs(e["omnifold_share_in_range"] - e["published_share_in_range"]) < 0.03)


def _asc_pins(d: dict) -> bool:
    for p, line, quote in ASC_PINS:
        got = re.sub(r"\s+", " ", " ".join(d["lines"][p][line - 1:line + 1])).strip()
        if re.sub(r"\s+", " ", quote) not in got:
            return False
    return True


def _asc_numbers(d: dict) -> bool:
    """RE-1's configuration (e) values are the printed 9.2 and 6.0, on the producer's super-bins [0.4,0.6), [0.6,1.2)."""
    return _asc_pins(d) and (0.4, 0.6) in d["q3_bins"]


def _asc_merge(d: dict) -> bool:
    """The supplement has exactly two q3 bins inside [0.6, 1.2), and the producer's muon cut is pz < 20 for their
    p_mu < 20."""
    inside = [b for b in d["q3_bins"] if b[0] >= 0.6 and b[1] <= 1.2]
    return _asc_pins(d) and inside == [(0.6, 0.9), (0.9, 1.2)]


def _asc_defs(d: dict, s: dict) -> bool:
    """The reference's species list is open and the L7 disclosure says the definitions differ (line-cited), and Eq. (1)
    is a closed sum of exactly four terms (protons, charged pions with the 139.57 MeV constant, neutral pions, photons)."""
    for p, line, quote in ASC_DEF_PINS:
        if re.sub(r"\s+", " ", quote) not in re.sub(r"\s+", " ", d["lines"][p][line - 1]):
            return False
    t = text("sec2_datasets.tex", s)
    i, j = t.find("E_{\\mathrm{avail}}^{\\mathrm{true}}"), t.find("\\label{eq:available-energy-true}")
    if i < 0 or j < i:
        return False
    eq = t[i:j]
    return (eq.count("\\sum") == 4 and "\\sum_{\\pi^\\pm}(E_{\\pi^\\pm}-139.57\\,\\mathrm{MeV})" in eq
            and all(k in eq for k in ("\\sum_p (E_p-938.27\\,\\mathrm{MeV})", "\\sum_{\\pi^0} E_{\\pi^0}",
                                      "\\sum_\\gamma E_\\gamma")))


CITE_CLAIMS = (
    ("B3-2b: about 70% of the Tune v1 deficit lies at 0.55 <= pT < 1.25 GeV/c, from the peak up; Tune v1 above the "
     "data below 0.15 GeV/c (tunev1-integral/pt_profile.py)", "records_r13_sec5.tex", 'About $70\\%$ of the deficit lies at $0.55\\le p_T<\\SI{1.25}{GeV/c}$, from the peak of the $p_T$ spectrum upward, and the prediction exceeds the data below $p_T=\\SI{0.15}{GeV/c}$.',
     lambda d, s: _ptp_deficit(d["ptp"])),
    ("B3-2c: both unfolded results share the excess over Tune v1 in that range (OmniFold/published in [0.99, 1.02] "
     "per bin; excess shares within 0.03)", "records_r13_sec5.tex", 'The two unfolded results show the same excess over that prediction in this $p_T$ range.',
     lambda d, s: _ptp_same(d["ptp"])),
    ("ASC-1: 9.2% and 6.0% above the low-recoil measurement on the producer's merged grid (compare_ascencio_fullcov.py"
     ":17-18; RE1-REPORT-2.md:342)", "records_r13_sec5.tex", 'On a common grid built from the bins of the MINERvA low-recoil measurement~\\cite{MINERvA:2022incl}, the 4D central values are $9.2\\%$ and $6.0\\%$ above the values from Ref.~\\cite{MINERvA:2022incl} in the $q_3$ intervals $[0.4,0.6)$ and $[0.6,1.2)~\\mathrm{GeV}/c$, respectively, for $E_{\\mathrm{avail}}<0.4~\\mathrm{GeV}$.',
     lambda d, s: _asc_numbers(d)),
    ("ASC-2: [0.6,1.2) merges two of the supplement's q3 bins; pz < 20 stands in for its muon-momentum cut "
     "(compare_ascencio_fullcov.py:11-12, :53)", "records_r13_sec5.tex", 'The interval $[0.6,1.2)$ merges two of its $q_3$ bins, and our cut $p_\\parallel<20~\\mathrm{GeV}/c$ stands in for its muon-momentum cut.',
     lambda d, s: _asc_merge(d)),
    ("ASC-3: the two analyses define true E_avail differently (EAVAIL_DEFINITION.md:55, the open species list; "
     "CLAIMS-20261005-claim-to-evidence.md:123, L7; Eq. (1)'s closed four-term sum)", "records_r13_sec5.tex",
     "Our analysis and Ref.~\\cite{MINERvA:2022incl} use different definitions of true $E_{\\mathrm{avail}}$.",
     _asc_defs),
)


def cite_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = cite_records()
    out = []
    for lab, f, sent, fact in CITE_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = fact(d, sources)
        except (KeyError, TypeError, ValueError, IndexError, OSError) as e:
            good = False
            print(f"  CITE record error: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    return out


# Batch R7 (Joseph's Sec. 6 notes, 2026-12-04, drafted by rewrite-helper, read by codex-school2 and Grok; record
# reads-20261204/r7-sec6-joseph/FINAL-R7-SEC6.md). S-1 and S-1b read the figure's values file (GENRESID, pinned above):
# |g - f| / sigma_rep per high-pT cell. S-3 and S-5 read Tier 3's substitution readout (the file make_values_fived16.py
# pins as "t3"): rho at split 991000 at each arm's last iteration, its TR-1/TR-2 classes and its labels.
T3_REL = "measurement-paper/5d-community-20261024/fd/tier3-20261110/run-20261121/cluster/read/readout.json"
T3_SHA = "b0362c387ec3d8fd48616abe5dcf589407fd007b62214d6297b47418d1a9ecce"
T3_TRUTHS = ("A7_gibuu", "q3")
T3_ARMS = ("B0", "MU", "MW", "MO", "SO", "OP")
R7_T3_OVERRIDE = None  # the self-test plants an altered readout here
R7_GONE = (  # (file, the sentence or phrase R7 replaced), each found 0 times in text()
    ("sec3_strategy.tex", "so the comparison is descriptive"),
    ("sec4_closure.tex", "so the comparison is descriptive"),
    ("sec5_xsec.tex", "so the comparison is descriptive"),
    ("sec2_datasets.tex", "descriptive shape comparisons"),
    ("sec3_strategy.tex", "descriptive shape comparisons"),
    ("sec2_datasets.tex", "Descriptive comparison with generator predictions"),
    ("sec3_strategy.tex", "Descriptive comparison with generator predictions"),
    ("sec2_datasets.tex", "descriptively, since no 3D covariance is reported"),
    ("sec3_strategy.tex", "descriptively, since no 3D covariance is reported"),
    ("sec4_closure.tex", "descriptively, since no 3D covariance is reported"),
    ("sec5_xsec.tex", "descriptively, since no 3D covariance is reported"),
    ("sec2_datasets.tex", "Descriptive comparisons of the cell integrals"),
    ("sec3_strategy.tex", "Descriptive comparisons of the cell integrals"),
    ("sec4_closure.tex", "Descriptive comparisons of the cell integrals"),
    ("sec5_xsec.tex", "Descriptive comparisons of the cell integrals"),
    ("sec6_conclusions.tex", "in several by less than the reported uncertainty"),
    ("sec6_conclusions.tex", "Adding an observable need not add detector information."),
    ("sec6_conclusions.tex", "consistent with a limit set by the weights of the missed events"),
    ("sec6_conclusions.tex", "Coarsening the grid leaves appreciable prior dependence."),
    ("sec6_conclusions.tex", "require independent checks"),
    ("sec6_conclusions.tex", "This transfer is not yet validated."),
)


@functools.lru_cache(maxsize=1)
def _t3_load() -> dict | None:
    raw = (STATE / T3_REL).read_bytes()
    if hashlib.sha256(raw).hexdigest() != T3_SHA:
        return None
    r = json.loads(raw)
    g = r["readings"]
    return {"rho": {f"{a}/{T}": r["table"][f"{a}/{T}/s991000"]["per_k"][-1]["rho"] for a in T3_ARMS for T in T3_TRUTHS},
            "TR-1": g["TR-1"], "TR-2": g["TR-2"], "labels": {T: g["labels"][T] for T in T3_TRUTHS},
            "bars": g["floor"]["bars"], "verdict": r["verdict"]}


def t3_record() -> dict | None:
    """Tier 3's readout reduced to what R7's rows read (None unless its sha holds). Callers must not mutate it."""
    return R7_T3_OVERRIDE if R7_T3_OVERRIDE is not None else _t3_load()


def _r7_ratios() -> dict | None:
    d = genresid_record()
    if d is None or d["covariance"] != "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e":
        return None
    sig = d["relative_sigma_reported_pct"]
    ser = {x["name"]: x["residual_pct"] for x in d["series"]}
    return {p: {c: abs(ser[p][c]) / sig[c] for c in HIGH_PT_CELLS} for p in HYDROCARBON}


def _r7_twice() -> bool:
    """R08 and R14 are the high-pT cells, and the only ones, where all three predictions differ by more than 2 sigma."""
    m = _r7_ratios()
    return m is not None and {c for c in HIGH_PT_CELLS if all(m[p][c] > 2 for p in HYDROCARBON)} == {"R08", "R14"}


def _r7_several() -> bool:
    """At least three high-pT cells below 1 sigma for each GENIE prediction, and the twice-sigma pair."""
    m = _r7_ratios()
    return (m is not None and all(sum(m[p][c] < 1 for c in HIGH_PT_CELLS) >= 3 for p in ("genie_cv", "genie_mec"))
            and _r7_twice())


def _r7_validity(s: dict[str, str]) -> bool:
    """The last paragraph of sec:result-uses states, after the sixteen-cell paragraph, that the covariances give no calibrated
    significance (2026-12-23; before, the sixteen-cell paragraph said it of its own covariance)."""
    t = text("sec5_xsec.tex", s)
    i, j = t.find("\\label{sec:result-uses}"), t.find("\\label{sec:sixteen-cell-refold}")
    k = t.find("\\label{sec:sixteen-cell-refold}")
    return t.count("\\label{sec:result-uses}") == 1 and t.count(Q10_NOSIG) == 1 and 0 <= i and Q10_NOSIG in t[i:i + 900] and k >= 0


def _r7_hybrid() -> bool:
    """At the GiBUU hybrid, the missed-event arm (MO) alone lowers the limit, to within a tenth of the shift that
    every event's true weight (OP) recovers."""
    d = t3_record()
    if d is None:
        return False
    r, A = d["rho"], "A7_gibuu"
    return (d["TR-1"][A] == {"MU": "no effect", "MW": "no effect", "MO": "lowers the limit", "SO": "no effect"}
            and r[f"OP/{A}"] < r[f"B0/{A}"] and r[f"B0/{A}"] - r[f"MO/{A}"] > d["bars"]["MO"]
            and abs(r[f"MO/{A}"] - r[f"OP/{A}"]) < 0.1 * (r[f"B0/{A}"] - r[f"OP/{A}"]))


def _r7_tilt() -> bool:
    """At the q3 tilt, every event's true weight lowers rho but leaves it above the arm's threshold, and step 2 does
    not carry the truth."""
    d = t3_record()
    if d is None:
        return False
    r, Q = d["rho"], "q3"
    return (d["TR-2"][Q] == "step 2 does not carry the truth"
            and d["bars"]["OP"] < r[f"OP/{Q}"] < r[f"B0/{Q}"])


def _r7_mechanisms(s: dict[str, str]) -> bool:
    d = t3_record()
    return (d is not None and "consistent with a limit set at the misses" in d["labels"]["A7_gibuu"]
            and "consistent with a limit set by step 2's representation" in d["labels"]["q3"]
            and "These substitutions locate the losses in simulation and are consistent with those two mechanisms, but they do not prove them." in text("records_r12_sec4.tex", s))


def _r7_coarse(s: dict[str, str]) -> bool:
    t = text("records_noteapp_supplementary.tex", s)
    return ("Coarsening the reporting grid leaves substantial dependence on the starting model." in t
            and "including the \\fvval{h2-nsupported} supported joint boxes used to define the sixteen cells." in t)


def _met_readings() -> dict | None:
    """The missed-event transfer test at 139.57 MeV (bias-plan's read), recounted from its readings: {(arm, quantity): {(truth, cell): reading}}.
    None unless every reading's verdict follows from its value and error bar against the 1% limit, for four truths and the sixteen regions."""
    A = v2rec("missed")["part_a"]
    out: dict = {}
    for r in A["readings"]:
        x, h = abs(r["x"]), r["h"]
        if r["verdict"] != ("works" if x + h < 1 else "doesn't" if x - h > 1 else "can't tell"):
            return None
        out.setdefault((r["arm"], r["quantity"]), {})[r["truth"], r["cell"]] = r
    full = {(t, c) for t in ("gibuu", "q3", "nuwro", "genie_mec") for c in CELLS16}
    if set(out) != {("OD", "whole"), ("B0", "transfer")} or any(set(v) != full for v in out.values()) or len(A["readings"]) != 128:
        return None
    return out


def _r7_transfer(s: dict[str, str]) -> bool:
    """Sec. 3.1's three results of the missed-event test. With exact weights for the matched events (OD), 3 of the 64 readings are
    beyond 1%, the largest 2.1%, and 3 can't tell; in the unfolding as used (B0), what the transfer adds at the last iteration is within 1% in all 64."""
    r = _met_readings()
    if r is None or v2rec("missed")["part_a"]["verdict"] != "doesn't" or v2rec("missed")["part_a"]["nominal_control"]["failed"]:
        return False
    od, b0 = list(r["OD", "whole"].values()), list(r["B0", "transfer"].values())
    n = lambda v: sum(x["verdict"] == v for x in od)
    return ((len(od), n("doesn't"), n("can't tell")) == (64, 3, 3) and f"{max(abs(x['x']) for x in od):.1f}" == "2.1" and f"{max(abs(x['x']) for x in b0):.2f}" == "0.59"
            and all(x["verdict"] == "works" for x in b0))


def _r7_extrapolation(s: dict[str, str]) -> bool:
    """Missed events in fine bins with fewer than 20 selected events: their whole error is under 0.1% of each region's cross section, at the four
    truths, in every iteration, in the unfolding as used (B0) and with exact weights (OD)."""
    v = [x for x in v2rec("missed")["part_a"]["by_iteration"] if x["quantity"] == "unsupported" and x["arm"] in ("B0", "OD") and x["truth"] != "nominal"]
    full = {(a, t, i) for a in ("B0", "OD") for t in ("gibuu", "q3", "nuwro", "genie_mec") for i in range(1, 6)}
    return {(x["arm"], x["truth"], x["iteration"]) for x in v} == full and all(len(x["mean"]) == 16 and max(map(abs, x["mean"])) < 0.1 for x in v)


def _r7_assumption(s: dict[str, str]) -> bool:
    """The assumption costs less than 1% in each of the sixteen regions, over the 67 variations (part B)."""
    B = v2rec("missed")["part_b"]
    return (B["verdict"] == "works" and len(B["variations"]) == 67 and [r["cell"] for r in B["readings"]] == CELLS16
            and all(r["b"] + r["h"] < 1 and r["b_raw"] + r["h"] < 1 for r in B["readings"])
            and all(max(r["b"], r["b_raw"]) + r["h"] < 0.5 for r in B["readings"]))


def _r7_points(s: dict[str, str]) -> bool:
    """Sec. 6: the GiBUU hybrid's missed-event arm lowers the limit (Tier 3 MO). In the test's own GiBUU truth, the part inherited from
    the first classifier is more than half of the missed events' error (rms over the regions), and a perfect transfer removes less than half."""
    d, A = t3_record(), v2rec("missed")["part_a"]
    last = {x["quantity"]: x["mean"] for x in A["by_iteration"] if (x["arm"], x["truth"], x["iteration"]) == ("B0", "gibuu", 5)}
    rms = {k: (sum(y * y for y in v) / len(v)) ** 0.5 for k, v in last.items()}
    return (d is not None and d["TR-1"]["A7_gibuu"]["MO"] == "lowers the limit" and len(last["whole"]) == 16
            and rms["inherited"] > 0.5 * rms["whole"] and rms["inherited"] > 2 * rms["transfer"] and A["S"]["status"] == "read"
            and A["S"]["text"] == "a better transfer recovers less than half" and A["S"]["mean"] + A["S"]["half_width"] < 0.5
            and "This GiBUU truth is not the note's." in v2rec("missed")["notes"])


def _r7_wreco5(s: dict[str, str]) -> bool:
    """Re-bound 2026-12-07 (Joseph's Sec. 6 cut, 572eb136): Sec. 5's "These same inputs fix reconstructed W" names
    q_0^reco and the muon momentum; Eq. eq:transfer-mass-reco builds W^reco from exactly those (E_nu^reco = E_mu +
    q_0^reco, Q^2_reco from E_mu - p_par), and the _r7_wreco facts hold."""
    t = s["sec2_datasets.tex"]
    i, j = t.find("W^{\\mathrm{reco}} &="), t.find("\\label{eq:transfer-mass-reco}")
    k = t.find("E_\\nu^{\\mathrm{reco}} &= E_\\mu+q_0^{\\mathrm{reco}},")
    return _r7_wreco(s) and 0 <= k < i < j and "\\end{equation}" not in t[k:j] and "(E_\\mu-p_\\parallel)" in t[k:i]


def _r7_wreco(s: dict[str, str]) -> bool:
    """Eq. eq:transfer-mass-reco is the equation that builds reconstructed W from the other reconstructed inputs."""
    t = s["sec2_datasets.tex"]
    i, j = t.find("W^{\\mathrm{reco}} &="), t.find("\\label{eq:transfer-mass-reco}")
    return t.count("\\label{eq:transfer-mass-reco}") == 1 and 0 <= i < j and "\\end{equation}" not in t[i:j] and (
        "\\bar M q_0^{\\mathrm{reco}}-Q^2_{\\mathrm{reco}}" in t[i:j])


R7_CLAIMS = (
    ("R7-S1: below 1 sigma_rep in >= 3 high-pT cells for each GENIE prediction; above 2 sigma_rep for all three in "
     "R08 and R14 only (fived16_combined_values.json; Sec. 6 no longer prints it, the fived16-gen-descriptive copy)",
     "records_r13_sec5.tex", 'In several cells the difference is much smaller than the reported uncertainty. In cells R08 and R14 it is more than twice the per-cell uncertainty for all three.',
     lambda s: _r7_several()),
    ("R7-S1c: no comparison with the prior or a generator carries a calibrated significance (sec:result-uses, its last paragraph; for all "
     "three results since the shorter text, 2026-12-23)",
     "records_r20_sec1to6_202701.tex", "The covariances give no calibrated significance for comparisons with the prior or with generators.",
     _r7_validity),
    ("R7-S1b: above 2 sigma_rep for all three in R08 and R14 only (fived16_combined_values.json)",
     "records_r13_sec5.tex", 'In cells R08 and R14 it is more than twice the per-cell uncertainty for all three.',
     lambda s: _r7_twice()),
    ("R7-S2: Eq. transfer-mass-reco builds reconstructed W from the other reconstructed inputs (Sec. 5's copy since "
     "Joseph's Sec. 6 cut, 572eb136)", "records_r13_sec5.tex",
     'We combine the separate calorimetric energy-transfer estimate $q_0^{\\mathrm{reco}}$ with the muon momentum to estimate $q_3$, which distinguishes events with different momentum transfers at the same available energy. These same inputs fix reconstructed $W$. Estimating true $W$ relies on the simulated relationship between the measured inputs and the joint truth,',
     _r7_wreco5),
    ("R7-S3a: at the GiBUU hybrid the missed-event arm recovers about as much as every event's true weight (Tier 3 "
     "readout b0362c38, MO vs OP; the fived16-prr copy)", "records_r12_sec4.tex", 'At the GiBUU hybrid, giving the events that fail the selection their true weights lowers $\\rho$ about as much as giving every event its true weight.',
     lambda s: _r7_hybrid()),
    ("R7-S3b: at the q3 tilt every event's true weight recovers only part (Tier 3 readout b0362c38, OP vs B0; the "
     "fived16-prr copy)",
     "records_r12_sec4.tex", 'At the tilt, true weights for every event remove only part of the shortfall, and $\\rho$ stays well above zero, consistent with a limit set by the second, truth-level step.',
     lambda s: _r7_tilt()),
    ("R7-S3c: the two mechanisms, pointed to and not proved (Tier 3 labels; Sec. fived16-prr)", "records_r12_sec4.tex",
     "The two truths therefore point to different limits: the weights assigned to missed events, and the truth-level classifier's representation of a change in momentum transfer. These substitutions locate the losses in simulation and are consistent with those two mechanisms, but they do not prove them.",
     _r7_mechanisms),
    ("R7-S3d: coarser grids keep substantial dependence on the starting model, the sixteen cells' boxes included "
     "(app:bias-prior-stability, the records copy)", "records_noteapp_supplementary.tex", 'Coarsening the reporting grid leaves substantial dependence on the starting model. In a precision study with generator-sized departures, all three grids miss the $5\\%$ model-component and $75\\%$ recovery targets, including the \\fvval{h2-nsupported} supported joint boxes used to define the sixteen cells.',
     _r7_coarse),
    ("R7-S5: Sec. 3.1, the missed-event test in simulation: at most 2.1% in the last iteration, with exact weights; 0.59% as used, so the same bound holds "
     "(bias-plan's read, recounted)", "sec4_closure.tex",
     "In the last iteration, the regressor added an error of at most $2.1\\%$ of the cross section in any region, whether the first step's weights were learned or exact.",
     _r7_transfer),
    ("R7-S5b: Sec. 4.4 (Sec. 6 until 29 December 2026), the GiBUU hybrid points to the missed events (Tier 3 MO); most of their error is inherited from the first classifier "
     "(bias-plan's read, S)", "sec4_closure.tex",
     "For the GiBUU hybrid, doing this only for the missed events brings the result much closer to the truth. Passing weights from selected to missed events better would probably not be enough, though: in a test with a related GiBUU truth, most of the missed events' error is already in the selected events' weights, and a better transfer would remove less than half of it.", _r7_points),
    # appended (not inserted): the self-tests map the first rows by position
    ("R7-S5c: Sec. 3.1, the assumption on missed events costs less than 0.5% over the variations of the interaction model (bias-plan's read, "
     "part B)", "sec4_closure.tex",
     "The resulting error is less than $0.5\\%$ of the cross section in any of the sixteen regions, so the effect is small for the model variations we tried.",
     _r7_assumption),
    ("R7-S5d: Sec. 3.1, the error of missed events where the regressor has to extrapolate (bias-plan's read, fine bins with fewer than 20 selected "
     "events)", "sec4_closure.tex",
     "Where it has to extrapolate from very few selected events, the error from missed events was less than $0.1\\%$ of the cross section in any region.", _r7_extrapolation),
)


# IBUCOV (push 2, 2026-12-08; DECISION-20261208-joseph-ibucovf-into-v1-covfix-design-moves.md item 3): Secs. 4.1 and 6
# state a readout README's reading with its limits, in wording Joseph approved in the director-note session. Item 4 keeps
# the reading out of everything but the note's own text, so these rows pin sha256 digests instead of quoting: each note
# sentence (labels stripped, whitespace collapsed, split after a period) must occur exactly once by digest, and each of the
# README's two cleared sections ("The reading", "Comparability and limits"; whitespace collapsed) must match its digest.
# The sentence-to-section correspondence was reviewed by director-note and Joseph on 2026-12-08; the pins catch drift on
# either side. Nothing else under fd/ibu-coverage-f-20261128/ is read.
IBUCOV_README = ("measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/receipts/"
                 "readout-bulk-20261207T011607Z/README.md")
IBUCOV_SECTIONS = {"The reading": "34a82e6191959c02e4a2eafaa14c478d8a7078f0f5ab86a4f238a179cf1a84bc",
                   "Comparability and limits": "d8c1d28fcde5b937914fca8855211fc79fac8f9c22dfa871ee25b9b7b0651b36"}
# IBUCOV-4 re-pinned 2026-12-10: the IBU clause is scoped to the muon cross section and cites Sec. coverage-tunes only;
# the README's reading covers COV2D's joint criterion, and Sec. closure-interval-diagnostics shows no IBU coverage.
# The director approved the task; the wording goes to director-note.
# IBUCOV-1 and IBUCOV-4 re-pinned 2026-12-19 (sentence digests only; the README section pins are unchanged): Joseph's
# wording answer via desk (2026-12-19T10:25:56Z, "1 all 2 add 3 yes", relayed and verified by director-note). IBUCOV-1:
# Sec. 4.1's IBU sentence gains the value-free joint-criterion clause (E4). IBUCOV-4: Sec. 6's coverage clause reads
# "rarely or never cover the truth, with bias part of the cause" (A). Was 4d068beb... and e898fabf....
# IBUCOV-4 re-pinned 2026-12-22 (sentence digest only; the README section pins are unchanged): tier3-design's label for the
# five-observable coverage test, "run on the \SI{135}{MeV} version" (V2-GROUPD-1222). The IBU clause does not change.
# Was 70746da1....
# IBUCOV-4 re-pinned 2026-12-23 (sentence digests only; the README section pins are unchanged): tier3-design's new text for
# Sec. 6 (NOTE-SENTENCES-ADDITION-1.md, approved by the director) splits the coverage sentence into five. IBUCOV-4 keeps the
# IBU sentence, the only one the README's reading backs. IBUCOV-4a to 4d pin the other four, which the old digest covered:
# they say for which results bias is part of the cause, and that it is not shown for the summed result. Was 15a40593....
# IBUCOV-2 re-pinned 2026-12-08: 'uses the initial score without' → 'omits'; Joseph in the director-note session: 'yeah I mean this rule seems arbitrary' (director OK)
# IBUCOV-1 to -3 re-pinned 2026-12-24 (sentence digests only; the README section pins are unchanged): tier3-design's rewrite of
# Sec. 4, read by review. IBUCOV-1 is the sentence that the binned IBU fails too, IBUCOV-3 the one on what the test doesn't
# show. The old limits sentence is two now: IBUCOV-2 (run-period term, simulation) and IBUCOV-2b (the model term). Were
# 93c5517d..., 48fce289... and e70b7e9f....
# IBUCOV-1, -2 and -2b re-pinned and -2c added later on 2026-12-24 (sentence digests only; the README section pins are unchanged):
# tier3-design's correction of the same paragraph, which now names the score that decides. The director approved it, limitation-resolver
# confirmed the facts, review read the words. Were 9e3f9cbe..., c3c6e34e... and d79a81ef....
# IBUCOV-1 to -3 moved to App. A.5 later on 2026-12-24 (tier3-design's new order of Sec. 4; the director's yes). The sentences are the
# same except the first words of -2b, whose digest was 5966b6e2.... The README section pins are unchanged.
# All rows re-pinned 2027-01-01 (sentence digests only; the README section pins are unchanged): the shortened App. A.5 and Sec. 6, as on
# Overleaf at 06dee12d; tier3-design worded or checked each sentence. IBUCOV-2c is gone: whose IBU it is now stands in IBUCOV-1's
# sentence, which therefore has both README sections. IBUCOV-4a's sentence names the IBU too, so it has the reading section. 4e and 4f pin
# the two sentences of Sec. 6 that took the place of the old ones. The digests before stand in the main branch's history of this table.
IBUCOV_ROWS = (
    ("IBUCOV-1: App. A.5's sentence on whose IBU it is and how the IBU comparison comes out (pinned) and both README sections (pinned)",
     "appD_reproducibility.tex", "181bcec9cdb82a7d0101d3398d60b45a6f67038684b12ce7ba35d0db8f3f049c", ("The reading", "Comparability and limits")),
    ("IBUCOV-2: App. A.5's comparison-limits sentence (pinned) and the README's limits section (pinned)",
     "appD_reproducibility.tex", "c553544b6bee36c265588e12d9c203f562a4de8e932665fd6af682abc30a3435", ("Comparability and limits",)),
    ("IBUCOV-2b: App. A.5's sentence on which score is compared (pinned) and the README's limits section (pinned)",
     "appD_reproducibility.tex", "93467ab618c5996c9968a87f46b4b2891704fdcf4d3d60bd1710ee08ef375f32", ("Comparability and limits",)),
    ("IBUCOV-3: App. A.5's sentence on what the test doesn't show (pinned) and the README's reading section (pinned)",
     "appD_reproducibility.tex", "8809ec382124b311a6d1721ac44dcc6d359f58fb74b2cfb15e85a7a6d6813567", ("The reading",)),
    # 2026-12-23, Sec. 6 shortened: its sentences on the IBU comparison (was IBUCOV-4), on where bias is part of the cause
    # (was 4c) and on the cause for the summed result (was 4d) are gone; Sec. 4 still has the IBU comparison (IBUCOV-1). The
    # sentence on the version and the simulated sample (was 4b) is now part of the coverage sentence, 4a (was 48e79631...).
    ("IBUCOV-4a: Sec. 6's sentence on the coverage of joint regions (pinned) and the README's reading section (pinned)",
     "sec6_conclusions.tex", "fa09ceb9bc0b01e9a2bdd57521c1423fb2ed21238e3385ee61ac2edd1fee9945", ("The reading",)),
    # 2026-12-24: tier3-design's new sentences on the hadronic spectra (SENTENCES.md 9b3e5612, A10; the director's yes of the
    # same day) replace the sentence that their coverage has not been tested (was 4e, d8debab6...). 4f is new.
    ("IBUCOV-4e: Sec. 6's sentence on the coverage of single bins (pinned)",
     "sec6_conclusions.tex", "1bd23c718f6e0a1edfc5ae53a03adb14f019714a063a32946c49198d699c3563", ()),
    ("IBUCOV-4f: Sec. 6's sentence on the uncertainty scaling in the joint tests (pinned)",
     "sec6_conclusions.tex", "1ce57e2a77aa11eed4b4eda66fc1cd3bd116e88b61a213ae8fa950cce49390b6", ()),
)
IBUCOV_README_OVERRIDE = None


def _ibucov_sentence_digests(name: str, sources: dict[str, str]) -> list[str]:
    body = " ".join(re.sub(r"\\phantomsection|\\label\{[^}]*\}", " ", text(name, sources)).split())
    return [hashlib.sha256(s.encode()).hexdigest() for s in re.split(r"(?<=\.)\s+", body)]


def _ibucov_sections_ok(names: tuple[str, ...]) -> bool:
    t = IBUCOV_README_OVERRIDE if IBUCOV_README_OVERRIDE is not None else (STATE / IBUCOV_README).read_text()
    for n in names:
        if t.count("\n## " + n) != 1:
            return False
        i = t.find("\n## " + n)
        j = t.find("\n## ", i + 1)
        if hashlib.sha256(" ".join(t[i:j if j >= 0 else len(t)].split()).encode()).hexdigest() != IBUCOV_SECTIONS[n]:
            return False
    return True


def ibucov_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    out = []
    for lab, f, digest, secs in IBUCOV_ROWS:
        n = _ibucov_sentence_digests(f, sources).count(digest)
        try:
            good = _ibucov_sections_ok(secs)
        except OSError as e:
            good = False
            print(f"  IBUCOV record error: {type(e).__name__}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) by digest | README section(s) {good}"))
    return out


def r7_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    out = []
    for lab, f, sent, fact in R7_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = fact(sources)
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, OSError) as e:
            good = False
            print(f"  R7 record error: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    left = [(f, p) for f, p in R7_GONE if text(f, sources).count(p)]
    out.append(("R7-GONE: the replaced R7 wording is absent from the body", not left,
                f"{len(R7_GONE) - len(left)} of {len(R7_GONE)} absent" + (f"; found {left}" if left else "")))
    return out


def lit_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = lit()
    out = []
    for lab, f, sent, fact in LIT_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = fact(d, sources)
        except (KeyError, TypeError, ValueError, OSError) as e:
            good = False
            print(f"  LIT record error: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    return out


def primer_corner_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = capgap()
    out = []
    for lab, f, sent, fact in PRIMER_CORNER_CLAIMS:
        n = text(f, sources).count(sent)
        out.append((lab, n == 1 and fact(d, sources), f"sentence found {n} time(s) | record {fact(d, sources)}"))
    return out


READABILITY_CLAIMS = [
    ("cells: R00 and R01 hold most of the low-pT, low-p_par quadrant, about equally (f-R00..R03, Table 3 boxes)",
     "records_r13_sec5.tex", "At low $p_T$ and low $p_\\parallel$, it divides about equally between the low-recoil cell (R00) and "
     "the cell with high momentum transfer and high mass (R01).", _about_equal_pair),
    ("cells: R04 about five times the next cell of the low-pT, high-p_par quadrant (f-R04..R07)", "records_r13_sec5.tex",
     "the low-recoil cell (R04) has about five times the cross section of the next-largest cell.", _five_times),
    ("cells: R14 the largest and R07 the smallest of the sixteen; four cells per muon quadrant (f-R00..R15, Table 3 boxes)",
     "records_r13_sec5.tex", "range from $\\fvval{f-R07}$ (R07) to $\\fvval{f-R14}$ (R14) in units of $\\fvval{f-unit}\\,\\mathrm{cm}^2$ "
     "per nucleon. The largest cell, R14, has high momentum transfer and high hadronic mass at high $p_T$ and high "
     "$p_\\parallel$.", _r14_most),
    ("cells: the four low-stability cells are the three high-E_avail, low-q3, low-W cells and R15 (h2-lowstab-cells)",
     "records_r11_trim.tex", "Three cells select high available energy, low momentum transfer, and low hadronic mass. At high "
     "$p_T$ and high $p_\\parallel$, a fourth selects high available energy and low momentum transfer at any mass",
     _lowstab_selection),
    ("cells: Table 3's caption, all four select high E_avail and low q3 (h2-lowstab-cells)", "records_r11_trim.tex",
     "All four select high available energy and low momentum transfer. The first three also select low mass, and R15 spans "
     "the full mass interval.", _lowstab_selection),
    ("H2: one absorbed unsupported box and the other four omitted (h2-nabsorbed, h2-nunreported)", "sec2_datasets.tex",
     "the supported boxes and one unsupported box, absorbed into one of them, form sixteen supported regions,", _h2_words),
    ("H2: the other four unsupported boxes (h2-nunreported)", "records_r11_trim.tex",
     "The other four unsupported boxes are omitted and unreported.", _h2_words),
    ("rounding: fails both tolerances; stab-max is the A3 maximum (s5e assess_receipt A3, ens1-bar-median/max)",
     "records_r12_sec4.tex", "The sixteen-cell estimator fails both rounding-stability tolerances set before the test.",
     _rounding_fails),
    ("abstract: at most two 2D bins fail, each sixteen-cell mean bias within its sigma, the 2D joint never contains the "
     "truth, the sixteen-cell joint rarely does (cov2d-*-nflagged, f1-bsig-ceil, cov2d-*-joint, ll5d-njoint-*)", "main_note.tex",
     "At two held-out generator tunes, the uncertainties pass bin by bin: per-bin coverage falls short in only "
     "\\lrval{cov2d-g18-nflagged} or \\lrval{cov2d-ar23-nflagged} of the \\lrval{q-ncells} muon bins, and the sixteen "
     "cells' mean biases lie within their reported uncertainties. Jointly, they fail. Regions built with test-specific "
     "covariances contain the truth in none of \\lrval{cov2d-ntoys} pseudo-experiments for the muon-only result and in "
     "only \\fvval{ll5d-njoint-min} to \\fvval{ll5d-njoint-max} of \\fvval{ll5d-ntoys} for the sixteen cells.",
     _abstract_coverage),
    ("abstract: the four quadrant sums agree within |cr-QC-dpct|, the largest difference (cr-QA..QD-dpct)", "main_note.tex",
     "the sixteen cells agree with the muon-only result within $\\fpeval{round(abs(\\fvval{cr-QC-dpct}),1)}\\%$ in each of four "
     "muon-momentum regions.", _quadrant_max),
    ("IBU vs OmniFold on the held-out-tune toys: spread and MSE up to about 5% and 10% larger, |bias| somewhat smaller "
     "(mse_ibub.json, #1460; ibumse-sd-pct, ibumse-mse-pct)", "records_r11_trim.tex",
     "binned IBU at five or ten iterations has a median per-bin spread up to about \\lrval{ibumse-sd-pct}\\% larger than "
     "OmniFold's and a median mean squared error up to about \\lrval{ibumse-mse-pct}\\% larger, while its median absolute "
     "bias is somewhat smaller", _ibu_mse),
    ("high p_par: the excess in each run-period group, 1.60/1.40/1.53 (stat only), each >= 3 sigma above 1 (rp_readout.json "
     "item 2, #1468)", "records_noteapp_supplementary.tex",
     "The excess is present in each of the early, middle, and late run-period groups, with data-to-prediction ratios of "
     "1.60, 1.40, and 1.53 (statistical errors only), each at least 3$\\sigma$ above 1, so it is not confined to one run "
     "period.", _rp_groups),
    ("generators: every pooled high-pT margin negative for the three hydrocarbon predictions; >= 3 high-pT cells with one "
     "within 0.5 sigma_rep (fived16_combined_values.json)", "records_r13_sec5.tex",
     "All three lie below the unfolded integrals in every high-$p_T$ cell. In several cells the difference is much "
     "smaller than the reported uncertainty.", _highpt_margins),
    ("run period: the unfolded per-playlist step largest in 1L and 1M, smaller in 1G and 1N-1P, early within 2 sigma, "
     "early against the others' exposure-weighted mean (fd_rpd.json R1; FD-RPD-DECLARATION R1)", "records_r11_trim.tex",
     "It is largest in 1L and 1M, smaller in 1G and the late playlists, and consistent with zero in the early playlists. "
     "Each early playlist is compared with the exposure-weighted mean of the other early playlists, so each early value "
     "is a measured deviation, free to differ from zero.", _rpd_playlists),
    ("run period: the step compares double ratios of window-integrated yields (8-15 vs 1.5-8 GeV/c); the late group 5-6% "
     "above unity in both windows (G4 make_runperiod_figure.py ratio(), recomputed on its pinned inputs)", "records_r11_trim.tex",
     "The step compares the double ratio formed from yields integrated over 8--15~GeV/$c$ with that over 1.5--8~GeV/$c$, so "
     "it measures the change between these two windows. It is $+\\fvval{rp-pb-reco}\\%$ for "
     "the middle group and $+\\fvval{rp-pc-reco}\\%$ for the late group. The late group's double ratio is also 5--6\\% above "
     "unity in both windows.", _g4_windows),
    ("Fig. 5 caption: before unfolding, the step is largest in the middle run periods; the installed figure is the record's "
     "(fig5_values.json, runperiod_steps.pdf 9e9c0a1f; note-fig3b-recoonly-20261222)", "appD_reproducibility.tex",
     "The run-period step across $p_\\parallel=8$~GeV/$c$ is visible before unfolding and is largest in the middle run periods (1G, 1L, and 1M).", _fig5_caption),
    ("abstract: every pooled high-pT margin negative for the three hydrocarbon predictions; >= 3 high-pT cells within "
     "0.5 sigma_rep (fived16_combined_values.json, as Sec. 5.4)", "main_note.tex",
     "All three hydrocarbon generator predictions lie below the unfolded integrals in every high-$p_T$ cell, in several by "
     "less than the reported uncertainty.", _highpt_margins),
    # Re-bound 2026-12-23 (version 2, #2775): the caption's test at 139.57 MeV. The 135 MeV test's row is below, on its records copy.
    ("records r20 (until 31 December 2026 in Fig. 2) caption: at 139.57 MeV no cell in (b) beyond 3.6 standard errors, the largest offset 3.57 (closure139 153 quantities, result.json 1517766f, n = 40)", "records_r20_sec1to6_202701.tex",
     "No cell in (b) differs from zero by more than 3.6 standard errors of its mean, the limit in the first part of the nominal closure criterion; the largest offset is 3.57.", lambda s: _closure153_meets(s)),
    # Retired 2026-12-23 (version 2): Sec. 6 (F), the quadrant sums against the separate 2D result. The sentence is gone.
    # Re-bound 2026-12-24 (version 2, #2872): the W injection test at 139.57 MeV. The labels keep their old section numbers.
    ("Records r18, Sec. 4.3 (E2): W within its recovery criterion at 139.57 MeV, residual 0.179 of the injected feature against the limit 0.20, 0.179 to "
     "0.180 for five seeds (result_139.json.txt ad376d1a), and 0.180 at 135 MeV (closure_5d_w_bottom_line.json 5141558b)", "records_r18_sec3to6_20261228.tex",
     "For $W$ in 5D, tested at \\SI{139.57}{MeV}, the residual is 0.179 of the injected feature, within the limit of 0.20. Five seeds give 0.179 to "
     "0.180, and the same test at \\SI{135}{MeV} gave 0.180.", _w_recovery),
    # Retired 2026-12-25: "at both masses, it leaves the same residual" left Sec. 4 with the shorter paragraph (Joseph); the row above keeps both numbers.
    ("Records r18, Sec. 4.2 (W peak): the peak bin, raised by 23%, is 4.1% low with 4.6% allowed, its neighbors are 3.1% and 2.6% high, and its joint cells "
     "are 2.2% to 9.2% low, up to 9.4% with other seeds (result_139.json.txt ad376d1a)", "records_r18_sec3to6_20261228.tex",
     "In the peak bin, $W$ from 1.1 to $1.4~\\mathrm{GeV}$, the injection raised the spectrum by $23\\%$. The unfolded spectrum stays $4.1\\%$ below the truth there, "
     "with $4.6\\%$ allowed, and the bins on either side are $3.1\\%$ and $2.6\\%$ too high. Single joint cells can be further off. In the same $W$ bin, the "
     "$(E_{\\mathrm{avail}},W)$ cells stay $2.2\\%$ to $9.2\\%$ low, and up to $9.4\\%$ with other seeds. We set no limit for them.",
     _w_peak),
    ("Records r18, Sec. 6 (W peak): 4.1% low, 4.6% allowed, joint cells up to 9.4% low (result_139.json.txt ad376d1a)", "records_r18_sec3to6_20261228.tex",
     "In the five-axis $W$ injection test, the $W$ spectrum stayed $4.1\\%$ low in the "
     "peak bin, within the $4.6\\%$ allowed (Sec.~\\ref{sec:higher-dimensional-closure}). The joint $(E_{\\mathrm{avail}},W)$ cells there stayed up to $9.4\\%$ low, and no limit was "
     "set for them.", _w_peak),
    # Re-bound 2026-12-23 (version 2, #2768): the reported version's own nominal test. The words are tier3-design's and the
    # director's; the three printed numbers are read from the sentence and compared with the sixteen cells' record.
    ("Records (E3): at 139.57 MeV the sixteen cells meet the closure criterion, no mean residual beyond 3.6 standard errors, the "
     "largest 0.09% at 2.9 in R02 (closure139 result.json f6cda105, n = 40)", "records_noteapp_supplementary.tex",
     "The sixteen cells of the reported version, at \\SI{139.57}{MeV}, meet the closure criterion that we set in advance (no "
     "mean residual beyond 3.6 standard errors) with the negative-weight background subtraction. Over 40 pseudo-experiments, the largest mean residual is "
     "$0.09\\%$, at 2.9 standard errors (R02).", lambda s: _nominal139(s)),
    # 2026-12-23 (version 2): Sec. 3.2, Fig. 2 and Sec. 6 at 139.57 MeV. The words are tier3-design's (NOTE-SENTENCES-FIG2-139.md
    # 34afe1a4) and the director's. Their conditions are RULES.md's, section 2. The numbers are in CHECKS ("Sec. 3.2 (139.57 MeV)").
    ("Sec. 4.4 (139.57 MeV): the background causes the purity bias, less than a tenth of it is left without background (purity139 bias-139.json e8af6486, 9 and 4 pseudo-experiments)", "sec4_closure.tex",
     "This bias disappears in simulation without background, so the background causes it.", lambda s: _purity139_cause(s)),
    # 2026-12-24 (director's place 17): the criterion's second part. The words are tier3-design's. The ratios are recomputed.
    ("records r20 (until 31 December 2026 in Fig. 2) (139.57 MeV): the caption, the second part was not evaluated (result.json 1517766f, s5e assess_receipt 84266e30)",
     "records_r20_sec1to6_202701.tex", "was not evaluated at \\SI{139.57}{MeV}, because this bootstrap exists only at \\SI{135}{MeV}. With the standard deviations from \\SI{135}{MeV}, the largest ratio is 0.49 against a limit of 0.5, too close to tell.", lambda s: _second_part_open(s)),
    ("Records: the 153 quantities' second part, three ratios and why it is open (result.json 1517766f, s5e assess_receipt 84266e30)",
     "records_noteapp_statmethods.tex", "their mean residuals are 0.49, 0.44 and 0.46 of one standard deviation, just under the second part's limit of one half.",
     lambda s: _second_part_open(s)),
    ("Fig. 2 (139.57 MeV): the caption's title, both conditions of RULES.md section 2 (bias-139.json e8af6486, result.json 1517766f)",
     "sec4_closure.tex", "With Tune~v1 as the truth, negative-weight subtraction removes the background bias that binned purity subtraction leaves at high $W$.", lambda s: _fig2_139_removed(s)),
    ("Fig. 2 (139.57 MeV): Sec. 6 on the test with all five observables (bias-139.json e8af6486, result.json 1517766f)",
     "sec6_conclusions.tex", "On the method, in simulated data, subtracting the background with negative weights removes most of the bias that purity subtraction leaves, in the affected muon bins and, in a separate test with all five observables, at high $W$", lambda s: _fig2_139_removed(s)),
    # The note's first use of "the 135 MeV version" says what that version is (the director, 2026-12-23). It moved from Sec. 3.1.1 to
    # Sec. 3.3 with the shorter text, in Joseph's simpler form.
    ("Sec. 3.3: the 135 MeV version used 135 MeV for the charged-pion mass, this one 139.57 MeV, said at its first use "
     "(DECISION-20261222-joseph-sec2-pion-mass.md; Eq. (1))", "sec3_strategy.tex",
     "They were made with an earlier version of this analysis, which used \\SI{135}{MeV} instead of \\SI{139.57}{MeV} for the charged-pion mass in the available energy.",
     lambda s: (_pion_constants(s) and "\\SI{135}{MeV} version" not in "".join(
         text(f, s) for f in ("main_note.tex", "sec_intro.tex", "sec2_datasets.tex"))
         and text("sec3_strategy.tex", s).count("\\SI{135}{MeV}") == 1)),  # the sentence itself is the first use
    # The 135 MeV test, no longer in the note: its records copy (the row Q12, 2026-12-12, moved)
    ("Q12: records, no final-estimator quantity beyond 3.6 standard errors in the 135 MeV version, some low-capacity ones are (s5e "
     "assess_receipt 84266e30 points.nominal n_abs_t_gt_3.6 = 0, n = 40)", "records_r11_trim.tex",
     "The sixteen-cell estimator passes the same criterion in 40 fresh pseudo-experiments,", _q12_final_meets),
    ("records r20 (until 31 December 2026 in Sec. 4.4): the two methods on the real data, 21% in a cell and 2.5 of our uncertainties (values_fived16.tex, ibu16-*)", "records_r20_sec1to6_202701.tex",
     "On the real data, the two methods' results differ by up to $21\\%$ in a region, and by up to 2.5 times our uncertainty. Our reported uncertainty does not include this difference between the methods.", lambda s: _ibu_on_data(s)),
]


# BEN-DRAFT waiver (the director's ruling, 2026-11-30). Ben's draft abstract (Overleaf e42d354, ported verbatim; Joseph:
# no edits above Ben's "Left off here --bpn" marker) no longer contains the sentences these three abstract rows bind.
# The rows print WAIVED, not PASS. Each FAILs if its old sentence reappears unchanged, which means the waiver must be
# retired and the row restored. Retire this table when Ben's abstract is final.
BEN_DRAFT_DATE = "2026-11-30"
BEN_DRAFT_ROWS = (8, 9, 16)
assert all(READABILITY_CLAIMS[i][0].startswith("abstract: ") and READABILITY_CLAIMS[i][1] == "main_note.tex"
           for i in BEN_DRAFT_ROWS), "BEN-DRAFT rows must be the abstract rows"
BEN_DRAFT_WAIVED = {READABILITY_CLAIMS[i][0] for i in BEN_DRAFT_ROWS}


# Ben's freeze (DECISION-20261205-joseph-ben-freeze-narrowed-to-marker, amending DECISION-20261202 item 4): the title,
# the abstract, Sec. 1 up to Ben's marker, and the marker line itself are Ben's. Everything after the marker is edited
# through the normal batch process. The boundary is the marker's line, found by its text, not a line number: the frozen
# span is sec_intro.tex from its start through the end of the marker line, plus main_note.tex from the live \title{ line
# through \end{abstract}. Both were pinned by sha256 at main 90f67978 (the bytes R8 was drafted on). A changed pin
# means Ben's text changed: port his edit, or, if Ben moved his marker, re-pin from the new marker with a record.
# Re-pinned 2026-12-07 (sec_intro.tex only): Ben moved his marker to the end of Sec. 1 (Overleaf 9a7efa4, sec_intro
# blob f5560f54, plus fix B, DECISION-20261207 item 1, and the line-17 placeholder fill, A2);
# RECORD-20261207-ben-marker-moved. main_note.tex is unchanged.
# Re-pinned 2026-12-09: Ben moved his marker again, to the top of Sec. 2 (Overleaf ba326d1, pushed by Joseph; sec_intro
# blob d93b7767, sec2_datasets blob 94fead50), and removed his notes from Sec. 1. The frozen span is now ALL of
# sec_intro.tex (which must hold no marker) plus sec2_datasets.tex from its start through the marker line;
# RECORD-20261209-ben-marker-moved-to-sec2. main_note.tex is unchanged.
# Re-pinned 2026-12-10 (Joseph's own edit of the frozen span, DECISION-20261210-joseph-abstract-sec1-wording.md): three
# abstract sentences replaced with his wording, and Sec. 1 cites the NuMI beam paper (Adamson:NuMI2016) for the beam.
# Was sec_intro d6efaf66..., main_note 3048539d...; sec2_datasets.tex unchanged.
# Re-pinned 2026-12-10 again (Joseph's own edit, DECISION-20261210-joseph-abstract-release-sentence.md): the abstract's
# release sentence replaced with his wording. Was main_note 4297fcc1...; sec_intro.tex and sec2_datasets.tex unchanged.
# Re-pinned 2026-12-22: Ben moved his marker to the top of Sec. 3 (Overleaf 3f39f14, merged as 8ea0c33; sec2_datasets
# blob b6c8ccff, sec3_strategy blob 1ad51084). The frozen span is now ALL of sec_intro.tex and ALL of sec2_datasets.tex
# (neither may hold a marker) plus sec3_strategy.tex from its start through the marker line;
# RECORD-20261222-ben-marker-moved-to-sec3. main_note.tex and sec_intro.tex are unchanged.
# Re-pinned 2027-01-01: Ben moved the marker to the top of Sec. 4, and Joseph answered Ben's comments on everything before it (six pushes to
# Overleaf on 31 December 2026). The frozen span is now ALL of sec_intro.tex, sec2_datasets.tex and sec3_strategy.tex (none may hold a
# marker) plus sec4_closure.tex from its start through the marker line; DECISION-20270101-joseph-bens-comments-marker-sec4.md.
# 2027-01-01, later: on main the marker is a source comment, because no remark of a coauthor stays in this folder (the director).
BEN_MARKER = "% BEN-FREEZE: the text above this line changes only on a decision record"
BEN_MARKER_FILE = "sec4_closure.tex"
BEN_WHOLE_FILES = ("sec_intro.tex", "sec2_datasets.tex", "sec3_strategy.tex")  # frozen whole; no marker allowed
BEN_FREEZE_PINS = {
    # Re-pinned 2026-12-19 (Joseph's own edit, DECISION-20261219-joseph-intro17-wording.md): Sec. 1's closure-test
    # sentence (line 17) replaced with his wording. Was a33e99bd...; sec2_datasets.tex and main_note.tex unchanged.
    # Re-pinned 2026-12-23 (Joseph's own edit, DECISION-20261223-joseph-abstract-intro-v2.md): Sec. 1's 2p2h sentence reads
    # "more than half" for version 2 and cites MINERvA's 2016 low-recoil measurement, and the shape difference is given as
    # 42 of the 205 bins. Was dbc2fa7c....
    # Re-pinned 2026-12-23 again (the director's instruction of 2026-12-23): "to about 1%" takes the five-observable result's number,
    # \\fvval{vp-int-dpct-whole}, instead of the separate 2D unfolding's \\ratioTot. The printed sentence is the same. Was f38b47d4....
    # Re-pinned 2026-12-23, third time (Joseph's yes, DECISION-20261223-joseph-fig10-nuwro-ch.md): NuWro runs directly on hydrocarbon, so Sec. 1
    # lists only GiBUU on carbon and says "All four". Was 93a357a7....
    # Re-pinned 2026-12-24 (Joseph's yes, DECISION-20261224-joseph-comments-hidden-in-release.md, second part): the last paragraph points to
    # Secs. 5.1 to 5.3 by label instead of "5a" to "5c", and says MINERvA. Was d3ee14dc....
    # Re-pinned 2027-01-01 (DECISION-20270101-joseph-bens-comments-marker-sec4.md): Joseph's work on Ben's comments. Was 8b356ed4....
    # Re-pinned 2027-01-01, later (the same record, last part): Joseph's wording of 1 January, no number. Was ed3d062a....
    "sec_intro.tex": "e10993cf0ea5ccd035bc7f81119e0a5ee37a07c8f1e6a7b84cff925bc03600d8",
    # Re-pinned 2026-12-18 (Ben's review round: Ben 68f0720, Codex 2e52bc6/bcdd194/cbc965cf, Joseph's \\jrb replies;
    # Joseph approved integration 2026-12-15). Was f3bc2b9f (sec2) and 7da12fee (main_note).
    # Re-pinned 2026-12-22 (Ben's edits, Overleaf 3f39f14): was 734442ef..., the span through the old marker.
    # Re-pinned 2026-12-22 again (Joseph's own edit, DECISION-20261222-joseph-sec2-pion-mass.md): the charged-pion constant
    # is 139.57 MeV, the two estimate sentences are deleted and both software sentences say "public", for the version with
    # the 139 results. Was 1580adde....
    # Re-pinned 2026-12-23 (the same decision): three sentences say what NuWro and GiBUU are generated on, and that the closure
    # tests used a separate NuWro sample on carbon. Was 9bcfc754....
    # Re-pinned 2026-12-24 (DECISION-20261224-joseph-comments-hidden-in-release.md): the comments are wrapped in \\bencomment{...}; no other byte. Was b15e2615....
    # Re-pinned 2026-12-24 (Joseph's yes, DECISION-20261224-joseph-sec2-scale-factor.md): where the factor of 1.17 comes from and how far
    # it goes in our simulation. Was db9c2cc7....
    # Re-pinned 2026-12-25 (Joseph's yes, DECISION-20261225-joseph-sec2-closure-truths.md): which ten truths the closure tests use, and why. Was 9f60afd3....
    # Re-pinned 2026-12-26 (Joseph's yes, DECISION-20261225-joseph-sec2-closure-truths.md, last entry): the sentence on the five truths. Was 55d372ee....
    # Re-pinned 2026-12-27 (Joseph's yes of 2026-12-26, DECISION-20261224-joseph-sec2-scale-factor.md, last entry): what the factor of 1.17 is for, and his
    # reply to Ben. Was b0c5e048....
    # Re-pinned 2026-12-27 (Joseph, DECISION-20261225-joseph-sec2-closure-truths.md, last entry): the closure truths, shorter. Was e22b4f86....
    # Re-pinned 2026-12-28 (Joseph, DECISION-20261228-joseph-sec2-mec-factor-regions-w.md): MEC at low recoil, 1.67 tested, coarse regions, W as an input. Was 303ba02d....
    # Re-pinned 2027-01-01 (DECISION-20270101-joseph-bens-comments-marker-sec4.md): the same, and Fig. 1's caption (not yet answered by Joseph). Was 24695d64....
    # Re-pinned 2027-01-01, later (the same record, last part): Joseph's wording of 1 January, no number. Was d876b002....
    # Re-pinned 2027-01-01, third time (the same record, its newest part): Joseph's wording, no number. Was d4d8dfb8....
    "sec2_datasets.tex": "5bca686feb064f364c39d52e0409341b56443666e7e34dbcca580dbc23eda1e6",
    # Re-pinned 2026-12-24 (DECISION-20261224-joseph-comments-hidden-in-release.md): the comments are wrapped in \\bencomment{...}; no other byte. Was 177f69bd....
    # Re-pinned 2027-01-01 (DECISION-20270101-joseph-bens-comments-marker-sec4.md): now the whole section; the same, and the sentence on the starting normalization (not yet answered by Joseph). Was 69ad0395....
    # Re-pinned 2027-01-01, later (the same record, last part): Joseph's wording of 1 January, no number. Was 94b868f4....
    # Re-pinned 2027-01-01, third time (the same record, its newest part): Joseph's wording, no number. Was 37b46022....
    "sec3_strategy.tex": "ec447cd6a9f6f79d973ca2c465e04e4bff56af793b5f142193acfc6a9e76d109",
    # new: from the heading through the marker line, 2027-01-01 (the same record)
    # Re-pinned the same day: the marker line is now a source comment; nothing else. Was 90065822....
    "sec4_closure.tex": "1bdc298671080c64226977d47917a0bb563fa108c4dd84100542809db30cc267",
    # Re-pinned 2026-12-23 (the same decision file): the abstract's comparison with MINERvA and its sentence on the
    # generators. Was ee9fdd62....
    # Re-pinned 2026-12-23 again (DECISION-20261223-joseph-fig10-nuwro-ch.md): the abstract says "all four hydrocarbon
    # predictions". Was c545403c....
    # Re-pinned 2026-12-24 (DECISION-20261224-joseph-comments-hidden-in-release.md): the comments are wrapped in \\bencomment{...}; no other byte. Was cf7ae2f6....
    # Re-pinned 2026-12-24 again (the same record, second part): the title page says "Version 1" and the day of the release. Was d199cbda....
    # Re-pinned 2027-01-01 (DECISION-20270101-joseph-bens-comments-marker-sec4.md): the abstract after Ben's comments. Was 0deeaf29....
    # Re-pinned 2027-01-01, later (the same record, last part): "the" in the abstract. Was 0b949007....
    "main_note.tex": "8d10bb07c1e7868e20ef20570cb84e07731357b043aefe6b51a00a9ffffc6e04",
}


def ben_frozen_spans(sources: dict[str, str]) -> dict[str, str | None]:
    """Each frozen span's text (None if its delimiters are not each found exactly once). The marker must occur
    exactly once, in BEN_MARKER_FILE, and nowhere in BEN_WHOLE_FILES."""
    out: dict[str, str | None] = {}
    for f in BEN_WHOLE_FILES:
        out[f] = sources[f] if sources[f].count(BEN_MARKER) == 0 and "left off here" not in sources[f].lower() else None
    lines = sources[BEN_MARKER_FILE].split("\n")
    at = [i for i, x in enumerate(lines) if x == BEN_MARKER]
    n = sum(x.count(BEN_MARKER) + x.lower().count("left off here") for x in lines)
    out[BEN_MARKER_FILE] = "\n".join(lines[:at[0] + 1]) + "\n" if len(at) == 1 and n == 1 else None
    lines = sources["main_note.tex"].split("\n")
    t0 = [i for i, x in enumerate(lines) if x.startswith("\\title{")]
    t1 = [i for i, x in enumerate(lines) if x == "\\end{abstract}"]
    out["main_note.tex"] = ("\n".join(lines[t0[0]:t1[0] + 1]) + "\n" if len(t0) == 1 and len(t1) == 1 and t0[0] < t1[0]
                            else None)
    if out["main_note.tex"] is not None:  # the day on the title page is not frozen (the director, 2026-12-24): it follows the release
        out["main_note.tex"] = re.sub(r"(\\newcommand\{\\notedate\}\{)(?:\d{1,2} [A-Z][a-z]+ 20\d\d|\\textbf\{\[date pending\]\})\}", r"\1DAY}", out["main_note.tex"])
    return out


# 2027-01-01 (the director): no remark of a coauthor, and no reply to one, stands anywhere in this folder, because the repository is public.
# The macros keep their definitions in preamble.tex, because the review copy on Overleaf uses them.
REMARK = re.compile(r"\\(?:bencomment|bpn|jrb|gk)\s*\{|--\s*(?:bpn|jrb|gk)\b|left off here", re.I)
REMARK_FOLDER_PLANT: dict[str, str] = {}   # the self-test's: path -> text


def _remark_lines(t: str) -> int:
    return sum(1 for x in t.split("\n") if REMARK.search(x) and "\\newcommand{" not in x)


@functools.lru_cache(maxsize=1)
def _remarks_in_folder() -> tuple[str, ...]:
    """Files below this folder that hold a remark. Programs are left out: they name the macros and plant remarks in their tests."""
    return tuple(sorted(str(p.relative_to(HERE)) for p in HERE.rglob("*") if p.suffix in (".tex", ".tsv", ".md", ".txt", ".bib", ".csv", ".json")
                        and p.is_file() and _remark_lines(p.read_text(encoding="utf-8", errors="replace"))))


def release_comments_row(sources: dict[str, str]) -> tuple[str, bool, str]:
    files = ("main_note.tex", "sec_intro.tex", "sec2_datasets.tex", "sec3_strategy.tex", "sec4_closure.tex", "sec5_xsec.tex",
             "sec6_conclusions.tex", "appD_reproducibility.tex")
    bad = [f for f in files if re.search(r"color\{red\}|\\new\{|\\waiting\{", "\n".join(x for x in sources[f].split("\n") if not x.startswith("%")), re.I)]  # \\new and \\waiting: the colors of Joseph's pages
    bad += [f for f, s in sources.items() if _remark_lines(s)] + list(_remarks_in_folder()) + [f for f, s in REMARK_FOLDER_PLANT.items() if _remark_lines(s)]
    pre = (HERE / "preamble.tex").read_text()
    switch = (pre.count("\\IfFileExists{show-comments.tex}{\\showcommentstrue}{\\showcommentsfalse}") == 1
              and pre.count("\\newcommand{\\bencomment}[1]{\\ifshowcomments#1\\else\\ifhmode\\unskip\\fi\\fi}") == 1
              and all(pre.count("\\newcommand{\\%s}[1]{\\bencomment{" % c) == 1 for c in ("bpn", "jrb", "gk")))
    absent = not (HERE / "show-comments.tex").exists()
    return ("RELEASE-COMMENTS: no remark of a coauthor and no reply to one in this folder, no color of the review copy, and show-comments.tex is not in the repository (DECISION-20261224; the director, 2027-01-01)",
            not bad and switch and absent, f"remarks or colors in: {sorted(set(bad))} | switch in preamble.tex {switch} | show-comments.tex absent {absent}")


def ben_freeze_row(sources: dict[str, str]) -> tuple[str, bool, str]:
    spans = ben_frozen_spans(sources)
    bad = [f for f, pin in BEN_FREEZE_PINS.items()
           if spans[f] is None or hashlib.sha256(spans[f].encode()).hexdigest() != pin]
    return ("BEN-FREEZE: the title, the abstract, Secs. 1 to 3, and Sec. 4 through Ben's marker equal the pinned bytes (DECISION-20261205)",
            not bad, "all spans equal their pins" if not bad else f"changed or not delimited: {bad}")


# Sec. 6's 2D sentence (DECISION-20261207 item 4; director-note's ruling after the second-family read, 2026-12-07,
# state/note-readability-20261204/pr1-sec6-2d/). Ben's Sec. 1 (9a7efa4) no longer prints "All but the rounding
# sensitivity also apply to the 2D result". Sec. 6 already states the other two limitations for the 2D result (:21 cites
# sec:coverage-tunes, :23 sec:muon-cross-section-covariance), so one sentence restores the rest: the 2D result also
# depends on the starting distribution and on the unfolding algorithm. It stands in the paragraph whose first sentence
# gives "also" its sixteen-cell antecedent, right after the algorithm sentence (fived16-ibu) and before the rounding
# sentences, which keep their sixteen-cell subject: the order carries "all but the rounding sensitivity". The row binds
# the sentence (once), its paragraph and its two neighbours, and that each label it cites is defined exactly once in
# S6_2D_LABEL_FILES, the 2D sections. The moves PR (#2) re-bound it: sec:uq-2d-scope is in sec3_strategy.tex and
# sec:results-benchmarks in sec5_xsec.tex.
# Re-bound 2026-12-23 (version 2): the note's muon cross section is the five-observable result, summed, so the sentence now
# says what the uncertainties of the sums hold and leave out. Sec. 5.2 says the same of the hadronic spectra (S6_2D_SEC5).
# Other sentences follow it, so only its predecessor is bound. The paragraph ends with the citations.
# 2026-12-23, the shorter text: "The uncertainties" of every result; the sentence ends the paragraph, and coverage is in the next one.
S6_2D_SENTENCE = ("So the choice of method matters, and our uncertainties include a starting-shape term, but not the part of the prior that the unfolding keeps, or the dependence on the unfolding algorithm.")
S6_2D_SEC5 = ("Our uncertainties do not cover the dependence on the unfolding algorithm, or the part of the prior that the unfolding keeps in closure tests (Sec.~\\ref{sec:fived16-prr}).",)
# Re-bound 2026-12-07 (Sec. 6 "Conclusions"): the sentence stands in the limitations paragraph, after the sentence that
# gives "also" its sixteen-cell antecedent (prior retention, fived16-prr, and the algorithm difference, fived16-ibu).
# Re-bound again 2026-12-07 (Joseph's Sec. 6 trim, bb01e019): the paragraph opens on the information-limits clause, and the
# rounding sentences are dropped.
# 2026-12-29: the paragraph is split; the sentence and its predecessor open and end the second part.
S6_2D_OPEN = "In the GiBUU hybrid and $q_3$ distortion tests, the sixteen regions recover only part of the change from the prior, MINERvA Tune~v1"
# Re-bound 2026-12-22: the preceding sentence names the 135 MeV version its two tests were run on.
S6_2D_PREV = ("In the GiBUU hybrid and $q_3$ distortion tests, the sixteen regions recover only part of the change from the prior, MINERvA Tune~v1 (Sec.~\\ref{sec:fived16-prr}), while the sixteen-region 5D IBU, with only two true bins in each observable, moves too far. On the real data, OmniFold and that IBU differ by more than the variations they share can explain (Sec.~\\ref{sec:fived16-ibu-data}).")


def s6_2d_row(sources: dict[str, str]) -> tuple[str, bool, str]:
    n = text("sec6_conclusions.tex", sources).count(S6_2D_SENTENCE)
    paras = [_stripped(p).strip() for p in re.split(r"\n[ \t]*\n", sources["sec6_conclusions.tex"])]
    home = [p for p in paras if S6_2D_SENTENCE in p]
    placed = (len(home) == 1 and home[0].startswith(S6_2D_OPEN) and home[0].count(f"{S6_2D_PREV} {S6_2D_SENTENCE}") == 1
              and home[0].endswith(S6_2D_SENTENCE))
    sec5 = all(text("sec5_xsec.tex", sources).count(x) == 1 for x in S6_2D_SEC5)
    good = n == 1 and placed and sec5
    return ("S6-2D: Sec. 6 says the uncertainties leave out the kept starting "
            "distribution and the unfolding algorithm, as Sec. 5.2 does (DECISION-20261207 item 4)", good,
            f"sentence found {n} time(s) | placed {placed} | Sec. 5.2 agrees {sec5}")


H07_USES_LAB = "H07 in sec:result-uses: the reported cells' rounding shifts at most R2 max (record.json)"


def _h07_uses_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """The sec:result-uses rounding sentence: a decimal shift of the printed R2 max, the reported sigma read as the
    statistical one (R4's), and the pointer to the calibration section dropped must each fail its row. Returns
    (caught, ok)."""
    caught, ok = 0, True
    f = "records_r12_sec4.tex"  # the sentence's verbatim records copy since the Sec. 4 rewrite (2026-12-08)
    for what, old, new in (
            ("0.054 printed as 0.54", "by at most 0.054 of their reported", "by at most 0.54 of their reported"),
            ("the reported sigma read as the statistical one", "of their reported standard deviations (Sec.",
             "of their statistical standard deviations (Sec."),
            ("the calibration pointer dropped",
             "of their reported standard deviations (Sec.~\\ref{sec:higher-dimensional-calibration}).",
             "of their reported standard deviations.")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   h07-uses plant {old!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        if not dict((r[0], r[1]) for r in evaluate(trial))[H07_USES_LAB]:
            caught += 1; print(f"  caught      h07-uses: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  h07-uses: {what}")
    return caught, ok


def _rounding139_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """App. D.1's rounding row: each of the six printed numbers, the word "exceed" and the record. Returns (caught, ok)."""
    import copy
    caught, ok = 0, True
    f, lab = "appD_reproducibility.tex", next(c[0] for c in CHECKS if c[0].startswith("H07 in App. D.1: "))

    def judge(what: str, trial) -> None:
        nonlocal caught, ok
        if dict((r[0], r[1]) for r in evaluate(trial))[lab]:
            ok = False; print(f"  NOT CAUGHT  rounding139: {what}")
        else:
            caught += 1; print(f"  caught      rounding139: {what}")
    for old, new in (("moved by up to 1.29 statistical", "moved by up to 1.28 statistical"), ("with a median of 0.82.", "with a median of 0.80."),
                     ("set before the test, 1.0 and 0.3.", "set before the test, 1.5 and 0.3."), ("set before the test, 1.0 and 0.3.", "set before the test, 1.0 and 0.9."),
                     ("were at most 0.04 of", "were at most 0.03 of"), ("standard deviation and 0.41\\%", "standard deviation and 0.40\\%"),
                     ("Both exceed the tolerances", "Both meet the tolerances"), ("In two repeats, we perturbed", "In three repeats, we perturbed")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   rounding139 plant {old!r}"); continue
        judge(f"{old} -> {new}", dict(base, **{f: base[f].replace(old, new)}))

    def cell(key, i, v):
        return lambda d: d["readings"][key]["per_cell"].__setitem__(i, v)
    for what, plant in (("R11 moved by 1.35 statistical errors", cell("over_statistical_error", 11, 1.35)),
                        ("one repeat only", lambda d: d.update(jitter_seeds=[1])), ("the 135 MeV run", lambda d: d.update(definition="135")),
                        ("a tolerance that is met", lambda d: d["tolerances_statistical_errors"].update(max=1.3)),
                        ("a shift of 0.045 reported SDs in R08", cell("over_reported_sd", 8, 0.045)),
                        ("a shift of 0.45% in R11", cell("percent_of_cross_section", 11, 0.45))):
        d = copy.deepcopy(v2rec("rounding"))
        plant(d)
        try:
            V2_OVERRIDE["rounding"] = d
            judge(f"record: {what}", dict(base))
        finally:
            V2_OVERRIDE.pop("rounding", None)
    return caught, ok


def _nominal139_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Sec. 4.3 (E3), version 2: each printed number, the version's name, and the record. Returns (caught, ok)."""
    import copy
    caught, ok = 0, True
    f, lab = "records_noteapp_supplementary.tex", next(r[0] for r in READABILITY_CLAIMS if r[0].startswith("Records (E3):"))

    def judge(what: str, fails: bool) -> None:
        nonlocal caught, ok
        if fails:
            caught += 1; print(f"  caught      nominal139: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  nominal139: {what}")
    for old, new in (("residual is $0.09\\%$, at 2.9", "residual is $0.08\\%$, at 2.9"), ("residual is $0.09\\%$, at 2.9", "residual is $0.09\\%$, at 2.7"),
                     ("(no mean residual beyond 3.6 standard", "(no mean residual beyond 3.0 standard"),
                     ("of the reported version, at \\SI{139.57}{MeV}, meet", "of the reported version, at \\SI{135}{MeV}, meet"),
                     ("\\SI{139.57}{MeV}, meet the closure criterion", "\\SI{139.57}{MeV}, miss the closure criterion")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   nominal139 plant {old!r}"); continue
        trial = dict(base, **{f: base[f].replace(old, new)})
        judge(f"{old} -> {new}", not dict((r[0], r[1]) for r in evaluate(trial))[lab])

    def cell(i, **kw):
        def plant(d):
            d["cells"][i].update(kw)
            d["cells"][i]["t"] = d["cells"][i]["mean"] / d["cells"][i]["standard_error"]
        return plant
    # the record alone: the sentence stays, so only _nominal139 can object
    for what, plant in (("a larger mean residual in R11", cell(11, mean=0.0012)), ("a smaller standard error in R02", cell(2, standard_error=0.00027)),
                        ("R03 beyond the limit", cell(3, standard_error=0.0002)), ("the limit 3.0", lambda d: d.update(limit=3.0)),
                        ("a stored t that is not mean over error", lambda d: d["cells"][5].update(t=1.0)),
                        ("39 pseudo-experiments", lambda d: d.update(n=39)), ("fifteen cells", lambda d: d["cells"].pop()),
                        ("the verdict misses", lambda d: d.update(verdict="misses")), ("one cell that misses", lambda d: d["cells_that_miss"].update(number=1)),
                        ("another declaration", lambda d: d.update(declaration_sha256="0" * 64))):
        d = copy.deepcopy(v2rec("closure"))
        plant(d)
        try:
            V2_OVERRIDE["closure"] = d
            judge(f"record: {what}", not _nominal139(base))
        finally:
            V2_OVERRIDE.pop("closure", None)
    return caught, ok


def _fig2_139_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Sec. 3.2, Fig. 2 and Sec. 6 at 139.57 MeV: changed words, and records that no longer support them. The printed numbers in CHECKS
    are also moved by the general sweep. Returns (caught, ok)."""
    import copy
    caught, ok = 0, True
    S3, S6 = "sec3_strategy.tex", "sec6_conclusions.tex"
    names = [r[0] for r in evaluate(base)]
    key = {"low": "Sec. 4.4 (139.57 MeV): purity bias", "bkg": "Sec. 4.4 (139.57 MeV): background over", 
           "all": "Sec. 4.4 (139.57 MeV): largest residual over", "cells": "Background figure, caption (139.57 MeV): the cells",
           "a": "Background figure, caption (139.57 MeV): the pseudo-experiments of (a)", "b": "Background figure, caption (139.57 MeV): the pseudo-experiments of (b)",
           "caption": "records r20 (until 31 December 2026 in Fig. 2) caption: at 1", "cause": "Sec. 4.4 (139.57 MeV): the background causes",
           "seccap": "records r20 (until 31 December 2026 in Fig. 2) (139.57 MeV): the caption, the second", "secrec": "Records: the 153 quantities' second",
           "title": "Fig. 2 (139.57 MeV): the caption's title", "pion": "Sec. 3.3: the 135 MeV version",
           "sec6": "Fig. 2 (139.57 MeV): Sec. 6"}
    lab = {}
    for k, start in key.items():
        got = [x for x in names if x.startswith(start)]
        if len(got) != 1:
            print(f"  NOT FOUND   fig2-139 row {start!r}: {len(got)}"); return 0, False
        lab[k] = got[0]

    def judge(what: str, rows: list, must_fail: str) -> None:
        nonlocal caught, ok
        r = dict((x[0], x[1]) for x in rows)
        for k in must_fail.split():
            if r[lab[k]]:
                ok = False; print(f"  NOT CAUGHT  fig2-139 [{k}]: {what}")
            else:
                caught += 1; print(f"  caught      fig2-139 [{k}]: {what}")
    S2 = "sec2_datasets.tex"
    for f, old, new, fails in (
            (S3, "which used \\SI{135}{MeV} instead", "which used \\SI{139.57}{MeV} instead", "pion"),
            (S3, "instead of \\SI{139.57}{MeV} for the", "instead of \\SI{134.98}{MeV} for the", "pion"),
            (S3, "for the charged-pion mass in the", "for the neutral-pion mass in the", "pion"),
            (S2, "(E_{\\pi^\\pm}-139.57\\,\\mathrm{MeV})", "(E_{\\pi^\\pm}-135\\,\\mathrm{MeV})", "pion"),
            ("sec4_closure.tex", "without background, so the background causes it.", "without background, so the background causes most of it.", "cause"),
            ("sec4_closure.tex", "low in most of the highest-$W$ column", "low in all of the highest-$W$ column", "low"),
            ("sec4_closure.tex", "no tested quantity, including the joint cells, is", "no tested quantity, except the joint cells, is", "all"),
            ("records_r20_sec1to6_202701.tex", "criterion; the largest offset is 3.57.", "criterion; the largest offset is 3.47.", "caption"),
            ("records_r20_sec1to6_202701.tex", "No cell in (b) differs", "One cell in (b) differs", "caption"),
            ("records_r20_sec1to6_202701.tex", "the largest ratio is 0.49 against", "the largest ratio is 0.51 against", "seccap"),
            ("records_r20_sec1to6_202701.tex", "was not evaluated at \\SI{139.57}", "was met at \\SI{139.57}", "seccap"),
            ("records_noteapp_statmethods.tex", "are 0.49, 0.44 and 0.46 of", "are 0.49, 0.46 and 0.44 of", "secrec"),
            ("sec4_closure.tex", "subtraction removes the background bias", "subtraction reduces the background bias", "title"),
            (S6, "in a separate test with all five observables, at high $W$", "in a separate test on the \\SI{135}{MeV} version of this analysis, at high $W$", "sec6"),
            (S6, "removes most of the bias that purity", "removes all of the bias that purity", "sec6"), (S6, "On the method, in simulated data, subtracting", "On the method, subtracting", "sec6")):
        t = text(f, base)
        if t.count(old) != 1:
            ok = False; print(f"  NOT FOUND   fig2-139 plant {old!r}"); continue
        judge(f"{old} -> {new}", evaluate(dict(base, **{f: t.replace(old, new)})), fails)

    def fits(arm, cell, shift=0.0, spread=1.0):
        """Move one cell's mean in every pseudo-experiment, or widen its spread, and keep the record's summaries consistent."""
        def plant(d):
            e = d[arm]["each_percent"]
            m = sum(x[cell] for x in e) / len(e)
            for x in e:
                x[cell] = m + shift + spread * (x[cell] - m)
            d[arm]["mean_percent"][cell] = m + shift
            d[arm]["standard_error_percent"][cell] *= spread
        return plant

    def quantity(name, **kw):
        def plant(d):
            x = next(x for x in d["quantities"] if x["name"] == name)
            x.update(kw)
            x["t"] = x["mean"] / x["standard_error"]
            d["misses"]["number"] = sum(abs(y["t"]) > d["limit"] for y in d["quantities"])
        return plant
    for rec, what, plant, fails in (
            ("purity139", "EW17 only 2.9% low", fits("bkg", 17, shift=1.0), "low"),
            ("purity139", "EW29 is 4.3% low", fits("bkg", 29, shift=-0.3), "low"),
            ("purity139", "EW23 low by less than 3 standard errors", fits("bkg", 23, spread=10.0), "low cause title sec6"),
            ("purity139", "EW5 still 0.6% low without background", fits("nobkg", 5, shift=-0.5), "cause"),
            ("purity139", "a stored mean that is not the nine fits'", lambda d: d["bkg"]["mean_percent"].__setitem__(11, -3.8), "low bkg a cause title sec6"),
            ("purity139", "eight pseudo-experiments", lambda d: (d["bkg"].update(n=8), d["bkg"]["each_percent"].pop()), "low a cause"),
            ("purity139", "other seeds", lambda d: d["seeds"]["bkg"].__setitem__(0, 72999), "low cause"),
            ("purity139", "the 135 MeV definition", lambda d: d.update(definition="135"), "low bkg cause title sec6"),
            ("purity139", "background 14.6% of the signal", lambda d: d.update(background_over_signal_high_W=0.146), "bkg"),
            ("closure153", "EW37 off by 0.16%", quantity("EW37", mean=-0.0016), "all"),
            ("closure153", "a joint cell off by 0.2%", quantity("J40", mean=0.002, standard_error=0.001), "all"),
            ("closure153", "the plane's largest residual 0.13%", quantity("EW37", mean=-0.0012), "all"),
            ("closure153", "EW21 above half its standard deviation", quantity("EW21", mean=0.00058, standard_error=0.000163), "seccap secrec"),
            ("closure153", "a fourth quantity beyond three standard errors", quantity("EW14", standard_error=0.00014), "seccap secrec"),
            ("closure", "R02 beyond three standard errors", lambda d: d["cells"][2].update(standard_error=0.00029, t=d["cells"][2]["mean"] / 0.00029), "seccap secrec"),
            ("closure153", "EW21 beyond the limit", quantity("EW21", mean=0.00058), "caption title sec6"),
            ("closure153", "J40 beyond the limit, no cell of the plane", quantity("J40", mean=0.002, standard_error=0.0005), "caption title sec6"),
            ("closure153", "EW21 at 3.42 standard errors", quantity("EW21", mean=0.00054), "caption"),
            ("closure153", "EW35 1% low", quantity("EW35", mean=-0.01, standard_error=0.004), "all title sec6"),
            ("closure153", "the limit 3.0", lambda d: d.update(limit=3.0), "caption"),
            ("closure153", "a stored t that is not mean over error", lambda d: d["quantities"][3].update(t=1.0), "all cells b caption"),
            ("closure153", "39 pseudo-experiments", lambda d: d.update(n=39), "b caption"),
            ("closure153", "152 quantities", lambda d: d["quantities"].pop(), "all caption"),
            ("closure153", "a miss that the record counts and the quantities do not show", lambda d: d["misses"].update(number=1), "caption title"),
            ("closure153", "another declaration", lambda d: d["inputs_sha256"].update({"DECLARATION.md": "0" * 64}), "caption all")):
        d = copy.deepcopy(v2rec(rec))
        plant(d)
        if d == v2rec(rec):
            ok = False; print(f"  NOT FOUND   fig2-139 record plant {what}"); continue
        try:
            V2_OVERRIDE[rec] = d
            judge(f"record: {what}", evaluate(dict(base)), fails)
        finally:
            V2_OVERRIDE.pop(rec, None)
    d = v2rec("pion-mass")
    for old, new in (("1. 135 becomes 139.57 in the", "1. 135 stays in the"), ("we subtract \\SI{135}{MeV}, the", "we subtract \\SI{139.57}{MeV}, the")):
        if d.count(old) != 1:
            ok = False; print(f"  NOT FOUND   pion-mass decision plant {old!r}"); continue
        try:
            V2_OVERRIDE["pion-mass"] = d.replace(old, new)
            judge(f"decision: {old} -> {new}", evaluate(dict(base)), "pion")
        finally:
            V2_OVERRIDE.pop("pion-mass", None)
    return caught, ok


def _weights139_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """App. D's weight numbers at 139.57 MeV: a record that no longer supports them, one fault or more for each number. The printed numbers
    are moved by the general sweep, and the three sentences by the EVW5D mutations. Returns (caught, ok)."""
    import copy
    caught, ok = 0, True
    names = [r[0] for r in evaluate(base)]
    key = {"rows": "WEIGHTS139 rows in", "undefined": "WEIGHTS139 rows with", "completeness": "WEIGHTS139 stored completeness: the cells", "largest": "WEIGHTS139 stored completeness: the largest",
           "pairs": "WEIGHTS139 adjacent",
           "flux": "WEIGHTS139 flux", "c1": "WEIGHTS139 sixteen", "bit": "WEIGHTS139: bit", "single": "WEIGHTS139: sixteen", "one": "WEIGHTS139: one"}
    lab = {k: [x for x in names if x.startswith(v)] for k, v in key.items()}
    if any(len(v) != 1 for v in lab.values()):
        print(f"  NOT FOUND   weights139 rows {({k: len(v) for k, v in lab.items()})}"); return 0, False
    pair = {"cells": [[0, 0, 0, 0, 0], [0, 1, 0, 0, 0]], "variable": "pz", "edge": 2.0, "c_minus_1": [-1e-5, 1e-5], "prior_weight_of_the_event": 0.1}

    def largest(k, cell, value):
        def plant(d):
            x = d["sixteen_cells"][k]
            x["per_cell"][cell] = value
            x["largest"] = max(x["per_cell"])
        return plant

    def flux(ours, ref):
        return lambda d: d["flux"].update({"cm-2_per_POT": ours, "ref_7_cm-2_per_POT": ref, "below_ref_7_percent": 100 * (1 - ours / ref)})

    def off(value):
        def plant(d):
            d["completeness"]["each_pair"][0]["c_minus_1"][0] = -value
            d["completeness"]["largest_difference"] = value
        return plant

    def smaller(d):
        for p in d["completeness"]["each_pair"]:
            p["c_minus_1"] = [0.9 * x for x in p["c_minus_1"]]
        d["completeness"]["largest_difference"] = max(abs(x) for p in d["completeness"]["each_pair"] for x in p["c_minus_1"])
    AD = "records_r21_202701.tex"
    for old, new, k in (("in 34 cells, by at most \\num{4.4e-4}.", "in 34 cells, by at most \\num{4.5e-4}.", "largest"),
                        ("in 34 cells, by at most \\num{4.4e-4}.", "in 34 cells, by at most \\num{4.3e-4}.", "largest"),
                        ("in 34 cells, by at most \\num{4.4e-4}.", "in 34 cells, by about \\num{4.4e-4}.", "largest"),
                        ("adjacent pairs, with differences of opposite sign.", "adjacent pairs, with differences of the same sign.", "pairs"),
                        ("equals the cell edge in single precision.", "equals the cell edge.", "one")):
        t = text(AD, base)
        if t.count(old) != 1:
            ok = False; print(f"  NOT FOUND   weights139 text plant {old!r}"); continue
        if dict((x[0], x[1]) for x in evaluate(dict(base, **{AD: t.replace(old, new)})))[lab[k][0]]:
            ok = False; print(f"  NOT CAUGHT  weights139 [{k}]: {old} -> {new}")
        else:
            caught += 1; print(f"  caught      weights139 [{k}]: {old} -> {new}")
    ours, ref = (v2rec("weights139")["flux"][k] for k in ("cm-2_per_POT", "ref_7_cm-2_per_POT"))
    for what, plant, fails in (
            ("one row more", lambda d: d["events"].update(in_the_file=32849104), "rows"),
            ("one row more without a true q3", lambda d: d["events"].update(without_a_true_q3=1328, without_either_or_both=2802), "undefined"),
            ("a count that is not q3 plus W", lambda d: d["events"].update(without_a_true_q3=1328), "undefined rows"),
            ("an eighteenth pair", lambda d: (d["completeness"]["each_pair"].append(pair), d["completeness"].update(pairs=18, fine_cells_that_differ_from_1=36)), "completeness pairs one"),
            ("one pair fewer than counted", lambda d: d["completeness"]["each_pair"].pop(), "completeness largest pairs one"),
            ("the largest difference 4.4e-4, not below the bound", off(4.4e-4), "largest"), ("the largest difference 4.5e-4", off(4.5e-4), "largest"),
            ("every difference below 4.3e-4, so the bound is too loose", smaller, "largest"),
            ("a pair with differences of one sign", lambda d: d["completeness"]["each_pair"][2].update(c_minus_1=[1e-4, 1e-4]), "pairs one"),
            ("the last pair with differences of one sign", lambda d: d["completeness"]["each_pair"][16].update(c_minus_1=[-1e-4, -1e-4]), "pairs one"),
            ("written by another program", lambda d: d.update(program_sha256="0" * 64), "one"),
            ("sixteen pairs, consistently counted", lambda d: (d["completeness"]["each_pair"].pop(), d["completeness"].update(pairs=16, fine_cells_that_differ_from_1=32,
             largest_difference=max(abs(x) for p in d["completeness"]["each_pair"] for x in p["c_minus_1"]))), "completeness pairs one"),
            ("a pair whose cells are not neighbors", lambda d: d["completeness"]["each_pair"][2]["cells"].__setitem__(1, [3, 7, 4, 5, 3]), "pairs one"),
            ("a pair whose edge is not between its cells", lambda d: d["completeness"]["each_pair"][2].update(edge=5.0), "pairs one"),
            ("the integrals change by 3.4e-6 with completeness 1", largest("relative_difference_with_completeness_1", 7, 3.4e-6), "c1"),
            ("our flux 6.253e-8", flux(6.253e-8, ref), "flux"), ("Ref. [7]'s flux 6.33e-8", flux(ours, 6.33e-8), "flux"),
            ("R05 off by 1e-7 from the reported integral", largest("relative_difference_from_the_reported", 5, 1e-7), "single"),
            ("double-precision weights", lambda d: d["sixteen_cells"].update(weights_type="float64"), "single"),
            ("a run that is not bit for bit", lambda d: d["the_run_that_wrote_the_weights"].update(bit_for_bit=False), "bit"),
            ("a control that failed", lambda d: d["the_run_that_wrote_the_weights"]["control"].update({"pass": False}), "bit"),
            ("another cross-section array", lambda d: d["the_run_that_wrote_the_weights"]["control"]["arrays"].update(xsec_flat=False), "bit"),
            ("the 135 MeV definition", lambda d: d.update(definition="135 MeV"), "rows undefined completeness largest pairs flux c1 bit single one")):
        d = copy.deepcopy(v2rec("weights139"))
        plant(d)
        if d == v2rec("weights139"):
            ok = False; print(f"  NOT FOUND   weights139 record plant {what}"); continue
        try:
            V2_OVERRIDE["weights139"] = d
            r = dict((x[0], x[1]) for x in evaluate(dict(base)))
        finally:
            V2_OVERRIDE.pop("weights139", None)
        for k in fails.split():
            if r[lab[k][0]]:
                ok = False; print(f"  NOT CAUGHT  weights139 [{k}]: {what}")
            else:
                caught += 1; print(f"  caught      weights139 [{k}]: {what}")
    return caught, ok


def _s6_2d_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """S6-2D: a reworded sentence, a sentence after it, a duplicate, a move to another paragraph of Sec. 6 or to App. A.1
    (after the likelihood caveat, which left Sec. 6 in the trim), ahead of its antecedent, a sentence put before it,
    and Sec. 5.2 saying otherwise must each fail the row; an unrelated edit in Sec. 6
    must leave it passing. Each plant is (what, file, old, new, must_fail, extra) where extra, if set, is a second
    (old, new) replace applied after the first. Returns (caught, ok)."""
    caught, ok = 0, True
    lab = s6_2d_row(base)[0]
    s6 = "sec6_conclusions.tex"
    sent = " " + S6_2D_SENTENCE
    p21 = "so they should not be treated as independent events in a likelihood."  # App. A.1, in its words of 2027-01-01
    p4 = ("The central values support comparisons with generator predictions and the integral benchmark, allowing for the "
          "mismatch with the measured counts and, for the hadronic spectra, for the errors of single bins in simulated data (Sec.~\\ref{sec:hadronic-closure}).")
    prev = S6_2D_PREV  # it opens the paragraph
    for what, f, old, new, must_fail, extra in (
            ("the starting shape left out too", s6, "include a starting-shape term, but not", "include neither a starting-shape term nor", True, None),
            ("a sentence put after it", s6, sent, sent + " These parts are small.", True, None),
            ("Sec. 5.2 says the uncertainties cover the algorithm", "sec5_xsec.tex", "do not cover the dependence on the unfolding algorithm",
             "cover the dependence on the unfolding algorithm", True, None),
            ("the sentence duplicated", s6, sent, sent + sent, True, None),
            ("moved to another paragraph of Sec. 6", s6, sent, "", True, (p4, p4 + sent)),
            ("moved to App. A.1 after the likelihood caveat", s6, sent, "", True,
             ("appD_reproducibility.tex", p21, p21 + sent)),
            ("moved ahead of its sixteen-cell antecedent", s6, prev + sent, sent.strip() + " " + prev, True, None),
            ("a sentence put between it and its antecedent", s6, sent, " The muon cross section is not affected." + sent, True, None),
            ("an unrelated word edit in Sec. 6", s6, "The covariances propagate the specified variations,",
             "The covariances propagate the stated variations,", False, None)):
        ef = extra[0] if extra and len(extra) == 3 else f  # a 3-tuple extra lands in another file
        ex = extra[-2:] if extra else None
        if base[f].count(old) != 1 or (ex and base[ef].replace(old, new).count(ex[0]) != 1):
            ok = False; print(f"  NOT FOUND   s6-2d plant {what}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        if ex:
            trial[ef] = trial[ef].replace(*ex)
        got = dict((r[0], r[1]) for r in evaluate(trial))[lab]
        if must_fail and not got:
            caught += 1; print(f"  caught      s6-2d: {what}")
        elif not must_fail and got:
            caught += 1; print(f"  passed      s6-2d: {what} (row passes)")
        else:
            ok = False; print(f"  WRONG       s6-2d: {what} (row {'passes' if got else 'fails'})")
    return caught, ok

# Batch R9 (the director's ruling, 2026-12-05, on minerva-lib's flux diagnosis, #1721 and #1722): Sec. 2's flux
# constraint and Sec. 3's flux-gap sentences. The texts are the reads' final texts (codex-school2 gpt-6.2-sol and
# agy gemini-4-hydrogen-high, two rounds, state/note-readability-20261204/r9-flux/). The records are pinned by sha256.
# The rows bind only what the records show: no attribution of the 1.2% gap, and no paper for the RHC or IMD inputs.
R9_DIR = "flux-diff-20261205"
R9_PINS = {
    "prov": (f"{R9_DIR}/MAT-CONSTRAINT-PROVENANCE.md", "d208eb9c1cd4609ce312dc12a4ec790e9cbb8a7c6d133b45866d28ffda63cab4"),
    "ref7": (f"{R9_DIR}/REF7-FETCH.txt", "fc7d8d96ba66777a7b2118adca3ad905b75b0b524d10174cbf2559144f8cf810"),
    "cand": (f"{R9_DIR}/compute/candidates.json", "8e05eb24592fbf4f23a057671bdbe3178ce844cb832b6b940f6f70cd276d9a9b"),
    "vfetch": (f"{R9_DIR}/compute/VALENCIA-FETCH.txt", "b2ca313efd5336f62da9f612a2404a163af22adc8f0849455151c0e563588c83"),
}
R9_OVERRIDE = None  # the self-test plants altered records here
R9_GONE = (  # (file, a replaced or never-licensed phrase), each found 0 times in text()
    ("sec2_datasets.tex", "and the neutrino--electron scattering constraint~\\cite{MINERvA:2016iqn,Valencia:2019nue,MINERvA:2021owq}"),
    ("sec3_strategy.tex", "and the neutrino--electron scattering constraint~\\cite{MINERvA:2016iqn,Valencia:2019nue,MINERvA:2021owq}"),
    ("sec3_strategy.tex", "the rest of the difference"),
    ("sec4_closure.tex", "the rest of the difference"),
    ("sec5_xsec.tex", "the rest of the difference"),
    ("sec3_strategy.tex", "comes from the flux constraint"),
    ("sec4_closure.tex", "comes from the flux constraint"),
    ("sec5_xsec.tex", "comes from the flux constraint"),
    ("sec3_strategy.tex", "About a third of the difference"),
    ("sec4_closure.tex", "About a third of the difference"),
    ("sec5_xsec.tex", "About a third of the difference"),
)


@functools.lru_cache(maxsize=1)
def _r9_load() -> dict:
    """Each pinned record's text (cand parsed), or None for a record whose sha does not hold."""
    out = {}
    for k, (rel, pin) in R9_PINS.items():
        raw = (STATE / rel).read_bytes()
        ok = hashlib.sha256(raw).hexdigest() == pin
        out[k] = (json.loads(raw) if k == "cand" else raw.decode()) if ok else None
    return out


def r9_records() -> dict:
    return R9_OVERRIDE if R9_OVERRIDE is not None else _r9_load()


def _r9_bib(s: dict[str, str], key: str) -> str:
    t = s["technote.bib"]
    i = t.find("@article{" + key + ",")
    return t[i:t.find("\n}", i)] if i >= 0 and t.count("@article{" + key + ",") == 1 else ""


def _r9_ppfx(s: dict[str, str]) -> bool:
    return "title   = {{Neutrino flux predictions for the NuMI beam}}" in _r9_bib(s, "MINERvA:2016iqn")


def _r9_mat(s: dict[str, str]) -> bool:
    """MAT at 35097b65 loads the combined fhc+rhc+imd file for the ME playlists (iplaylist 2 and 3), and the record says
    no source names the RHC or IMD publications."""
    p = r9_records()["prov"]
    if p is None:
        return False
    i = p.find("## FluxReweighter.cxx:504–507 at 35097b65ab1680db8058f9ede18fecffdc3a1ea3")
    quote = p[i:p.find("```", p.find("```", i) + 3)] if i >= 0 else ""
    return (all(x in quote for x in ("//Using the combined fhc+rhc+imd constraint", "else if (iplaylist == 2 or iplaylist==3) {",
                                     'filename+="/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt";'))
            and "For ME playlists, MAT at 35097b65 loads the combined FHC + RHC ν-e + IMD constraint file." in p
            and "None of these sources names the publications behind the RHC ν-e or IMD inputs." in p
            and "R9 (2026-12-05): MAT commit 35097b65ab1680db8058f9ede18fecffdc3a1ea3, FluxReweighter.cxx:504-507 (state/flux-diff-20261205/MAT-CONSTRAINT-PROVENANCE.md)."
            in s["records_r11_trim.tex"])  # trim round 2026-12-08: the provenance comment moved with its sentence


def _r9_ref7(s: dict[str, str]) -> bool:
    """Ref. [7] (arXiv:2106.16210) constrains its flux with the nu-e measurement in the same (forward-horn-current) beam
    of its Ref. [19], which is Valencia et al. (arXiv:1906.00111), the bib entries carry those eprints, and the
    note's exposure is forward horn current."""
    r = r9_records()["ref7"]
    return (r is not None and "url: https://arxiv.org/html/2106.16210v4" in r
            and '"an in situ measurement of neutrino scattering off atomic electrons is used, as described in Ref. [19], to constrain the flux prediction."' in r
            and "a measurement of neutrino-electron scattering in the same beam [19]" in r
            and 'Bib [19]: "E. Valencia et al. (MINERvA)' in r and "arXiv:1906.00111 [hep-ex]" in r
            and "eprint  = {2106.16210}" in _r9_bib(s, "MINERvA:2021owq") and "eprint  = {1906.00111}" in _r9_bib(s, "Valencia:2019nue")
            and "The exposure was taken with forward horn current." in text("records_r11_trim.tex", s))  # trim 2026-12-08


def _r9_rows() -> dict | None:
    c = r9_records()["cand"]
    if c is None:
        return None
    return {r["id"]: r for r in c["rows"]} | {"_": c}


def _r9_valencia(s: dict[str, str]) -> bool:
    """Row V is Valencia's published FHC-only constrained flux over 0-100 GeV (the fetch is its 1906.00111 ancillary
    file), row A is the control that reproduces our integral, and V/A - 1 rounds to 0.4%."""
    m, v = _r9_rows(), r9_records()["vfetch"]
    if m is None or v is None:
        return False
    a, V, c = m["A"]["phi_cm2_per_pot"], m["V"]["phi_cm2_per_pot"], m["_"]
    return ("Valencia 2019 published FHC-only nu-e constrained flux, 0-100 GeV" == m["V"]["candidate"]
            and "url: https://arxiv.org/src/1906.00111v3/anc/" in v and "200 bins of 0.5 GeV over 0-100 GeV" in v
            and m["A"]["candidate"].endswith("(MAT; CONTROL)") and abs(a / c["ours"] - 1) < 1e-12
            and f"{100 * (V / a - 1):.1f}" == "0.4")


def _r9_none_rounds(s: dict[str, str]) -> bool:
    """No tested row's integral rounds to Ref. [7]'s printed 6.32e-8, recomputed from each phi, and the record's 6.32
    is the fetched text's."""
    m, r = _r9_rows(), r9_records()["ref7"]
    if m is None or r is None:
        return False
    c = m.pop("_")
    return (c["ref7"] == 6.32e-08 and "which is 6.32 × 10^-8 ± 3.9% per cm 2 per proton on target" in r and len(m) >= 8
            and all(f"{x['phi_cm2_per_pot'] * 1e8:.2f}" != "6.32" for x in m.values()))


def _r9_gap(s: dict[str, str]) -> bool:
    m = _r9_rows()
    return m is not None and _r9_none_rounds(s) and f"{100 * (1 - m['_']['ours'] / m['_']['ref7']):.1f}" == "1.2"


R9_CLAIMS = (
    ("R9-1: the flux prediction with PPFX (MINERvA:2016iqn is the NuMI flux prediction) and an in situ constraint",
     "records_r11_trim.tex", "We use the flux prediction distributed with MINERvA's public data release, which includes the PPFX hadron-production reweighting of the NuMI simulation~\\cite{MINERvA:2016iqn} and an in situ flux constraint.",
     _r9_ppfx),
    ("R9-2: MAT 35097b65 loads the combined FHC+RHC nu-e + IMD constraint for the ME playlists (MAT-CONSTRAINT-PROVENANCE.md)",
     "records_r11_trim.tex", "For the medium-energy run periods, the version of the MINERvA Analysis Toolkit that we use loads a combined constraint based on neutrino--electron scattering in the forward- and reverse-horn-current beams and on inverse muon decay.",
     _r9_mat),
    ("R9-3: Ref. [7] reports using Valencia's FHC nu-e measurement to constrain its flux (REF7-FETCH.txt)", "records_r11_trim.tex",
     "Ref.~\\cite{MINERvA:2021owq} reports using the forward-horn-current neutrino--electron scattering measurement of Ref.~\\cite{Valencia:2019nue} to constrain its flux prediction.",
     _r9_ref7),
    ("R9-4: the same in Sec. 3 (REF7-FETCH.txt)", "records_r13_sec5.tex",
     "Ref.~\\cite{MINERvA:2021owq} reports constraining its flux prediction with the neutrino--electron scattering measurement of Ref.~\\cite{Valencia:2019nue}.",
     _r9_ref7),
    ("R9-5: Valencia's published constrained flux is 0.4% above ours over 0-100 GeV (candidates.json V vs A)", "records_r13_sec5.tex",
     "Over 0--100~GeV, the constrained flux that Ref.~\\cite{Valencia:2019nue} published for the exposure of that measurement integrates to $0.4\\%$ above ours.",
     _r9_valencia),
    ("R9-6: no tested construction rounds to Ref. [7]'s 6.32e-8 (candidates.json, every row)", "records_r13_sec5.tex",
     "None of the flux constructions we tested gives an integral that rounds to the value quoted in Ref.~\\cite{MINERvA:2021owq}.",
     _r9_none_rounds),
    ("R9-7: the 1.2% gap is left unexplained by those tests (candidates.json ours vs ref7)", "records_r13_sec5.tex",
     "These tests leave the $1.2\\%$ gap unexplained.", _r9_gap),
)


def r9_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    out = []
    for lab, f, sent, fact in R9_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = fact(sources)
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, OSError, AttributeError) as e:
            good = False
            print(f"  R9 record error: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    left = [(f, p) for f, p in R9_GONE if text(f, sources).count(p)]
    out.append(("R9-GONE: the old Sec. 2 citation list and the unlicensed attributions are absent", not left,
                f"{len(R9_GONE) - len(left)} of {len(R9_GONE)} absent" + (f"; found {left}" if left else "")))
    return out


# Batch R10 (QUAD4-PUB), the director's ruling of 2026-12-05 on LR's record (#1727): codex-school2 confirm (gpt-6.2-sol)
# ACCEPT (state/note-readability-20261204/r10-r11/). The records are pinned by sha256 and the printed numbers are
# recomputed from their fields. R11 (REGCOV) was withdrawn from #1739 by the director, 2026-12-05: its region (a)
# ratio is essentially Tune v1's overall normalization, so it returns with a normalization-free contrast.
R10_FD = "measurement-paper/5d-community-20261024/fd"
R10_PINS = {
    "quad4": (f"{R10_FD}/quad4-pub-20261205/run-2/quad4.json", "a1288f09ca036880020825b5cf7f840b37a411edff7e09e915567f3bd6ef6240"),
    "qdesign": (f"{R10_FD}/quad4-pub-20261205/DESIGN.md", "770197571dde20ee6c181b5bd329f4fcbfe7cde456fe24fa9fd16143963f18ea"),
    "qcode": (f"{R10_FD}/quad4-pub-20261205/quad4_pub.py", "730a61ea3d031a70435c6ec4aa1691387e792ed0656584df4ca1a92c87614c3f"),
}
R10_OVERRIDE = None  # the self-test plants altered records here


@functools.lru_cache(maxsize=1)
def _r10_load() -> dict:
    out = {}
    for k, (rel, pin) in R10_PINS.items():
        raw = (STATE / rel).read_bytes()
        if hashlib.sha256(raw).hexdigest() != pin:
            out[k] = None
        elif k == "quad4":
            out[k] = json.loads(raw)
        else:
            out[k] = raw.decode()
    return out


def r10_records() -> dict:
    return R10_OVERRIDE if R10_OVERRIDE is not None else _r10_load()


def _gencmp_rule_src() -> str:
    return (HERE.parents[1] / "nd-unfolding/fd_gencmp.py").read_text()


def _r10_diffs(s: dict[str, str]) -> bool:
    """d = S16 - S_pub over S_pub per quadrant, recomputed, printed to two decimals with its sign, in QA..QD order,
    which is the table's R00-R15 order; PUB is MINERvA:2021owq; every control passed."""
    d = r10_records()["quad4"]
    if d is None:
        return False
    q = d["quadrants"]
    pct = [100 * (q[k]["sixteen"]["S16"] - q[k]["published"]["S"]) / q[k]["published"]["S"] for k in ("QA", "QB", "QC", "QD")]
    cells = [q[k]["sixteen"]["cells"] for k in ("QA", "QB", "QC", "QD")]
    return ([f"{x:+.2f}" for x in pct] == ["+1.15", "+0.12", "-0.85", "+2.43"]
            and all(abs(x - q[k]["d_pct"]) < 1e-9 for x, k in zip(pct, ("QA", "QB", "QC", "QD")))
            and cells == [[f"R{4 * i + j:02d}" for j in range(4)] for i in range(4)]
            and all(c.get("pass") is True or (c.get("pass") is None and c and all(v.get("pass") is True for v in c.values()))
                    for c in d["controls"].values())
            and "the note's Ref. MINERvA:2021owq" in (r10_records()["qdesign"] or ""))


def _r10_rule(s: dict[str, str]) -> bool:
    """QUAD4's rule is fd_gencmp.rule's two-sigma test, the one Appendix C's comparison without a constructed
    cross-covariance reports: the same bound line in both codes, the record's rule string, and appC's sentence."""
    r = r10_records()
    line = "lo, hi = 2 * abs(s16 - slow), 2 * np.sqrt(s16 ** 2 + slow ** 2)"
    return (r["quad4"] is not None and r["qcode"] is not None and line in r["qcode"] and line in _gencmp_rule_src()
            and "agree |d| <= 2|s16 - spub|; agree below a correlation |d| <= 2 sqrt(s16^2 + spub^2)" in r["quad4"]["rule"]
            and "Without this constructed cross-covariance, the two low-$p_T$ quadrants agree at every assumed correlation." in text("records_noteapp_supplementary.tex", s))


def _r10_outcomes(s: dict[str, str]) -> bool:
    """Recomputed from d and the two sigmas: QA-QC agree at rho = 1 (so at every rho), QD only below rho*, which
    rounds down to 0.98; QD is R12-R15, the high-pT, high-p|| quadrant (sec5's fourth-quadrant sentence)."""
    d = r10_records()["quad4"]
    if d is None:
        return False
    out = {}
    for k, x in d["quadrants"].items():
        a, b, dd = x["sixteen"]["sigma16"], x["published"]["sigma"], x["d"]
        out[k] = ("agree" if abs(dd) <= 2 * abs(a - b) else "agree below a correlation" if abs(dd) <= 2 * math.sqrt(a * a + b * b)
                  else "differ", (a * a + b * b - dd * dd / 4) / (2 * a * b))
    qd = out["QD"][1]
    return (all(out[k][0] == "agree" == d["quadrants"][k]["outcome"] for k in ("QA", "QB", "QC"))
            and out["QD"][0] == "agree below a correlation" == d["quadrants"]["QD"]["outcome"]
            and abs(qd - d["quadrants"]["QD"]["rho_star"]) < 1e-9 and 0.98 <= qd < 0.99
            and "At high $p_T$ and high $p_\\parallel$, a fourth selects" in text("records_r11_trim.tex", s))  # trim 2026-12-08


def _r10_nojoint(s: dict[str, str]) -> bool:
    r = r10_records()
    return (r["qdesign"] is not None and r["quad4"] is not None
            and "No cross covariance can be formed, because the publication's universes and replicas are not public" in r["qdesign"]
            and "No joint statistic." in r["quad4"]["rule"])


R10_CLAIMS = (
    ("R10-1: the four quadrant differences from MINERvA's published result, +1.15/+0.12/-0.85/+2.43% (quad4.json, recomputed)",
     "records_r13_sec5.tex", "Relative to MINERvA's published result~\\cite{MINERvA:2021owq} summed into the same four muon quadrants, the sixteen-cell sums differ by $+1.15\\%$, $+0.12\\%$, $-0.85\\%$, and $+2.43\\%$, in the order of Table~\\ref{tab:five-dimensional-regions}.",
     _r10_diffs),
    ("R10-2: the rho scan and the two-sigma test are fd_gencmp.rule's, as App. C's comparison without a cross-covariance",
     "records_r13_sec5.tex", "As in the comparison without a constructed cross-covariance in the records companion~\\cite{NoteRecords2026}, Sixteen-cell uncertainties and the muon-quadrant comparison, we scan the assumed correlation between the two results from 0 to 1 and require each difference to lie within twice its combined uncertainty.",
     _r10_rule),
    ("R10-3: QA-QC agree at every correlation, QD below 0.98 (rho* 0.9815), recomputed", "records_r13_sec5.tex",
     "The first three quadrants agree at every assumed correlation, and the high-$p_T$, high-$p_\\parallel$ quadrant agrees below a correlation of 0.98.",
     _r10_outcomes),
    ("R10-4: no joint chi2 without MINERvA's universes (quad4 DESIGN.md, the record's rule)", "records_r13_sec5.tex",
     "No joint $\\chi^2$ can be formed, since the cross-covariance between the two results needs MINERvA's universes, which are not public.",
     _r10_nojoint),
)


def r10_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    out = []
    for lab, f, sent, fact in R10_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = fact(sources)
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, OSError, AttributeError) as e:
            good = False
            print(f"  R10 record error: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    return out


# Batch R11 v4 (REGCOV regional shares; the director's approval of 2026-12-05 with his added clause and JE's fit
# edits; no further read under the stop rule, because v4 only applies the two read families' corrections). Records:
# shape/run-1/shape.json (v1.2, field-standard), shape/resp/run-1/resp.json (v1.3, with the energy-response term),
# shape/README.md (the decisions), and regions-2/regions.json for the region definitions, all pinned by sha256.
# The printed numbers are recomputed from their fields. It replaces the withdrawn R11 v1.1.
R11_FD = "measurement-paper/5d-community-20261024/fd/regcov-20261205"
R11_PINS = {
    "shape": (f"{R11_FD}/shape/run-1/shape.json", "95c704de2cb40207bcbd821d97db7821fdaed4da23df9cf2c0d085d5f49dfd21"),
    "resp": (f"{R11_FD}/shape/resp/run-1/resp.json", "118967170bd0b3c105c80918f5d53cdacde4e9ad5f61b67bd10320c483aa4423"),
    "sreadme": (f"{R11_FD}/shape/README.md", "100a01e95820d650cf3ba225bbab2b2339addeaea95d35e85f8d5fb939d1fbf3"),
    "regions": (f"{R11_FD}/regions-2/regions.json", "5b333635650b120b849da879493596ce5a49f00e3d89c572010a755f4d00c88b"),
}
R11_OVERRIDE = None  # the self-test plants altered records here
R11_GONE = ("low-recoil discrepancy", "kinematic excess", "multinucleon deficit", "DIS", "$z=2.0", "$z=1.9$",
            "no region's share", "in each region")  # the last two: the director's scope ruling (v1.4's control region c1)
R11_REG = ("a", "a1", "a2", "b")


@functools.lru_cache(maxsize=1)
def _r11_load() -> dict:
    out = {}
    for k, (rel, pin) in R11_PINS.items():
        raw = (STATE / rel).read_bytes()
        out[k] = None if hashlib.sha256(raw).hexdigest() != pin else (raw.decode() if k == "sreadme" else json.loads(raw))
    return out


def r11_records() -> dict:
    return R11_OVERRIDE if R11_OVERRIDE is not None else _r11_load()


def _r11_sh(r: str) -> dict:
    return r11_records()["shape"]["shape"]["regions"][r]


def _r11_rp(r: str) -> dict:
    return r11_records()["resp"]["resp"]["regions"][r]


def _r11_def(r: str) -> dict:
    return r11_records()["regions"]["regions"]["regions"][r]["definition"]


def _r11_total(s: dict[str, str]) -> bool:
    t = r11_records()["shape"]["shape"]["total"]
    return f"{t['f_T_over_g_T_tune']:.2f}" == "1.13" and abs(t["f_T"] / t["g_T_tune"] - t["f_T_over_g_T_tune"]) < 1e-12


def _r11_share(s: dict[str, str]) -> bool:
    sh, rd = r11_records()["shape"]["shape"], r11_records()["sreadme"]
    return (sh["caveat"].endswith("the normalization term cancels in each share")
            and "A common normalization cancels in it, and with it the common part of the flux uncertainty." in rd)


def _r11_combines(s: dict[str, str]) -> bool:
    c = r11_records()["resp"]["resp"]["caveat"]
    return ("statistical replicas and systematic universes, laterals, normalization and seeds, with the energy-response term (four species) added" in c
            and all(set(_r11_rp(r)["species_share_shift_rel"]) == {"proton", "meson", "em", "other"} for r in R11_REG))


def _r11_omits(s: dict[str, str]) -> bool:
    c = r11_records()["resp"]["resp"]["caveat"]
    return "without the inflation, prior-shape or run-period terms of the reported covariance (which has no bias term)" in c


def _r11_nocov(s: dict[str, str]) -> bool:
    return "and without a coverage test" in r11_records()["resp"]["resp"]["caveat"]


def _r11_none2(s: dict[str, str]) -> bool:
    """Every region's combined |z| against Tune v1 is below 2 and classed consistent with the normalization."""
    return all(abs(_r11_rp(r)["z_shape_combined_tune"]) < 2 and _r11_rp(r)["wording_class"] == "CONSISTENT-WITH-NORMALIZATION"
               for r in R11_REG)


def _r11_a(s: dict[str, str]) -> bool:
    a, ap = _r11_sh("a"), _r11_rp("a")
    return (_r11_def("a") == {"eavail": [0.0, 0.4], "q3": [0.4, 1.2]} and f"{ap['r']:.3f}" == "0.181" and ap["r"] == a["r"]
            and f"{100 * ap['rel_sigma_r_combined']:.1f}" == "2.9" and f"{a['rho_tune']:.3f}" == "0.183"
            and f"{ap['z_shape_combined_tune']:.2f}" == "-0.28"
            and abs((ap["r"] - a["rho_tune"]) / ap["sigma_r_combined"] - ap["z_shape_combined_tune"]) < 0.01)


def _r11_a1(s: dict[str, str]) -> bool:
    x = _r11_rp("a1")
    return (_r11_def("a1") == {"eavail": [0.0, 0.4], "q3": [0.4, 0.6]} and _r11_def("a2") == {"eavail": [0.0, 0.4], "q3": [0.6, 1.2]}
            and f"{100 * (1 - x['double_ratio_tune']):.1f}" == "3.3" and f"{100 * x['sigma_double_ratio_combined_tune']:.1f}" == "2.3"
            and f"{x['z_shape_combined_tune']:.2f}" == "-1.46")


def _r11_a1_field(s: dict[str, str]) -> bool:
    x = _r11_rp("a1")
    sh = x["species_share_shift_rel"]
    return (x["wording_class_field_v12"] == "SHARE-BELOW-MODEL" and x["class_changed_by_response"] is True
            and _r11_sh("a1")["z_shape_tune"] <= -2 and max(sh, key=lambda k: abs(sh[k])) == "proton")


def _r11_a2(s: dict[str, str]) -> bool:
    x = _r11_rp("a2")
    return f"{x['z_shape_combined_tune']:.2f}" == "0.21" and abs(x["z_shape_combined_tune"]) < 1


def _r11_b(s: dict[str, str]) -> bool:
    b, bp = _r11_sh("b"), _r11_rp("b")
    return (_r11_def("b") == {"W": [1.8, 100.0], "eavail": [1.5, 100.0]} and f"{bp['r']:.3f}" == "0.380"
            and f"{100 * bp['rel_sigma_r_combined']:.1f}" == "2.6" and f"{100 * (bp['double_ratio_tune'] - 1):.1f}" == "5.4"
            and f"{b['rho_tune']:.3f}" == "0.361" and f"{100 * bp['sigma_double_ratio_combined_tune']:.1f}" == "2.8"
            and f"{bp['z_shape_combined_tune']:.2f}" == "1.95")


def _r11_b_field(s: dict[str, str]) -> bool:
    x, b = _r11_rp("b"), _r11_sh("b")
    sh = x["species_share_shift_rel"]
    return (f"{100 * b['rel_sigma_r']:.1f}" == "0.8" and x["wording_class_field_v12"] == "SHARE-ABOVE-MODEL"
            and x["class_changed_by_response"] is True and b["z_shape_tune"] >= 2 and max(sh, key=lambda k: abs(sh[k])) == "meson")


def _r11_near(s: dict[str, str]) -> bool:
    return 1.9 <= _r11_rp("b")["z_shape_combined_tune"] < 2


def _r11_nuwro(s: dict[str, str]) -> bool:
    a, ap = _r11_sh("a"), _r11_rp("a")
    return (f"{a['rho_nuwro_ch']:.3f}" == "0.172" and f"{ap['z_shape_combined_nuwro_ch']:.2f}" == "1.72"
            and abs(ap["z_shape_combined_nuwro_ch"]) < 2 and "nuwro_ch" in a["printed_predictions"]
            and "nuwro_ch" not in _r11_sh("b")["printed_predictions"])


def _r11_count(s: dict[str, str]) -> bool:
    return ((_fv(s, "ll5d-njoint-min"), _fv(s, "ll5d-njoint-max"), _fv(s, "ll5d-ntoys")) == ("1", "14", "300")
            and "The initial score uses $\\Csub$, with unscaled $V_{\\mathrm{stat+syst}}$ and without the response and run-period terms." in text("records_r12_sec4.tex", s)
            and "We tested the \\SI{135}{MeV} version with \\fvval{ll5d-ntoys} pseudo-experiments at each of the held-out tunes of Sec.~\\ref{sec:particle-level-simulations}. Without the uncertainty scaling of Sec.~\\ref{sec:uq-summed-scaling} and the terms for the energy response and the run periods, its $68\\%$ joint region contained the truth only \\fvval{ll5d-njoint-min} to \\fvval{ll5d-njoint-max} times, not the expected 200 or so." in text("records_r20_sec1to6_202701.tex", s))

def _r11_four(s: dict[str, str]) -> bool:
    """The paragraph's "four regions" are exactly the regions the v1.3 and v1.2 records carry (the director's scope
    ruling of 2026-12-05: v1.4 adds control regions that this paragraph does not cover)."""
    rp, sh = r11_records()["resp"]["resp"]["regions"], r11_records()["shape"]["shape"]["regions"]
    return (set(rp) == set(sh) == set(R11_REG) and _r11_def("a2")["q3"][0] == _r11_def("a1")["q3"][1] == 0.6
            and _r11_def("a1")["eavail"] == _r11_def("a2")["eavail"] == _r11_def("a")["eavail"])


R11_SENT = (
    ("R11-1: the five-dimensional total is 1.13 times Tune v1's (shape.total)", "Over the full measured phase space, the integrated cross section of the five-dimensional result is 1.13 times that of MINERvA Tune v1.", _r11_total),
    ("R11-2: a share removes the common normalization and the common flux part (shape caveat, README)", "Dividing each of their integrals by that total removes the common normalization, including the common part of the flux uncertainty.", _r11_share),
    ("R11-3: field-standard plus the four-species energy-response term (resp caveat, species)", "The uncertainty on each of these shares combines the field-standard covariance (statistical replicas, systematic universes, laterals, normalization and seeds, where the normalization cancels in a share) with the note's energy-response term for proton, meson, electromagnetic and other deposits.", _r11_combines),
    ("R11-4: no inflation, prior-shape or run-period term (resp caveat)", "It omits the reported covariance's inflation, which is defined only on the sixteen cells, and its prior-shape and run-period terms, which as positive covariance terms can only widen it at fixed central values.", _r11_omits),
    ("R11-5: no coverage test (resp caveat)", "No coverage test has been made for this uncertainty.", _r11_nocov),
    ("R11-6: each of the four regions |z| < 2 against Tune v1, consistent with the normalization (resp)", "With it, none of the four regions has a share that differs from Tune v1's by two or more standard uncertainties ($|z|<2$, with $z$ the share difference over its uncertainty), so the result's excess over Tune v1 in each of these four regions is consistent with the overall normalization difference.", _r11_none2),
    ("R11-7: region a, 0.181 +- 2.9% against 0.183, z -0.28 (resp, shape, regions definition)", "In the low-recoil region $E_{\\mathrm{avail}}<0.4~\\mathrm{GeV}$, $0.4\\leq q_3<1.2~\\mathrm{GeV}/c$, the result's share of the total is 0.181 with a $2.9\\%$ relative uncertainty, against Tune v1's 0.183 ($z=-0.28$, not a calibrated significance).", _r11_a),
    ("R11-8: a1, 3.3% +- 2.3% below Tune v1, z -1.46 (resp)", "Of its two subregions split at $q_3=0.6~\\mathrm{GeV}/c$, the lower has a share $3.3\\%\\pm2.3\\%$ (relative) below Tune v1's ($z=-1.46$, not a calibrated significance).", _r11_a1),
    ("R11-9: a1 field-only class below, changed by the response term, mostly protons (resp)", "With the field-standard uncertainty alone it would have been classed below Tune v1, and the energy-response term, chiefly the proton response, changed that.", _r11_a1_field),
    ("R11-10: a2 within its uncertainty, z 0.21 (resp)", "The upper subregion's share is within its uncertainty of Tune v1's ($z=0.21$, not a calibrated significance).", _r11_a2),
    ("R11-11: region b, 0.380 +- 2.6%, 5.4% above 0.361, ratio +- 2.8%, z 1.95 (resp, shape, regions definition)", "In the region $E_{\\mathrm{avail}}\\geq1.5~\\mathrm{GeV}$, $W\\geq1.8~\\mathrm{GeV}$, the result's share of 0.380, with a $2.6\\%$ relative uncertainty, is nominally $5.4\\%$ above Tune v1's 0.361, and the ratio of the two shares has an uncertainty of $2.8\\%$ ($z=1.95$, not a calibrated significance).", _r11_b),
    ("R11-12: b field-only 0.8% and class above, changed by the response term, mostly mesons (shape, resp)", "With the field-standard uncertainty alone, $0.8\\%$ on this share, it would have been classed above Tune v1, and the energy-response term, chiefly the meson response, changed that.", _r11_b_field),
    ("R11-13: b close to the two-uncertainty threshold (1.9 <= z < 2)", "This share lies close to the two-uncertainty threshold.", _r11_near),
    ("R11-14: NuWro on CH, region a only, 0.172, z 1.72 (shape, resp)", "NuWro 21.09 on hydrocarbon, in the generator's own kinematic definitions, gives a low-recoil share of 0.172, also within two uncertainties of the result's ($z=1.72$, not a calibrated significance).", _r11_nuwro),
    ("R11-15: the z values are not calibrated significances (no coverage test)", "These $z$ values are not calibrated significances.", _r11_nocov),
    ("R11-16: the initial sixteen-cell score's 1-14 of 300 (ll5d macros, sec5:169)", "For comparison, the initial sixteen-cell score, with the unscaled statistical-and-systematic covariance and without the response and run-period terms, gave joint regions that contained the truth in \\fvval{ll5d-njoint-min} to \\fvval{ll5d-njoint-max} of \\fvval{ll5d-ntoys} draws across both held-out tunes and band variants (Sec.~\\ref{sec:sixteen-cell-closure-tunes}).", _r11_count),
    ("R11-17: the four regions examined are the records' four (a, a1, a2, b in resp and shape; definitions in regions-2)",
     "We examine four regions: the low-recoil region, its two subregions, and the high-$E_{\\mathrm{avail}}$, high-$W$ region.", _r11_four),
)


def r11_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    out, t = [], text("records_r13_sec5.tex", sources)  # Sec. 5 rewrite 2026-12-08: the paragraph is kept verbatim there
    for lab, sent, fact in R11_SENT:
        n = t.count(sent)
        try:
            good = fact(sources)
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, OSError, AttributeError) as e:
            good = False
            print(f"  R11 record error: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    i = t.find(R11_SENT[0][1])
    para = t[i:t.find("\\subsubsection{Simulation-calibrated tests", i)] if i >= 0 else ""
    left = [p for p in R11_GONE if p in para]
    out.append(("R11-GONE: no withdrawn label, no 'DIS' or 'multinucleon', region b's z kept at two decimals",
                bool(para) and not left and para.count("not a calibrated significance") == 5,
                f"paragraph found {bool(para)}; {para.count('not a calibrated significance')} tags" + (f"; found {left}" if left else "")))
    return out


# C-PUBLISH guard (the director's ruling of 2026-12-05, part (1) of binding (b)). v1 keeps 135 MeV throughout
# (DECISION-20261206), so the manifest is the all-LABEL-135 one (#1771), and binding (b) proper is for v2. check_sec4
# itself pins the EAVAIL139-V1 C-PUBLISH manifest and applies its anchor rule in-process: every note_sites anchor must
# occur exactly once in its file's text(). A note batch that moves an anchor then fails here, not only in
# record-checks' build_manifest step. The row fails closed: on a missing manifest, a sha mismatch, an empty site list
# or a site count other than the pinned one.
CPUB_REL = "v2-20261130/eavail139/option-r/c-publish/manifest.tsv"
# Re-pinned 2026-12-07 (Sec. 6 Conclusions): literal:46's three Tier 3 sites move to their fived16-prr copies (net 0),
# and the rebuild adds the six sec2_datasets.tex prints of cmodel-gibuu-enu, f1-tune-ar23 and f1-tune-g18 that gap 1
# (bfb5bae2) added; and literal:28 gains sec3_strategy.tex's "at most 0.054" (sec:result-uses, 6ec8d188): 2386 + 6 + 1
# = 2393.
# Re-pinned 2026-12-07 (gap 4 withdrawn, 0752acdc, and Joseph's Sec. 6 trim, bb01e019): Sec. 5.1's footnote prints
# cr-QA..QD-s16 and -s2 and cr-QC-dpct again, so the four bare cr-Q*-s2 anchors (now x2) become eight context sites and
# the four s16 and one dpct prints add five (+9); Sec. 6's rounding sentence (literal:28) and joint-test paragraph
# (literal:33) are dropped (-2); literal:46's Sec. 6 site splits into Sec. 6's "points to this transfer." and Sec. 3.1's
# "This transfer has not been validated." (+1); literal:29's two Sec. 6 sites move onto the undercoverage clause (0):
# 2393 + 9 - 2 + 1 = 2401 (built sha256 719f1762). Merged with main's note-column renames (b7d964415, f3ac5609 there:
# eight note cells name sec5_xsec.tex for the deleted sec5_multidim.tex and sec4_higherdim.tex), rebuilt: the same
# 2401 sites, and the manifest differs from 719f1762 only in those eight note-column tokens.
# Re-pinned 2026-12-08 (trim round, director-note): the rewritten Secs. 2, 3.2 and 3.3 print fewer value sites
# (sec3_strategy.tex 40 -> 24, sec2_datasets.tex 103 -> 104), and their earlier wording, kept verbatim in
# records_r11_trim.tex (added to the builder's records list), carries 57: 2401 - 16 + 1 + 57 = 2443. items.tsv's
# literal sites 01, 13, 15 and 18 follow their sentences (into the new text where it still prints them, and into the
# records copy). build-report.tsv is unchanged.
# Re-pinned 2026-12-08 (Sec. 4 rewrite, director-note): the rewritten Sec. 4 prints fewer value sites (sec4_closure.tex
# 50 -> 17), Sec. 3's rounding sentence left (sec3_strategy.tex -1), App. D.1's rounding paragraph adds one
# (appD_reproducibility.tex +1), and the earlier wording, kept verbatim in records_r12_sec4.tex (added to the builder's
# records list), carries 51: 2443 - 33 - 1 + 1 + 51 = 2461. items.tsv's literal sites 17, 24, 25, 26, 28 and 46 follow
# their sentences (into the new text where it still prints them, and into the records copy). build-report.tsv is
# unchanged.
# Re-pinned 2026-12-08 (Sec. 5 rewrite, director-note): the rewritten Sec. 5 prints fewer value sites (sec5_xsec.tex
# 160 -> 132), and its earlier wording, kept verbatim in records_r13_sec5.tex (added to the builder's records list),
# carries 70: 2461 - 28 + 70 = 2503. items.tsv's literal sites 03, 04, 05, 09, 10, 16, 29, 30, 33 and 47 follow their
# sentences (into the new text where it still prints them, and into the records copy). build-report.tsv is unchanged.
# Re-pinned 2026-12-08 (Sec. 4.1 joint sentence, Joseph): sec4_closure.tex prints \lrval{cov2d-ntoys} in place of
# \lrval{cov2d-ar23-joint} and \lrval{cov2d-g18-joint}; the ar23old and g18old rows gain that site, the ar23 and g18
# rows lose theirs: 2503 sites, unchanged.
# Re-pinned 2026-12-09 (Q1, Sec. 5.2's definition-ratio passage, note-exec; director-note's rulings of 2026-12-09):
# make_values_fived16.py gains three readouts (defratio, ascfig, re1asc) and items.tsv their with-arm rows (D392,
# LABEL-135) and nopl rows. sec5_xsec.tex prints ascdef-lo, ascdef-hi, ascdef-corr-lo and ascdef-corr-hi once each:
# defratio owns all four sites, ascfig and re1asc the two corr sites: 2503 + 4 + 2 + 2 = 2511. Six rows are added and
# no earlier row changes (233 -> 239 rows; was sha256 122738b2). build-report.tsv is unchanged.
# 2026-12-10 (Joseph, App. A round 1; DECISION-20261210-joseph-appA-round1.md; laptop director's OK on the regeneration):
# Table 5 and App. A's deposit-notation subsection left the note, taking 5 appD sites (fived16:with:eav#public,
# landed:record:re2partc, literal:23, literal:28, literal:37); manifest rebuilt by build_manifest.py, 2503 -> 2498 sites,
# nothing added. Was 122738b2ee480e05..., 2503.
# 2026-12-10 (App. A round 1, records copy): the replaced App. A wording is kept verbatim in records_r14_appA.tex (added
# to the builder's records list), as in the Sec. 4 and Sec. 5 rounds; items.tsv's literal sites 23, 28 and 37 follow their
# sentences into it. It carries 6 sites: the 5 that left the note plus the earlier deposit-scope paragraph's second
# q-ncells print (the reworded A.1 paragraph keeps its own): 2498 + 6 = 2504. Was b4ec5112eb07132040a0650859d889b60226b68fd56f834a68612984232dd38b, 2498.
# 2026-12-10 (Q1 merged with App. A round 1, note-exec): the rebuilt manifest keeps Q1's six rows and
# 8 sites and App. A round 1's changes: 2504 + 8 = 2512 sites, 239 rows (build_manifest.py --strict). Was 239db3d7, 2504.
# 2026-12-10 (caption round, note-exec Q7; director-note's rulings): the earlier captions of Figs. bkg-residual-note,
# runperiod-steps, muon-projections, fived16-headline and sixteen-cell-generator-residuals are kept verbatim in
# records_r15_captions.tex (added to the builder's records list). Its copy of the fived16-headline caption prints f-R07,
# f-R14 and f-unit: fived16:nopl:g gains 3 sites and fived16:with:g 2. Table sixteen-cell-cross-sections' site
# 'per nucleon and' moves to 'per nucleon and,' (its caption names the Reported column): 2504 + 5 = 2509, 233 rows.
# Was 239db3d7, 2504.
# 2026-12-10 (caption round merged with Q1 #1991, note-exec): Q1's six rows and 8 sites (2512, d6b2bbc6) plus
# this branch's 5 caption-round sites: 2512 + 5 = 2517 sites, 239 rows (build_manifest.py --strict; the rebuild equals the
# auto-merged file). Was d6b2bbc6, 2512 on main; d6291307, 2509 on this branch.
# 2026-12-11 (Q10, note-exec): Figs. fived16-headline and sixteen-cell-generator-residuals merged into one figure. Its
# caption prints f-R04 beside f-R07 and f-R14 (the labeled values): fived16:nopl:g and fived16:with:g each gain 1 site,
# 2517 + 2 = 2519, 239 rows. items.tsv's literal:12#values and #undercoverage (the old fived16-headline caption) move
# their site to the merged caption's opening, "\caption{All three hydrocarbon predictions" (build_manifest.py --strict).
# Was 53521a64, 2517.
# 2026-12-12 (Q12, note-exec): Fig. bkg-residual-note shows the multidimensional refined estimator. items.tsv's literal:18
# moves its site 'within $0.11\%$--$0.24\%$' (the low-capacity control) to the new appendix, app_bkg_closure.tex (added to
# the builder's note list), and gains Sec. 3.2's two new sites of the same receipt (s5e assess_receipt points.nominal):
# 'comes within $0.09\%$', 'is off by more than $0.10\%$' and 'by more than 2.7 standard errors of its mean':
# 2512 + 3 = 2515, 239 rows
# (build_manifest.py --strict). Was 363f0f09, 2512.
# 2026-12-13 (Q12b, note-exec): the appendix app_bkg_closure.tex is withdrawn (one-appendix structure). literal:18
# drops its site there; its verbatim records copy 'residuals to $0.11\%$--$0.24\%$' (records_r11_trim.tex) was already
# a site: 2515 - 1 = 2514, 239 rows (build_manifest.py --strict). Was 593799af, 2515.
# 2026-12-19 (Sec. 6/4 wording, note-exec; Joseph via desk 2026-12-19T10:25:56Z, "1 all 2 add 3 yes"): items.tsv's
# literal:29#bars and #undercoverage move their sec6 site to "the joint regions rarely or never cover the truth, with
# bias part of the cause" (A), and literal:26 its sec6 site to "... on the same data" (B). Sec. 4.3 now prints
# \fvval{trig-p} and \fvval{trig-z} (E1): fived16:nopl:f0, nopl:f0b, with:f0 and with:f0b each gain 2 sites. Sec. 6
# prints \fvval{cr-QC-dpct} (F): fived16:with:cr#differences gains 1. 2514 + 9 = 2523, 239 rows
# (build_manifest.py --strict). Was bdf32b34, 2514.
# 2026-12-19 (note accuracy, DIR-RULING-NOTE-ACCURACY-STANDING-OK-1219): Sec. 4.2's marginal sentence now reads "the
# added marginals leave small residuals, $1.84\%$ for available energy ...", so literal:17's sec4 anchor moves from
# "available energy to $1.84\%$" to "$1.84\%$ for available energy". Same site count, 2523, 239 rows
# (build_manifest.py --strict). Was 5de94ee4, 2523.
# Re-pinned 2026-12-22 (the 139.57 MeV text, DECISION-20261222-joseph-sec2-pion-mass.md; tier3-design's V2-GROUPD-1222):
# literal:37 and the four literal:39 rows move to anchors in the new sentences, and the sites that left with the cut sentences take the count from 2523 to 2517, 239 rows
# (build_manifest.py --strict). Was d85a7142, 2523.
# 2026-12-22, the director's ruling on PHASE2-SCOPE.md: gover leaves make_values_fived16.py, so its two rows and the four g3d-
# values' sites in each arm go (2517 - 8 = 2509); g135 and gdefs135, the 135 MeV pins e2 is checked against, add four rows that
# print nothing (239 - 2 + 4 = 241 rows, build_manifest.py --strict). Was fe120ff0, 2517.
# Re-pinned 2026-12-23 (version 2): values_note.tex is the builder's third source, with the disposition VERSION-2 and
# the note: items; the anchors of the version 2 text follow their sentences: 2509 -> 2523 sites, 241 -> 275 rows
# (build_manifest.py --strict). Was ad383a63, 2509.
# Re-pinned 2026-12-23 (Fig. 2 and App. D at 139.57 MeV): 275 -> 276 rows, 2523 -> 2526 sites (build_manifest.py --strict).
# Was bf0512aa, 2523.
# Re-pinned 2026-12-23 (NuWro on hydrocarbon, the shares at 139.57 MeV): 276 -> 278 rows, 2526 -> 2527 sites (build_manifest.py --strict).
# 2026-12-23 (last text round): literal:61 (the 2019 flux) +2, literal:62 (the missed-event test) +5, literal:46 -1. Was 0ee68284, 2527.
# 2026-12-23 (the shorter text): items literal:01, 12, 17, 29, 52, 55, 56 moved with their sentences, literal:63 new. Was 87d186dc, 2533.
# 2026-12-23 (the folding check): literal:64 and literal:65 new. Was b2921944, 2540.
# 2026-12-24: two single ratios left Sec. 5.2 and its caption (tier3-design, part A), so 11 anchors went. Was 6ca53215, 2564.
# 2026-12-24: Sec. 4 rewritten, the muon tests moved to App. A.5, and one more value printed there (literal:12, 54, 55, 69; fived16:with:t2ag18). Was e7ed286c, 2574.
# 2026-12-25: the closure values at 139.57 MeV (note:v2:closure), and the definition of pseudo-experiments in Sec. 3 (literal:12, 55). Was 6bdff559, 2578.
# 2026-12-25: the shorter paragraph on the two pion masses in Sec. 4 (literal:68); the records print trig-z once more, which four rows list; and the prior as the truth in Sec. 4.1 and the records, no longer in App. A.5 (literal:54, note:v2:closure). Was b222198d, 2585.
# 2026-12-25: the 42 bins also in Sec. 5.1 (literal:50), and the energy at which GiBUU's sample ends in Sec. 5.3 (fived16:with:cmodel); the two ends of the ratio and their bins in Sec. 5.2 (note:v2:q3). Was 6b58a0bf, 2587.
# 2027-01-01 (the names pull request): the new muon-only result and the replaced paragraphs. Was 17efcbfd, 2650.
# 2027-01-01 (the names pull request): the new muon-only result and the replaced paragraphs. Was 1190bdce, 2705.
# 2027-01-01 (the names pull request): the new muon-only result and the replaced paragraphs. Was 1190bdce, 2705.
# 2027-01-01 (the names pull request): the new muon-only result and the replaced paragraphs. Was 330bdce2, 2701.
CPUB_SHA = "330bdce265b7a83c922641fe05d77649a327f3924644ddf43003c9befc2fa61f"
CPUB_NSITES = 2701
CPUB_OVERRIDE = None  # the self-test plants an altered manifest text here


@functools.lru_cache(maxsize=1)
def _cpub_raw() -> bytes | None:
    p = STATE / CPUB_REL
    return p.read_bytes() if p.is_file() else None


def cpub_manifest() -> str | None:
    """The pinned manifest's text, or None when it is missing or its sha differs."""
    if CPUB_OVERRIDE is not None:
        return CPUB_OVERRIDE
    raw = _cpub_raw()
    return raw.decode() if raw is not None and hashlib.sha256(raw).hexdigest() == CPUB_SHA else None


@functools.lru_cache(maxsize=4)
def _cpub_sites(manifest: str) -> tuple[tuple[str, str], ...]:
    lines = manifest.rstrip("\n").split("\n")
    head = lines[0].split("\t")
    k = head.index("note_sites")
    out = []
    for row in lines[1:]:
        cell = row.split("\t")[k]
        if cell not in ("-", ""):
            out += [tuple(site.split(":", 1)) for site in cell.split(" ; ")]
    return tuple(out)


def _cpub_text(f: str, sources: dict[str, str]) -> str:
    return text(f, sources) if f in sources else _stripped((HERE / f).read_text())


@functools.lru_cache(maxsize=64)
def _cpub_bad(sites: tuple[tuple[str, str], ...], texts: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str, int], ...]:
    t = dict(texts)
    return tuple((f, a, t[f].count(a)) for f, a in sites if t[f].count(a) != 1)


def cpub_rows(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    m = cpub_manifest()
    pin = ("C-PUBLISH-1: the C-PUBLISH manifest is the pinned one (CPUB_SHA)", m is not None,
           "manifest pinned" if m is not None else "manifest missing or its sha differs")
    if m is None:
        return [pin, ("C-PUBLISH-2: every manifest anchor occurs exactly once in text()", False, "no pinned manifest")]
    try:
        sites = _cpub_sites(m)
        files = sorted({f for f, _ in sites})
        bad = _cpub_bad(sites, tuple((f, _cpub_text(f, sources)) for f in files))
    except (ValueError, IndexError, OSError, KeyError) as e:
        return [pin, ("C-PUBLISH-2: every manifest anchor occurs exactly once in text()", False, f"{type(e).__name__} {e}")]
    good = len(sites) == CPUB_NSITES and not bad
    return [pin, ("C-PUBLISH-2: every manifest anchor occurs exactly once in text()", good,
                  f"{len(sites)} sites (pinned {CPUB_NSITES}), {len(bad)} not exactly once"
                  + (f"; first {bad[0][0]}: {bad[0][1][:60]!r} x{bad[0][2]}" if bad else ""))]


def readability_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    out = []
    for lab, f, sent, fact in READABILITY_CLAIMS:
        n = text(f, sources).count(sent)
        if lab in BEN_DRAFT_WAIVED:
            out.append((lab, n == 0, f"WAIVED BEN-DRAFT {BEN_DRAFT_DATE}: the old abstract sentence is found {n} time(s) "
                                     "(must be 0 while the waiver stands)"))
            continue
        ok = fact(sources)
        out.append((lab, n == 1 and ok, f"sentence found {n} time(s) | macros {ok}"))
    return out

# (label, source file, regex with one or two captured printed values, computed value(s), mode)
CHECKS = [
    # Rounding-level stability on data (s5e assess_receipt.json A3, data_rounding_probe_over_data_sigma), sec4_closure.tex
    ("rounding: median data-rounding shift, statistical sigma (s5e assess_receipt A3 median)", "records_r12_sec4.tex",
     r"Rounding-level changes to data inputs shift its outputs by ([0-9.]+) statistical standard deviations at the median",
     lambda: receipt("s5e/cand/assess_receipt.json")["A3"]["data_rounding_probe_over_data_sigma"]["median"], "round"),
    # OOFVC (oofv-convention-20261126, r3 score.json), sec5_xsec.tex
    ("OOFVC: D_IBU under the convention, K = 10, and D_E_R under it (score.json operands D_IBU_R, D_ER_R)", "records_r13_sec5.tex",
     r"the distance per bin falls from \\fvval\{c2c1-dibu\} to ([0-9.]+) for ten-iteration IBU and rises from "
     r"\\fvval\{c2c1-der\} to ([0-9.]+) for the two-dimensional OmniFold result\.",
     lambda: (oofvc()["score"]["operands"]["D_IBU_R"], oofvc()["score"]["operands"]["D_ER_R"]) if oofvc_ok(oofvc())
     else (-1.0, -1.0), "round"),
    # The high-p_par open issue (precharge-20261125), sec5_xsec.tex and appC_supplementary.tex
    ("high p_par: the reco edge of the excess (merged-comparison.csv rows 60-80 and >=80)", "records_r13_sec5.tex",
     r"above the reported range, at reconstructed \$p_\\parallel \\geq ([0-9]+)\$~GeV/\$c\$\.",
     lambda: 60.0 if {x["reco_p_parallel_GeV_c"] for x in highpz()["merged"]} >= {"60–80", "≥80"} else -1.0, "round"),
    ("high p_par: the curvature-tail excess (signed-qp.csv) and the excess at reco >= 60, both signs (merged-comparison.csv)",
     "records_noteapp_supplementary.tex",
     r"About ([0-9]+) of the roughly ([0-9]+) excess tracks, counting both charges, lie in the tails of the fitted muon curvature",
     lambda: (highpz_tails(), highpz_excess()), "round"),
    ("high p_par: test B's share of the 50-80 excess (test-b.json epsilon S2, test1.json fold)", "records_noteapp_supplementary.tex",
     r"A constant offset in the fitted curvature accounts for about \$([0-9]+)\\%\$ of the excess between 50 and 80~GeV/\$c\$",
     highpz_b_share, "round"),
    # One printed 1.04 stands for both pT edge bins, so it is bound twice: once to each bin.
    ("projection ratio, lowest pT bin, and the two highest p_par bins (regenA2)", "records_r13_sec5.tex",
     r"the ratio is ([0-9.]+) in both the lowest and the highest \$p_T\$ bins, and ([0-9.]+) and ([0-9.]+) in the two "
     r"highest \$p_\\parallel\$ bins", lambda: tuple(regen_a2_edge_ratios()[i] for i in (0, 2, 3)), "round"),
    ("projection ratio, highest pT bin (regenA2)", "records_r13_sec5.tex",
     r"the ratio is ([0-9.]+) in both the lowest and the highest \$p_T\$ bins", lambda: regen_a2_edge_ratios()[1],
     "round"),
    ("projection ratios elsewhere, the bound (regenA2)", "records_r13_sec5.tex",
     r"agree with Ref\.~\\cite\{MINERvA:2021owq\} to within \$([0-9.]+)\\%\$, except at the edges of the phase space",
     regen_a2_max_dev_pct, "below"),
    ("median per-bin ratio (regenA P7, paper's pT edges)", "values.tex",
     r"\\newcommand\{\\medianBinRatio\}\{([0-9.]+)\}", regen_a_median, "round"),
    ("bins within 5% (regenA P7)", "values.tex", r"\\newcommand\{\\binsFive\}\{([0-9.]+)\}",
     lambda: regen_a_within(5), "round"),
    ("bins within 10% (regenA P7)", "values.tex", r"\\newcommand\{\\binsTen\}\{([0-9.]+)\}",
     lambda: regen_a_within(10), "round"),
    ("bins within 20% (regenA P7)", "values.tex", r"\\newcommand\{\\binsTwenty\}\{([0-9.]+)\}",
     lambda: regen_a_within(20), "round"),
    ("integral ratio, reported cells (regenA P7)", "values.tex", r"\\newcommand\{\\ratioTot\}\{([0-9.]+)\}",
     regen_a_ratio_tot, "round"),
    ("Tune v1 / published integral, area-weighted, 205 cells, published pT edges (tunev1-integral receipt)",
     "values.tex", r"\\newcommand\{\\tuneVoneTot\}\{([0-9.]+)\}", tunev1_ratio, "round"),
    ("pull mean vs published TotalCovariance (regenA P1a)", "values.tex",
     r"\\newcommand\{\\pullMean\}\{([0-9.]+)\}", lambda: regen_a_pull("mean"), "round"),
    ("pull RMS vs published TotalCovariance (regenA P1a)", "values.tex",
     r"\\newcommand\{\\pullRMS\}\{([0-9.]+)\}", lambda: regen_a_pull("rms"), "round"),
    ("pull RMS, prose rounding (regenA P1a)", "values.tex",
     r"\\newcommand\{\\pullRMSr\}\{([0-9.]+)\}", lambda: regen_a_pull("rms"), "round-3dp-source"),
    # appC's IBU bias sentence (Joseph's wording, 2026-11-25), bound to IBUB's committed readouts at both held-out tunes
    ("IBUB IBU median absolute bias, range over the tunes and K = 5, 10", "records_noteapp_supplementary.tex",
     r"its median absolute bias is ([0-9.]+)--([0-9.]+)\\%, against", lambda: ibub_median_range("IBU"), "round"),
    ("IBUB OmniFold median absolute bias, range over the tunes", "records_noteapp_supplementary.tex",
     r"against ([0-9.]+)--([0-9.]+)\\% for OmniFold", lambda: ibub_median_range("OF"), "round"),
    ("IBUB cells where IBU's bias is smaller, range, of the reported cells", "records_noteapp_supplementary.tex",
     r"it is smaller in ([0-9]+)--([0-9]+) of the ([0-9]+) cells", lambda: ibub_smaller_cells(), "round"),
    ("IBUB pseudo-experiments (C-COMPLETE units, both tunes)", "records_noteapp_supplementary.tex",
     r"over the same ([0-9]+) pseudo-experiments", lambda: ibub_units(), "round"),
    ("A5 ten smallest-lambda modes' share, appC:7", "records_noteapp_supplementary.tex",
     r"The ten smallest-eigenvalue modes carry \$([0-9.]+)\\%\$ of the distance", lambda: 100 * regen_a45("5")["share10_smallest"],
     "round"),
    ("A5 ten smallest-lambda modes' share, records_r03:18", "records_r03_twod.tex",
     r"The 10 smallest-\$\\lambda\$ modes carry \\SI\{([0-9.]+)\}\{\\percent\}", lambda: 100 * regen_a45("5")["share10_smallest"],
     "round"),
    ("A5 largest standardized component and the next nine, records_r03:18", "records_r03_twod.tex",
     r"The largest mode has a paper-covariance-standardized component of magnitude \$([0-9.]+)\$, and the next nine "
     r"\$([0-9.]+)\$--\$([0-9.]+)\$",
     lambda: (regen_a45("5")["largest_abs_z"], min(regen_a45("5")["next_nine_abs_z"]), max(regen_a45("5")["next_nine_abs_z"])),
     "round"),
    ("chi2/ndf vs published on the published pT edges, \\chiPaper (regenA E P1a)", "values.tex",
     r"\\newcommand\{\\chiPaper\}\{([0-9.]+)\}",
     lambda: regen_a_number("out/e_P1a_chi2_paperonly.log", r"PAPER \(stat\+syst\)\s+chi2 =\s*([0-9.]+)\s+ndf = 205") / 205,
     "round"),
    ("chi2/ndf vs published on OUR pT edges, \\chiPaperOurEdges (regenA OLD P1a)", "values.tex",
     r"\\newcommand\{\\chiPaperOurEdges\}\{([0-9.]+)\}",
     lambda: regen_a_number("out/old_P1a_chi2_paperonly.log", r"PAPER \(stat\+syst\)\s+chi2 =\s*([0-9.]+)\s+ndf = 205") / 205,
     "round"),
    # appA_methods.tex:74's Q_R direct-inverse distance: G2R run 2's ours-only step oo_Q (re2c_run.sh; spec row oo-q).
    # It stays on our pT edges (KNOWN_ISSUES 103), next to \\chiPaperOurEdges. The RE-2 spec row oo-q
    # (2d-unfolding/re2/partc/re2c_values_spec.tsv) still cites N/app_statmethods.tex:782 with 23.23, on purpose: the
    # spec is the frozen input of the bound run and describes the note at its deploy, 903fb78b (test_re2c.py checks it
    # there, #1325). The sentence prints here now, and this row is the live binding.
    ("Q_R direct-inverse distance per bin vs the published central value (G2R run 2, oo-q)", "records_noteapp_statmethods.tex",
     r"Its direct inverse gives a distance of ([0-9.]+) per reported bin against the central value of Ref\.~\\cite\{MINERvA:2021owq\}",
     lambda: float(re.search(r"\[universe-only\] direct inverse: chi\^2 = [0-9.]+,\s+ndf = 205,\s+chi\^2/ndf = ([0-9.]+)",
                             (STATE / "measurement-paper/5d-community-20261024/fd/receipts-cov2d/g2r/re2shapes/run2/g2r/chi2/"
                              "ours_only_Q.txt").read_text()).group(1)), "round"),
    ("diagonal-only distance per bin (regenA P4)", "records_r13_sec5.tex",
     r"gives a quadratic distance per bin of ([0-9.]+)\.",
     lambda: regen_a_tension(r"diagonal-only chi2/ndf =\s*([0-9.]+)"), "round"),
    ("tension split: chi2_norm (regenA P4)", "records_r13_sec5.tex", r"\$\\chi\^2_\{\\mathrm\{norm\}\}=([0-9.]+)\$",
     lambda: regen_a_tension(r"chi2_norm\s*=\s*([0-9.]+)"), "round"),
    ("tension split: chi2_shape (regenA P4)", "records_r13_sec5.tex",
     r"\$\\chi\^2_\{\\mathrm\{shape\}\}\\simeq([0-9.]+)\$",
     lambda: regen_a_tension(r"chi2_shape\s*=\s*([0-9.]+)"), "round"),
    ("total median uncertainty (Q_R)", "values.tex", r"\\newcommand\{\\uqMedian\}\{([0-9.]+)\}", total_median, "round"),
    ("total integral uncertainty (Q_R)", "values.tex", r"\\newcommand\{\\uqIntegral\}\{([0-9.]+)\}", total_integral, "round"),
    ("closure toys (VL169)", "values.tex", r"\\newcommand\{\\covTwoDNtoy\}\{([0-9.]+)\}", lambda: interim("n_toys"), "round"),
    ("first-built band, within 2 sigma (VL169; the note's \\covTwoDCTwo)", "values.tex",
     r"\\newcommand\{\\covTwoDCTwo\}\{([0-9.]+)\}", lambda: interim("C2"), "round"),
    ("first-built band, within 1 sigma (VL169)", "values.tex", r"\\newcommand\{\\covTwoDCOne\}\{([0-9.]+)\}",
     lambda: interim("C1"), "round"),
    # Retired 2026-12-23 (version 2): the statistical block median in Table tab:uq. The table is generated.
    # The background-closure values (VL149, VL151, VL152): the targeted round (DECISION-20261103-joseph-retire-density-
    # gate.md item 3b) moved them into sec_5d.tex, which no built document inputs since the journal-voice rewrite. They
    # print in App. B (appB_negweight.tex), where they are re-anchored (DECISION-20261127 sec. 6, the second PR); since
    # the restructure (PR #2), in sec3_strategy.tex.
    # Trim round 2026-12-08: the rewritten Sec. 3.2 prints VL149, the VL151 highest-W and joint values and VL152 in new
    # sentences (bound there); the VL151 "other cells" value left the note and is bound to its verbatim records copy.
    # 2026-12-23 (version 2): Sec. 3.2 and Fig. 2 give the tests at 139.57 MeV (#2767, #2775), recomputed from each pseudo-experiment or
    # quantity. "Within" and "no more than" are bounds, so their mode is "below". The 135 MeV rows read the records' copies.
    ("Sec. 4.4 (139.57 MeV): purity bias in the six highest-W cells (bias-139.json e8af6486)", "sec4_closure.tex",
     r"leaves the result \$([0-9.]+)\\%\$ to \$([0-9.]+)\\%\$ low in most of the highest-\$W\$ column",
     lambda: _of(_purity139() if _purity139_low() else None, "low", "high"), "round"),
    ("Sec. 4.4 (139.57 MeV): background over signal at reconstructed W of 3 GeV or more (bias-139.json e8af6486)", "sec4_closure.tex",
     r"where the background is about \$([0-9.]+)\\%\$ of the signal", lambda: _of(_purity139(), "background_percent"), "round"),
    ("Sec. 4.4 (139.57 MeV): largest residual over the 153 quantities (result.json 1517766f)", "sec4_closure.tex",
     r"no tested quantity, including the joint cells, is off from the truth by more than \$([0-9.]+)\\%\$ \(Fig", lambda: _of(_closure153(), "all_percent"), "below"),
    ("Background figure, caption (139.57 MeV): the cells (result.json 1517766f)", "sec4_closure.tex",
     r"Each of the ([0-9]+) \$\(E_\{\\mathrm\{avail\}\},W\)\$ cells shows", lambda: _of(_closure153(), "cells"), "round"),
    ("Background figure, caption (139.57 MeV): the pseudo-experiments of (a) (bias-139.json e8af6486)", "sec4_closure.tex",
     r"\(a\) with binned purity subtraction \(([0-9]+) pseudo-experiments\)", lambda: _of(_purity139(), "n"), "round"),
    ("Background figure, caption (139.57 MeV): the pseudo-experiments of (b) (result.json 1517766f)", "sec4_closure.tex",
     r"\(b\) with negative-weight subtraction \(([0-9]+)\), both unfolding", lambda: _of(_closure153(), "n"), "round"),
    ("purity bias, highest-W cells (VL149)", "records_r11_trim.tex",
     r"the highest-\$W\$ column of the \$E_\{\\mathrm\{avail\}\}\$--\$W\$ plane is \$([0-9.]+)\\%\$ to \$([0-9.]+)\\%\$ low",
     purity_bias_range, "round"),
    # Q12 (2026-12-12): Fig. bkg-residual-note shows the final estimator; the low-capacity control's highest-W range moved
    # with its joint cells to the appendix figure (app_bkg_closure.tex), and Sec. 3.2 prints the final estimator's.
    # Q12b (2026-12-13): the appendix is withdrawn (one-appendix structure); the range binds its verbatim records copy.
    ("negative-weight residual, highest-W cells, low-capacity refinement control (VL151)", "records_r11_trim.tex",
     r"reduces the absolute residuals to \$([0-9.]+)\\%\$--\$([0-9.]+)\\%\$ in that column", negweight_highw_range,
     "round"),
    # Retired 2026-12-23 (version 2): the final estimator's largest residuals in the 135 MeV version, 0.09% and 0.10%. No document
    # prints them any more. Its largest offset, 2.7 standard errors, is still in the records.
    ("final estimator: largest |t| over the 153 quantities in the 135 MeV version (s5e assess_receipt 84266e30 points.nominal max_abs_t)",
     "records_r11_trim.tex", r"in 40 fresh pseudo-experiments, with a largest deviation of ([0-9.]+) standard errors",
     lambda: s5e_nominal("max_abs_t"), "round"),
    ("negative-weight residual, other (E_avail, W) cells (VL151)", "records_r11_trim.tex",
     r"in that column and to at most \$([0-9.]+)\\%\$", negweight_other_ew_max, "round"),
    # Q12b (2026-12-13): Sec. 3.2's low-capacity sentence is withdrawn; the value binds its verbatim records copy.
    ("negative-weight residual, joint cells (VL151)", "records_r11_trim.tex",
     r"The largest failures are joint cells, at up to \$([0-9.]+)\\%\$ high", negweight_joint_max, "round"),
    # Retired 2026-12-22 (the 139.57 MeV text; tier3-design's V2-GROUPD-1222 rulings):
    # "treatments on data (VL152)". The five-observable sentence compared the two treatments on the 135 MeV version and is
    # cut; no other file prints it.
    ("regularization bias at high W (VL151)", "records_noteapp_supplementary.tex",
     r"reaches \$([0-9.]+)\\%\$ in the highest-\$W\$ column", regularization_max, "round"),
    ("an earlier estimator's 68% coverage under the rate reduction (s5c tier S)", "records_noteapp_statmethods.tex",
     r"The lowest empirical coverage for the \$68\\%\$ intervals is ([0-9.]+)\.", tilt_coverage68_min, "round"),
    ("other fixed shapes, most affected cell (VL154)", "primer_body.tex",
     r"the effect is \\SIrange\{([0-9.]+)\}\{([0-9.]+)\}\{\\percent\} in the worst cell", shapes_range, "round"),
    # EVW5D, App. D. The exponents are fixed in the patterns, so a changed exponent is not found and fails.
    # Re-bound 2026-12-23 (version 2, #2776): the deposit holds version 2's weights, measured again in weights139.json.
    ("WEIGHTS139 rows in the weights file (weights139.json abda7890)", "records_r21_202701.tex",
     r"per-event OmniFold weights on the \\num\{([0-9]+)\} simulated events that pass the truth selection",
     lambda: _of(_weights139(), "rows"), "round"),
    ("WEIGHTS139 rows with an undefined true q3 or W, 1327 + 1474 (weights139.json abda7890)", "records_r21_202701.tex",
     r"Of these, \\num\{([0-9]+)\} have an undefined true", lambda: _of(_weights139(), "undefined"), "round"),
    ("WEIGHTS139 stored completeness: the cells off 1 (weights139.json abda7890)", "records_r21_202701.tex",
     r"It differs from 1 in ([0-9]+) cells, by at most", lambda: _of(_weights139(), "cells"), "round"),
    # "By at most" is a bound: the largest |c - 1| is 4.333e-4, so 4.3 fails, and so does the looser 4.5.
    ("WEIGHTS139 stored completeness: the largest |c - 1|, a bound (weights139.json abda7890)", "records_r21_202701.tex",
     r"differs from 1 in [0-9]+ cells, by at most \\num\{([0-9.]+)e-4\}\. These cells form", lambda: _of(_weights139(), "largest_e4"), "below"),
    ("WEIGHTS139 adjacent pairs, the two differences of opposite sign in every one (weights139.json abda7890)", "records_r21_202701.tex",
     r"These cells form ([0-9]+) adjacent pairs, with differences of opposite sign\. Each pair comes", lambda: _of(_weights139(), "pairs"), "round"),
    ("WEIGHTS139 flux and its difference from Ref. [7]'s (weights139.json abda7890)", "records_r21_202701.tex",
     r"The flux enters as a single integrated value, \$([0-9.]+)\\times10\^\{-8\}\\,\\mathrm\{cm\}\^\{-2\}\$ per POT, which is \$([0-9.]+)\\%\$ below",
     lambda: _of(_weights139(), "flux_e8", "below_percent"), "round"),
    # EVW2D, App. D. The exponents are fixed in the patterns, so a changed exponent is not found and fails.
    ("EVW2D rows in weights.npz (run.json C-KEY rows, = rows = constants.json rows)", "records_r21_202701.tex",
     r"The weights cover the \\num\{([0-9]+)\} simulated events that pass the truth selection\.",
     lambda: float(evw2d()["run"]["controls"]["C-KEY"]["rows"]) if evw2d()["run"]["controls"]["C-KEY"]["rows"]
     == evw2d()["run"]["rows"] == evw2d()["constants"]["rows"] else -1.0, "round"),
    ("EVW2D re-histogram on our grid against E_R (run.json C-EXACT-ER max_rel)", "records_r21_202701.tex",
     r"Histogrammed on our analysis grid, they reproduce the deposited 2D refined central values in every bin to "
     r"\\num\{([0-9.]+)e-12\} of their values\.",
     lambda: 1e12 * evw2d()["run"]["controls"]["C-EXACT-ER"]["max_rel"] if evw2d_exact(evw2d(), "C-EXACT-ER") else -1.0,
     "round"),
    ("EVW2D re-histogram on the published pT edges against Tier 1's e (run.json C-EXACT-PAPER max_rel)",
     "records_r21_202701.tex",
     r"Histogrammed on the \$p_T\$ edges of Ref\.~\\cite\{MINERvA:2021owq\}, they reproduce muon-only OmniFold on those edges, "
     r"which Sec\.~\\ref\{sec:results-xsec\} compares with our result, to \\num\{([0-9.]+)e-12\}\.",
     lambda: 1e12 * evw2d()["run"]["controls"]["C-EXACT-PAPER"]["max_rel"] if evw2d_exact(evw2d(), "C-EXACT-PAPER")
     else -1.0, "round"),
    # Retired 2026-12-07: the Sec. 1.2 release-paragraph row. Ben's Sec. 1 (9a7efa4) prints no number there; the row
    # above (App. D) still binds the same C-EXACT-PAPER value (RECORD-20261207-ben-marker-moved).
    # H07 (Joseph 2026-11-29): A3R16 V1 on R00-R15, s5e/cand/a3-r16-rounding-20261128/receipts/run2/record.json (#1499);
    # R4 = A3's statistic over the data-bootstrap sigma, R2 over the reported sigma (C_rep), R3 in % of f; argmax R08
    ("H07: A3R16 V1 on the sixteen cells, R4 median and max (R08), R2 max, R3 max (record.json)", "records_r12_sec4.tex",
     r"The median shift is ([0-9.]+) statistical standard deviations and the largest is ([0-9.]+), in R08, against "
     r"0\.3 and 1\.0\. These shifts are at most ([0-9.]+) of each cell's reported standard deviation and ([0-9.]+)\\% of "
     r"its cross section\.",
     lambda: a3r16_v1(("R4_over_sigma_data", "median"), ("R4_over_sigma_data", "max"), ("R2_z_over_sigma_tot", "max"),
                       ("R3_pct_of_f", "max")), "round"),
    # Sec. 4 rewrite (2026-12-08): the rounding paragraph moved to App. D.1; the same record binds its three numbers.
    # KI-113 (2026-12-16): R4 max is the fixed rebuild's (item1_a3.json, _ki113_r4_max); R2 and R3 stay on record.json.
    # Re-bound 2026-12-23 (version 2): two repeats on the 139.57 MeV result (rounding-139.json). Both tolerances are named and
    # exceeded. No comparison with version 1's 1.45: the two are divided by different statistical errors. "The statistical
    # replicas vary this rounding too" has no number in the record; the pattern holds its wording and binds nothing to it.
    ("H07 in App. D.1: the reported cells' rounding shifts, max and median over the statistical error, both tolerances, max over "
     "the reported SD, max in % (rounding-139.json, two repeats)", "appD_reproducibility.tex",
     r"In two repeats, we perturbed the stored data inputs by up to half a single-precision unit in the last place\. The regions "
     r"moved by up to ([0-9.]+) statistical standard deviations, with a median of ([0-9.]+)\. Both exceed the tolerances set "
     r"before the test, ([0-9.]+) and ([0-9.]+)\. The statistical replicas vary this rounding too, so our statistical uncertainty "
     r"already includes the effect\. The shifts were at most ([0-9.]+) of each region's reported standard deviation and "
     r"([0-9.]+)\\% of its cross section, so they were small compared with the reported uncertainties\.", lambda: _rounding139_printed(), "round"),
    # Retired 2026-12-07: "H07 in Sec. 6" (R2 max and R3 max in the Conclusions). Joseph dropped Sec. 6's rounding
    # sentences in the director-note session (bb01e019: the limits are already stated elsewhere); the sec4_closure row
    # above still binds both numbers and the sec:result-uses row below binds R2 max.
    # sec:result-uses' sixteen-cell paragraph (director-note, 2026-12-07, agy fresh-reader fix): the same R2 max.
    ("H07 in sec:result-uses: the reported cells' rounding shifts at most R2 max (record.json)", "records_r12_sec4.tex",
     r"Rounding-level input changes move the reported cells by at most ([0-9.]+) of their reported standard deviations "
     r"\(Sec\.~\\ref\{sec:higher-dimensional-calibration\}\)\.",
     lambda: a3r16_v1(("R2_z_over_sigma_tot", "max")), "round"),
    ("H07 in Table 7: the sixteen cells' R4 max (KI-113-fixed, item1_a3.json)", "records_noteapp_statmethods.tex",
     r"The sixteen reported cells also fail, with shifts up to ([0-9.]+) statistical standard deviations\.",
     lambda: _ki113_r4_max(), "round"),
    ("WEIGHTS139 sixteen integrals, change if c := 1 (weights139.json abda7890)", "records_r21_202701.tex",
     r"changes the sixteen integrated cross sections by at most \\num\{([0-9.]+)e-6\} of their values", lambda: _of(_weights139(), "completeness_1_e6"),
     "round"),
    # The 3D spectrum and anchor (RE-1 P3; RE-2 part C refined arm against E_R). The exponents are fixed in the patterns.
    ("3D spectrum: lowest bin and [3, 100] GeV bin (RE1-REPORT-2.md:328-329, run2/f/numbers.json p3)",
     "records_r13_sec5.tex",
     r"It falls monotonically from \$([0-9.]+)\\times10\^\{-38\}\\,\\mathrm\{cm\}\^2/\(\\mathrm\{GeV\}\\,\\text\{nucleon\}\)\$ "
     r"in the lowest bin to \$([0-9.]+)\\times10\^\{-41\}\\,\\mathrm\{cm\}\^2/\(\\mathrm\{GeV\}\\,\\text\{nucleon\}\)\$ in "
     r"the wide \$\[3,100\]~\\mathrm\{GeV\}\$ bin\.",
     lambda: (threed_value("first"), threed_value("catch")), "round"),
    ("3D spectrum: shares below 0.8 GeV and in the [3, 100] GeV bin (f_redraw3d.log modedecomp, content x width)",
     "records_r13_sec5.tex",
     r"Of the integrated cross section, ([0-9]+)\\% lies below \$0\.8~\\mathrm\{GeV\}\$ and ([0-9]+)\\% lies in the "
     r"\$\[3,100\]~\\mathrm\{GeV\}\$ bin\.", threed_shares, "round"),
    # Retired 2026-12-23 (version 2): Fig. modedecomp's caption gives the last bin's share as \fvval{vp-mec-overflow}.
    ("3D anchor: the integral (RE1-REPORT-2.md:343, report2_extras.json total3d.p3) and its change against E_R on the "
     "205 cells (values_table.tsv row 30, lit-3d-total-change refined_value)", "records_r13_sec5.tex",
     r"gives an integral of about \$([0-9.]+)\\times10\^\{-38\}\\,\\mathrm\{cm\}\^2\$ per nucleon, within \$([0-9.]+)\\%\$ "
     r"of the 2D result over the 205 reported muon bins\.",
     lambda: (threed_value("total"), threed_value("change")), "round"),
    ("3D anchor: per-bin SD of the marginal/E_R ratio (values_table.tsv row 32, lit-3d-scatter refined_value)",
     "records_r13_sec5.tex", r"has a standard deviation of about \$([0-9.]+)\\%\$ over the 205 bins\.",
     lambda: threed_value("scatter"), "round"),
    # The primer's corner paragraph (VL156, VL157, VL161)
    ("primer corner: data above GENIE CV, GENIE+MEC and NuWro, corner and overall (VL156, VL157; min and max)",
     "primer_body.tex", PRIMER_THREE, capgap_three, "round"),
    ("primer corner: data above GiBUU, corner and overall (VL156, VL157)", "primer_body.tex", PRIMER_GIBUU,
     capgap_gibuu, "round"),
]
VERBAL = [("about half of those cells (VL154: 20 of 42)", "primer_body.tex",
           r"smaller than the quoted uncertainty in about half of the \$\(\\Eavail,W\)\$ cells", half_of_cells, 0.40, 0.60)]


def half_ulp(printed: str) -> float:
    return 0.5 * 10.0 ** -(len(printed.split(".")[1]) if "." in printed else 0)


# Gap 1 of Joseph's work order (2026-12-07, via the desk and the laptop director; director-note's task): Ben's
# 'Particle-level simulations' subsection (sec2_datasets.tex). Each printed version and setting binds the committed
# record that names it (history-cuts/gaps-20261207/gen-sources.tsv gives file:line and commit for each). Records are
# compared with whitespace collapsed, so a re-wrap does not matter and a changed word does.
GAP1_OVERRIDE = None  # the self-test plants altered records here
GAP1_FILES = {"genie": "3d-unfolding/genie/setup_genie.sh",
              "gevgen": "3d-unfolding/genie/run_gevgen.sh",
              "gmec": "3d-unfolding/genie/sbatch_gevgen_mec.sh",
              "nuwro_setup": "3d-unfolding/genie/setup_nuwro.sh",
              "nuwro_run": "3d-unfolding/genie/run_nuwro.sh",
              "gibuu_setup": "3d-unfolding/genie/setup_gibuu.sh",
              "gibuu_job": "3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job",
              "gen5d": "3d-unfolding/genie/gen_to_xsec5d.py",
              "tune": "MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp",
              "tune2d": "2d-unfolding/receipt_model_chi2_2d.json",
              "f1": "docs/orchestration/state/measurement-paper/5d-community-20261024/FD-F1-DECLARATION.md",
              "regcov": "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/regcov-20261205/README.md"}
# Every version string the note's sources print for these two generators (comments excluded), and the one each record
# names (gen_to_xsec5d.py:522; setup_nuwro.sh:25 v21_09_1; setup_gibuu.sh:14 v2019). "GiBUU 22.3" in a comment of
# records_noteapp_supplementary.tex:89-92 is GiBUU's -22.3 % integral, not a version (RE1-REPORT-2.md:335).
GAP1_VERSION = re.compile(r"\b(GiBUU|NuWro)(?:~|\s)+v?(\d[\w.]*\w)")
GAP1_EXPECT = {"GiBUU": "2019", "NuWro": "21.09"}


def gap1() -> dict:
    if GAP1_OVERRIDE is not None:
        return GAP1_OVERRIDE
    return {k: re.sub(r"\s+", " ", (STATE.parents[2] / v).read_text()) for k, v in GAP1_FILES.items()}


def _g1_tune(d: dict, s: dict[str, str]) -> bool:
    """Tune v1 = GENIE 2.12.6 (the shipped prediction of arXiv:2106.16210, = MINERvA:2021owq) on the Valencia MEC base
    configuration plus MAT reweights (setup_genie.sh:25, :28; receipt_model_chi2_2d.json:32)."""
    return ('"identity": "GENIE 2.12.6 MINERvA Tune v1 d2sigma/(dpT dp_par) as SHIPPED in the arXiv:2106.16210 ancillary'
            in d["tune2d"] and "# closest CVMFS ver to MINERvA 2.12.6" in d["genie"]
            and "export GENIE_TUNE=DefaultPlusValenciaMEC # MINERvA base config (Tune v1 = this + reweights)" in d["genie"]
            and "eprint = {2106.16210}," in re.sub(r"\s+", " ", s["technote.bib"].split("@article{MINERvA:2021owq,")[1]
                                                  .split("@")[0]))


def _g1_weights(d: dict, s: dict[str, str]) -> bool:
    """The MnvTunev1 reweighter list of the analysis event loop (runEventLoopOmniFold.cpp:1746-1750): low-recoil 2p2h,
    RPA, and the GENIE reweighter whose non-resonant-pion reduction records_r02_method.tex:25 names."""
    t = d["tune"]
    live = [bool(re.search(r"; " + re.escape(f"MnvTunev1.emplace_back(new PlotUtils::{r}<CVUniverse, MichelEvent>({a}));"), t))
            for r, a in (("GENIEReweighter", "true, false"), ("LowRecoil2p2hReweighter", ""), ("RPAReweighter", ""))]
    return (all(live)  # each a live statement after the previous one's ';', not commented out
            and "the low-recoil 2p2h enhancement fit, and the non-resonant-pion reduction." in text("records_r02_method.tex", s)
            and "Tune v1 adds MINERvA's empirical low-recoil 2p2h \\emph{enhancement} and RPA to stock Valencia MEC."
            in text("records_r04_higherdim.tex", s))


def _g1_genie(d: dict, s: dict[str, str]) -> bool:
    """GENIE 2.12.10c build, 2.12.10 tables, DefaultPlusValenciaMEC (setup_genie.sh:25, :27, :28); CH target C12 0.9225
    + H1 0.0775 by mass (run_gevgen.sh:43)."""
    g = d["genie"]
    return ("export GENIE_VER=v2_12_10c # closest CVMFS ver to MINERvA 2.12.6" in g
            and "export GENIE_XSEC_VER=v2_12_10 " in g and "export GENIE_TUNE=DefaultPlusValenciaMEC " in g
            and "-t '1000060120[0.9225],1000010010[0.0775]'" in d["gevgen"])


def _g1_mec(d: dict, s: dict[str, str]) -> bool:
    """The bare Default list excludes MEC; +MEC is Default+CCMEC (run_gevgen.sh:38, sbatch_gevgen_mec.sh:29)."""
    return ("(the bare 'Default' list excludes it)" in d["gevgen"]
            and "${GEVGEN_LIST:+--event-generator-list \"$GEVGEN_LIST\"}" in d["gevgen"]
            and 'GEVGEN_LIST="Default+CCMEC" GENIE_WORK=' in d["gmec"])


def _g1_nuwro(d: dict, s: dict[str, str]) -> bool:
    """NuWro v21_09_1 (setup_nuwro.sh:25), labelled NuWro 21.09 (gen_to_xsec5d.py:522); C12 with the five CC channels
    on (run_nuwro.sh:32-39)."""
    return ("export NUWRO_VER=v21_09_1" in d["nuwro_setup"] and '"nuwro": "NuWro 21.09"' in d["gen5d"]
            and "target_type = 0 nucleus_p = 6 nucleus_n = 6 dyn_qel_cc = 1 dyn_res_cc = 1 dyn_dis_cc = 1 "
                "dyn_coh_cc = 1 dyn_mec_cc = 1 EOF" in d["nuwro_run"])


def _g1_gibuu(d: dict, s: dict[str, str]) -> bool:
    """GiBUU v2019 (setup_gibuu.sh:14), labelled GiBUU 2019 (gen_to_xsec5d.py:522); its jobcard: C12, every CC channel
    including 2p2h, Fermi motion, the collision term on (gibuu_mefhc_numu.job:93-98, :112-117, :379-384); the
    transport model is the cited reference's title (technote.bib Buss:2011mx)."""
    j = d["gibuu_job"]
    return ("GIBUU_HOME=/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019/" in d["gibuu_setup"]
            and '"gibuu": "GiBUU 2019"' in d["gen5d"]
            and "includeQE = T includeDELTA = T includeRES = T include1pi = T includeDIS = T include2p2hQE = T /" in j
            and "target_Z=6 target_A=12 " in j and "fermiMotion=.true." in j
            and "oneBodyProcesses=.true. twoBodyProcesses=.true. threeBodyProcesses=.true. DoJustAbsorptive=.false." in j
            and "{{Transport-theoretical Description of Nuclear Reactions}}" in s["technote.bib"])


def _g1_enu(d: dict, s: dict[str, str]) -> bool:
    """The GiBUU sample ends at 20 GeV: the jobcard's flux cut (gibuu_mefhc_numu.job:104) is the macro's value."""
    return "Enu_upper_cut = 20.0 " in d["gibuu_job"] and _fv(s, "cmodel-gibuu-enu") == "20"


def _g1_nuwro_ch(d: dict, s: dict[str, str]) -> bool:
    """The shares' NuWro on CH is (12/13) C12 + (1/13) H per fine cell (regcov README.md:63-64)."""
    return ("- **NuWro 21.09 on hydrocarbon** (`phase1/mp3b/runA/out_r2/build_k1/nuwro_CH_xsec5d_full.npz`) is built as "
            "(12/13) C12 + (1/13) H per fine cell" in d["regcov"])


def _g1_flux(d: dict, s: dict[str, str]) -> bool:
    """The generation flux omitted hadron-production weights and stopped at 50 GeV (records_r11_trim.tex; run_gevgen.sh:41,
    setup_nuwro.sh:15). 2026-12-10 (App. A round 1): Table 5's flux row was removed from the note, so the record's own
    sentence is what is bound."""
    return ("The GENIE and NuWro samples were generated with a flux that omitted hadron-production weights and stopped at "
            "\\SI{50}{GeV}" in text("records_r11_trim.tex", s) and "-e 0,50 \\" in d["gevgen"]
            and "range-restricted to [0.5,50] GeV" in d["nuwro_setup"])


def _g1_joint(d: dict, s: dict[str, str]) -> bool:
    """The joint tests' five predictions (records_r07_statistics.tex:370)."""
    return ("For each of five predictions $G$ (the MINERvA Tune~v1, GENIE~2.12.10 without and with MEC, NuWro~21.09 and "
            "GiBUU~2019;" in text("records_r07_statistics.tex", s))


def _g1_v3(d: dict, s: dict[str, str]) -> bool:
    """The held-out tunes: GENIE v3.04.00 G18_10a_02_11b and AR23_20i_00_000 (FD-F1-DECLARATION.md:45, :66); AR23 names
    SuSAv2 MEC and G18 the Valencia (Nieves-Simo-Vacas) MEC (:292, :296-298); the macros print those two tunes."""
    f = d["f1"]
    return ("**Two truths,** both Joseph's choice: GENIE v3.04.00 **G18_10a_02_11b** and **AR23_20i_00_000**." in f
            and "**Software.** genie `v3_04_00`" in f
            and "`SuSAv2MECPXSec` for 2p2h. G18_10a names `NievesQELCCPXSec` and `NievesSimoVacasMECPXSec`." in f
            and "G18_10a_02_11b carries the Nieves et al. (Valencia) 2p2h model." in f
            and (_fv(s, "f1-tune-ar23"), _fv(s, "f1-tune-g18")) == ("AR23\\_20i\\_00\\_000", "G18\\_10a\\_02\\_11b"))


def _g1_prior(d: dict, s: dict[str, str]) -> bool:
    """The coverage tests' truth is a held-out GENIE v3 tune and the prior stays Tune v1 (Sec. 2.1's own words; the Sec. 4
    sentence that said it, rewritten 2026-12-08, is kept verbatim in records_r12_sec4.tex)."""
    # Ben's review round 2026-12-18 (Codex bcdd194, Joseph-approved 12-15): was "The coverage tests use two further
    # models as truths, with the prior still Tune~v1".
    return ("In each test, the held-out tune provides the truth and Tune~v1 remains the starting simulation."
            in text("sec2_datasets.tex", s)
            and "the simulated truth is a held-out GENIE v3 tune and the prior stays MINERvA Tune v1"
            in text("records_r12_sec4.tex", s))


GAP1_CLAIMS = (
    ("gap 1: Tune v1 is GENIE 2.12.6 in its Valencia MEC configuration (receipt_model_chi2_2d.json:32; setup_genie.sh:25, "
     ":28)", "records_r11_trim.tex",
     "MINERvA Tune~v1~\\cite{MINERvA:2021owq}, the prior the unfolding starts from, is GENIE 2.12.6~\\cite{Andreopoulos:2009rq} "
     "in its Valencia meson-exchange-current (MEC) configuration~\\cite{Nieves:2011pp,Gran:2013kda}, with the per-event weights "
     "that the analysis event loop applies.", _g1_tune),
    ("gap 1: Tune v1's weights: low-recoil 2p2h, RPA, non-resonant pion (runEventLoopOmniFold.cpp:1747-1750; records "
     "r02:25, r04:186)", "records_r11_trim.tex",
     "These weights add an empirical enhancement of the low-recoil two-particle--two-hole (2p2h) rate, built to absorb the "
     "excess that MINERvA isolated at low three-momentum transfer~\\cite{MINERvA:2016lowrecoil}, a random-phase-approximation "
     "(RPA) correction, and a reduction of non-resonant pion production.", _g1_weights),
    ("gap 1: standalone GENIE 2.12.10c build, 2.12.10 tables, CH (setup_genie.sh:25, :27; run_gevgen.sh:43)",
     "records_r11_trim.tex",
     "The standalone GENIE predictions use the GENIE 2.12.10c build with the 2.12.10 cross-section tables of the same "
     "configuration, on hydrocarbon and without the Tune~v1 weights.", _g1_genie),
    ("gap 1: GENIE without MEC = the default list; GENIE + MEC = Default+CCMEC (run_gevgen.sh:38; sbatch_gevgen_mec.sh:29)",
     "records_r11_trim.tex",
     "The GENIE prediction keeps GENIE's default channel list, which excludes MEC, and the GENIE + MEC prediction adds the "
     "Valencia MEC channel.", _g1_mec),
    ("gap 1: NuWro 21.09 on carbon, five CC channels (setup_nuwro.sh:25; run_nuwro.sh:32-39; gen_to_xsec5d.py:522)",
     "records_r11_trim.tex",
     "NuWro 21.09~\\cite{Golan:2012wx} is generated on carbon with its quasielastic, resonant, deep-inelastic, coherent, and "
     "MEC charged-current channels.", _g1_nuwro),
    ("gap 1: GiBUU 2019 on carbon, the six channels enabled incl. 2p2h, Fermi motion, collision term on (setup_gibuu.sh:14; jobcard "
     ":93-98, :112-117, :379-384)", "records_r11_trim.tex",
     "GiBUU 2019~\\cite{Buss:2011mx}, a transport model, is generated on carbon with its quasielastic, $\\Delta$, "
     "higher-resonance, single-pion background, deep-inelastic, and 2p2h channels enabled, with nucleon Fermi motion, and "
     "with its collision term enabled.", _g1_gibuu),
    ("gap 1: the GiBUU sample ends at the jobcard's 20 GeV flux cut (jobcard :104)", "records_r11_trim.tex",
     "Its sample ends at $E_\\nu=\\fvval{cmodel-gibuu-enu}~\\mathrm{GeV}$.", _g1_enu),
    ("gap 1: the shares' NuWro on CH from C12 and H (regcov README.md:63-64)", "records_r11_trim.tex",
     "For the regional shares of the five-observable result, NuWro 21.09 is also built on hydrocarbon from its carbon and "
     "hydrogen predictions.", _g1_nuwro_ch),
    ("gap 1: the generation flux without hadron-production weights, to 50 GeV (appD:130; run_gevgen.sh:41)",
     "records_r11_trim.tex",
     "The GENIE and NuWro samples were generated with a flux that omitted hadron-production weights and stopped at "
     "\\SI{50}{GeV}, and their predictions are corrected for it.", _g1_flux),
    ("gap 1: all five predictions enter the joint tests (records r07:370)", "records_r11_trim.tex",
     "All five are compared with the sixteen cells, GiBUU in the eight cells its sample covers, and enter the calibrated "
     "joint tests "
     "(Sec.~\\ref{sec:sixteen-cell-generator-comparison}).", _g1_joint),
    ("gap 1: the held-out tunes are GENIE v3.04.00 AR23 (SuSAv2) and G18 (Valencia) (FD-F1-DECLARATION.md:45, :66, "
     ":292-298)", "records_r11_trim.tex",
     "Two held-out GENIE v3.04.00 tunes, which use SuSAv2 (\\fvval{f1-tune-ar23}) and Valencia (\\fvval{f1-tune-g18}) for "
     "two-particle--two-hole scattering, serve as simulated truths in the coverage tests, where the prior stays "
     "MINERvA Tune~v1 (Sec.~\\ref{sec:coverage-tunes}).", lambda d, s: _g1_v3(d, s) and _g1_prior(d, s)),
)
GAP1_VERSIONS = "gap 1: every printed GiBUU and NuWro version is its record's (GiBUU 2019, NuWro 21.09) in every note source"


@functools.lru_cache(maxsize=256)
def _gap1_versions(t: str) -> tuple[tuple[str, str], ...]:
    """GAP1_VERSION.findall(t), cached on the text's content."""
    return tuple(GAP1_VERSION.findall(t))


def gap1_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    d = gap1()
    out = []
    for lab, f, sent, fact in GAP1_CLAIMS:
        n = text(f, sources).count(sent)
        good = fact(d, sources)
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    found: dict[str, set] = {}
    for f in sorted(k for k in sources if k.endswith(".tex")):
        for g, v in _gap1_versions(text(f, sources)):
            found.setdefault(g, set()).add(v)
    good = {g: sorted(v) for g, v in found.items()} == {g: [v] for g, v in GAP1_EXPECT.items()} and _g1_nuwro(d, sources) \
        and _g1_gibuu(d, sources)
    out.append((GAP1_VERSIONS, good, f"printed {({g: sorted(v) for g, v in found.items()})} | records {GAP1_EXPECT}"))
    return out


# Retired 2026-12-07: the gap-4 row (GAP4_LAB, gap4_claims, _gap4_self_test). Joseph withdrew gap 4 (relayed by desk via
# the laptop director, history-cuts/gaps-20261207/joseph-words-conclusions.md): Sec. 5.3.2's comparison with the published
# result stays as printed and Sec. 5.1's "two results" opening (0a451d8a) is dropped, so its restated copy no longer prints.
# Sec. 5.1 now carries a footnote instead; the row below binds it.

# Sec. 5.1's footnote (director-note, 0752acdc): the sixteen-cell total against the 2D integral and the largest quadrant
# difference, both printed from the values_fived16.tex macros that Sec. 5.3.2 uses. The record behind those macros is C-R's
# readout under V_F, make_values_fived16.py's "cr" input (fd/with-vf/p2/cr.vf.json, pinned here by its full sha256). The row
# re-evaluates each printed \fpeval expression from the macros and recomputes both numbers from the record.
FN51_REL = "measurement-paper/5d-community-20261024/fd/with-vf/p2/cr.vf.json"
FN51_SHA = "f58bc91280436c83d5cadf8a123c8184d66068f66208ff04a3e89d6cf5d849f1"
FN51_OVERRIDE = None  # the self-test plants an altered record here
FN51_LAB = ("Sec. 5.1 footnote: the sixteen cells' total 0.12% below the 2D integral and the quadrant sums within 1.48% "
            "(|QC|, the largest), pointing to sec:sixteen-cell-projections (cr.vf.json, values_fived16.tex cr-Q*)")
FN51_RE = re.compile(
    r"\\footnote\{Summed over its sixteen cells, the five-observable result is \\fpeval\{(.+?)\}\\% (below|above) the 2D "
    r"integral, and its four muon-quadrant sums differ from the 2D result by at most \$\\fpeval\{(.+?)\}\\%\$, within the "
    r"agreement rule of Sec\.~\\ref\{sec:sixteen-cell-projections\}\.\}")


def fn51_record():
    if FN51_OVERRIDE is not None:
        return FN51_OVERRIDE
    path = STATE / FN51_REL
    if not path.exists():
        return None
    raw = path.read_bytes()
    return json.loads(raw) if hashlib.sha256(raw).hexdigest() == FN51_SHA else None


def _fp_print(expr: str, sources: dict[str, str]):
    """An \\fpeval expression's printed value: \\fvval macros replaced by their values, then only digits, operators,
    parentheses, round and abs allowed. None if anything else is left."""
    e = re.sub(r"\\fvval\{([^{}]+)\}", lambda m: "(" + _fv(sources, m[1]) + ")", expr)
    if re.fullmatch(r"(?:round|abs|[0-9.+\-*/(), ])+", e) is None:
        return None
    try:
        return eval(e, {"__builtins__": {}}, {"round": round, "abs": abs})
    except Exception:
        return None


def fn51_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    t = text("records_r13_sec5.tex", sources)  # Sec. 5 rewrite 2026-12-08: the footnote is kept verbatim there
    m = FN51_RE.findall(t)
    r = fn51_record()
    if len(m) != 1 or r is None:
        return [(FN51_LAB, False, f"footnote found {len(m)} time(s) | record {'ok' if r is not None else 'missing or sha'}")]
    e1, word, e2 = m[0]
    p1, p2 = _fp_print(e1, sources), _fp_print(e2, sources)
    try:
        q = r["quadrants"]
        s16 = {n: q[n]["S16"] for n in ("QA", "QB", "QC", "QD")}
        s2 = {n: q[n]["2D"]["S"] for n in ("QA", "QB", "QC", "QD")}
        dp = {n: q[n]["2D"]["d_pct"] for n in ("QA", "QB", "QC", "QD")}
        shape = r["schema"] == "fd-gencmp-overlap/1" and sorted(q) == ["QA", "QB", "QC", "QD"]
    except (KeyError, TypeError):
        return [(FN51_LAB, False, "record lacks the quadrant fields")]
    # the macros print the record (make_values_fived16.py's formats), so the footnote's expressions read the record
    macros = all(_fv(sources, f"cr-{n}-s16") == f"{s16[n] / 1e-39:.4f}" and _fv(sources, f"cr-{n}-s2") == f"{s2[n] / 1e-39:.4f}"
                 and _fv(sources, f"cr-{n}-dpct") == f"{dp[n]:+.3f}" for n in s16)
    tot = 100 * (1 - sum(s16.values()) / sum(s2.values()))
    big = max(dp, key=lambda n: abs(dp[n]))
    ok = (shape and macros and p1 is not None and p2 is not None
          and p1 == round(tot, 2) > 0 and word == ("below" if tot > 0 else "above")
          and big == "QC" and "cr-QC-dpct" in e2 and p2 == round(abs(dp[big]), 2))
    return [(FN51_LAB, ok, f"printed {p1}% {word}, at most {p2}% | record {tot:.4f}% {'below' if tot > 0 else 'above'}, "
                           f"max |d_pct| {abs(dp[big]):.4f} ({big}); macros match record {macros}")]


def _fn51_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Each change to the footnote's meaning, and a macro or record that disagrees with the other, must fail the row."""
    global FN51_OVERRIDE
    caught, ok = 0, True
    if not fn51_claims(base)[0][1]:
        print("  NOT CAUGHT  Sec. 5.1 footnote: the base does not pass"); return 0, False
    plants = (("1.48 printed as 1.5", "records_r13_sec5.tex", "round(abs(\\fvval{cr-QC-dpct}),2)}\\%$, within",
               "round(abs(\\fvval{cr-QC-dpct}),1)}\\%$, within"),
              ("'below' changed to 'above'", "records_r13_sec5.tex", "\\% below the 2D integral, and its four",
               "\\% above the 2D integral, and its four"),
              ("the pointer dropped", "records_r13_sec5.tex", ", within the agreement rule of Sec.~\\ref{sec:sixteen-cell-projections}.}",
               ", within the agreement rule.}"),
              ("cr-QC-dpct macro moved off the record", "values_fived16.tex", "\\@namedef{fv@cr-QC-dpct}{-1.478}",
               "\\@namedef{fv@cr-QC-dpct}{-1.500}"))
    for what, f, old, new in plants:
        trial = dict(base)
        if trial[f].count(old) != 1:
            ok = False; print(f"  NOT CAUGHT  Sec. 5.1 footnote: {what} (plant anchor not found once)"); continue
        trial[f] = trial[f].replace(old, new)
        if not fn51_claims(trial)[0][1]:
            caught += 1; print(f"  caught      Sec. 5.1 footnote: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  Sec. 5.1 footnote: {what}")
    rec = fn51_record()
    alt = json.loads(json.dumps(rec)) if rec is not None else None
    if alt is None:
        ok = False; print("  NOT CAUGHT  Sec. 5.1 footnote: record plant (no record)")
    else:
        alt["quadrants"]["QD"]["2D"]["d_pct"] = 1.6  # QD now the largest: QC no longer the maximum the footnote prints
        FN51_OVERRIDE = alt
        try:
            res = fn51_claims(base)[0][1]
        finally:
            FN51_OVERRIDE = None
        if not res:
            caught += 1; print("  caught      Sec. 5.1 footnote: record with a larger quadrant difference than QC")
        else:
            ok = False; print("  NOT CAUGHT  Sec. 5.1 footnote: record with a larger quadrant difference than QC")
    return caught, ok


def _gap1_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Gap 1's rows: each altered record, each meaning change in a sentence, and a second printed version must fail."""
    global GAP1_OVERRIDE
    caught, ok = 0, True
    labs = [c[0] for c in GAP1_CLAIMS] + [GAP1_VERSIONS]

    def expect(what: str, trial: dict[str, str], idx: tuple[int, ...]) -> None:
        nonlocal caught, ok
        bad = {r[0] for r in gap1_claims(trial) if not r[1]}
        if {labs[i] for i in idx} <= bad:
            caught += 1; print(f"  caught      gap 1: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  gap 1: {what} (failing {sorted(bad)})")
    d0 = gap1()
    for what, key, old, new, idx in (
            ("Tune v1 shipped as GENIE 2.12.10", "tune2d", '"identity": "GENIE 2.12.6 MINERvA', '"identity": "GENIE 2.12.10 MINERvA', (0,)),
            ("another base tune", "genie", "export GENIE_TUNE=DefaultPlusValenciaMEC ", "export GENIE_TUNE=Default ", (0, 2)),
            ("RPA not in MnvTunev1", "tune", "MnvTunev1.emplace_back(new PlotUtils::RPAReweighter", "// MnvTunev1.emplace_back(new PlotUtils::RPAReweighter", (1,)),
            ("low-recoil 2p2h not in MnvTunev1", "tune", "MnvTunev1.emplace_back(new PlotUtils::LowRecoil2p2hReweighter", "MnvTunev2.emplace_back(new PlotUtils::LowRecoil2p2hReweighter", (1,)),
            ("GENIE 2.12.10 without c", "genie", "export GENIE_VER=v2_12_10c ", "export GENIE_VER=v2_12_10 ", (2,)),
            ("2.12.10c tables", "genie", "export GENIE_XSEC_VER=v2_12_10 ", "export GENIE_XSEC_VER=v2_12_10c ", (2,)),
            ("a carbon-only GENIE target", "gevgen", "-t '1000060120[0.9225],1000010010[0.0775]'", "-t '1000060120[1.0]'", (2,)),
            ("+MEC from another list", "gmec", 'GEVGEN_LIST="Default+CCMEC"', 'GEVGEN_LIST="Default+CCMEC+CCRES"', (3,)),
            ("the Default list includes MEC", "gevgen", "(the bare 'Default' list excludes it)", "(the bare 'Default' list includes it)", (3,)),
            ("NuWro v19_02_2", "nuwro_setup", "export NUWRO_VER=v21_09_1", "export NUWRO_VER=v19_02_2", (4, 11)),
            ("NuWro on oxygen", "nuwro_run", "nucleus_p = 6 nucleus_n = 6", "nucleus_p = 8 nucleus_n = 8", (4, 11)),
            ("NuWro without MEC", "nuwro_run", "dyn_mec_cc = 1", "dyn_mec_cc = 0", (4, 11)),
            ("NuWro labelled 19.02", "gen5d", '"nuwro": "NuWro 21.09"', '"nuwro": "NuWro 19.02"', (4, 11)),
            ("GiBUU v2021", "gibuu_setup", "/externals/gibuu/v2019/", "/externals/gibuu/v2021/", (5, 11)),
            ("GiBUU without 2p2h", "gibuu_job", "include2p2hQE = T", "include2p2hQE = F", (5, 11)),
            ("GiBUU on Ar40", "gibuu_job", "target_Z=6 target_A=12 ", "target_Z=18 target_A=40 ", (5, 11)),
            ("GiBUU without the collision term", "gibuu_job", "twoBodyProcesses=.true.", "twoBodyProcesses=.false.", (5, 11)),
            ("GiBUU cut at 25 GeV", "gibuu_job", "Enu_upper_cut = 20.0 ", "Enu_upper_cut = 25.0 ", (6,)),
            ("NuWro CH from C12 alone", "regcov", "is built as (12/13) C12 + (1/13) H per fine cell", "is built as C12 per fine cell", (7,)),
            ("GENIE generated to 100 GeV", "gevgen", "-e 0,50 \\", "-e 0,100 \\", (8,)),
            ("held-out tunes from v3.02.00", "f1", "both Joseph's choice: GENIE v3.04.00 **G18", "both Joseph's choice: GENIE v3.02.00 **G18", (10,)),
            ("AR23 with Valencia 2p2h", "f1", "`SuSAv2MECPXSec` for 2p2h.", "`NievesSimoVacasMECPXSec` for 2p2h.", (10,))):
        if d0[key].count(old) != 1:
            ok = False; print(f"  NOT FOUND   gap 1 record mutation {old!r} in {key}"); continue
        d = dict(d0); d[key] = d0[key].replace(old, new)
        GAP1_OVERRIDE = d
        try:
            expect(f"record {key}: {what}", dict(base), idx)
        finally:
            GAP1_OVERRIDE = None
    for what, f, old, new, idx in (
            ("Tune v1 on GENIE 2.12.10", "records_r11_trim.tex", "is GENIE 2.12.6~\\cite{Andreopoulos:2009rq} in its Valencia", "is GENIE 2.12.10~\\cite{Andreopoulos:2009rq} in its Valencia", (0,)),
            ("RPA dropped", "records_r11_trim.tex", "a random-phase-approximation (RPA) correction, and a reduction", "and a reduction", (1,)),
            ("standalone GENIE with the Tune v1 weights", "records_r11_trim.tex", "on hydrocarbon and without the Tune~v1 weights.", "on hydrocarbon and with the Tune~v1 weights.", (2,)),
            ("NuWro on hydrocarbon", "records_r11_trim.tex", "NuWro 21.09~\\cite{Golan:2012wx} is generated on carbon", "NuWro 21.09~\\cite{Golan:2012wx} is generated on hydrocarbon", (4,)),
            ("GiBUU without 2p2h", "records_r11_trim.tex", "deep-inelastic, and 2p2h channels enabled, with nucleon", "and deep-inelastic channels enabled, with nucleon", (5,)),
            ("four predictions in the joint tests", "records_r11_trim.tex", "All five are compared with the sixteen cells", "All four are compared with the sixteen cells", (9,)),
            ("held-out tunes as priors", "records_r11_trim.tex", "where the prior stays MINERvA Tune~v1 (Sec.~\\ref{sec:coverage-tunes})", "where they also serve as priors (Sec.~\\ref{sec:coverage-tunes})", (10,)),
            ("a second GiBUU version printed", "records_r13_sec5.tex", "NuWro 21.09~\\cite{Golan:2012wx} and GiBUU 2019~\\cite{Buss:2011mx} on carbon", "NuWro 21.09~\\cite{Golan:2012wx} and GiBUU 2021~\\cite{Buss:2011mx} on carbon", (11,)),
            ("a second NuWro version printed", "records_noteapp_supplementary.tex", "NuWro 21.09 & C &", "NuWro 19.02 & C &", (11,)),
            ("the cmodel-gibuu-enu macro 25", "values_fived16.tex", "\\@namedef{fv@cmodel-gibuu-enu}{20}", "\\@namedef{fv@cmodel-gibuu-enu}{25}", (6,))):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   gap 1 sentence mutation {old!r} in {f}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        expect(f"{f}: {what}", trial, idx)
    return caught, ok


def text(name: str, sources: dict[str, str]) -> str:
    """The source with LaTeX comments (an unescaped % to the end of the line) removed and whitespace collapsed."""
    return _stripped(sources[name])


@functools.lru_cache(maxsize=4096)
def _stripped(src: str) -> str:
    """text()'s result for one source string, keyed by the string's content: a perturbed copy is a different key, so
    each distinct content is stripped once per run (the self-test evaluates the same sources hundreds of times)."""
    return re.sub(r"\s+", " ", re.sub(r"(?<!\\)%[^\n]*", "", src))


def evaluate(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    rows = []
    for label, src, pat, fn, mode in CHECKS:
        m = re.findall(pat, text(src, sources))
        if len(m) != 1:
            rows.append((label, False, f"printed value found {len(m)} times in {src} (expected 1)"))
            continue
        printed = m[0] if isinstance(m[0], tuple) else (m[0],)
        comp = fn()
        comp = comp if isinstance(comp, tuple) else (comp,)
        if mode == "round":
            good = all(abs(c - float(p)) <= half_ulp(p) for c, p in zip(comp, printed))
        elif mode == "round-3dp-source":  # the record prints 3 dp: every value it can stand for must round to `printed`
            good = all(abs(c - float(p)) + 0.0005 <= half_ulp(p) + 1e-12 for c, p in zip(comp, printed))
        else:  # below: true, and no looser than one unit of the printed precision
            good = all(float(p) - 2 * half_ulp(p) <= c < float(p) for c, p in zip(comp, printed))
        rows.append((label, good, f"printed {'/'.join(printed)} | receipt {'/'.join(f'{c:.6g}' for c in comp)} | {mode}"))
    m = re.findall(EDGE_SENTENCE, text("records_r13_sec5.tex", sources))  # Sec. 5 rewrite 2026-12-08: kept verbatim there
    if len(m) != 1:
        rows.append(("pT edges, ours vs published (edges/root_axis.out, Binning.h)", False,
                     f"edge sentence found {len(m)} times in sec5_xsec.tex (expected 1)"))
    else:
        o1, o2, o3, step, p1, p2, p3 = m[0]
        good, info = pt_edges_printed_exact([o1, o2, o3], [p1, p2, p3], step)
        rows.append(("pT edges, ours vs published (edges/root_axis.out, Binning.h)", good, info))
        m2 = re.findall(EDGE_STEP_APPC, text("records_noteapp_supplementary.tex", sources))
        rows.append(("pT edge step in records_noteapp_supplementary.tex equals sec3's, exactly", len(m2) == 1 and m2[0] == step,
                     f"appendix C prints {m2} | sec3 step {step}"))
        found = {f: re.findall(EDGE_STEP_COPY, text(f, sources)) for f in EDGE_STEP_COPIES}
        good = all(len(found[f]) == n for f, n in EDGE_STEP_COPIES.items()) and \
            all(x == step for v in found.values() for x in v)
        rows.append((EDGE_STEP_ALL, good, f"printed {found} | expected counts {EDGE_STEP_COPIES} | sec3 step {step}"))
    rows += mode_split_claims(sources)
    rows += ibub_claims(sources)
    rows += evw5d_claims(sources)
    rows += evw2d_claims(sources)
    rows += clip2d_claims(sources)
    rows += regrade_vf_claims(sources)
    rows += t2a_claims(sources)
    rows += c2_claims(sources)
    rows += trim_claims(sources)
    rows += sec5r_claims(sources)  # Sec. 5 rewrite 2026-12-08
    rows += coverage139_rows.claims(sources, text)  # coverage at 139.57 MeV against its record, 2027-01-01
    rows.append(_hc_columns_135(sources))
    rows += fold_claims(sources)  # the misfit to our own muon counts, 2026-12-23
    rows += v2_front_claims(sources)  # version 2 (2026-12-23): the abstract's and Sec. 1's hand-written numbers
    rows += highpz_claims(sources)
    rows += oofvc_claims(sources)
    rows += ptmc_claims(sources)
    rows += threed_claims(sources)
    rows += primer_corner_claims(sources)
    rows += audit1_claims(sources)
    rows += gap1_claims(sources)
    rows += fn51_claims(sources)  # gap 4's row retired 2026-12-07 (Joseph); Sec. 5.1's footnote
    rows += audit2_claims(sources)
    rows += batch3_claims(sources)
    rows += batch3w_claims(sources)
    rows += n12_claims(sources)
    rows += audit4_claims(sources)
    rows += audit5_claims(sources)
    rows += lit_claims(sources)
    rows += cite_claims(sources)
    rows += r7_claims(sources)
    rows += ibucov_claims(sources)
    rows.append(ben_freeze_row(sources))
    rows.append(release_comments_row(sources))
    rows.append(s6_2d_row(sources))
    rows += r9_claims(sources)
    rows += r10_claims(sources)
    rows += r11_claims(sources)
    rows += cpub_rows(sources)
    rows += readability_claims(sources)
    for label, src, pat, fn, lo, hi in VERBAL:
        found = len(re.findall(pat, text(src, sources))) == 1
        c = fn()
        rows.append((label, found and lo <= c <= hi, f"phrase found={found} | receipt {c:.3f} in [{lo}, {hi}]"))
    return rows


def regen_a45(which: str) -> dict:
    """regenA A4's or A5's readout on the published pT edges (#1329, #1330)."""
    return json.loads((STATE / f"ibu-chi2-20261123/regenA{which}/out/readout_e.json").read_text())


NUM_WORD = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
ORDINAL = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth"}
# The eigenmode sentences on the published pT edges (Joseph's wording, 2026-11-25), bound to A4 and A5
MODE_CAPTION = (r"(\w+) of the six eigenvectors of \$V_\{\\mathrm\{pub\}\}\$ with the largest contributions to the quadratic "
                r"distance from Ref\.~\\cite\{MINERvA:2021owq\}, in panels (\([a-f]\)(?:--\([a-f]\))?(?:(?:, | and )\([a-f]\)(?:--\([a-f]\))?)*), concentrate "
                r"at the highest")
MODE_APPC7 = (r"The ten smallest-eigenvalue modes carry \$([0-9.]+)\\%\$ of the distance\. Among the six largest contributors, "
              r"(\w+) are concentrated in the highest-\$p_\\parallel\$ bins and have "
              r"\$\\lambda_k/\\lambda_\{\\max\}\\lesssim10\^\{(-\d+)\}\$, while the (\w+) lies at lower \$p_\\parallel\$ "
              r"and has a relative eigenvalue of \$(\d)\\times10\^\{(-\d+)\}\$")
MODE_REC18 = (r"Of the five largest contributors, (\w+) lies? in the smallest-\$\\lambda\$ tenth of the spectrum\. Of the six "
              r"leading modes, the (\w+) in the highest-\$\\pPar\$ bins are all poorly determined directions "
              r"\(\$\\lambda/\\lambda_\{\\max\}\\lesssim10\^\{(-\d+)\}\$\)\. The (\w+) is a moderate-\$\\lambda\$ mode "
              r"\(\$\\lambda/\\lambda_\{\\max\}\\approx(\d)\\times10\^\{(-\d+)\}\$\)")


def panel_letters(spec: str) -> list[str]:
    out = []
    for a, b in re.findall(r"\(([a-f])\)(?:--\(([a-f])\))?", spec):
        out += [chr(c) for c in range(ord(a), ord(b or a) + 1)]
    return out


def mode_split_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    """Fig. 14's caption, appC:7 and records_r03_twod.tex:18 against A4/A5: count words, panel letters, the decade bound on
    the high-p_par modes' lambda/lambda_max (true, and no looser than one decade), and the other mode's value at 1 s.f."""
    a4, a5 = regen_a45("4"), regen_a45("5")
    high, low = a5["six_split"]["high_pz"], a5["six_split"]["lower_pz"]
    lam = [m["lam_rel"] for m in sorted(a5["modes"], key=lambda m: m["rank"])]
    high_letters = [chr(ord("a") + i) for i in high]
    hmax = max(lam[i] for i in high)
    other = f"{lam[low[0]]:.0e}" if len(low) == 1 else None

    def decade(e: str) -> bool:
        return 10.0 ** (int(e) - 1) < hmax <= 10.0 ** int(e)

    def rest(word: str) -> bool:  # "the sixth" names the one remaining mode
        return len(low) == 1 and word == ORDINAL[len(high) + 1]

    rows = []
    m = re.findall(MODE_CAPTION, text("records_noteapp_supplementary.tex", sources))
    lab = "A5/A4 Fig. 14 caption: count and panels at the highest p_par"
    if len(m) != 1:
        rows.append((lab, False, f"caption found {len(m)} times (expected 1)"))
    else:
        word, spec = m[0][0], m[0][1]
        letters = panel_letters(spec)
        good = (NUM_WORD.get(word.lower()) == len(letters) and letters == a4["modes_share_gt_half"] == high_letters)
        rows.append((lab, good, f"printed {word} {letters} | A4 {a4['modes_share_gt_half']} A5 {high_letters}"))
    m = re.findall(MODE_APPC7, text("records_noteapp_supplementary.tex", sources))
    lab = "A5 appC:7: count, decade bound, the other mode"
    if len(m) != 1:
        rows.append((lab, False, f"sentence found {len(m)} times (expected 1)"))
    else:
        _, word, e1, rword, c, e2 = m[0]
        good = NUM_WORD.get(word) == len(high) and decade(e1) and rest(rword) and other == f"{c}e{int(e2):+03d}"
        rows.append((lab, good, f"printed {word}, <~1e{e1}, the {rword} {c}e{e2} | A5 {len(high)} high, max {hmax:.3g}, other {other}"))
    m = re.findall(MODE_REC18, text("records_r03_twod.tex", sources))
    lab = "A5 records_r03:18: top five in the smallest tenth, count, decade bound, the other mode"
    if len(m) != 1:
        rows.append((lab, False, f"sentence found {len(m)} times (expected 1)"))
    else:
        tword, word, e1, rword, c, e2 = m[0]
        good = (NUM_WORD.get(tword) == a5["top5_in_smallest_tenth"] and NUM_WORD.get(word) == len(high) and decade(e1)
                and rest(rword.lower()) and other == f"{c}e{int(e2):+03d}")
        rows.append((lab, good, f"printed {tword}/{word}, <~1e{e1}, the {rword} {c}e{e2} | A5 top5 "
                                f"{a5['top5_in_smallest_tenth']}, {len(high)} high, max {hmax:.3g}, other {other}"))
    return rows


IBUB_DIR = "measurement-paper/5d-community-20261024/fd/receipts-ibub/connect/readout-20261125"
IBUB_TUNES = ("G18", "AR23")
IBUB_OVERRIDE: dict | None = None  # the self-test's planted readouts


def ibub_verified(tune: str) -> dict:
    """IBUB's committed readout at one held-out tune, refused unless its sha256 is the one RECORDS.SHA256SUMS.txt holds."""
    d = STATE / IBUB_DIR
    raw = (d / tune / f"ibub_{tune}.json").read_bytes()
    want = [ln.split()[0] for ln in (d / "RECORDS.SHA256SUMS.txt").read_text().splitlines()
            if ln.split()[1:] == [f"out-{tune}/ibub_{tune}.json"]]  # the fetch recorded it under out-<tune>/
    if len(want) != 1 or hashlib.sha256(raw).hexdigest() != want[0]:
        raise ValueError(f"IBUB readout {tune} is not the recorded file")
    return _json(raw)


def ibub() -> dict:
    return IBUB_OVERRIDE if IBUB_OVERRIDE is not None else {t: ibub_verified(t) for t in IBUB_TUNES}


def ibub_summaries() -> list[dict]:
    return [r["readings"][k]["summary"] for r in ibub().values() for k in ("K5", "K10")]


def ibub_one(values: list) -> float:
    """A value every readout must share (the unit count, the cell count): refuse if they differ."""
    if len(set(values)) != 1:
        raise ValueError(f"IBUB readouts disagree: {values}")
    return float(values[0])


def ibub_units() -> float:
    rs = ibub().values()
    if any(r["C-COMPLETE"]["missing"] for r in rs):
        raise ValueError("an IBUB readout has missing units")
    return ibub_one([r["C-COMPLETE"]["units"] for r in rs])


def ibub_cells() -> float:
    return ibub_one([sum(lab.startswith("cell:") for lab in r["readings"][k]["labels"])
                     for r in ibub().values() for k in ("K5", "K10")])


def ibub_median_range(method: str) -> tuple[float, float]:
    x = [s[method]["median_abs_rel_pct"] for s in ibub_summaries()]
    return min(x), max(x)


def ibub_smaller_cells() -> tuple[float, float, float]:
    x = [s["cells_ibu_smaller_abs_bias"] for s in ibub_summaries()]
    return float(min(x)), float(max(x)), ibub_cells()


ITER_WORD = {"five": "K5", "ten": "K10"}
IBUB_SENTENCE = (r"At (\w+) held-out GENIE v3 tunes, the method bias of binned IBU at (\w+) and (\w+) iterations (\w+ \w+) "
                 r"from that of the refined OmniFold estimator over the same [0-9]+ pseudo-experiments\. IBU's bias is "
                 r"somewhat (\w+) on average:")


def ibub_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    """appC's IBUB sentence (Joseph's wording, 2026-11-25): "both" tunes are the readouts' truths, "five and ten" their
    iterations, "differs significantly" is reading == DIFFER at each, and "smaller on average" is IBU's median absolute
    bias below OmniFold's at each tune and iteration count."""
    lab = "IBUB appC: tunes, iterations, DIFFER at each, IBU's median below OmniFold's"
    m = re.findall(IBUB_SENTENCE, text("records_noteapp_supplementary.tex", sources))
    if len(m) != 1:
        return [(lab, False, f"sentence found {len(m)} times (expected 1)")]
    both, w1, w2, verb, side = m[0]
    rs = ibub()
    ks = [ITER_WORD.get(w1), ITER_WORD.get(w2)]
    ok_tunes = both == "both" and sorted(rs) == sorted(IBUB_TUNES) and all(rs[t]["truth"] == t for t in rs)
    ok_k = ks == ["K5", "K10"] and all(sorted(r["readings"]) == ["K10", "K5"] for r in rs.values())
    readings = {(t, k): rs[t]["readings"][k]["reading"] for t in rs for k in ("K5", "K10")}
    ok_differ = verb == "differs significantly" and all(v == "DIFFER" for v in readings.values())
    below = [rs[t]["readings"][k]["summary"]["IBU"]["median_abs_rel_pct"] < rs[t]["readings"][k]["summary"]["OF"]["median_abs_rel_pct"]
             for t in rs for k in ("K5", "K10")]
    ok_side = side == "smaller" and all(below)
    ok_runs = all(r["verdict"] == "PASS" and not r["controls_failed"] and not r["stop"] for r in rs.values())
    return [(lab, ok_tunes and ok_k and ok_differ and ok_side and ok_runs,
             f"printed {both}/{w1},{w2}/{verb}/{side} | truths {sorted(rs)}, readings {sorted(set(readings.values()))}, "
             f"IBU median below OF {sum(below)}/{len(below)}, runs PASS {ok_runs}")]


# Trim round 2026-12-08 (director-note; Secs. 2, 3.2 and 3.3 rewritten with Joseph): the sentences that print numbers
# new to the note body, or numbers whose old sentence now lives only in records_r11_trim.tex. Each is bound to the same
# record the earlier wording rested on.
TRIM_IBUB = "The earlier version has the larger median absolute bias."
# 2026-12-23 (version 2): the sentence says that the ratio is the separate 2D unfolding's, which is what the record holds.
TRIM_C2_RATIO = ("An earlier version of muon-only OmniFold, made from the same inputs as the IBU, has a ratio of 0.425, so the difference points to the unfolding method.")
TRIM_C2_IBU = "for OmniFold and 1.05 for IBU."
TRIM_BKG = ("The two methods differ by more than one statistical standard deviation in 14 of the 205 bins, all at the edges of the measured region. There, purity subtraction is off from the truth by up to 5.9 standard deviations, and negative-weight subtraction by at most 0.44.")
TRIM_R08 = ("are the whole lowest-$\\pPar$ row ($1.5$--\\SI{2.0}{GeV/c}) and five cells along the high-$\\pT$, low-$\\pPar$ "
            "boundary. In them, the purity estimate's mean residual against the truth is $+0.78$ to $+5.89\\,\\sigma_{\\mathrm{stat}}$",
            "the refined estimate's mean residual is within $\\pm0.44\\,\\sigma_{\\mathrm{stat}}$ in every cell.")


def trim_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    s4, s5 = text("sec4_closure.tex", sources), text("sec5_xsec.tex", sources)  # moved from Sec. 3 on 2026-12-26 (Joseph)
    out = []
    # (1) Sec. 5.1's IBU/OmniFold median absolute biases: min and max over the two tunes and K=5, 10 (IBUB readouts,
    # the same records ibub_claims binds; records_noteapp_supplementary.tex prints the comparison in words).
    m = s5.count(TRIM_IBUB)
    rs = ibub()
    ibu = [rs[t]["readings"][k]["summary"]["IBU"]["median_abs_rel_pct"] for t in rs for k in ("K5", "K10")]
    of = [rs[t]["readings"][k]["summary"]["OF"]["median_abs_rel_pct"] for t in rs for k in ("K5", "K10")]
    want = (f"{min(ibu):.2f}", f"{max(ibu):.2f}", f"{min(of):.2f}", f"{max(of):.2f}")
    runs = all(r["verdict"] == "PASS" and not r["controls_failed"] and not r["stop"] for r in rs.values())
    out.append(("trim: Sec. 5.1: OmniFold's median absolute bias is above IBU's at both tunes and K=5, 10 (IBUB readouts)",
                m == 1 and max(ibu) < min(of) and runs, f"sentence found {m} time(s) | records {want}, runs PASS {runs}"))
    # (2) the median binwise statistical-SD ratio, ours over the published statistical covariance (C2 c2_eff.json)
    d = c2_records()
    r = d["eff"]["median_sigma_ratio_of_over_statonly"]
    out.append(("trim: Sec. 5.1's median binwise statistical-SD ratios 0.425 and 1.05 (C2 c2_eff.json)",
                s5.count(TRIM_C2_RATIO) == 1 and s5.count(TRIM_C2_IBU) == 1 and c2_ok(d) and f"{r:.3f}" == "0.425" and f"{d['eff']['per_K']['10']['median_sigma_ratio_ibu_over_statonly']:.2f}" == "1.05",
                f"sentence found {s5.count(TRIM_C2_RATIO)} time(s) | record {r:.4f}"))
    # (3) retired 2026-12-23 (version 2): the budget prose is generated, like Table tab:uq-budget
    # (4) Sec. 3.2's paired background test: 20 pseudo-experiments, 14 of 205 bins, purity up to 5.9, negative weight at
    # most 0.44 statistical SDs, and where the bins lie (RE1-REPORT-2.md, the B4-9 and B4-10 pins; records r08:34)
    a = a4()
    r08 = re.sub(r"\s+", " ", (HERE / "records_r08_negweight.tex").read_text())
    rec = _a4_pins(a, "B4-9") and _a4_pins(a, "B4-10") and all(x in r08 for x in TRIM_R08)
    out.append(("trim: Sec. 4.4's paired background test, bins, extremes and locations (RE1-REPORT-2.md; records r08)",
                s4.count(TRIM_BKG) == 1 and rec, f"sentence found {s4.count(TRIM_BKG)} time(s) | record {rec}"))
    return out


# Sec. 5 rewrite 2026-12-08 (director-note; Joseph's Sec. 5 draft, history-cuts/sec5-20261208/): the rewritten Sec. 5
# prints numbers and claims whose earlier sentences now live only in records_r13_sec5.tex (where the old rows still read
# them) and a few numbers new to the note. Each sentence below is bound, exactly once in sec5_xsec.tex, to the record the
# earlier wording rested on, or to the new receipt that computed it: PR #1874's Q_R-alone diagnostic and PR #1875's
# rate-only distance on the published edges.
S5R_QR = "2d-closeout/diag-qr-alone-vs-ref7-20261208/run.txt"  # PR #1874, merged in bd75b8dd
# 2026-12-23 (version 2): the note reports one measurement, the five-observable result, so most of Sec. 5's sentences are new.
# Generated numbers and passages (\fvval{vp-...}) are checked by make_values_note.py --check in build_all.sh and are not
# bound again here. The rows below bind the sentences and numbers written by hand. The rate-only distance (PR #1875) and
# version 1's correlation scan (PR #1879) are no longer printed, so their receipts are no longer read.
S5R_OVERRIDE = None  # the self-test plants altered receipt text here: {"qr": str}

# Version 2's records (139.57 MeV, PRELIMINARY), each pinned by sha256.
V2_PROJ = "v2-5d-own-weights-20261227/projection/"
V2_RHO = "v2-5d-own-weights-scan-20261227/rho-scan/"  # RHO-SCAN-139-1223, repeated with the missed events' own weights: the comparison with Ref. [7] under an assumed correlation
V2_WORDS = "v2-20261130/v2-note-words-20261222/"
V2_FOLD = "muon-fold-20261223/"  # science T1: each muon result passed back through the simulated detector, against the measured counts
V2_MUON = "v2-20261130/muon-only-20261231/"  # muon-only OmniFold at 139.57 MeV (the earlier one is the "separate 2D" of the other records)
V2_PINS = {
    "projection": (V2_PROJ + "projection/projection.json", "704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7"),
    "comparison": (V2_PROJ + "comparison/comparison.json", "2c077d6355b54d2e65094e2918f2373e3b3e6d53bc9370a26e19543c007bdc5a"),
    "four": (V2_PROJ + "comparison/four-results.json", "3a70b4fc175ec2bba4115b1816504e28ed62da559d2a6615f86b20863bd034a3"),
    "figs": (V2_PROJ + "note-figures/figures.json.txt", "19767a6bea28e9ef8a90dc2e4d479b82568c14a5f207b1f9fa5e4c7fad2e64e5"),
    "cells16": ("v2-20261130/fig10-own-weights-20261228/fived16_combined_values.json",
                "32317e3abafbf22ba03089a6336363e1dd2bc3ae40dfa84abc2ccd8a833f360c"),
    "nuwroch": ("v2-5d-own-weights-20261227/fd/nuwro-ch-20261223/nuwro_ch_values.json", "4cb24b53dfb4ddf056d00621c52e8fd23843983a3fa88f3d8b26c18cbe6f0005"),
    "fluxtail": ("v2-5d-own-weights-20261227/flux-tail/result.json.txt", "aa43a3a5c087ffb3b2fa99ad69ea2f1f2b72f7ec01a1b8034e26b1043ceebbb1"),
    "fluxtail-readme": ("v2-5d-20261222/flux-tail-20261223/README.md", "88b78aaf33193b8b631d9bff7d9eb292642e8bea404117c407b9d0c97e1d689f"),
    "missed": ("measurement-paper/5d-community-20261024/missed-event-20261222/readout/readout.json",
               "238feeae76fca384266840a8ad36a1f650f4a9509d493a06b1b3a951ca847549"),
    "shares": ("v2-5d-own-weights-20261227/shares/shares.json.txt", "b415b14b925e1ceebbc96b430412b097f9f58e767368bcdf04e30dc7ce21fd2c"),
    "sec2": ("v2-20261130/sec2-139-20261223/sec2_counts_139.json", "47adc862e787425e9866d29561cb94f254179f59826302a5f9223f11fdfd5157"),
    "merge139": ("v2-20261130/sec2-merge139-20261223/sec2_merge_139.json", "85658b2f30dcb418b7a2e361b66663a89dbbb9676ddea0838010f135a4ca8e6e"),
    "pairs": ("v2-5d-own-weights-20261227/pairs/pairs.json.txt", "79745f4aa3639677c9964dffb11e980be6d7b111b0519bb6dadf698970c5047b"),
    "k167": ("measurement-paper/5d-community-20261024/ensemble-20261207/factor167-20261227/reading/RESULT.json", "d52e096dd6bc133a24f1a219d9efa250926ef162c5be5fd0c01607daf86a979b"),
    "k167-sigma": ("measurement-paper/5d-community-20261024/ensemble-20261207/factor167-20261227/reading/table-scaled.tsv", "02e4d57959e6806bf3becdf9da82051a3a3acfe19df2943b0446c05e11bd0de9"),
    "w-input": ("measurement-scoping/pv-ladder/w-readout-20261226/report.json.txt", "2f5a38bbb8d0ff5c664784a648cd666eb145efe6b278ad18834f92c299b53094"),
    "migration": ("v2-20261130/bin-migration-20261228/bin_migration_139.json", "d232cebea383e4d8f2ecb8f72dacb8e82e9eff8f886ef45fcd87c987ac95ea03"),
    "agree": (V2_PROJ + "comparison/agreement.json", "6c1bfaba99585bd1ba32c4150eada7ffc307d9b5eac36a3b70ac86577bd32640"),
    "defratio": ("v2-20261130/eavail139/defratio-20261208/receipts/fetch-20261209/defratio.json",
                 "9e1333b7efec0e8b657408eec5e7afc0122677c9877ef2ecd3124795ed1f434d"),
    "rounding": ("v2-20261130/rounding139-20261223/rounding-139.json",
                 "c7fcd77cf556898976ab23f2e7558c68631b95003f822c9d59c3165a17c352a4"),
    "closure": ("v2-20261130/closure139-20261222/nominal-result-20261223/result.json",
                "f6cda105cb19147c0739cb9e0f4194cb4b6db51580b915c7a94d45f051adf07f"),
    "purity139": ("v2-20261130/purity139-20261222/bias-139.json", "e8af6486bbd78cb8ac424921b05bc47767763af791707da0eebd1fa5a011cd71"),
    "closure153": ("v2-20261130/closure139-20261222/nominal-153-result-20261223/result.json",
                   "1517766faaea34ffe52ca658579f130f3704ffe375b7a59a6290c9f35bee1117"),
    "weights139": ("v2-20261130/weights139-20261223/weights139.json", "abda789013e5f32421e764e1a413d387460629b3952ff85118459c3190248101"),
    "fig5": ("ibu-trace-20261223/fig5/run/fig5.json", "da28144943bc6ff4e6e30b3072c0c8a96acca0cc8d1f2f60474139f347506366"),
    "pion-mass": ("../DECISION-20261222-joseph-sec2-pion-mass.md", "56b7b2aff759222c9b0f86fde08e4ec5bdcd6e5d9132f0d973674906dc8fbd37"),
    "placement": (V2_RHO + "placement/placement.tsv", "992b24250ada127491722691982606f6e181bf7c4f459f424880478ca4408d63"),
    "placement-log": (V2_RHO + "placement/run.txt", "d79d275b11478c93de7e9b4e785e6d5fbdaf7752d1f9f1b238e3afa522f0288c"),
    "fold": (V2_FOLD + "fold-2.json", "a6c8860e6b159160b9422777a225c6e2b08cce6eab42a88267f39f0c022fa1e0"),
    "fold-table": (V2_FOLD + "table205.tsv", "4387b1954dda81dc13f89803910018d008dcd96e9f63a736d423d26f4efc6d93"),
    "fold-others": (V2_FOLD + "table205-others.tsv", "58bdbad2a6931f4c5b52a93bd2a2a376ee5f9596b37407d8cc587188c33c351f"),
    "new2d": (V2_MUON + "pass-back.json.txt", "54b2df2a70fcd451548b139630637fe533deb568b37a874e3ba97ce7ea030b40"),
    "new2d-bins": (V2_MUON + "pass-back-bins.tsv", "5fa295462d84868cc5589a8ff05953e7d2b6f0239ebd93ea7c0fc2df9275334f"),
    "muon205": ("v2-20261130/muon205-comparison-20270101/readout.json", "bfa07fa3d342234e049a643fddbc460146970ed1fae316d9a8c4ec5d08326461"),
    "prior-norm": ("measurement-paper/5d-community-20261024/prior-norm-20261223/record-20270101/result.json.txt", "4b9175a7cc2ed77ce7c3567c86d3241f32404df2dececaa41b0ef8f0d25a353f"),
    "new2d-pairs": (V2_MUON + "pairs-new.json.txt", "505a80f5416f797f4d47074c982a082aa22c2e8f8b2eaf49edc1c0891f1a98a7"),
    "fold-log": (V2_FOLD + "table205.log", "f9ec6dc363591ff9f7c3ccdb340485e9ceb37547e4d025416a86afa9909767b3"),
    "fold-rules": (V2_FOLD + "T1-RULES.md", "3a20bd5f513e43cb8d794bac2604376b288eadbe6057f3cb555378b9d0e740fe"),
    "fold-clean": ("fold-cleaning-20261224/read-f-1.json", "522d36bc4dc62ce312b6636e743ed198a7128c12274caab1d9c5930314335198"),
    "fold-response": ("fold-response-20261224/recalc-t1g-1.txt", "6d202dd778105fc00762450586c0fb602d77a9ba8aff32001cb217e59327b3a4"),
    "fold-ibu139": ("fold-ibu-20261224/at-139/b-1.json.txt", "76c90926e81c775dfae418d516a798ec2688dc4f7d4b65a37dde59abd3647be7"),
    "spectra139": ("v2-20261130/model-bias-cover-20261224/spectra-result-20261228/result-scaled.txt", "ba47f5244e90ae31423f6648c7257394e58058fea4bdf4c28d6ddc2aa203edad"),
    "bias-second": ("v2-20261130/model-bias-cover-20261224/second-1.txt", "3b1e314fe7cdb29e7624379b50b9ed5deff5d1d969881d34d445b761a93f18b7"),
    "bias-first": ("v2-20261130/model-bias-cover-20261224/spectra-1.txt", "a781a85cd3df2ebdb041c824d67b7fc4f5486ec0ded50b5d99db4ff63b981c34"),
    "bias-share": ("v2-20261130/model-bias-cover-20261224/share-below08-1.txt", "8e27cf3a60146a8e8f9193ede496b3b3efa51600026cd4ad91ff0ab976da33d6"),
    "bias-marks-out": ("v2-20261130/model-bias-cover-20261224/mark-bins-1.txt", "8dfc46e48ab640b41ae6c4d73761958aea14c27aa389c7c17278496b704a5bba"),
    "bias-marks": ("v2-20261130/model-bias-cover-20261224/marks.json", "f0c7ed77e5b7ae9c061ea83668e87a1ba2d12f872fb9b6a0b9f9b0de9db47a92"),
    "bias-prior": ("v2-20261130/model-bias-cover-20261224/prior-shift-1.txt", "758c0d7487003544c29e8f80d18bbb3ed40d13a6860f399114291ebc58e787f2"),
    "bias-ibu2d": ("v2-20261130/model-bias-cover-20261224/binned-ibu/ibu-2d.json.txt", "b8626a6b44658b3794ced0b16ec923146d072b5799fdb7d2960a2b1975d7a84e"),
    "figs-outlined": ("v2-5d-own-weights-20261227/projection/note-figures/figures.json.txt", "19767a6bea28e9ef8a90dc2e4d479b82568c14a5f207b1f9fa5e4c7fad2e64e5"),
    "iterations": (T3_REL, T3_SHA),  # Tier 3's readout, for the bias at each number of iterations
    "tilt139": ("v2-20261130/closure139-20261222/prior-tilt-result-20261224/result.json", "264cc3f75df900711d9de6c0de8a3a5b7e6462d116e4faaff384dfe87ebbfdc8"),
    "tilt-new": ("v2-20261130/model-bias-cover-20261224/new-covariance-20261228/tilt.json.txt", "b77c12af943c2eacca29f9c7bf260b0a821d856410a3a21571a7ecb2452aeaf9"),
    "gen-new": ("v2-20261130/model-bias-cover-20261224/new-covariance-20261228/generators.json.txt", "b49054f7989c1c693a4bcce4868c1d6480364beb4cb081c34c87d990406657a4"),
    "shapes-new": ("v2-20261130/model-bias-cover-20261224/new-covariance-20261228/shapes.json.txt", "44512a04d8e9da271a910617bfb367d8eaa1c6a530b875c5c92f02549c82ca71"),
    "gen139": ("v2-20261130/closure139-20261222/generators-result-20261225/result.json", "36c51e5fa0ac2c8e4cc28a49d19c861c03056940ce71fe6d09462eb460e97a22"),
    "scale139": ("v2-5d-own-weights-20261227/fd/with-vf/data-product/fd_data_product_vf.json", "a72401959aec3d5e81586671235e4acb650c6cc29ab48d624895a2cadd4b690e"),
    "prr-vf": ("measurement-paper/5d-community-20261024/fd/with-vf/p2/prr.vf.json", "fc9afee77250940de23500947230d04670a23ce9f763d21ea71b4667b4d3feb5"),
    "stat205": ("v2-5d-20261222/stat-ratio-20261227/stat205.json.txt", "bc5547b16516b65f849a269fab009b27f3baa45762690efacdc1c4a92d25a390"),
    "sum205": ("v2-5d-20261222/stat-ratio-20261227/sum205.json.txt", "ad555587a70bf5358c3849a09e5b01c67f0e5b6b5b388c90faf9126adce4776f"),
    "proj-cmp": ("v2-5d-own-weights-20261227/projection/comparison/comparison.json", "2c077d6355b54d2e65094e2918f2373e3b3e6d53bc9370a26e19543c007bdc5a"),
    "feat-of": ("v2-20261130/features139-20261224/readout-20261226/numbers.json.txt", "6ef89549c9a4397487618ca4e2f7460e98f8273124ce55443f1b83fa30af0b87"),
    "feat-second": ("v2-20261130/features139-20261224/readout-20261226/second.json.txt", "62dc4ff30d35285bceeebaf4114561b2341fa4810d06def8bbf875e962ab6c32"),
    "feat-ibu": ("v2-20261130/features139-20261224/readout-20261226/ibu-run.json.txt", "fe4cf2a1fbc258a8725abc2cd09dfbd55275246d5d459bf270d3f42e7db5836f"),
    "feat-compare": ("v2-20261130/features139-20261224/readout-20261226/ibu-compare.json.txt", "6338771ac18531487064183d90b0e76dd92f826632f6c74849b7714e2d17d34e"),
    "feat-rules": ("v2-20261130/features139-20261224/RULES.md.txt", "57cd4380c60c9ecd74e938991c9ee5fedf77c1591cf2bb45e829bd3ffc828a49"),
    "feat-sigma": ("v2-5d-own-weights-20261227/projection/projection/projection.json", "704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7"),
    "shapes139": ("v2-20261130/closure139-20261222/shapes-result-20261226/result.json.txt", "c2a09e7087f59424921f943586ac50070584a3247f72f0677ed6c5a8d3f66ab5"),
    "truew139": ("v2-20261130/true-weights-139-20261225/readout-20261226/readout.json.txt", "db9d9dd957d3e067c9a1a462b99efd57efe4fa89922d4b3809db0b25e8533d5f"),
    "gibuu-range": ("v2-20261130/gibuu-range-20261225/gibuu-range.json", "21b821cd37fcf98a233055c7ffa38c24241e0063e748dac70f3cecf602810fa7"),
    "ibu-w139": ("ibu-limits-bc-20261224/b139.json.txt", "e5395e01b1250431b7f7accabc85f165191c7ec8a16e67cc69406db796adc81d"),
    "iter-check": ("iterations-20261224/iter-check-1.json.txt", "d7e508d50440f955c1a4131c79145a0be60997849479932a58c8d6ad760d4684"),
    "fold-ref7": ("fold-ibu-20261224/d-1.json", "57e1e597ebfe9fbaee3534f798d2c718a78fb4d0324ae3809776c05c45c66e32"),
    "fold-hadron": ("fold-hadronic-20261223/read-1.json", "9a2891af760fefcb0e906d7afd9bba064364db57b893221fc86dce1f7d43a4e4"),
    "fd-uninflated": ("measurement-paper/5d-community-20261024/fd/with-cpl/readout/fd_f0b_readout.json", "5f542830561731b567f2b97d78e5e9677a9802a35ef9c21855828bf184e6f3d6"),
    "fd-reported": ("measurement-paper/5d-community-20261024/fd/with-vf/readout/vf-with-S/fd_f0b_readout.json", "432243e15469bc4e120ab2bddd0ab37ae687764b76832d5d9fa6a7f28eaf90bc"),
    "k117": ("eavail-k-check-20261214/v2-run-20261224/k-check-v2.json.txt", "ae35208ecf7538c6e9a8b383bdbd65240b9fae48a4311410a5e6486b3ebb43a6"),
    "k117-low": ("eavail-k-check-20261214/v2-lowq3-run-20261224/k-check-v2-lowq3.json.txt", "28d4c63a6bce4a69298bbdc6bbb636fb77ecb39c35d839beb323b16dfbd28640"),
    "k117-theses": ("eavail-k-check-20261214/THESES-20261226.md", "9173f0aae3fc2d68ee0838223aa1beebd2d07e0ce4fc4173b1ae0fbecde016ff"),
    "k117-readme": ("eavail-k-check-20261214/README.md", "499478be2d35f31c3d307da8551a8189b9af482fcf1647801c5686df81f45e74"),
    "hcov": ("v2-20261130/hadronic-cov135-20261224/run-135/readout.json.txt", "f5feb52eb0c5da7610d49e8ee3d5b086388c79f749705e53f7c7b04cf021a358"),
    "hcov-bins": ("v2-20261130/hadronic-cov135-20261224/run-135/bins.tsv", "77c46b8300fb40b1211352c45d5dafb2f9ded775f33345b4f2ac05e20ba5e899"),
    "hcov-missing": ("v2-20261130/hadronic-cov135-20261224/missing-share/missing-share.json", "12574feec7ce76dcccd8ede49793d40023cccfd78b363a045fb4e7f61897fa15"),
    "hcov-rules": ("v2-20261130/hadronic-cov135-20261224/DECLARATION.md", "94b1cd51ac2e412de8064158b7b6336905587da4794f1dfb2d61fadbd06bdb46"),
    "scan": (V2_RHO + "scan/out/scan.tsv", "c8da426e662878799caa750d49d9278bd1f731e8772cc7b8e1e46e8777f1cffc"),
    "scan-log": (V2_RHO + "scan/out/run.txt", "23d6f7abaddee2662228fca4e8ddb2d334b5d111b1b3a04f36537f4a991afcd2"),
}
V2_OVERRIDE: dict = {}  # the self-test plants altered records here, by key ("rho" for rho139())


@functools.lru_cache(maxsize=None)
def _v2_read(key: str):
    path, sha = V2_PINS[key]
    raw = (STATE / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError(f"version 2 pin moved: {path}")
    return json.loads(raw) if path.endswith((".json", ".json.txt")) else raw.decode()


def v2rec(key: str):
    """One version 2 record (ValueError on a moved pin). Callers must not mutate it."""
    return V2_OVERRIDE[key] if key in V2_OVERRIDE else _v2_read(key)


def _rounding139() -> tuple[float, ...]:
    """The six numbers of App. D.1's rounding paragraph, recomputed from the sixteen per-cell shifts. All -1.0, which no printed
    value matches, unless it is the 139.57 MeV run with two repeats, the summaries are the cells' and both tolerances are exceeded."""
    d = v2rec("rounding")
    r, tol = d["readings"], d["tolerances_statistical_errors"]
    cells = {k: r[k]["per_cell"] for k in ("over_statistical_error", "over_reported_sd", "percent_of_cross_section")}
    top = {k: max(v) for k, v in cells.items()}
    x = sorted(cells["over_statistical_error"])
    median = (x[7] + x[8]) / 2
    good = (d["definition"] == "139" and d["jitter_seeds"] == [1, 2] and d["cells"] == [f"R{i:02d}" for i in range(16)]
            and all(len(v) == 16 and top[k] == r[k]["max"] for k, v in cells.items())
            and abs(median - r["over_statistical_error"]["median"]) < 1e-12
            and median > tol["median"] and top["over_statistical_error"] > tol["max"] and d["exceeds"] == {"median": True, "max": True})
    return ((top["over_statistical_error"], median, tol["max"], tol["median"], top["over_reported_sd"], top["percent_of_cross_section"])
            if good else (-1.0,) * 6)


def _rounding139_printed() -> tuple[float, ...]:
    """The same six as the note prints them: what stands after "up to" or "at most" is rounded up at the second decimal (the director's rule)."""
    x = _rounding139()
    up = lambda v: math.ceil(round(100 * v, 6)) / 100
    return x if x[0] < 0 else (up(x[0]), *x[1:4], up(x[4]), up(x[5]))


def _nominal139(s: dict[str, str]) -> bool:
    """Records (E3): the limit, the largest mean residual in percent and that residual over its standard error, as printed, are
    the ones the sixteen cells of CLOSURE-139's nominal result give, and by them no cell is beyond the limit."""
    m = re.search(r"\(no mean residual beyond ([0-9.]+) standard errors\) with the negative-weight background subtraction\. Over 40 pseudo-experiments, the largest "
                  r"mean residual is \$([0-9.]+)\\%\$, at ([0-9.]+) standard errors \(R02\)\.", text("records_noteapp_supplementary.tex", s))
    d = v2rec("closure")
    c = d["cells"]
    if (not m or d["schema"] != "closure139-nominal/1" or d["n"] != 40 or [x["name"] for x in c] != [f"R{i:02d}" for i in range(16)]
            or not d["declaration_sha256"].startswith("534643a6ecf5b1cf")):
        return False
    t = [x["mean"] / x["standard_error"] for x in c]
    top = max(range(16), key=lambda i: abs(c[i]["mean"]))
    return (top == 2 and all(abs(a - x["t"]) < 1e-9 for a, x in zip(t, c)) and max(map(abs, t)) <= d["limit"]
            and d["verdict"] == "meets" and d["cells_that_miss"]["number"] == 0
            and m.groups() == (f"{d['limit']:.1f}", f"{100 * abs(c[top]['mean']):.2f}", f"{abs(t[top]):.1f}"))


def _purity139() -> dict | None:
    """Sec. 3.2 and Fig. 2(a), purity subtraction at 139.57 MeV, recomputed from each pseudo-experiment's residuals (9 with background, 4
    without, the same first 4 seeds). None unless the record's own means and errors are these. The six cells are the highest-W cells
    without the corner EW41 (RULES.md, section 2, fixed before the results)."""
    try:
        d = v2rec("purity139")
        if (d["schema"] != "purity139-bias/1" or d["definition"] != "139" or d["cells"] != [f"EW{i}" for i in range(42)]
                or not d["rules_sha256"].startswith("2af27cfb8d6ca23d")):
            return None
        mean, err = {}, {}
        for arm, n in (("bkg", 9), ("nobkg", 4)):
            e = d[arm]["each_percent"]
            if d[arm]["n"] != n or d["seeds"][arm] != list(range(73001, 73001 + n)) or [len(x) for x in e] != [42] * n:
                return None
            mean[arm] = [sum(x[i] for x in e) / n for i in range(42)]
            err[arm] = [math.sqrt(sum((x[i] - mean[arm][i]) ** 2 for x in e) / (n - 1) / n) for i in range(42)]
            if any(abs(a - b) > 1e-9 for ours, theirs in ((mean[arm], d[arm]["mean_percent"]), (err[arm], d[arm]["standard_error_percent"]))
                   for a, b in zip(ours, theirs, strict=True)):
                return None
        six = [5, 11, 17, 23, 29, 35]
        paired = {i: sum(x[i] for x in d["bkg"]["each_percent"][:4]) / 4 for i in six}
        return {"n": 9, "low": min(-mean["bkg"][i] for i in six), "high": max(-mean["bkg"][i] for i in six), "corner": mean["bkg"][41],
                "all_low": all(mean["bkg"][i] < -3 * err["bkg"][i] for i in six), "mean": {i: mean["bkg"][i] for i in six},
                "left_without_background": max(abs(mean["nobkg"][i] / paired[i]) for i in six),
                "background_percent": 100 * d["background_over_signal_high_W"]}
    except (KeyError, TypeError, ValueError, OSError, ZeroDivisionError):
        return None


def _closure153() -> dict | None:
    """Sec. 3.2 and Fig. 2(b), the sixteen-cell estimator at nominal truth at 139.57 MeV: the largest offsets over the 42 (E_avail, W)
    cells and over all 153 quantities, recomputed from each quantity's mean and standard error. None unless the record agrees."""
    try:
        d = v2rec("closure153")
        q = d["quantities"]
        names = [x["name"] for x in q]
        joint = [x for x in names if re.fullmatch(r"J[0-9]+", x)]
        t = [x["mean"] / x["standard_error"] for x in q]
        if (d["schema"] != "closure139-nominal-153/1" or d["n"] != 40 or len(set(names)) != 153 or len(joint) != 109
                or names[:42] != [f"EW{i}" for i in range(42)] or set(names[42:]) - set(joint) != {"EW_all_ones", "total_integrated"}
                or not d["inputs_sha256"]["DECLARATION.md"].startswith("534643a6ecf5b1cf") or any(abs(a - x["t"]) > 1e-9 for a, x in zip(t, q))
                or d["misses"]["number"] != sum(abs(x) > d["limit"] for x in t)):
            return None
        pct = [100 * abs(x["mean"]) for x in q]
        return {"n": d["n"], "cells": 42, "limit": d["limit"], "plane_percent": max(pct[:42]), "all_percent": max(pct),
                "plane_t": max(map(abs, t[:42])), "all_t": max(map(abs, t)), "mean": [100 * x["mean"] for x in q[:42]]}
    except (KeyError, TypeError, ValueError, OSError, ZeroDivisionError):
        return None


def _of(d: dict | None, *keys: str) -> tuple[float, ...]:
    """These numbers of a recomputed record, or -1.0, which no printed value matches."""
    return tuple(float(d[k]) if d else -1.0 for k in keys)


def _purity139_low(s: dict[str, str] | None = None) -> bool:
    """RULES.md's condition for "low in most of the highest-W column": all six cells low by more than 3 standard errors."""
    p = _purity139()
    return bool(p) and p["all_low"]


def _purity139_cause(s: dict[str, str]) -> bool:
    """RULES.md's condition for the cause: also, without background less than a tenth of the bias is left in each of the six cells."""
    return _purity139_low() and _purity139()["left_without_background"] < 0.1


def _closure153_meets(s: dict[str, str]) -> bool:
    """No quantity beyond the limit 3.6, and the largest offset in Fig. 2(b)'s 42 cells is 3.57 standard errors, as the caption says."""
    c = _closure153()
    return bool(c) and c["limit"] == 3.6 and c["all_t"] <= c["limit"] and f"{c['plane_t']:.2f}" == "3.57"


def _second_part() -> dict[str, float] | None:
    """The nominal criterion's second part at 139.57 MeV with the bootstrap standard deviations of 135 MeV: |mean residual| over standard
    deviation, for each of the 153 quantities beyond three standard errors, in the order of their |t|. An estimate, not the criterion."""
    try:
        q, a = v2rec("closure153")["quantities"], receipt("s5e/cand/assess_receipt.json")
        if not _closure153() or [x["name"] for x in q] != a["functional_names"] or a["sigma_replicas"] != 100:
            return None
        far = sorted(((abs(x["t"]), x["name"], 100 * abs(x["mean"]) / w) for x, w in zip(q, a["sigma_rel_pct"]) if abs(x["t"]) > 3), reverse=True)
        return {name: ratio for _, name, ratio in far}
    except (KeyError, TypeError, ValueError, OSError, ZeroDivisionError):
        return None


def _second_part_open(s: dict[str, str]) -> bool:
    """Three quantities beyond three standard errors, at 0.49, 0.44 and 0.46; the largest is under one half by less than the 7% by which 100
    resamplings leave a standard deviation uncertain; and none of the sixteen cells is beyond three standard errors."""
    r = _second_part()
    return (bool(r) and [f"{x:.2f}" for x in r.values()] == ["0.49", "0.44", "0.46"] and 0.5 / 1.07 < max(r.values()) < 0.5
            and len(v2rec("closure")["cells"]) == 16 and all(abs(c["mean"] / c["standard_error"]) < 3 for c in v2rec("closure")["cells"]))


def _closure153_just_under(s: dict[str, str]) -> bool:
    """The largest of all 153 offsets is below the limit, by less than 0.05 standard errors ("just under")."""
    c = _closure153()
    return bool(c) and 0 < c["limit"] - c["all_t"] < 0.05


def _pion_constants(s: dict[str, str]) -> bool:
    """The decision that changed the constant of each charged pion from 135 to 139.57 MeV in Eq. (1), and Eq. (1) as printed."""
    d = v2rec("pion-mass")
    return (d.count("1. 135 becomes 139.57 in the available-energy equation and in the sentence that introduces it.") == 1
            and d.count("we subtract \\SI{135}{MeV}, the neutral-pion mass, from each charged pion's energy.") == 1
            and text("sec2_datasets.tex", s).count("\\sum_{\\pi^\\pm}(E_{\\pi^\\pm}-139.57\\,\\mathrm{MeV})") == 1)


def _fig2_139_removed(s: dict[str, str]) -> bool:
    """RULES.md's condition for Fig. 2's title: the purity result is low in the six cells and the estimator meets its limit in every
    quantity. In each of the six cells, its mean residual is also less than a tenth of purity subtraction's."""
    p, c = _purity139(), _closure153()
    return _purity139_low() and _closure153_meets(s) and all(abs(c["mean"][i]) < 0.1 * abs(m) for i, m in p["mean"].items())


WEIGHTS139_PROGRAM = "nd-unfolding/weights139/measure_weights.py"  # wrote weights139.json (#2776)


def _weights139() -> dict | None:
    """App. D's numbers for the 139.57 MeV weights, recomputed from weights139.json's parts where it has them: the rows with an undefined
    true q3 or W, the pairs of fine cells (each cell once, neighbors along the named variable, the named edge between them, opposite
    signs in every pair, one event weight), the largest |c - 1|, the sixteen integrals' largest changes, and the flux against Ref. [7]'s.
    "program": the record was written by the committed program. None unless its summaries agree with them."""
    try:
        d = v2rec("weights139")
        ev, c, r, run = d["events"], d["completeness"], d["sixteen_cells"], d["the_run_that_wrote_the_weights"]
        edges = evw5d()["constants"]["edges"]                                 # the fine grid's: the same in both versions
        pairs, cells, off = c["each_pair"], [], []
        for p in pairs:
            a, b = p["cells"]
            k = ("pt", "pz", "eavail", "q3", "W").index(p["variable"])
            if ([y - x for x, y in zip(a, b, strict=True)] != [int(i == k) for i in range(5)] or edges[p["variable"]][b[k]] != p["edge"]
                    or p["c_minus_1"][0] * p["c_minus_1"][1] >= 0 or not p["prior_weight_of_the_event"] > 0):
                return None
            cells += [tuple(a), tuple(b)]
            off += [abs(x) for x in p["c_minus_1"]]
        kept, one = r["relative_difference_from_the_reported"], r["relative_difference_with_completeness_1"]
        flux, below = d["flux"]["cm-2_per_POT"], 100 * (1 - d["flux"]["cm-2_per_POT"] / d["flux"]["ref_7_cm-2_per_POT"])
        if (d["schema"] != "weights139/1" or d["definition"] != "139.57 MeV" or len(set(cells)) != len(cells)
                or len(cells) != c["fine_cells_that_differ_from_1"] or c["pairs"] != len(pairs) or max(off) != c["largest_difference"]
                or ev["without_a_true_q3"] + ev["without_a_true_W"] != ev["without_either_or_both"]
                or any(len(x["per_cell"]) != 16 or max(x["per_cell"]) != x["largest"] for x in (kept, one))
                or abs(below - d["flux"]["below_ref_7_percent"]) > 1e-9):
            return None
        return {"rows": ev["in_the_file"], "undefined": ev["without_either_or_both"], "cells": len(cells), "largest_e4": 1e4 * max(off),
                "pairs": len(pairs), "completeness_1_e6": 1e6 * one["largest"], "flux_e8": 1e8 * flux, "below_percent": below,
                "program": hashlib.sha256((HERE.parents[1] / WEIGHTS139_PROGRAM).read_bytes()).hexdigest() == d["program_sha256"],
                "single": r["weights_type"] == "float32" and kept["largest"] < 2 ** -24,
                "bit_for_bit": run["bit_for_bit"] is True and run["control"]["pass"] is True and run["control"]["arrays"] == {"shape": True, "xsec_flat": True}
                and run["control"]["members_equal"] is True and run["control"]["captured_equals_remade"] is True}
    except (KeyError, TypeError, ValueError, IndexError, OSError, ZeroDivisionError):
        return None


def _note_macro(s: dict[str, str], name: str) -> str:
    """A generated macro's printed value in values_note.tex ("<missing>" unless it is defined exactly once)."""
    m = _fv_table(s["values_note.tex"]).get(name, ())
    return m[0] if len(m) == 1 else "<missing>"


def _fig_installed(name: str, sha: str, rec: str) -> bool:
    """make_figures.sh's last pin for the figure, the file in figures/ and the record's file are one sha256."""
    mf = Q10_MF_OVERRIDE if Q10_MF_OVERRIDE is not None else (HERE / "make_figures.sh").read_text()
    pins = re.findall(r"^install_current_fig " + re.escape(name) + r"\s+([0-9a-f]{64})\s*$", mf, re.M)
    return bool(pins) and pins[-1] == sha and all(
        hashlib.sha256(p.read_bytes()).hexdigest() == sha for p in (HERE / "figures" / name, STATE / rec / name))


# The correlation paragraph of Sec. 5.1. Families B and C at the primary cutoff 1e-15, rho = 0.000 to 1.000 in steps of 0.001.
# "Above the 95% limit": p_s < 0.05 for the shapes (chi2 at the row's rank), |z| > 1.96 for the rates.
RHO_GRID = tuple(f"{i / 1000:.3f}" for i in range(1001))
RHO_FAMILIES = ("B", "C")
RHO_CONVERSIONS = ("declared", "both at X_pub", "both at E_R")  # each covariance at its own result; at Ref. [7]'s; at ours


@functools.lru_cache(maxsize=1)
def _rho_read() -> dict:
    def rows(key):
        head, *body = _v2_read(key).splitlines()
        return [dict(zip(head.split("\t"), b.split("\t"))) for b in body]
    shape: dict = {}
    rate: dict = {}
    for r in rows("placement"):
        if r["cutoff"] == "1e-15" and r["family"] in RHO_FAMILIES and r["shape_valid"] == "1":
            shape.setdefault((r["placement"], r["family"]), {})[r["rho"]] = float(r["p_s"])
    for r in rows("scan"):
        if r["cutoff"] == "1e-15" and r["family"] in RHO_FAMILIES and r["rate_valid"] == "1":
            rate.setdefault(r["family"], {})[r["rho"]] = abs(float(r["z"]))
    return {"shape": shape, "rate": rate, "placement-log": _v2_read("placement-log"), "scan-log": _v2_read("scan-log")}


def rho139() -> dict:
    return V2_OVERRIDE["rho"] if "rho" in V2_OVERRIDE else _rho_read()


def _rho_edge(conversion: str) -> float:
    """The lowest rho from which both families put the shapes above the 95% limit at every rho up to 1, recomputed from the
    rows and equal to the set the run printed. NaN if a grid point is missing, the set has a hole or the run differs."""
    d = rho139()
    p = [d["shape"][conversion, f] for f in RHO_FAMILIES]
    if any(tuple(sorted(x)) != RHO_GRID for x in p):
        return math.nan
    above = tuple(r for r in RHO_GRID if all(x[r] < 0.05 for x in p))
    log = d["placement-log"]
    primary = log.split("\n  cutoff 1e-15\n", 1)[1].split("\n  cutoff 1e-10\n", 1)[0]
    if (not above or above != RHO_GRID[-len(above):] or not log.rstrip().endswith("RESULT: every edge is confirmed")
            or primary.count(f"    {conversion:<13} JOINT  D [{above[0]}, 1.000] | N ") != 1):
        return math.nan
    return float(above[0])


def _rho_edge_one(conversion: str, family: str) -> float:
    """The lowest rho from which one correlation model alone puts the shapes above the limit at every rho up to 1 (review, 2026-12-23:
    the joint edge hides that model B starts lower). NaN if a grid point is missing or the set has a hole."""
    x = rho139()["shape"][conversion, family]
    above = tuple(r for r in RHO_GRID if r in x and x[r] < 0.05)
    return float(above[0]) if tuple(sorted(x)) == RHO_GRID and above and above == RHO_GRID[-len(above):] else math.nan


def _rho_setup(s: dict[str, str]) -> bool:
    """Two families, every rho from 0 to 1, and a set above the limit for each of the three conversions."""
    return all(0 <= _rho_edge(c) <= 1 for c in RHO_CONVERSIONS)


def _rho_declared(s: dict[str, str]) -> bool:
    """Each covariance at its own result: above for every rho. The other two were decided after that result was known."""
    return _rho_edge("declared") == 0 and rho139()["placement-log"].startswith("EXPLORATORY: decided after the scan's result was known.")


def _rho_all() -> float:
    """The rho from which all three conversions put the shapes above the limit; below it they must disagree."""
    e = [_rho_edge(c) for c in RHO_CONVERSIONS]
    return max(e) if min(e) < max(e) and not any(math.isnan(x) for x in e) else math.nan


def _rho_rate(s: dict[str, str]) -> bool:
    """No rate above its 95% limit, in either family, at any rho."""
    d = rho139()
    return (all(tuple(sorted(d["rate"][f])) == RHO_GRID and max(d["rate"][f].values()) < 1.96 for f in RHO_FAMILIES)
            and d["scan-log"].count("pub  c=1e-15  PRIMARY     rate  JOINT D none | N [0.000, 1.000] | rho* none  [B and C]") == 1
            and d["scan-log"].rstrip().endswith("RESULT: OK"))


def _s5r_receipt(key: str) -> str:
    if S5R_OVERRIDE is not None:
        t = S5R_OVERRIDE[key]
    else:
        p = STATE / {"qr": S5R_QR}[key]
        t = p.read_text() if p.exists() else ""
    return t if t.rstrip().endswith("RESULT: OK") else ""


def _s5r_one(pattern: str, t: str) -> tuple:
    m = re.findall(pattern, t)
    return (m[0] if isinstance(m[0], tuple) else (m[0],)) if len(m) == 1 else ()


def _s5r_printed(printed: tuple, comp: tuple) -> bool:
    return len(printed) == len(comp) > 0 and all(abs(float(c) - float(p)) <= half_ulp(p) for c, p in zip(comp, printed))


def _s5r_flux(s: dict[str, str]) -> bool:
    """Our flux integral is 1.2% below Ref. [7]'s, whose quoted uncertainty is 3.9% (N2's record; _n2_flux finds the 3.9%)."""
    _, ours, ref7 = _n2_flux(n12())
    return f"{100 * (1 - float(ours) * 1e-4 / (float(ref7) * 1e-8)):.1f}" == "1.2"


def _s5r_int(s: dict[str, str]) -> dict[str, float]:
    return {k: float(v) for k, v in re.findall(r"namedef[{]fv@vp-int-(dpct|unc|ratio-fluxcorr)[}][{]([0-9.]+)[}]", s["values_note.tex"])}


def _s5r_flux_swapped(s: dict[str, str]) -> bool:
    """Our cross section with Ref. [7]'s flux integral, over theirs, is below 1, and what is missing prints as 0.3%."""
    return _s5r_flux(s) and f"{100 * (1 - _s5r_int(s)['ratio-fluxcorr']):.1f}" == "0.3"


def _s5r_integrals(s: dict[str, str]) -> bool:
    """The difference is below a quarter of our uncertainty and of theirs (their total uncertainty on the integral is a macro of the note)."""
    v = _s5r_int(s)
    p = [float(x) for f in s for x in re.findall(r"newcommand[{]?[\\\\]uqPaperIntegral[}]?[{]([0-9.]+)[}]", s[f])]
    return len(p) == 1 and 0 < v["dpct"] < min(v["unc"], p[0]) / 4


def _s5r_edges(s: dict[str, str]) -> bool:
    """The lowest and highest pT bins and the two highest p-parallel bins each differ by more than any other bin of the two projections."""
    o = v2rec("proj-cmp")["with_minerva_1D"]
    a, b = ([abs(x - 1) for x in o[k]["ratio"]] for k in ("P-pT", "P-pz"))
    lim = float(re.search(r"fv@vp-proj-peak-max[}][{]([0-9.]+)[}]", s["values_note.tex"])[1]) / 100
    return (len(a), len(b)) == (14, 16) and max(a[1:-1] + b[:-2]) <= lim < min(a[0], a[-1], *b[-2:])


def _s5r_stat205(s: dict[str, str]) -> bool:
    """Both ratios print from the record: 2,000 replicas, and ours is smaller in at least 200 of the 205 bins."""
    a, b = v2rec("stat205"), v2rec("sum205")
    return (f"{a['median_ratio']:.3f}", f"{b['sum']:.3f}", a["replicas"]) == ("0.354", "0.911", 2000) and a["bins_below_1"] >= 200


def _s5r_fig5(s: dict[str, str]) -> bool:
    """With every selected nu_mu CC event counted, wherever it is reconstructed and also outside the phase space ("both"), our efficiency is
    within the plan's 0.0075 of Fig. 5 in every one of the 205 bins but one. No other counting agrees, and both rules' tests support them."""
    d = v2rec("fig5")
    b = d["bins"]
    out = [x["bin"] for x in b if abs(x["both"] - x["fig5"]) > 0.0075]
    return (d["schema"] == "ibu-fig5-compare/1" and d["controls_pass"] is True and all(v is True for v in d["controls"].values())
            and len(b) == len({x["bin"] for x in b}) == 205 and len(out) == 1
            and {k: v["verdict"] for k, v in d["countings"].items()}
            == {"neither": "DOESN'T AGREE", "R": "DOESN'T AGREE", "N": "DOESN'T AGREE", "both": "AGREES"}
            and d["test_N"]["reading"] == d["test_R"]["reading"] == "SUPPORTED")


def _s5r_oofvc_moves(d: dict, s: dict[str, str]) -> bool:
    o = d["score"]["operands"]
    return (oofvc_before(d, s) and o["D_IBU_R"] < o["D_IBU_0"] and o["D_ER_R"] > o["D_ER_0"]
            and d["score"]["bands"]["r_IBU"] == "LOWER" and d["score"]["bands"]["r_ER"] == "LITTLE CHANGE")


def _s5r_low_recoil(s: dict[str, str]) -> bool:
    """The two cells of the low-recoil comparison: E_avail < 0.4 GeV, q3 [0.4,0.6) and [0.6,1.2), p_par 1.5 to 20 GeV/c, in the
    program that summed version 2's result, and [0.6,1.2) an exact merge of two of the measurement's bins (ASC-2)."""
    code = (HERE.parents[1] / "nd-unfolding/v2_union_cells.py").read_text()
    d = v2rec("comparison")["with_low_recoil"]
    size = ([f"{100 * (x - 1):.1f}" for x in d["ratio"]], [f"{100 * x:.1f}" for x in d["sigma_ours"]], [f"{100 * x:.1f}" for x in d["sigma_minerva"]])
    return (size == (["10.6", "5.9"], ["5.8", "8.6"], ["5.7", "5.7"]) and _asc_merge(cite_records()) and v2rec("comparison")["with_low_recoil"]["cells"] == [0, 1] == v2rec("projection")["views"]["LR"]["cells"]
            and code.count('out["LR"] = one({"eavail": [0.0, 0.4], "q3": [0.4, 0.6, 1.2]}, {"edges": {"pz": [1.5, 20.0]}})') == 1)


def _v2_nuwro_chi2(s: dict[str, str]) -> bool:
    """NuWro's two chi2 are the record's, for 16 cells and the reported covariance, and the carbon sample is another prediction."""
    d, m, c = v2rec("nuwroch"), v2rec("nuwroch")["main"], v2rec("nuwroch")["carbon"]
    x, y = m["chi2"]["total"], c["chi2"]["total"]
    ser = {q["name"]: q for q in v2rec("cells16")["series"]}["nuwro"]["residual_pct"]
    return (d["cells"] == CELLS16 and d["covariance"] == "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"
            and x["matrix"] == y["matrix"] == "C_total + C_resp + C_PL5D + DeltaC_e + V_g" and x["ndf"] == y["ndf"] == 16
            and m["hydrocarbon"] is True and c["hydrocarbon"] is False and "; CH, run directly on hydrocarbon;" in m["label"]
            and "; C12 target;" in c["label"] and (f"{x['chi2']:.1f}", f"{y['chi2']:.1f}") == ("95.5", "89.5")
            and all(abs(m["residual_pct"][k] - ser[k]) < 1e-9 for k in CELLS16))


FLUX_CH = ("genie_cv", "genie_mec", "nuwro_hydrocarbon", "mnvtune_v1")  # the four hydrocarbon predictions of the figure


def _v2_flux_tail(s: dict[str, str]) -> bool:
    """Above 15 GeV the 2019 flux is higher than ours in every bin, most at 40-50 GeV (17.4%, printed "up to 18%"), and the current table is within 1% of ours."""
    d = v2rec("fluxtail")
    b, cur = d["flux_published_2019_over_ours"], d["minerva_current_table"]
    hi = {k: 100 * (1 - 1 / v["published_over_ours"]) for k, v in b.items() if int(k.split("-")[0]) >= 15}
    return (len(hi) == 10 and all(v > 0 for v in hi.values()) and {k for k, v in hi.items() if f"{v:.0f}" == "17"} == {"40-45", "45-50", "40-50"}
            and 17 < max(hi.values()) <= 18 and all(abs(b[k]["current_table_over_ours"] - 1) < 0.01 for k in hi if "current_table_over_ours" in b[k])
            and cur["largest_difference_in_any_bin"] < 0.01 and cur["bins"] == 128 and abs(cur["integral_current_over_ours_minus_1"]) < 0.01)


def _v2_flux_effect(s: dict[str, str]) -> bool:
    """With the 2019 flux in the predictions, our result and its covariance: relative to our result, R14 rises by about 3% and by just under half of our
    uncertainty, no other region by more than 0.12, for each of the four hydrocarbon predictions, and their order by chi2 stays. The record
    says that it was calculated after the comparison was seen and that our result was not unfolded again."""
    d = v2rec("fluxtail")
    P = {k: d["regions"][k] for k in FLUX_CH}
    order = [sorted(FLUX_CH, key=lambda k: P[k][c][q]) for q in ("total", "shape_only") for c in ("chi2_our_flux", "chi2_2019_flux_all")]
    big = CELLS16.index("R14")
    for k in FLUX_CH:
        pc, sg = P[k]["change_percent"]["relative_to_our_result"], P[k]["change_over_our_sigma"]["relative_to_our_result"]
        if not (len(pc) == len(sg) == 16 and f"{pc[big]:.0f}" == "3" and 0.4 < sg[big] < 0.5 and min(sg) > 0 and min(pc) > 0
                and max(x for i, x in enumerate(sg) if i != big) <= 0.12):
            return False
    return (all(o == order[0] for o in order) and all("; CH" in P[k]["label"] for k in FLUX_CH[:3])
            and abs(P["nuwro_hydrocarbon"]["chi2_our_flux"]["total"] - v2rec("nuwroch")["main"]["chi2"]["total"]["chi2"]) < 1e-6
            and d["status"].endswith("calculated after the comparison was seen")
            and '- Our result was not unfolded again with the 2019 flux; in "all" only its normalization changes.' in v2rec("fluxtail-readme"))


def _v2_carbon_term(s: dict[str, str]) -> bool:
    return v2rec("nuwroch")["limit"].startswith("the covariance's generator term (C_model_abs) was made with generator ratios on carbon")


# Sec. 5.3's shares at 139.57 MeV (shares.json.txt, #2798): each share, prior share, z and ratio is tied to the others here.
SHARE_DEFS = {"a": ("J-Eav-q3", [0, 0.4], {"q3": [0.4, 1.2]}), "a1": ("J-Eav-q3", [0, 0.4], {"q3": [0.4, 0.6]}),
              "a2": ("J-Eav-q3", [0, 0.4], {"q3": [0.6, 1.2]}), "b": ("J-Eav-W", [1.5, 100], {"W": [1.8, 100]})}


def _sh139() -> dict:
    """The record's four regions; ValueError unless it is the 139.57 MeV one of the pinned projection and consistent in itself."""
    d = v2rec("shares")
    r = d["regions"]
    if ((d["schema"], d["definition"], d["threshold"]) != ("v2-regional-shares/1", "139", 2.0) or set(r) != set(SHARE_DEFS)
            or d["inputs_sha256"]["projection.json"] != V2_PINS["projection"][1]
            or not d["notes"]["uncertainty"].startswith("the reported covariance, with the inflation")
            or d["notes"]["z"] != "not a calibrated significance"):
        raise ValueError("shares: another record")
    for k, (view, e, other) in SHARE_DEFS.items():
        x, w = r[k], d["notes"]["definitions"][k]
        if (w != {"view": view, "E_avail_GeV": e, **other} or x["view"] != view
                or abs((x["share"] - x["share_tune_v1"]) / x["sigma"] - x["z"]) > 1e-9
                or abs(x["share"] / x["share_tune_v1"] - x["ratio_to_tune_v1"]) > 1e-12):
            raise ValueError(f"shares: region {k}")
    if abs(r["a1"]["share"] + r["a2"]["share"] - r["a"]["share"]) > 1e-12:
        raise ValueError("shares: the two parts do not add up to the low-recoil region")
    return r


def _sh_prints(k: str, ours: str, prior: str, z: str) -> bool:
    x = _sh139()[k]
    return (f"{x['share']:.3f}", f"{x['share_tune_v1']:.3f}", f"{x['z']:.2f}") == (ours, prior, z)


def _sh_total(s: dict[str, str]) -> bool:
    t = v2rec("shares")["total_over_tune_v1"]
    return bool(_sh139()) and (f"{t['ratio']:.3f}", f"{t['sigma']:.3f}", t["where"]) == ("1.133", "0.055", "the 205 reported muon bins")


def _sh_norm(s: dict[str, str]) -> bool:
    """A share is a part of its own spectrum's total: in both spectra the parts add up to one, so a common factor cancels."""
    c = v2rec("shares")["checks"]
    return bool(_sh139()) and set(c) == {"J-Eav-q3", "J-Eav-W"} and all(abs(x["sum_over_total_minus_1"]) < 1e-12 for x in c.values())


def _sh_within(s: dict[str, str]) -> bool:
    return all(abs(x["z"]) < 2 and x["at_or_beyond_threshold"] is False for x in _sh139().values())


def _sh_b(s: dict[str, str]) -> bool:
    r = _sh139()
    return max(r, key=lambda k: abs(r[k]["z"])) == "b" and _sh_prints("b", "0.380", "0.360", "1.37")


# Q2 (note-exec, 2026-12-09): of the carried 4D numbers of Sec. 5.2, version 2 (2026-12-23) keeps one, the pion-FSI variations
# ("less than $1\%$", S5R-40), printed as a result of the 135 MeV version. It is typed by hand in the generator of
# \fvval{vp-PASSAGE-2p2h}, so make_values_note.py --check does not test it against a record. Source:
# 3d-unfolding/genie/genie_fsi_{FrInel,FrAbs}_pi_xsec3d_summary.txt, the [0.10,0.20) bin at +-1 sigma.
Q2_FSI = {"FrInel_pi": ("3d-unfolding/genie/genie_fsi_FrInel_pi_xsec3d_summary.txt",
                        "67108a68d4c49c8f3a9383a51e646e799e6e465550241bef38082a566b2ed88b"),
          "FrAbs_pi": ("3d-unfolding/genie/genie_fsi_FrAbs_pi_xsec3d_summary.txt",
                       "f968be6bfd9f65e10c03d9a92b6f0ed892191011dbe1df56ea2d8a27a8149164")}
Q2_OVERRIDE = None  # the self-test plants an altered q2_records() dict here


def q2_records() -> dict:
    """The two pion-FSI summaries, each pinned by sha256 (ValueError on a moved pin)."""
    if Q2_OVERRIDE is not None:
        return Q2_OVERRIDE
    raws = {k: (HERE.parents[1] / p).read_bytes() for k, (p, _) in Q2_FSI.items()}
    bad = sorted(k for k, (_, sha) in Q2_FSI.items() if hashlib.sha256(raws[k]).hexdigest() != sha)
    if bad:
        raise ValueError(f"Q2 pins moved: {bad}")
    return {"fsi": {k: v.decode() for k, v in raws.items()}}


def _q2_fsi(d: dict) -> bool:
    """Less than 1%: each tested pion-FSI dial at -1 and +1 sigma moves the [0.10, 0.20) bin by under 1% of its CV."""
    for dial, txt in d["fsi"].items():
        if f"# dial={dial}  grid(sigma)=[-1.0, 0.0, 1.0]  CV col=1" not in txt:
            return False
        m = re.findall(r"^0\.100 0\.200\s+(\S+) (\S+) (\S+)$", txt, re.M)
        if len(m) != 1:
            return False
        lo, cv, hi = (float(v) for v in m[0])
        if not max(abs(lo - cv), abs(hi - cv)) / cv < 0.01:
            return False
    return True


Q2_FSI_TEXT = ("In the \\SI{135}{MeV} version of this analysis, we varied two GENIE pion final-state-interaction parameters, for "
               "inelastic scattering and for absorption, one at a time by one standard deviation. Each moved the prediction there by "
               "less than $1\\%$")


def _s5r_defr(s: dict[str, str]) -> bool:
    lo, hi = (v2rec("defratio")["ratios"]["pz_lt_20"][k] for k in ("q3_0.4_0.6", "q3_0.6_1.2"))
    return (lo["v2/asc"]["ratio"] == 1 and f"{100 * (hi['v2/asc']['ratio'] - 1):.2f}" == "0.15"
            and all(abs(c["v2/asc"]["S_a"] / c["v2/asc"]["S_b"] - c["v2/asc"]["ratio"]) < 1e-12
                    and c[k]["S_b"] == c["v2/asc"]["S_b"] for c in (lo, hi) for k in ("v1/asc", "v1/asc_anti", "v1/asc_clamp")))


# (label, sentence in sec5_xsec.tex, fact(sources)); the families' own loaders are called inside the facts
# Q8 (note-exec, 2026-12-11; director-note's caption round on outside reviewer reads): two caption sentences.
# - fig:modedecomp, re-bound 2026-12-23 (version 2): the red points carry our total uncertainty and the predictions none. The
#   record is the figure program (nd-unfolding/v2_note_figures.py, mec_figure) and its figures.json; the installed figure is the
#   record's (103794cc). TEXT == FIGURE AS INSTALLED: a redraw changes the sha256 and this row fails until it is read again.
# - fig:muon-standardized-differences: not statistical pulls, for the reason Sec. 5.1 gives (the covariance between
#   the two results is not public), which the records' quadrant comparison binds to its design (R10-4).
Q8_FIG8 = "mode_decomp_mec_eavail_central.pdf"
Q8_FIG8_SHA = "103794cc87b0a15548903f3b8be7be0a245be2ea3087c685aca951d6f42d292c"
Q8_CAPTION = ("in units of $10^{-38}\\,\\mathrm{cm}^2$ per GeV per nucleon.",
              "Lower panel: our result and its uncertainty, divided by each prediction.")
Q8_CODE = ("show, k = slice(0, 6), 1e38", "top.errorbar(c[show], (f / w * k)[show], (s / w * k)[show],",
           "low.errorbar(c[show], (f / p)[show], (s / p)[show],")
Q8_PULL_WHY = "With both sets of uncertainties, the answer depends on the correlation between the two results, which is not known, and on which result's values we use to calculate the shape uncertainties."


def _q8_fig8(s: dict[str, str]) -> bool:
    """The installed figure is the record's, drawn with our uncertainty in both panels, in the caption's unit."""
    d = v2rec("figs")["two_p_two_h"]
    code = (HERE.parents[1] / "nd-unfolding/v2_note_figures.py").read_text()
    t = text("sec5_xsec.tex", s)
    return (_fig_installed(Q8_FIG8, Q8_FIG8_SHA, V2_PROJ + "note-figures") and d["unit"] == "cm^2/nucleon per bin"
            and len(d["sigma"]) == 7 and min(d["sigma"]) > 0 and all(code.count(x) == 1 for x in Q8_CODE)
            and all(t.count(x) == 1 for x in Q8_CAPTION))


def _q8_pulls(s: dict[str, str]) -> bool:
    """Sec. 5.1 (sec:results-compare) states the reason once, and the
    records' design says the cross covariance cannot be formed."""
    t = text("sec5_xsec.tex", s)
    return t.count(Q8_PULL_WHY) == 1 and _r10_nojoint(s)


# Q9 (note-exec, 2026-12-11; Joseph via director-note): Sec. 5.3's joint generator tests set their own thresholds.
# The records state that each statistic's null distribution comes from full-chain pseudo-experiments, that this
# calibration and not the metric sets each test's size, and that the metric's V is a shrunk covariance of pilot
# pseudo-experiments (not the released one); the code's Monte Carlo p value is (k + 1) / (B + 1).
Q9_INFER = "nd-unfolding/s5p_inference.py"
Q9_CODE_OVERRIDE = None  # the self-test plants an altered s5p_inference.py text here
Q9_RECORDS = ("The null distribution of each statistic is obtained from pseudo-experiments that run the full analysis "
              "chain at the null truth",
              "The null calibration below, not the metric, sets each test's size.",
              "Here $V$ is a Ledoit--Wolf-shrunk covariance~\\cite{LedoitWolf:2004} of \\jtVn{} pilot pseudo-experiments "
              "at the Tune~v1 null.",
              "The Monte Carlo $p$ value of a test is $(k+1)/(B+1)$")
Q9_CODE = '    return {"p": (k + 1) / (B + 1), "k": k, "B": B, "tail_interval": [lo, hi], "level": level}'


def _q9_calib(s: dict[str, str]) -> bool:
    """The thresholds come from simulated pseudo-experiments, not from the released covariance (records + code)."""
    code = Q9_CODE_OVERRIDE if Q9_CODE_OVERRIDE is not None else (HERE.parents[1] / Q9_INFER).read_text()
    r = text("records_r07_statistics.tex", s)
    return all(r.count(t) == 1 for t in Q9_RECORDS) and code.count(Q9_CODE) == 1


# Q10 (note-exec, 2026-12-11; Joseph's go via director-note): Figs. fived16-headline and sixteen-cell-generator-residuals
# are panels (a) and (b) of one figure, fived16_combined.pdf. The merged caption's claims that carry a number or a coverage
# statement are bound to the producer's values file (GENRESID_REL), which the producer writes only after asserting them
# against its pinned inputs and values_fived16.tex, and to the figure as installed: make_figures.sh's last pin for
# fived16_combined.pdf, the file in figures/ and the values file's pdf_sha256 are one sha256, and neither retired
# figure has an active install line. TEXT == FIGURE AS INSTALLED: a redraw changes the sha256 and these rows fail.
# 2026-12-23 (version 2): the figure and its values file are those of fig10-own-weights-20261228 (v2rec("cells16")),
# with NuWro run directly on hydrocarbon (Joseph, 2026-12-23).
# GENRESID_REL stays version 1's, for the rows on records_r13_sec5.tex.
Q10_FIG = "fived16_combined.pdf"
Q10_FIG_SHA = "625613598ac21a27144a561e6810dddab474a2efe48982a2dc2932f7832fbe0a"
Q10_MF_OVERRIDE = None  # the self-test plants an altered make_figures.sh text here
Q10_RETIRED = ("fived16_headline.pdf", "fived16_genresidual.pdf")
Q10_HC, Q10_C = (*HYDROCARBON, "nuwro"), ("gibuu",)  # version 2; HYDROCARBON stays version 1's three
Q10_GIBUU = CELLS16[0:4] + CELLS16[8:12]
# 2026-12-23, the shorter text: Sec. 3.1.1 says it once, for all three results (tier3-design's wording)
# since Ben's comments (31 December 2026) in this form; the older sentence is in records r20 and has its row there
Q10_NOSIG = "We therefore give no $\\chi^2$ from our covariances a calibrated significance, and a fit that relies on them should not be trusted."


def _q10_installed() -> bool:
    """The installed figure is the pinned one, the values file describes it, and the retired figures stay retired."""
    mf = Q10_MF_OVERRIDE if Q10_MF_OVERRIDE is not None else (HERE / "make_figures.sh").read_text()
    live = re.findall(r"^install_\w+ (?:fived16_headline|fived16_genresidual)\.pdf\s", mf, re.M)
    return (_fig_installed(Q10_FIG, Q10_FIG_SHA, "v2-20261130/fig10-own-weights-20261228") and not live
            and v2rec("cells16").get("pdf_sha256") == Q10_FIG_SHA)


# The four-way figure (version 2): two open triangles, drawn by draw.py above the bins it names. Which bins they are and
# why is tier3-design's; the row binds only that the installed figure is the one with the triangles.
FOURWAY = "muon_four_way_ratio.pdf"
FOURWAY_SHA = "6e778d076f93ba938fa7cefa8cb4b712ff9be4430c8a98e5f83d1eb6044451f2"
FOURWAY_REC = "v2-20261130/fig-four-way-package-20270101"  # drawn from the data package; its program comes with the release
FOURWAY_SRC = "v2-20261130/fig-four-way-own-weights-20261228"  # names the two bins; the triangles stand where they stood
FOURWAY_CODE = "MARKED = {46: ((0.15, 0.25), (20.0, 40.0)), 47: ((0.15, 0.25), (40.0, 60.0))}"


def _four_way(s: dict[str, str]) -> bool:
    return (_fig_installed(FOURWAY, FOURWAY_SHA, FOURWAY_REC)
            and (STATE / FOURWAY_SRC / "draw.py").read_text().count(FOURWAY_CODE) == 1)


S5R_BELOW = "In central value, all four hydrocarbon predictions (GENIE without MEC, GENIE with MEC, NuWro, and Tune~v1) lie below our result in every high-$p_T$ region"


def _s5r_below(s: dict[str, str]) -> bool:
    """The generated sentence is in values_note.tex once, and version 2's record supports it."""
    return text("values_note.tex", s).count(S5R_BELOW) == 1 and _v2_below(s)


def _muon_shares(what: str) -> bool:
    """Sec. 5.1: each muon bin's share of the total against the prior's, first-order propagation of the reported covariance (projection.json); Ref. [7]'s from its ratios (four-results.json)."""
    d, four = v2rec("projection")["views"], v2rec("four")
    t = d["TOT"]
    if what == "total":
        return (f"{100 * (t['ratio_to_prior'][0] - 1):.1f}", f"{100 * t['ratio_to_prior_sigma'][0]:.1f}") == ("13.3", "5.5")
    m = d["M205"]
    if [int(c) for c in m["cells"]] != [int(c) for c in four["cells"]]:
        return False
    got = {}
    for v, of in (("P-pT", lambda c: int(c) // 16), ("P-pz", lambda c: int(c) % 16)):
        x, s, c, p = (d[v][k] for k in ("f_B", "sigma", "correlation", "prior_tune_v1"))
        n, tot = len(x), sum(x)
        ref = [0.0] * n
        for cell, f, r in zip(m["cells"], m["f_B"], four["projection"]):
            ref[of(cell)] += f / r
        got[v] = []
        for i in range(n):
            a, q = x[i] / tot, p[i] / sum(p)
            j = [((k == i) - a) / tot for k in range(n)]
            var = sum(j[k] * j[l] * c[k][l] * s[k] * s[l] for k in range(n) for l in range(n))
            got[v].append((a / q, (a - q) / math.sqrt(var), ref[i] / sum(ref) / q))
    pt, pz = got["P-pT"], got["P-pz"]
    lowest, top = min(pt), [max(pt), max(pz)]
    beyond = [b for b in pt + pz if abs(b[1]) > 2]
    return (len(pt) == 14 and len(pz) == 16 and lowest is pt[0] and top[0] is pt[-1] and top[1] is pz[-1]
            and math.ceil(100 * (1 - lowest[0])) == 20 and math.ceil(100 * (max(b[0] for b in top) - 1)) == 31
            and all(abs(b[1]) > 2 for b in (lowest, *top)) and all((b[0] - 1) * (b[2] - 1) > 0 for b in beyond)
            and [i for i, b in enumerate(pt) if abs(b[1]) > 2] == [0, 1, 2, 12, 13] and [i for i, b in enumerate(pz) if abs(b[1]) > 2] == [12, 13, 14, 15])


def _hadron_shares(s: dict[str, str]) -> bool:
    """Sec. 5.2: the shares of the 20 single bins (recalculated from projection.json) and of the two regions (shares.json) against the prior's."""
    d, out, bins = v2rec("projection")["views"], {}, 0
    for v in ("P-Eav", "P-q3", "P-W"):
        x, sg, c, p = (d[v][k] for k in ("f_B", "sigma", "correlation", "prior_tune_v1"))
        n, tot = len(x), sum(x)
        bins += n
        for i in range(n):
            a, q = x[i] / tot, p[i] / sum(p)
            j = [((k == i) - a) / tot for k in range(n)]
            z = (a - q) / math.sqrt(sum(j[k] * j[l] * c[k][l] * sg[k] * sg[l] for k in range(n) for l in range(n)))
            if abs(z) > 2:
                out[v, i] = a / q - 1
    r = v2rec("shares")["regions"]
    return (bins == 20 and set(out) == {("P-Eav", 3), ("P-q3", 4), ("P-W", 2), ("P-W", 5)} and f"{100 * out['P-W', 5]:.0f}" == "13"
            and all(-0.12 < out[k] < -0.08 for k in out if k != ("P-W", 5)) and abs(r["a"]["z"]) < 2 and abs(r["b"]["z"]) < 2
            and f"{100 * (d['TOT']['ratio_to_prior'][0] - 1):.0f}" == "13" and _sh_within(s)
            and text("sec5_xsec.tex", s).count("This does not show that they are right: for one, the starting-shape term does not vary between the pseudo-experiments.") == 1
            and text("sec5_xsec.tex", s).count("In two bins of $(E_{\\mathrm{avail}},W)$, it is more than the reported uncertainty, and in 12 more it is more than half of it.") == 1)


def _slices_closer(s: dict[str, str]) -> bool:
    """"In all N bins": N is every bin of the two projections, 14 + 16."""
    d = v2rec("comparison")["with_minerva_1D"]
    bins = d["P-pT"]["bins"] + d["P-pz"]["bins"]
    near = sum(d[k]["closer_to_minerva_than_to_the_prior"] for k in ("P-pT", "P-pz"))
    return bins == near == d["closer_of_30"] == 30 and _note_macro(s, "vp-slices-closer") == "30"


def _q10_markers(s: dict[str, str]) -> bool:
    """(b)'s filled markers are the four hydrocarbon predictions and its open ones GiBUU, on carbon; GiBUU is drawn
    on R00-R03 and R08-R11 only, every other prediction on all sixteen cells."""
    d = v2rec("cells16")
    try:
        ser = {x["name"]: x for x in d["series"]}
        return (_q10_installed() and len(d["series"]) == 5 and set(ser) == set(Q10_HC + Q10_C)
                and all(ser[n]["hydrocarbon"] is True for n in Q10_HC)
                and all(ser[n]["hydrocarbon"] is False for n in Q10_C)
                and list(ser["gibuu"]["residual_pct"]) == Q10_GIBUU
                and all(list(ser[n]["residual_pct"]) == CELLS16 for n in ser if n != "gibuu"))
    except (KeyError, TypeError, AttributeError):
        return False


def _q10_band(s: dict[str, str]) -> bool:
    """(b)'s grey bands are the reported matrix's relative diagonal, sqrt(V_ii)/f_i; Sec. 3 says the covariance gives no
    calibrated significance for generator comparisons."""
    d = v2rec("cells16")
    try:
        rel, sig, f = d["relative_sigma_reported_pct"], d["sigma_1e-40"], d["f_1e-40"]
        return (_q10_installed() and d["covariance"] == "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"
                and list(rel) == CELLS16 and all(abs(rel[c] - 100 * sig[c] / f[c]) <= 1e-9 * rel[c] for c in CELLS16)
                and text("sec5_xsec.tex", s).count(Q10_NOSIG) == 1)
    except (KeyError, TypeError, AttributeError, ZeroDivisionError):
        return False


S5R_CLOSER = ("Our result is less accurate in 2 of the 198 bins tested", "by up to $3.3\\%$ of the cross section. It is more accurate in none.",
              "pseudo-experiments made with the \\SI{135}{MeV} version of this analysis, at two GENIE tunes")


def _s5r_closer(s: dict[str, str]) -> bool:
    """App. A.4 prints the full passage once, and the passage has the numbers of Sec. 5.1's sentence."""
    line = [x for x in s["values_note.tex"].splitlines() if x.startswith("\\@namedef{fv@vp-PASSAGE-closer-to-truth}{")]
    return (text("appD_reproducibility.tex", s).count("Section~\\ref{sec:results-xsec} also says that our result is less accurate than an earlier version of muon-only OmniFold in a few bins in simulation.") == 1 and len(line) == 1
            and all(line[0].count(x) == 1 for x in S5R_CLOSER))


def _in_passage(s: dict[str, str], name: str, *parts: str) -> bool:
    """A generated passage of values_note.tex, whole (_note_macro ends at the first closing brace), has each of the parts once."""
    line = [x for x in s["values_note.tex"].splitlines() if x.startswith("\\@namedef{fv@" + name + "}{")]
    return len(line) == 1 and all(line[0].count(p) == 1 for p in parts)


def _pairs_recounted(d: dict, rec: dict, skip: str = "") -> bool:
    """The counts beyond once and twice the uncertainty, recounted from the ratios to Ref. [7] of the four muon results; pairs with ``skip`` are left out."""
    x = {"ours": d["projection"], "of": d["separate_2d"], "ibu": d["ibu_2d"], "ref": [1.0] * 205}
    for pair, v in rec.items():
        p, q = pair.split("-")
        if skip in (p, q):
            continue
        for key, unit in (("beyond_ours", d["projection_sigma"]), ("beyond_ref", d["minerva_sigma"])):
            if [sum(abs(i - j) > k * u for i, j, u in zip(x[p], x[q], unit, strict=True)) for k in (1, 2)] != v[key]:
                return False
    return True


def _muon_pairs(s: dict[str, str]) -> bool:
    """Records r20: the limit of 10 bins and the 11 found, with the earlier muon-only OmniFold result."""
    rec, a = v2rec("pairs")["with the scaling"], v2rec("agree")
    return (_pairs_recounted(v2rec("four"), rec) and len(rec) == 6 and rec["ours-of"]["beyond_ours"][0] == a["n_over_1_sigma"] == 11
            and a["holds"]["b"] is False and a["agree"] is False)


def _muon_pairs_new(s: dict[str, str]) -> bool:
    """Table tab:muon-pairs: every value as the macros print it, each macro once in the table; the three pairs without muon-only OmniFold recounted
    (its bins are in the data package, not in this record); and the order the text gives: by the median difference and by the number of bins, with our
    uncertainties and with Ref. [7]'s, our result is closest to muon-only OmniFold and furthest from IBU. Not by the integral."""
    rec, t = v2rec("new2d-pairs")["with the scaling"], text("sec5_xsec.tex", s)
    for pair, v in rec.items():
        want = (f"{v['median_pct']:.1f}", f"{abs(v['integral_pct']):.1f}", *map(str, v["beyond_ours"]))
        names = [f"pair-{pair}-{k}" for k in ("med", "int", "n1", "n2")]
        if tuple(_note_macro(s, k) for k in names) != want or any(t.count("\\fvval{" + k + "}") != 1 for k in names):
            return False
    order = [[rec["ours-" + k][key] if key == "median_pct" else rec["ours-" + k][key][0] for k in ("of", "ref", "ibu")] for key in ("median_pct", "beyond_ours", "beyond_ref")]
    return len(rec) == 6 and _pairs_recounted(v2rec("four"), rec, "of") and all(o == sorted(set(o)) for o in order)


def _muon205() -> dict:
    """The comparison of our result with muon-only OmniFold in the 205 bins, if it is the real run of the bound rule (RULE-draft-4.md)."""
    d = v2rec("muon205")
    if not (d["status"] == d["prepared"]["status"] == "REAL" and d["use"] == d["prepared"]["use"] == "main"
            and d["rule_sha256"] == d["prepared"]["rule_sha256"] == "72ed213fcea54bd6c7d935152752b1a9e952adcefc4232275a52d07b6b8073c6"):
        raise ValueError("muon205: not the real run of the bound rule")
    return d


def _muon205_found(t: dict) -> bool:
    """Found in the 205 bins together and not in the total, each at 2.5%."""
    return t["joint"]["p"] < 0.025 <= t["total"]["p"] and t["joint"]["found"] is True and t["total"]["found"] is False


def _norm_rows(key: str, arms: tuple) -> list:
    d = v2rec("prior-norm")
    if not (d["controls"]["central_bitwise"] is True and [d["arms"][k]["scale"] for k in ("Norm_1", "Norm_2", "Norm_3")] == [0.8, 1.25, 1.0]
            and d["names"] == [f"R{i:02d}" for i in range(16)] + ["sum"]):
        raise ValueError("prior-norm: other arms or regions")
    return [[abs(x) for x in d["arms"][k][key]] for k in arms]


S5R_CLAIMS = (
    ("S5R-85 Sec. 5.1: our result and muon-only OmniFold disagree in the 205 bins together (muon205-comparison-20270101/readout.json)",
     "Our result and muon-only OmniFold disagree in the 205 bins together. For this test, we used the covariance of their difference, so what the two results share cancels. It leaves out the uncertainty scaling, which was measured only for our result. The $p$-value is far below our limit of $2.5\\%$.",
     lambda s: _muon205_found(_muon205()["tests"]) and _muon205()["tests"]["joint"]["p"] < 1e-6),
    ("S5R-86 Sec. 5.1: the total shows no difference, no single bin stands out, and the typical difference (the same record)",
     "The total cross sections show no such difference, and no single bin stands out. The typical difference in a bin (root mean square) is 0.45 of our uncertainty without the scaling, less than the 0.70 that this covariance predicts for two results that agree.",
     lambda s: (_muon205_found(_muon205()["tests"]) and _muon205()["single_bins_beyond_3.67_sigma"] == []
                and f'{_muon205()["size"]["bins"]:.2f}' == "0.45" and f'{_muon205()["prepared"]["size_expected_by_chance"]["without"]["bins"]:.2f}' == "0.70")),
    ("S5R-87 Sec. 5.1: the limit for a small difference, 0.32, lies below what chance gives (the same record; its README names the limit)",
     "We had called a difference small up to 0.32 of our uncertainty, but even results that agree would typically differ by more than that here.",
     lambda s: (_muon205()["outcome"]["small"]["joint"] is False and _muon205()["size"]["bins"] > 0.32
                and _muon205()["prepared"]["size_expected_by_chance"]["without"]["bins"] > 0.32 and _muon205()["prepared"]["small_can_hardly_be_reached"] == ["bins"])),
    ("S5R-88 App. A.5: the starting-shape term above 10 GeV/c, and the same outcome with the run periods (the same record)",
     "Its starting-shape term is too small in the 56 bins above $p_\\parallel=10~\\mathrm{GeV}/c$, where our GiBUU sample changes nothing. We do not know in which direction this moves the test. With the run periods included, the outcome is the same.",
     lambda s: (_muon205()["prepared"]["starting_shape_too_small"]["bins"] == 56 and _muon205_found(_muon205()["with_the_run_period_term"]["tests"])
                and _muon205()["with_the_run_period_term"]["outcome"] == _muon205()["outcome"])),
    ("S5R-89 Sec. 3.3: the starting total times 0.8 or 1.25 moves no region by more than 0.06 of its uncertainty (prior-norm-20261223/record-20270101)",
     "If we instead change the total, multiplying the simulated signal by 0.8 or 1.25, none of our sixteen regions changes by more than 0.06 of its uncertainty",
     lambda s: max(max(x[:16]) for x in _norm_rows("change_over_sigma", ("Norm_1", "Norm_2"))) <= 0.06),
    ("S5R-90 App. A.3: the sizes of these changes, and the run with random weights (the same record)",
     "changes the cross section by at most $0.48\\%$ in any of the sixteen regions and by at most $0.023\\%$ in their sum. As one example of the noise of the fits, we also changed the weight of each simulated signal event at random by at most one part in $10^4$. This moved no region by more than $4\\times10^{-6}$ of its uncertainty.",
     lambda s: (0.47 < max(max(x[:16]) for x in _norm_rows("change_percent", ("Norm_1", "Norm_2"))) <= 0.48
                and 0.022 < max(x[16] for x in _norm_rows("change_percent", ("Norm_1", "Norm_2"))) <= 0.023
                and max(_norm_rows("change_over_sigma", ("Norm_3",))[0][:16]) <= 4e-6)),
    # Retired 2026-12-23 (version 2), because the sentence is gone or is now generated (make_values_note.py --check):
    # S5R-1, 2, 8, 12-17, 27, 30, 32-39, P1-P9 and P11.
    ("S5R-3 Sec. 5.1: our flux 1.2% below Ref. [7]'s, within its 3.9% (N2's record)", 
     "Our flux integral is $1.2\\%$ below the value quoted in Ref.~\\cite{MINERvA:2021owq}, within that value's $3.9\\%$ uncertainty.", _s5r_flux),
    ("S5R-70 Sec. 5.1: with Ref. [7]'s flux integral, ours would be 0.3% lower (values_note.tex, vp-int-ratio-fluxcorr)", 
     "With the flux integral of Ref.~\\cite{MINERvA:2021owq} instead of ours, our cross section would be $\\fpeval{100*(1-\\fvval{vp-int-ratio-fluxcorr})}\\%$ below theirs.", _s5r_flux_swapped),
    ("S5R-71 Sec. 5.1: the integrals differ by much less than either uncertainty (values_note.tex)", 
     "The integrated cross sections differ by $\\fvval{vp-int-dpct}\\%$ ($\\fvval{vp-int}$ against $\\num{\\sigTwoDpaper}\\,\\mathrm{cm}^2$ per nucleon), much less than either uncertainty ($\\fvval{vp-int-unc}\\%$ for ours and $\\uqPaperIntegral\\%$ for Ref.~\\cite{MINERvA:2021owq}).", _s5r_integrals),
    ("S5R-72 Sec. 5.1: the four edge bins, and only they, differ by more than the limit for the rest (comparison.json)", 
     "Our $p_T$ and $p_\\parallel$ spectra are both within $\\fvval{vp-proj-peak-max}\\%$ of Ref.~\\cite{MINERvA:2021owq} in every bin except four at the edges: the lowest and highest $p_T$ bins and the two highest $p_\\parallel$ bins (Fig.~\\ref{fig:muon-projections}). Those four differ by up to $\\fvval{vp-proj-edge-max}\\%$, the most at $\\fvval{vp-proj-edge-bin}$.", _s5r_edges),
    ("S5R-73 Sec. 5.1: our statistical uncertainty over Ref. [7]'s, median of the 205 bins and their sum (stat-ratio-20261227)", 
     "Bin by bin, the statistical uncertainty of our result is much smaller than that of Ref.~\\cite{MINERvA:2021owq}, with a median ratio of $0.354$. The difference is less extreme for the integrated cross section, where the ratio is $0.911$.", _s5r_stat205),
    ("S5R-4 records r20 (until 31 December 2026 in Sec. 5.1): no tested construction reproduces 6.32e-8, so the 1.2% stays unexplained (R9-6, R9-7's record)",
     # Ben's review round 2026-12-18 (Codex bcdd194, Joseph-approved 12-15): was "None of the flux constructions we
     # tested (Sec.~\\ref{sec:minerva-data}) reproduces the quoted value, so the $1.2\\%$ itself remains unexplained."
     "The origin of this $1.2\\%$ difference remains unclear.", lambda s: _r9_none_rounds(s) and _r9_gap(s)),
    ("S5R-5 records r20 (until 31 December 2026 in Sec. 5.1): the distances per bin of ten-iteration IBU and of muon-only OmniFold (OOFVC score.json, K = 10, as the macros print)",
     "It is $\\fvval{c2c1-dibu}$ for muon-only IBU, $\\fvval{c2c1-der}$ for muon-only OmniFold, and $5.67$ for our result.", lambda s: oofvc_before(oofvc(), s)),
    ("S5R-74 Sec. 5.1: the two distances with the out-of-phase-space events counted as signal (OOFVC score.json, D_IBU_R and D_ER_R)",
     "Counting events outside the phase space as signal, as Ref.~\\cite{MINERvA:2021owq} appears to, lowers the first to 0.20. It raises that of an earlier version of muon-only OmniFold from $\\fvval{c2c1-der}$ to 2.21.", lambda s: (_s5r_oofvc_moves(oofvc(), s) and _s5r_fig5(s)
      and [f"{oofvc()['score']['operands'][k]:.2f}" for k in ("D_IBU_R", "D_ER_R")] == ["0.20", "2.21"])),
    ("S5R-6 App. A.4: our efficiency agrees with Fig. 5 of Ref. [7] in 204 of 205 bins when both counting rules are applied, and not "
     "with either alone (fig5.json, recounted; the reviewer's wording)",
     "our efficiency agrees with its Fig.~5 in all but one bin if we count every selected charged-current $\\nu_\\mu$ event wherever its muon is reconstructed, including those outside the phase space.", _s5r_fig5),
    ("S5R-61 records r20 (until 31 December 2026 in App. A.4): our production convention subtracts those events (OOFVC decl. 1.1)",
     "Our results instead subtract events outside the phase space as background.", lambda s: OOFVC_CLAIMS[2][3](oofvc(), s)),
    ("S5R-7 records r20 (until 31 December 2026 in App. A.4): counting them as signal moves IBU closer (D_IBU_R < D_IBU_0, LOWER) and the separate 2D unfolding further (D_ER_R > D_ER_0, LITTLE CHANGE), so it does not explain their difference (OOFVC score.json)",
     "Counting the out-of-phase-space events as signal brings muon-only IBU closer still but moves muon-only OmniFold further away, so that choice does not explain the difference between them.", lambda s: _s5r_oofvc_moves(oofvc(), s)),
    ("S5R-10 Sec. 5.2: the two cells of the low-recoil comparison, their differences and uncertainties (comparison.json; v2_union_cells.py LR; ASC-2's record)",
     "our result is higher than theirs for $E_{\\mathrm{avail}}<0.4~\\mathrm{GeV}$ and $p_\\parallel<\\SI{20}{GeV/c}$, by $10.6\\%$ for $0.4\\leq q_3<0.6~\\mathrm{GeV}/c$ and by $5.9\\%$ for $0.6\\leq q_3<1.2~\\mathrm{GeV}/c$. Relative to their result, our uncertainties are $5.8\\%$ and $8.6\\%$, and theirs are $5.7\\%$ in both.", _s5r_low_recoil),
    # Retired 2026-12-22 (the 139.57 MeV text; tier3-design's V2-GROUPD-1222 rulings):
    # S5R-18, the quadrant differences against a combined uncertainty for any correlation below 0.98. The sentence is cut;
    # R10-2 and R10-3 still bind the records' copy of the same comparison.
    # Retired 2026-12-23: S5R-19 to S5R-25, the 135 MeV version's shares. The note prints them at 139.57 MeV now (S5R-51 to S5R-58);
    # the R11 rows still bind the records' copy of the older ones.
    ("S5R-51 records r19 (until 29 December 2026 in Sec. 5.3): the five-dimensional total over the 205 bins is 1.133 +- 0.055 times the prior's (shares.json)",
     "The total of the five-dimensional result, over the 205 reported muon bins, is $1.133\\pm0.055$ times that of the "
     "prior, MINERvA Tune~v1.", _sh_total),
    ("S5R-52 records r19 (until 29 December 2026 in Sec. 5.3): a share removes the common normalization and the common flux part (shares.json: the parts add up to the total)",
     "To compare shapes without the overall normalization, we divide each region's integral by the total of its own spectrum. This also "
     "removes the common part of the flux uncertainty.", _sh_norm),
    ("S5R-53 records r19 (until 29 December 2026 in Sec. 5.3): the record's four regions, all within two standard uncertainties of the prior's (shares.json)",
     "We compare the shares of the low-recoil region, its two parts, and one high-$W$ region; all are within two standard "
     "uncertainties of the prior's.", _sh_within),
    ("S5R-54 records r19 (until 29 December 2026 in Sec. 5.3): region b's definition and numbers, and it has the largest difference (shares.json)",
     "The largest difference is in the region with $E_{\\mathrm{avail}}\\geq1.5~\\mathrm{GeV}$ and $W\\geq1.8~\\mathrm{GeV}$, at 0.380 "
     "against 0.360 ($z=1.37$).", _sh_b),
    ("S5R-55 records r19 (until 29 December 2026 in Sec. 5.3): region a's definition and numbers (shares.json)",
     "The low-recoil region, $E_{\\mathrm{avail}}<0.4~\\mathrm{GeV}$ and $0.4\\leq q_3<1.2~\\mathrm{GeV}/c$, is at 0.182 against 0.184 "
     "($z=-0.19$).", lambda s: _sh_prints("a", "0.182", "0.184", "-0.19")),
    ("S5R-56 records r19 (until 29 December 2026 in Sec. 5.3): its two parts, below and above q3 = 0.6, z = -1.31 as printed with the earlier covariance, -1.30 now (shares.json)",
     "Its two parts, below and above $q_3=0.6~\\mathrm{GeV}/c$, are at 0.069 against 0.071 ($z=-1.31$) and at 0.114 against 0.113 ($z=0.10$).", lambda s: _sh_prints("a1", "0.069", "0.071", "-1.30") and _sh_prints("a2", "0.114", "0.113", "0.10")),
    ("S5R-57 records r19 (until 29 December 2026 in Sec. 5.3): the low-recoil region and its parts have no bounds in W (shares.json)",
     "The low-recoil region and its parts span all $W$, so they do not test its $W$ intervals separately.",
     lambda s: bool(_sh139()) and not any("W" in v2rec("shares")["notes"]["definitions"][k] for k in ("a", "a1", "a2"))),
    # 2026-12-23, the shorter text: without "so these z values are not calibrated significances", which Sec. 3.1.1 now says of every
    # comparison with the prior (tier3-design's sentence A). If Sec. 3.1.1 loses that sentence, the longer one has to come back.
    ("S5R-58 records r19 (until 29 December 2026 in Sec. 5.3): the reported covariance, and no coverage test (shares.json's notes; tier3-design's sentence A, only with Sec. 5.3's general one)",
     "The uncertainty on each share comes from the reported covariance and has no coverage test of its own.",
     lambda s: bool(_sh139()) and text("sec5_xsec.tex", s).count(Q10_NOSIG) == 1),
    ("S5R-59 records r19 (until 29 December 2026 in Sec. 5.3): NuWro's chi2 on hydrocarbon and on carbon, both printed (nuwro_ch_values.json; NUWRO-CH-1223)",
     "For the sixteen regions, NuWro's $\\chi^2$ with the reported covariance and its own statistical uncertainty is $95.5$ on hydrocarbon and $89.5$ for a separate sample on carbon. Neither is a calibrated significance, and neither takes into account that our result misses the measured counts in these regions.", lambda s: _v2_nuwro_chi2(s) and _hf_cells()),
    ("S5R-60 Sec. 3.3 (until 29 December 2026 in Sec. 5.3): the generator term of the covariance was made on carbon (nuwro_ch_values.json, limit)",
     "Each reweights ours by one ratio, of GENIE with MEC, NuWro (carbon), or GiBUU (carbon) to GENIE without MEC,", _v2_carbon_term),
    ("S5R-62 Sec. 5.3: our flux and MINERvA's current table are below the 2019 flux above 15 GeV, by up to 18% (17.4%, rounded up) at 40-50 GeV (flux-tail result)",
     "Our flux agrees with MINERvA's current flux table~\\cite{MINERvA:fluxTableME}, but above 15~GeV both are lower than MINERvA's 2019 flux~\\cite{Valencia:2019nue}, by up to $18\\%$.", _v2_flux_tail),
    ("S5R-63 Sec. 5.3: what the 2019 flux would change in the sixteen regions, less than half of our uncertainty in each (flux-tail result, that "
     "flux in both the predictions and our result)",
     "With the 2019 flux in both the predictions and our result (without repeating our unfolding), the four hydrocarbon predictions would rise relative to our result by less than half of our uncertainty in every region. We made this check after seeing the comparison.", _v2_flux_effect),
    ("S5R-64 records r19 (until 29 December 2026 in Sec. 5.3): the same with its numbers, and the order by chi2 (flux-tail result)",
     "With the 2019 flux in both the predictions and our result, whose unfolding we did not repeat, the four hydrocarbon predictions would rise relative to our result by about $3\\%$ in the region with the largest cross section, just under half of our uncertainty there, and by at most $0.12$ of the uncertainty in any other region. Their order by $\\chi^2$ would not change.", _v2_flux_effect),
    ("S5R-26 Sec. 5.3: all four hydrocarbon predictions below our result in every high-pT region (fived16_combined_values.json; the sentence "
     "is generated)", "\\fvval{vp-PASSAGE-r16-below}", _s5r_below),
    ("S5R-47 App. A.4: the comparison over an assumed correlation, two families, every rho from 0 to 1, the 95% limit "
     "(rho-scan placement.tsv, run.txt)",
     "we used both covariances, for assumed correlations from 0 to 1 in two models.", _rho_setup),
    ("S5R-29 App. A.4: each covariance converted at its own result, the shapes are above the limit for every rho (rho-scan, "
     "declared: D [0, 1])",
     "With each covariance converted to shapes at its own result, as we had planned, the shapes differ by more than the $95\\%$ limit at every correlation.", _rho_declared),
    # 2026-12-23, the shorter text: the paragraph on both covariances is tier3-design's; App. A.4 keeps the details (S5R-47, 29, P12, P13)
    ("S5R-68 Sec. 5.1: the answer depends on the assumed correlation (an edge between 0 and 1) and on the conversion (none with the declared one) (rho-scan placement.tsv)",
     "With both sets of uncertainties, the answer depends on the correlation between the two results, which is not known, and on which result's values we use to calculate the shape uncertainties.", lambda s: (
         _rho_declared(s) and all(_rho_edge_one("declared", f) == 0 for f in RHO_FAMILIES) and all(0 < _rho_edge(c) < 1 for c in ("both at X_pub", "both at E_R")))),
    ("S5R-75 Sec. 5.1: with Ref. [7]'s uncertainties alone, the shape chi2 is beyond its 95% limit (238.3 for 204 degrees of freedom; values_note.tex)",
     "The shapes differ at the $95\\%$ level with the uncertainties of Ref.~\\cite{MINERvA:2021owq} alone ($\\chi^2$ of $\\fvval{vp-shape-chi2-pub}$ for $\\fvval{vp-shape-ndf}$ degrees of freedom).", lambda s: _note_macro(s, "vp-shape-ndf") == "204" and float(_note_macro(s, "vp-shape-chi2-pub")) > 238.3),
    ("S5R-66 Sec. 5.1: our result against muon-only OmniFold in pseudo-experiments, as App. A.4's full passage says it (vp-PASSAGE-closer-to-truth)",
     "In pseudo-experiments made with the \\SI{135}{MeV} version at two GENIE tunes, our result is less accurate than an earlier version of muon-only OmniFold in 2 of the 198 bins tested, by up to $3.3\\%$ of the cross section, and more accurate in none.", _s5r_closer),
    ("S5R-31 Sec. 5.2: the two analyses define true E_avail differently (ASC-3's record), which gives the same prior population in the first cell and 0.15% more in the second (defratio.json v2/asc)",
     "In our simulation, their slightly different definition of available energy changes these bins by at most $0.15\\%$.", lambda s: _asc_defs(cite_records(), s) and _s5r_defr(s)),
    ("S5R-41 Fig. modedecomp caption: our points carry the total uncertainty, the predictions none; unit and lower panel (figures.json; "
     "v2_note_figures.py; installed figure 103794cc)",
     "Red points: our result, with its total uncertainty. The predictions are shown without one.", _q8_fig8),
    ("S5R-42 Fig. muon-standardized-differences caption: not statistical pulls, for the reason Sec. 5.1 gives (the correlation "
     "between the two results is not known: Sec. 5.1's sentence; R10-4's quad4 design)",
     "These are not statistical pulls (Sec.~\\ref{sec:results-compare}).}", _q8_pulls),
    ("S5R-48 Sec. 5.1: closer to Ref. [7] than to the prior in all the bins of the two projections (comparison.json closer_of_30 = 30)",
     "Our result is also closer to Ref.~\\cite{MINERvA:2021owq} than to the prior in all $\\fvval{vp-slices-closer}$ bins of the $p_T$ and $p_\\parallel$ spectra.", _slices_closer),
    ("S5R-76 Sec. 5.2: the gap to GENIE without MEC, what MEC closes, and what is left (values_note.tex, the generated vp-PASSAGE-2p2h)",
     "Integrated below $E_{\\mathrm{avail}}=0.4~\\mathrm{GeV}$, our result exceeds GENIE without MEC by $17.5\\pm7.5\\%$ (Fig.~\\ref{fig:modedecomp}). Adding MEC closes about $58\\%$ of this gap in central value. With MEC added, our result is still above GENIE, but only by about our uncertainty.", lambda s: _in_passage(s, "vp-PASSAGE-2p2h", "The gap is $17.5\\pm7.5\\%$ of the GENIE 2.12.10 prediction.",
      "closes about $58\\%$ of the low-recoil gap.", "What remains of the gap is about the size of our uncertainty.")),
    ("S5R-77 Sec. 5.2: the ratio to the prior in available energy (values_note.tex, from projection.json)",
     "by $18\\pm8\\%$ in the lowest bin and by $18\\%$ to $22\\%$ above $1.5~\\mathrm{GeV}$, compared with $3\\%$ to $9\\%$ between 0.2 and $0.8~\\mathrm{GeV}$", lambda s: [_note_macro(s, "vp-eav-r-" + k) for k in ("first", "first-unc", "high-lo", "high-hi", "mid-lo", "mid-hi")] == ["1.18", "0.08", "1.18", "1.22", "1.03", "1.09"]),
    ("S5R-78 Sec. 5.2: the excess below 0.4 GeV, less than twice its uncertainty (values_note.tex, the generated vp-PASSAGE-w-low-recoil)",
     "Below $0.4~\\mathrm{GeV}$, the excess is $13\\pm7\\%$", lambda s: _in_passage(s, "vp-PASSAGE-w-low-recoil", "our result is $12.7\\pm7.2\\%$ above the prior. This is less than twice its uncertainty")),
    ("S5R-80 Sec. 5.1: the total above the prior's, with its uncertainty (projection.json TOT)",
     "we find a larger integrated cross section than MINERvA Tune~v1, the prior, by $13.3\\pm5.5\\%$ compared with their", lambda s: _muon_shares("total")),
    ("S5R-81 Sec. 5.1: the muon shapes against the prior, and Ref. [7]'s directions (projection.json, four-results.json, recalculated)",
     "As a share of the total, our result has up to $20\\%$ less than the prior at low $p_T$, and up to $31\\%$ more at high $p_T$ and high $p_\\parallel$. The largest differences are more than twice our uncertainty. Ref.~\\cite{MINERvA:2021owq} differs from the prior in the same directions.", lambda s: _muon_shares("shares")),
    ("S5R-82 Sec. 5.2: the shares against the prior, regions and single bins; the paragraph on coverage and the two bins beyond our uncertainty stay (projection.json, shares.json; director, 2026-12-29)",
     "Our total cross section is $13\\%$ above the prior's (Sec.~\\ref{sec:results-xsec}). To see whether the shape differs as well, we divide each part of a spectrum by that spectrum's total. At low recoil ($E_{\\mathrm{avail}}<0.4~\\mathrm{GeV}$, $0.4\\leq q_3<1.2~\\mathrm{GeV}/c$) and at high $E_{\\mathrm{avail}}$ and $W$ ($E_{\\mathrm{avail}}\\geq1.5~\\mathrm{GeV}$, $W\\geq1.8~\\mathrm{GeV}$), our share is within two standard uncertainties of the prior's. In four of the 20 single bins of $E_{\\mathrm{avail}}$, $q_3$, and $W$, it is not: it is about $10\\%$ lower at $0.4\\leq E_{\\mathrm{avail}}<0.8~\\mathrm{GeV}$, $0.8\\leq q_3<1.2~\\mathrm{GeV}/c$, and $1.4\\leq W<1.8~\\mathrm{GeV}$, and about $13\\%$ higher at $W>3~\\mathrm{GeV}$.", _hadron_shares),
    ("S5R-79 records r20 (until 31 December 2026 in Sec. 5.1): the limit of 10 bins set before the result, and 11 found (agreement.json, pairs.json.txt)",
     "Before calculating our result, we had decided to call it and muon-only OmniFold in agreement only if at most 10 of the 205 bins differed by more than our uncertainty. We find 11, so the two do not agree.", _muon_pairs),
    ("S5R-83 Sec. 5.1: the order of the pairs, and the table's 24 values (muon-only-20261231/pairs-new.json.txt, four-results.json)",
     "Bin by bin, our result is closest to muon-only OmniFold and furthest from muon-only IBU, which differs from it in both method and observables.", _muon_pairs_new),
    ("S5R-84 Table tab:muon-pairs, caption: the counts of our result and muon-only OmniFold without the scaling (muon-only-20261231/pairs-new.json.txt)",
     "Without the uncertainty scaling, our result and muon-only OmniFold differ by more than our uncertainty in 12 bins, and by more than twice in none.",
     lambda s: v2rec("new2d-pairs")["without the scaling"]["ours-of"]["beyond_ours"] == [12, 0]),
    ("S5R-49 App. A.4, Fig. muon-four-way caption: the open triangles (draw.py; installed figure 6e778d07)",
     "Open triangles mark where our result is less accurate than an earlier version of muon-only OmniFold in \\SI{135}{MeV} pseudo-experiments.", _four_way),
    ("S5R-43 Sec. 5.3: each joint test compares the data with pseudo-experiments made with the prediction as the truth "
     "(records_r07 calibration and metric; s5p_inference.py p = (k+1)/(B+1))",
     "For each prediction, we simulated pseudo-experiments in which its cross sections are the true ones, with the event mixture and detector response taken from the prior. We rejected the prediction only if our data lie farther from it than almost all of these pseudo-experiments do, by a $\\chi^2$-like distance.", _q9_calib),
    ("S5R-45 Fig. sixteen-cell-generator-residuals (b) caption: filled markers are the four hydrocarbon predictions, "
     "open GiBUU, on carbon; GiBUU covers only R00-R03 and R08-R11 (fived16_combined_values.json; installed figure)",
     "Filled markers, on hydrocarbon: GENIE 2.12.10 without and with the Valencia MEC contribution, MINERvA Tune v1, and NuWro 21.09. Open markers, on carbon: GiBUU 2019 (only the eight regions at low $p_\\parallel$).", _q10_markers),
    ("S5R-46 Fig. sixteen-cell-generator-residuals (b) caption: the gray bands are +-sqrt(V_ii)/f_i and give no "
     "calibrated significance (fived16_combined_values.json; Sec. 3's S1c sentence; installed figure)",
     "Gray bands: $\\pm\\sqrt{(\\CrepFiveD)_{ii}}/f_i$, not a calibrated significance.", _q10_band),
)

# (label, pattern in sec5_xsec.tex or records_noteapp_statmethods.tex, values from the record); each printed value must
# round from its record value at the printed precision ("below": a strict bound no looser than one printed unit)
S5R_PRINTED = (
    ("S5R-P12 records r20 (until 31 December 2026 in App. A.5): the rho from which the shapes are above the limit, both covariances converted at Ref. [7]'s values and at "
     "ours, in both models and in model B alone (rho-scan placement.tsv, cutoff 1e-15)", "records_r20_sec1to6_202701.tex",
     r"we also converted both covariances at the values of Ref\.~\\cite\{MINERvA:2021owq\}, and both at ours\. The shapes then differ "
     r"by more than the limit up to \$\\rho=1\$, in both models from \$([0-9.]+)\$ and from \$([0-9.]+)\$, and in one of them already from "
     r"\$([0-9.]+)\$ and from \$([0-9.]+)\$\.",
     lambda: (_rho_edge("both at X_pub"), _rho_edge("both at E_R"), _rho_edge_one("both at X_pub", "B"), _rho_edge_one("both at E_R", "B")), "round"),
    ("S5R-P13 records r20 (until 31 December 2026 in App. A.5): the rho from which all three conversions put the shapes above the limit in either model, and the lowest from which "
     "the model matters (rho-scan placement.tsv, cutoff 1e-15)",
     "records_r20_sec1to6_202701.tex",
     r"So with any of the three conversions and either model, they do for \$\\rho\$ from \$([0-9.]+)\$ to 1\. For smaller \$\\rho\$, the answer "
     r"depends on the conversion, and from \$([0-9.]+)\$ on also on the model\.",
     lambda: (_rho_all(), min(_rho_edge_one(c, f) for c in ("both at X_pub", "both at E_R") for f in RHO_FAMILIES)), "round"),
    ("S5R-P14 App. A.5: the correlation from which all three conversions put the shapes above the limit in either model (rho-scan placement.tsv, cutoff 1e-15)",
     "appD_reproducibility.tex", r"With all three, they differ for correlations from \$([0-9.]+)\$ to 1, and below that the answer depends on the conversion and the model\.",
     lambda: (_rho_all(),), "round"),
    ("S5R-P10 records statmethods: Q_R alone at the 1e-10 cutoff, 198 of 205 modes, 19.11 per bin (PR #1874)",
     "records_noteapp_statmethods.tex",
     r"and ([0-9.]+) when only the ([0-9]+) modes above \$10\^\{-10\}\\lambda_\{\\max\}\$ are kept",
     lambda: tuple(float(x) for x in _s5r_one(r"rank kept: ([0-9]+) of 205\s*\n\s*full\s+Delta\^T Q_R\^\+ Delta = [0-9.]+ ;\s+/ 205 = ([0-9.]+)",
                                              _s5r_receipt("qr"))[::-1]), "round"),
)


# 2026-12-23 (Joseph: "yes all of the cuts look good"): these sentences moved from Sec. 5.1 to App. A.4, Details of the muon comparison
S5R_APPD = ("S5R-6", "S5R-61", "S5R-7", "S5R-47", "S5R-29", "S5R-49", "S5R-88", "S5R-90")
S5R_ELSEWHERE = {"S5R-89": "sec3_strategy.tex", "S5R-51": "records_r19_sec2to6_20261231.tex", "S5R-52": "records_r19_sec2to6_20261231.tex", "S5R-53": "records_r19_sec2to6_20261231.tex", "S5R-54": "records_r19_sec2to6_20261231.tex", "S5R-55": "records_r19_sec2to6_20261231.tex", "S5R-56": "records_r19_sec2to6_20261231.tex", "S5R-57": "records_r19_sec2to6_20261231.tex", "S5R-58": "records_r19_sec2to6_20261231.tex", "S5R-59": "records_r19_sec2to6_20261231.tex", "S5R-64": "records_r19_sec2to6_20261231.tex", "S5R-60": "sec3_strategy.tex", "S5R-4": "records_r20_sec1to6_202701.tex", "S5R-5": "records_r20_sec1to6_202701.tex", "S5R-74": "sec5_xsec.tex", "S5R-6": "appD_reproducibility.tex", "S5R-61": "records_r20_sec1to6_202701.tex", "S5R-7": "records_r20_sec1to6_202701.tex", "S5R-47": "appD_reproducibility.tex", "S5R-29": "appD_reproducibility.tex", "S5R-66": "sec5_xsec.tex", "S5R-80": "sec5_xsec.tex", "S5R-82": "sec5_xsec.tex", "S5R-79": "records_r20_sec1to6_202701.tex", "S5R-49": "appD_reproducibility.tex"}


def sec5r_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    out, t5, tD = [], text("sec5_xsec.tex", sources), text("appD_reproducibility.tex", sources)
    for lab, sent, fact in S5R_CLAIMS:
        k = lab.split()[0]
        n = (text(S5R_ELSEWHERE[k], sources) if k in S5R_ELSEWHERE else tD if k in S5R_APPD else t5).count(sent)
        try:
            good = bool(fact(sources))
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, OSError, AttributeError) as e:
            good = False
            print(f"  S5R record error: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    for lab, f, pat, values, mode in S5R_PRINTED:
        m = re.findall(pat, text(f, sources))
        printed = (m[0] if isinstance(m[0], tuple) else (m[0],)) if len(m) == 1 else ()
        try:
            comp = values()
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, OSError, AttributeError) as e:
            comp = ()
            print(f"  S5R record error: {type(e).__name__} {e}")
        if mode == "below":
            good = len(printed) == len(comp) > 0 and all(float(p) - 2 * half_ulp(p) <= c < float(p) for c, p in zip(comp, printed))
        else:
            good = _s5r_printed(printed, comp)
        out.append((lab, good, f"found {len(m)} | printed {'/'.join(printed)} | record {'/'.join(f'{c:.6g}' for c in comp)} | {mode}"))
    return out


# The misfit to our own muon counts (2026-12-23, T1-V2-1223): tier3-design's words in Sec. 5.1, App. A.4 and Secs. 3.3, 4.3 and 6. The counts are
# recounted from the unrounded columns (misfit_over_stat is rounded to one digit, and one bin reads exactly 2.0 there).
FOLD_OWN = "summed, own weights"


def _fold_bins(key: str, prefix: str = "") -> list[dict]:
    head, *body = v2rec(key).splitlines()
    out = [{k: float(x) for k, x in zip(head.split("\t"), b.split("\t"))} for b in body]
    if len({(r["pT_lo"], r["ppar_lo"]) for r in out}) != 205 or len(out) != 205:
        raise ValueError(f"{key}: not 205 different bins")
    return [dict(lo=r["ppar_lo"], hi=r["ppar_hi"], n=r["measured_counts"], u=r["reported_uncertainty_pct"], m=abs(r[prefix + "misfit_pct"]),
                 s=r[prefix + "stat_error_pct"]) for r in out]


def _fold_over2(key: str, prefix: str = "") -> int:
    return sum(b["m"] > 2 * b["s"] for b in _fold_bins(key, prefix))


def _fold_g(result: str) -> float:
    """G, the mean squared difference in units of its uncertainty; for the results with a per-bin table, recomputed from it to 0.2%."""
    g = v2rec("fold")["folds"][result]["G"]
    t = {FOLD_OWN: ("fold-table", ""), "summed": ("fold-others", "summed2Dresponse_"), "separate 2D": ("fold-others", "separate2D_"), "IBU": ("fold-others", "IBU_")}[result]
    again = sum((b["m"] / b["s"]) ** 2 for b in _fold_bins(*t)) / 205
    return g if abs(again / g - 1) < 0.002 else math.nan


def _fold_limit() -> float:
    """The limit fixed in the rules, which are the rules the run names."""
    m = re.findall(r"^\| \*\*doesn't fit\*\* \| ([0-9.]+) or more \|$", v2rec("fold-rules"), re.M)
    return float(m[0]) if len(m) == 1 and V2_PINS["fold-rules"][1] in v2rec("fold")["rules_sha256"] else math.nan


def _fold_misfit() -> bool:
    d = v2rec("fold")
    return (_fold_g(FOLD_OWN) >= _fold_limit() and d["folds"][FOLD_OWN]["reads"] == d["T1e, smooth patterns"]["Q"][FOLD_OWN]["reads"] == "doesn't fit"
            and _fold_over2("fold-table") > 9)


FOLD_REF7 = ("MINERvA's flux", "our flux")
FOLD_REF7_LIMIT = 1.296  # set in D-RULES.md before the run


def _fold_ref7(flux: str) -> dict:
    """Ref. [7]'s muon result, passed back bin by bin with one of the two flux integrals (fold-ibu-20261224, run D)."""
    return v2rec("fold-ref7")["published result"][flux]


def _fold_large() -> list[dict]:
    return [b for b in _fold_bins("fold-table") if b["m"] > b["u"]]


def _fold_4060(result: str) -> float:
    return v2rec("fold")["folds"][result]["regions, counts over fold - 1 in %"]["p|| 40-60"]


def _new2d() -> tuple[int, float, float]:
    """The present muon-only OmniFold passed back: its bins beyond twice the statistical uncertainty and its G, both recounted from the 205 bins (G to 0.2%), and the
    counts over it at 40-60 GeV/c in percent."""
    d = v2rec("new2d")["new"]
    head, *body = v2rec("new2d-bins").splitlines()
    b = [dict(zip(head.split("\t"), map(float, x.split("\t")))) for x in body]
    if len({(x["pT_lo"], x["ppar_lo"]) for x in b}) != 205 or len(b) != 205:
        raise ValueError("new2d-bins: not 205 different bins")
    n = sum(abs(x["misfit_pct"]) > 2 * x["stat_error_pct"] for x in b)
    g, again = d["G, with the data's statistics alone"][0], sum((x["misfit_pct"] / x["stat_error_pct"]) ** 2 for x in b) / 205
    ok = n == d["bins over 2 and 3 statistical errors [bins, share of the counts in %]"][0][0] and abs(again / g - 1) < 0.002
    return (n if ok else -1), (g if ok else math.nan), d["regions, counts over fold - 1 in %"]["p|| 40-60"]


def _new2d_half() -> bool:
    """At least half of the smooth difference: named only if it holds two errors below (T1e-RULES.md 0d051c77, change 3)."""
    d = v2rec("new2d")["new"]
    a, e = d["alpha_s of the summed result (0 = at the summed, 1 = at the separate 2D), its error"][FOLD_OWN]
    return a - 2 * e >= 0.5 and "at least half of the smooth difference from the 2D result goes with it" in d["smooth reading"]["summed"]


def _fold_median(k: str) -> float:
    return sorted(b[k] for b in _fold_bins("fold-table"))[102]  # the middle one of 205


# The hadronic part (T1h): every count is recounted from the per-bin rows [bin, misfit %, e %, reported %, counts], never taken from the lists.
HF_SETS = {"sixteen": 16, "E_avail x W": 41, "E_avail": 7, "q3": 7, "W": 6}


def _hf(name: str) -> dict:
    d = v2rec("fold-hadron")["sets"][name]
    rows = [(b, float(m), float(e), float(u), float(n)) for b, m, e, u, n in d["[bin, misfit %, e %, reported %, counts]"]]
    left = d["bins left out (below 1000 counts)"]
    used = [r for r in rows if r[0] not in left]
    if len(used) != HF_SETS[name] or d["n"] != len(used) or len({r[0] for r in used}) != len(used) or min(r[4] for r in used) < 1000:
        raise ValueError(f"T1h {name}: {len(used)} bins")
    far = [r for r in used if abs(r[1]) > 3 * r[2]]  # the rules count a bin only if its misfit is beyond three statistical uncertainties
    whole = {r[0] for r in far if abs(r[1]) > r[3]}
    half = {r[0] for r in far if abs(r[1]) > r[3] / 2} - whole
    chi2 = sum((r[1] / r[2]) ** 2 for r in used)
    top = max(used, key=lambda r: abs(r[1]))
    return dict(rows={r[0]: r for r in used}, whole=whole, half=half, chi2=d["chi2"], ok=abs(chi2 / d["chi2"] - 1) < 0.01 and d["reading"] == "doesn't fit",
                top=top, left=left, share=100 * sum(r[4] for r in used if r[0] in whole) / sum(r[4] for r in used))


HF_BINS = {"R07": "R07", "top": "eavail 1.5-3, W 1.4-1.8", "low": "eavail 1.5-3, W 3-100", "high": "eavail 3-100, W 2.2-3"}


def _hf_no_fit() -> bool:
    return _fold_misfit() and all(_hf(k)["ok"] for k in HF_SETS)


def _hf_cells() -> bool:
    """R10 and R11 above the whole uncertainty, R02, R03 and R07 above half of it, and the counts above our result in all five."""
    h = _hf("sixteen")
    return h["ok"] and h["whole"] == {"R10", "R11"} and h["half"] == {"R02", "R03", "R07"} and all(h["rows"][c][1] > 0 for c in h["whole"] | h["half"])


def _hf_spectra() -> bool:
    e, p, q, w = (_hf(k) for k in ("E_avail", "E_avail x W", "q3", "W"))
    return (all(x["ok"] for x in (e, p, q, w)) and p["whole"] == {HF_BINS["low"], HF_BINS["high"]} and len(p["half"]) == 12
            and (e["whole"], e["half"]) == (set(), {"eavail 3-100"}) and not q["whole"] | q["half"] | w["whole"] | w["half"]
            and all(abs(x[1]) < x[3] / 2 for h in (q, w) for x in h["rows"].values()))


def _hf_is(name: str, b: str, *printed: str) -> bool:
    """The printed misfit, statistical and reported uncertainty of one named bin."""
    return all(f"{abs(x):.1f}" == q for x, q in zip(_hf(name)["rows"][b][1:4], printed))


def _hf_region() -> bool:
    """The share region E_avail >= 1.5, W >= 1.8 GeV: both bins above the whole uncertainty lie in it, with opposite signs, and summed over its six bins the
    counts are 2.2% above our result."""
    h = _hf("E_avail x W")
    six = [h["rows"][f"eavail {e}, W {w}"] for e in ("1.5-3", "3-100") for w in ("1.8-2.2", "2.2-3", "3-100")]
    fold = sum(x[4] / (1 + x[1] / 100) for x in six)
    return (h["whole"] == {HF_BINS["low"], HF_BINS["high"]} and h["rows"][HF_BINS["low"]][1] < 0 < h["rows"][HF_BINS["high"]][1]
            and f"{100 * (sum(x[4] for x in six) / fold - 1):.1f}" == "2.2")


def _hf_mec() -> bool:
    """R07: GENIE with and without MEC both nearer to our result than the counts are, and the generator's five numbers are the record's."""
    import make_values_projection as mvp
    rows = _hf("sixteen")["rows"]
    pred = {x["name"]: x["residual_pct"]["R07"] for x in v2rec("cells16")["series"] if x["name"] in ("genie_cv", "genie_mec")}
    return (_hf_cells() and mvp.CELL_MISFIT == {c: round(rows[c][1], 2) for c in ("R02", "R03", "R07", "R10", "R11")}
            and len(pred) == 2 and max(map(abs, pred.values())) < rows["R07"][1] and abs(pred["genie_mec"]) > abs(pred["genie_cv"]))


def _q3_no_trend() -> bool:
    """tier3-design's rule in make_values_projection.py, fixed before the values were known, finds no clear trend with q3 at 0.4 <= E_avail < 0.8 GeV."""
    import make_values_projection as mvp
    h = mvp.hadronic(v2rec("projection")["views"])
    return h["vp-WORD-q3-trend"] == "with no clear trend" and h["vp-WORD-q3-size"] == "about as large as its uncertainty"


def _q3_small_rise(d: dict) -> dict:
    """A planted record: the last q3 bin at 0.4 <= E_avail < 0.8 GeV has a tenth of its uncertainty, so the rise to it is much larger than its uncertainty, but the step before it still goes down."""
    import copy
    d = copy.deepcopy(d)
    x = d["views"]["J-Eav-q3"]
    for c in (23, 27):
        k = x["cells"].index(c)
        x["sigma"][k] /= 10
        x["ratio_to_prior_sigma"][k] /= 10
    return d


def _hf_table() -> list[str]:
    """The five rows of App. A.4's table of the misfits, written from the record: bins, chi2, bins above half and above the whole uncertainty, and the largest misfit."""
    out = []
    for name in HF_SETS:
        h = _hf(name)
        _, m, e, u, _ = h["top"]
        out.append(f"{h['chi2']:.0f} & {len(h['half'])} & {len(h['whole'])} & ${m:+.1f}$ & {e:.1f} & {u:.1f} | {h['top'][0]}")
    return out


HF_TABLE = ["2774 & 3 & 2 & $+14.7$ & 0.7 & 13.5 | R11", "10790 & 12 & 2 & $+16.8$ & 0.9 & 25.0 | eavail 1.5-3, W 1.4-1.8", "1224 & 1 & 0 & $+4.4$ & 0.2 & 7.2 | eavail 3-100",
            "462 & 0 & 0 & $-3.7$ & 0.7 & 8.2 | q3 0-0.2", "1019 & 0 & 0 & $+3.1$ & 0.1 & 7.7 | W 1.1-1.4"]  # the printed numbers | their bin


# (label, file, sentence, fact). A number in the sentence is compared with the record in the fact, at the printed precision
def _ib_plant(d: dict, who: str, name: str, b: str, value: float) -> dict:
    """A planted record: another difference in one bin, and the list of missed bins that belongs to it."""
    import copy
    d = copy.deepcopy(d)
    x = d["sets"][who][name]["[bin, misfit %, e %, reported %, counts]"]
    r = next(q for q in x if q[0] == b)
    r[1] = value
    was = d["missed, by name"][who][name]
    d["missed, by name"][who][name] = [q for q in was if q != b] + ([b] if abs(value) > r[3] else [])
    return d


def _ibu_back139(what: str) -> bool:
    """The sixteen-region 5D IBU passed back at 139.57 MeV (test A, one run): every count is recounted from the per-bin rows, with and without the scaling."""
    d = v2rec("fold-ibu139")
    got, near = {}, {}
    for who in ("IBU, with", "ours, with", "IBU, without", "ours, without"):
        for name, n in HF_SETS.items():
            x = d["sets"][who][name]
            rows = [r for r in x["[bin, misfit %, e %, reported %, counts]"] if r[0] not in x["bins left out (below 1000 counts)"]]
            one = [r[0] for r in rows if abs(r[1]) > r[3]]
            if len(rows) != n or min(r[4] for r in rows) < 1000 or any(abs(r[1]) > r[3] / 2 and abs(r[1]) <= 3 * r[2] for r in rows) or sorted(one) != sorted(d["missed, by name"][who][name]):
                return False
            got[who, name] = set(one)
            near.update({(who, r[0]): r for r in rows})
    spectra = [k for k in HF_SETS if k != "sixteen"]
    count = {w: (len(got[w, "sixteen"]), *(len(got[w, k]) for k in spectra)) for w in ("IBU, with", "ours, with", "IBU, without", "ours, without")}
    good = (count == {"IBU, with": (2, 5, 4, 1, 1), "IBU, without": (2, 5, 4, 1, 1), "ours, with": (2, 2, 0, 0, 0), "ours, without": (2, 2, 0, 0, 0)}
            and all(got[f"{w}, with", k] == got[f"{w}, without", k] for w in ("IBU", "ours") for k in HF_SETS))
    if what == "counts" or not good:
        return good
    regions = ("R03", "R07", "R10", "R11")
    table = [[f"{near[w, c][i]:.1f}" for c in regions] for w, i in (("IBU, with", 1), ("ours, with", 1), ("IBU, with", 3))]
    limit = lambda w, b: tuple(f"{abs(near[w, b][i]):.2f}" for i in (1, 3))
    fake = d["made-up counts, nothing wrong"]
    return (got["IBU, with", "sixteen"] == {"R03", "R07"} and got["ours, with", "sixteen"] == {"R10", "R11"} and got["ours, with", "E_avail x W"] == {HF_BINS["low"], HF_BINS["high"]}
            and got["ours, with", "E_avail x W"] <= got["IBU, with", "E_avail x W"]
            and table == [["15.7", "13.8", "7.3", "10.3"], ["12.2", "8.3", "11.4", "14.7"], ["13.2", "9.7", "9.2", "13.5"]]
            and limit("IBU, with", "eavail 0.1-0.2") == ("6.89", "6.87") and limit("IBU, with", "W 0-1.1") == ("9.61", "9.71") and limit("ours, without", "R03") == ("12.18", "12.40")
            and all(fake["our result as the truth"][k]["middle 95%"] == [[0, 0], [6, 6]] and fake["the simulation as the truth"][k]["mean"] == [0.0, 0.0] for k in ("with", "without"))
            and d["repeats and seed"][0] == 1000)


def _clean_no_cause() -> bool:
    """The step that removes the background: in all six sets it isn't the cause, and it explains less than 1% of the misfit."""
    d = v2rec("fold-clean")["sets"]
    return (set(d) == {"muon bins", "sixteen", "E_avail x W", "E_avail", "q3", "W"}
            and all(x["reading"] == "isn't the cause" and abs(x["share explained, %"]) < 1 for x in d.values()))


def _response_below_half() -> bool:
    """The four particle responses, each up to two standard deviations: no maximum in review's recalculation reaches half of the misfit."""
    t, top = v2rec("fold-response"), {}
    for part in t.split("\n===== ")[1:]:
        if "MOST THE FOUR CAN EXPLAIN:" in part:
            most = part.split("MOST THE FOUR CAN EXPLAIN:")[1].split("CONTROL 2:")[0]
            top[part.split(":")[0]] = [float(x) for x in re.findall(r"(-?[\d.]+)%", most)]
    return set(top) == {"sixteen cells", "E_avail x W", "muon bins"} and all(len(v) >= 9 and max(v) < 50 for v in top.values())


def _ibu_joint_fails() -> bool:
    """App. A.5 still prints that the binned IBU fails the joint criterion at both tunes (that sentence has its own rows)."""
    return _stripped((HERE / "appD_reproducibility.tex").read_text()).count("For muon-only IBU, our own unfolding and not MINERvA's result, the joint region also contains the truth too rarely at both tunes, by limits set in advance.") == 1


def _ibu5d_two_bins() -> bool:
    """The 5D binned IBU (REF-G1) unfolds the coarse cells of s5p_stage1_inspect.H2_EDGES: two bins in each of the five observables."""
    root = STATE.parents[2]
    tree = ast.parse((root / "nd-unfolding/s5p_stage1_inspect.py").read_text())
    edges = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "H2_EDGES"]
    return (len(edges) == 1 and set(edges[0]) == {"pt", "pz", "eavail", "q3", "W"} and all(len(e) == 3 for e in edges[0].values())
            and (root / "nd-unfolding/ref_g1/ref_g1.py").read_text().count("coarse_map(lib.s1.H2_EDGES)") == 1)


# The tests with other generators as the truth (2026-12-24, Sec. 5.2, Figs. 6 and 7, App. A.3; tier3-design's words). The receipts are text tables.
BIAS_TWO = ("A7_nuwro", "A7_gibuu")
BIAS_FIG_REC = "v2-5d-own-weights-20261227/projection/note-figures"
BIAS_FIGS = {"paper_fig2_joint.pdf": "fb0aa813e6467341c82bf0313e51b0e19712379d599220750c55912eb60cffd9", "q3_excess_projection.pdf": "4c56162638144c09399bd3409cd01aa099765131f626932e38d18bbdca0a6165"}


def _bias_block(view: str) -> dict[str, dict]:
    """One block of second-1.txt: member -> its two counts (declared; relative to the unfolded value), each (bins over 1, bins over 2, largest), the two shares and the bins listed."""
    m = re.findall(r"^== " + re.escape(view) + r", (\d+) bins: [^\n]*\n((?:.+\n?)+)", v2rec("bias-second"), re.M)
    if len(m) != 1:
        raise ValueError(f"{view}: {len(m)} blocks")
    out = {}
    for line in m[0][1].splitlines():
        a = re.fullmatch(r"(\w+)\s+(\d+)\s+(\d+) ([0-9.]+) \|\s+(\d+)\s+(\d+) ([0-9.]+) \| ([0-9.]+) \| ([0-9.]+) \| [^\[]*(\[.*\])", line)
        x = a.groups()
        out[x[0]] = dict(n=int(m[0][0]), first=(int(x[1]), int(x[2]), float(x[3])), second=(int(x[4]), int(x[5]), float(x[6])), share=(float(x[7]), float(x[8])), bins=ast.literal_eval(x[9]))
        if len(out[x[0]]["bins"]) != out[x[0]]["second"][1]:
            raise ValueError(f"{view} {x[0]}: the list of bins is not the count")
    return out


def _bias_over2(view: str, count: str) -> tuple[int, ...]:
    b = _bias_block(view)
    return tuple(b[g][count][1] for g in BIAS_TWO)


def _spectra139(view: str) -> dict[str, dict]:
    """One two-dimensional spectrum of result-scaled.txt (139.57 MeV, our reported uncertainty), the count relative to the unfolded value: truth -> number of
    bins, bins beyond twice the uncertainty, their share of the true cross section, and each such bin with its error and the ratio unfolded / true."""
    out = {}
    for name, block in re.findall(r"^== (\w+)\n((?:.+\n)+)", v2rec("spectra139"), re.M):
        part = re.search(r"^" + re.escape(view) + r" +(\d+) bins \| first .* \| second \[\d+, (\d+)\] .* \| share above 2 sigma [0-9.]+ ([0-9.]+)\n((?: .*\n)*)", block, re.M)
        if part is None:
            raise ValueError(f"{view} {name}: no such line")
        second = part[4].split("    second:")[1] if "    second:" in part[4] else part[4]
        bins = [(x[0], float(x[1]), float(x[2])) for x in re.findall(r"^ {6}(\S+): (-?[0-9.]+) sigma, unfolded / true ([0-9.]+),", second, re.M)]
        if len(bins) != int(part[2]) or any(abs(x[1]) < 2 for x in bins):
            raise ValueError(f"{view} {name}: the list of bins is not the count")
        out[name] = dict(n=int(part[1]), over=int(part[2]), share=float(part[3]), bins=bins)
    return out


def _bias_counts() -> bool:
    """The table of Sec. 4.2, all ten counts, in the reported version."""
    a, b = _spectra139("J-Eav-W"), _spectra139("J-Eav-q3")
    want = {"mnvtune_v1": (0, 0), "genie_cv": (0, 1), "genie_mec": (0, 0), "nuwro_cv": (6, 2), "gibuu_cv": (6, 6)}
    return {k: (a[k]["over"], b[k]["over"]) for k in a} == want and set(b) == set(want) and {x["n"] for x in a.values()} == {42} and {x["n"] for x in b.values()} == {34}


def _bias_worst() -> bool:
    """For both generators, the bins at E_avail < 0.4 GeV and W > 3 GeV have the three largest errors, in units of our uncertainty, and hold a third to a half of the truth."""
    b, worst = _spectra139("J-Eav-W"), {f"eavail{i}/W5" for i in range(3)}
    for k in ("nuwro_cv", "gibuu_cv"):
        x = sorted(b[k]["bins"], key=lambda v: -abs(v[1]))[:3]
        if {v[0] for v in x} != worst or not all(0.33 <= v[2] <= 0.5 for v in x):
            return False
    m = re.findall(r"^our uncertainty there: (\[.*\]) \| our result / simulation, the sum: ([0-9.]+) ", v2rec("bias-second"), re.M)
    return len(m) == 1 and abs(float(m[0][1]) - 1) < min(ast.literal_eval(m[0][0]))  # our result agrees with the prior there


def _bias_single() -> bool:
    """The largest error in the three single spectra, for both generators and by both counts, rounds to 1.2 of the uncertainty."""
    return f"{max(_bias_block(v)[g][c][2] for v in ('P-Eav', 'P-q3', 'P-W') for g in BIAS_TWO for c in ('first', 'second')):.1f}" == "1.2"


def _bias_four_more() -> bool:
    """Besides the two generators, exactly four truths have bins beyond twice the uncertainty by the second count, from one to seven in the two spectra together."""
    a, b = _bias_block("EW"), _bias_block("J-Eav-q3")
    n = {g: a[g]["second"][1] + b[g]["second"][1] for g in a if g not in BIAS_TWO}
    return set(a) == set(b) and len(a) == 12 and {g: x for g, x in n.items() if x} == {"A7_genie_cv": 1, "q3": 2, "W1": 2, "stage0c_gibuu": 7}


# Binned IBU on the same simulated experiments (2026-12-24, Sec. 5.2; tier3-design's words, science's comparison, repeated by a second program).
IBU2_TRUTHS = ("A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu")


def _ibu2_ratio(view: str, truth: str, k: int, way: str, drop: bool = False) -> float:
    """Our root mean square error over that of binned IBU after k iterations, in units of our uncertainty. drop: without the largest bin of each."""
    d = v2rec("bias-ibu2d")["spectra"][view]
    x = d["truths"][truth]
    a, b = ([abs(e / s) for e, s in zip(v[way], d["sigma"], strict=True)] for v in (x["ours"], x["ibu"][str(k)]))
    out = {a.index(max(a)), b.index(max(b))} if drop else set()
    return (sum(v * v for i, v in enumerate(a) if i not in out) / sum(v * v for i, v in enumerate(b) if i not in out)) ** 0.5


def _ibu2_all(view: str, ks, ways=("first", "second"), truths=IBU2_TRUTHS) -> list[float]:
    return [_ibu2_ratio(view, t, k, w) for t in truths for k in ks for w in ways]


def _ibu2_same() -> bool:
    """With five iterations every ratio is within the limits fixed beforehand; relative to the truth, ours is 7 to 20% larger in (E_avail, q3)."""
    q = _ibu2_all("EQ", [5], ["first"])
    return all(0.80 <= x <= 1.25 for v in ("EW", "EQ") for x in _ibu2_all(v, [5])) and (f"{100 * min(q) - 100:.0f}", f"{100 * max(q) - 100:.0f}") == ("7", "20")


def _ibu2_shared() -> bool:
    """Of the bins that BIAS-1 counts, those that binned IBU misses by more than twice our uncertainty as well, by the same count."""
    n = []
    for view, old in (("EW", "EW"), ("EQ", "J-Eav-q3")):
        d = v2rec("bias-ibu2d")["spectra"][view]
        for t, ours in zip(BIAS_TWO, _bias_over2(old, "second"), strict=True):
            x = d["truths"][t]
            far = [abs(b) > 2 * s for a, b, s in zip(x["ours"]["second"], x["ibu"]["5"]["second"], d["sigma"], strict=True) if abs(a) > 2 * s]
            if len(far) != ours:
                return False
            n.append((sum(far), ours))
    return n == [(6, 6), (6, 6), (2, 2), (3, 6)] and tuple(map(sum, zip(*n))) == (17, 20)


def _ibu2_own() -> bool:
    """The bins that binned IBU misses by more than twice our uncertainty and we do not, by the same count."""
    n = []
    for view in ("EW", "EQ"):
        d = v2rec("bias-ibu2d")["spectra"][view]
        for t in BIAS_TWO:
            x = d["truths"][t]
            n.append(sum(abs(b) > 2 * s >= abs(a) for a, b, s in zip(x["ours"]["second"], x["ibu"]["5"]["second"], d["sigma"], strict=True)))
    return n == [0, 2, 0, 1]


def _ibu2_worst() -> bool:
    d = v2rec("bias-ibu2d")["spectra"]["EW"]
    r = [1 + d["truths"][t]["ibu"]["5"]["first"][d["bins"].index(f"eavail{i}/W5")] for t in BIAS_TWO for i in range(3)]
    return all(0.33 <= x <= 0.5 for x in r)


def _ibu2_many() -> bool:
    """At 20, 30 and 50 iterations, both spectra and both counts: the smallest and the largest error of binned IBU against ours; some truths and counts go either way."""
    e = [1 / x - 1 for v in ("EW", "EQ") for x in _ibu2_all(v, (20, 30, 50))]
    return -0.25 <= min(e) <= -0.22 and max(e) > 0.5


def _ibu2_records() -> bool:
    q = [f(_ibu2_all(v, k)) for k in ([5], [3, 4, 10]) for v in ("EW", "EQ") for f in (min, max)]
    d = [_ibu2_ratio(v, t, 5, w, True) for v in ("EW", "EQ") for t in IBU2_TRUTHS for w in ("first", "second")]
    return [f"{x:.2f}" for x in q] == ["0.92", "1.08", "0.97", "1.20", "0.84", "1.14", "0.85", "1.21"] and _ibu2_shared() and _ibu2_own() and [f"{x:.3f}" for x in d if x > 1.25] == ["1.253"] == [f"{d[-1]:.3f}"]


def _ibu2_records_many() -> bool:
    k = (20, 30, 50)
    q = [_ibu2_all(v, k, ["second"], [t]) for v, t in (("EW", "A7_nuwro"), ("EQ", "A7_nuwro"), ("EW", "A7_gibuu"))]
    g = [x for v in ("EW", "EQ") for x in _ibu2_all(v, [50], truths=IBU2_TRUTHS[:1])]
    return ([[f"{x:.2f}" for x in r] for r in q] == [["1.22", "1.28", "1.31"], ["1.26", "1.28", "1.29"], ["1.18", "1.26", "1.03"]]
            and all(x <= 1.25 for v in ("EW", "EQ") for x in _ibu2_all(v, k, ["first"])) and (f"{min(g):.2f}", f"{max(g):.2f}") == ("0.67", "0.75")
            and all(x < 1 for v in ("EW", "EQ") for x in _ibu2_all(v, k, ["second"], IBU2_TRUTHS[:2]))
            and all(_ibu2_ratio(v, t, 50, w) < _ibu2_ratio(v, t, 5, w) for v in ("EW", "EQ") for t in IBU2_TRUTHS[:2] for w in ("first", "second"))
            and f"{_ibu2_ratio('EQ', 'A7_gibuu', 50, 'second'):.2f}" == "0.55")


def _bias_declared() -> bool:
    return (_bias_over2("EW", "first"), _bias_over2("J-Eav-q3", "first")) == ((0, 2), (2, 6))


def _bias_share5() -> bool:
    s = [x["share"] for v in ("J-Eav-W", "J-Eav-q3") for x in _spectra139(v).values()]
    return len(s) == 10 and 0.045 <= max(s) <= 0.05


def _bias_shares() -> bool:
    """GiBUU hybrid: the shifts of three shares over their uncertainty, 1.7 below 0.8 GeV, and 2.2 and 1.1 below 0.4 GeV in two q3 ranges; NuWro shifts none by more than one."""
    a = re.findall(r"^(A7_\w+)\s.* = ([+-][0-9.]+) of the uncertainty$", v2rec("bias-share"), re.M)
    b = re.findall(r"^\s+q3 ([0-9.]+-[0-9.]+) GeV/c A7_gibuu: ([+-][0-9.]+), A7_nuwro: ([+-][0-9.]+)$", v2rec("bias-marks-out"), re.M)
    x = [abs(float(dict(a)["A7_gibuu"]))] + [abs(float(v[1])) for v in b]
    return ([v[0] for v in b] == ["0.4-0.6", "0.6-1.2"] and [f"{v:.1f}" for v in x] == ["1.7", "2.2", "1.1"]
            and abs(float(dict(a)["A7_nuwro"])) < 1 and all(abs(float(v[2])) < 1 for v in b))


def _bias_outlined() -> bool:
    """The outlined bins are those over twice the uncertainty, too low, for both generators; the figures' record drew exactly them, and both files are installed."""
    d, f, ok = v2rec("bias-marks"), v2rec("figs-outlined"), True
    for view, block, ncol, axis in (("J-Eav-W", "EW", 6, "W"), ("J-Eav-q3", "J-Eav-q3", 7, "q3")):
        low = []
        for g in BIAS_TWO:
            low.append({int(i) * ncol + int(j) for x in _bias_block(block)[g]["bins"] if x[1] < -2 for i, j in [re.fullmatch(r"eavail(\d)/" + axis + r"(\d)", x[0]).groups()]})
        ok = ok and sorted(low[0] & low[1]) == d[view] == f[{"J-Eav-W": "eavail_W", "J-Eav-q3": "q3"}[view]]["outlined_bins"]
    return (ok and f["inputs_sha256"]["marks.json"] == V2_PINS["bias-marks"][1]
            and _fig_installed("paper_fig2_joint.pdf", BIAS_FIGS["paper_fig2_joint.pdf"], BIAS_FIG_REC) and _fig_installed("q3_excess_projection.pdf", BIAS_FIGS["q3_excess_projection.pdf"], BIAS_FIG_REC))


def _bias_first_none() -> bool:
    """By the count fixed beforehand, no bin is over twice the uncertainty, too low, for both generators: in (E_avail, W), NuWro
    has none at all (second-1.txt, first count); in (E_avail, q3), the bins are listed in spectra-1.txt."""
    if _bias_over2("EW", "first")[0] != 0:
        return False
    for view in ("J-Eav-q3",):
        m = re.findall(r"^== " + view + r": [^\n]*\n((?:.+\n?)+)", v2rec("bias-first"), re.M)
        low = []
        for g in BIAS_TWO:
            x = re.findall(r"^" + g + r" .*\| (\[[^|]*\])$", m[0], re.M) if len(m) == 1 else []
            if len(x) != 1:
                return False
            low.append({b for b, v in ast.literal_eval(x[0]) if v < -2})
        if low[0] & low[1]:
            return False
    return _bias_outlined()


def _bias_prior() -> bool:
    """The change of the pion mass in the prior: the largest change of a bin, of the old or the new value, is about 5%, and 0.41 of its uncertainty, printed rounded up."""
    one = v2rec("bias-prior").split("\n\n")[0]
    m = re.findall(r"largest change ([+-][0-9.]+)% of the old value \(([+-][0-9.]+)% of the new\) in \S+ in relative uncertainties ([0-9.]+) \(([0-9.]+) from the new value\)", one)
    return len(m) == 5 and {f"{max(abs(float(x[k])) for x in m):.0f}" for k in (0, 1)} == {"5"} and 0.4 < max(float(x[k]) for x in m for k in (2, 3)) <= 0.5


def _iterations() -> bool:
    """At five iterations and at every larger count up to fifty, the root mean square bias of the sixteen cells: beyond five it stays
    above nine tenths of the value at five, for GiBUU (five splits of the simulation) and the q3 tilt (one). In both, the unfolding
    at five iterations stops short of the truth (rho above 0), and one iteration is further from it than five."""
    t = v2rec("iterations")["table"]
    for run in ("A7_gibuu/s991000", "q3/s991000", *(f"A7_gibuu/s99400{i}" for i in (1, 2, 3, 4))):
        k = {x["k"]: x for x in t[f"B0/{run}"]["per_k"]}
        if sorted(k) != list(range(1, 51)) or any(x["n_S"] != 16 for x in k.values()):
            return False
        if min(k[i]["rms_b"] for i in range(6, 51)) <= 0.9 * k[5]["rms_b"] or not k[1]["rho"] > k[5]["rho"] > 0:
            return False
    return True


def _ibu_w139() -> bool:
    """The W feature at 139.57 MeV with a finely binned 5D IBU, five iterations: the peak bin is 4.2% low and its seven cells 1.9% to 15.5%, all low.
    The percentages are formed again from the ratios; the test is OmniFold's own (its peak bin and lowest cell are the record's of seed 42)."""
    d, fits = v2rec("ibu-w139"), _winj()
    r = d["results"]["5"]
    pct = r["percent"]
    cells = [100 * (x[1] - 1) for x in r["cells"]]
    same = (fits is not None and abs(d["omnifold_as_recorded"]["W_peak_bin"] - 100 * (fits[0]["unfolded_over_reference_W"][1] - 1)) < 1e-6
            and abs(d["untrained"]["feature"] - fits[0]["injected"]) < 1e-6)
    return (d["pass"] is True and d["wrong"] == [] and d["what"] == "b139" and d["printed_iterations"] == 5 and d["untrained"]["feature_bins"] == [1] and same
            and len(cells) == 7 and max(abs(a - b) for a, b in zip(cells, pct["cells"])) < 1e-9 and abs(100 * (r["W"][1] - 1) - pct["W_peak_bin"]) < 1e-9
            and max(cells) < 0 and (f"{-pct['W_peak_bin']:.1f}", f"{-max(cells):.1f}", f"{-min(cells):.1f}") == ("4.2", "1.9", "15.5"))


def _iter_check() -> bool:
    """Science's table, root mean square bias of the sixteen cells: from five to twenty iterations it falls by 22% for the two truths that change
    only E_avail (gibuu, w1), does not fall for w3 (pT, p_parallel, E_avail), and falls by 4 to 7% for GiBUU in all five observables (five splits)."""
    d = v2rec("iter-check")

    def ratio(x: dict) -> float:
        r = x["rms b, 20"] / x["rms b, 5"]
        return r if abs(r - x["ratio 20/5"]) < 1e-9 else float("nan")
    two = {f"{100 * (1 - ratio(d["I2's runs"][k])):.0f}" for k in ("gibuu", "w1")}
    full = [100 * (1 - ratio(x)) for k, x in d["the record"].items() if k.startswith("B0/A7_gibuu/")]
    return two == {"22"} and ratio(d["I2's runs"]["w3"]) >= 1 and len(full) == 5 and (f"{min(full):.0f}", f"{max(full):.0f}") == ("4", "7")


def _gibuu_hybrid_high() -> bool:
    """The GiBUU hybrid's cross section over the prior's above p_parallel = 10 GeV/c rounds to 40%, is far lower than below it, and falls most where
    neutrinos above 20 GeV are needed (KNOWN_ISSUES 82)."""
    d = v2rec("gibuu-range")
    hi, lo, each = d["ratio above 10 GeV/c"], d["ratio below 10 GeV/c"], d["ratio in each bin"]
    k = d["p_parallel edges (GeV/c)"].index(10)
    return len(each) == 16 and round(hi, 1) == 0.4 and abs(hi - 0.4) < 0.01 and lo > 0.8 and max(each[k:]) < min(each[:k]) and max(each[k + 1:]) < 0.3


def _iterations_five() -> bool:
    """Five truths: GiBUU in all five observables and the q3 tilt up to 50 iterations (Tier 3), two changes in E_avail alone up to 40 and one in pT,
    p_parallel and E_avail up to 200 (science). At 40 iterations or more, the largest part of the bias removed is 37%."""
    d = v2rec("iter-check")["I2's runs"]
    gone = [1 - d[k][f"rms b, {n}"] / d[k]["rms b, 5"] for k, n in (("gibuu", 40), ("w1", 40), ("w3", 200))]
    return _iterations() and _iter_check() and f"{100 * max(gone):.0f}" == "37" and all(d[k]["rms b, 40"] <= min(d[k][f"rms b, {n}"] for n in (5, 10, 20, 30)) for k in ("gibuu", "w1"))


def _prior139() -> bool:
    """The sixteen cells at 139.57 MeV with the prior as the truth, against the reported uncertainty: 40 pseudo-experiments, every |z| below 0.01 and
    the largest 0.008 in R01, probability 1.0, no limit for a bias reached."""
    x = next(x for x in v2rec("tilt139")["truths"] if x["name"] == "nominal")
    g = [y for y in x["grades"] if y["matrix"] == "with" and y["left_out"] is None]
    if len(g) != 1 or len(g[0]["z"]) != 16 or x["B"] != 40:
        return False
    z = [abs(a) for a in g[0]["z"]]
    return max(z) < 0.01 and z.index(max(z)) == 1 and f"{max(z):.3f}" == "0.008" and f"{g[0]['probability']:.1f}" == "1.0" and g[0]["verdict"] == "within"


def _tilt139() -> bool:
    """The sixteen cells at 139.57 MeV with the prior and with the q3 tilt as the truth. The printed numbers, and what the sentences say: the
    tilt is flagged with the uninflated covariance only, by its probability only (no cell beyond 2), and its largest bias is in R15; the
    135 MeV readouts repeated in the same file agree on the flags."""
    d = v2rec("tilt139")
    t = {x["name"]: x for x in d["truths"]}
    g = {(n, x["matrix"]): x for n in t for x in t[n]["grades"] if x["left_out"] is None}
    if set(g) != {(n, m) for n in ("nominal", "tilt") for m in ("without", "with")} or any(len(x["z"]) != 16 or x["ndf"] != 16 for x in g.values()):
        return False
    top = {k: max(map(abs, x["z"])) for k, x in g.items()}
    flagged = {k: x["probability"] < 0.01 or top[k] > 2 for k, x in g.items()}
    mean = max(t["tilt"]["cells"], key=lambda c: abs(c["mean"]))
    old = {k: d["check_135"][k]["verdict"] for k in ("q3, without", "q3, with", "nominal, without", "nominal, with")}
    a, b = g["tilt", "without"], g["tilt", "with"]
    return (flagged == {k: k == ("tilt", "without") for k in g} and all((x["verdict"] == "exceeds") == flagged[k] for k, x in g.items()) and max(top.values()) <= 2
            and old == {"q3, without": "exceeds", "q3, with": "within", "nominal, without": "within", "nominal, with": "within"} and not d["check_135"]["q3, without"]["cells_abs_z_above_2"]
            and mean["name"] == "R15" and all(abs(x["z"][15]) == max(map(abs, x["z"])) for x in (a, b))
            and (f"{100 * abs(mean['mean']):.1f}", f"{abs(b['z'][15]):.1f}") == ("13.0", "1.5") and max(top["nominal", m] for m in ("with", "without")) <= 0.01
            and (f"{a['chi2']:.1f}", f"{a['probability']:.1e}", f"{top['tilt', 'without']:.2f}") == ("57.0", "1.7e-06", "1.57")
            and (f"{b['chi2']:.1f}", f"{b['probability']:.2f}", f"{top['tilt', 'with']:.2f}") == ("22.9", "0.12", "1.50"))


IMD_VERDICT = ("sentinel-trace-20261210/imd-query/run-20261210/VERDICT.md", "c00fbb283c85bbe07469a8fe41f8b401d7ce1f9a375d1657020b7ae79d8209ab")


def _undefined_kinds() -> bool:
    """The 2,801 events with no q3 or W: the 1,327 without q3 are inverse muon decays (GENIE's own mode and target, read on 2026-12-10), the 1,474 without W have a negative W^2."""
    raw = (STATE / IMD_VERDICT[0]).read_bytes()
    d = evw5d_sentinel()
    return (hashlib.sha256(raw).hexdigest() == IMD_VERDICT[1] and b"## Verdict: the 1,327 q3-undefined rows are inverse muon decay" in raw
            and (d["q3"], d["W"], d["both"]) == (1327, 1474, 0))


def _tier1_is_2d() -> bool:
    """The file behind App. D's 5.1e-12 (Tier 1's er.root, regenA's input) is the separate 2D unfolding of version 2's four-way comparison."""
    four = v2rec("four")["inputs_sha256"]["separate_2d"]
    return four.startswith("5171c7b8") and "E: tier1/units_e/er.root (5171c7b8)." in evw2d()["code"]["regenA"]


def _gibuu_range() -> bool:
    """GiBUU's sample ends at 20 GeV, and the aggregate over p_par 1.5 to 4.5 and above has the same limit."""
    d = _json((STATE / "measurement-paper/5d-community-20261024/fd/readout/fd_gibuu_enu_aggregate.json").read_text())
    return d["e_cut_gev"] == 20 and all(x["pz_1.5_4.5"]["share_E_gt_20"] < 0.01 < 0.1 < x["pz_4.5_60"]["share_E_gt_20"] for x in d["generators"].values())


def _gen139() -> bool:
    """The sixteen cells at 139.57 MeV with the prior and four generators' cross sections as the truth: only the GiBUU hybrid is flagged, with
    either covariance, in R02 and R06; NuWro comes closest of the others. The printed numbers of Sec. 4.1 and of the records document."""
    t = {x["name"]: x for x in v2rec("gen139")["truths"]}
    out = {"mnvtune_v1": None, "genie_cv": None, "genie_mec": "genie_mec", "nuwro_cv": "nuwro", "gibuu_cv": "gibuu"}
    g = {(n, x["matrix"], x["left_out"]): x for n in t for x in t[n]["grades"]}
    if set(t) != set(out) or any(len(x["z"]) != 16 or x["ndf"] != 16 for x in g.values()):
        return False
    test = {(n, m): g[n, m, o] for n, o in out.items() for m in ("without", "with")}
    over = {k: [f"R{i:02d}" for i, z in enumerate(x["z"]) if abs(z) > 2] for k, x in test.items()}
    if any((x["verdict"] == "exceeds") != (k[0] == "gibuu_cv") or (x["probability"] < 0.01 or bool(over[k])) != (k[0] == "gibuu_cv") for k, x in test.items()):
        return False
    if max(abs(z) for m in ("without", "with") for z in test["mnvtune_v1", m]["z"]) > 0.01:   # the prior, tested a second time
        return False
    a, b, full = test["gibuu_cv", "without"], test["gibuu_cv", "with"], g["gibuu_cv", "with", None]
    cells = {c["name"]: c["mean"] for c in t["gibuu_cv"]["cells"]}
    n = test["nuwro_cv", "without"]
    top = max(range(16), key=lambda i: abs(n["z"][i]))
    return (over["gibuu_cv", "without"] == over["gibuu_cv", "with"] == ["R02", "R06"]
            and (f"{100 * cells['R02']:.0f}", f"{100 * cells['R06']:.0f}", f"{full['z'][2]:.1f}", f"{full['z'][6]:.1f}") == ("36", "27", "2.6", "3.7")
            and (f"{a['chi2']:.1f}", f"{a['probability']:.1e}", f"{b['chi2']:.1f}", f"{b['probability']:.1e}") == ("231.1", "3.9e-40", "109.2", "6.2e-16")
            and [f"{x['z'][i]:.2f}" for i in (2, 6) for x in (a, b)] == ["4.22", "3.91", "4.47", "3.84"]
            and n["probability"] == min(x["probability"] for k, x in test.items() if k[0] != "gibuu_cv") and (f"{n['probability']:.3f}", top, f"{abs(n['z'][top]):.2f}") == ("0.024", 7, "1.27"))


def _hidden_dpt() -> bool:
    """The resolution test: a Gaussian bump in reconstructed minus true pT, centered at 0.10 GeV/c, with peak weight increases A,
    and the median absolute residual for each. The study's status file is the only record of the three residuals."""
    t = " ".join((HERE.parents[1] / "2d-unfolding/2D_OMNIFOLD_STUDY_STATUS.md").read_text().split())
    code = (HERE.parents[1] / "2d-unfolding/uq/closure/closure_hidden_var.py").read_text()
    a, m = (5, 10, 30), (0.57, 1.14, 3.43)
    return (t.count("hidden-var dpT A=0.05/0.10/0.30 → 0.57/1.14/3.43 % (thr 3.0 %, leakage linear in A)") == 1
            and code.count('ap.add_argument("--center", type=float, default=0.1,') == 1 and "1 + A * exp(-((dpT - c)/s)^2)" in code
            and max(y / x for x, y in zip(a, m)) / min(y / x for x, y in zip(a, m)) < 1.01)


def _gauss_pt() -> bool:
    """Sec. 4.1's pair is the records document's row, and the ratio it prints is the pair's."""
    t = (HERE / "records_noteapp_statmethods.tex").read_text()
    m = re.findall(r"Injected \$([0-9.]+)\\%\$ Gaussian feature\. .{0,160}? & \$([0-9.]+)\\%\$ residual, or ([0-9.]+) of the injection\.", t)
    return m == [("17.2", "1.69", "0.098")] and abs(1.69 / 17.2 - 0.098) < 0.0005


# The 135 MeV coverage test of the hadronic spectra (2026-12-24): the three tables are rebuilt from the run's record and compared as text.
_HC_EDGES = {"eavail": ("0", "0.1", "0.2", "0.4", "0.8", "1.5", "3", "100"), "q3": ("0", "0.2", "0.4", "0.6", "0.8", "1.2", "2", "100"),
             "w": ("0", "1.1", "1.4", "1.8", "2.2", "3", "100")}
_HC_NAME = {"eavail": "$E_{\\mathrm{avail}}$", "q3": "$q_3$", "w": "$W$", "eavail_q3": "$(E_{\\mathrm{avail}},q_3)$", "eavail_w": "$(E_{\\mathrm{avail}},W)$"}
_HC_TUNES = ("ar23", "g18")


def _hc_rows(spectrum: str) -> list[dict]:
    """The spectrum's tested bins in bins.tsv. Every other bin must be one that the readout lists as empty (ValueError otherwise)."""
    L = v2rec("hcov-bins").rstrip("\n").split("\n")
    rows = [r for r in (dict(zip(L[0].split("\t"), x.split("\t"))) for x in L[1:]) if r["spectrum"] == spectrum]
    s, tested = v2rec("hcov")["spectra"][spectrum], [r for r in rows if r["state"] == "tested"]
    if (len(rows), len(tested)) != (s["bins"], s["tested"]) or s["not_evaluated"] or sorted(int(r["bin"]) for r in rows if r["state"] != "tested") != sorted(s["empty"]):
        raise ValueError(f"hadronic coverage: {spectrum} has a bin that is neither tested nor listed as empty")
    return tested


def _hc_range(obs: str, i: str) -> str:
    e = _HC_EDGES[obs]
    return f"{e[int(i)]}--{e[int(i) + 1]}"


def _hc_ratio(r: dict, t: str) -> float:
    return abs(float(r[f"{t}_bias"])) / float(r[f"{t}_sigma"])


def _hc_bias(r: dict, t: str) -> str:
    return f"${100 * float(r[f'{t}_bias']):+.1f}\\pm{100 * float(r[f'{t}_bias_se']):.1f}$"


def _hc_low(r: dict, t: str) -> bool:
    """The bin's reading at one tune, from its count and its limit; it must be the record's own."""
    low = int(r[f"{t}_covered"]) <= int(r[f"{t}_largest_low_count"])
    if low != (r[f"{t}_low"] == "yes"):
        raise ValueError("hadronic coverage: a count and its reading disagree")
    return low


def _hc_joint_table() -> str:
    d, out = v2rec("hcov"), ""
    for sp, name in _HC_NAME.items():
        rows, cols = _hc_rows(sp), []
        for t in _HC_TUNES:
            j, n = d["spectra"][sp]["tunes"][t]["joint"], sum(_hc_low(r, t) for r in rows)
            if j["low"] != (j["covered"] <= j["largest_low_count"]) or n != len(d["spectra"][sp]["tunes"][t]["low_bins"]):
                raise ValueError("hadronic coverage: the readout and the bins disagree")
            bold = lambda x, b: f"\\textbf{{{x}}}" if b else f"{x}"
            cols += [bold(j["covered"], j["low"]), f"{100 * j['target']:.1f}", str(j["largest_low_count"]),
                     f"{100 * j['chance_low_without_noise']:.2f}/{100 * j['chance_low_with_noise']:.2f}", bold(n, n > 0)]
        out += f"    {name} & {len(rows)} & " + " & ".join(cols) + " \\\\\n"
    return out


def _hc_bins_table() -> str:
    parts = []
    for sp, other in (("eavail_q3", "q3"), ("eavail_w", "w")):
        rows, out = _hc_rows(sp), ""
        low = [r for r in rows if any(_hc_low(r, t) for t in _HC_TUNES)]
        for t in _HC_TUNES:  # the caption: the lowest count and the largest |b|/sigma of each spectrum are in the table
            if min(rows, key=lambda r: int(r[f"{t}_covered"])) not in low or max(rows, key=lambda r: _hc_ratio(r, t)) not in low:
                raise ValueError("hadronic coverage: an extreme bin is not in the table")
        for r in low:
            c = [_hc_range("eavail", r["eavail_bin"]), f"{'$q_3$' if other == 'q3' else '$W$'} {_hc_range(other, r[other + '_bin'])}"]
            for t in _HC_TUNES:
                b, p = _hc_low(r, t), [f"{1e4 * float(r[f'{t}_chance_low_{w}_noise']):.1f}" for w in ("without", "with")]
                if b and p[0] != p[1]:
                    raise ValueError("hadronic coverage: P differs with the noise")
                n = r[f"{t}_covered"]
                c += [f"\\textbf{{{n}}}" if b else n, f"{100 * float(r[f'{t}_target']):.1f}", r[f"{t}_largest_low_count"], p[0] if b else "--",
                      _hc_bias(r, t), f"{_hc_ratio(r, t):.2f}"]
            out += "    " + " & ".join(c) + " \\\\\n"
        parts.append(out)
    return "    \\addlinespace[2pt]\n".join(parts)


def _hc_columns_135(sources: dict[str, str]) -> tuple[str, bool, str]:
    """App. A.4: the columns "135" of the joint table and of the table of the ten bins at 139.57 MeV, from the 135 MeV run's own record."""
    lab = "COV-135 App. A.4: the columns 135 of the joint and bin tables (hadronic-cov135-20261224/run-135)"
    n, bad, src = 0, [], sources["appD_reproducibility.tex"]
    try:
        for c in coverage139_rows._rows(src, "hadronic-coverage139-joint"):
            sp = next((k for k, v in _HC_NAME.items() if v == c[0].strip()), None)
            for t, i in zip(_HC_TUNES, (7, 13)):
                if sp:
                    j = v2rec("hcov")["spectra"][sp]["tunes"][t]["joint"]
                    n += 1
                    bad += [] if c[i].strip() == (f"\\textbf{{{j['covered']}}}" if j["low"] else str(j["covered"])) else [(sp, t)]
        rows = {("$q_3$" if sp == "eavail_q3" else "$W$", _hc_range("eavail", r["eavail_bin"]), _hc_range("q3" if sp == "eavail_q3" else "w", r["q3_bin" if sp == "eavail_q3" else "w_bin"])): r
                for sp in ("eavail_q3", "eavail_w") for r in _hc_rows(sp)}
        k = 0
        for c in coverage139_rows._rows(src, "hadronic-coverage139-bins"):
            if "Count" in "&".join(c):
                continue
            t, (o, b) = _HC_TUNES[k >= 10], c[1].split()
            r = rows[o, c[0].strip(), b]
            k, n = k + 1, n + 1
            bad += [] if c[8].strip() == (f"\\textbf{{{r[f'{t}_covered']}}}" if _hc_low(r, t) else r[f"{t}_covered"]) else [(o, c[0].strip(), b, t)]
    except (KeyError, ValueError, IndexError) as e:
        bad.append(repr(e)[:160])
    return lab, n == 30 and not bad, f"{n} cells, {len(bad)} differ {bad[:2]}"


def _hc_columns_135_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """One count moved and one mark of a low count taken away, in both tables, must fail COV-135."""
    f, caught, ok = "appD_reproducibility.tex", 0, True
    for lab, col in (("hadronic-coverage139-joint", 7), ("hadronic-coverage139-joint", 13), ("hadronic-coverage139-bins", 8)):
        a = base[f]
        i = a.index("\\midrule", a.index("\\label{tab:" + lab + "}"))
        for m in [m for m in re.finditer(r"(?m)^[^\n%]*&[^\n]*", a[i:a.index("\\bottomrule", i)]) if "textbf" in (m[0].split("&") + [""] * 14)[col]][:3]:
            c = m[0].split("&")
            for what, new in (("moved", re.sub(r"(\d+)", lambda x: str(int(x[1]) + 1), c[col], count=1)), ("no longer bold", re.sub(r"\\textbf\{(\d+)\}", r"\1", c[col]))):
                d = c[:col] + [new] + c[col + 1:]
                if _hc_columns_135({**base, f: a[:i + m.start()] + "&".join(d) + a[i + m.end():]})[1]:
                    ok = False
                    print(f"  NOT CAUGHT  COV-135: {lab}, {c[col].strip()} {what}")
                else:
                    caught += 1
    print(f"  caught      COV-135: {caught} planted changes")
    return caught, ok


def _hc_single_table() -> str:
    out = ""
    for sp in ("eavail", "q3", "w"):
        rows = _hc_rows(sp)
        if any(_hc_low(r, t) for r in rows for t in _HC_TUNES):
            raise ValueError("hadronic coverage: a single bin is within its limit")
        for t in _HC_TUNES:
            a, b = min(rows, key=lambda r: int(r[f"{t}_covered"])), max(rows, key=lambda r: _hc_ratio(r, t))
            out += (f"    {_HC_NAME[sp]} & {t.upper()} & {_hc_range(sp, a[sp + '_bin'])} & {a[f'{t}_covered']} & {100 * float(a[f'{t}_target']):.1f} & "
                    f"{a[f'{t}_largest_low_count']} & {_hc_range(sp, b[sp + '_bin'])} & {_hc_bias(b, t)} & {_hc_ratio(b, t):.2f} \\\\\n")
    return out


def _hc_two_d() -> bool:
    """Sec. 5.2: none of the joint regions in 2D; five bins each, all five at one tune and three of them at the other."""
    d = v2rec("hcov")
    for sp in ("eavail_q3", "eavail_w"):
        low = [{r["bin"] for r in _hc_rows(sp) if _hc_low(r, t)} for t in _HC_TUNES]
        a, b = sorted(low, key=len)
        if not (len(b) == 5 and len(a) == 3 and a < b and all(d["spectra"][sp]["tunes"][t]["joint"]["covered"] == 0 for t in _HC_TUNES)):
            return False
    return d["of"] == 300


def _hc_one_d() -> bool:
    """Sec. 5.2: q3's joint counts, low at both tunes, against 0.68 x 300; nothing else is low in the three single spectra."""
    j = {sp: [v2rec("hcov")["spectra"][sp]["tunes"][t]["joint"] for t in _HC_TUNES] for sp in ("eavail", "q3", "w")}
    return ([x["covered"] for x in j["q3"]] == [163, 165] and all(x["low"] and round(300 * x["target"]) == 204 for x in j["q3"])
            and not any(x["low"] for sp in ("eavail", "w") for x in j[sp])
            and not any(_hc_low(r, t) for sp in j for r in _hc_rows(sp) for t in _HC_TUNES))


def _hc_worst() -> bool:
    """App. A.4: the lowest count of all, its bin, its bias at the two tunes and that bias over the tested uncertainty."""
    rows = [r for sp in _HC_NAME for r in _hc_rows(sp)]
    n, r, t = min(((int(r[f"{t}_covered"]), r, t) for r in rows for t in _HC_TUNES), key=lambda x: x[0])
    return (n == 20 and r["spectrum"] == "eavail_q3" and (_hc_range("eavail", r["eavail_bin"]), _hc_range("q3", r["q3_bin"])) == ("0.2--0.4", "1.2--2")
            and [round(100 * float(r[f"{t}_bias"])) for t in _HC_TUNES] == [18, 23] and all(1.75 < _hc_ratio(r, t) < 2.5 for t in _HC_TUNES))


def _hc_power() -> bool:
    """App. A.4: the chance to notice 60%, for each family's largest low count at a target of 68.27%, from the binomial itself."""
    import math
    t, want = v2rec("hcov-rules"), {"the five joint tests": (183, 66), "the 20 bins of E_avail, q3 and W": (179, 47), "the 91 bins of the two pairs": (175, 30)}
    for fam, (k, p) in want.items():
        if len(re.findall(rf"^\| {re.escape(fam)} \| [^|]+ \| {k} or fewer[^|]*\| {p}% /", t, re.M)) != 1:
            return False
        if round(100 * sum(math.comb(300, i) * 0.6 ** i * 0.4 ** (300 - i) for i in range(k + 1))) != p:
            return False
    return True


def _hc_missing() -> bool:
    d = v2rec("hcov-missing")
    return d["same_events_at_135_MeV"] is True and all(f"{100 * x:.3f}" == "0.010" for x in [d["share_of_cross_section_prior"], *d["share_of_cross_section_bounds_any_tune"]])


def _hc_excess_bin() -> bool:
    """Fig. 6's caption: the outlined bin (E_avail 0.1-0.2, q3 1.2-2) at the two tunes."""
    r = [r for r in _hc_rows("eavail_q3") if (r["eavail_bin"], r["q3_bin"]) == ("1", "5")]
    return len(r) == 1 and [round(100 * float(r[0][f"{t}_bias"])) for t in _HC_TUNES] == [18, 22]


_HC_JOINT = """\
    $E_{\\mathrm{avail}}$ & 7 & 219 & 68.4 & 183 & 0.43/0.43 & 0 & 187 & 68.4 & 183 & 0.35/0.35 & 0 \\\\
    $q_3$ & 7 & \\textbf{163} & 68.0 & 182 & 0.38/0.38 & 0 & \\textbf{165} & 68.0 & 181 & 0.18/0.18 & 0 \\\\
    $W$ & 6 & 227 & 68.3 & 183 & 0.38/0.38 & 0 & 241 & 68.4 & 183 & 0.39/0.39 & 0 \\\\
    $(E_{\\mathrm{avail}},q_3)$ & 34 & \\textbf{0} & 73.6 & 199 & 0.39/0.48 & \\textbf{5} & \\textbf{0} & 73.7 & 200 & 0.61/0.74 & \\textbf{3} \\\\
    $(E_{\\mathrm{avail}},W)$ & 42 & \\textbf{0} & 73.3 & 198 & 0.45/0.72 & \\textbf{3} & \\textbf{0} & 73.4 & 199 & 0.53/0.79 & \\textbf{5} \\\\
"""
_HC_BINS = """\
    0--0.1 & $q_3$ 1.2--2 & \\textbf{78} & 67.7 & 173 & 1.5 & $+17.5\\pm0.6$ & 1.59 & \\textbf{48} & 67.7 & 173 & 1.3 & $+22.6\\pm0.6$ & 2.09 \\\\
    0.1--0.2 & $q_3$ 0.4--0.6 & \\textbf{163} & 68.0 & 174 & 1.1 & $-4.4\\pm0.3$ & 0.88 & 178 & 68.0 & 174 & -- & $-3.4\\pm0.3$ & 0.69 \\\\
    0.1--0.2 & $q_3$ 1.2--2 & \\textbf{93} & 67.7 & 173 & 2.2 & $+18.4\\pm0.6$ & 1.50 & \\textbf{60} & 67.7 & 173 & 2.4 & $+22.1\\pm0.7$ & 1.80 \\\\
    0.2--0.4 & $q_3$ 1.2--2 & \\textbf{45} & 68.0 & 174 & 1.4 & $+18.3\\pm0.5$ & 1.91 & \\textbf{20} & 68.0 & 174 & 2.3 & $+22.7\\pm0.5$ & 2.32 \\\\
    0.8--1.5 & $q_3$ 0.8--1.2 & \\textbf{153} & 68.2 & 175 & 1.8 & $+10.2\\pm0.4$ & 0.98 & 206 & 68.2 & 175 & -- & $+6.5\\pm0.4$ & 0.66 \\\\
    \\addlinespace[2pt]
    0.1--0.2 & $W$ 1.8--2.2 & \\textbf{173} & 68.1 & 174 & 1.8 & $+16.5\\pm0.7$ & 0.89 & \\textbf{172} & 68.0 & 174 & 1.5 & $+16.2\\pm0.7$ & 0.88 \\\\
    0.2--0.4 & $W$ 1.8--2.2 & \\textbf{170} & 68.1 & 175 & 2.4 & $+15.4\\pm0.6$ & 0.88 & \\textbf{173} & 68.1 & 175 & 2.1 & $+14.8\\pm0.6$ & 0.87 \\\\
    0.2--0.4 & $W$ 3--100 & \\textbf{85} & 68.3 & 175 & 1.6 & $-27.4\\pm0.3$ & 1.14 & \\textbf{85} & 68.2 & 175 & 2.3 & $-27.1\\pm0.3$ & 1.13 \\\\
    0.4--0.8 & $W$ 1.1--1.4 & 179 & 68.1 & 174 & -- & $-4.0\\pm0.3$ & 0.70 & \\textbf{172} & 68.2 & 175 & 1.8 & $-4.5\\pm0.3$ & 0.83 \\\\
    3--100 & $W$ 0--1.1 & 172 & 65.9 & 167 & -- & $-5.7\\pm1.0$ & 0.33 & \\textbf{161} & 66.1 & 168 & 1.2 & $-9.2\\pm0.9$ & 0.54 \\\\
"""
_HC_SINGLE = """\
    $E_{\\mathrm{avail}}$ & AR23 & 0.4--0.8 & 207 & 68.3 & 179 & 0.4--0.8 & $-2.5\\pm0.2$ & 0.48 \\\\
    $E_{\\mathrm{avail}}$ & G18 & 0--0.1 & 209 & 68.2 & 178 & 0.2--0.4 & $+3.9\\pm0.2$ & 0.51 \\\\
    $q_3$ & AR23 & 0--0.2 & 197 & 68.0 & 178 & 0.6--0.8 & $-1.9\\pm0.2$ & 0.41 \\\\
    $q_3$ & G18 & 0--0.2 & 205 & 68.0 & 178 & 0.6--0.8 & $-1.5\\pm0.2$ & 0.31 \\\\
    $W$ & AR23 & 3--100 & 202 & 67.8 & 177 & 0--1.1 & $-1.8\\pm0.3$ & 0.24 \\\\
    $W$ & G18 & 3--100 & 209 & 67.7 & 177 & 0--1.1 & $-1.4\\pm0.3$ & 0.19 \\\\
"""


def _k117() -> bool:
    """Sec. 2: true over reconstructed E_avail with the factor of 1.17, summed, for q3 below 1.2 GeV/c by the true and by the reconstructed q3, and for all."""
    a, d = v2rec("k117"), v2rec("k117-low")
    r = [d["selections"][k] for k in ("true q3", "reconstructed q3")] + [a]
    return (d["q3_range_gev"] == [0, 1.2] and all(x["k0_stored"] == 1.17 and x["weight"] == "w_truth" for x in r)
            and [f"{100 * (r[0]['global']['k_sum'] / 1.17 - 1):.1f}"] + [f"{100 * (x['global']['k_sum'] / 1.17 - 1):.0f}" for x in r[1:]] == ["0.4", "11", "43"])


def _k117_origin() -> bool:
    t = " ".join(v2rec("k117-readme").split())
    p = " ".join(v2rec("k117-theses").split())
    return ("**Where 1.17 comes from (looked up 2026-12-24):** we found no derivation. - MINERvA's public code sets `Eavailable_scale = 1.17`" in t
            and "an unbiasing calorimetric correction of a factor of 1.17 applied." in p and "Three samples in q3: 0–0.4, 0.4–0.8, 0.8–1.2 GeV." in p
            and "No source shows the fit, the sample, or an uncertainty." in p)


# How each graded truth is made: FD-PLAN.md, section 1, rows 1 to 5 (hybrid = the generator's cross section in each fine bin; ratio = the prior times a ratio to GENIE)
_FD_TRUTHS = {"hybrid": {"A7_nuwro", "A7_gibuu", "A7_genie_mec", "A7_genie_cv"}, "ratio": {"W1", "W2", "W3", "stage0c_gibuu", "closure_nuwro"},
              "tilt": {"q3"}, "prior": {"nominal", "A7_mnvtune"}}


def _scaling_size() -> bool:
    """What the scaling adds: 2.4% to 16% to the total uncertainty of a region, and, from the largest factor on the variance, up to 73% to a combination of cells."""
    m = v2rec("scale139")["matrices"]
    a, d = m["C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"], m["DeltaC_e"]
    r = [100 * ((a[i][i] / (a[i][i] - d[i][i])) ** 0.5 - 1) for i in range(16)]
    return len(a) == 16 and (f"{min(r):.1f}", f"{max(r):.0f}") == ("2.4", "16") and f"{100 * (2.9774 ** 0.5 - 1):.0f}" == "73"


def _ibu_other_truths() -> bool:
    """135 MeV, five iterations, one split, the reported covariance: IBU overshoots by 12% and 13% of the change where OmniFold falls short; it flags the GiBUU
    hybrid and two NuWro truths, those two by the probability alone, below 1%; OmniFold flags only the hybrid."""
    d = v2rec("prr-vf")
    i = {k.split("/")[1]: x for k, x in d["ibu"].items() if k.startswith("K5/") and k.endswith("/s991000")}
    o = {k.split("/")[1]: x for k, x in d["table"].items() if k.startswith("B0/") and k.endswith("/s991000")}
    n = ("A7_nuwro", "closure_nuwro")
    return (len(i) == len(o) == 12 and [f"{-100 * i[k]['rho']:.0f}" for k in ("A7_gibuu", "q3")] == ["12", "13"] and min(o[k]["rho"] for k in ("A7_gibuu", "q3")) > 0
            and {k for k, x in i.items() if x["grade"]["flagged"]} == {"A7_gibuu", *n} and {k for k, x in o.items() if x["grade"]["flagged"]} == {"A7_gibuu"}
            and all(0 < i[k]["grade"]["p"] < 0.01 and not i[k]["grade"]["cells_abs_z_gt_2"] for k in n))


def _ibu_on_data(s: dict[str, str]) -> bool:
    """The largest difference between the two methods in a cell, as a share of ours and in our reported standard deviations."""
    v = [abs(float(_fv(s, f"ibu16-dof-R{k:02d}"))) for k in range(16)]
    return f"{max(v):.0f}" == "21" and _fv(s, "ibu16-dsig-max") == "2.5"


_FEAT = ("pT", "pparallel", "Eavail", "q3", "W")


def _feat() -> tuple[dict, dict] | None:
    """OmniFold's and binned IBU's (fine bins, five iterations) tests with an added feature at 139.57 MeV; None unless both calculations of
    OmniFold's agree, no control failed, both methods had the same truth, and every printed ratio is its two root mean squares'."""
    a, b, i = v2rec("feat-of"), v2rec("feat-second"), v2rec("feat-ibu")
    f, g, h = a["features"], b["features"], {k: i["results"][k]["IBU5"]["5"] for k in _FEAT}
    near = lambda x, y: len(x) == len(y) and all(p is q is None or None not in (p, q) and abs(p - q) < 1e-9 for p, q in zip(x, y))  # None: an empty cell
    good = (tuple(f) == tuple(g) == _FEAT and a["limit"] == 0.2 and i["pass"] is True and i["wrong"] == [] and v2rec("feat-compare")["pass"] is True
            and all(a["checks"][k]["valid"] is True and a["checks"][k]["wrong"] == [] and near(f[k]["unfolded_over_true"], g[k]["unfolded_over_true"])
                    and abs(f[k]["ratio"] - g[k]["residual_rms"] / g[k]["feature_rms"]) < 1e-9 for k in _FEAT)
            and all(near(sum(f[k][z], []), sum(g[k][z], [])) for k in ("Eavail", "W") for z in ("residuals_eavail_q3", "residuals_eavail_W")))
    return (f, h) if good else None


def _feat_shapes() -> bool:
    """The features as bound before the run; in p_parallel, (p/5)^0.1 at 1.5 and 60 GeV/c."""
    t = v2rec("feat-rules")
    return _feat() is not None and all(t.count(x) == 1 for x in (
        "| p_T | 1 + 0.2 exp(−((p_T − 0.40)/0.10)²) |", "| E_avail | 1 + 0.3 exp(−((E_avail − 0.30)/0.15)²) |", "| q3 | 1 + 0.3 exp(−((q3 − 0.30)/0.15)²) |",
        "| W | 1 + 0.3 exp(−((W − 1.23)/0.15)²) |", "| p_parallel | (max(p_parallel, 10⁻⁶) / 5)^0.1 |")) and [
        f"{100 * ((p / 5) ** 0.1 - 1):+.0f}" for p in (1.5, 60)] == ["-11", "+28"]


def _feat_shares() -> bool:
    x = _feat()
    return x is not None and [f"{100 * x[0][k]['ratio']:.0f}" for k in _FEAT] == ["9", "2", "17", "5", "18"] and all(x[0][k]["ratio"] < 0.2 for k in _FEAT)


def _feat_elsewhere() -> bool:
    """The largest residual in a spectrum of an observable that has no feature, rounded up to a tenth of a percent."""
    x = _feat()
    if x is None:
        return False
    own = {"pT": "pT", "pparallel": "pparallel", "Eavail": "eavail", "q3": "q3", "W": "W"}
    top = max(abs(v["value"]) for k in _FEAT for s, v in x[0][k]["largest_residual"].items() if s != own[k])
    return 0.011 < top <= 0.012


def _feat_w_peak() -> bool:
    """The W bin from 1.1 to 1.4 GeV; 4.6% is the limit times the feature."""
    x = _feat()
    if x is None:
        return False
    w = x[0]["W"]
    u = [100 * (v - 1) for v in w["unfolded_over_true"][:3]]
    return w["feature_bins"] == [1] and [f"{v:.1f}" for v in (100 * w["feature_rms"], *u)] == ["23.1", "3.1", "-4.2", "2.7"] and f"{20 * w['feature_rms']:.1f}" == "4.6" and -u[1] < 20 * w["feature_rms"]


def _feat_w_cells() -> bool:
    x = _feat()
    if x is None:
        return False
    c = [[-100 * r[1] for r in y["W"]["residuals_eavail_W"]] for y in x]
    return all(len(v) == 7 for v in c) and [(f"{min(v):.1f}", f"{max(v):.1f}") for v in c] == [("2.2", "9.4"), ("1.9", "15.5")]


def _feat_five(y: dict) -> list[float]:
    """How far below the truth, in percent: E_avail 0.2 to 0.4 GeV with W 1.8-2.2, 2.2-3 and above 3 GeV, then with q3 1.2-2 and above 2 GeV/c."""
    e = y["Eavail"]
    return [-100 * v for v in (*e["residuals_eavail_W"][2][3:], *e["residuals_eavail_q3"][2][5:])]


def _feat_e_cells() -> bool:
    x, t = _feat(), v2rec("feat-ibu")["tests"]
    if x is None:
        return False
    a, b = _feat_five(x[0]), _feat_five(x[1])
    up = [100 * (t["Eavail"]["true_spectra"][s][k] / t["res005"]["true_spectra"][s][k] - 1) for s, r in (("eavail_W", range(15, 18)), ("eavail_q3", range(19, 21))) for k in r]
    return len(a) == len(b) == 5 and {f"{v:.0f}" for v in up} == {"26"} and [f"{v:.0f}" for v in (min(a), max(a), min(b), max(b))] == ["16", "19", "15", "20"]


def _feat_e_sigma() -> bool:
    """Against the reported relative uncertainty: two of the five cells beyond it, the largest 1.8 times, rounded up."""
    x, v = _feat(), v2rec("feat-sigma")["views"]
    if x is None:
        return False
    s = []
    for name, lab in (("J-Eav-W", ("eavail2/W3", "eavail2/W4", "eavail2/W5")), ("J-Eav-q3", ("eavail2/q35", "eavail2/q36"))):
        s += [100 * v[name]["sigma"][k] / v[name]["f_B"][k] for k in (v[name]["labels"].index(z) for z in lab)]
    r = [p / q for p, q in zip(_feat_five(x[0]), s)]
    return sum(z > 1 for z in r) == 2 and 1.7 < max(r) <= 1.8


def _feat_resolution() -> bool:
    a, b, t = v2rec("feat-of")["resolution"], v2rec("feat-second")["resolution"], v2rec("feat-rules")
    k = ("res005", "res010", "res030")
    m = [a[x]["residual"]["median_absolute_muon205"] for x in k]
    top = max(abs(a["res030"]["residual"]["largest"][s]["value"]) for s in ("eavail", "q3", "W"))
    return (t.count("1 + A exp(−((Δp_T − 0.10)/0.05)²), A = 0.05, 0.10, 0.30 | **nominal, unchanged** |") == 1 and all(abs(b[x]["residual"]["median_absolute_muon205"] - y) < 1e-9 for x, y in zip(k, m))
            and [f"{100 * y:.2f}" for y in m] == ["0.56", "1.12", "3.35"] and 0.047 < top <= 0.048)


def _feat_resolution_ibu() -> bool:
    return f"{100 * v2rec('feat-ibu')['results']['res030']['IBU5']['5']['median_absolute_muon205']:.2f}" == "3.33"


def _feat_resolution_mean() -> bool:
    """The plain average of the factor over the pseudo-data events (features_139.py)."""
    a = v2rec("feat-of")["resolution"]
    return [f"{100 * (a[x]['mean_factor'] - 1):.1f}" for x in ("res005", "res010", "res030")] == ["0.7", "1.4", "4.2"]


def _shapes139() -> bool:
    """The other five of the ten truths at 139.57 MeV, the ratio truths: none is flagged, with either covariance, with or without its own generator left out."""
    t = {x["name"]: x["grades"] for x in v2rec("shapes139")["truths"]}
    return set(t) == _FD_TRUTHS["ratio"] and all(
        len(v) == 4 and {x["matrix"] for x in v} == {"with", "without"} and all(len(x["z"]) == 16 and max(map(abs, x["z"])) <= 2 and x["probability"] >= 0.01 for x in v)
        for v in t.values())


def _truew() -> tuple[dict, dict]:
    d = v2rec("truew139")
    return d["for_the_note"], d["readings"]


def _truew_missing() -> bool:
    """The missing share of the change from the prior to the truth after five iterations, at truth level and, after the second step, at detector level."""
    m, b = _truew()[0]["sec_4_1_missing_fractions"], v2rec("truew139")["table"]
    five = [next(x for x in b[f"B0/{k}/s2170400"]["per_k"] if x["k"] == 5) for k in ("A7_gibuu", "q3")]
    return ([f"{100 * m[k]['rho']:.0f}" for k in ("A7_gibuu", "q3")] == [f"{100 * x['rho']:.0f}" for x in five] == ["12", "18"]
            and [f"{100 * x['rho_R2']:.0f}" for x in five] == ["4", "3"])


def _truew_iterations() -> bool:
    """6 to 50 iterations: the largest share of the root-mean-square bias removed, recomputed, is below 5% for both truths."""
    x = [_truew()[0]["sec_3_1_five_to_fifty"][k] for k in ("A7_gibuu", "q3")]
    gone = [1 - y["smallest_rms_b_6_to_50"] / y["rms_b_5"] for y in x]
    return all(0 < v < 0.05 and abs(v - y["share_removed"]) < 1e-12 for v, y in zip(gone, x)) and f"{100 * max(gone):.0f}" == "5"


def _truew_gibuu() -> bool:
    """Of the four single changes, only the missed events' true weights lower the loss, and by more than half of it."""
    n, r = _truew()
    b = r["resolution"]["A7_gibuu"]["MO"]
    return (r["TR-1"]["A7_gibuu"] == {"MU": "no effect", "MW": "no effect", "MO": "lowers the limit", "SO": "no effect"} and b["Delta"] < -b["bar"]
            and -b["Delta"] > 0.5 * b["rho_B0_50"] and n["sec_4_4_gibuu_missed_events"]["outcome"] == "lowers the limit")


def _truew_tilt() -> bool:
    """With the true weights for every event, the tilt's loss is smaller but stays above the limit."""
    n, r = _truew()
    x = n["sec_4_4_tilt_second_classifier"]
    return x["limit"] < x["rho_OP"] < r["resolution"]["q3"]["MO"]["rho_B0_50"] and r["TR-2"] == {"A7_gibuu": "step 2 carries the truth", "q3": "step 2 does not carry the truth"}


def _fd_ten() -> bool:
    """Sec. 4.1: the graded truths are the ten above and the prior twice, with either covariance; two are flagged with the uninflated one, one of them with the reported one."""
    want, listed = sorted(set().union(*_FD_TRUTHS.values())), []
    for k in ("fd-uninflated", "fd-reported"):
        d = v2rec(k)
        if sorted(x.get("name") or x["truth"] for x in d["truths"] if x["graded"]) != want:
            return False
        listed.append({x["truth"] for x in d["triggers"]["listed"]})
    return [len(_FD_TRUTHS[k]) for k in ("hybrid", "ratio", "tilt")] == [4, 5, 1] and listed == [{"q3", "A7_gibuu"}, {"A7_gibuu"}]


def _tilt_left() -> bool:
    """With every event's true weight, the missing fraction at the q3 tilt falls from 0.16 to 0.10, so part of the loss is left (Tier 3, sixteen cells)."""
    d = t3_record()
    return d is not None and _r7_tilt() and (f"{d['rho']['B0/q3']:.2f}", f"{d['rho']['OP/q3']:.2f}") == ("0.16", "0.10")


def _k167() -> bool:
    """1.67 in place of 1.17: the factor that makes the sums equal over all selected signal events, and the largest shift in the sixteen regions and in the
    205 muon bins over our uncertainty, recomputed from the shifts, the cross sections and the uncertainties with the scaling."""
    d, rows = v2rec("k167"), [x.split("\t") for x in v2rec("k167-sigma").splitlines() if x]
    if [x[0] for x in rows] != d["bins"] or d["case"] != 7 or f"{v2rec('k117')['global']['k_sum']:.2f}" != "1.67":
        return False
    z = {}
    for name, a, g, (_, u) in zip(d["bins"], d["n"]["A"], d["n"]["g"], rows, strict=True):
        z.setdefault(name.split()[0], []).append(abs(a / g) / float(u))
    return (len(z["cells16"]), len(z["M205"])) == (16, 205) and max(z["cells16"]) <= 0.05 and max(z["M205"]) <= 0.2


def _w_input() -> dict:
    """The test with an added feature in the true W, with and without W as an input: what stays missing at its peak, in percent of the truth there, and over the feature."""
    d = {k: v2rec("w-input")["readouts"][k]["2"]["bottom_line"] for k in ("5D", "4D+W-reported")}
    assert all(x["feature_mask"] == [False, True, False, False, False, False] and x["injected"] == d["5D"]["injected"] for x in d.values())
    return {k: (100 * x["residual"], x["ratio"]) for k, x in d.items()}


def _pairs_records() -> bool:
    """Records r19: the pair counts without the scaling and with Ref. [7]'s uncertainties, and the bin that makes the difference between 10 and 11."""
    d, four = v2rec("pairs"), v2rec("four")
    order = ("ibu-ref", "of-ref", "of-ibu", "ours-of", "ours-ref", "ours-ibu")
    gap = [abs(a - b) / u for a, b, u in zip(four["projection"], four["separate_2d"], four["projection_sigma"], strict=True)]
    return (list(d["with the scaling"]) == list(order)
            and [d["without the scaling"][k]["beyond_ours"] for k in order] == [[17, 2], [12, 1], [25, 7], [12, 0], [34, 6], [42, 12]]
            and [d["with the scaling"][k]["beyond_ref"] for k in order] == [[16, 5], [14, 1], [30, 8], [18, 0], [42, 6], [57, 18]]
            and gap.index(min(x for x in gap if x > 1)) == 2 * 16 + 12 and f"{gap[44]:.3f}" == "1.006" and sum(x > 1 for x in gap) == 11)


def _own139() -> bool:
    """The truths of Sec. 4 at 139.57 MeV against the uncertainties of 28 December: which truths stand out, each model's own term left out, and the printed numbers.
    The errors are those of the December records; only the uncertainties are new."""
    new = {x["name"]: x for k in ("tilt-new", "gen-new", "shapes-new") for x in v2rec(k)["truths"]}
    old = {x["name"]: x for k in ("tilt139", "gen139", "shapes139") for x in v2rec(k)["truths"]}
    if set(new) != set(old) or len(new) != 12 or any([c["mean"] for c in new[n]["cells"]] != [c["mean"] for c in old[n]["cells"]] for n in new):
        return False
    g = {(n, x["matrix"], x["left_out"]): x for n in new for x in new[n]["grades"]}
    test = {(n, m): x for (n, m, o), x in g.items() if "verdict" in x}
    if len(test) != 24 or any(len(x["z"]) != 16 or x["ndf"] != 16 or (x["verdict"] == "exceeds") != (x["probability"] < 0.01 or max(map(abs, x["z"])) > 2) for x in test.values()):
        return False
    a, b, full = test["tilt", "without"], test["tilt", "with"], g["gibuu_cv", "with", None]
    cells = {c["name"]: c["mean"] for c in new["gibuu_cv"]["cells"]}
    top = max(new["tilt"]["cells"], key=lambda c: abs(c["mean"]))
    return ({k for k, x in test.items() if x["verdict"] == "exceeds"} == {("tilt", "without"), ("gibuu_cv", "without"), ("gibuu_cv", "with")}
            and (f"{b['probability']:.2f}", f"{a['probability']:.0e}") == ("0.18", "3e-05") and max(map(abs, a["z"])) <= 2
            and top["name"] == "R15" and f"{100 * abs(top['mean']):.1f}" == "13.0" and all(abs(x["z"][15]) == max(map(abs, x["z"])) for x in (a, b)) and f"{abs(b['z'][15]):.1f}" == "1.5"
            and all([i for i, z in enumerate(test["gibuu_cv", m]["z"]) if abs(z) > 2] == [2, 6] for m in ("with", "without")) and [i for i, z in enumerate(full["z"]) if abs(z) > 2] == [2, 6]
            and (f"{100 * cells['R02']:.0f}", f"{100 * cells['R06']:.0f}", f"{full['z'][2]:.1f}", f"{full['z'][6]:.1f}") == ("36", "27", "2.5", "3.7"))


FOLD_CLAIMS = (
    ("FOLD-1 Sec. 5.1: our result does not reproduce the measured muon counts (muon-fold fold-2.json: G 8.98, Q 106, both \"doesn't fit\")", "sec5_xsec.tex",
     "Passed back through the simulated detector, our result does not reproduce the muon counts that we measured.", _fold_misfit),
    ("FOLD-3 records r20 (until 31 December 2026 in Sec. 5.1): bin by bin, 87, 36 and 2 bins for our three results (table205-others.tsv recounted), 9 expected by chance (205 x P(|z| > 2) = 9.3)", "records_r20_sec1to6_202701.tex",
     "It differs from them by more than twice the statistical uncertainty of the counts in 87 of the 205 bins (Appendix~\\ref{app:muon-comparison-details}), where chance alone would give about 9, compared with 36 for muon-only OmniFold and 2 for muon-only IBU.", lambda: ([_fold_over2("fold-others", k) for k in ("summed2Dresponse_", "separate2D_", "IBU_")] == [87, 36, 2]
              and round(205 * math.erfc(2 / math.sqrt(2))) == 9)),
    ("FOLD-50 Sec. 5.1: bin by bin, 87, 39 and 2 bins for our three results (table205-others.tsv and muon-only-20261231/pass-back-bins.tsv recounted), 9 expected by chance", "sec5_xsec.tex",
     "It differs from them by more than twice the statistical uncertainty of the counts in 87 of the 205 bins (Appendix~\\ref{app:muon-comparison-details}), where chance alone would give about 9, compared with 39 for muon-only OmniFold and 2 for muon-only IBU.",
     lambda: ([_fold_over2("fold-others", "summed2Dresponse_"), _new2d()[0], _fold_over2("fold-others", "IBU_")] == [87, 39, 2] and round(205 * math.erfc(2 / math.sqrt(2))) == 9)),
    ("FOLD-5 Sec. 5.1: the cause is not known, and no term was made for it (fold-2.json names three possible places)", "sec5_xsec.tex",
     "We do not know the cause, or whether our reported uncertainties cover it.", lambda: _fold_misfit() and v2rec("fold")["reading"]["summed"] == "method: learner, background removal or missed-event correction"),
    ("S5R-40 records r19 (until December 2026 in the note): both pion-FSI dials move [0.10,0.20) by under 1% at +-1 sigma (genie_fsi_*_xsec3d_summary.txt)", "records_r19_sec2to6_20261231.tex",
     "we varied two GENIE pion final-state-interaction parameters, for inelastic scattering and for absorption, one at a time by one standard deviation. Each moved the prediction there by less than $1\\%$.", lambda: _q2_fsi(q2_records())),
    ("FOLD-3b records r19 (until December 2026 in the note): Ref. [7]'s mean squared difference is above its limit, 1.296, with either flux integral (d-1.json: 1.616, 2.805), and 16 or 36 bins beyond 2", "records_r19_sec2to6_20261231.tex",
     "For the published result, the mean squared difference is larger than chance would give with either flux integral. This does not show that the published result fails to reproduce its own counts.", lambda: (all(_fold_ref7(k)["mean squared difference"] > FOLD_REF7_LIMIT for k in FOLD_REF7)
              and [_fold_ref7(k)["bins beyond 2 stat, of 205"] for k in FOLD_REF7] == [16, 36])),
    ("FOLD-4 records r19 (until December 2026 in the note): the median bin, 2.0% with a statistical uncertainty of 1.0% (table205.tsv)", "records_r19_sec2to6_20261231.tex",
     "In the median bin, the difference is $2.0\\%$, with a statistical uncertainty of $1.0\\%$.", lambda: (f"{_fold_median('m'):.1f}", f"{_fold_median('s'):.1f}") == ("2.0", "1.0")),
    ("S5R-9 records r19 (until December 2026 in the note): about 70% of the deficit at 0.55 <= pT < 1.25 GeV/c; the prior above the data below 0.15 GeV/c (B3-2b's pt_profile record)", "records_r19_sec2to6_20261231.tex",
     "About $70\\%$ of the deficit lies at $0.55\\le p_T<\\SI{1.25}{GeV/c}$, from the peak of the $p_T$ spectrum upward, while below $p_T=\\SI{0.15}{GeV/c}$ the prediction exceeds the data.", lambda: _ptp_deficit(cite_records()["ptp"])),
    ("K167-1 Sec. 2: the factor that would make the sums equal, and 1.67 tested in place of 1.17 (k-check-v2.json.txt; factor167's RESULT.json, recomputed)", "sec2_datasets.tex",
     "Without the $q_3$ cut, making the reconstructed total equal the true total would take a factor of about 1.67 instead of 1.17. We tested 1.67 in place of 1.17 in both data and simulation. None of our sixteen regions changed by more than 0.05 of its uncertainty, and none of the 205 muon bins by more than 0.2.", _k167),
    ("W-IN-1 Sec. 2: what W as an input adds in a simulated test (w-readout-20261226/report.json.txt)", "sec2_datasets.tex",
     "In a simulated test with an injected feature in the true $W$, made with \\SI{135}{MeV} subtracted for each charged pion, this helps: the unfolded $W$ spectrum stays about $4\\%$ below the truth at the peak of the feature, compared with about $7\\%$ without $W$ as an input.", lambda: [f"{_w_input()[k][0]:.0f}" for k in ("5D", "4D+W-reported")] == ["4", "7"]),
    ("W-IN-2 records r19: the same test with more digits, and what is left of the feature (the same file)", "records_r19_sec2to6_20261231.tex",
     "The unfolded spectrum stays $4.2\\%$ below the truth there with $W$ and $6.9\\%$ without. The part that is left is 0.180 and 0.300 of the feature, so this test fails without $W$.", lambda: [(f"{a:.1f}", f"{b:.3f}") for a, b in _w_input().values()] == [("4.2", "0.180"), ("6.9", "0.300")]),
    ("MIG-1 Sec. 2: the share of the signal reconstructed where it comes from, in the regions and in the fine bins (bin_migration_139.json)", "sec2_datasets.tex",
     "In simulation, about $68\\%$ of the selected signal in these regions is reconstructed in the region it comes from. In the fine bins of Sec.~\\ref{sec:higher-dimensional-closure}, taken in all five observables at once, it is about $13\\%$.", lambda: [f"{100 * v2rec('migration')['grids'][k]['in_regions']['stability']['overall']:.0f}" for k in ("regions", "fine")] == ["68", "13"]),
    ("PAIRS-R records r19: the pairs with the other uncertainties, and the bin between 10 and 11 (pairs.json.txt, four-results.json)", "records_r19_sec2to6_20261231.tex",
     "One bin makes the difference between 10 and 11, $0.15\\leq p_T<0.25~\\mathrm{GeV}/c$ and $10\\leq p_\\parallel<15~\\mathrm{GeV}/c$. Its difference went from 0.999 to 1.006 times our uncertainty.", _pairs_records),
    ("FOLD-6 records r20 (until 31 December 2026 in App. A.4): how the comparison is made, and its uncertainties (table205.log and T1-RULES.md)", "records_r20_sec1to6_202701.tex",
     "For this we gave the selected simulated events the weights of our result and compared their sum with the counts after background subtraction, in the 205 reconstructed bins with the same edges as the reported ones. The uncertainties are the statistical ones of the data and the simulation.",
     lambda: v2rec("fold")["controls"]["8 event weights give the summed result, scale included"][0] is True and len(_fold_bins("fold-table")) == 205),
    ("FOLD-7 App. A.4: the table of the three muon results: 9.0, 9.4, 3.4 and 0.5, and 97, 87, 39 and 2 bins (fold-2.json and muon-only-20261231/pass-back.json.txt, recomputed from the tables)",
     "appD_reproducibility.tex", "Our result & event by event & $9.0$ & $97$ \\\\ Our result & bin by bin & $9.4$ & $87$ \\\\ Muon-only OmniFold & bin by bin & $3.4$ & $39$ \\\\ Muon-only IBU & bin by bin & $0.5$ & $2$ \\\\",
     lambda: ([f"{g:.1f}" for g in (_fold_g(FOLD_OWN), _fold_g("summed"), _new2d()[1], _fold_g("IBU"))] == ["9.0", "9.4", "3.4", "0.5"]
              and [_fold_over2("fold-table"), _fold_over2("fold-others", "summed2Dresponse_"), _new2d()[0], _fold_over2("fold-others", "IBU_")] == [97, 87, 39, 2])),
    ("FOLD-8 App. A.4: the limit of 2, fixed in advance (T1-RULES.md, the rules the run names)", "appD_reproducibility.tex",
     "We had set 2 in advance as the value from which a result does not fit.", lambda: _fold_limit() == 2 and _new2d()[1] > 2 > _fold_g("IBU")),
    ("FOLD-9 App. A.4: the smooth part (fold-2.json T1e: Q 106 doesn't fit; muon-only-20261231/pass-back.json.txt: Q 11.9 fits, alpha_s 0.897 +- 0.092)", "appD_reproducibility.tex",
     "Part of our result's mismatch changes smoothly across the bins, and for muon-only OmniFold we see no clear mismatch of this kind. At least half of the smooth part of the difference between these two results goes with our result's mismatch.",
     lambda: ([v2rec("fold")["T1e, smooth patterns"]["Q"][FOLD_OWN]["reads"], v2rec("new2d")["new"]["smooth part Q"]["reads"]] == ["doesn't fit", "fits"] and _new2d_half())),
    ("FOLD-51 App. A.5: 27 bins with 2% of the counts beyond the reported uncertainty, 13 of them at 40-60 GeV/c (table205.tsv recounted; fold-2.json, muon-only-20261231/pass-back.json.txt)",
     "appD_reproducibility.tex", "In 27 bins, with $2\\%$ of the counts, our result's mismatch is larger than the total uncertainty that we report for the true bin with the same edges. Of these, 13 lie at $40\\le p_\\parallel<\\SI{60}{GeV/c}$, where the counts are $15.6\\%$ above those from our result and $14.5\\%$ above those from muon-only OmniFold.",
     lambda: (len(_fold_large()) == 27 and sum((b["lo"], b["hi"]) == (40, 60) for b in _fold_large()) == 13
              and f"{100 * sum(b['n'] for b in _fold_large()) / sum(b['n'] for b in _fold_bins('fold-table')):.0f}" == "2"
              and (f"{_fold_4060(FOLD_OWN):.1f}", f"{_new2d()[2]:.1f}") == ("15.6", "14.5"))),
    ("FOLD-10 records r20 (until 31 December 2026 in App. A.4): 27 bins with 2% of the counts beyond the reported uncertainty, 13 of them at 40-60 GeV/c (table205.tsv recounted; fold-2.json)",
     "records_r20_sec1to6_202701.tex", "In 27 bins, with $2\\%$ of the counts, our result's mismatch is larger than the total uncertainty that we report for the true bin with the same edges. Of these, 13 lie at $40\\le p_\\parallel<\\SI{60}{GeV/c}$, where the counts are $15.6\\%$ above those from our result and $14.8\\%$ above those from muon-only OmniFold.",
     lambda: (len(_fold_large()) == 27 and sum((b["lo"], b["hi"]) == (40, 60) for b in _fold_large()) == 13
              and f"{100 * sum(b['n'] for b in _fold_large()) / sum(b['n'] for b in _fold_bins('fold-table')):.0f}" == "2"
              and (f"{_fold_4060(FOLD_OWN):.1f}", f"{_fold_4060('separate 2D'):.1f}") == ("15.6", "14.8"))),
    ("FOLD-11 App. A.4: what the comparison does not test (T1-RESULT.md; the words are tier3-design's)", "appD_reproducibility.tex",
     "This comparison does not test the reported uncertainties. Events move between bins, so a mismatch in a reconstructed bin is not the error of the true bin "
     "with the same edges. The unfolding and the way back also use the same flux, detector simulation, and background, so errors in these need not show up as a mismatch.",
     _fold_misfit),
    ("FOLD-12 App. A.4: where the cause may lie (fold-2.json's reading; T1-RESULT.md on the hadron response)", "appD_reproducibility.tex",
     "The cause may lie in the unfolding itself (its classifiers, the number of iterations, or the correction for missed events), in the simulated "
     "hadron response, or in something that we have not varied.",
     lambda: v2rec("fold")["reading"]["summed"] == "method: learner, background removal or missed-event correction" and _clean_no_cause()),
    ("FOLD-13 Sec. 6, first paragraph: the misfit stays in the conclusions", "sec6_conclusions.tex",
     "If the five-observable result and the simulated detector are right, passing it back through that detector should give back the muon counts we measured. It does not: the mismatch is larger than the statistical uncertainties allow. Muon-only IBU, fitted to the same muon counts, does reproduce them, and we do not know why our result does not (Sec.~\\ref{sec:results-refold}).", lambda: _fold_misfit() and _fold_g("IBU") < _fold_limit()),
    ("FOLD-14 Sec. 6, second paragraph: what small differences in the muon spectra do not show", "sec6_conclusions.tex",
     "Small differences in the muon spectra should not be read as evidence for or against a model.", _fold_misfit),
    ("FOLD-18 App. A.4: the sixteen cells and the spectra are not reproduced; the five cells (fold-hadronic read-1.json, recounted from its rows)", "appD_reproducibility.tex",
     "We made the same comparison in the sixteen regions and in the hadronic spectra, with limits fixed in advance (Table~\\ref{tab:refold-hadronic}). Our result does not reproduce the counts in any of them. In two of the sixteen regions, at high $p_T$ and low $p_\\parallel$ with $E_{\\mathrm{avail}}>0.8~\\mathrm{GeV}$ and $W<1.8~\\mathrm{GeV}$, the difference is larger than the reported uncertainty. In three more, all at low $p_T$ with $E_{\\mathrm{avail}}>0.8~\\mathrm{GeV}$, it is larger than half of it.",
     lambda: _hf_cells() and _hf_no_fit()),
    ("FOLD-19 App. A.4: the table of the misfits in the cells and the spectra, each number of the largest one in its own bin (read-1.json)", "appD_reproducibility.tex",
     "Sixteen regions & 16 & 2774 & 3 & 2 & $+14.7$ & 0.7 & 13.5 & R11 \\\\ $(E_{\\mathrm{avail}},W)$ & 41 & 10790 & 12 & 2 & $+16.8$ & 0.9 & 25.0 & $E_{\\mathrm{avail}}$ 1.5--3, $W$ 1.4--1.8 \\\\ $E_{\\mathrm{avail}}$ & 7 & 1224 & 1 & 0 & $+4.4$ & 0.2 & 7.2 & above 3 \\\\ $q_3$ & 7 & 462 & 0 & 0 & $-3.7$ & 0.7 & 8.2 & below 0.2 \\\\ $W$ & 6 & 1019 & 0 & 0 & $+3.1$ & 0.1 & 7.7 & 1.1--1.4 \\\\",
     lambda: _hf_no_fit() and _hf_spectra() and _hf_table() == HF_TABLE),
    ("FOLD-20 App. A.4: the share of the counts in the two bins beyond the reported uncertainty, and the possible causes (read-1.json, recounted)", "appD_reproducibility.tex",
     "The two bins of $(E_{\\mathrm{avail}},W)$ in which the difference is larger than the reported uncertainty hold $3.7\\%$ of the counts. The possible causes are the same as for "
     "the muon counts.",
     lambda: _hf_spectra() and f"{_hf('E_avail x W')['share']:.1f}" == "3.7"),
    ("FOLD-37 Sec. 5.2: what the two tests on the cause showed (fold-cleaning read-f-1.json; fold-response recalc-t1g-1.txt)", "sec5_xsec.tex",
     "The background step explains less than $1\\%$ of the mismatch, although this does not test the simulated background itself. By this estimate, the response changes explain less than half of it, as measured by $\\chi^2$, in the muon bins, the sixteen regions, and $(E_{\\mathrm{avail}},W)$.", lambda: _clean_no_cause() and _response_below_half()),
    ("FOLD-45 Sec. 5.2: how the two tests on the cause were made (T1f-RULES.md; T1g-RULES.md)", "sec5_xsec.tex",
     "To test two possible causes of this mismatch, we first compared the step that removes the background with a plain subtraction of the same simulated background. We then changed the simulated detector response to protons, mesons, electromagnetic showers, and other deposits, one at a time, by one standard deviation, and unfolded the data again. From these runs we estimated, after seeing the results, what changes of up to twice that size in all four together would do, assuming their effects add up.", lambda: _clean_no_cause() and _response_below_half()),
    ("FOLD-44 App. A.4: points to the two tests on the cause", "appD_reproducibility.tex",
     "The possible causes are the same as for the muon counts. Section~\\ref{sec:refold-causes} describes our tests of two of them. The sixteen regions also divide the muon variables, so their mismatch can include the one in the muon counts.", lambda: _clean_no_cause() and _response_below_half()),
    ("FOLD-46 Sec. 5.2: the sixteen-region 5D IBU passed back, bins of the spectra (fold-ibu-20261224/at-139/b-1.json.txt, recounted)", "sec5_xsec.tex",
     "Passed back in the same way, the sixteen-region 5D IBU misses the counts by more than the reported uncertainty of our result in 11 of the 61 bins of these spectra, against 2 for our result", lambda: _ibu_back139("counts")),
    ("FOLD-47 Sec. 5.3: the sixteen-region 5D IBU passed back: two regions, both others than our two", "sec5_xsec.tex",
     "The sixteen-region 5D IBU, passed back in the same way, also differs from the counts by more than our reported uncertainty, in two other regions. Both were fitted to these data, so this does not show which is closer to the truth.", lambda: _ibu_back139("regions")),
    ("FOLD-48 App. A.4: the condition of three statistical uncertainties changes no count", "appD_reproducibility.tex",
     "In this comparison, a difference counts as larger than the reported uncertainty, or than half of it, only if it is also larger than three times the statistical uncertainty. This condition changes none of the counts, for our result or for IBU.", lambda: _ibu_back139("counts")),
    ("FOLD-49a records: the sixteen-region 5D IBU passed back, paragraph 1", "records_r19_sec2to6_20261231.tex",
     "This is the comparison of Secs.~\\ref{sec:part-higher-dimensional} and~\\ref{sec:part-illustrative-multidimensional} at \\SI{139.57}{MeV}. A region or bin counts as missed if the difference from the measured counts is larger than the reported uncertainty of our result and also larger than three times the statistical uncertainty. The second condition changes none of the counts. One bin of $(E_{\\mathrm{avail}},W)$ has fewer than 1000 counts and is left out.", lambda: _ibu_back139("all")),
    ("FOLD-49b records: the sixteen-region 5D IBU passed back, paragraph 2", "records_r19_sec2to6_20261231.tex",
     "The IBU misses 2 of the sixteen regions, R03 and R07. Our result misses 2 others, R10 and R11. In all four, the measured counts are above both results. In the order R03, R07, R10, and R11, they are above the IBU by $15.7\\%$, $13.8\\%$, $7.3\\%$, and $10.3\\%$, and above our result by $12.2\\%$, $8.3\\%$, $11.4\\%$, and $14.7\\%$. The reported uncertainties are $13.2\\%$, $9.7\\%$, $9.2\\%$, and $13.5\\%$.", lambda: _ibu_back139("all")),
    ("FOLD-49c records: the sixteen-region 5D IBU passed back, paragraph 3", "records_r19_sec2to6_20261231.tex",
     "Of the 61 bins of the spectra, the IBU misses 11: 5 of $(E_{\\mathrm{avail}},W)$, 4 of $E_{\\mathrm{avail}}$, 1 of $q_3$, and 1 of $W$. Our result misses 2, both of $(E_{\\mathrm{avail}},W)$: $1.5<E_{\\mathrm{avail}}<3~\\mathrm{GeV}$ with $W>3~\\mathrm{GeV}$, and $E_{\\mathrm{avail}}>3~\\mathrm{GeV}$ with $2.2<W<3~\\mathrm{GeV}$. The IBU misses these two as well. One miss can count twice, because the spectra of $E_{\\mathrm{avail}}$ and $W$ are sums of the bins of $(E_{\\mathrm{avail}},W)$. Without the scaling of the uncertainties, the same regions and bins are missed.", lambda: _ibu_back139("all")),
    ("FOLD-49d records: the sixteen-region 5D IBU passed back, paragraph 4", "records_r19_sec2to6_20261231.tex",
     "Some are close to the limit. The IBU misses $0.1<E_{\\mathrm{avail}}<0.2~\\mathrm{GeV}$ with a difference of $6.89\\%$ against an uncertainty of $6.87\\%$, and does not miss $W<1.1~\\mathrm{GeV}$ with $9.61\\%$ against $9.71\\%$. Without the scaling, our result does not miss R03, with $12.18\\%$ against $12.40\\%$.", lambda: _ibu_back139("all")),
    ("FOLD-49e records: the sixteen-region 5D IBU passed back, paragraph 5", "records_r19_sec2to6_20261231.tex",
     "We also passed 1000 sets of made-up counts, drawn from our result, through the same steps. They contain none of the mismatch that our result has with the measured counts. In at least $95\\%$ of the sets, the IBU misses no region and 6 bins. The 11 bins are more than that, also without the two that both results miss. This is only a hint. It names no cause, and another truth could give more. With counts drawn from the prior, the IBU misses none.", lambda: _ibu_back139("all")),
    ("FOLD-49f records: the sixteen-region 5D IBU passed back, paragraph 6", "records_r19_sec2to6_20261231.tex",
     "Both results were fitted to the measured counts, so the comparison does not show which is closer to the truth. The IBU of the \\SI{135}{MeV} version also misses 2 regions and 11 bins. Both versions use the same data, so this confirms nothing.", lambda: _ibu_back139("all")),
    ("FOLD-38 Sec. 4.4: both methods fail the joint test of the muon momenta alone (App. A.5; the words are tier3-design's)", "sec4_closure.tex",
     "At both held-out tunes, both joint regions contain the truth too rarely, and the test cannot rank the two methods (Appendix~\\ref{app:closure-checks}).", _ibu_joint_fails),
    ("FOLD-43 records r20 (until 31 December 2026 in App. A.5): whose IBU it is (Joseph, 2026-12-24; the words are tier3-design's)", "records_r20_sec1to6_202701.tex",
     "This IBU is our own unfolding, not MINERvA's published result, and the rest of its covariance is built the same way.", _ibu_joint_fails),
    ("IBU-5D-BINS Sec. 3.1.1: the sixteen-region 5D IBU has two true bins in each observable (H2_EDGES, used by ref_g1.py)", "sec3_strategy.tex",
     "For the sixteen regions, binned IBU has two true bins in each of the five observables,", _ibu5d_two_bins),
    ("FOLD-39 records r20 (until 31 December 2026 in Sec. 6): the binned IBU fails a similar test, and what was not tested (the words are tier3-design's)", "records_r20_sec1to6_202701.tex",
     "Muon-only IBU fails a similar test (Appendix~\\ref{sec:muon-cross-section-validation}). We have not tested the coverage of the sixteen-region 5D IBU.", _ibu_joint_fails),
    ("FOLD-40 App. A.4: what the columns of the table with the sixteen cells and the spectra mean", "appD_reproducibility.tex",
     "$\\sigma$ is the uncertainty that we report for the true bin with the same edges. The largest difference is given in percent of our result, positive where the counts "
     "are above it, with its statistical uncertainty and $\\sigma$. The last column gives $E_{\\mathrm{avail}}$ and $W$ in GeV and $q_3$ in GeV/$c$.",
     lambda: _hf_table() == HF_TABLE),
    ("FOLD-41 App. A.4: the headings of the muon table", "appD_reproducibility.tex",
     "Result & Passed through & Mean squared & Bins that differ by more than \\\\ & & difference & twice the statistical uncertainty \\\\", _fold_misfit),
    ("FOLD-42 App. A.4: the headings of the table with the sixteen cells and the spectra", "appD_reproducibility.tex",
     "\\multicolumn{2}{c}{Bins that differ by} & \\multicolumn{4}{c}{Largest difference [\\%]} \\\\ \\cmidrule(lr){4-5}\\cmidrule(l){6-9} Compared in & Bins & "
     "$\\chi^2$ & $\\sigma/2$ to $\\sigma$ & over $\\sigma$ & & stat. & $\\sigma$ & where \\\\", lambda: _hf_table() == HF_TABLE),
    ("FOLD-21 Sec. 5.3: the misfit in the sixteen cells, and the five cells it matters for (read-1.json)", "sec5_xsec.tex",
     "\\phantomsection\\label{sec:sixteen-cell-refold}Passed back through the simulated detector, the sixteen-region result differs from the measured counts by up to $15\\%$. This mismatch is more than the reported uncertainty in two regions, and more than half of it in three others (Table~\\ref{tab:sixteen-cell-cross-sections}). These are five of the seven regions with high $E_{\\mathrm{avail}}$. The cause may lie in the unfolding, in the simulation, or in both. Each would affect the cross sections differently, so we cannot say how large an error the mismatch implies (Sec.~\\ref{sec:refold-causes}).",
     lambda: _hf_cells() and _hf("sixteen")["top"][0] == "R11" and _hf_is("sixteen", "R11", "14.7") and math.ceil(abs(_hf("sixteen")["top"][1])) == 15),
    ("FOLD-22 Sec. 5.2: the misfit in the spectra (read-1.json)", "sec5_xsec.tex",
     "\\phantomsection\\label{sec:hadronic-refold}Passed back through the simulated detector, the five-observable result does not reproduce the "
     "measured counts in $E_{\\mathrm{avail}}$, $q_3$, $W$, and $(E_{\\mathrm{avail}},W)$ within the statistical uncertainties "
     "(Appendix~\\ref{app:muon-comparison-details}). The largest difference is $16.8\\%$, in $(E_{\\mathrm{avail}},W)$, where one bin with fewer than 1000 counts is left out. In two bins of "
     "$(E_{\\mathrm{avail}},W)$, it is more than the reported uncertainty, and in 12 more it is more than half of it. In one bin of "
     "$E_{\\mathrm{avail}}$, the difference is more than half of the reported uncertainty. In every bin of $q_3$ and of $W$, it is less than half.",
     lambda: _hf_no_fit() and _hf_spectra() and _hf_is("E_avail x W", HF_BINS["top"], "16.8") and _hf("E_avail x W")["top"][0] == HF_BINS["top"]
     and len(_hf("E_avail x W")["left"]) == 1),
    ("FOLD-23 Sec. 6, second paragraph: the cells and the spectra (read-1.json)", "sec6_conclusions.tex",
     "The mismatch is larger than our reported uncertainty in two of the sixteen regions and in two bins of the $(E_{\\mathrm{avail}},W)$ spectrum. It is larger than half of that uncertainty in three more regions, in 12 more bins of the $(E_{\\mathrm{avail}},W)$ spectrum, and in one of the $E_{\\mathrm{avail}}$ spectrum.", lambda: _hf_cells() and _hf_spectra()),
    ("FOLD-24 Sec. 6, second paragraph: the five cells", "sec6_conclusions.tex",
     "In these five regions, which Table~\\ref{tab:sixteen-cell-cross-sections} marks, neither should a difference that is no larger than the mismatch (Sec.~\\ref{sec:sixteen-cell-refold}).", _hf_cells),
    ("FOLD-35 App. A.4: a small value does not show which result is closer to the truth, since all three were fitted to these counts", "appD_reproducibility.tex",
     "All three were fitted to these counts, so a good fit does not show that a result is right.", _fold_misfit),
    ("FOLD-36 App. A.4: one bin of the (E_avail, W) spectrum is left out (read-1.json)", "appD_reproducibility.tex",
     "In $(E_{\\mathrm{avail}},W)$, one bin with fewer than 1000 counts is left out.", lambda: len(_hf("E_avail x W")["left"]) == 1 and not any(_hf(k)["left"] for k in HF_SETS if k != "E_avail x W")),
    ("FOLD-27 Sec. 5.3, table of the sixteen cells: the caption names the five cells", "sec5_xsec.tex",
     "Our result misses the measured counts by more than the uncertainty given here in the regions marked $\\dagger$, and by more than half of it in those marked $\\ast$ (Sec.~\\ref{sec:sixteen-cell-refold}). In these regions, even a correct prediction could therefore differ from our result by as much as this mismatch.",
     _hf_cells),
    ("FOLD-28 Sec. 5.3: what the mismatch could mean for the joint tests of the 135 MeV version", "sec5_xsec.tex",
     "Our result, in the \\SI{139.57}{MeV} version, does not reproduce the measured counts (Sec.~\\ref{sec:hadronic-refold}). "
     "We did not run this check on the \\SI{135}{MeV} version that these tests use. If it has the same mismatch, the cause could have contributed to the rejections. "
     "We also do not know how often these tests would reject a correct prediction on real data.",
     _hf_no_fit),
    ("FOLD-29 records r19, the shares: the two bins beyond the reported uncertainty, and the region as a whole, 2.2% (read-1.json, summed)", "records_r19_sec2to6_20261231.tex",
     "This region contains the two bins of $(E_{\\mathrm{avail}},W)$ in which our result misses the measured counts by more than the reported "
     "uncertainty, in opposite directions (Sec.~\\ref{sec:hadronic-refold}). Summed over the region, the counts are $2.2\\%$ above our result.",
     _hf_region),
    ("FOLD-30 records r19 (until 29 December 2026 in Sec. 5.3): in the region R07 both differences are smaller than the misfit, and MEC moves GENIE farther there (fived16_combined_values.json; read-1.json)", "records_r19_sec2to6_20261231.tex",
     "In one of these $4$, both differences are smaller than our result's mismatch with the measured counts (see below), so it says nothing about the MEC contribution.", _hf_mec),
    ("FOLD-31 Sec. 6, first sentences: the checks show where it falls short", "sec6_conclusions.tex",
     "Our checks also show where the method still falls short (Secs.~\\ref{sec:closure-tests}, \\ref{sec:results-refold}, and~\\ref{sec:sixteen-cell-refold}).",
     _hf_no_fit),
    ("FOLD-32 App. A.1: the deposited event weights do not reproduce the measured counts", "records_r21_202701.tex",
     "Passed through the simulated detector, they do not reproduce the measured counts (Secs.~\\ref{sec:results-refold} "
     "and~\\ref{sec:sixteen-cell-refold}).",
     _hf_no_fit),
    ("BIAS-1 Sec. 4.2, table: the bins beyond twice the uncertainty for five truths (139.57 MeV, result-scaled.txt, second count)", "sec4_closure.tex",
     "Tune~v1 & $0/42$ & $0/34$ \\\\ GENIE without MEC & $0/42$ & $1/34$ \\\\ GENIE with MEC & $0/42$ & $0/34$ \\\\ NuWro & $6/42$ & $2/34$ \\\\ GiBUU hybrid & $6/42$ & $6/34$ \\\\", _bias_counts),
    ("BIAS-2 Sec. 4.2: the largest errors in (E_avail, W), and what they mean there (139.57 MeV, result-scaled.txt)", "sec4_closure.tex",
     "For NuWro and the GiBUU hybrid, the largest errors in $(E_{\\mathrm{avail}},W)$ occur at $E_{\\mathrm{avail}}<0.4~\\mathrm{GeV}$ and $W>3~\\mathrm{GeV}$. In these bins, the unfolding recovers only a third to a half of the true cross section, so agreement with the prior there says little.", _bias_worst),
    ("BIAS-3 records r20 (until 31 December 2026 in Sec. 5.2): the three single spectra (second-1.txt, P-Eav, P-q3, P-W)", "records_r20_sec1to6_202701.tex",
     "$q_3$, and $W$ alone, the error is at most about $1.2$ times the uncertainty for both generators.", _bias_single),
    ("BIAS-3b records r20 (until 31 December 2026 in Sec. 5.2): four more of the ten truths, and which (second-1.txt, second count)", "records_r20_sec1to6_202701.tex",
     "By the same count, the error is more than twice the uncertainty in one to seven bins of the two-dimensional spectra for four more of the ten closure-test truths of Sec.~\\ref{sec:particle-level-simulations}: GENIE without MEC, the tilt in momentum transfer, and the two that change $E_{\\mathrm{avail}}$ alone, toward NuWro and toward GiBUU.", _bias_four_more),
    ("BIAS-10 Sec. 5.2: binned IBU with five iterations, about the same size, and ours larger in (E_avail, q3) (ibu-2d.json.txt)", "sec4_closure.tex",
     "Their overall errors are about the same size, although ours is $7\\%$ to $20\\%$ larger in $(E_{\\mathrm{avail}},q_3)$, relative to the truth.", _ibu2_same),
    ("BIAS-11 records r20 (until 31 December 2026 in Sec. 5.2): the bins that binned IBU misses as well (ibu-2d.json.txt, second-1.txt)", "records_r20_sec1to6_202701.tex",
     "It also misses $17$ of the $20$ bins counted above for NuWro and the GiBUU hybrid by more than twice our uncertainty", _ibu2_shared),
    ("BIAS-12 Sec. 5.2: binned IBU in the worst region (ibu-2d.json.txt)", "sec4_closure.tex",
     "At little available energy and high $W$, it too finds only a third to a half of the true cross section.", _ibu2_worst),
    ("BIAS-13 Sec. 5.2: binned IBU with 20 to 50 iterations (ibu-2d.json.txt)", "sec4_closure.tex",
     "With $20$ to $50$, IBU's error can be up to about a quarter smaller than ours, or larger, depending on the truth and on how the error is counted.", _ibu2_many),
    ("BIAS-14 records r20 (until 31 December 2026 in Sec. 5.2): the comparison does not excuse our bias (second-1.txt, second count)", "records_r20_sec1to6_202701.tex",
     "None of this makes our bias smaller, and our uncertainty does not cover it in the bins counted above.", _bias_counts),
    ("BIAS-15 Records: the ratios with three, four, five and ten iterations, and without the largest bins (ibu-2d.json.txt)", "records_r13_sec5.tex",
     "For the four generators, the ratio is 0.92 to 1.08 in $(E_{\\mathrm{avail}},W)$ and 0.97 to 1.20 in $(E_{\\mathrm{avail}},q_3)$ with five iterations each. With three, four and ten iterations of binned IBU, against our five, the reading is the same (0.84 to 1.14 and 0.85 to 1.21). Without the bin that is largest for us and the one that is largest for binned IBU, both left out for both methods, one ratio lies just above the limit: 1.253, for the GiBUU hybrid in $(E_{\\mathrm{avail}},q_3)$, counted relative to the unfolded value. No reading depended on it. The main text counts the bins in which our error, relative to the unfolded value, is more than twice our uncertainty. By the same measure, binned IBU with five iterations misses all six of them in $(E_{\\mathrm{avail}},W)$ for NuWro and all six for the GiBUU hybrid, and in $(E_{\\mathrm{avail}},q_3)$ both for NuWro, but only three of six for the GiBUU hybrid. Binned IBU also misses three bins by as much that we do not: two for the GiBUU hybrid in $(E_{\\mathrm{avail}},W)$ and one in $(E_{\\mathrm{avail}},q_3)$.", _ibu2_records),
    ("BIAS-16 Records: the ratios with 20, 30 and 50 iterations (ibu-2d.json.txt)", "records_r13_sec5.tex",
     "Relative to the unfolded value, the ratio for NuWro is 1.22, 1.28 and 1.31 in $(E_{\\mathrm{avail}},W)$ after 20, 30 and 50 iterations of binned IBU, and 1.26, 1.28 and 1.29 in $(E_{\\mathrm{avail}},q_3)$. For the GiBUU hybrid in $(E_{\\mathrm{avail}},W)$, it is 1.18, 1.26 and 1.03. Relative to the truth, no ratio is above 1.25. For both GENIE truths, binned IBU gets worse and has the larger error relative to the unfolded value; for GENIE without MEC, the ratio falls to between 0.67 and 0.75 after 50 iterations; for the GiBUU hybrid in $(E_{\\mathrm{avail}},q_3)$, counted relative to the unfolded value, it falls to 0.55.", _ibu2_records_many),
    ("BIAS-4 records r20 (until 31 December 2026 in App. A.3): the count fixed beforehand (second-1.txt, first count)", "records_r20_sec1to6_202701.tex",
     "More than twice the uncertainty is then reached in $0$ bins of $(E_{\\mathrm{avail}},W)$ for NuWro and $2$ for the GiBUU hybrid, and in $2$ and $6$ bins of $(E_{\\mathrm{avail}},q_3)$.", _bias_declared),
    ("BIAS-5 Sec. 4.2: the bins found hold at most 5% of the cross section (139.57 MeV, result-scaled.txt)", "sec4_closure.tex",
     "For each truth, these bins account for at most $5\\%$ of the true cross section in each spectrum.", _bias_share5),
    ("BIAS-6 records r20 (until 31 December 2026 in App. A.3): three shares shifted by the unfolding (share-below08-1.txt, mark-bins-1.txt)", "records_r20_sec1to6_202701.tex",
     "the unfolding also shifts three shares of the cross section by more than their uncertainty: by $1.7$ times for $E_{\\mathrm{avail}}<0.8~\\mathrm{GeV}$ (a test that we added after seeing the results), and, at $E_{\\mathrm{avail}}<0.4~\\mathrm{GeV}$, by $2.2$ times for $0.4\\leq q_3<0.6~\\mathrm{GeV}/c$ and $1.1$ times for $0.6\\leq q_3<1.2~\\mathrm{GeV}/c$.", _bias_shares),
    ("BIAS-7 Figs. 6 and 7, App. A.3: the outlined bins (marks.json, second-1.txt, the figures' record)", "sec5_xsec.tex",
     "In two simulation tests, the outlined bins came out too low by more than twice our uncertainty, so they should not be used to exclude a larger cross section.", _bias_outlined),
    ("BIAS-7b Fig. 6: the outlined bin in panel (a)", "sec5_xsec.tex",
     "The outlined bin came out far too low in some simulation tests and too high in others, so it should not be used to exclude a larger or a smaller cross section.", _bias_outlined),
    ("BIAS-7c records r20 (until 31 December 2026 in App. A.3): the rule for the outlines", "records_r20_sec1to6_202701.tex",
     "The outlines in Figs.~\\ref{fig:q3excess} and~\\ref{fig:eavailWexcess} use this count. We chose their rule after seeing the results as well, and by the count fixed beforehand no bin would be outlined.", _bias_first_none),
    ("BIAS-8 records (Sec. 4 until 28 December 2026): what the change of the pion mass does to the prior (prior-shift-1.txt)", "records_r18_sec3to6_20261228.tex",
     "In the prior, this change moves the bins of the hadronic spectra by at most about $5\\%$, or $0.4$ times their uncertainty.", _bias_prior),
    ("BIAS-9 App. A.5: the feature injected in pT, against the records document's own row (text with text: no result file with these numbers is known)", "appD_reproducibility.tex",
     "In the bins where it is largest, the Gaussian feature changes the cross section by $17.2\\%$ (root mean square), and the residual there is $1.69\\%$.", _gauss_pt),
    ("HCOV-1 records r20 (until 31 December 2026 in Sec. 5.2): the joint regions and the single bins of the two-dimensional spectra (readout.json.txt, bins.tsv)", "records_r20_sec1to6_202701.tex",
     "We tested how often such uncertainties contain the truth, with the pseudo-experiments of Sec.~\\ref{sec:summed-closure} on the \\SI{135}{MeV} version, 300 at each of two GENIE tunes (Appendix~\\ref{app:hadronic-coverage}). In both two-dimensional spectra, the joint region never contains the truth, and in each of them, the uncertainties of five single bins contain it too rarely, all five at one tune and three of them at the other.", _hc_two_d),
    ("HCOV-2 records r20 (until 31 December 2026 in Sec. 5.2): q3 alone, and no shortfall found in the rest (readout.json.txt, bins.tsv)", "records_r20_sec1to6_202701.tex",
     "For $q_3$ alone, the joint region also contains it too rarely, in 163 and 165 of the 300, where our error model predicts about 204. For $E_{\\mathrm{avail}}$ alone and $W$ alone, and in the single bins of $q_3$, we found no shortfall, but the test can miss a small one, and it does not look for coverage that is too high.", _hc_one_d),
    # Sec. 4's overview said this too until 2026-12-25, when Joseph cut it: HCOV-1, HCOV-2 and this row keep all four outcomes in the main text (the director)
    ("HCOV-3 records r20 (until 31 December 2026 in App. A.4): the table of the joint tests at 135 MeV, rebuilt from the record", "records_r20_sec1to6_202701.tex",
     " ".join(_HC_JOINT.split()), lambda: _hc_joint_table() == _HC_JOINT),
    ("HCOV-4 records r20 (until 31 December 2026 in App. A.4): the table of the ten bins at 135 MeV, rebuilt from the record", "records_r20_sec1to6_202701.tex",
     " ".join(_HC_BINS.split()), lambda: _hc_bins_table() == _HC_BINS),
    ("HCOV-5 records r20 (until 31 December 2026 in App. A.4): the table of the three single spectra at 135 MeV, rebuilt from the record", "records_r20_sec1to6_202701.tex",
     " ".join(_HC_SINGLE.split()), lambda: _hc_single_table() == _HC_SINGLE),
    ("HCOV-6 records r20 (until 31 December 2026 in App. A.4): the lowest count and its bias (bins.tsv)", "records_r20_sec1to6_202701.tex",
     "The lowest count is 20 of 300, at $0.2\\leq E_{\\mathrm{avail}}<0.4~\\mathrm{GeV}$ and $1.2\\leq q_3<2~\\mathrm{GeV}/c$, where the unfolded cross section is too high by $18\\%$ and $23\\%$ at the two tunes, about twice the tested uncertainty.", _hc_worst),
    ("HCOV-7 records r20 (until 31 December 2026 in App. A.4): what the test can notice (DECLARATION.md, recomputed)", "records_r20_sec1to6_202701.tex",
     "If an uncertainty contained the truth in $60\\%$ of cases instead of $68\\%$, we would notice with a probability of $66\\%$ in a joint test, $47\\%$ in a bin of $E_{\\mathrm{avail}}$, $q_3$, or $W$, and $30\\%$ in a bin of the two-dimensional spectra.", _hc_power),
    ("HCOV-8 App. A.4: the events in none of the spectra (missing-share.json)", "appD_reproducibility.tex",
     "Events with no defined true $q_3$ or $W$, about $0.01\\%$ of the cross section, are in none of the spectra.", _hc_missing),
    ("HCOV-9 records r20 (until 31 December 2026 in Fig. 6): the outlined bin at the two tunes (bins.tsv)", "records_r20_sec1to6_202701.tex",
     "and too high by $18\\%$ and $22\\%$ at the two GENIE tunes of Table~\\ref{tab:hadronic-coverage-bins}.", _hc_excess_bin),
    ("K117-1 Sec. 2: where the factor of 1.17 comes from and what it is for (eavail-k-check-20261214/README.md, THESES-20261226.md)", "sec2_datasets.tex",
     "The value comes from MINERvA's public analysis code. A thesis on MINERvA data applies it as ``an unbiasing calorimetric correction'' to events with $q_3<1.2~\\mathrm{GeV}/c$~\\cite{Mahbub:2021}, but we found no published derivation of it.", _k117_origin),
    ("K117-2 Sec. 2: the true sum over the reconstructed one with the factor (k-check-v2.json.txt, k-check-v2-lowq3.json.txt)", "sec2_datasets.tex",
     "In our simulation, the factor works better at low momentum transfer. For events with reconstructed $q_3<1.2~\\mathrm{GeV}/c$, the true $E_{\\mathrm{avail}}$ summed over the selected signal events is $11\\%$ larger than the reconstructed sum with this factor, compared with $43\\%$ over all selected signal events. Without", _k117),
    ("TRUTHS-1 Sec. 2: the ten truths tested, and why (fd_f0b_readout.json with either covariance; FD-PLAN.md, section 1; Joseph's words, checked by tier3-design)", "sec2_datasets.tex",
     "For closure tests, we use ten truths that differ from Tune~v1. Four reweight Tune~v1 in each fine bin to the other four simulations above, with NuWro 21.09 generated on carbon, to test recovery if the truth looked like one of these generators. Five multiply Tune~v1 by the ratio of one of these generators to GENIE without MEC, to test realistic changes in selected distributions. These nine truths are based on three generators: four on NuWro, three on GENIE, and two on GiBUU. The last, an artificial $q_3$ distortion, tests the recovery of $q_3$. Because $q_3$ is correlated with $E_{\\mathrm{avail}}$ and $W$, we hold their distribution fixed and move weight from low to high $q_3$.", _fd_ten),
    ("TRUTHS-4 Sec. 2: what the ten truths change, and what they do not test (they are weights in bins of the five observables)", "sec2_datasets.tex",
     "All ten only change how often each combination of the five observables occurs. They do not test other differences between events, such as the number of neutrons, which affect how the detector responds.", _fd_ten),
    ("GIBUU-1 Sec. 4.1: the GiBUU hybrid above p_parallel = 10 GeV/c (gibuu-range.json; KNOWN_ISSUES 82)", "sec4_closure.tex",
     "Above $p_\\parallel=\\SI{10}{GeV/c}$, part of this test's change is not GiBUU's physics: its cross section is only about $40\\%$ of Tune~v1's, mainly because our GiBUU sample ends at a neutrino energy of \\SI{20}{GeV}.", _gibuu_hybrid_high),
    ("SCALE-1 records r20 (until 31 December 2026 in Sec. 3.3): the size of the scaling (fd_data_product_vf.json; the factors: records_r11_trim.tex)", "records_r20_sec1to6_202701.tex",
     "raises the total uncertainty of a single region by about $2.4\\%$ to $16\\%$, and the statistical and systematic uncertainty of some combinations of regions by up to $73\\%$.", _scaling_size),
    ("TRUTHS-3 Sec. 4.1: the ten truths are those of Sec. 2 (the same readouts)", "sec4_closure.tex",
     "We next test the ten other truths of Sec.~\\ref{sec:particle-level-simulations}.", _fd_ten),
    ("TRUTHS-2 Sec. 4.1: what stands out means, and only the GiBUU hybrid does, of all ten at 139.57 MeV (the three result files) and at 135 MeV", "sec4_closure.tex",
     "A truth stands out if its biases are too large for our uncertainty, meaning that their $\\chi^2$ probability is below $\\fvval{trig-p}$, or that the bias in any region is more than twice our reported uncertainty. Only one truth, the GiBUU hybrid, stands out.", lambda: _fd_ten() and _own139()),
    ("GEN-1 Sec. 4.1: the hybrid's two cells against the full reported uncertainty (new-covariance-20261228/generators.json.txt)", "sec4_closure.tex",
     "The unfolded cross section is too high by $36\\%$ in the one at low $p_\\parallel$ and by $27\\%$ in the one at high $p_\\parallel$, or $2.5$ and $3.7$ times the uncertainty.", _own139),
    ("ONE-1 Sec. 4.1: the tilt with and without the scaling (new-covariance-20261228/tilt.json.txt)", "sec4_closure.tex",
     "The $q_3$ distortion, which moves weight from low to high $q_3$, stands out only without the uncertainty scaling, where the $\\chi^2$ probability of its biases is $3\\times10^{-5}$ instead of $0.18$.", lambda: _fd_ten() and _own139()),
    ("ONE-2 App. A.3: the uncertainty for the ten truths was chosen after the results (DECLARATION.md, section 4)", "appD_reproducibility.tex",
     "For the ten other truths (Sec.~\\ref{sec:val-departure}), we had planned to use the uncertainty without the scaling. After seeing the results, we use the reported one, which is more lenient: the $q_3$ distortion stands out only with the former, the GiBUU hybrid with both.", lambda: _fd_ten() and _tilt139() and _gen139()),
    ("ONE-3 Sec. 4.4: how far IBU overshoots, and which truths stand out with it (prr.vf.json)", "sec4_closure.tex",
     "For the GiBUU hybrid and the $q_3$ distortion, OmniFold moves too little toward the truth, while IBU moves too far, overshooting by $12\\%$ of the change on average, so on average the truth lies between the two.", _ibu_other_truths),
    ("ONE-4 records r20 (until 31 December 2026 in Sec. 4.4): the two NuWro truths with IBU, by the probability (the same file)", "records_r20_sec1to6_202701.tex",
     "Using OmniFold's uncertainties, differences this large across the sixteen regions would occur by chance less than $1\\%$ of the time for either NuWro truth.", _ibu_other_truths),
    ("TILT-1 Sec. 6: with the true weights, part of the loss at the q3 tilt remains (Tier 3 readout b0362c38; tier3-design's words)", "sec6_conclusions.tex",
     "and the step that learns the weights at truth level (Sec.~\\ref{sec:fived16-prr}).", _tilt_left),
    ("ITER-1 Sec. 4.4, where part of the change is lost: at most 5% of the bias goes with more iterations, up to fifty (true-weights-139 readout.json.txt)", "sec4_closure.tex",
     "and going up to fifty iterations removes at most $5\\%$ of the typical bias.", _truew_iterations),
    ("TRUEW-1 Sec. 4.4, where part of the change is lost: 12% and 18% at truth level, 4% and 3% at detector level (the same file)", "sec4_closure.tex",
     "In the sixteen regions, the unfolded central values miss $12\\%$ and $18\\%$ of the change at truth level on average, but only $4\\%$ and $3\\%$ at detector level.", _truew_missing),
    ("TRUEW-2 Sec. 4.4, where part of the change is lost: true weights for the missed events help with GiBUU (the same file)", "sec4_closure.tex",
     "For the GiBUU hybrid, doing this only for the missed events brings the result much closer to the truth.", _truew_gibuu),
    ("TRUEW-3 Sec. 4.4, where part of the change is lost: the tilt still falls short with true weights for all events (the same file)", "sec4_closure.tex",
     "For the $q_3$ distortion, the result still falls short with true weights for all events, so part of the loss arises in the second step itself.", _truew_tilt),
    ("ITER-3 records, iterations: 4 to 7% for GiBUU in all five observables, 22% for E_avail alone (iter-check-1.json.txt)", "records_r02_method.tex",
     "going from five to twenty iterations removes 4 to 7\\% of it, against 22\\% for each of the two changes in the available energy alone, in the same measure (root mean square).", _iter_check),
    ("TILT-2 Sec. 4.1: the q3 tilt (new-covariance-20261228/tilt.json.txt; tier3-design's words)", "sec4_closure.tex",
     "Its largest bias is \\fvval{tilt139-max-pct}\\%, or \\fvval{tilt139-max-z} times our reported uncertainty, at high $p_T$, high $p_\\parallel$, high available energy, and low momentum transfer.", lambda: _own139() and _fd_ten()),
    ("TILT-3 the largest bias at the tilt, generated: 13.0%", "values_note.tex", "\\@namedef{fv@tilt139-max-pct}{13.0}", _own139),
    ("TILT-4 the same in reported uncertainties, generated: 1.5", "values_note.tex", "\\@namedef{fv@tilt139-max-z}{1.5}", _own139),
    ("TILT-5 records (Sec. 4 until 28 December 2026): the tests with hadronic observables that used the reported pion mass (the same record, and row W-139's)", "records_r18_sec3to6_20261228.tex",
     "So do the tests of the sixteen cells with the prior, the $q_3$ tilt, or another generator's cross section as the truth, and the test with a feature injected in $W$ (Sec.~\\ref{sec:higher-dimensional-closure}).", lambda: _tilt139() and _gen139()),
    ("TILT-6 records: the prior as the truth against the reported uncertainty (the same record, truth nominal)", "records_noteapp_supplementary.tex",
     "Compared with the reported uncertainty, every mean residual is small: the largest $|z|$ is 0.008 (R01). The limits for a bias, also set in advance, are $|z|>2$ in any cell or a $\\chi^2$ probability below 0.01. Neither is reached: the probability is 1.0.", _prior139),
    ("TILT-7 records: the two truths at 139.57 MeV (the same record)", "records_noteapp_supplementary.tex",
     "With the prior as the truth, which we tested twice, the largest $|z|$ is 0.01 or less in each test and under either covariance. The $q_3$ tilt gives $\\chi^2=57.0$, $p=1.7\\times10^{-6}$ and a largest $|z|$ of 1.57 under the uninflated covariance, "
     "and $\\chi^2=22.9$, $p=0.12$ and 1.50 under the reported one.", lambda: _tilt139() and _gen139()),
    ("GEN-4 records: the four generators at 139.57 MeV (the same file)", "records_noteapp_supplementary.tex", "The GiBUU hybrid is flagged under both. With GiBUU left out of the model-spread term, it gives $\\chi^2=231.1$, $p=3.9\\times10^{-40}$ under the uninflated covariance and $\\chi^2=109.2$, $p=6.2\\times10^{-16}$ under the reported one, with $|z|>\\fvval{trig-z}$ in R02 (4.22, 3.91) and R06 (4.47, 3.84). NuWro and GENIE with and without MEC stay within the criteria under both. The closest is NuWro, with $p=0.024$ and a largest $|z|$ of 1.27 (R07) under the uninflated covariance.", _gen139),
    ("IBUW-1 records (Sec. 4.3 until 28 December 2026): a finely binned 5D IBU in the same W test, 4.2% low in the bin, 1.9% to 15.5% in its cells (b139.json.txt e5395e01)", "records_r18_sec3to6_20261228.tex",
     "We set no limit for them. A 5D binned IBU with fine bins leaves the $W$ spectrum $4.2\\%$ low in that bin and these cells $1.9\\%$ to $15.5\\%$ low. The 5D binned IBU that we compare with the sixteen cells (Sec.~\\ref{sec:fived16-ibu}) has only two bins in $W$ and cannot resolve this feature.", _ibu_w139),
    ("FEAT-1 records r20 (until 31 December 2026 in Sec. 4.3): the five added features (features139 readout-20261226)", "records_r20_sec1to6_202701.tex",
     "We raised the truth by up to 20\\% around $p_T=0.40~\\mathrm{GeV}/c$, and by up to 30\\% around $E_{\\mathrm{avail}}=0.30~\\mathrm{GeV}$, $q_3=0.30~\\mathrm{GeV}/c$, or $W=1.23~\\mathrm{GeV}$. In $p_\\parallel$, we changed it smoothly, from $-11\\%$ at the lowest momentum to $+28\\%$ at the highest.", _feat_shapes),
    ("FEAT-2 records r20 (until 31 December 2026 in Sec. 4.3): what the unfolding misses of each feature, limit 20% (features139 readout-20261226)", "records_r20_sec1to6_202701.tex",
     "In the bins where a feature is large, the unfolded spectrum typically differs from the truth by 9\\% of the feature for $p_T$, 2\\% for $p_\\parallel$, 17\\% for $E_{\\mathrm{avail}}$, 5\\% for $q_3$, and 18\\% for $W$, within the limit of 20\\% that we set in advance.", _feat_shares),
    ("FEAT-3 records r20 (until 31 December 2026 in Sec. 4.3): the spectra of the other observables (features139 readout-20261226)", "records_r20_sec1to6_202701.tex",
     "In the spectra of the other observables, the difference is at most 1.2\\%.", _feat_elsewhere),
    ("FEAT-4 records r20 (until 31 December 2026 in Sec. 4.3): the W feature in the W spectrum (features139 readout-20261226)", "records_r20_sec1to6_202701.tex",
     "The feature in $W$ raises the bin from 1.1 to 1.4~GeV by 23\\%. The unfolded spectrum stays 4.2\\% below the truth there, and the bins on either side are 3.1\\% and 2.7\\% too high.", _feat_w_peak),
    ("FEAT-5 records r20 (until 31 December 2026 in Sec. 4.3): the W feature in the joint cells, with binned IBU (features139 readout-20261226)", "records_r20_sec1to6_202701.tex",
     "With the feature in $W$, the unfolding leaves the $(E_{\\mathrm{avail}},W)$ cells of the peak bin 2.2\\% to 9.4\\% low, and fine-bin 5D IBU leaves them 1.9\\% to 15.5\\% low. We had set no limit for these cells.", _feat_w_cells),
    ("FEAT-6 Sec. 4.3: the E_avail feature in five joint cells, with binned IBU (features139 readout-20261226)", "sec4_closure.tex",
     "With a feature injected in $E_{\\mathrm{avail}}$, the unfolding recovers less than a quarter of a $26\\%$ rise in five cells with $E_{\\mathrm{avail}}$ from 0.2 to \\SI{0.4}{GeV} and $W$ above \\SI{1.8}{GeV} or $q_3$ above \\SI{1.2}{GeV/c}.", _feat_e_cells),
    ("FEAT-7 Sec. 4.3: the same against the reported uncertainty (projection.json e673fd94)", "sec4_closure.tex",
     "In two of the five, the error is larger than our reported uncertainty, by up to $1.8$ times.", _feat_e_sigma),
    ("FEAT-8 Sec. 4.3: the changed resolution (features139 readout-20261226)", "sec4_closure.tex",
     "To see how such an error carries through, we raised the weight of pseudo-data events whose reconstructed $p_T$ is about \\SI{0.1}{GeV/c} above the true value, without changing the truth. We raised it by up to $5\\%$, $10\\%$, or $30\\%$, to see how the error grows. The largest change is severe compared with the resolution uncertainty we assign. The median error of our unfolding in the muon bins grows roughly in proportion: $0.56\\%$, $1.12\\%$, and $3.35\\%$.", _feat_resolution),
    ("FEAT-13 Sec. 4.3: the changed resolution with binned IBU (features139 readout-20261226)", "sec4_closure.tex",
     "Fine-bin 5D IBU does about the same, with a median error of $3.33\\%$ for that change.", _feat_resolution_ibu),
    ("FEAT-14 Sec. 4.3: the average rise of the event weights (features139 readout-20261226)", "sec4_closure.tex",
     "which raises the event weights by $0.7\\%$, $1.4\\%$, and $4.2\\%$ on average.", _feat_resolution_mean),
    ("FEAT-9 Sec. 4: the tests with the reported pion mass", "sec4_closure.tex",
     "Tests involving hadronic observables use a charged-pion mass of \\SI{139.57}{MeV} unless we specify the earlier \\SI{135}{MeV} version (Sec.~\\ref{sec:uq-summed-scaling}).", lambda: _tilt139() and _gen139() and _feat_shapes()),
    ("FEAT-10 Sec. 4: what the change of the pion mass does to the prior (prior-shift-1.txt)", "sec4_closure.tex",
     "Changing the mass shifts the prior's hadronic spectra by at most about $5\\%$ in any bin. These shifts are at most $0.5$ times the corresponding bin uncertainties, so we expect similar recovery in both versions.", _bias_prior),
    ("FEAT-15 Sec. 4.1: the error left of the features in the muon momenta (features139 readout-20261226)", "sec4_closure.tex",
     "In the bins where each feature is largest, the error relative to the injected change is typically about $9\\%$ for $p_T$ and less than $3\\%$ for $p_\\parallel$.", _feat_shares),
    ("FEAT-16 Sec. 4.2: the error left of the features in the hadronic spectra (features139 readout-20261226)", "sec4_closure.tex",
     "In the bins where each feature is largest, the error relative to the injected change is typically about $5\\%$ for $q_3$, $17\\%$ for $E_{\\mathrm{avail}}$, and $18\\%$ for $W$.", _feat_shares),
    ("FEAT-11 Sec. 6: the W feature (features139 readout-20261226)", "sec6_conclusions.tex",
     "When we injected a feature that raised one $W$ bin by $23\\%$, the $W$ spectrum stayed $4.2\\%$ low there, less than a fifth of the feature, but single $(E_{\\mathrm{avail}},W)$ cells stayed up to $9.4\\%$ low, more than twice as far.", lambda: _feat_w_peak() and _feat_w_cells()),
    ("FEAT-12 Sec. 6: the E_avail feature at high W (features139 readout-20261226)", "sec6_conclusions.tex",
     "A feature in $E_{\\mathrm{avail}}$ was mostly missing in the cells with high $W$ (Sec.~\\ref{sec:higher-dimensional-closure}).", _feat_e_cells),
    ("IBUW-2 Sec. 6: with that IBU the cells are low too (the same file)", "sec6_conclusions.tex", "Fine-bin 5D IBU leaves them low too.", _ibu_w139),
    ("DPT-1 records (Sec. 4.3 until 28 December 2026): the largest distortion of the resolution, 3.43% (2D_OMNIFOLD_STUDY_STATUS.md, closure_hidden_var.py)", "records_r18_sec3to6_20261228.tex",
     "the median error of the unfolded cross section grows approximately linearly with the size of the distortion, up to $3.43\\%$ for the largest one (Appendix~\\ref{app:closure-checks}).", _hidden_dpt),
    ("E3b Sec. 4.1: 40 pseudo-experiments, and every cell within one hundredth of its reported uncertainty (prior-tilt's result.json)", "sec4_closure.tex",
     "Averaged over 40 pseudo-experiments, each of the sixteen regions differs from the truth by less than one hundredth of its measurement uncertainty.", _prior139),
    # FOLD-34 bound the sentence on the largest ratio above 1.5 GeV until 2026-12-24, when that ratio left the text (tier3-design, NOTE-TEXT.md 5c8aa8be, part A)
    ("AGY-A Sec. 5.3: GiBUU's sample ends at a neutrino energy, not at a muon momentum (fd_gibuu_enu_aggregate.json)", "sec5_xsec.tex",
     "is generated on carbon and only up to $E_\\nu=\\fvval{cmodel-gibuu-enu}~\\mathrm{GeV}$, so we compare it only below $p_\\parallel=\\fvval{h2-mid-pz}~\\mathrm{GeV}/c$, in eight regions holding", _gibuu_range),
    ("AGY-B App. D: what the 2801 events without q3 or W are (populations-console.txt; VERDICT.md)", "records_r21_202701.tex",
     "Of these, \\num{2801} have an undefined true $q_3$ or $W$ and enter no cell integral: \\num{1327} have the kinematics of a neutrino scattering off an electron at rest (inverse muon decay), not off a nucleon, and have no $q_3$ here, and \\num{1474} have a negative $W^2$.", _undefined_kinds),
    ("AGY-C App. D: the muon-only weights reproduce the separate 2D unfolding (er.root 5171c7b8 in both records)", "records_r21_202701.tex",
     "they reproduce muon-only OmniFold on those edges, which Sec.~\\ref{sec:results-xsec} compares with our result, to \\num{5.1e-12}.", _tier1_is_2d),
    ("AGY-G Sec. 5.1: 42 of the 205 bins beyond the uncertainty of Ref. [7], as in Sec. 1 (four-results.json, recounted)", "sec5_xsec.tex",
     "Bin by bin, $\\fvval{vp-bins10}\\%$ of the 205 bins are within $10\\%$ of Ref.~\\cite{MINERvA:2021owq}, and 42 differ by more than its uncertainty.", lambda: _v2_beyond({})),
    ("AGY-9 Sec. 5.1: IBU's five or ten iterations in the pseudo-experiments (mse_ibub.json)", "sec5_xsec.tex",
     "in the median bin, that of IBU with five or ten iterations is at most about \\lrval{ibumse-sd-pct}\\% larger than that of this earlier version.", lambda: _ibu_mse({p.name: p.read_text() for p in HERE.glob("values*.tex")})),
    ("AGY-23 App. D: no bin of the three one-dimensional spectra is too low (the table's own refusal)", "appD_reproducibility.tex",
     "The count of every bin of these three spectra is above its limit, so none is too low.", lambda: bool(_hc_single_table())),
    ("FOLD-34 Sec. 5.2: no clear trend with q3 at 0.4 to 0.8 GeV (projection.json, by the rule in make_values_projection.py)", "sec5_xsec.tex",
     "and we see no clear trend with momentum transfer between 0.4 and $0.8~\\mathrm{GeV}$", _q3_no_trend),
)


def fold_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    out = []
    for lab, f, sent, fact in FOLD_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = bool(fact())
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, OSError, AttributeError) as e:
            good = False
            print(f"  FOLD record error: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) in {f} | record {good}"))
    return out


# Version 2 (2026-12-23, DECISION-20261223-joseph-abstract-intro-v2.md): the abstract's and Sec. 1's hand-written numbers and
# claims. The sentences are frozen by BEN_FREEZE_PINS; these rows bind them to the records.
def _v2_integral(s: dict[str, str]) -> bool:
    """Our integral differs from MINERvA's by less than 1%."""
    return 0 < abs(v2rec("comparison")["with_minerva_M205"]["integral_ratio"] - 1) < 0.01


def _v2_shape(s: dict[str, str]) -> bool:
    """The shape-only chi2 with MINERvA's covariance is above its 95% limit (Wilson and Hilferty's approximation)."""
    c = v2rec("comparison")["shape_only"]
    a = 2 / (9 * c["ndf"])
    return c["ndf"] == 204 and c["primary"]["covariance"] == "MINERvA's" and c["primary"]["chi2"] > c["ndf"] * (1 - a + 1.6449 * math.sqrt(a)) ** 3


def _v2_below(s: dict[str, str]) -> bool:
    """Every hydrocarbon prediction is below our central value in each of the eight high-pT cells."""
    d = v2rec("cells16")
    ser = {x["name"]: x for x in d["series"]}
    return (len(HIGH_PT_CELLS) == 8 and {n for n, x in ser.items() if x["hydrocarbon"]} == set(Q10_HC)
            and all(ser[p]["residual_pct"][c] < 0 for p in Q10_HC for c in HIGH_PT_CELLS))


def _v2_beyond(s: dict[str, str]) -> bool:
    """42 of the 205 bins differ by more than MINERvA's uncertainty, recounted from the ratios."""
    d = v2rec("four")
    n = sum(abs(r - 1) > u for r, u in zip(d["projection"], d["minerva_sigma"], strict=True))
    return len(d["projection"]) == 205 and d["ratios_to"] == "MINERvA's result" and n == 42


def _v2_mec_share(s: dict[str, str]) -> bool:
    """The Valencia 2p2h contribution closes more than half of the gap below 0.4 GeV, recomputed from the spectra."""
    d = v2rec("figs")["two_p_two_h"]
    ours, cv, mec = (sum(d[k][:3]) for k in ("ours", "genie", "genie_mec"))
    share = 100 * (mec - cv) / (ours - cv)
    return ours > cv and 50 < share < 100 and abs(share - d["below_0.4_GeV"]["share_closed_percent"]) < 1e-7


def _whole_percent(ratio) -> int | None:
    """round(100*(ratio-1)) in decimal arithmetic, as \\fpeval does. An exact half is None: the tie rule is not assumed."""
    from decimal import Decimal
    x = 100 * (Decimal(str(ratio)) - 1)
    if x - x.to_integral_value(rounding="ROUND_FLOOR") == Decimal("0.5"):
        return None
    return int(x.to_integral_value(rounding="ROUND_HALF_EVEN"))


def _v2_intro_pct(s: dict[str, str]) -> bool:
    """Sec. 1's "to about 1%" is the five-observable result's difference from Ref. [7], rounded to a whole percent."""
    n = _whole_percent(v2rec("comparison")["with_minerva_M205"]["integral_ratio"])
    return n == 1 and _note_macro(s, "vp-int-dpct-whole") == str(n)


def _sec2_139() -> dict | None:
    """Sec. 2's counts at both masses, recounted from the record's 32 boxes and sixteen cells (sec2_counts_139.json, #2781). None unless the
    record is the simulation-only recount on the committed cells, with its 135 MeV control passed."""
    d = v2rec("sec2")
    if (d["schema"], d["simulation_only"], d["control_135"], d["support_min"], d["tau"]) != ("h2-counts-139/1", True, "PASS", 1000.0, 0.1):
        return None
    if [b["box"] for b in d["boxes"]] != list(range(32)) or [c["cell"] for c in d["cells"]] != [f"R{i:02d}" for i in range(16)]:
        return None
    return {m: {"supported": [b["box"] for b in d["boxes"] if min(b[f"expected_reco_signal_{m}"], b[f"truth_selected_{m}"]) >= d["support_min"]],
                "purity": [c[f"purity_{m}"] for c in d["cells"]], "kept": {c["cell"]: c[f"stability_{m}"] for c in d["cells"]}} for m in ("135", "139")}


def _sec2_supported(s: dict[str, str]) -> bool:
    """At 139.57 MeV the same boxes are supported, as many as the note prints."""
    r = _sec2_139()
    return bool(r) and r["139"]["supported"] == r["135"]["supported"] and str(len(r["139"]["supported"])) == _fv(s, "h2-nsupported")


def _sec2_merged(s: dict[str, str]) -> bool:
    """The merge rule, run again on the 139.57 MeV simulation, gives the committed sixteen regions by the printed number of merges
    (sec2_merge_139.json, #2789), and each region meets the purity threshold."""
    d, r = v2rec("merge139"), _sec2_139()
    x, y = d["against_the_committed_cells"], d["definition"]
    return ((d["schema"], d["simulation_only"], d["pion_mass_MeV"], d["tau"], d["support_min"]) == ("h2-merge-139/1", True, "139.57", 0.1, 1000.0)
            and all(x[k] is True for k in ("same_regions", "same_boxes_not_reported", "same_merges", "same_order", "same_fine_map"))
            and x["n_regions"] == [16, 16] and len(y["reporting_cells"]) == 16 and x["n_merges"] == [y["n_merges"]] * 2 and len(y["steps"]) == y["n_merges"]
            and str(y["n_merges"]) == _fv(s, "h2-nmerge") and len(y["unreported_boxes"]) == 4
            and bool(r) and min(*r["139"]["purity"], *(c["purity"] for c in y["reporting_cells"])) >= d["tau"])


def _sec2_kept(s: dict[str, str]) -> bool:
    """The same four cells keep least of their own signal at 139.57 MeV, and both printed ranges are the 139.57 MeV ones too."""
    r = _sec2_139()
    if not r:
        return False
    kept = r["139"]["kept"]
    four = sorted(sorted(kept, key=kept.get)[:4])
    low, rest = [kept[c] for c in four], [v for c, v in kept.items() if c not in four]
    return (four == sorted(_fv(s, "h2-lowstab-cells").replace(" and ", ", ").split(", "))
            and [f"{x:.2f}" for x in (min(low), max(low), min(rest), max(rest))]
            == [_fv(s, k) for k in ("h2-lowstab-min", "h2-lowstab-max", "h2-stab-rest-min", "h2-stab-rest-max")])


V2_FRONT_CLAIMS = (
    ("V2F-1 abstract: the integrated cross section within 1% of MINERvA's (comparison.json integral_ratio 1.0087)", "main_note.tex",
     "Summed over the hadronic observables, our total cross section agrees with MINERvA's published value to within 1\\%.", _v2_integral),
    ("V2F-2 records r20 (until 31 December 2026 in the abstract): the shape differs by more than MINERvA's uncertainty (comparison.json shape_only, their covariance)", "records_r20_sec1to6_202701.tex",
     "but its shape differs by more than their uncertainty.", _v2_shape),
    ("V2F-3 records r20 (until 31 December 2026 in the abstract): the four hydrocarbon predictions below our central values in each of the eight high-pT cells "
     "(fived16_combined_values.json)", "records_r20_sec1to6_202701.tex",
     "all four hydrocarbon predictions lie below our central values at high muon transverse momentum in each of the eight regions "
     "studied there.", _v2_below),
    ("V2F-11 abstract: the four hydrocarbon predictions are below our result at high pT (fived16_combined_values.json)", "main_note.tex",
     "All four hydrocarbon models predict too little at high muon transverse momentum,", _v2_below),
    ("V2F-4 records r20 (until 31 December 2026 in Sec. 1): 42 of the 205 bins beyond MINERvA's uncertainty (four-results.json, recounted)", "records_r20_sec1to6_202701.tex",
     "with a correlated shape difference of undetermined origin: 42 of the 205 bins differ by more than MINERvA's uncertainty.", _v2_beyond),
    ("V2F-5 Sec. 1: 2p2h closes more than half of the gap below 0.4 GeV (figures.json two_p_two_h, recomputed)", "sec_intro.tex",
     "Adding the Valencia two-particle--two-hole contribution to GENIE 2.12.10 closes more than half of the gap to our result below "
     "$E_{\\mathrm{avail}}=0.4~\\mathrm{GeV}$,", _v2_mec_share),
    ("V2F-6 Sec. 1: the integrated cross section to about 1%, the five-observable result's (comparison.json integral_ratio 1.0087)",
     "sec_intro.tex", "Summed over the hadronic observables, our cross section agrees with the integrated cross section of Ref.~\\cite{MINERvA:2021owq} to about $\\fvval{vp-int-dpct-whole}\\%$.", _v2_intro_pct),
    ("V2F-7 Sec. 1: the four hydrocarbon predictions below the result in every high-pT cell (fived16_combined_values.json)",
     "sec_intro.tex", "All four hydrocarbon generator predictions lie below the unfolded integrals in every high-$p_T$ cell,", _v2_below),
    ("V2F-8 Sec. 2: at 139.57 MeV the merge rule gives the same sixteen regions by the same merges (sec2_merge_139.json)", "sec2_datasets.tex",
     "After \\fvval{h2-nmerge} merges, the supported boxes and one unsupported box, absorbed into one of them, form sixteen supported regions, all meeting the bin-purity threshold.", _sec2_merged),
    ("V2F-9 Sec. 2: as many boxes supported at 139.57 MeV (sec2_counts_139.json, recounted)", "sec2_datasets.tex",
     "Of the \\fvval{h2-nboxes} boxes, \\fvval{h2-nsupported} are supported:", _sec2_supported),
    ("V2F-10 Sec. 2: the four cells and both ranges are the same at 139.57 MeV (sec2_counts_139.json)", "sec2_datasets.tex",
     "is reconstructed in the same region, against \\fvval{h2-stab-rest-min}--\\fvval{h2-stab-rest-max} in the other twelve.", _sec2_kept),
)


def v2_front_claims(sources: dict[str, str]) -> list[tuple[str, bool, str]]:
    out = []
    for lab, f, sent, fact in V2_FRONT_CLAIMS:
        n = text(f, sources).count(sent)
        try:
            good = bool(fact(sources))
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, OSError) as e:
            good = False
            print(f"  V2F record error: {type(e).__name__} {e}")
        out.append((lab, n == 1 and good, f"sentence found {n} time(s) | record {good}"))
    return out


def load() -> dict[str, str]:
    """The sources the claim rows read, plus every file in the ABSENT scope (absent_scope)."""
    fixed = {n: (HERE / n).read_text() for n in ("values.tex", "sec2_datasets.tex", "sec3_strategy.tex",
                                               "primer_body.tex", "records_noteapp_statmethods.tex",
                                               "records_noteapp_supplementary.tex", "records_r03_twod.tex", "sec4_closure.tex",
                                               "appD_reproducibility.tex", "sec5_xsec.tex", "sec6_conclusions.tex", "values_fived16.tex",
                                               "values_landed.tex", "main_note.tex",
                                               "sec_intro.tex", "technote.bib", "main_records.tex",
                                               # gap 1's rows (GAP1_CLAIMS) read these three records files
                                               "records_r02_method.tex", "records_r04_higherdim.tex",
                                               "records_r07_statistics.tex",
                                               # the trim round (2026-12-08): text cut from Secs. 2, 3.2, 3.3 and 4,
                                               # verbatim, where rows bound to it now read
                                               "records_r11_trim.tex",
                                               # the Sec. 4 rewrite (2026-12-08): the earlier Sec. 4 and Sec. 3's
                                               # rounding sentence, verbatim
                                               "records_r12_sec4.tex",
                                               # the Sec. 5 rewrite (2026-12-08): the earlier Sec. 5 and the
                                               # replaced statmethods paragraph, verbatim
                                               "records_r13_sec5.tex",
                                               # the paragraphs of Secs. 3 to 6 and App. A replaced on 2026-12-28, verbatim
                                               "records_r18_sec3to6_20261228.tex", "records_r19_sec2to6_20261231.tex", "records_r20_sec1to6_202701.tex",
                                               "records_r21_202701.tex")}   # r21: App. A.1 until 1 January 2027, and tests repeated since
    return {**fixed, **{n: (HERE / n).read_text() for n in absent_scope() if n not in fixed}}


def gzip_self_test() -> bool:
    """receipt() reads a `.json.gz` by suffix: the same dict as its plain twin, and a missing one raises."""
    import tempfile
    global STATE
    saved = STATE
    payload = {"Q": {"median_pct": 6.4479}, "nested": [1, 2.5, "x"]}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            STATE = Path(tmp)
            (STATE / "r.json").write_text(json.dumps(payload))
            with gzip.open(STATE / "r.json.gz", "wt", encoding="utf-8") as fh:
                json.dump(payload, fh)
            same = receipt("r.json.gz") == receipt("r.json") == payload
            try:
                receipt("absent.json.gz")
                missing_fails = False
            except FileNotFoundError:
                missing_fails = True
    finally:
        STATE = saved
    print(f"  gzip receipt: {'PASS' if same and missing_fails else 'FAIL'} (equal to plain={same}, "
          f"missing raises={missing_fails})")
    return same and missing_fails


def _batch3w_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Batch 3 wording (B3-1..B3-8, B3-7b): two meaning changes per bound sentence, each altered record and each
    altered printed value must fail the row(s) it names, and each withdrawn form re-inserted must fail. Returns
    (caught, ok)."""
    import copy
    global B3W_OVERRIDE
    caught, ok = 0, True
    lab = {k: BATCH3W_CLAIMS[i][0] for i, k in enumerate(
        ("H3", "HA", "TV1", "B33", "B35", "B36", "F1", "F2", "F3", "B38"))}
    lab["H3n"] = BATCH3W_CLAIMS[10][0]  # the Sec. 4 rewrite's hidden-variable sentence (2026-12-08)
    lab["J0"] = BATCH3W_CLAIMS[11][0]  # Sec. 4.1's "none" sentence (Joseph 2026-12-08)
    assert lab["H3n"].startswith("B3-1 App. A.5 (Joseph") and lab["J0"].startswith("J0 "), (lab["H3n"], lab["J0"])

    def failing(trial) -> set[str]:
        return {r[0] for r in evaluate(trial) if not r[1]}

    def expect(what: str, trial, keys) -> None:
        nonlocal caught, ok
        want = {lab[k] for k in keys}
        got = failing(trial) & set(lab.values())
        if want <= got:
            caught += 1; print(f"  caught      batch 3w: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  batch 3w: {what} (failing {sorted(got)})")

    def edit(f: str, old: str, new: str):
        t = base[f]
        if t.count(old) != 1:
            return None
        trial = dict(base); trial[f] = t.replace(old, new)
        return trial

    aA = "records_noteapp_statmethods.tex"
    for k, f, old, new in (  # two meaning changes per sentence
            ("H3", "records_r12_sec4.tex", "in the median absolute fractional residual, from", "in the median fractional residual, from"),
            ("H3", "records_r12_sec4.tex", "from $0.57\\%$ to $1.14\\%$", "from $0.57\\%$ to $1.41\\%$"),
            ("H3n", "records_r19_sec2to6_20261231.tex", "and $3.43\\%$, respectively.", "and $3.34\\%$, respectively."),
            ("H3n", "records_r19_sec2to6_20261231.tex", "residual across bins increases to", "residual across bins falls to"),
            ("J0", "records_r20_sec1to6_202701.tex", "contains the truth in none of them", "contains the truth in few of them"),
            ("J0", "records_r20_sec1to6_202701.tex", "At each held-out tune, the joint region of muon-only", "At one held-out tune, the joint region of muon-only"),
            ("J0", "records_r20_sec1to6_202701.tex", ", so its coverage is unvalidated.", ", so its coverage is validated."),
            ("HA", aA, "Fitting the median absolute fractional residual", "Fitting the mean absolute fractional residual"),
            ("HA", aA, "deformation into the unfolded muon distribution.", "deformation into the unfolded hadron distribution."),
            ("TV1", "records_r13_sec5.tex", "gives about $\\fpeval{100*\\tuneVoneTot}\\%$ of its", "gives about $91\\%$ of its"),
            ("TV1", "records_r13_sec5.tex", "of its integrated cross section. About", "of its peak cross section. About"),
            ("B33", "records_r11_trim.tex", "with the prior-shape term and without the run-period term (Sec.~\\ref{sec:coverage-tunes}).",
             "with the run-period term and without the prior-shape term (Sec.~\\ref{sec:coverage-tunes})."),
            ("B33", "records_r11_trim.tex", "At two held-out tunes, joint regions fall short of the coverage criterion",
             "At two held-out tunes, joint regions meet the coverage criterion"),
            ("B35", "appD_reproducibility.tex", "before unfolding, with statistical uncertainties.", "before unfolding, with systematic uncertainties."),
            ("B35", "appD_reproducibility.tex", "for each run period before unfolding, with", "for each run period after unfolding, with"),
            ("B36", "records_r12_sec4.tex", "attributes the coverage deficits to bias in those bins", "attributes the coverage deficits to scatter in those bins"),
            ("B36", "records_r12_sec4.tex", "bias in those bins (the records companion~\\cite{NoteRecords2026}, Interval diagnostics for closure tests).",
             "bias in those bins (the records companion~\\cite{NoteRecords2026}, Covariance construction)."),
            ("F1", "records_r12_sec4.tex", "It is not a new draw or a coverage fraction, and it rests on an untested model",
             "It is a coverage fraction, and it rests on a tested model"),
            ("F1", "records_r12_sec4.tex", "adds $\\tau=\\fvval{rg-2d-ar23-tau}$ at each tune and gives", "adds $\\tau=\\fvval{rg-2d-ar23-tau}$ at the first tune and gives"),
            ("F2", aA, "This model is untested, and the run-period term has no generative law.",
             "This model is tested, and the run-period term has a generative law."),
            ("F2", aA, "to its reported central value.", "to its central value at the data."),
            ("F3", aA, "lowers their mean $\\chi^2/\\mathrm{ndf}$ from", "raises their mean $\\chi^2/\\mathrm{ndf}$ from"),
            ("F3", aA, "Each conditional expectation exceeds 1 by more than three standard errors",
             "Each conditional expectation exceeds 1 by more than ten standard errors"),
            ("B38", "records_r13_sec5.tex", "and closes about half of the gap below $0.4~\\mathrm{GeV}$", "and closes most of the gap below $0.4~\\mathrm{GeV}$"),
            ("B38", "records_r13_sec5.tex", "raises the prediction in all three low-energy bins and closes about half",
             "raises the prediction in two of the three low-energy bins and closes about half")):
        trial = edit(f, old, new)
        if trial is None:
            ok = False; print(f"  NOT FOUND   batch 3w mutation {old!r}"); continue
        expect(f"{k}: {old} -> {new}", trial, (k,))
    for what, f, old, new, keys in (  # printed values and structure
            ("rg-2d-ar23-mprime printed 16.36", "values_fived16.tex", "\\@namedef{fv@rg-2d-ar23-mprime}{16.35}",
             "\\@namedef{fv@rg-2d-ar23-mprime}{16.36}", ("F1", "F2")),
            ("rg-2d-g18-tau printed 0.02", "values_fived16.tex", "\\@namedef{fv@rg-2d-g18-tau}{0.01}",
             "\\@namedef{fv@rg-2d-g18-tau}{0.02}", ("F1", "F2")),
            ("rg-2d-ar23-mprime-se printed 0.18", "values_fived16.tex", "\\@namedef{fv@rg-2d-ar23-mprime-se}{0.17}",
             "\\@namedef{fv@rg-2d-ar23-mprime-se}{0.18}", ("F2",)),
            ("cov2d-ar23-chi2ndf-earlier printed 16.6", "values_landed.tex", "\\@namedef{lr@cov2d-ar23-chi2ndf-earlier}{16.55}",
             "\\@namedef{lr@cov2d-ar23-chi2ndf-earlier}{16.6}", ("F1",)),
            ("rg-16-tau-min printed 0.18", "values_fived16.tex", "\\@namedef{fv@rg-16-tau-min}{0.17}",
             "\\@namedef{fv@rg-16-tau-min}{0.18}", ("F3",)),
            ("rg-16-mprime-min printed 1.65", "values_fived16.tex", "\\@namedef{fv@rg-16-mprime-min}{1.64}",
             "\\@namedef{fv@rg-16-mprime-min}{1.65}", ("F3",)),
            ("rg-16-orig-max printed 3.71", "values_fived16.tex", "\\@namedef{fv@rg-16-orig-max}{3.70}",
             "\\@namedef{fv@rg-16-orig-max}{3.71}", ("F3",)),
            ("\\tuneVoneTot printed 0.91", "values.tex", "\\newcommand{\\tuneVoneTot}{0.89}", "\\newcommand{\\tuneVoneTot}{0.91}", ("TV1",)),
            ("app:regrade-run-period renamed", aA, "\\label{app:regrade-run-period}", "\\label{app:planted}", ("F1",)),
            ("F2 moved off the data-interval sentence", aA, _B3W_A1 + "\n\n", _B3W_A1 + "\n\nPlanted.\n\n", ("F2",)),
            ("App. A's bias attribution removed", aA, "with the deficits attributed to bias in those bins.",
             "with the deficits recorded in those bins.", ("B36",)),
            ("cov2d-ar23-joint printed 1 (a nonzero AR23 joint count)", "values_landed.tex",
             "\\@namedef{lr@cov2d-ar23-joint}{0}", "\\@namedef{lr@cov2d-ar23-joint}{1}", ("J0",)),
            ("cov2d-g18-joint printed 1 (a nonzero G18 joint count)", "values_landed.tex",
             "\\@namedef{lr@cov2d-g18-joint}{0}", "\\@namedef{lr@cov2d-g18-joint}{1}", ("J0",)),
            ("the joint sentence (records r20) reverted to the counted form", "records_r20_sec1to6_202701.tex",
             "At each held-out tune, the joint region of muon-only OmniFold contains the truth in none of them, so its coverage is unvalidated.",
             "At the held-out tunes, the joint regions cover the truth in only \\lrval{cov2d-ar23-joint} and "
             "\\lrval{cov2d-g18-joint} of the pseudo-experiments.", ("J0",))):
        trial = edit(f, old, new)
        if trial is None:
            ok = False; print(f"  NOT FOUND   batch 3w plant {what}"); continue
        expect(what, trial, keys)
    rec = b3w()

    def rg(t):
        return lambda d: d[f"rg_{t}"]["evaluations"][t.upper()]["R_chi2"]

    def ev16(key):
        return lambda d: d["rg16"]["evaluations"][key]["R_chi2"]
    for what, plant, keys in (  # records
            ("hidden-variable median of the signed residual",
             lambda d: d.__setitem__("hidden", d["hidden"].replace("    abs_rel = np.abs(rel[reported])\n", "    abs_rel = rel[reported]\n")),
             ("H3", "HA")),
            ("C_T carries the run-period block",
             lambda d: d.__setitem__("blocks", d["blocks"].replace("C08 + C_model_abs\n", "C08 + C_model_abs + C_PL\n", 1)), ("B33",)),
            ("C_T without the prior-shape term",
             lambda d: d.__setitem__("blocks", d["blocks"].replace("    C_T = C_univ + C_lat + C_norm + C_stat + C08 + C_model_abs\n",
                                                                   "    C_T = C_univ + C_lat + C_norm + C_stat + C08\n")), ("B33",)),
            ("the earlier AR23 grade covers", lambda d: d["old_ar23"]["grade"].__setitem__("verdict", "COVERS"), ("B33",)),
            ("G2R's G18 joint count at its minimum",
             lambda d: d["g2r_g18"]["grade"].__setitem__("joint_count", d["g2r_g18"]["grade"]["k_joint"]), ("B33",)),
            ("an earlier score file with another sha", lambda d: d.__setitem__("old_g18", None), ("B33", "B36", "F1", "F2")),
            ("a flagged G18 bin driven by scatter",
             lambda d: d["old_g18"]["grade"]["attribution"][f"R{d['old_g18']['grade']['flagged_cells'][0]}"].__setitem__(
                 "driven_by", "scatter"), ("B36",)),
            ("Fig. 5 reconstructed bars without the simulation terms",
             lambda d: d.__setitem__("fig5py", d["fig5py"].replace("D / S**2 + B2 / S**2 + a**2 * S2 / S**2", "D / S**2")), ("B35",)),
            ("Fig. 5 with a second set of points in the right panel",
             lambda d: d.__setitem__("fig5py", d["fig5py"] + "\naxr.errorbar(x, reco)\n"), ("B35",)),
            ("2D AR23 M' moved by 0.01", lambda d: (rg("ar23")(d).__setitem__("M_prime", rg("ar23")(d)["M_prime"] + 0.01),
                                                    rg("ar23")(d).__setitem__("M_full", rg("ar23")(d)["M_full"] + 0.01)), ("F1", "F2")),
            ("2D AR23 M_full not M' + tau", lambda d: rg("ar23")(d).__setitem__("M_full", rg("ar23")(d)["M_full"] + 1e-6), ("F1", "F2")),
            ("2D G18 within three SE of 1", lambda d: rg("g18")(d).__setitem__("SE", 10.0), ("F1", "F2")),
            ("2D G18 reading not shown", lambda d: rg("g18")(d).__setitem__("reading", "not shown"), ("F1", "F2")),
            ("2D AR23 A0 null redraw differs",
             lambda d: d["rg_ar23"]["evaluations"]["AR23"]["A0"].__setitem__("c_reading", "null redraw differs"), ("F1", "F2")),
            ("REGRADE: the added-block model called tested",
             lambda d: d.__setitem__("decl", d["decl"].replace("the model for the added blocks is untested;", "the model is tested;")),
             ("F1", "F2", "F3")),
            ("REGRADE: M_full a draw",
             lambda d: d.__setitem__("decl", d["decl"].replace(_B3W_DECL_NOT, "M_full is a draw.")), ("F1", "F2", "F3")),
            ("REGRADE: C_run carried by x_T alone",
             lambda d: d.__setitem__("decl", d["decl"].replace(_B3W_DECL_CARRY2D, "2D: C_run(T) = diag(x_T) · C_PL · diag(x_T);")), ("F2",)),
            ("regrade_crep.py carries C_run by x_T / x_U",
             lambda d: d.__setitem__("regrade_py", d["regrade_py"].replace('carry_frac(C_PL, B["x_T"], B["x_R"])',
                                                                           'carry_frac(C_PL, B["x_T"], B["x_U"])')), ("F2",)),
            ("Q_R's central value not E_R",
             lambda d: d.__setitem__("gencmp_e", d["gencmp_e"].replace("`Q_R`'s central value is `E_R`.", "`Q_R`'s central value is `E_U`.")),
             ("F2",)),
            ("REGRADE: the sixteen-cell carry one-sided",
             lambda d: d.__setitem__("decl", d["decl"].replace("C_resp(T) = diag(X_T / f) · C_resp · diag(X_T / f).",
                                                               "C_resp(T) = diag(X_T / f) · C_resp.")), ("F3",)),
            ("sixteen cells: g18/all's M' moved by 0.1",
             lambda d: (ev16("g18/all")(d).__setitem__("M_prime", ev16("g18/all")(d)["M_prime"] - 0.1),
                        ev16("g18/all")(d).__setitem__("M_full", ev16("g18/all")(d)["M_full"] - 0.1)), ("F3",)),
            ("sixteen cells: ar23/all within three SE of 1", lambda d: ev16("ar23/all")(d).__setitem__("SE", 1.0), ("F3",)),
            ("sixteen cells: an M' above its original grade",
             lambda d: d["ll5d_ar23"]["evaluations"]["ar23/minus2"]["grade"].__setitem__("chi2_mean_over_ndf", 2.0), ("F3",)),
            ("sixteen cells: one reading missing", lambda d: d["rg16"]["evaluations"].pop("ar23/all"), ("F3",)),
            ("3D dip 62%", lambda d: d.__setitem__("log", d["log"].replace("MEC fills 52% of the data-CV gap", "MEC fills 62% of the data-CV gap")),
             ("B38",)),
            ("3D dip a width-weighted sum",
             lambda d: d.__setitem__("mecpy", d["mecpy"].replace("dM = (mec_tot[:nb-1][dip] - cv[:nb-1][dip])",
                                                                 "dM = (mec_tot[:nb-1][dip] - cv[:nb-1][dip]) * dea[:nb-1][dip]")),
             ("B38",))):
        d = copy.deepcopy(rec)
        plant(d)
        if d == rec:
            ok = False; print(f"  NOT FOUND   batch 3w record plant {what}"); continue
        try:
            B3W_OVERRIDE = d
            expect(f"record: {what}", dict(base), keys)
        finally:
            B3W_OVERRIDE = None
    c, o = _absent_self_test(base, BATCH3W_ABSENT, "batch 3w")
    return caught + c, ok and o


def _n12_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """N1 and N2: meaning and digit changes in each sentence, each altered printed input and each altered record must
    fail the row it names. Returns (caught, ok)."""
    import copy
    global N12_OVERRIDE
    caught, ok = 0, True
    lab = {"N1": N12_CLAIMS[0][0], "N2": N12_CLAIMS[1][0]}

    def expect(what: str, trial, key: str) -> None:
        nonlocal caught, ok
        got = {r[0] for r in evaluate(trial) if not r[1]} & set(lab.values())
        if lab[key] in got:
            caught += 1; print(f"  caught      N1/N2: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  N1/N2: {what} (failing {sorted(got)})")

    aD = "records_r21_202701.tex"
    for k, f, old, new in (  # the sentences, and the printed inputs N2 recomputes from
            ("N1", "records_r11_trim.tex", "matches $W^{\\mathrm{true}}$ to 6~MeV RMS", "matches $W^{\\mathrm{true}}$ to 9~MeV RMS"),
            ("N1", "records_r11_trim.tex", "for 99.5\\% of the simulated signal weight", "for 95.5\\% of the simulated signal weight"),
            ("N1", "records_r11_trim.tex", "undefined for 0.16\\% of the simulated events", "undefined for 1.6\\% of the simulated events"),
            ("N1", "records_r11_trim.tex", "for 99.5\\% of the simulated signal weight where it is defined. The recomputed value is undefined for "
             "0.16\\% of the simulated events,", "for 99.5\\% of the simulated events where it is defined. The recomputed "
             "value is undefined for 0.16\\% of the simulated signal weight,"),  # the two bases swapped
            ("N1", "records_r11_trim.tex", "for 99.5\\% of the simulated signal weight where", "for 99.5\\% of the events where"),
            ("N1", "records_r11_trim.tex", "is nearly a function of $p_T$", "is exactly a function of $p_T$"),
            ("N1", "records_r11_trim.tex", "$W$ is therefore not an independent variable.", "$W$ is therefore an independent variable."),
            ("N2", "records_r13_sec5.tex", "Our flux integral is $1.2\\%$ below", "Our flux integral is $2.1\\%$ below"),
            ("N2", "records_r13_sec5.tex", "Our flux integral is $1.2\\%$ below", "Our flux integral is $1.2\\%$ above"),
            ("N2", "records_r13_sec5.tex", "within its quoted $3.9\\%$ uncertainty", "within its quoted $1.4\\%$ uncertainty"),
            ("N2", "records_r13_sec5.tex", "would give a ratio of about 0.998.", "would give a ratio of about 0.988."),
            ("N2", "values.tex", "\\newcommand{\\ratioTot}{1.010}", "\\newcommand{\\ratioTot}{1.011}"),
            ("N2", aD, "$6.243\\times10^{-8}\\,\\mathrm{cm}^{-2}$ per POT", "$6.244\\times10^{-8}\\,\\mathrm{cm}^{-2}$ per POT"),
            ("N2", aD, "per POT, which is $1.2\\%$ below the value", "per POT, which is $1.3\\%$ below the value"),
            ("N2", aD, '"6.32 x 10^-8 +- 3.9% per cm^2', '"6.31 x 10^-8 +- 3.9% per cm^2'),
            ("N2", aD, "ours is 6.2433433768512e-4 m^-2/POT", "ours is 6.2533433768512e-4 m^-2/POT")):
        t = base[f]
        if t.count(old) != 1:
            ok = False; print(f"  NOT FOUND   N1/N2 mutation {old!r}"); continue
        trial = dict(base); trial[f] = t.replace(old, new)
        expect(f"{k}: {old} -> {new}", trial, k)
    rec = n12()

    def cvu(k):
        return lambda d: d[k]["S1"]["cvu_experimenters"]
    for what, plant, key in (  # records
            ("seed 20261203 RMS 6.6 MeV", lambda d: cvu("w03")(d).__setitem__("rms_dW_GeV", 0.0066), "N1"),
            ("seed 20261204 alone at 99.4% in the same bin",
             lambda d: cvu("w04")(d).__setitem__("same_fine_W_bin_fraction", 0.9944), "N1"),
            ("seed 20261203 q3 < pT in 0.18%", lambda d: d["w03"]["S1"].__setitem__("q3_lt_pT_fraction", 0.0018), "N1"),
            ("a seed-20261204 result with another sha", lambda d: d.__setitem__("w04", None), "N1"),
            ("w_redundancy.py's Enu off the beam axis",
             lambda d: d.__setitem__("w_py", d["w_py"].replace("    enu = pz + np.sqrt(", "    enu = p + np.sqrt(")), "N1"),
            ("w_redundancy.py's same-bin fraction unweighted",
             lambda d: d.__setitem__("w_py", d["w_py"].replace("float(np.average(same_fine, weights=ww))", "float(same_fine.mean())")),
             "N1"),
            ("README: the breaks not expected",
             lambda d: d.__setitem__("w_readme", d["w_readme"].replace("expected per-event-M", "unexplained per-event-M")), "N1"),
            ("regenA ratioTot 1.0110", lambda d: d["regenA_e"]["headline_totals_oi130"]["values"].__setitem__(
                "ratio_integrals_reported", 1.0110), "N2"),
            ("a regenA receipt with another sha", lambda d: d.__setitem__("regenA_e", None), "N2"),
            ("our flux 6.30e-4 m^-2/POT",
             lambda d: d.__setitem__("stageA", d["stageA"].replace("**6.2433433768512e-4 m⁻²/POT**", "**6.30e-4 m⁻²/POT**")), "N2"),
            ("Ref. [7]'s flux 6.40",
             lambda d: d.__setitem__("c07", d["c07"].replace('"6.32 × 10⁻⁸ ± 3.9%', '"6.40 × 10⁻⁸ ± 3.9%')), "N2"),
            ("Ref. [7]'s flux uncertainty 3.5%",
             lambda d: d.__setitem__("c07", d["c07"].replace('"6.32 × 10⁻⁸ ± 3.9%', '"6.32 × 10⁻⁸ ± 3.5%')), "N2"),
            ("READINGS.md:29 ratioTot 1.00988",
             lambda d: d.__setitem__("readings", d["readings"].replace(_N12_READ29, _N12_READ29.replace("1.00978", "1.00988"))),
             "N2")):
        d = copy.deepcopy(rec)
        plant(d)
        if d == rec:
            ok = False; print(f"  NOT FOUND   N1/N2 record plant {what}"); continue
        try:
            N12_OVERRIDE = d
            expect(f"record: {what}", dict(base), key)
        finally:
            N12_OVERRIDE = None
    return caught, ok


_A4_MUT = (  # (row index in AUDIT4_CLAIMS, old, new): one meaning change per bound sentence
    (0, "(p_\\parallel/5)^{0.1}", "(p_\\parallel/5)^{0.2}"),
    (1, "with mean median and maximum shifts", "with median and maximum shifts"),
    (2, "large excursions in the lowest $p_\\parallel$ bin", "large excursions in the highest $p_\\parallel$ bin"),
    (3, "nontrivial irreducible backgrounds", "nontrivial reducible backgrounds"),
    (4, "the package's $(E_{\\mathrm{avail}},W)$ excess-map figure", "the note's $(E_{\\mathrm{avail}},W)$ excess-map figure"),
    (5, "The deposit's manifests record the input digests", "The deposit's manifests omit the input digests"),
    (6, "the OmniFold weights were not cross-fitted", "the OmniFold weights were cross-fitted"),
    (7, "Differences exceed $1\\sigma_{\\mathrm{stat}}$ in 14 bins.", "Differences exceed $1\\sigma_{\\mathrm{stat}}$ in 41 bins."),
    (8, "This closure is not a coverage test.", "This closure is a coverage test."),
    (9, "the unbinned learner can respond to background", "the unbinned learner removes background"),
    (10, "follow this identity depends on the estimator.", "follow this identity is the same for any estimator."),
    (11, "with one unfolding iteration and the scikit-learn", "with five unfolding iterations and the scikit-learn"),
    (12, "It also recomputes 18 benchmark values", "It also recomputes 81 benchmark values"),
    (13, "standard deviations in any cell, to first order without retraining.", "standard deviations in any cell, with retraining."),
    (14, "p_T\\le\\SI{4.5}{GeV/c}", "p_T\\le\\SI{5.4}{GeV/c}"),
    (15, "with more than one dead upstream discriminator pair", "with more than two dead upstream discriminator pairs"),
    (16, "weight the flux universes equally.", "weight the flux universes by the constraints."),
    (17, "raised by an absolute mean difference above", "raised by a mean difference above"),
    (18, "with $w_X=e_X\\sum_Y e_Y^2/(1-\\sum_Y e_Y^2)$", "with $w_X=e_X$"),
    (19, "below the fine grid are not measured.", "below the fine grid are measured."),
    (20, "both test versions used below give equal weight to the 100", "both test versions used below apply the constraint weights to the 100"),
    (21, "of their own uncertainty, in which the flux variations count equally;",
     "of their own uncertainty, in which the flux variations carry the constraint weights;"),
    (22, "of their own uncertainty, in which the flux variations count equally.",
     "of their own uncertainty, in which the flux variations carry the constraint weights."),
    (23, "at most $1.1\\%$ for momentum transfer", "at most $1.0\\%$ for momentum transfer"),
    (23, "For both, we set no limit in advance.", "For both, we set a limit in advance."),
)


def _audit4_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Claims-audit batch 4: each bound sentence's meaning change, each item's first record pin removed, the tilt
    defaults, the ens1 table, the failed truth and a moved evidence tag must fail the row(s) named; each withdrawn form
    re-inserted must fail. Returns (caught, ok)."""
    import copy
    global A4_OVERRIDE
    caught, ok = 0, True
    labs = [r[0] for r in AUDIT4_CLAIMS]

    def expect(what: str, trial, idx) -> None:
        nonlocal caught, ok
        got = {r[0] for r in evaluate(trial) if not r[1]}
        if {labs[i] for i in idx} <= got:
            caught += 1; print(f"  caught      audit 4: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  audit 4: {what}")

    muts = list(_A4_MUT) + [(19, None, None)]  # the printed kappa macro changed (values_inference.tex)
    for i, old, new in muts:
        if old is None:
            f, old, new = "values_inference.tex", "\\newcommand{\\jtMoneKappa}{2}", "\\newcommand{\\jtMoneKappa}{3}"
            if base[f].count(old) != 1:
                ok = False; print(f"  NOT FOUND   audit 4 mutation {old!r}"); continue
            trial = dict(base); trial[f] = base[f].replace(old, new)
            expect(f"B4-15: printed {new}", trial, (i,)); continue
        f = AUDIT4_CLAIMS[i][1]
        if base[f].count(old) != 1 or AUDIT4_CLAIMS[i][2].count(old) != 1:
            ok = False; print(f"  NOT FOUND   audit 4 mutation {old!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        expect(f"{labs[i].split()[0]}: {old} -> {new}", trial, (i,))
    rec = a4()
    items = list(A4_PINS)
    plants = [(f"{k}: pinned record text removed ({Path(A4_PINS[k][0][0]).name}:{A4_PINS[k][0][1]})",
               (lambda k: lambda d: d.__setitem__(A4_PINS[k][0][0], d[A4_PINS[k][0][0]].replace(
                   re.sub(r"\s+", " ", A4_PINS[k][0][2]), "")))(k),
               tuple(j for j, r in enumerate(AUDIT4_CLAIMS) if r[0].startswith(k + " ")))
              for k in items]
    plants += [
        ("B4-1: the tilt alpha default 0.2",
         lambda d: d.__setitem__("tilt_py", d["tilt_py"].replace('"--alpha", type=float, default=0.1', '"--alpha", type=float, default=0.2')),
         (0,)),
        ("B4-2: the ens1 mean max 0.7686",
         lambda d: d.__setitem__("docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md",
                                 d["docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md"].replace("0.7586 (0.0723)", "0.7686 (0.0723)")),
         (1,)),
        ("B4-15: the calibration's kappa 3",
         lambda d: d.__setitem__("docs/orchestration/RECORD-20261005-s5p-joint-5d-inference-result.md",
                                 d["docs/orchestration/RECORD-20261005-s5p-joint-5d-inference-result.md"].replace("(kappa = 2;", "(kappa = 3;")),
         (19,)),
        ("D03: the ledger's 3D residual 1.8508%",
         lambda d: d.__setitem__("VALIDATION_LEDGER.md", d["VALIDATION_LEDGER.md"].replace("`1.8408%` vs injected `18.061%`",
                                                                                          "`1.8508%` vs injected `18.061%`")),
         (23,)),
        ("D03: the run log's largest q3 deviation 0.979",
         lambda d: d.__setitem__("tag:nd-unfolding/ND_OMNIFOLD_RUN_LOG.md", d["tag:nd-unfolding/ND_OMNIFOLD_RUN_LOG.md"].replace(
             "[1.007, 0.989, 1.005,", "[1.007, 0.979, 1.005,")),
         (23,)),
        ("D03: the run log at the evidence tag has another blob",
         lambda d: d.__setitem__("tag:nd-unfolding/ND_OMNIFOLD_RUN_LOG.md", ""), (23,)),
        ("B4-4/B4-13: the evidence tag's file has another blob",
         lambda d: d.__setitem__("tag:2d-unfolding/HANDOFF_bkg_negweight/bkg_negweight_state.md", ""), (2, 11)),
    ]
    for what, plant, idx in plants:
        d = copy.deepcopy(rec)
        plant(d)
        if d == rec:
            ok = False; print(f"  NOT FOUND   audit 4 record plant {what}"); continue
        try:
            A4_OVERRIDE = d
            expect(f"record: {what}", dict(base), idx)
        finally:
            A4_OVERRIDE = None
    c, o = _absent_self_test(base, AUDIT4_ABSENT, "audit 4")
    return caught + c, ok and o


_A5_MUT = (  # (row index in AUDIT5_CLAIMS, old, new)
    (len(AUDIT5_CLAIMS) - 1, "Section~\\ref{recsec:repro} for its", "Section R10 for its"),
    (len(AUDIT5_CLAIMS) - 1, "for its Appendix~\\ref{app:reproducibility}.", "for its Appendices A--D."),
    (0, "The overall assessment failed on numerical stability on data", "The overall assessment passed on numerical stability on data"),
    (1, "The overall assessment fails on numerical stability on data.", "The overall assessment passes on numerical stability on data."),
    (1, "passes nominal closure with a pooled pull width of 1.02.", "passes nominal closure with a pooled pull width of 1.20."),
    (2, "sets the per-bin threshold of the flag rule set in advance.", "sets both thresholds of the flag rule set in advance."),
)


def _audit5_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Claims-audit batch 5: each sentence's meaning change, each item's first record pin removed, and the s5e
    verdict, pull width and B0 reference altered must fail the row(s) named; each withdrawn form re-inserted must fail.
    Returns (caught, ok)."""
    import copy
    global A4_OVERRIDE
    caught, ok = 0, True
    labs = [r[0] for r in AUDIT5_CLAIMS]

    def expect(what: str, trial, idx) -> None:
        nonlocal caught, ok
        got = {r[0] for r in evaluate(trial) if not r[1]}
        if {labs[i] for i in idx} <= got:
            caught += 1; print(f"  caught      audit 5: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  audit 5: {what}")

    for i, old, new in _A5_MUT:
        f = AUDIT5_CLAIMS[i][1]
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   audit 5 mutation {old!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        expect(f"{labs[i].split()[0]}: {old} -> {new}", trial, (i,))
    rec = a4()
    for i in range(2):
        _a5_json(rec, i)
    A, K = A5_RECEIPTS
    plants = [(f"{k}: pinned record text removed ({Path(A4_PINS[k][0][0]).name}:{A4_PINS[k][0][1]})",
               (lambda k: lambda d: d.__setitem__(A4_PINS[k][0][0], d[A4_PINS[k][0][0]].replace(
                   re.sub(r"\s+", " ", A4_PINS[k][0][2]), "")))(k),
               tuple(j for j, r in enumerate(AUDIT5_CLAIMS) if r[0].startswith(k + " ")))
              for k in ("B5-1", "B5-3")]  # B5-2 retired 2026-12-10 (App. A round 1)
    plants += [("s5e: the assessment verdict A_PASS", lambda d: d[A].__setitem__("verdict", "A_PASS"), (0, 1)),
               ("s5e: the pooled pull width 1.03", lambda d: d[A]["A2"].__setitem__("pooled_pull_sd", 1.03), (1,)),
               ("s5e: B0 passes K1 on the same seeds", lambda d: d[K]["K1"]["B0_criterion"].__setitem__("pass", True), (0, 1))]
    for what, plant, idx in plants:
        d = copy.deepcopy(rec)
        plant(d)
        if d == rec:
            ok = False; print(f"  NOT FOUND   audit 5 record plant {what}"); continue
        try:
            A4_OVERRIDE = d
            expect(f"record: {what}", dict(base), idx)
        finally:
            A4_OVERRIDE = None
    c, o = _absent_self_test(base, AUDIT5_ABSENT, "audit 5")
    return caught + c, ok and o


def _cite_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """B3-2b/c and ASC-1/2/3: each altered record must fail the row it names, and a meaning change in each sentence
    must fail it. Returns (caught, ok)."""
    import copy
    global CITE_OVERRIDE
    caught, ok = 0, True
    lab = {k: CITE_CLAIMS[i][0] for i, k in enumerate(("B2B", "B2C", "AS1", "AS2", "AS3"))}

    def failing(trial) -> set[str]:
        return {r[0] for r in evaluate(trial) if not r[1]}

    def expect(what, trial, keys) -> None:
        nonlocal caught, ok
        got = failing(trial) & set(lab.values())
        if {lab[k] for k in keys} <= got:
            caught += 1; print(f"  caught      cite: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  cite: {what} (failing {sorted(got)})")
    for k, f, old, new in (
            ("B2B", "records_r13_sec5.tex", "About $70\\%$ of the deficit", "About $90\\%$ of the deficit"),
            ("B2B", "records_r13_sec5.tex", "the prediction exceeds the data below", "the prediction falls below the data below"),
            ("B2C", "records_r13_sec5.tex", "show the same excess over that prediction in this", "show a larger excess over that prediction in this"),
            ("AS1", "records_r13_sec5.tex", "are $9.2\\%$ and $6.0\\%$ above the values", "are $9.2\\%$ and $6.3\\%$ above the values"),
            ("AS2", "records_r13_sec5.tex", "merges two of its $q_3$ bins", "matches one of its $q_3$ bins"),
            ("AS3", "records_r13_sec5.tex", "use different definitions of true", "use the same definitions of true"),
            ("AS3", "sec2_datasets.tex", "+ \\sum_\\gamma E_\\gamma .", "+ \\sum_\\gamma E_\\gamma + \\sum_{\\mathrm{other}} E_{\\mathrm{other}} ."),
            ("AS3", "sec2_datasets.tex", "(E_{\\pi^\\pm}-139.57\\,\\mathrm{MeV})", "(E_{\\pi^\\pm}-m_{\\pi^\\pm})"),
            ("AS3", "sec2_datasets.tex", "(E_{\\pi^\\pm}-139.57\\,\\mathrm{MeV})", "(E_{\\pi^\\pm}-135\\,\\mathrm{MeV})")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   cite mutation {old!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        expect(f"{k}: {old} -> {new}", trial, (k,))
    rec = cite_records()

    def setp(path, val):
        def f(d):
            x = d["ptp"]
            for p in path[:-1]:
                x = x[p]
            x[path[-1]] = val
        return f

    def setline(p, line, old, new):
        return lambda d: d["lines"][p].__setitem__(line - 1, d["lines"][p][line - 1].replace(old, new))
    for what, plant, keys in (
            ("the deficit share in range 0.60", setp(("range_share", "share"), 0.60), ("B2B",)),
            ("the largest share in [1.25,1.5)", setp(("largest_share_bin",), [1.25, 1.5]), ("B2B",)),
            ("Tune v1 below the data in the lowest pT bin", lambda d: d["ptp"]["profile"][0].__setitem__("tune_over_data", 0.98), ("B2B",)),
            ("the profile's total differs from B3-2's ratio", setp(("total_tune_over_data",), 0.8950), ("B2B",)),
            ("the profile JSON fails its pin", lambda d: d.__setitem__("ptp", {}), ("B2B", "B2C")),
            ("OmniFold/published 1.03 in one bin in range", lambda d: d["ptp"]["unfolded_vs_tune"][8].__setitem__("omnifold_over_published", 1.03), ("B2C",)),
            ("the excess shares differ by 0.04", setp(("excess_share_in_range", "omnifold_share_in_range"), 0.6581), ("B2C",)),
            ("RE-1's configuration (e) value 6.3", setline(ASC_RE1, 342, "| 9.2, 6.0 |", "| 9.2, 6.3 |"), ("AS1", "AS2")),
            ("the producer's q3 super-bins without the merge", setline(ASC_PY, 17, "0.4-0.6, 0.6-1.2}", "0.4-0.6, 0.6-0.9, 0.9-1.2}"), ("AS1", "AS2")),
            ("the producer's muon cut at 25", setline(ASC_PY, 53, "PZ_MU_MAX = 20.0", "PZ_MU_MAX = 25.0"), ("AS1", "AS2")),
            ("the supplement with three q3 bins in [0.6,1.2)",
             lambda d: d.__setitem__("q3_bins", sorted(set(d["q3_bins"]) - {(0.6, 0.9)} | {(0.6, 0.8), (0.8, 0.9)})), ("AS2",)),
            ("the reference's species list closed", setline(ASC_DEF, 55, "**OPEN** —", "**CLOSED** —"), ("AS3",)),
            ("the L7 disclosure says the definitions agree",
             setline(ASC_CLAIMS, 123, "define true E_avail differently", "define true E_avail identically"), ("AS3",))):
        d = copy.deepcopy(rec)
        plant(d)
        if d == rec:
            ok = False; print(f"  NOT FOUND   cite record plant {what}"); continue
        try:
            CITE_OVERRIDE = d
            expect(f"record: {what}", dict(base), keys)
        finally:
            CITE_OVERRIDE = None
    return caught, ok


def _ben_freeze_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """An edit before Ben's marker (anywhere in Secs. 1 to 3, the title, the abstract, or Sec. 4 above the marker), a
    second marker, a marker in Secs. 1 to 3, or a removed marker must fail BEN-FREEZE. An edit after the marker must pass
    every row. Returns (caught, ok). Since the 2027-01-01 re-pin the marker is in BEN_MARKER_FILE (Sec. 4)."""
    caught, ok = 0, True
    lab = ben_freeze_row(base)[0]
    si, mn, s2, s3, s4 = "sec_intro.tex", "main_note.tex", "sec2_datasets.tex", "sec3_strategy.tex", BEN_MARKER_FILE
    for what, f, old, new, must_fail in (
            ("before the marker: Sec. 1", si, "Oscillation probabilities depend on neutrino energy",
             "Oscillation probabilities depend strongly on neutrino energy", True),
            ("before the marker: a sentence appended to Sec. 1", si, None,
             "\nThis sentence is planted at the end of Sec. 1.\n", True),
            ("a marker put back into Sec. 1", si, None, "\n" + BEN_MARKER + "\n", True),
            ("before the marker: the title", mn, "\\title{An AI-Ready Multidimensional Measurement",
             "\\title{An AI-Ready Multi-Dimensional Measurement", True),
            ("before the marker: the abstract", mn, "\\begin{abstract}\n", "\\begin{abstract}\n%\n", True),
            ("before the marker: Sec. 2's subsection heading", s2, "\\subsection{Particle-level simulations}",
             "\\subsection{Particle-Level Simulations}", True),
            ("before the marker: a sentence appended to Sec. 2", s2, None,
             "\nThis sentence is planted at the end of Sec. 2.\n", True),
            ("a marker put back into Sec. 2", s2, None, "\n" + BEN_MARKER + "\n", True),
            ("before the marker: Sec. 3's heading", s3, "\\section{Measurement strategy}",
             "\\section{Measurement Strategy}", True),
            ("before the marker: a sentence appended to Sec. 3", s3, None, "\nThis sentence is planted at the end of Sec. 3.\n", True),
            ("a marker put back into Sec. 3", s3, None, "\n" + BEN_MARKER + "\n", True),
            ("before the marker: Sec. 4's heading", s4, "\\section{Closure tests}", "\\section{Closure Tests}", True),
            ("the marker removed", s4, BEN_MARKER + "\n", "\n", True),
            ("a second marker appended after the marker", s4, None, "\n" + BEN_MARKER + "\n", True),
            ("another day of the release on the title page", mn, "\\newcommand{\\notedate}{\\textbf{[date pending]}}", "\\newcommand{\\notedate}{2 January 2027}", False),
            ("the version on the title page", mn, "\\newcommand{\\noteversion}{Version 1}", "\\newcommand{\\noteversion}{Version 2}", True),
            ("after the marker: a sentence inserted right after it", s4, BEN_MARKER + "\n",
             BEN_MARKER + "\n\nThis sentence is planted after the marker.\n", False)):
        if old is not None and base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   ben-freeze plant {what}"); continue
        trial = dict(base); trial[f] = base[f] + new if old is None else base[f].replace(old, new)
        rows = evaluate(trial)
        failed = {r[0] for r in rows if not r[1]}
        if must_fail and lab in failed:
            caught += 1; print(f"  caught      ben-freeze: {what}")
        elif not must_fail and not failed:
            caught += 1; print(f"  passed      ben-freeze: {what} (every row passes)")
        else:
            ok = False; print(f"  WRONG       ben-freeze: {what} (failing {sorted(failed)})")
    lab = release_comments_row(base)[0]
    for f, plant in ((s2, "\nText. \\textbf{\\color{red}{why? --bpn}}\n"), ("sec5_xsec.tex", "\n{\\color{red}Too long. --bpn}\n"), (mn, "\nToo long. --bpn\n"), (s2, "\n\\new{A green sentence.}\n"),
                     (s3, "\nText. \\bencomment{why?} More.\n"), (s4, "\nText. \\jrb{Added.}\n"), ("sec6_conclusions.tex", "\n\\bpn{left off here}\n"), ("records_r19_sec2to6_20261231.tex", "\nText. \\gk{x}\n"),
                     ("sec5_xsec.tex", "\n% \\bpn{a remark in a source comment}\n")):
        trial = dict(base); trial[f] = base[f] + plant
        if lab in {r[0] for r in evaluate(trial) if not r[1]}:
            caught += 1; print(f"  caught      release-comments: a remark or a color put into {f}")
        else:
            ok = False; print(f"  NOT CAUGHT  release-comments: {f}")
    REMARK_FOLDER_PLANT["records-reorg/adds.tsv"] = "Text. \\jrb{Added.}\treason\tP"
    try:
        if release_comments_row(base)[1]:
            ok = False; print("  NOT CAUGHT  release-comments: a remark in another file of the folder")
        else:
            caught += 1; print("  caught      release-comments: a remark in another file of the folder")
    finally:
        REMARK_FOLDER_PLANT.clear()
    return caught, ok


def _r9_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """R9's rows: a meaning change in each sentence, an altered bib entry or note sentence, and each altered record
    must fail the row it names. Returns (caught, ok)."""
    import copy
    global R9_OVERRIDE
    caught, ok = 0, True
    lab = {k: R9_CLAIMS[i][0] for i, k in enumerate(("1", "2", "3", "4", "5", "6", "7"))}
    lab["GONE"] = "R9-GONE: the old Sec. 2 citation list and the unlicensed attributions are absent"

    def expect(what, trial, keys) -> None:
        nonlocal caught, ok
        got = {r[0] for r in evaluate(trial) if not r[1]} & set(lab.values())
        if {lab[k] for k in keys} <= got:
            caught += 1; print(f"  caught      r9: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  r9: {what} (failing {sorted(got)})")
    bib = "technote.bib"
    for k, f, old, new in (
            ("1", "records_r11_trim.tex", "reweighting of the NuMI simulation~\\cite{MINERvA:2016iqn} and an in situ", "reweighting of the NuMI simulation~\\cite{Valencia:2019nue} and an in situ"),
            ("2", "records_r11_trim.tex", "in the forward- and reverse-horn-current beams and on inverse muon decay", "in the forward-horn-current beam and on inverse muon decay"),
            ("2", "records_r11_trim.tex", "the version of the MINERvA Analysis Toolkit that we use loads", "the MINERvA Analysis Toolkit loads"),
            ("2", "records_r11_trim.tex", "R9 (2026-12-05): MAT commit 35097b65ab1680db8058f9ede18fecffdc3a1ea3,", "R9 (2026-12-05): MAT commit 35097b66ab1680db8058f9ede18fecffdc3a1ea3,"),
            ("3", "records_r11_trim.tex", "reports using the forward-horn-current neutrino--electron", "reports using the reverse-horn-current neutrino--electron"),
            ("4", "records_r13_sec5.tex", "reports constraining its flux prediction with the neutrino--electron", "reports constraining its flux prediction with the inverse-muon-decay"),
            ("5", "records_r13_sec5.tex", "integrates to $0.4\\%$ above ours", "integrates to $0.5\\%$ above ours"),
            ("5", "records_r13_sec5.tex", "Over 0--100~GeV, the constrained", "Over 0--120~GeV, the constrained"),
            ("6", "records_r13_sec5.tex", "None of the flux constructions we tested gives", "One of the flux constructions we tested gives"),
            ("7", "records_r13_sec5.tex", "These tests leave the $1.2\\%$ gap unexplained.", "These tests explain the $1.2\\%$ gap."),
            # Sec. 5 rewrite 2026-12-08: the absence list reads the note body, so the planted phrase follows the new sentence there
            # Ben's review round 2026-12-18: the Sec. 5.1 sentence now reads "The origin of the $1.2\\%$ difference remains unclear."
            ("GONE", "sec3_strategy.tex", "lists no such term.", "lists no such term. About a third of the difference comes from the flux constraint."),
            ("1", bib, "title   = {{Neutrino flux predictions for the NuMI beam}}", "title   = {{Neutrino flux predictions for the BNB}}"),
            ("3", bib, "eprint  = {1906.00111}", "eprint  = {1906.00112}"),
            ("3", "records_r11_trim.tex", "The exposure was taken with forward horn current.", "The exposure was taken with reverse horn current.")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   r9 mutation {old!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        expect(f"{k}: {old} -> {new}", trial, (k,))
    rec = _r9_load()

    def txt(key, old, new):
        return lambda d: d.__setitem__(key, d[key].replace(old, new))

    def row(i, field, val):
        return lambda d: next(r for r in d["cand"]["rows"] if r["id"] == i).__setitem__(field, val)
    for what, plant, keys in (
            ("the 35097b65 quote without RHC", txt("prov", "//Using the combined fhc+rhc+imd constraint", "//Using the combined fhc+imd constraint"), ("2",)),
            ("the record names the RHC and IMD papers", txt("prov", "None of these sources names the publications", "These sources name the publications"), ("2",)),
            ("Ref. [7]'s [19] is another paper", txt("ref7", "arXiv:1906.00111 [hep-ex]", "arXiv:2209.05540 [hep-ex]"), ("3", "4")),
            ("Ref. [7]'s constraint is not from the same beam", txt("ref7", "in the same beam [19]", "in the antineutrino beam [19]"), ("3", "4")),
            ("row V at +0.5%", row("V", "phi_cm2_per_pot", 6.2745e-08), ("5",)),
            ("row V over 0-120 GeV", row("V", "candidate", "Valencia 2019 published FHC-only nu-e constrained flux, 0-120 GeV"), ("5",)),
            ("the control off our integral", row("A", "phi_cm2_per_pot", 6.2440e-08), ("5",)),
            ("the Valencia fetch is not the 1906.00111 ancillary", txt("vfetch", "url: https://arxiv.org/src/1906.00111v3/anc/", "url: https://example.org/"), ("5",)),
            ("row E rounds to 6.32e-8", row("E", "phi_cm2_per_pot", 6.3204e-08), ("6", "7")),
            ("Ref. [7]'s value is 6.33e-8", txt("ref7", "which is 6.32 × 10^-8", "which is 6.33 × 10^-8"), ("6", "7")),
            ("our integral 1.4% below Ref. [7]", lambda d: d["cand"].__setitem__("ours", 6.2315e-08), ("5", "7")),
            ("each record fails its pin", lambda d: d.update({k: None for k in d}), ("2", "3", "4", "5", "6", "7"))):
        d = copy.deepcopy(rec)
        plant(d)
        if d == rec:
            ok = False; print(f"  NOT FOUND   r9 record plant {what}"); continue
        try:
            R9_OVERRIDE = d
            expect(f"record: {what}", dict(base), keys)
        finally:
            R9_OVERRIDE = None
    return caught, ok


def _r10_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """R10's rows: a meaning change in each sentence, an altered note passage, and each altered record must
    fail the row it names. Returns (caught, ok)."""
    import copy
    global R10_OVERRIDE
    caught, ok = 0, True
    keys = ("10-1", "10-2", "10-3", "10-4")
    lab = {k: R10_CLAIMS[i][0] for i, k in enumerate(keys)}

    def expect(what, trial, ks) -> None:
        nonlocal caught, ok
        got = {r[0] for r in evaluate(trial) if not r[1]} & set(lab.values())
        if {lab[k] for k in ks} <= got:
            caught += 1; print(f"  caught      r10: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  r10: {what} (failing {sorted(got)})")
    sc = "records_noteapp_supplementary.tex"
    for k, f, old, new in (
            ("10-1", "records_r13_sec5.tex", "$+0.12\\%$, $-0.85\\%$, and $+2.43\\%$, in the order", "$+0.12\\%$, $-0.85\\%$, and $+2.48\\%$, in the order"),
            ("10-2", "records_r13_sec5.tex", "require each difference to lie within twice its combined uncertainty", "require each difference to lie within its combined uncertainty"),
            ("10-3", "records_r13_sec5.tex", "agrees below a correlation of 0.98.", "agrees below a correlation of 0.99."),
            ("10-4", "records_r13_sec5.tex", "which are not public.", "which are public."),
            ("10-2", sc, "the two low-$p_T$ quadrants agree at every assumed correlation.", "the two low-$p_T$ quadrants agree at most assumed correlations."),
            ("10-3", "records_r11_trim.tex", "At high $p_T$ and high $p_\\parallel$, a fourth selects", "At high $p_T$ and low $p_\\parallel$, a fourth selects")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   r10 mutation {old!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        expect(f"{k}: {old} -> {new}", trial, (k,))
    rec = _r10_load()

    def q(k, path, val):
        def f(d):
            x = d["quad4"]["quadrants"][k]
            for p in path[:-1]:
                x = x[p]
            x[path[-1]] = val
        return f

    S16 = rec["quad4"]["quadrants"]["QD"]["sixteen"]["S16"]
    for what, plant, ks in (
            ("QD's sixteen-cell sum 0.1% higher", q("QD", ("sixteen", "S16"), S16 * 1.001), ("10-1",)),
            ("a failed QUAD4 control", lambda d: next(iter(d["quad4"]["controls"].values())).__setitem__("pass", False), ("10-1",)),
            ("QUAD4's rule string at 2.5 sigma", lambda d: d["quad4"].__setitem__("rule", d["quad4"]["rule"].replace("|d| <= 2 sqrt", "|d| <= 2.5 sqrt")), ("10-2",)),
            ("QUAD4's code without the two-sigma line", lambda d: d.__setitem__("qcode", d["qcode"].replace("lo, hi = 2 * abs", "lo, hi = 2.5 * abs")), ("10-2",)),
            ("QC's difference at three combined sigma", q("QC", ("d",), 3 * (rec["quad4"]["quadrants"]["QC"]["sixteen"]["sigma16"] ** 2 + rec["quad4"]["quadrants"]["QC"]["published"]["sigma"] ** 2) ** 0.5), ("10-3",)),
            ("QD's recorded rho* 0.99", q("QD", ("rho_star",), 0.99), ("10-3",)),
            ("the design says the universes are public", lambda d: d.__setitem__("qdesign", d["qdesign"].replace("replicas are not public", "replicas are public")), ("10-4",)),
            ("each record fails its pin", lambda d: d.update({k: None for k in d}), ("10-1", "10-2", "10-3", "10-4"))):
        d = copy.deepcopy(rec)
        plant(d)
        if d == rec:
            ok = False; print(f"  NOT FOUND   r10 record plant {what}"); continue
        try:
            R10_OVERRIDE = d
            expect(f"record: {what}", dict(base), ks)
        finally:
            R10_OVERRIDE = None
    return caught, ok


def _r11_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """R11 v4's rows: a meaning change in each sentence and each altered record must fail the row it names."""
    import copy
    global R11_OVERRIDE
    caught, ok = 0, True
    lab = {i + 1: R11_SENT[i][0] for i in range(len(R11_SENT))}
    lab["GONE"] = "R11-GONE: no withdrawn label, no 'DIS' or 'multinucleon', region b's z kept at two decimals"

    def expect(what, trial, ks) -> None:
        nonlocal caught, ok
        got = {r[0] for r in evaluate(trial) if not r[1]} & set(lab.values())
        if {lab[k] for k in ks} <= got:
            caught += 1; print(f"  caught      r11: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  r11: {what} (failing {sorted(got)})")
    for k, old, new in (
            (1, "result is 1.13 times that of", "result is 1.12 times that of"),
            (2, "removes the common normalization, including", "keeps the common normalization, including"),
            (3, "for proton, meson, electromagnetic and other deposits", "for proton and meson deposits"),
            (4, "and its prior-shape and run-period terms, which", "and its run-period term, which"),
            (5, "No coverage test has been made for this uncertainty.", "A coverage test has been made for this uncertainty."),
            (6, "none of the four regions has a share that differs", "one of the four regions has a share that differs"),
            (17, "We examine four regions:", "We examine five regions:"),
            (7, "the result's share of the total is 0.181 with", "the result's share of the total is 0.191 with"),
            (7, "($z=-0.28$, not a calibrated significance)", "($z=-0.38$, not a calibrated significance)"),
            (8, "a share $3.3\\%\\pm2.3\\%$ (relative) below", "a share $3.3\\%\\pm1.3\\%$ (relative) below"),
            (9, "chiefly the proton response, changed that", "chiefly the meson response, changed that"),
            (10, "($z=0.21$, not a calibrated significance)", "($z=0.31$, not a calibrated significance)"),
            (11, "is nominally $5.4\\%$ above Tune v1's 0.361", "is nominally $6.4\\%$ above Tune v1's 0.361"),
            (11, "($z=1.95$, not a calibrated significance)", "($z=1.85$, not a calibrated significance)"),
            (12, "chiefly the meson response, changed that", "chiefly the proton response, changed that"),
            (13, "This share lies close to the two-uncertainty threshold.", "This share lies far from the two-uncertainty threshold."),
            (14, "gives a low-recoil share of 0.172, also", "gives a low-recoil share of 0.182, also"),
            (15, "These $z$ values are not calibrated significances.", "These $z$ values are calibrated significances."),
            (16, "contained the truth in \\fvval{ll5d-njoint-min} to", "contained the truth in \\fvval{ll5d-njoint-max} to"),
            ("GONE", "This share lies close to the two-uncertainty threshold.", "This share lies close to the two-uncertainty threshold, a kinematic excess."),
            ("GONE", "in each of these four regions is consistent", "in each region is consistent")):
        if base["records_r13_sec5.tex"].count(old) != 1:  # Sec. 5 rewrite 2026-12-08: R11's rows read the records copy
            ok = False; print(f"  NOT FOUND   r11 mutation {old!r}"); continue
        trial = dict(base); trial["records_r13_sec5.tex"] = base["records_r13_sec5.tex"].replace(old, new)
        expect(f"{k}: {old} -> {new}", trial, (k,))
    rec = _r11_load()

    def rp(r, f, v):
        return lambda d: d["resp"]["resp"]["regions"][r].__setitem__(f, v)

    def sh(r, f, v):
        return lambda d: d["shape"]["shape"]["regions"][r].__setitem__(f, v)
    for what, plant, ks in (
            ("total ratio 1.14", lambda d: d["shape"]["shape"]["total"].__setitem__("f_T_over_g_T_tune", 1.14), (1,)),
            ("the share caveat without the cancellation", lambda d: d["shape"]["shape"].__setitem__("caveat", d["shape"]["shape"]["caveat"].replace("cancels in each share", "remains in each share")), (2,)),
            ("three response species", lambda d: d["resp"]["resp"]["regions"]["a"]["species_share_shift_rel"].pop("other"), (3,)),
            ("the caveat without the prior-shape omission", lambda d: d["resp"]["resp"].__setitem__("caveat", d["resp"]["resp"]["caveat"].replace("without the inflation, prior-shape or run-period terms", "without the inflation or run-period terms")), (4,)),
            ("the caveat with a coverage test", lambda d: d["resp"]["resp"].__setitem__("caveat", d["resp"]["resp"]["caveat"].replace("and without a coverage test", "and with a coverage test")), (5, 15)),
            ("region b at z 2.05", rp("b", "z_shape_combined_tune", 2.05), (6, 11, 13)),
            ("region a's share 0.191", rp("a", "r", 0.191), (7,)),
            ("a1's double ratio 0.957", rp("a1", "double_ratio_tune", 0.957), (8,)),
            ("a1's field class unchanged", rp("a1", "class_changed_by_response", False), (9,)),
            ("a2 at z 1.21", rp("a2", "z_shape_combined_tune", 1.21), (10,)),
            ("b's field share sigma 1.2%", sh("b", "rel_sigma_r", 0.012), (12,)),
            ("b's largest species shift protons", lambda d: d["resp"]["resp"]["regions"]["b"]["species_share_shift_rel"].__setitem__("proton", -0.05), (12,)),
            ("NuWro also printed for b", lambda d: d["shape"]["shape"]["regions"]["b"]["printed_predictions"].append("nuwro_ch"), (14,)),
            ("region a's definition at E_avail < 0.8", lambda d: d["regions"]["regions"]["regions"]["a"]["definition"].__setitem__("eavail", [0.0, 0.8]), (7,)),
            ("a fifth region in the response record", lambda d: d["resp"]["resp"]["regions"].__setitem__("c1", dict(d["resp"]["resp"]["regions"]["a"])), (17,)),
            ("each record fails its pin", lambda d: d.update({k: None for k in d}), (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17))):
        d = copy.deepcopy(rec)
        plant(d)
        if d == rec:
            ok = False; print(f"  NOT FOUND   r11 record plant {what}"); continue
        try:
            R11_OVERRIDE = d
            expect(f"record: {what}", dict(base), ks)
        finally:
            R11_OVERRIDE = None
    return caught, ok


def _cpub_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """The C-PUBLISH guard: a moved anchor sentence, a duplicated anchor, a missing or altered manifest and an empty
    site list must each fail. Returns (caught, ok)."""
    global CPUB_OVERRIDE
    caught, ok = 0, True
    l1 = "C-PUBLISH-1: the C-PUBLISH manifest is the pinned one (CPUB_SHA)"
    l2 = "C-PUBLISH-2: every manifest anchor occurs exactly once in text()"

    def expect(what, trial, labs) -> None:
        nonlocal caught, ok
        got = {r[0] for r in evaluate(trial) if not r[1]} & {l1, l2}
        if set(labs) <= got:
            caught += 1; print(f"  caught      c-publish: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  c-publish: {what} (failing {sorted(got)})")
    s6 = "sec6_conclusions.tex"
    for what, f, old, new in (
            ("a real anchor sentence moved (literal:26, sec6)", s6, "differ by more than the variations they share can explain",
             "differ by no more than the variations they share can explain"),
            ("an anchor duplicated (literal:47's 0.172 sentence, sec5)", "records_r13_sec5.tex", "gives a low-recoil share of 0.172, also within two uncertainties",
             "gives a low-recoil share of 0.172, also within two uncertainties (gives a low-recoil share of 0.172, also within two uncertainties)")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   c-publish mutation {old!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        expect(what, trial, (l2,))
    m = cpub_manifest()
    lines = m.split("\n")
    k = lines[0].split("\t").index("note_sites")
    drop = next(i for i, r in enumerate(lines) if i and r and r.split("\t")[k] not in ("-", ""))
    emptied = "\n".join([lines[0]] + ["\t".join(c if i != k else "-" for i, c in enumerate(r.split("\t"))) for r in lines[1:] if r]) + "\n"
    for what, plant, labs in (
            ("the site list emptied (fails closed, never passes on an empty list)", emptied, (l2,)),
            ("one row with sites dropped (site count differs from the pin)",
             "\n".join(l for i, l in enumerate(lines) if i != drop), (l2,))):
        try:
            CPUB_OVERRIDE = plant
            expect(what, dict(base), labs)
        finally:
            CPUB_OVERRIDE = None
    for what, raw in (("the manifest missing", None), ("the manifest altered by one byte", m.encode()[:-1] + b"X")):
        _cpub_raw.cache_clear()
        orig = globals()["_cpub_raw"]
        globals()["_cpub_raw"] = (lambda r=raw: r)
        try:
            expect(what, dict(base), (l1, l2))
        finally:
            globals()["_cpub_raw"] = orig
            _cpub_raw.cache_clear()
    return caught, ok


def _ibucov_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Each IBUCOV row must fail when its sentence changes by one word, and each README section pin when that section
    changes. Plants are located by digest so that this file quotes none of the sentences. Returns (caught, ok)."""
    global IBUCOV_README_OVERRIDE
    caught, ok = 0, True
    labs = [r[0] for r in IBUCOV_ROWS]

    def failing(trial) -> set:
        return {r[0] for r in ibucov_claims(trial) if not r[1]}
    if failing(dict(base)):
        print(f"  NOT CLEAN   ibucov control: {sorted(failing(dict(base)))}"); return 0, False
    for lab, f, digest, _ in IBUCOV_ROWS:
        body = " ".join(re.sub(r"\\phantomsection|\\label\{[^}]*\}", " ", text(f, base)).split())
        sent = next((s for s in re.split(r"(?<=\.)\s+", body) if hashlib.sha256(s.encode()).hexdigest() == digest), None)
        words = sent.split(" ") if sent else []
        hit = [w for w in words if len(w) > 3 and w.isalpha() and base[f].count(w) >= 1]
        planted = False
        for w in hit:   # the first word whose replacement changes exactly this sentence's digest
            trial = dict(base)
            k = base[f].find(sent.split(w)[0][-20:] + w) if len(sent.split(w)[0]) >= 20 else -1
            if k < 0:
                continue
            k += len(sent.split(w)[0][-20:])
            trial[f] = base[f][:k] + w.upper() + base[f][k + len(w):]
            if lab in failing(trial):
                caught += 1; planted = True; print(f"  caught      ibucov: one word of {lab.split(':')[0]}'s sentence changed")
                break
        if not planted:
            ok = False; print(f"  NOT CAUGHT  ibucov: {lab.split(':')[0]} sentence plant")
    real = (STATE / IBUCOV_README).read_text()
    for n in IBUCOV_SECTIONS:
        i = real.find("\n## " + n); j = real.find("\n## ", i + 1); j = j if j >= 0 else len(real)
        try:
            IBUCOV_README_OVERRIDE = real[:j] + " planted" + real[j:]
            got = failing(dict(base)); want = {r[0] for r in IBUCOV_ROWS if n in r[3]}
            if want and want <= got:
                caught += 1; print(f"  caught      ibucov: README section {n!r} altered")
            else:
                ok = False; print(f"  NOT CAUGHT  ibucov: README section {n!r} altered (failing {sorted(got)})")
        finally:
            IBUCOV_README_OVERRIDE = None
    return caught, ok


def _r7_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """R7's rows: a meaning change in each sentence, an altered source passage, and each altered record must fail the
    row it names. Returns (caught, ok)."""
    import copy
    global R7_T3_OVERRIDE, GENRESID_OVERRIDE
    caught, ok = 0, True
    lab = {k: R7_CLAIMS[i][0] for i, k in enumerate(("S1", "S1c", "S1b", "S2", "S3a", "S3b", "S3c", "S3d", "S5", "S5b", "S5c", "S5d"))}
    lab["GONE"] = "R7-GONE: the replaced R7 wording is absent from the body"

    def expect(what, trial, keys) -> None:
        nonlocal caught, ok
        got = {r[0] for r in evaluate(trial) if not r[1]} & set(lab.values())
        if {lab[k] for k in keys} <= got:
            caught += 1; print(f"  caught      r7: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  r7: {what} (failing {sorted(got)})")
    s6, sc = "sec6_conclusions.tex", "records_noteapp_supplementary.tex"
    for k, f, old, new in (
            ("S1", "records_r13_sec5.tex", "In several cells the difference is much smaller", "In every cell the difference is much smaller"),
            ("S1", "records_r13_sec5.tex", "In cells R08 and R14 it is more than twice the per-cell", "In cells R08 and R14 it is more than three times the per-cell"),
            ("S1b", "records_r13_sec5.tex", "In cells R08 and R14 it is more than twice", "In cells R08 and R12 it is more than twice"),
            ("S2", "records_r13_sec5.tex", "These same inputs fix reconstructed $W$.", "These same inputs fix true $W$."),
            ("S2", "records_r13_sec5.tex", "with the muon momentum to estimate $q_3$,", "with the hadron energy to estimate $q_3$,"),
            ("S2", "sec2_datasets.tex", "E_\\nu^{\\mathrm{reco}} &= E_\\mu+q_0^{\\mathrm{reco}},", "E_\\nu^{\\mathrm{reco}} &= E_\\mu+E_{\\mathrm{avail}},"),
            ("S3a", "records_r12_sec4.tex", "lowers $\\rho$ about as much as giving every event", "lowers $\\rho$ less than giving every event"),
            ("S3b", "records_r12_sec4.tex", "true weights for every event remove only part of the shortfall", "true weights for every event remove all of the shortfall"),
            ("S3c", "records_r12_sec4.tex", "The two truths therefore point to different limits", "The two truths therefore establish different limits"),
            ("S3d", sc, "including the \\fvval{h2-nsupported} supported joint boxes", "except the \\fvval{h2-nsupported} supported joint boxes"),
            ("S5", "sec4_closure.tex", "an error of at most $2.1\\%$ of the cross section", "an error of at most $0.59\\%$ of the cross section"),
            ("S5", "sec4_closure.tex", ", whether the first step's weights were learned or exact", ""),
            ("S5", "sec4_closure.tex", "In the last iteration, the regressor added an error", "The regressor added an error"),
            ("S5d", "sec4_closure.tex", "less than $0.1\\%$ of the cross section", "less than $0.05\\%$ of the cross section"),
            ("S5c", "sec4_closure.tex", "The resulting error is less than $0.5\\%$", "The resulting error is less than $0.05\\%$"),
            ("S5b", "sec4_closure.tex", "would remove less than half of it", "would remove most of it"),
            ("GONE", s6, "In the GiBUU hybrid and $q_3$ distortion tests,", "Adding an observable need not add detector information. In the GiBUU hybrid and $q_3$ distortion tests,"),
            ("GONE", "sec5_xsec.tex", "We do not know why the data exceed the prior.", "The two results share data and much of the flux model, so the comparison is descriptive."),
            ("S1c", "records_r20_sec1to6_202701.tex", "The covariances give no calibrated significance for comparisons",
             "The covariances give calibrated significance for comparisons"),
            ("S3c", "records_r12_sec4.tex", "consistent with those two mechanisms, but they do not prove them.", "consistent with those two mechanisms, which they prove."),
            ("S3d", sc, "Coarsening the reporting grid leaves substantial dependence on the starting model.", "Coarsening the reporting grid removes the dependence on the starting model."),
            ("S2", "sec2_datasets.tex", "\\label{eq:transfer-mass-reco}", "\\label{eq:transfer-mass-reco-x}")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   r7 mutation {old!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        expect(f"{k}: {old.strip()} -> {new.strip()}", trial, (k,))

    gr = genresid_record()

    def resid(p, c, ratio):
        def f(d):
            x = next(x for x in d["series"] if x["name"] == p)
            x["residual_pct"][c] = -ratio * d["relative_sigma_reported_pct"][c]
        return f

    def several(d):
        for c in ("R09", "R10", "R11"):
            resid("genie_mec", c, 1.1)(d)
    for what, plant, keys in (
            ("GENIE+MEC at 1.9 sigma in R14", resid("genie_mec", "R14", 1.9), ("S1", "S1b")),
            ("all three above 2 sigma in R12 too", resid("genie_mec", "R12", 2.1), ("S1", "S1b")),
            ("GENIE+MEC below 1 sigma in only two cells", several, ("S1",)),
            ("the values file under another covariance", lambda d: d.__setitem__("covariance", "C_total"), ("S1", "S1b"))):
        d = copy.deepcopy(gr)
        plant(d)
        if d == gr:
            ok = False; print(f"  NOT FOUND   r7 values plant {what}"); continue
        try:
            GENRESID_OVERRIDE = d
            expect(f"values: {what}", dict(base), keys)
        finally:
            GENRESID_OVERRIDE = None
    met = v2rec("missed")

    def reading(arm, truth, cell, **kw):
        return lambda d: next(r for r in d["part_a"]["readings"] if (r["arm"], r["truth"], r["cell"]) == (arm, truth, cell)).update(kw)

    def iteration(quantity, f):
        return lambda d: next(x for x in d["part_a"]["by_iteration"] if (x["arm"], x["truth"], x["quantity"], x["iteration"]) == ("B0", "gibuu", quantity, 5)).update(f)
    for what, plant, keys in (
            ("the record fails its pin", lambda d: d.clear(), ("S5", "S5b", "S5c", "S5d")),
            ("a fourth case beyond the limit", reading("OD", "gibuu", "R00", x=1.5, h=0.1, verdict="doesn't"), ("S5",)),
            ("a verdict that its numbers do not give", reading("OD", "gibuu", "R02", verdict="works"), ("S5",)),
            ("the largest case 2.3%", reading("OD", "q3", "R11", x=-2.3), ("S5",)),
            ("the transfer's part beyond the limit in one region", reading("B0", "q3", "R11", x=-1.4, h=0.1, verdict="doesn't"), ("S5",)),
            ("the transfer's part 0.65% in one region, within the limit", reading("B0", "q3", "R11", x=-0.65), ("S5",)),
            ("a reading missing", lambda d: d["part_a"]["readings"].pop(), ("S5",)),
            ("the nominal control failed", lambda d: d["part_a"]["nominal_control"].update(failed=True), ("S5",)),
            ("the assumption costs 1.1% in R11", lambda d: d["part_b"]["readings"][11].update(b=1.05), ("S5c",)),
            ("the assumption costs 0.55% in R11 before the noise is taken out", lambda d: d["part_b"]["readings"][11].update(b_raw=0.4, h=0.15), ("S5c",)),
            ("0.12% from the fine bins with few selected events", lambda d: next(x for x in d["part_a"]["by_iteration"] if (x["arm"], x["truth"], x["quantity"], x["iteration"]) == ("B0", "q3", "unsupported", 1))["mean"].__setitem__(8, 0.12), ("S5d",)),
            ("66 variations", lambda d: d["part_b"]["variations"].pop(), ("S5c",)),
            ("a perfect transfer removes 60%", lambda d: d["part_a"]["S"].update(mean=0.6), ("S5b",)),
            ("the inherited part 40% of the error", lambda d: iteration("inherited", {"mean": [0.4 * y for y in next(
                x["mean"] for x in met["part_a"]["by_iteration"] if (x["arm"], x["truth"], x["quantity"], x["iteration"]) == ("B0", "gibuu", "whole", 5))]})(d), ("S5b",))):
        d = copy.deepcopy(met)
        plant(d)
        if d == met:
            ok = False; print(f"  NOT FOUND   r7 missed-event plant {what}"); continue
        try:
            V2_OVERRIDE["missed"] = d
            expect(f"missed-event test: {what}", dict(base), keys)
        finally:
            V2_OVERRIDE.pop("missed", None)
    t3 = _t3_load()

    def setrho(key, val):
        return lambda d: d["rho"].__setitem__(key, val)
    for what, plant, keys in (
            ("the missed-event arm at the hybrid leaves rho 0.060", setrho("MO/A7_gibuu", 0.060), ("S3a",)),
            ("the missed-event arm at the hybrid has no effect", lambda d: d["TR-1"]["A7_gibuu"].__setitem__("MO", "no effect"), ("S3a", "S5b")),
            ("every event's true weight at the tilt leaves rho above B0", setrho("OP/q3", 0.170), ("S3b",)),
            ("every event's true weight at the tilt leaves rho below its threshold", setrho("OP/q3", 0.040), ("S3b",)),
            ("step 2 carries the truth at the tilt", lambda d: d["TR-2"].__setitem__("q3", "step 2 carries the truth"), ("S3b",)),
            ("the hybrid's label without the misses", lambda d: d["labels"].__setitem__("A7_gibuu", []), ("S3c",)),
            ("the readout fails its pin", None, ("S3a", "S3b", "S3c", "S5b"))):
        d = copy.deepcopy(t3)
        if plant is None:
            d = {"rho": {}, "TR-1": {}, "TR-2": {}, "labels": {}, "bars": {}, "verdict": None}
        else:
            plant(d)
        if d == t3:
            ok = False; print(f"  NOT FOUND   r7 readout plant {what}"); continue
        try:
            R7_T3_OVERRIDE = d
            expect(f"readout: {what}", dict(base), keys)
        finally:
            R7_T3_OVERRIDE = None
    return caught, ok


def _lit_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """The literature passage: a meaning change, a wrong Search sha, a missing read record and a changed DOI must
    each fail the row. Returns (caught, ok)."""
    import copy
    global LIT_OVERRIDE
    caught, ok = 0, True
    lab = LIT_CLAIMS[0][0]

    def bad(trial) -> bool:
        return not dict((r[0], r[1]) for r in evaluate(trial))[lab]

    f = "sec6_conclusions.tex"
    for what, old, new in (
            ("the absence claim made universal", "a check we did not find in the measurements we examined.",
             "a check no other measurement reports."),
            ("the Search line's sha changed", f"@ {LIT_SEARCH_SHA}", "@ 0000000deadb")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   LIT mutation {old!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        if bad(trial):
            caught += 1; print(f"  caught      LIT: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  LIT: {what}")
    rec = lit()
    for what, plant in (
            ("a read record missing", lambda d: d["records"].remove("lit-sentence/codex2/out.txt")),
            ("a DOI changed", lambda d: d.__setitem__("bib", d["bib"].replace('doi = "10.1103/wcn1-4tyl"', 'doi = "10.1103/wcn1-4tyz"'))),
            ("the NOvA title's vector arrow lost", lambda d: d.__setitem__("bib", d["bib"].replace("d|\\vec{q}|dE", "d|q|dE")))):
        d = copy.deepcopy(rec)
        plant(d)
        if d == rec:
            ok = False; print(f"  NOT FOUND   LIT record plant {what}"); continue
        try:
            LIT_OVERRIDE = d
            if bad(dict(base)):
                caught += 1; print(f"  caught      LIT record: {what}")
            else:
                ok = False; print(f"  NOT CAUGHT  LIT record: {what}")
        finally:
            LIT_OVERRIDE = None
    return caught, ok


def _batch3_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Batch 3's new sentences: each altered sentence, each broken pointer structure and each altered record must fail
    the row(s) it names; A1's and N3's sentences planted in each other's file change no row. Returns (caught, ok)."""
    import copy
    global AUDIT2_OVERRIDE, OOFVC_OVERRIDE, PTMC_OVERRIDE
    caught, ok = 0, True
    lab = {k: BATCH3_CLAIMS[i][0] for i, k in enumerate(("N3", "N1", "C1a", "C1b", "A41", "B310"))}

    def failing(trial) -> set[str]:
        return {r[0] for r in evaluate(trial) if not r[1]}

    def expect(what: str, trial, keys) -> None:
        nonlocal caught, ok
        want = {lab[k] for k in keys}
        got = failing(trial) & set(lab.values())
        if want <= got:
            caught += 1; print(f"  caught      batch 3: {what}")
        else:
            ok = False; print(f"  NOT CAUGHT  batch 3: {what} (failing {sorted(got)})")

    def edit(f: str, old: str, new: str):
        t = base[f]
        if t.count(old) != 1:
            return None
        trial = dict(base); trial[f] = t.replace(old, new)
        return trial

    for k, f, old, new in (  # two meaning changes per sentence
            ("N3", "records_r12_sec4.tex", "event-weight variations, and apply the normalization", "event-weight variations, and draw the normalization"),
            ("N3", "records_r12_sec4.tex", "as surrogates on their unfolded outputs, as the records companion", "as surrogates on their pseudo-data, as the records companion"),
            ("N1", "records_r13_sec5.tex", "gives the ten-iteration paired tests", "gives the five-iteration paired tests"),
            ("N1", "records_r13_sec5.tex", "under this reclassification and under the production convention.", "under this reclassification only."),
            ("C1a", "records_noteapp_supplementary.tex", "also considers an alternative to the production convention.", "also adopts an alternative to the production convention."),
            ("C1a", "records_noteapp_supplementary.tex", "Appendix~\\ref{app:muon-comparison-details} also considers", "Section~\\ref{sec:coverage-tunes} also considers"),
            ("C1b", "records_noteapp_supplementary.tex", "It reclassifies as signal the selected", "It reclassifies as background the selected"),
            ("C1b", "records_noteapp_supplementary.tex", "whose true muon is in the reported $p_T$--$p_\\parallel$ range.", "whatever their true muon."),
            ("A41", "records_noteapp_statmethods.tex", "each use an ensemble of pseudo-experiments at held-out tunes.", "each use an ensemble of pseudo-experiments at the nominal tune."),
            ("A41", "records_noteapp_statmethods.tex", "The muon cross-section test of Section~\\ref{sec:coverage-tunes}", "The muon cross-section test of Section~\\ref{sec:results-benchmarks}"),
            ("B310", "records_r12_sec4.tex", "gives the per-bin and joint results for the muon cross section.", "gives the per-bin results for the muon cross section."),
            ("B310", "records_r12_sec4.tex", "Section~\\ref{sec:coverage-tunes} gives the per-bin", "Section~\\ref{sec:results-benchmarks} gives the per-bin")):
        trial = edit(f, old, new)
        if trial is None:
            ok = False; print(f"  NOT FOUND   batch 3 mutation {old!r}"); continue
        expect(f"{k}: {old} -> {new}", trial, (k,))
    for what, f, old, new, keys in (  # pointer structure
            ("a subsection between A.4.1's label and A1/A2", "records_noteapp_statmethods.tex", "\\label{app:closure-interval-diagnostics}",
             "\\label{app:closure-interval-diagnostics} \\subsection{Planted}", ("N3",)),
            ("C.1's label renamed", "records_noteapp_supplementary.tex", "\\label{app:additional-2d-comparisons}", "\\label{app:planted}", ("N1",)),
            ("a subsection between App. A.4's label and its results", "appD_reproducibility.tex", "\\label{app:closure-checks}",
             "\\label{app:closure-checks} \\subsection{Planted}", ("A41", "B310"))):
        trial = edit(f, old, new)
        if trial is None:
            ok = False; print(f"  NOT FOUND   batch 3 plant {what}"); continue
        expect(what, trial, keys)
    trial = dict(base); trial["sec4_closure.tex"] = base["sec4_closure.tex"] + "\n\\label{app:muon-comparison-details}\n"
    expect("app:muon-comparison-details defined twice", trial, ("C1a",))
    a2, oo, pt = audit2(), oofvc(), ptmc()
    for what, which, plant, keys in (  # records
            ("OOFVC: every moved row counted, not only true muons in the grid", "oofvc",
             lambda d: d.__setitem__("decl", d["decl"].replace("Only rows whose true muon is in the grid are included (step 3).",
                                                                "All moved rows are included (step 3).")), ("C1b",)),
            ("PTMC: R is not OOFVC's reclassification", "ptmc",
             lambda d: d.__setitem__("decl", d["decl"].replace("**R** is OOFVC's reclassification", "**R** is a new counting")),
             ("N1",)),
            ("LL5D: detector bands not drawn", "audit2",
             lambda d: d.__setitem__("ll5d", d["ll5d"].replace("| **detector** | each of the 4 bands at either universe",
                                                              "| **detector** | none of the 4 bands")), ("N3", "A41"))):
        d = copy.deepcopy({"oofvc": oo, "ptmc": pt, "audit2": a2}[which])
        plant(d)
        if d == {"oofvc": oo, "ptmc": pt, "audit2": a2}[which]:
            ok = False; print(f"  NOT FOUND   batch 3 record plant {what}"); continue
        try:
            if which == "oofvc": OOFVC_OVERRIDE = d
            elif which == "ptmc": PTMC_OVERRIDE = d
            else: AUDIT2_OVERRIDE = d
            expect(f"record: {what}", dict(base), keys)
        finally:
            OOFVC_OVERRIDE = PTMC_OVERRIDE = AUDIT2_OVERRIDE = None
    trial = dict(base)  # A1's sentence in sec5 and N3's in appA: no row changes
    n3 = BATCH3_CLAIMS[0][2]
    trial["sec5_xsec.tex"] = base["sec5_xsec.tex"] + "\n" + _B3_A1 + "\n"
    trial["records_noteapp_statmethods.tex"] = base["records_noteapp_statmethods.tex"] + "\n" + n3 + "\n"
    before = {r[0]: r[1] for r in evaluate(dict(base))}
    after = {r[0]: r[1] for r in evaluate(trial)}
    if before == after:
        caught += 1; print("  passed      batch 3: A1 in sec5 and N3 in appA change no row (full sentences, own files)")
    else:
        ok = False; print(f"  CHANGED     batch 3: cross-plant moved rows {[k for k in before if before[k] != after[k]]}")
    c, o = _absent_self_test(base, BATCH3_ABSENT, "batch 3")
    return caught + c, ok and o

def _absent_self_test(base: dict[str, str], rows, tag: str) -> tuple[int, bool]:
    """Each withdrawn phrase re-inserted into its home file, its pre-move home (ABSENT_MOVED_FROM) and one unrelated
    file must fail its row. Returns (caught, ok)."""
    caught, ok = 0, True
    for lab, home, phrase in rows:
        targets = [home] + ([ABSENT_MOVED_FROM[lab]] if lab in ABSENT_MOVED_FROM else []) + [ABSENT_UNRELATED]
        for f in targets:
            trial = dict(base)
            trial[f] = base[f] + "\n" + phrase + ".\n"
            if dict((r[0], r[1]) for r in evaluate(trial))[lab]:
                print(f"  NOT CAUGHT  {tag}: withdrawn phrase back in {f}"); ok = False
            else:
                caught += 1; print(f"  caught      {tag}: withdrawn phrase back in {f}")
    return caught, ok


def _absent_exemption_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """An exemption lets its phrase stand in its named file only: there the row passes, elsewhere it still fails, and a
    home file outside the scope fails closed."""
    caught, ok = 0, True
    lab, home, phrase = AUDIT1_ABSENT[0]
    saved = dict(ABSENT_EXEMPT)
    try:
        ABSENT_EXEMPT[phrase] = ((ABSENT_UNRELATED, "self-test: a planted exemption"),)
        trial = dict(base)
        trial[ABSENT_UNRELATED] = base[ABSENT_UNRELATED] + "\n" + phrase + ".\n"
        if not dict((r[0], r[1]) for r in evaluate(trial))[lab]:
            print(f"  WRONGLY FAILED  ABSENT exemption: {phrase!r} in the exempted {ABSENT_UNRELATED}"); ok = False
        else:
            caught += 1; print(f"  passed      ABSENT exemption: the phrase stands in its exempted file {ABSENT_UNRELATED}")
        trial[home] = base[home] + "\n" + phrase + ".\n"
        if dict((r[0], r[1]) for r in evaluate(trial))[lab]:
            print(f"  NOT CAUGHT  ABSENT exemption leaked to {home}"); ok = False
        else:
            caught += 1; print(f"  caught      ABSENT exemption does not cover {home}")
    finally:
        ABSENT_EXEMPT.clear(); ABSENT_EXEMPT.update(saved)
    row = absent_row(lab, "no_such_file.tex", phrase, base)
    if row[1]:
        print("  NOT CAUGHT  ABSENT home file outside the scope"); ok = False
    else:
        caught += 1; print(f"  caught      ABSENT home file outside the scope: {row[2]}")
    return caught, ok


def _trim_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Trim round 2026-12-08: each new row fails when its printed number or sentence changes."""
    caught, ok = 0, True
    labs = [r[0] for r in trim_claims(base)]
    plants = ((0, "sec5_xsec.tex", "The earlier version has the larger median absolute bias.", "IBU has the larger median absolute bias."),
              (1, "sec5_xsec.tex", "has a ratio of 0.425", "has a ratio of 0.452"),
              (1, "sec5_xsec.tex", "and 1.05 for IBU.", "and 1.50 for IBU."),
              (1, "sec5_xsec.tex", "made from the same inputs as the IBU", "made from other inputs than the IBU"),
              (2, "sec4_closure.tex", "up to 5.9 standard", "up to 5.8 standard"),
              (2, "sec4_closure.tex", "by at most 0.44.", "by at most 0.4."),
              (2, "sec4_closure.tex", "205 bins, all at the edges", "205 bins, most of them at the edges"))
    for k, f, old_s, new_s in plants:
        if base[f].count(old_s) != 1:
            ok = False; print(f"  NOT FOUND   trim mutation {old_s!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old_s, new_s)
        if dict((r[0], r[1]) for r in trim_claims(trial))[labs[k]]:
            ok = False; print(f"  NOT CAUGHT  trim: {old_s} -> {new_s}")
        else:
            caught += 1; print(f"  caught      trim: {old_s} -> {new_s}")
    return caught, ok


def _ibu2_plant(d: dict, view: str, truth: str, k: str, way: str, factor: float) -> dict:
    """A copy of the binned-IBU record with one list of errors multiplied by a factor, for the self-test."""
    d = json.loads(json.dumps(d))
    x = d["spectra"][view]["truths"][truth]["ibu"][k]
    x[way] = [factor * e for e in x[way]]
    return d


def _hc_plant(d: dict, sp: str, tune: str, field: str, value) -> dict:
    d = json.loads(json.dumps(d))
    d["spectra"][sp]["tunes"][tune]["joint"][field] = value
    return d


def _hc_cell(t: str, sp: str, b: str, col: str, value: str, covered: str | None = None) -> str:
    """bins.tsv with one cell changed (and, if given, that tune's count)."""
    L = t.split("\n"); h = L[0].split("\t"); i, = [n for n, x in enumerate(L) if x.split("\t")[:2] == [sp, b]]
    c = L[i].split("\t"); c[h.index(col)] = value
    if covered is not None:
        c[h.index(col.split("_")[0] + "_covered")] = covered
    L[i] = "\t".join(c)
    return "\n".join(L)


def _fold_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """The rows on the misfit to our own muon counts: each fails when its sentence or number changes and when its record moves."""
    import copy
    caught, ok = 0, True
    S5, S6, SD, S3, S4 = "sec5_xsec.tex", "sec6_conclusions.tex", "appD_reproducibility.tex", "sec3_strategy.tex", "sec4_closure.tex"
    labs = {r[0].split(" ")[0]: r[0] for r in fold_claims(base)}

    def check(key, src, what):
        nonlocal caught, ok
        if dict((r[0], r[1]) for r in fold_claims(src))[labs[key]]:
            ok = False; print(f"  NOT CAUGHT  {key}: {what}")
        else:
            caught += 1; print(f"  caught      {key}: {what}")
    for key, f, old, new in (
            ("FOLD-1", S5, "our result does not reproduce the muon counts that we measured.", "our result reproduces the muon counts that we measured."),
            ("FOLD-3", "records_r20_sec1to6_202701.tex", "counts in 87 of the 205", "counts in 78 of the 205"),
            ("FOLD-3", "records_r20_sec1to6_202701.tex", "compared with 36 for muon-only OmniFold", "compared with 35 for muon-only OmniFold"),
            ("FOLD-3", "records_r20_sec1to6_202701.tex", "and 2 for muon-only IBU", "and 3 for muon-only IBU"),
            ("FOLD-3", "records_r20_sec1to6_202701.tex", "chance alone would give about 9,", "chance alone would give about 10,"),
            ("S5R-40", "records_r19_sec2to6_20261231.tex", "by one standard deviation. Each moved the prediction there by less than $1\\%$", "by one standard deviation. Each moved the prediction there by less than $0.5\\%$"), ("FOLD-3b", "records_r19_sec2to6_20261231.tex", "is larger than chance would give with either", "is what chance would give with either"), ("FOLD-4", "records_r19_sec2to6_20261231.tex", "with a statistical uncertainty of $1.0\\%$.", "with a statistical uncertainty of $2.0\\%$."), ("S5R-9", "records_r19_sec2to6_20261231.tex", "About $70\\%$ of the deficit lies at", "About $80\\%$ of the deficit lies at"),
            ("K167-1", "sec2_datasets.tex", "would take a factor of about 1.67", "would take a factor of about 1.43"), ("K167-1", "sec2_datasets.tex", "changed by more than 0.05 of its", "changed by more than 0.02 of its"), ("W-IN-1", "sec2_datasets.tex", "compared with about $7\\%$ without", "compared with about $4\\%$ without"), ("W-IN-2", "records_r19_sec2to6_20261231.tex", "is 0.180 and 0.300 of the feature", "is 0.180 and 0.200 of the feature"), ("MIG-1", "sec2_datasets.tex", "about $68\\%$ of the selected", "about $86\\%$ of the selected"), ("PAIRS-R", "records_r19_sec2to6_20261231.tex", "from 0.999 to 1.006 times", "from 0.999 to 1.070 times"),
            ("FOLD-5", S5, "We do not know the cause, or whether our", "We do not know whether our"),
            ("FOLD-5", S5, "or whether our reported uncertainties cover it", "but our reported uncertainties cover it"),
            ("FOLD-6", "records_r20_sec1to6_202701.tex", "are the statistical ones of the data and the simulation.", "are the statistical ones of the data."),
            ("FOLD-7", SD, "bin by bin & $3.4$ & $39$", "bin by bin & $3.4$ & $36$"), ("FOLD-50", S5, "compared with 39 for muon-only OmniFold", "compared with 36 for muon-only OmniFold"),
            ("FOLD-51", SD, "and $14.5\\%$ above those", "and $14.8\\%$ above those"), ("FOLD-51", SD, "In 27 bins, with $2\\%$ of the counts", "In 27 bins, with $1\\%$ of the counts"),
            ("FOLD-7", SD, "$9.4$ & $87$", "$9.4$ & $78$"),
            ("FOLD-8", SD, "We had set 2 in advance", "We had set 3 in advance"),
            ("FOLD-35", SD, "so a good fit does not show that a result is right", "so a good fit shows that a result is right"),
            ("FOLD-9", SD, "At least half of the smooth part", "All of the smooth part"),
            ("FOLD-10", "records_r20_sec1to6_202701.tex", "In 27 bins, with $2\\%$ of the counts", "In 27 bins, with $1\\%$ of the counts"),
            ("FOLD-10", "records_r20_sec1to6_202701.tex", "Of these, 13 lie at", "Of these, 14 lie at"),
            ("FOLD-10", "records_r20_sec1to6_202701.tex", "the counts are $15.6\\%$ above", "the counts are $15.6\\%$ below"),
            ("FOLD-11", SD, "This comparison does not test the reported uncertainties. Events", "Events"),
            ("FOLD-12", SD, "in the simulated hadron response, or in something", "or in something"),
            ("FOLD-19", SD, "& 16 & 2774 &", "& 16 & 2747 &"), ("FOLD-19", SD, "0.7 & 13.5 & R11", "0.7 & 13.5 & R10"), ("FOLD-18", SD, "In three more, all at low $p_T$", "In two more, all at low $p_T$"),
            ("FOLD-19", SD, "1.5--3, $W$ 1.4--1.8", "1.5--3, $W$ 1.8--2.2"), ("FOLD-19", SD, "& 0.9 & 25.0 &", "& 0.9 & 15.0 &"), ("FOLD-19", SD, "$-3.7$ & 0.7", "$+3.7$ & 0.7"),
            ("FOLD-19", SD, "10790 & 12 & 2", "10790 & 2 & 2"), ("FOLD-20", SD, "hold $3.7\\%$ of the counts", "hold $7.3\\%$ of the counts"),
            ("FOLD-40", SD, "in percent of our result", "in percent of the counts"), ("FOLD-40", SD, "$q_3$ in GeV/$c$", "$q_3$ in GeV"),
            ("FOLD-41", SD, "twice the statistical uncertainty \\\\", "three times the statistical uncertainty \\\\"), ("FOLD-42", SD, "& over $\\sigma$ &", "& under $\\sigma$ &"),
            ("FOLD-36", SD, "one bin with fewer than 1000 counts is left out", "no bin is left out"),
            ("FOLD-21", S5, "more than the reported uncertainty in two regions, and", "more than the reported uncertainty in one region, and"), ("FOLD-21", S5, "so we cannot say how large an error the mismatch implies", "so the error is small"), ("FOLD-21", S5, "in the unfolding, in the simulation, or in both", "in the unfolding"), ("FOLD-21", S5, "counts by up to $15\\%$. This", "counts by up to $14\\%$. This"),
            ("FOLD-22", S5, "The largest difference is $16.8\\%$, in", "The largest difference is $18.6\\%$, in"), ("FOLD-22", S5, ", where one bin with fewer than 1000 counts is left out. In two", ". In two"), ("FOLD-22", S5, "and in 12 more it is more than half", "and in 11 more it is more than half"),
            ("FOLD-23", S6, "in two of the sixteen regions and in two", "in R10 of the sixteen cells and in two"),
            ("FOLD-24", S6, "In these five regions, which", "In these four regions, which"),
            ("FOLD-27", S5, "marked $\\dagger$, and by more than half of it in", "marked $\\dagger$, and by less than half of it in"),
            ("FOLD-28", S5, "If it has the same mismatch, the cause could have contributed to the rejections.", "This does not affect these tests."),
            ("FOLD-29", "records_r19_sec2to6_20261231.tex", "in opposite directions", "in the same direction"), ("FOLD-29", "records_r19_sec2to6_20261231.tex", "the counts are $2.2\\%$ above our result", "the counts are $2.2\\%$ below our result"),
            ("FOLD-30", "records_r19_sec2to6_20261231.tex", "In one of these $4$, both differences are smaller", "In one of these $4$, both differences are larger"), ("FOLD-31", S6, " Our checks also show where the method still falls short", " Our checks confirm this"),
            ("BIAS-1", "sec4_closure.tex", "NuWro & $6/42$", "NuWro & $5/42$"),
            ("BIAS-1", "sec4_closure.tex", "GENIE without MEC & $0/42$ & $1/34$", "GENIE without MEC & $0/42$ & $0/34$"),
            ("BIAS-2", "sec4_closure.tex", "the unfolding recovers only a third to a half", "the unfolding recovers most"),
            ("BIAS-2", "sec4_closure.tex", "so agreement with the prior there says little", "so agreement with the prior there says much"),
            ("BIAS-3", "records_r20_sec1to6_202701.tex", "the error is at most about $1.2$ times", "the error is at most about $1.0$ times"),
            ("BIAS-3b", "records_r20_sec1to6_202701.tex", "in one to seven bins of the two-dimensional spectra for four more", "in one bin of the two-dimensional spectra for one more"), ("BIAS-3b", "records_r20_sec1to6_202701.tex", "GENIE without MEC, the tilt", "GENIE with MEC, the tilt"),
            ("BIAS-10", "sec4_closure.tex", "although ours is $7\\%$ to $20\\%$ larger", "although ours is $7\\%$ to $20\\%$ smaller"),
            ("BIAS-10", "sec4_closure.tex", "Their overall errors are about the same size", "Their overall errors are the same"),
            ("BIAS-11", "records_r20_sec1to6_202701.tex", "It also misses $17$ of the $20$ bins", "It also misses all $20$ bins"),
            ("BIAS-12", "sec4_closure.tex", "it too finds only a third to a half", "it finds more than a half"),
            ("BIAS-13", "sec4_closure.tex", "can be up to about a quarter smaller than ours, or larger", "is always larger than ours"),
            ("BIAS-13", "sec4_closure.tex", "With $20$ to $50$, IBU's error can be up to about a quarter", "With $20$ to $50$, IBU's error can be up to about a tenth"),
            ("BIAS-14", "records_r20_sec1to6_202701.tex", "None of this makes our bias smaller, and our uncertainty does not cover it", "Our uncertainty covers it"),
            ("BIAS-15", "records_r13_sec5.tex", "1.253, for the GiBUU hybrid", "1.235, for the GiBUU hybrid"),
            ("BIAS-15", "records_r13_sec5.tex", "also misses three bins by as much", "also misses no bin by as much"),
            ("BIAS-15", "records_r13_sec5.tex", "but only three of six for", "and all six for"),
            ("BIAS-15", "records_r13_sec5.tex", "(0.84 to 1.14 and 0.85 to 1.21)", "(0.84 to 1.14 and 0.85 to 1.12)"),
            ("BIAS-16", "records_r13_sec5.tex", "is 1.22, 1.28 and 1.31 in", "is 1.22, 1.24 and 1.25 in"),
            ("BIAS-4", "records_r20_sec1to6_202701.tex", "More than twice the uncertainty is then reached in $0$ bins", "More than twice the uncertainty is then reached in $2$ bins"),
            ("BIAS-5", "sec4_closure.tex", "account for at most $5\\%$", "account for at most $1\\%$"),
            ("BIAS-6", "records_r20_sec1to6_202701.tex", "by $1.7$ times for", "by $0.7$ times for"),
            ("BIAS-6", "records_r20_sec1to6_202701.tex", " (a test that we added after seeing the results)", ""),
            ("BIAS-7", S5, "so they should not be used to exclude a larger cross section", "so they exclude a larger cross section"),
            ("BIAS-7b", S5, "so it should not be used to exclude a larger or a smaller cross section", "so it should not be used to exclude a larger cross section"),
            ("BIAS-7c", "records_r20_sec1to6_202701.tex", "We chose their rule after seeing the results as well", "We chose their rule before seeing the results"),
            ("BIAS-8", "records_r18_sec3to6_20261228.tex", "by at most about $5\\%$", "by at most about $1\\%$"),
            ("BIAS-9", SD, "the residual there is $1.69\\%$", "the residual there is $0.046\\%$"),
            ("HCOV-1", "records_r20_sec1to6_202701.tex", "the joint region never contains the truth, and in each", "the joint region rarely contains the truth, and in each"),
            ("HCOV-1", "records_r20_sec1to6_202701.tex", "all five at one tune and three of them at the other", "all five at both tunes"),
            ("HCOV-2", "records_r20_sec1to6_202701.tex", "in 163 and 165 of the 300", "in 165 and 163 of the 300"), ("HCOV-2", "records_r20_sec1to6_202701.tex", "predicts about 204", "predicts about 214"),
            ("HCOV-2", "records_r20_sec1to6_202701.tex", "we found no shortfall, but the test can miss a small one", "we found no shortfall"),
            ("HCOV-3", "records_r20_sec1to6_202701.tex", "0.61/0.74", "0.61/0.61"), ("HCOV-3", "records_r20_sec1to6_202701.tex", "\\textbf{165} & 68.0 & 181", "165 & 68.0 & 181"),
            ("HCOV-4", "records_r20_sec1to6_202701.tex", "$+22.7\\pm0.5$ & 2.32", "$+22.7\\pm0.5$ & 1.32"), ("HCOV-4", "records_r20_sec1to6_202701.tex", "$-27.4\\pm0.3$", "$+27.4\\pm0.3$"),
            ("HCOV-5", "records_r20_sec1to6_202701.tex", "$W$ & AR23 & 3--100 & 202", "$W$ & AR23 & 3--100 & 212"),
            ("HCOV-6", "records_r20_sec1to6_202701.tex", "too high by $18\\%$ and $23\\%$ at the two tunes", "too low by $18\\%$ and $23\\%$ at the two tunes"),
            ("HCOV-7", "records_r20_sec1to6_202701.tex", "and $30\\%$ in a bin of the two", "and $47\\%$ in a bin of the two"), ("HCOV-8", SD, "about $0.01\\%$ of the cross section, are", "about $0.1\\%$ of the cross section, are"),
            ("HCOV-9", "records_r20_sec1to6_202701.tex", "too high by $18\\%$ and $22\\%$", "too high by $18\\%$ and $23\\%$"),
            ("K117-1", "sec2_datasets.tex", "$q_3<1.2~\\mathrm{GeV}/c$~\\cite{Mahbub:2021}", "all $q_3$~\\cite{Mahbub:2021}"),
            ("K117-1", "sec2_datasets.tex", "we found no published derivation of it", "its published derivation is not repeated here"),
            ("K117-2", "sec2_datasets.tex", "is $11\\%$ larger than the reconstructed sum", "is $0.4\\%$ larger than the reconstructed sum"), ("K117-2", "sec2_datasets.tex", "compared with $43\\%$ over all", "compared with $34\\%$ over all"),
            ("K117-2", "sec2_datasets.tex", "the factor works better at low", "the factor works at low"),
            ("TRUTHS-1", "sec2_datasets.tex", "we use ten truths that differ from Tune~v1. Four reweight", "we use twelve truths that differ from Tune~v1. Six reweight"),
            ("TRUTHS-4", "sec2_datasets.tex", "They do not test other differences", "They also test other differences"), ("TRUTHS-3", S4, "test the ten other truths", "test the nine other truths"),
            ("TRUTHS-1", "sec2_datasets.tex", "these generators to GENIE without MEC, to test", "these generators to GENIE with MEC, to test"),
            ("TRUTHS-1", "sec2_datasets.tex", "move weight from low to high $q_3$", "move weight from high to low $q_3$"),
            ("SCALE-1", "records_r20_sec1to6_202701.tex", "by about $2.4\\%$ to $16\\%$", "by about $2.5\\%$ to $5\\%$"), ("GIBUU-1", S4, "only about $40\\%$ of Tune", "only about $60\\%$ of Tune"), ("GIBUU-1", S4, "ends at a neutrino energy of \\SI{20}{GeV}", "ends at a neutrino energy of \\SI{50}{GeV}"), 
            ("TRUTHS-2", S4, "Only one truth, the GiBUU hybrid, stands out", "No truth stands out"), ("TRUTHS-2", "sec4_closure.tex", "more than twice our reported uncertainty. Only one truth", "more than three times our reported uncertainty. Only one truth"), 
            ("GEN-1", "sec4_closure.tex", "$2.5$ and $3.7$ times the uncertainty", "$2.6$ and $3.7$ times the uncertainty"), ("GEN-1", S4, "is too high by $36\\%$", "is too low by $36\\%$"),
            ("ONE-1", "sec4_closure.tex", "instead of $0.18$", "instead of $0.12$"), ("ONE-1", "sec4_closure.tex", "stands out only without the uncertainty scaling", "stands out with and without the uncertainty scaling"), 
            ("ONE-2", SD, "After seeing the results, we use the reported one, which is more lenient", "As planned, we use the reported one"), ("ONE-2", "appD_reproducibility.tex", "the GiBUU hybrid with both", "the GiBUU hybrid with neither"), ("ONE-3", "sec4_closure.tex", "overshooting by $12\\%$ of the change on average", "overshooting by $22\\%$ of the change on average"), ("ONE-3", "sec4_closure.tex", "OmniFold moves too little toward the truth, while IBU moves too far", "OmniFold moves too far toward the truth, while IBU moves too little"), ("ONE-4", "records_r20_sec1to6_202701.tex", "by chance less than $1\\%$ of", "by chance more than $1\\%$ of"), 
            ("TILT-1", S6, "and the step that learns the weights at truth level", "and the step that learns the weights at detector level"),
            ("ITER-1", S4, "removes at most $5\\%$ of the typical", "removes at most $2\\%$ of the typical"), ("TRUEW-1", S4, "miss $12\\%$ and $18\\%$ of", "miss $18\\%$ and $12\\%$ of"), ("TRUEW-1", S4, "only $4\\%$ and $3\\%$ at detector", "only $2\\%$ and $1\\%$ at detector"), ("TRUEW-2", "sec4_closure.tex", "doing this only for the missed events brings the result much closer", "doing this only for the missed events does not bring the result closer"), ("TRUEW-3", S4, "the result still falls short with true weights", "the result no longer falls short with true weights"), 
            ("ITER-3", "records_r02_method.tex", "removes 4 to 7\\% of it, against 22", "removes 22\\% of it, against 7"),
            ("TILT-2", "sec4_closure.tex", "times our reported uncertainty, at high $p_T$", "times our reported uncertainty, at low $p_T$"), ("TILT-2", S4, "at high $p_T$, high $p_\\parallel$, high available", "at low $p_T$, high $p_\\parallel$, high available"), 
            ("TILT-3", "values_note.tex", "{fv@tilt139-max-pct}{13.0}", "{fv@tilt139-max-pct}{3.0}"), ("TILT-4", "values_note.tex", "{fv@tilt139-max-z}{1.5}", "{fv@tilt139-max-z}{0.5}"),
            ("TILT-5", "records_r18_sec3to6_20261228.tex", "So do the tests of the sixteen cells with the prior, the $q_3$ tilt, or", "So do all tests, those with the prior, the $q_3$ tilt, or"),
            ("GEN-4", "records_noteapp_supplementary.tex", "$p=0.024$ and a largest", "$p=0.24$ and a largest"),
            ("TILT-6", "records_noteapp_supplementary.tex", "the largest $|z|$ is 0.008 (R01)", "the largest $|z|$ is 0.08 (R01)"),
            ("TILT-7", "records_noteapp_supplementary.tex", "$\\chi^2=22.9$, $p=0.12$", "$\\chi^2=12.9$, $p=0.12$"),
            ("IBUW-1", "records_r18_sec3to6_20261228.tex", "$1.9\\%$ to $15.5\\%$ low", "$1.9\\%$ to $11.2\\%$ low"), ("IBUW-1", "records_r18_sec3to6_20261228.tex", "has only two bins in $W$ and cannot", "has only two bins in $W$ but can"),
            ("FEAT-13", S4, "median error of $3.33\\%$ for", "median error of $3.35\\%$ for"), ("FEAT-14", S4, "$1.4\\%$, and $4.2\\%$ on average", "$1.4\\%$, and $3.2\\%$ on average"), ("FEAT-1", "records_r20_sec1to6_202701.tex", "by up to 30\\% around", "by up to 20\\% around"), ("FEAT-1", "records_r20_sec1to6_202701.tex", "to $+28\\%$ at the highest", "to $+11\\%$ at the highest"), ("FEAT-2", "records_r20_sec1to6_202701.tex", "17\\% for $E_{\\mathrm{avail}}$, 5\\%", "10\\% for $E_{\\mathrm{avail}}$, 5\\%"), ("FEAT-2", "records_r20_sec1to6_202701.tex", "20\\% that we set in advance", "20\\% that we set afterwards"), ("FEAT-3", "records_r20_sec1to6_202701.tex", "is at most 1.2\\%", "is at most 1.1\\%"), ("FEAT-4", "records_r20_sec1to6_202701.tex", "stays 4.2\\% below", "stays 1.2\\% below"), ("FEAT-5", "records_r20_sec1to6_202701.tex", "1.9\\% to 15.5\\% low", "1.9\\% to 9.4\\% low"), ("FEAT-6", "sec4_closure.tex", "recovers less than a quarter of a $26\\%$ rise", "recovers more than a quarter of a $26\\%$ rise"), ("FEAT-7", "sec4_closure.tex", "by up to $1.8$ times", "by up to $1.3$ times"), ("FEAT-7", "sec4_closure.tex", "In two of the five, the error", "In one of the five, the error"), ("FEAT-8", "sec4_closure.tex", "and $3.35\\%$", "and $3.53\\%$"), ("FEAT-8", "sec4_closure.tex", "The largest change is severe compared with the resolution uncertainty we assign", "The largest change is small compared with the resolution uncertainty we assign"), ("FEAT-9", "sec4_closure.tex", "Tests involving hadronic observables use a charged-pion mass", "All tests use a charged-pion mass"), ("FEAT-10", "sec4_closure.tex", "spectra by at most about $5\\%$", "spectra by at most about $1\\%$"), ("FEAT-10", "sec4_closure.tex", "These shifts are at most $0.5$ times", "These shifts are at most $0.4$ times"),
            ("FEAT-15", "sec4_closure.tex", "is typically about $9\\%$ for $p_T$", "is typically about $2\\%$ for $p_T$"), ("FEAT-16", "sec4_closure.tex", "$17\\%$ for $E_{\\mathrm{avail}}$, and $18\\%$ for $W$", "$7\\%$ for $E_{\\mathrm{avail}}$, and $8\\%$ for $W$"), ("FEAT-11", "sec6_conclusions.tex", "stayed $4.2\\%$ low", "stayed $1.2\\%$ low"), ("FEAT-11", "sec6_conclusions.tex", "low, more than twice as far", "low, within their limit"), ("FEAT-12", "sec6_conclusions.tex", "was mostly missing", "was recovered"), ("IBUW-2", "sec6_conclusions.tex", "Fine-bin 5D IBU leaves them low too", "with fine bins recovers them"),
            ("DPT-1", "records_r18_sec3to6_20261228.tex", "up to $3.43\\%$ for the largest one", "up to $1.14\\%$ for the largest one"),
            ("E3b", S4, "by less than one hundredth of its", "by less than one thousandth of its"), ("E3b", S4, "Averaged over 40 pseudo", "Averaged over 400 pseudo"),
            ("FOLD-34", S5, "we see no clear trend with momentum transfer", "we see a rise with momentum transfer"), 
            ("AGY-9", "sec5_xsec.tex", "IBU with five or ten iterations is at most", "IBU with ten iterations is at most"), ("AGY-23", "appD_reproducibility.tex", "is above its limit, so none is too low", "is below its limit"),
            ("AGY-A", S5, "only up to $E_\\nu=\\fvval{cmodel-gibuu-enu}~\\mathrm{GeV}$, so we compare it", "only up to $E_\\nu=50~\\mathrm{GeV}$, so we compare it"),
            ("AGY-B", "records_r21_202701.tex", "\\num{1327} have the kinematics", "\\num{1372} have the kinematics"), ("AGY-B", "records_r21_202701.tex", "have a negative $W^2$", "have no $W$ on record"),
            ("AGY-C", "records_r21_202701.tex", "reproduce muon-only OmniFold on", "reproduce our result on"), ("AGY-G", S5, "and 42 differ by more", "and 24 differ by more"),
            ("FOLD-32", "records_r21_202701.tex", "they do not reproduce the measured counts", "they reproduce the measured counts"), 
            ("FOLD-13", S6, " It does not: the mismatch is larger than the statistical uncertainties allow.", ""), ("FOLD-13", S6, "result and the simulated detector are right", "result is right"),
            ("FOLD-13", S6, "Muon-only IBU, fitted", "Our 5D binned IBU, fitted"),
            ("FOLD-37", S5, "explains less than $1\\%$ of the mismatch", "explains about $1\\%$ of the mismatch"), ("FOLD-37", S5, ", although this does not test the simulated background itself", ""), ("FOLD-46", S5, "in 11 of the 61 bins", "in 2 of the 61 bins"), ("FOLD-47", S5, "our reported uncertainty, in two other regions", "our reported uncertainty, in the same two regions"), ("FOLD-48", SD, "larger than three times the statistical", "larger than twice the statistical"),
            ("FOLD-49b", "records_r19_sec2to6_20261231.tex", "R03 and R07. Our result misses 2 others", "R03 and R07. Our result misses the same"), ("FOLD-49c", "records_r19_sec2to6_20261231.tex", "misses these two as well", "misses neither of these"), ("FOLD-49e", "records_r19_sec2to6_20261231.tex", "This is only a hint. It names no cause", "It names the cause"),
            ("FOLD-44", SD, "describes our tests of two of them", "describes our tests of all of them"),
            ("FOLD-37", S5, "By this estimate, the", "The"), ("FOLD-45", S5, "we estimated, after seeing the results, what", "we estimated what"), ("FOLD-45", S5, ", one at a time,", " together"), ("FOLD-45", S5, "a plain subtraction of the same simulated background", "a plain subtraction"), ("FOLD-45", S5, ", assuming their effects add up", ""), ("FOLD-45", S5, "by one standard deviation", "by two standard deviations"),
            ("FOLD-38", "sec4_closure.tex", "both joint regions contain the truth too rarely", "one joint region contains the truth too rarely"),
            ("FOLD-43", "records_r20_sec1to6_202701.tex", "is our own unfolding, not MINERvA's published result", "is MINERvA's published result"),
            ("IBU-5D-BINS", "sec3_strategy.tex", "binned IBU has two true bins in each", "binned IBU has four true bins in each"), 
            ("FOLD-39", "records_r20_sec1to6_202701.tex", "(Appendix~\\ref{sec:muon-cross-section-validation}). We have not tested the coverage of the sixteen-region 5D IBU.", "(Appendix~\\ref{sec:muon-cross-section-validation})."),
            ("FOLD-14", S6, "spectra should not be read as evidence", "spectra can be read as evidence"),
            ):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   {key}: {old[:60]}"); continue
        check(key, dict(base, **{f: base[f].replace(old, new)}), f"{old[:60]} -> {new[:60]}")

    def cell(col, row, val):
        def ed(t):
            L = t.split("\n"); c = L[row].split("\t"); c[L[0].split("\t").index(col)] = val; L[row] = "\t".join(c)
            return "\n".join(L)
        return ed

    def big(t, col="misfit_pct", err="stat_error_pct"):  # the first bin within two errors, moved to three
        L = t.split("\n"); h = L[0].split("\t"); i, j = h.index(col), h.index(err)
        k = next(k for k, x in enumerate(L[1:], 1) if x and abs(float(x.split("\t")[i])) < 2 * float(x.split("\t")[j]))
        return cell(col, k, str(3 * float(L[k].split("\t")[j])))(t)

    def js(*path):
        def ed(d):
            d = x = copy.deepcopy(d)
            for k in path[:-2]:
                x = x[k]
            x[path[-2]] = path[-1]
            return d
        return ed
    def hbin(name, b, col, val):  # one bin of the hadronic record moved
        def ed(d):
            d = copy.deepcopy(d)
            next(x for x in d["sets"][name]["[bin, misfit %, e %, reported %, counts]"] if x[0] == b)[col] = val
            return d
        return ed
    def q3_rise(d):  # the ratio to the prior doubles from one q3 bin to the next at 0.4 <= E_avail < 0.8 GeV; the prior moves with it, as in a real record
        d = copy.deepcopy(d)
        x = d["views"]["J-Eav-q3"]
        for k, c in enumerate(x["cells"]):
            if 21 <= c < 28:
                x["ratio_to_prior"][k] = 0.1 * 2 ** (c - 21)
                x["prior_tune_v1"][k] = x["f_B"][k] / x["ratio_to_prior"][k]
                x["ratio_to_prior_sigma"][k] = x["sigma"][k] / x["prior_tune_v1"][k]
        return d
    own = ("folds", FOLD_OWN)
    for key, rec, plant, what in (
            ("FOLD-1", "fold", js(*own, "reads", "fits"), "our result fits"),
            ("FOLD-1", "fold", js(*own, "G", 1.9), "G below the limit"),
            ("FOLD-3", "fold-others", lambda t: big(t, "separate2D_misfit_pct", "separate2D_stat_error_pct"), "a 37th bin for the separate 2D unfolding"),
            ("FOLD-3", "fold-others", lambda t: big(t, "IBU_misfit_pct", "IBU_stat_error_pct"), "a third bin for our IBU"),
            ("FOLD-3", "fold-others", lambda t: big(t, "summed2Dresponse_misfit_pct", "summed2Dresponse_stat_error_pct"), "an 88th bin for our result, bin by bin"),
            ("K167-1", "k167", lambda d: {**d, "n": {**d["n"], "A": [2 * x for x in d["n"]["A"]]}}, "shifts twice as large"), ("W-IN-1", "w-input", js("readouts", "4D+W-reported", "2", "bottom_line", "residual", 0.05), "5% low without W"),
            ("MIG-1", "migration", js("grids", "fine", "in_regions", "stability", "overall", 0.23), "23% in the fine bins"), ("PAIRS-R", "pairs", js("without the scaling", "ours-of", "beyond_ours", [11, 0]), "11 without the scaling"),
            ("FOLD-5", "fold", js("reading", "summed", "method: background removal"), "the cause is known"),
            ("FOLD-6", "fold", js("controls", "8 event weights give the summed result, scale included", [False, 0.1]), "the event weights give another result"),
            ("FOLD-7", "new2d", js("new", "G, with the data's statistics alone", [3.5, 4.4]), "G of muon-only OmniFold is not its table's"),
            ("FOLD-50", "new2d-bins", lambda t: big(t, "misfit_pct", "stat_error_pct"), "a 40th bin for muon-only OmniFold"),
            ("FOLD-8", "new2d", js("new", "G, with the data's statistics alone", [1.9, 2.4]), "muon-only OmniFold below the limit"),
            ("FOLD-51", "new2d", js("new", "regions, counts over fold - 1 in %", "p|| 40-60", 14.76), "the earlier result's 14.8%"),
            ("FOLD-7", "fold-others", lambda t: big(t, "summed2Dresponse_misfit_pct", "summed2Dresponse_stat_error_pct"), "an 88th bin with the 2D response"),
            ("FOLD-8", "fold-rules", lambda t: t.replace("| **doesn't fit** | 2.00 or more |", "| **doesn't fit** | 4.00 or more |"), "a limit of 4"),
            ("FOLD-8", "fold", js("rules_sha256", ["0" * 64]), "the run names other rules"),
            ("FOLD-9", "new2d", js("new", "alpha_s of the summed result (0 = at the summed, 1 = at the separate 2D), its error", FOLD_OWN, [0.6, 0.092]), "half is not reached two errors below"),
            ("FOLD-9", "new2d", js("new", "smooth part Q", "reads", "doesn't fit"), "muon-only OmniFold misfits smoothly too"),
            ("FOLD-9", "fold", js("T1e, smooth patterns", "Q", FOLD_OWN, "reads", "fits"), "our result has no smooth part"),
            ("FOLD-10", "fold", js("folds", "separate 2D", "regions, counts over fold - 1 in %", "p|| 40-60", 12.0), "12.0% for the separate 2D unfolding"),
            ("FOLD-10", "fold-table", lambda t: "\n".join([t.split("\n")[0]] + ["\t".join(x if i != 7 else str(1.2 * float(x)) for i, x in enumerate(b.split("\t")))
                                                                                  for b in t.rstrip("\n").split("\n")[1:]]), "reported uncertainties 20% larger"),
            *((k, "fold-hadron", hbin(*x), what) for k, x, what in (
                ("FOLD-18", ("sixteen", "R10", 1, 9.0), "R10 within the reported uncertainty"), ("FOLD-18", ("sixteen", "R11", 1, -14.744), "the counts in R11 below our result"), ("FOLD-19", ("sixteen", "R11", 3, 14.5), "another reported uncertainty of R11"),
                ("FOLD-19", ("E_avail x W", "eavail 1.5-3, W 1.4-1.8", 1, 15.0), "15.0% in the named bin"), ("FOLD-19", ("E_avail x W", "eavail 0-0.1, W 0-1.1", 1, 17.5), "a larger misfit elsewhere"),
                ("FOLD-20", ("q3", "q3 0-0.2", 1, 5.0), "a q3 bin beyond half"), ("FOLD-20", ("E_avail x W", "eavail 1.5-3, W 3-100", 1, -9.0), "one bin beyond the whole"),
                ("FOLD-21", ("sixteen", "R07", 1, 1.0), "R07 below half"), ("FOLD-22", ("E_avail", "eavail 3-100", 1, 1.0), "no E_avail bin beyond half"),
                ("FOLD-23", ("sixteen", "R05", 1, 9.0), "R05 beyond the whole"), ("FOLD-24", ("sixteen", "R03", 1, 1.0), "R03 below half"), 
                ("FOLD-27", ("sixteen", "R11", 1, 10.0), "R11 within the reported uncertainty"),
                ("FOLD-29", ("E_avail x W", "eavail 3-100, W 2.2-3", 1, -11.6), "both bins below our result"), ("FOLD-29", ("E_avail x W", "eavail 3-100, W 3-100", 1, -4.0), "another sum over the region"),
                ("FOLD-30", ("sixteen", "R07", 1, 8.1), "another misfit in R07 than the generator's"), 
                )),
            ("FOLD-28", "fold-hadron", js("sets", "W", "reading", "fits"), "the W spectrum fits"), ("FOLD-31", "fold-hadron", js("sets", "sixteen", "reading", "fits"), "the sixteen cells fit"),
            ("GIBUU-1", "gibuu-range", lambda d: {**d, "ratio above 10 GeV/c": 0.46}, "46% above 10 GeV/c"),
            ("GIBUU-1", "gibuu-range", lambda d: {**d, "ratio below 10 GeV/c": 0.41}, "as low below 10 GeV/c"),
            ("FEAT-1", "feat-rules", lambda t: t.replace("1 + 0.2 exp", "1 + 0.3 exp", 1), "a larger feature in pT"),
            ("FEAT-2", "feat-of", lambda d: {**d, "features": {**d["features"], "Eavail": {**d["features"]["Eavail"], "ratio": 0.102}}}, "a ratio that is not its two parts'"),
            ("FEAT-3", "feat-of", lambda d: {**d, "features": {**d["features"], "W": {**d["features"]["W"], "largest_residual": {**d["features"]["W"]["largest_residual"], "q3": {"value": 0.02, "bin": [1]}}}}}, "2% in another spectrum"),
            ("FEAT-4", "feat-ibu", lambda d: {**d, "pass": False}, "a control of the IBU run failed"),
            ("FEAT-5", "feat-ibu", lambda d: {**d, "results": {**d["results"], "W": {"IBU5": {"5": d["results"]["W"]["IBU5"]["10"]}}}}, "ten iterations instead of five"),
            ("FEAT-6", "feat-compare", lambda d: {**d, "pass": False}, "the two methods had different truths"),
            ("FEAT-7", "feat-sigma", lambda d: {**d, "views": {**d["views"], "J-Eav-W": {**d["views"]["J-Eav-W"], "sigma": [2 * x for x in d["views"]["J-Eav-W"]["sigma"]]}}}, "twice the uncertainty"),
            ("FEAT-14", "feat-of", lambda d: {**d, "resolution": {**d["resolution"], "res030": {**d["resolution"]["res030"], "mean_factor": 1.032}}}, "another average weight"),
            ("FEAT-13", "feat-ibu", lambda d: {**d, "results": {**d["results"], "res030": {"IBU5": {"5": d["results"]["res030"]["IBU5"]["10"]}}}}, "ten iterations instead of five"),
            ("FEAT-8", "feat-second", lambda d: {**d, "resolution": {**d["resolution"], "res030": d["resolution"]["res010"]}}, "the second calculation disagrees"),
            ("IBUW-1", "ibu-w139", lambda d: {**d, "pass": False}, "a control of the IBU run failed"),
            ("IBUW-2", "ibu-w139", lambda d: {**d, "results": {**d["results"], "5": d["results"]["10"]}}, "ten iterations instead of five"),
            ("ITER-3", "iter-check", lambda d: {**d, "the record": {k: x for k, x in d["the record"].items() if k != "B0/A7_gibuu/s994001"}}, "one split of GiBUU is missing"),
            ("SCALE-1", "scale139", lambda d: {**d, "matrices": {**d["matrices"], "DeltaC_e": [[2 * x for x in y] for y in d["matrices"]["DeltaC_e"]]}}, "twice the added variance"),
            ("ITER-1", "truew139", lambda d: {**d, "for_the_note": {**d["for_the_note"], "sec_3_1_five_to_fifty": {**d["for_the_note"]["sec_3_1_five_to_fifty"], "q3": {"rms_b_5": 0.06, "smallest_rms_b_6_to_50": 0.05, "at": 9, "share_removed": 1 / 6}}}}, "a sixth is gone for the tilt"),
            ("ONE-3", "prr-vf", lambda d: {**d, "ibu": {k: ({**x, "grade": {**x["grade"], "flagged": False}} if k == "K5/closure_nuwro/s991000" else x) for k, x in d["ibu"].items()}}, "only one NuWro truth is flagged"),
            ("TRUEW-1", "truew139", lambda d: {**d, "for_the_note": {**d["for_the_note"], "sec_4_1_missing_fractions": {"A7_gibuu": {"rho": 0.18}, "q3": {"rho": 0.12}}}}, "the two shares swapped"),
            ("TRUEW-2", "truew139", lambda d: {**d, "readings": {**d["readings"], "TR-1": {**d["readings"]["TR-1"], "A7_gibuu": {**d["readings"]["TR-1"]["A7_gibuu"], "MO": "no effect"}}}}, "true weights for the missed events have no effect"),
            ("TRUEW-3", "truew139", lambda d: {**d, "for_the_note": {**d["for_the_note"], "sec_4_4_tilt_second_classifier": {**d["for_the_note"]["sec_4_4_tilt_second_classifier"], "rho_OP": 0.04}}}, "nothing is left at the tilt"),
            ("TRUTHS-2", "shapes-new", lambda d: {**d, "truths": [{**x, "grades": [{**y, "probability": 0.001} for y in x["grades"]]} if x["name"] == "W3" else x for x in d["truths"]]}, "a second truth is flagged"),
            ("TILT-2", "tilt-new", lambda d: {**d, "truths": [d["truths"][0], {**d["truths"][1], "grades": [{**x, "probability": 0.001, "verdict": "exceeds"} if x["matrix"] == "with" else x
                                                             for x in d["truths"][1]["grades"]]}]}, "the tilt is flagged with the reported covariance too"),
            ("TILT-6", "tilt139", lambda d: {**d, "truths": [{**d["truths"][0], "grades": [{**x, "z": [0.05, *x["z"][1:]]} for x in d["truths"][0]["grades"]]}, d["truths"][1]]}, "a cell of the prior 0.05 off"),
            ("E3b", "tilt139", lambda d: {**d, "truths": [{**d["truths"][0], "grades": [{**x, "z": [x["z"][0], 0.0101, *x["z"][2:]]} for x in d["truths"][0]["grades"]]}, d["truths"][1]]}, "R01 at 0.0101 of its uncertainty"),
            ("E3b", "tilt139", lambda d: {**d, "truths": [{**d["truths"][0], "B": 39}, d["truths"][1]]}, "39 pseudo-experiments"),
            ("GEN-4", "gen139", lambda d: {**d, "truths": [{**x, "grades": [{**y, "verdict": "exceeds", "probability": 0.004} for y in x["grades"]]} if x["name"] == "nuwro_cv" else x for x in d["truths"]]}, "NuWro is flagged too"),
            ("TILT-7", "gen139", lambda d: {**d, "truths": [{**x, "grades": [{**y, "z": [0.02, *y["z"][1:]]} for y in x["grades"]]} if x["name"] == "mnvtune_v1" else x for x in d["truths"]]}, "the prior's second test 0.02 off"),
            ("GEN-4", "gen139", lambda d: {**d, "truths": [{**x, "grades": [{**y, "z": [*y["z"][:9], 2.5, *y["z"][10:]]} for y in x["grades"]]} if x["name"] == "gibuu_cv" else x for x in d["truths"]]}, "a third cell beyond the limit"),
            ("FOLD-34", "projection", q3_rise, "a clear rise with q3"), ("FOLD-34", "projection", _q3_small_rise, "a rise much larger than its uncertainty"),
            ("BIAS-2", "spectra139", lambda t: t.replace("eavail0/W5: -5.41 sigma, unfolded / true 0.332", "eavail0/W5: -5.41 sigma, unfolded / true 0.732", 1), "one of the worst bins at 0.73 of the truth"),
            ("BIAS-3", "bias-second", lambda t: t.replace("1  0 1.139 |  1  0 1.236", "1  0 1.139 |  1  0 1.536", 1), "an error of 1.5 in one single spectrum"),
            ("BIAS-4", "bias-second", lambda t: t.replace("A7_nuwro       14  0 1.813", "A7_nuwro       14  1 2.013", 1), "a bin beyond the limit by the first count"),
            ("BIAS-5", "spectra139", lambda t: t.replace("0.0436 0.0483", "0.0436 0.0883", 1), "the bins hold 9% of the cross section"),
            ("BIAS-6", "bias-share", lambda t: t.replace("= -1.72 of the uncertainty", "= -1.42 of the uncertainty", 1), "another shift below 0.8 GeV"),
            ("BIAS-6", "bias-marks-out", lambda t: t.replace("A7_gibuu: +2.2259", "A7_gibuu: +1.2259", 1), "another shift in the first q3 range"),
            ("BIAS-8", "bias-prior", lambda t: t.replace("-4.97% of the old value (-5.23% of the new)", "-7.97% of the old value (-8.23% of the new)", 1), "a bin that changes by 8%"),
            ("BIAS-1", "spectra139", lambda t: t.replace("second [15, 6] largest 5.41", "second [15, 7] largest 5.41", 1), "a count that is not its list"),
            *((k, "bias-marks", lambda d: {**d, "J-Eav-W": [5, 11]}, "a bin missing from the list") for k in ("BIAS-7", "BIAS-7b", "BIAS-7c")),
            ("BIAS-2", "bias-second", lambda t: t.replace("our result / simulation, the sum: 1.09", "our result / simulation, the sum: 2.09", 1), "our result is twice the prior there"),
            ("BIAS-7c", "bias-first", lambda t: re.sub(r"\[\('eavail[^|]*\]$", "[('eavail0/W5', -2.5)]", t, flags=re.M), "the count fixed beforehand finds a bin for both"),
            ("BIAS-10", "bias-ibu2d", lambda d: _ibu2_plant(d, "EQ", "A7_genie_mec", "5", "first", 0.9), "binned IBU a tenth better with GENIE with MEC"),
            ("BIAS-11", "bias-ibu2d", lambda d: _ibu2_plant(d, "EQ", "A7_gibuu", "5", "second", 0.5), "binned IBU misses fewer of the bins"),
            ("BIAS-12", "bias-ibu2d", lambda d: _ibu2_plant(d, "EW", "A7_nuwro", "5", "first", 0.7), "binned IBU gives more than half of the truth"),
            ("BIAS-13", "bias-ibu2d", lambda d: _ibu2_plant(d, "EW", "A7_nuwro", "50", "second", 0.8), "binned IBU two fifths better with NuWro after 50 iterations"),
            ("BIAS-15", "bias-ibu2d", lambda d: _ibu2_plant(d, "EW", "A7_gibuu", "10", "second", 0.8), "another ratio after ten iterations"),
            ("BIAS-15", "bias-ibu2d", lambda d: _ibu2_plant(d, "EQ", "A7_nuwro", "5", "second", 1.6), "binned IBU misses more bins of its own"),
            ("BIAS-16", "bias-ibu2d", lambda d: _ibu2_plant(d, "EQ", "A7_genie_mec", "20", "second", 0.9), "binned IBU better with GENIE with MEC after 20 iterations"),
            ("BIAS-16", "bias-ibu2d", lambda d: _ibu2_plant(d, "EW", "A7_gibuu", "30", "first", 0.7), "a ratio above the limit relative to the truth"),
            ("K117-2", "k117", js("global", "k_sum", 1.17 * 1.44), "44% over all events"),
            ("K117-2", "k117-low", js("selections", "reconstructed q3", "global", "k_sum", 1.17 * 1.12), "12% by the reconstructed q3"),
            ("K117-1", "k117-theses", lambda t: t.replace("0.8–1.2 GeV", "0.8–2.0 GeV"), "the thesis goes up to 2 GeV"),
            ("K117-1", "k117-readme", lambda t: t.replace("we found no derivation", "its derivation"), "a derivation is known"),
            ("TRUTHS-1", "fd-reported", lambda d: {**d, "truths": [{**x, "graded": x["graded"] and (x.get("name") or x["truth"]) != "W3"} for x in d["truths"]]}, "one truth is not graded"),
            ("TRUTHS-2", "fd-uninflated", lambda d: {**d, "triggers": {**d["triggers"], "listed": d["triggers"]["listed"][1:]}}, "only one is flagged"),
            ("HCOV-1", "hcov", lambda d: _hc_plant(d, "eavail_w", "g18", "covered", 1), "one joint region contains the truth"),
            ("HCOV-1", "hcov-bins", lambda t: _hc_cell(t, "eavail_q3", "4", "g18_low", "yes", covered="100"), "a sixth bin is low"),
            ("HCOV-2", "hcov", lambda d: _hc_plant(d, "w", "ar23", "low", True), "the joint test in W is low"),
            ("HCOV-3", "hcov", lambda d: _hc_plant(d, "q3", "ar23", "chance_low_with_noise", 0.0048), "another chance"),
            ("HCOV-4", "hcov-bins", lambda t: _hc_cell(t, "eavail_w", "17", "ar23_bias", "-0.2835"), "another bias in one bin"),
            ("HCOV-4", "hcov-bins", lambda t: _hc_cell(t, "eavail_w", "20", "ar23_bias", "-0.9"), "the largest bias is in a bin outside the table"),
            ("HCOV-5", "hcov-bins", lambda t: _hc_cell(t, "q3", "5", "g18_covered", "190"), "another bin has the lowest count"),
            ("HCOV-6", "hcov-bins", lambda t: _hc_cell(t, "eavail_q3", "19", "g18_covered", "30"), "another lowest count"),
            ("HCOV-7", "hcov-rules", lambda t: t.replace("175 or fewer | 30%", "175 or fewer | 57%"), "another chance to notice"),
            ("HCOV-8", "hcov-missing", lambda d: {**d, "share_of_cross_section_prior": 0.00104}, "ten times the share"),
            ("HCOV-9", "hcov-bins", lambda t: _hc_cell(t, "eavail_q3", "12", "ar23_bias", "0.194"), "another bias in the outlined bin"),
            ("BIAS-7", "figs-outlined", lambda d: {**d, "q3": {**d["q3"], "outlined_bins": [11]}}, "the figure outlines another bin"),
            ("FOLD-32", "fold", js(*own, "reads", "fits"), "our result fits"),
            ("FOLD-13", "fold", js("folds", "IBU", "G", 2.4), "the binned IBU does not fit"),
            ("FOLD-12", "fold-clean", js("sets", "sixteen", "reading", "is the cause"), "the background removal is the cause"),
            ("FOLD-37", "fold-response", lambda t: t.replace("first-order bound 35.4%", "first-order bound 55.4%"), "the four responses could explain more than half"),
            ("FOLD-46", "fold-ibu139", lambda d: _ib_plant(d, 'IBU, with', 'q3', 'q3 0.2-0.4', 0.5), "a q3 bin no longer missed"),
            ("FOLD-47", "fold-ibu139", lambda d: _ib_plant(d, 'ours, with', 'sixteen', 'R03', 14.0), "our result misses a third region"),
            ("FOLD-49d", "fold-ibu139", lambda d: _ib_plant(d, 'IBU, with', 'W', 'W 0-1.1', 9.5), "another distance to the limit"),
            ("FOLD-37", "fold-clean", js("sets", "W", "share explained, %", 3.0), "it explains 3% in one spectrum"),
            ("FOLD-12", "fold", js("reading", "summed", "method: background removal"), "only one place left for the cause"),
            ("FOLD-13", "fold", js(*own, "reads", "fits"), "our result fits"), ):
        V2_OVERRIDE[rec] = plant(_v2_read(rec))
        try:
            check(key, dict(base), f"record: {what}")
        finally:
            del V2_OVERRIDE[rec]
    good = all(r[1] for r in fold_claims(base))
    return caught, ok and good


def _s5r_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """Sec. 5's rows: each fails when its printed number or sentence changes, and each record-bound row fails when its record
    moves (S5R_OVERRIDE plants an altered receipt text, V2_OVERRIDE an altered version 2 record)."""
    global S5R_OVERRIDE, Q2_OVERRIDE
    caught, ok = 0, True
    S5, VN, SD = "sec5_xsec.tex", "values_note.tex", "appD_reproducibility.tex"
    plants = (("S5R-3", S5, "within that value's $3.9\\%$ uncertainty", "within that value's $1.9\\%$ uncertainty"),
              ("S5R-3", S5, "Our flux integral is $1.2\\%$ below", "Our flux integral is $1.3\\%$ below"),
              ("S5R-4", "records_r20_sec1to6_202701.tex", "The origin of this $1.2\\%$ difference remains unclear", "The origin of this $1.2\\%$ difference is clear"),
              ("S5R-70", S5, "\\%$ below theirs", "\\%$ above theirs"), ("S5R-71", S5, "much less than either uncertainty", "less than half of either uncertainty"), ("S5R-72", S5, "in every bin except four at the edges", "in every bin except two at the edges"), ("S5R-73", S5, "where the ratio is $0.911$", "where the ratio is $0.411$"),
              ("S5R-6", SD, "in all but one bin if we count every selected", "in every bin if we count every selected"),
              ("S5R-6", SD, "including those outside the phase space.", "except those outside the phase space."),
              ("S5R-6", SD, "event wherever its muon is reconstructed, including", "event, including"),
              ("S5R-61", "records_r20_sec1to6_202701.tex", "instead subtract events outside the phase space as background", "instead count events outside the phase space as signal"),
              ("S5R-7", "records_r20_sec1to6_202701.tex", "brings muon-only IBU closer still but moves muon-only OmniFold further away",
               "brings our binned IBU further away but moves the separate 2D unfolding closer"),
              ("S5R-7", "records_r20_sec1to6_202701.tex", "that choice does not explain the difference between them.", "that choice explains the difference between them."),
              ("S5R-51", "records_r19_sec2to6_20261231.tex", "is $1.133\\pm0.055$ times", "is $1.123\\pm0.055$ times"),
              ("S5R-5", "records_r20_sec1to6_202701.tex", "$\\fvval{c2c1-der}$ for muon-only OmniFold", "$\\fvval{c2c1-dibu}$ for muon-only OmniFold"), ("S5R-74", S5, "lowers the first to 0.20", "lowers the first to 0.02"), ("S5R-74", S5, "from $\\fvval{c2c1-der}$ to 2.21", "from $\\fvval{c2c1-der}$ to 2.12"),
              ("S5R-10", S5, "by $5.9\\%$ for $0.6\\leq q_3<1.2", "by $5.9\\%$ for $0.6\\leq q_3<0.9"), ("S5R-10", S5, "are $5.8\\%$ and $8.6\\%$, and", "are $5.8\\%$ and $6.8\\%$, and"), ("S5R-10", S5, "$p_\\parallel<\\SI{20}{GeV/c}$, by", "$p_\\parallel<\\SI{40}{GeV/c}$, by"),
              ("S5R-31", S5, "changes these bins by at most $0.15\\%$", "changes these bins by at most $0.05\\%$"), ("S5R-31", S5, "their slightly different definition of available energy", "their equal definition of available energy"),
              ("S5R-68", S5, "which is not known, and on", "which is known, and on"), ("S5R-68", S5, "the answer depends on the correlation", "the answer does not depend on the correlation"), ("S5R-75", S5, "The shapes differ at the", "The shapes agree at the"), ("S5R-75", VN, "{fv@vp-shape-chi2-pub}{1135}", "{fv@vp-shape-chi2-pub}{215}"),
              ("S5R-66", S5, "in 2 of the 198 bins tested, by up to", "in 3 of the 198 bins tested, by up to"), ("S5R-66", S5, "and more accurate in none.", "and more accurate in most."),
              ("S5R-42", S5, "These are not statistical pulls (", "These are statistical pulls ("), ("S5R-42", S5, "pulls (Sec.~\\ref{sec:results-compare}).}", "pulls (Sec.~\\ref{sec:results-tension}).}"), ("S5R-42", S5, "between the two results, which is not known, and", "between the two results and"),
              ("S5R-82", S5, "In four of the 20 single bins", "In three of the 20 single bins"), ("S5R-82", S5, "about $13\\%$ higher at $W>3", "about $13\\%$ lower at $W>3"),
              ("S5R-82", S5, "our share is within two standard uncertainties", "our share is within one standard uncertainty"), ("S5R-82", S5, "it is more than the reported uncertainty, and in 12", "it is close to the reported uncertainty, and in 12"),
              ("S5R-80", S5, "by $13.3\\pm5.5\\%$ compared", "by $13.3\\pm5.3\\%$ compared"), ("S5R-81", S5, "has up to $20\\%$ less", "has up to $10\\%$ less"),
              ("S5R-81", S5, "in the same directions", "in the opposite directions"), ("S5R-81", S5, "The largest differences are more", "All differences are more"),
              ("S5R-48", S5, "Our result is also closer to", "Our result is no closer to"), ("S5R-76", S5, "by $17.5\\pm7.5\\%$", "by $15.7\\pm7.5\\%$"), ("S5R-76", S5, "but only by about our uncertainty", "but by more than our uncertainty"), ("S5R-76", VN, "The gap is $17.5\\pm7.5\\%$", "The gap is $17.9\\pm7.5\\%$"), ("S5R-77", S5, "by $18\\pm8\\%$ in the lowest", "by $18\\pm6\\%$ in the lowest"), ("S5R-77", VN, "{fv@vp-eav-r-mid-hi}{1.09}", "{fv@vp-eav-r-mid-hi}{1.19}"), ("S5R-78", S5, "the excess is $13\\pm7\\%$", "the excess is $17\\pm3\\%$"), ("S5R-78", VN, "$12.7\\pm7.2\\%$", "$14.7\\pm7.2\\%$"), ("S5R-79", "records_r20_sec1to6_202701.tex", "We find 11, so the two do not agree.", "We find 11, so the two agree."), ("S5R-83", S5, "\\fvval{pair-ours-ibu-med}", "\\fvval{pair-ours-ref-med}"),
              ("S5R-52", "records_r19_sec2to6_20261231.tex", "This also removes the common part", "This also keeps the common part"),
              ("S5R-53", "records_r19_sec2to6_20261231.tex", "within two standard uncertainties of the prior's", "within one standard uncertainty of the prior's"),
              ("S5R-54", "records_r19_sec2to6_20261231.tex", "against 0.360 ($z=1.37$)", "against 0.361 ($z=1.95$)"),
              ("S5R-55", "records_r19_sec2to6_20261231.tex", "is at 0.182 against 0.184", "is at 0.181 against 0.183"),
              ("S5R-56", "records_r19_sec2to6_20261231.tex", "($z=-1.31$) and at 0.114", "($z=1.31$) and at 0.114"),
              ("S5R-57", "records_r19_sec2to6_20261231.tex", "so they do not test its $W$ intervals separately", "so they test its $W$ intervals separately"),
              ("S5R-58", "records_r19_sec2to6_20261231.tex", "and has no coverage test of its own.", "and has a coverage test of its own."),
              ("S5R-58", "records_r19_sec2to6_20261231.tex", "comes from the reported covariance and has no coverage test of its own", "comes from the reported covariance and has its own coverage test"),
              ("S5R-59", "records_r19_sec2to6_20261231.tex", "is $95.5$ on hydrocarbon", "is $59.5$ on hydrocarbon"),
              ("S5R-59", "records_r19_sec2to6_20261231.tex", "on carbon. Neither is a calibrated significance, and neither takes into account that", "on carbon. Both are calibrated significances, and neither takes into account that"),
              ("S5R-60", "sec3_strategy.tex", "NuWro (carbon), or GiBUU (carbon) to", "NuWro (hydrocarbon), or GiBUU (carbon) to"),
              ("S5R-62", S5, "by up to $18\\%$.", "by up to $20\\%$."),
              ("S5R-62", S5, "both are lower than MINERvA's 2019 flux", "both are higher than MINERvA's 2019 flux"),
              ("S5R-64", "records_r19_sec2to6_20261231.tex", "in the region with the largest cross section, just under half of our uncertainty there", "in the region with the largest cross section, well within our uncertainty there"), ("S5R-63", S5, "less than half of our uncertainty in every", "less than a tenth of our uncertainty in every"),
              ("S5R-64", "records_r19_sec2to6_20261231.tex", "in the region with the largest cross section, just under half of our uncertainty there, and by at most $0.12$ of the uncertainty in any other region. Their order by $\\chi^2$ would not change", "in the region with the largest cross section, just under half of our uncertainty there, and by at most $0.12$ of the uncertainty in any other region. Their order by $\\chi^2$ would change"),
              ("S5R-63", S5, "We made this check after seeing the comparison.", "We planned this check before seeing the comparison."),
              ("S5R-64", "records_r19_sec2to6_20261231.tex", "our result, whose unfolding we did not repeat, the four hydrocarbon predictions would rise relative to our result by about $3\\%$ in the region", "our result, whose unfolding we repeated, the four hydrocarbon predictions would rise relative to our result by about $3\\%$ in the region"), ("S5R-63", S5, "(without repeating our unfolding)", "(repeating our unfolding)"),
              ("S5R-26", S5, "\\fvval{vp-PASSAGE-r16-below}", "\\fvval{vp-PASSAGE-r16-far}"),
              ("S5R-26", VN, "NuWro, and Tune~v1) lie below our result in every", "NuWro, and Tune~v1) lie below our result in most"),
              ("S5R-83", S5, "our result is closest to muon-only OmniFold and furthest from", "our result is closest to muon-only IBU and furthest from"),
              ("S5R-83", VN, "{fv@pair-ours-of-n1}{11}", "{fv@pair-ours-of-n1}{10}"), ("S5R-84", S5, "by more than our uncertainty in 12 bins, and", "by more than our uncertainty in 11 bins, and"),
              ("S5R-85", S5, "disagree in the 205 bins together. For", "agree in the 205 bins together. For"), ("S5R-85", S5, "far below our limit of $2.5\\%$", "far below our limit of $5\\%$"),
              ("S5R-86", S5, "is 0.45 of our uncertainty without", "is 0.44 of our uncertainty without"), ("S5R-86", S5, "less than the 0.70 that", "less than the 0.68 that"),
              ("S5R-86", S5, "no single bin stands out. The typical", "one bin stands out. The typical"), ("S5R-87", S5, "small up to 0.32 of", "small up to 0.5 of"),
              ("S5R-88", SD, "in the 56 bins above", "in the 46 bins above"), ("S5R-88", SD, "the outcome is the same. The systematic", "the outcome changes. The systematic"),
              ("S5R-89", "sec3_strategy.tex", "by more than 0.06 of its uncertainty", "by more than 0.05 of its uncertainty"), ("S5R-90", SD, "at most $0.48\\%$ in any", "at most $0.47\\%$ in any"),
              ("S5R-90", SD, "at most $0.023\\%$ in their sum", "at most $0.02\\%$ in their sum"), ("S5R-90", SD, "more than $4\\times10^{-6}$ of", "more than $3\\times10^{-6}$ of"),
              ("S5R-47", SD, "from 0 to 1 in two models", "from 0 to 1 in three models"),
              ("S5R-29", SD, "more than the $95\\%$ limit at every correlation", "more than the $68\\%$ limit at every correlation"),
              ("S5R-29", SD, "at its own result, as we had planned", "at its own result, as we chose afterwards"),
              ("S5R-29", SD, "limit at every correlation.", "limit at some correlations."),
              ("S5R-P12", "records_r20_sec1to6_202701.tex", "from $0.433$ and from $0.531$, and", "from $0.561$ and from $0.608$, and"),
              ("S5R-P12", "records_r20_sec1to6_202701.tex", "already from $0.287$ and from $0.378$", "already from $0.426$ and from $0.361$"),
              ("S5R-P12", "records_r20_sec1to6_202701.tex", "already from $0.287$ and from $0.378$", "already from $0.361$ and from $0.427$"),
              ("S5R-P12", "records_r20_sec1to6_202701.tex", "from $0.433$ and from $0.531$, and", "from $0.560$ and from $0.607$, and"),
              ("S5R-P12", "records_r20_sec1to6_202701.tex", "from $0.433$ and from $0.531$, and", "from $0.608$ and from $0.560$, and"),
              ("S5R-P13", "records_r20_sec1to6_202701.tex", "they do for $\\rho$ from $0.531$ to 1.", "they do for $\\rho$ from $0.560$ to 1."),
              ("S5R-P13", "records_r20_sec1to6_202701.tex", "For smaller $\\rho$, the answer depends on the conversion,", "For smaller $\\rho$, the shapes agree,"),
              ("S5R-P13", "records_r20_sec1to6_202701.tex", "and from $0.287$ on also on the model", "and from $0.426$ on also on the model"),
              ("S5R-P10", "records_noteapp_statmethods.tex", "and 19.11 when only the 198 modes", "and 19.12 when only the 198 modes"),
              ("S5R-41", S5, "Red points: our result, with its total uncertainty.", "Red points: our result, with its statistical uncertainty;"),
              ("S5R-41", S5, "The predictions are shown without one. The outlines", "The predictions are shown with theirs. The outlines"),
              ("S5R-41", S5, "Lower panel: our result and its uncertainty, divided by each prediction.}", "}"),
              ("S5R-41", S5, "in units of $10^{-38}\\,\\mathrm{cm}^2$ per GeV per nucleon.",
               "in units of $10^{-39}\\,\\mathrm{cm}^2$ per GeV per nucleon."),
              ("S5R-48", VN, "{fv@vp-slices-closer}{30}", "{fv@vp-slices-closer}{29}"),
              ("S5R-49", SD, "Open triangles mark where our result is less accurate", "Open triangles mark where our result is more accurate"),
              ("S5R-66", VN, "Our result is less accurate in 2 of the 198 bins tested", "Our result is less accurate in 3 of the 198 bins tested"),
              ("S5R-47", SD, "we used both covariances, for assumed", "we used one covariance, for assumed"),
              ("S5R-47", SD, "for assumed correlations from 0 to 1 in", "for assumed correlations from 0 to 0.5 in"),
              # the short end of the scan paragraph without the full statement in the paragraph before, in four ways
              ("S5R-43", S5, "farther from it than almost all of these pseudo-experiments do",
               "farther from it than the nominal $\\chi^2$ distribution allows"),
              ("S5R-43", S5, "in which its cross sections are the true ones", "in which the prior's cross sections are the true ones"),
              ("S5R-45", S5, "Open markers, on carbon:", "Open markers, on hydrocarbon:"),
              ("S5R-45", S5, "(only the eight regions at low $p_\\parallel$)", "(only R00--R07)"),
              ("S5R-46", S5, "_i$, not a calibrated significance.", "_i$, a calibrated significance."),
              ("S5R-46", S5, "We therefore give no $\\chi^2$ from our covariances a calibrated significance", "We therefore give every $\\chi^2$ from our covariances a calibrated significance"),
              ("S5R-43", "records_r07_statistics.tex", "The null calibration below, not the metric, sets each test's size.",
               "The metric, not the null calibration below, sets each test's size."),
              ("S5R-43", "records_r07_statistics.tex", "pseudo-experiments that run the full analysis chain at the null truth",
               "the nominal $\\chi^2$ distribution of the metric"),
              ("S5R-43", "records_r07_statistics.tex", "pilot pseudo-experiments at the Tune~v1 null.",
               "the released covariance."))
    labs = {r[0].split(" ")[0]: r[0] for r in sec5r_claims(base)}
    for key, f, old_s, new_s in plants:
        if base[f].count(old_s) != 1:
            ok = False; print(f"  NOT FOUND   S5R mutation {old_s!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old_s, new_s)
        if dict((r[0], r[1]) for r in sec5r_claims(trial))[labs[key]]:
            ok = False; print(f"  NOT CAUGHT  S5R: {old_s} -> {new_s}")
        else:
            caught += 1; print(f"  caught      S5R: {old_s} -> {new_s}")
    qr = _s5r_receipt("qr")
    for key, old_s, new_s in (("S5R-P10", "/ 205 = 19.1059", "/ 205 = 19.1259"), ("S5R-P10", "RESULT: OK", "RESULT: FAIL")):
        if qr.count(old_s) != 1:
            ok = False; print(f"  NOT FOUND   S5R receipt mutation {old_s!r}"); continue
        try:
            S5R_OVERRIDE = {"qr": qr.replace(old_s, new_s)}
            got = dict((r[0], r[1]) for r in sec5r_claims(dict(base)))[labs[key]]
        finally:
            S5R_OVERRIDE = None
        if got:
            ok = False; print(f"  NOT CAUGHT  S5R receipt: {old_s} -> {new_s}")
        else:
            caught += 1; print(f"  caught      S5R receipt: {old_s} -> {new_s}")
    # Version 2's records: each moved so that its row must fail
    import copy

    def _put(*path):
        def ed(d):
            for k in path[:-2]:
                d = d[k]
            d[path[-2]] = path[-1]
        return ed

    def _drop(*path):
        def ed(d):
            for k in path[:-1]:
                d = d[k]
            d.pop(path[-1])
        return ed

    def _txt(key, old, new):
        return lambda d: d.__setitem__(key, d[key].replace(old, new))

    def _ser(name, fn):
        return lambda d: [fn(x) for x in d["series"] if x["name"] == name]
    rate_line = "rate  JOINT D none | N [0.000, 1.000] | rho* none"
    for key, desc, rec, plant in (
            ("S5R-6", "a second bin that disagrees", "fig5", lambda d: d["bins"][100].update(both=d["bins"][100]["fig5"] + 0.01)),
            ("S5R-6", "one bin missing", "fig5", lambda d: d["bins"].pop()),
            ("S5R-6", "the out-of-phase-space rule alone agrees too", "fig5", _put("countings", "R", "verdict", "AGREES")),
            ("S5R-6", "the test of the other rule not supported", "fig5", _put("test_N", "reading", "NOT SUPPORTED")),
            ("S5R-6", "a control failed", "fig5", _put("controls", "same_denominator", False)),
            ("S5R-10", "the low-recoil comparison with one cell", "comparison", _put("with_low_recoil", "cells", [0])),
            ("S5R-P12", "model B, converted at Ref. [7]'s values, above from 0.286", "rho", _put("shape", ("both at X_pub", "B"), "0.286", 0.04)),
            ("S5R-29", "the declared shapes below the limit at rho 0, family C", "rho", _put("shape", ("declared", "C"), "0.000", 0.2)),
            ("S5R-29", "the alternatives not marked as decided afterwards", "rho", _txt("placement-log", "EXPLORATORY: decided after", "DECLARED: decided before")),
            ("S5R-47", "a rho missing from the grid", "rho", _drop("shape", ("declared", "B"), "0.500")),
            ("S5R-47", "a hole in the set above the limit", "rho", _put("shape", ("both at E_R", "C"), "0.800", 0.2)),
            ("S5R-P12", "converted at Ref. [7]'s values, above from 0.432", "rho", _put("shape", ("both at X_pub", "C"), "0.432", 0.04)),
            ("S5R-P12", "converted at ours, above from 0.609", "rho", _put("shape", ("both at E_R", "C"), "0.608", 0.06)),
            ("S5R-P13", "converted at ours, above from 0.609", "rho", _put("shape", ("both at E_R", "C"), "0.608", 0.06)),
            ("S5R-P13", "the edges not confirmed", "rho", _txt("placement-log", "RESULT: every edge is confirmed", "RESULT: an edge differs")),
            ("S5R-31", "0.161% in the second cell", "defratio", _put("ratios", "pz_lt_20", "q3_0.6_1.2", "v2/asc", "ratio", 1.00161)),
            ("S5R-31", "a difference in the first cell", "defratio", _put("ratios", "pz_lt_20", "q3_0.4_0.6", "v2/asc", "ratio", 1.0002)),
            ("S5R-31", "the clamp variant moves the population", "defratio", _put("ratios", "pz_lt_20", "q3_0.6_1.2", "v1/asc_clamp", "S_b", 644000.0)),
            ("S5R-41", "a figure without our uncertainty", "figs", _put("two_p_two_h", "sigma", [0.0] * 7)),
            ("S5R-45", "the values file describes another PDF", "cells16", _put("pdf_sha256", "0" * 64)),
            ("S5R-45", "GiBUU drawn on R04 too", "cells16", _ser("gibuu", lambda x: x["residual_pct"].__setitem__("R04", -1.0))),
            ("S5R-45", "NuWro drawn open", "cells16", _ser("nuwro", lambda x: x.__setitem__("hydrocarbon", False))),
            ("S5R-26", "NuWro above the result in R08", "cells16", _ser("nuwro", lambda x: x["residual_pct"].__setitem__("R08", 0.1))),
            ("S5R-26", "NuWro drawn as a carbon prediction", "cells16", _ser("nuwro", lambda x: x.__setitem__("hydrocarbon", False))),
            ("S5R-51", "the total 1.12 times the prior's", "shares", _put("total_over_tune_v1", "ratio", 1.12)),
            ("S5R-51", "a total over another phase space", "shares", _put("total_over_tune_v1", "where", "the full phase space")),
            ("S5R-51", "the 135 MeV shares", "shares", _put("definition", "135")),
            ("S5R-51", "shares of another projection", "shares", _put("inputs_sha256", "projection.json", "0" * 64)),
            ("S5R-52", "parts that do not add up to the total", "shares", _put("checks", "J-Eav-W", "sum_over_total_minus_1", 0.01)),
            ("S5R-53", "a region at two standard uncertainties", "shares", _put("regions", "b", "z", 2.0)),
            ("S5R-53", "a region marked at the threshold", "shares", _put("regions", "b", "at_or_beyond_threshold", True)),
            ("S5R-54", "a1 with the largest difference", "shares",
             lambda d: d["regions"]["a1"].update(sigma=0.0012, z=(d["regions"]["a1"]["share"] - d["regions"]["a1"]["share_tune_v1"]) / 0.0012)),
            ("S5R-55", "the prior's share moved without its z", "shares", _put("regions", "a", "share_tune_v1", 0.1840)),
            ("S5R-56", "the parts split at 0.5", "shares", _put("notes", "definitions", "a1", "q3", [0.4, 0.5])),
            ("S5R-56", "parts that do not add up to region a", "shares",
             lambda d: d["regions"]["a2"].update(share=0.1140, ratio_to_tune_v1=0.1140 / d["regions"]["a2"]["share_tune_v1"],
                                                 z=(0.1140 - d["regions"]["a2"]["share_tune_v1"]) / d["regions"]["a2"]["sigma"])),
            ("S5R-57", "a low-recoil region with a bound in W", "shares", _put("notes", "definitions", "a", "W", [0.0, 1.8])),
            ("S5R-58", "an uncertainty without the inflation", "shares", _put("notes", "uncertainty", "without the inflation")),
            ("S5R-59", "chi2 on hydrocarbon 88.4", "nuwroch", _put("main", "chi2", "total", "chi2", 88.4)),
            ("S5R-59", "chi2 on carbon 83.8", "nuwroch", _put("carbon", "chi2", "total", "chi2", 83.8)),
            ("S5R-59", "the covariance before the last term", "nuwroch", _put("main", "chi2", "total", "matrix", "C_total + C_resp + C_PL5D + V_g")),
            ("S5R-59", "shape-only, 15 degrees of freedom", "nuwroch", _put("main", "chi2", "total", "ndf", 15)),
            ("S5R-59", "carbon and hydrocarbon exchanged", "nuwroch", lambda d: d.update(main=d["carbon"], carbon=d["main"])),
            ("S5R-59", "another prediction than the figure's", "nuwroch", _put("main", "residual_pct", "R08", -27.0)),
            ("S5R-62", "the 2019 flux 25% higher at 40-50 GeV", "fluxtail", _put("flux_published_2019_over_ours", "40-50", "published_over_ours", 1.25)),
            ("S5R-62", "the 2019 flux lower at 20-25 GeV", "fluxtail", _put("flux_published_2019_over_ours", "20-25", "published_over_ours", 0.99)),
            ("S5R-62", "the current table 3% above ours at 45-50 GeV", "fluxtail", _put("flux_published_2019_over_ours", "45-50", "current_table_over_ours", 1.03)),
            ("S5R-63", "NuWro up 0.6 of the uncertainty in R14", "fluxtail",
             _put("regions", "nuwro_hydrocarbon", "change_over_our_sigma", "relative_to_our_result", 14, 0.6)),
            ("S5R-63", "GENIE up 0.13 of the uncertainty in R13", "fluxtail", _put("regions", "genie_cv", "change_over_our_sigma", "relative_to_our_result", 13, 0.13)),
            ("S5R-63", "GENIE falls by 0.05 of the uncertainty in R05", "fluxtail", _put("regions", "genie_cv", "change_over_our_sigma", "relative_to_our_result", 5, -0.05)),
            ("S5R-63", "NuWro below GENIE with the 2019 flux", "fluxtail", _put("regions", "nuwro_hydrocarbon", "chi2_2019_flux_all", "total", 52.0)),
            ("S5R-63", "a record that does not say when it was calculated", "fluxtail", _put("status", "PRELIMINARY")),
            ("S5R-63", "another NuWro chi2 than the note's", "fluxtail", _put("regions", "nuwro_hydrocarbon", "chi2_our_flux", "total", 83.5)),
            ("S5R-60", "the generator term on hydrocarbon", "nuwroch", _put("limit", "the covariance's generator term was made on hydrocarbon")),
            ("S5R-26", "MINERvA Tune v1 above the result in R14", "cells16", _ser("mnvtune_v1", lambda x: x["residual_pct"].__setitem__("R14", 0.1))),
            ("S5R-46", "the bands under another covariance", "cells16", _put("covariance", "C_total")),
            ("S5R-46", "R05's band 10% wider", "cells16",
             lambda d: d["relative_sigma_reported_pct"].__setitem__("R05", 1.1 * d["relative_sigma_reported_pct"]["R05"])),
            ("S5R-79", "our result closer to IBU by one bin", "pairs", _put("with the scaling", "ours-ibu", "beyond_ours", [39, 12])),
            ("S5R-83", "our result closer to IBU than to muon-only OmniFold", "new2d-pairs", _put("with the scaling", "ours-of", "beyond_ours", [41, 0])),
            ("S5R-83", "the median difference in another order", "new2d-pairs", _put("with the scaling", "ours-of", "median_pct", 2.7)),
            ("S5R-83", "one more bin between IBU and Ref. [7]", "new2d-pairs", _put("with the scaling", "ibu-ref", "beyond_ref", [17, 5])),
            ("S5R-84", "the count with the scaling", "new2d-pairs", _put("without the scaling", "ours-of", "beyond_ours", [11, 0])),
            ("S5R-85", "the 205 bins above the limit", "muon205", _put("tests", "joint", "p", 0.03)),
            ("S5R-85", "a trial run of the comparison", "muon205", _put("status", "TRIAL")),
            ("S5R-86", "a difference in the total", "muon205", _put("tests", "total", "p", 0.02)),
            ("S5R-86", "one bin beyond the limit", "muon205", _put("single_bins_beyond_3.67_sigma", [17])),
            ("S5R-86", "the size with the scaling", "muon205", _put("size", "bins", 0.4393)),
            ("S5R-86", "the expected size with the scaling", "muon205", _put("prepared", "size_expected_by_chance", "without", "bins", 0.6838)),
            ("S5R-87", "a small difference", "muon205", _put("outcome", "small", "joint", True)),
            ("S5R-88", "another number of bins", "muon205", _put("prepared", "starting_shape_too_small", "bins", 55)),
            ("S5R-88", "another outcome with the run periods", "muon205", _put("with_the_run_period_term", "tests", "joint", "p", 0.03)),
            ("S5R-89", "a region moved by 0.07", "prior-norm", lambda d: d["arms"]["Norm_2"]["change_over_sigma"].__setitem__(3, -0.07)),
            ("S5R-89", "another factor", "prior-norm", _put("arms", "Norm_1", "scale", 0.9)),
            ("S5R-90", "a region moved by 0.5%", "prior-norm", lambda d: d["arms"]["Norm_1"]["change_percent"].__setitem__(7, -0.5)),
            ("S5R-90", "a sum moved by 0.03%", "prior-norm", lambda d: d["arms"]["Norm_2"]["change_percent"].__setitem__(16, 0.03)),
            ("S5R-90", "more noise", "prior-norm", lambda d: d["arms"]["Norm_3"]["change_over_sigma"].__setitem__(0, 5e-6)),
            ("S5R-79", "the limit met", "agree", _put("holds", "b", True)),
            ("S5R-82", "a W spectrum with the prior's last bin", "projection", lambda d: d["views"]["P-W"]["f_B"].__setitem__(5, 1.1329 * d["views"]["P-W"]["prior_tune_v1"][5])),
            ("S5R-82", "a region at two standard uncertainties", "shares", _put("regions", "b", "z", 2.0)),
            ("S5R-80", "a larger uncertainty of the total", "projection", _put("views", "TOT", "ratio_to_prior_sigma", [0.065])),
            ("S5R-81", "a last bin of the p_T spectrum as the prior has it", "projection", lambda d: d["views"]["P-pT"]["f_B"].__setitem__(13, 1.1329 * d["views"]["P-pT"]["prior_tune_v1"][13])),
            ("S5R-81", "Ref. [7] in other cells", "four", lambda d: d["cells"].reverse()),
            ("S5R-48", "one bin closer to the prior", "comparison", _put("with_minerva_1D", "closer_of_30", 29))):
        was = rho139() if rec == "rho" else v2rec(rec)
        d = copy.deepcopy(was)
        plant(d)
        if d == was:
            ok = False; print(f"  NOT FOUND   S5R version 2 plant {desc}"); continue
        try:
            V2_OVERRIDE[rec] = d
            got = dict((r[0], r[1]) for r in sec5r_claims(dict(base)))[labs[key]]
        finally:
            V2_OVERRIDE.pop(rec, None)
        if got:
            ok = False; print(f"  NOT CAUGHT  S5R version 2: {desc}")
        else:
            caught += 1; print(f"  caught      S5R version 2: {desc}")
    # Q8's rows, the four-way figure and Q10's pins: an installed figure that is not the record's, the records' design says the
    # cross covariance can be formed, a retired figure installed again.
    r10 = r10_records()
    mf = (HERE / "make_figures.sh").read_text()
    for key, desc, name, val in (
            ("S5R-41", "the installed figure's sha256 pin moved", "Q8_FIG8_SHA", "0" * 64),
            ("S5R-49", "the installed figure's sha256 pin moved", "FOURWAY_SHA", "0" * 64),
            ("S5R-49", "another figure installed", "Q10_MF_OVERRIDE", mf.replace(FOURWAY_SHA, "1" * 64)),
            ("S5R-45", "the installed figure's sha256 pin moved", "Q10_FIG_SHA", "0" * 64),
            ("S5R-46", "a retired figure installed again", "Q10_MF_OVERRIDE",
             mf.replace("# install_current_fig fived16_headline.pdf", "install_current_fig fived16_headline.pdf", 1)),
            ("S5R-42", "the quad4 design says the universes are public", "R10_OVERRIDE",
             {**r10, "qdesign": (r10["qdesign"] or "").replace("replicas are not public", "replicas are public")})):
        if val == mf:
            ok = False; print(f"  NOT FOUND   S5R Q8 plant {desc}"); continue
        if name == "R10_OVERRIDE" and val["qdesign"] == r10["qdesign"]:
            ok = False; print(f"  NOT FOUND   S5R Q8 plant {desc}"); continue
        old = globals()[name]
        try:
            globals()[name] = val
            got = dict((r[0], r[1]) for r in sec5r_claims(dict(base)))[labs[key]]
        finally:
            globals()[name] = old
        if got:
            ok = False; print(f"  NOT CAUGHT  S5R Q8: {desc}")
        else:
            caught += 1; print(f"  caught      S5R Q8: {desc}")
    # Q9's row: the code's p value moved off the Monte Carlo rank rule
    code = (HERE.parents[1] / Q9_INFER).read_text()
    planted = code.replace(Q9_CODE, Q9_CODE.replace("(k + 1) / (B + 1)", "k / B"), 1)
    if planted == code:
        ok = False; print("  NOT FOUND   S5R Q9 plant: the p-value line")
    else:
        try:
            globals()["Q9_CODE_OVERRIDE"] = planted
            got = dict((r[0], r[1]) for r in sec5r_claims(dict(base)))[labs["S5R-43"]]
        finally:
            globals()["Q9_CODE_OVERRIDE"] = None
        if got:
            ok = False; print("  NOT CAUGHT  S5R Q9: p = k / B")
        else:
            caught += 1; print("  caught      S5R Q9: p = k / B")
    return caught, ok


def _v2_front_self_test(base: dict[str, str]) -> tuple[int, bool]:
    """The abstract's and Sec. 1's version 2 rows: a changed number or claim, a moved record and a moved pin must fail the row.
    Returns (caught, ok)."""
    import copy
    caught, ok = 0, True
    MN, SI, S2 = "main_note.tex", "sec_intro.tex", "sec2_datasets.tex"
    labs = {r[0].split(" ")[0]: r[0] for r in v2_front_claims(base)}

    def judge(key: str, desc: str, trial) -> None:
        nonlocal caught, ok
        if dict((r[0], r[1]) for r in v2_front_claims(trial))[labs[key]]:
            ok = False; print(f"  NOT CAUGHT  V2F: {desc}")
        else:
            caught += 1; print(f"  caught      V2F: {desc}")
    for key, f, old, new in (
            ("V2F-1", MN, "agrees with MINERvA's published value to within 1\\%", "agrees with MINERvA's published value to within 0.5\\%"),
            ("V2F-2", "records_r20_sec1to6_202701.tex", "its shape differs by more than their uncertainty", "its shape agrees within their uncertainty"),
            ("V2F-3", "records_r20_sec1to6_202701.tex", "in each of the eight regions", "in each of the sixteen regions"),
            ("V2F-3", "records_r20_sec1to6_202701.tex", "predictions lie below our central values", "predictions lie above our central values"),
            ("V2F-4", "records_r20_sec1to6_202701.tex", "42 of the 205 bins differ", "43 of the 205 bins differ"),
            ("V2F-5", SI, "contribution to GENIE 2.12.10 closes", "contribution to GENIE 2.12.10 nearly closes"),
            ("V2F-6", SI, "\\fvval{vp-int-dpct-whole}", "\\fvval{vp-int-dpct-within}"),
            ("V2F-6", "values_note.tex", "\\@namedef{fv@vp-int-dpct-whole}{1}", "\\@namedef{fv@vp-int-dpct-whole}{2}"),
            ("V2F-6", "values_note.tex", "\\@namedef{fv@vp-int-dpct-whole}{1}", "\\@namedef{fv@vp-int-dpct-whole}{0.9}"),
            ("V2F-3", "records_r20_sec1to6_202701.tex", "all four hydrocarbon predictions lie below our central values at high", "all three hydrocarbon predictions lie below our central values at high"),
            ("V2F-7", SI, "in every high-$p_T$ cell,", "in most high-$p_T$ cells,"),
            ("V2F-7", SI, "All four hydrocarbon generator", "All three hydrocarbon generator"),
            ("V2F-8", S2, "form sixteen supported regions", "form fifteen supported regions"),
            ("V2F-9", S2, "\\fvval{h2-nsupported} are supported:", "\\fvval{h2-nmerge} are supported:"),
            ("V2F-10", S2, "is reconstructed in the same region, against", "is reconstructed in another cell, against")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   V2F mutation {old!r}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        judge(key, f"{old} -> {new}", trial)

    def at(*path):
        def ed(d):
            for k in path[:-2]:
                d = d[k]
            d[path[-2]] = path[-1]
        return ed

    def above(d):
        next(x for x in d["series"] if x["name"] == "genie_mec")["residual_pct"]["R11"] = 0.1
    for keys, desc, rec, plant in (
            (("V2F-1",), "the integral 1.2% above MINERvA's", "comparison", at("with_minerva_M205", "integral_ratio", 1.012)),
            (("V2F-6",), "the integral 1.6% above MINERvA's", "comparison", at("with_minerva_M205", "integral_ratio", 1.016)),
            (("V2F-2",), "a shape-only chi2 below its limit", "comparison", at("shape_only", "primary", "chi2", 238.0)),
            (("V2F-2",), "the shape-only chi2 under our covariance", "comparison", at("shape_only", "primary", "covariance", "ours")),
            (("V2F-3", "V2F-7"), "GENIE with 2p2h above the result in R11", "cells16", above),
            (("V2F-3", "V2F-7"), "NuWro above the result in R14", "cells16",
             lambda d: next(x for x in d["series"] if x["name"] == "nuwro")["residual_pct"].update(R14=0.1)),
            (("V2F-8",), "other regions at 139.57 MeV", "merge139", at("against_the_committed_cells", "same_regions", False)),
            (("V2F-8",), "another order of the merges", "merge139", at("against_the_committed_cells", "same_order", False)),
            (("V2F-8",), "11 merges", "merge139", lambda d: (d["definition"].update(n_merges=11, steps=d["definition"]["steps"][:11]),
                                                            d["against_the_committed_cells"].update(n_merges=[11, 11]))),
            (("V2F-8",), "the merge rule at 135 MeV", "merge139", at("pion_mass_MeV", "135")),
            (("V2F-8",), "R10 below the threshold", "sec2", at("cells", 10, "purity_139", 0.0999)),
            (("V2F-8", "V2F-9", "V2F-10"), "the 135 MeV control failed", "sec2", at("control_135", "FAIL")),
            (("V2F-9",), "a supported box below 1000 expected events", "sec2", at("boxes", 5, "expected_reco_signal_139", 999.0)),
            (("V2F-9",), "a supported box below 1000 selected truth weight", "sec2", at("boxes", 5, "truth_selected_139", 999.0)),
            (("V2F-9",), "one more box supported", "sec2", lambda d: d["boxes"][2].update(expected_reco_signal_139=2000.0, truth_selected_139=2000.0)),
            (("V2F-9",), "one box fewer at both masses", "sec2", lambda d: d["boxes"][5].update(expected_reco_signal_135=999.0, expected_reco_signal_139=999.0)),
            (("V2F-10",), "the smallest of the four 0.154", "sec2",
             lambda d: (d["cells"][2].update(stability_139=0.17), d["cells"][6].update(stability_139=0.154))),
            (("V2F-10",), "R00 among the four", "sec2", at("cells", 0, "stability_139", 0.2)),
            (("V2F-10",), "the largest of the other twelve 0.82", "sec2",
             lambda d: max(d["cells"], key=lambda c: c["stability_139"]).update(stability_139=0.82)),
            (("V2F-4",), "one bin fewer beyond MINERvA's uncertainty", "four",
             lambda d: d["projection"].__setitem__(next(i for i, (r, u) in enumerate(zip(d["projection"], d["minerva_sigma"])) if abs(r - 1) > u), 1.0)),
            (("V2F-5",), "2p2h closes 48% of the gap", "figs",
             lambda d: (d["two_p_two_h"].__setitem__("genie_mec", [a + 0.48 * (b - a) for a, b in zip(d["two_p_two_h"]["genie"], d["two_p_two_h"]["ours"])]),
                        d["two_p_two_h"]["below_0.4_GeV"].__setitem__("share_closed_percent", 48.0)))):
        d = copy.deepcopy(v2rec(rec))
        plant(d)
        if d == v2rec(rec):
            ok = False; print(f"  NOT FOUND   V2F record plant {desc}"); continue
        try:
            V2_OVERRIDE[rec] = d
            for key in keys:
                judge(key, f"record: {desc}", dict(base))
        finally:
            V2_OVERRIDE.pop(rec, None)
    keep = V2_PINS["four"]
    try:
        V2_PINS["four"] = (keep[0], "0" * 64)
        _v2_read.cache_clear()
        judge("V2F-4", "a record that is not the pinned file", dict(base))
    finally:
        V2_PINS["four"] = keep
        _v2_read.cache_clear()
    return caught, ok


def self_test() -> int:
    """Every printed value, moved by one unit in its last digit in the direction that must fail, is rejected."""
    base = load()
    base_rows = evaluate(base)
    ok = all(g for _, g, _ in base_rows)
    if not ok:
        # D02 item 2 (infra-247's measurement, note-exec 2026-12-20): a sweep over failing sources took ~184 s in CI and
        # can prove little, since most sections judge a perturbation by all rows passing. Report the failing rows and
        # every CHECKS value that has nothing to perturb (the review-cycle-2 NOT FOUND line, by the same re.search, with
        # no evaluate), then fail without the sweep. Passing sources take the full sweep below, unchanged.
        for lab, good, _ in base_rows:
            if not good:
                print(f"  BASE FAILS  {lab}")
        for label, src, pat, _fn, _mode in CHECKS:
            if re.search(pat, text(src, base)) is None:
                print(f"  NOT FOUND   {label}: the printed value is not in {src}")
        print("  SWEEP SKIPPED  the unperturbed sources already fail, so the perturbation sweep is not run")
        print("SELF-TEST ::FAIL (sources fail before any perturbation)")
        return 1
    caught = 0
    waived = 0
    if not gzip_self_test():  # a reader check, reported on its own line, not counted as a perturbation
        ok = False
    # The high-p_par claims: each sentence reworded, and each planted record, must be rejected
    # The OOFVC claims: each sentence reworded, and each planted record, must be rejected.
    for f, old_s, new_s in (("records_r13_sec5.tex", "charged-current events that fall outside the truth phase space as signal.",
                             "charged-current events that fall outside the truth phase space as background."),
                            ("records_r13_sec5.tex", "counts the selected $\\nu_\\mu$ charged-current events", "counts the selected events"),
                            ("records_r13_sec5.tex", "whose true muon is in the reported $p_T$--$p_\\parallel$ range",
                             "whose true muon is anywhere outside the reported $p_T$--$p_\\parallel$ range"),
                            ("records_r13_sec5.tex", "This reclassification therefore does not account for", "This reclassification therefore accounts for"),
                            ("records_r13_sec5.tex", "This reclassification therefore does not", "This convention therefore does not"),
                            ("records_r13_sec5.tex", "MINERvA's released comparison code counts the selected", "The MINERvA Analysis Toolkit counts the selected"),
                            ("records_r13_sec5.tex", "falls from \\fvval{c2c1-dibu} to", "falls from 0.54 to"),
                            ("records_r13_sec5.tex", "per bin with the same metric, $V_{\\mathrm{pub}}$. MINERvA's released",
                             "per bin with the same metric, $V_{\\mathrm{pub}}$. Ten-iteration IBU gives 0.54 per bin. MINERvA's released"),
                            ("records_r13_sec5.tex", "instead subtracts these events as background.", "instead subtracts these events as signal."),
                            ("records_r13_sec5.tex", "Our production convention instead subtracts", "Our production convention instead keeps"),
                            ("records_r13_sec5.tex", "This reclassification therefore does not account for the 2D shape",
                             "The signal convention of MINERvA's released comparison code therefore does not account for the 2D shape")):
        t = text(f, base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   OOFVC mutation {old_s!r}"); ok = False; continue
        trial = dict(base)
        trial[f] = t.replace(old_s, new_s)
        if all(r[1] for r in evaluate(trial)):
            print(f"  NOT CAUGHT  OOFVC: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      OOFVC: {old_s} -> {new_s}")
    trial = dict(base)
    trial["values_fived16.tex"] = base["values_fived16.tex"].replace(r"\@namedef{fv@c2c1-der}{2.12}", r"\@namedef{fv@c2c1-der}{2.13}")
    if all(r[1] for r in evaluate(trial)):
        print("  NOT CAUGHT  OOFVC: c2c1-der printed 2.13"); ok = False
    else:
        caught += 1; print("  caught      OOFVC: c2c1-der printed 2.13")

    def plant_of(what, fn):
        global OOFVC_OVERRIDE
        nonlocal ok, caught
        import copy as copy_mod
        data = copy_mod.deepcopy(oofvc())
        fn(data)
        OOFVC_OVERRIDE = data
        try:
            rows = dict((r[0], r[1]) for r in evaluate(base))
        except (ValueError, KeyError, TypeError):
            rows = {"refused": False}
        finally:
            OOFVC_OVERRIDE = None
        if all(rows.values()):
            print(f"  NOT CAUGHT  OOFVC planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      OOFVC planted: {what}")
    sc = lambda d: d["score"]
    plant_of("a control failing", lambda d: sc(d)["controls"]["C-MOVE"].__setitem__("pass", False))
    plant_of("controls_pass false", lambda d: sc(d).__setitem__("controls_pass", False))
    plant_of("r_ER INTERMEDIATE", lambda d: sc(d)["bands"].__setitem__("r_ER", "INTERMEDIATE"))
    plant_of("r_ER 1.06", lambda d: sc(d)["ratios"].__setitem__("r_ER", 1.06))
    plant_of("r_IBU LITTLE CHANGE", lambda d: sc(d)["bands"].__setitem__("r_IBU", "LITTLE CHANGE"))
    plant_of("another primary statement", lambda d: sc(d)["statements"].__setitem__("primary", "No statement; the numbers are reported"))
    plant_of("D_IBU_R 0.21", lambda d: sc(d)["operands"].__setitem__("D_IBU_R", 0.21))
    plant_of("D_ER_R 2.22", lambda d: sc(d)["operands"].__setitem__("D_ER_R", 2.22))
    plant_of("D_IBU_R not the K = 10 entry", lambda d: sc(d)["descriptive"]["D_IBU_every_K"]["R"].__setitem__("10", 0.3))
    plant_of("D_ER_0 off Tier 1", lambda d: sc(d)["controls"]["C-BASE"].__setitem__("D_ER_vs_tier1_rel", 1e-3))
    plant_of("MINERvA's code counts non-CC events as signal", lambda d: d.__setitem__("decl", d["decl"].replace("| selected event that is not ν_μ CC (NC, ν̄_μ, ν_e) | background | background |", "| selected event that is not ν_μ CC (NC, ν̄_μ, ν_e) | background | signal |")))
    plant_of("MINERvA's code calls them background", lambda d: d.__setitem__("decl", d["decl"].replace("| **signal**: it fills the efficiency numerator", "| background: it fills the efficiency numerator")))
    plant_of("production counts them as signal", lambda d: d.__setitem__("decl", d["decl"].replace("| **background**, subtracted (`runEventLoopOmniFold.cpp:1453-1456`", "| **signal** (`runEventLoopOmniFold.cpp:1453-1456`")))
    plant_of("the declaration's released-code caution", lambda d: d.__setitem__("decl", d["decl"].replace("this is the convention of MINERvA's released comparison code. Parity with", "this is the convention of the 2021 publication. Parity with")))
    plant_of("the declaration's ruling-3 approximation", lambda d: d.__setitem__("decl", d["decl"].replace("This is an approximation to MINERvA's truth-overflow handling.", "This is MINERvA's truth-overflow handling.")))
    plant_of("the declaration's K not 10", lambda d: d.__setitem__("decl", d["decl"].replace("- D_IBU^0 and D_IBU^R at K = 10;", "- D_IBU^0 and D_IBU^R at K = 5;")))
    plant_of("the moved rows not limited to the grid", lambda d: d.__setitem__("decl", d["decl"].replace("Only rows whose true muon is in the grid are included (step 3).", "All rows are included.")))
    # The PTMC claims: each sentence reworded, and each planted record, must be rejected.
    for old_s, new_s in (("$T=128.5$", "$T=128.6$"), ("against 74.9 at the", "against 75.0 at the"),
                         ("130.7 at the maximum", "131.7 at the maximum"), ("of 200 paired replicas", "of 300 paired replicas"),
                         ("in the 50 retained modes", "in the 75 retained modes"),
                         ("This value is above the 95th percentile but not above the maximum.", "This value is above the maximum."),
                         ("with one shared refinement of both unfoldings", "with separate refinements of both unfoldings"),
                         ("with this reclassification and", "with the production convention and"),
                         ("with this reclassification and with one", "with this convention and with one"),
                         ("$T=129.1$", "$T=129.2$"), ("its maximum is 97.8", "its maximum is 98.8"),
                         ("Its 95th percentile is 76.9", "Its 95th percentile is 77.9"),
                         ("so this value is above the maximum.", "so this value is below the maximum."),
                         ("replicas and 75 modes, so", "replicas and 50 modes, so"),
                         ("from the same bootstrap draws, with the same numbers of replicas and retained modes",
                          "on the same replicas and modes"),
                         ("used \\fvval{c2c1-nrep} replicas", "used 200 replicas"),
                         ("and the separate-refit protocol of the $T=\\fvval{c2c1-T}$ test",
                          "and the shared-refinement protocol of the $T=\\fvval{c2c1-T}$ test"),
                         ("protocol of the $T=\\fvval{c2c1-T}$ test, the paired", "protocol of the $T=128.5$ test, the paired"),
                         ("The $T=\\fvval{c2c1-T}$ test used", "The $T=128.5$ test used"),
                         ("so its $T$ is not directly comparable", "so its $T$ is directly comparable"),
                         ("cannot determine whether the counting convention changed the reading.",
                          "shows that the counting convention changed the reading."),
                         ("The two arms also differ in refinement protocol", "The two arms share one refinement protocol")):
        t = text("records_noteapp_supplementary.tex", base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   PTMC mutation {old_s!r}"); ok = False; continue
        trial = dict(base)
        trial["records_noteapp_supplementary.tex"] = t.replace(old_s, new_s)
        if all(r[1] for r in evaluate(trial)):
            print(f"  NOT CAUGHT  PTMC: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      PTMC: {old_s} -> {new_s}")
    trial = dict(base)
    trial["values_fived16.tex"] = base["values_fived16.tex"].replace(r"\@namedef{fv@c2c1-nrep}{300}", r"\@namedef{fv@c2c1-nrep}{301}")
    if all(r[1] for r in evaluate(trial)):
        print("  NOT CAUGHT  PTMC: c2c1-nrep printed 301"); ok = False
    else:
        caught += 1; print("  caught      PTMC: c2c1-nrep printed 301")
    trial = dict(base)
    trial["values_fived16.tex"] = base["values_fived16.tex"].replace(r"\@namedef{fv@c2c1-T}{382.8}", r"\@namedef{fv@c2c1-T}{382.9}")
    assert trial["values_fived16.tex"] != base["values_fived16.tex"], "the c2c1-T plant did not apply"
    if all(r[1] for r in evaluate(trial)):
        print("  NOT CAUGHT  PTMC: c2c1-T printed 382.9"); ok = False
    else:
        caught += 1; print("  caught      PTMC: c2c1-T printed 382.9")

    def plant_pt(what, fn):
        global PTMC_OVERRIDE
        nonlocal ok, caught
        import copy as copy_mod
        data = copy_mod.deepcopy(ptmc())
        fn(data)
        PTMC_OVERRIDE = data
        try:
            rows = dict((r[0], r[1]) for r in evaluate(base))
        except (ValueError, KeyError, TypeError):
            rows = {"refused": False}
        finally:
            PTMC_OVERRIDE = None
        if all(rows.values()):
            print(f"  NOT CAUGHT  PTMC planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      PTMC planted: {what}")
    ps = lambda d: d["score"]
    rd = lambda d, k: d["score"]["readings"][k]
    dr = lambda old, new: (lambda d: d.__setitem__("decl", d["decl"].replace(old, new)))
    plant_pt("a control failing", lambda d: ps(d)["controls"]["C-SHAPE"].__setitem__("pass", False))
    plant_pt("C-COUPLE failing for R", lambda d: ps(d)["controls"]["C-COUPLE"]["p_R_c"].__setitem__("pass", False))
    plant_pt("a C-D4 mismatch", lambda d: ps(d)["controls"]["C-D4"].__setitem__("mismatch", ["c2_replica_b1.npz"]))
    plant_pt("disposition not formed", lambda d: ps(d).__setitem__("disposition", "unavailable"))
    plant_pt("primary K 5", lambda d: ps(d).__setitem__("primary_K", 5))
    plant_pt("R reads differ", lambda d: rd(d, "R_K10").__setitem__("reading", "differ"))
    plant_pt("R's T above its max", lambda d: rd(d, "R_K10").__setitem__("T", 131.0))
    plant_pt("R at 300 replicas", lambda d: rd(d, "R_K10").__setitem__("n_replicas", 300))
    plant_pt("R at rank 75", lambda d: rd(d, "R_K10").__setitem__("rank", 75))
    plant_pt("R's q95 75.0", lambda d: rd(d, "R_K10").__setitem__("q95", 75.0))
    plant_pt("B reads marginal", lambda d: rd(d, "B_K10").__setitem__("reading", "marginal"))
    plant_pt("B's T below its max", lambda d: rd(d, "B_K10").__setitem__("max", 130.0))
    plant_pt("B's T 129.2", lambda d: rd(d, "B_K10").__setitem__("T", 129.2))
    plant_pt("PTMC-R1 agree", lambda d: ps(d).__setitem__("PTMC-R1", "agree"))
    plant_pt("PTMC-B marginal", lambda d: ps(d).__setitem__("PTMC-B", "marginal"))
    plant_pt("statement row 1", lambda d: ps(d)["statement"].__setitem__("row", 1))
    plant_pt("another statement text", lambda d: ps(d)["statement"].__setitem__("text", "Under R, the paired test reads marginal at N = 200."))
    plant_pt("another scope", lambda d: ps(d)["statement"].__setitem__("scope", "the full 224-cell vector"))
    plant_pt("read 2 at rank 76", lambda d: d["c2c1"]["K10"]["C2-R1"].__setitem__("rank", 76))
    plant_pt("R at the test above's N and rank", lambda d: rd(d, "R_K10").update({"n_replicas": 300, "rank": 75}))
    plant_pt("read 2's T 383.0", lambda d: d["c2c1"]["K10"]["C2-R1"].__setitem__("T", 383.0))
    plant_pt("the declaration's no-attribution line", dr('- "all else held fixed", or attributing a change of reading to the convention alone;', '- "all else held fixed";'))
    plant_pt("the declaration's not-the-cause line", dr("- that the convention is the cause of the IBU-OmniFold difference;", "- that the methods differ;"))
    plant_pt("read 2 at 299 replicas", lambda d: d["c2c1"]["K10"]["C2-R1"].__setitem__("n_replicas", 299))
    plant_pt("the declaration's row 2 another pair", dr("| marginal or agree | formed, differ |", "| marginal or agree | formed, marginal |"))
    plant_pt("the declaration's scope", dr("Every statement concerns **statistical detectability in the retained rank-50 modes, at K = 10.**", "Every statement concerns the methods."))
    plant_pt("the declaration's marginal rule", dr("| q̂₉₅ < T_R ≤ max̂ | **marginal** |", "| q̂₉₅ < T_R | **marginal** |"))
    plant_pt("the declaration's differ rule", dr("| T_R > max̂ | **differ** |", "| T_R > q̂₉₅ | **differ** |"))
    plant_pt("the declaration's caveat", dr("so the change of reading is not isolated to the convention.", "so the change of reading is due to the convention."))
    plant_pt("no shared refinement", dr("- Here both methods consume one w̃, so δ carries no refit-to-refit noise.", "- Here each method has its own w̃."))
    plant_pt("B not separate refits", dr("B's products were made the separate way.", "B's products were made the same way."))
    plant_pt("B not at the same seeds", dr("REF-C2C1's own products at the same seeds, N and rank", "REF-C2C1's own products"))
    plant_pt("the arms share their modes", dr("each arm has its own covariance, retained modes and\nbars.", "the arms share one covariance"))
    plant_pt("PTMC caveat (i) not an approximation", dr("- (i) νμ CC rows whose true muon is outside the grid stay in the background, as an approximation (OOFVC ruling 3);", "- (i) νμ CC rows whose true muon is outside the grid stay in the background (OOFVC ruling 3);"))
    plant_pt("R not OOFVC's counting", dr("**R** is OOFVC's reclassification", "**R** is a reclassification"))
    for old_s, new_s in (("rises with visible energy", "falls with visible energy"),
                         ("band from 20 to 80~GeV", "band from 20 to 100~GeV"),
                         ("independent of the muon does not", "depending on the muon does not"),
                         ("muon does not reproduce this rise", "muon reproduces this rise"),
                         ("Nor does a smooth dependence", "So does a smooth dependence"),
                         ("fitted at lower $p_\\parallel$", "fitted at higher $p_\\parallel$"),
                         ("highest muon momenta remains possible", "highest muon momenta is excluded"),
                         ("confined to the highest muon momenta", "confined to the highest energies")):
        t = text("records_noteapp_supplementary.tex", base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   high p_par mutation {old_s!r}"); ok = False; continue
        trial = dict(base)
        trial["records_noteapp_supplementary.tex"] = t.replace(old_s, new_s)
        if all(r[1] for r in highpz_claims(trial)):
            print(f"  NOT CAUGHT  high p_par: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      high p_par: {old_s} -> {new_s}")

    def plant_hp(what, fn):
        global HIGHPZ_OVERRIDE
        nonlocal ok, caught
        import copy as copy_mod  # self_test imports copy locally further down, so the module name is not bound yet
        data = copy_mod.deepcopy(highpz())
        fn(data)
        HIGHPZ_OVERRIDE = data
        try:
            good = all(r[1] for r in evaluate(base))
        except (ValueError, KeyError, IndexError):
            good = False
        finally:
            HIGHPZ_OVERRIDE = None
        if good:
            print(f"  NOT CAUGHT  high p_par planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      high p_par planted: {what}")
    plant_hp("test A reads supports", lambda d: d.__setitem__("atxt", d["atxt"].replace("primary: H_A (A1) contradicts", "primary: H_A (A1) supports")))
    plant_hp("test B reads supports", lambda d: d.__setitem__("btxt", d["btxt"].replace("swap: H_B inconclusive", "swap: H_B supports")))
    plant_hp("test C reads inconclusive", lambda d: d["testc"].__setitem__("reading", "inconclusive"))
    plant_hp("test C fitted at 20-60", lambda d: d.__setitem__("cdecl", d["cdecl"].replace("reco p∥ 20–40, negative", "reco p∥ 20–60, negative")))
    plant_hp("test C declaration leaves no region open", lambda d: d.__setitem__("cdecl", d["cdecl"].replace("where the 20–40 fit has no lever", "anywhere")))
    plant_hp("test C's open region not in muon p_par", lambda d: d.__setitem__("cdecl", d["cdecl"].replace("confined to true ≥60", "confined to true Eν ≥ 60 GeV")))
    plant_hp("test C README leaves no region open", lambda d: d.__setitem__("creadme", d["creadme"].replace("or that are confined to where 20–40 has no lever", "and nothing else")))
    plant_hp("E_vis defined without E_avail", lambda d: d.__setitem__("evis_readme", d["evis_readme"].replace("The fit variable is E_vis = reco p∥ + E_avail", "The fit variable is E_vis = reco p∥")))
    plant_hp("a 60-80 E_vis cell that falls", lambda d: d.__setitem__("evis", d["evis"].replace("1.78          2.12", "1.78          1.12")))
    plant_hp("a 60-80 sign row missing", lambda d: d.__setitem__("merged", [x for x in d["merged"] if not (x["reco_p_parallel_GeV_c"] == "60–80" and x["sign"] == "+")]))
    plant_hp("a tail cell without its MC row", lambda d: d.__setitem__("signed", [x for x in d["signed"] if not (x["band"] == "2" and x["qbin"] == "2" and x["sample"] == "MC")]))
    plant_hp("test B's S2|60 data not test 1's", lambda d: [x for x in d["testb"] if x["direction"] == "primary"][0]["epsilon"]["terms"]["S2|60"].__setitem__(0, 1180.0))
    plant_hp("test B's epsilon S2|60 prediction 10% higher", lambda d: [x for x in d["testb"] if x["direction"] == "primary"][0]["epsilon"]["terms"]["S2|60"].__setitem__(1, 922.3))
    for idx, (label, src, pat, fn, mode) in enumerate(CHECKS):
        s = text(src, base)
        m = re.search(pat, s)
        if m is None:  # nothing to perturb: the plain check already fails on this; say so instead of crashing
            print(f"  NOT FOUND   {label}: the printed value is not in {src}")
            ok = False
            continue
        for gi in range(1, (m.lastindex or 0) + 1):
            p = m.group(gi)
            step = 2 * half_ulp(p)
            # "round" fails one way at least; "below" must fail both ways (untrue, and looser than one unit)
            for sign in ((-1, +1) if mode == "below" else (+1,)):
                bad = p
                for k in (1, 2, 5, 10, 50):  # the smallest perturbation that leaves the tolerance
                    cand = float(p) + sign * k * step
                    bad = f"{cand:.{len(p.split('.')[1]) if '.' in p else 0}f}"
                    trial = dict(base)
                    trial[src] = s[:m.start(gi)] + bad + s[m.end(gi):]
                    if not dict((r[0], r[1]) for r in evaluate(trial))[label]:
                        break
                else:
                    print(f"  NOT CAUGHT  {label}: {p} -> {bad}")
                    ok = False
                    continue
                caught += 1
                print(f"  caught      {label}: {p} -> {bad}")
    # The pT-edge rows (not in CHECKS): each printed edge or step, changed, must be rejected.
    edge_labels = ("pT edges, ours vs published (edges/root_axis.out, Binning.h)",
                   "pT edge step in records_noteapp_supplementary.tex equals sec3's, exactly")
    for src, old_s, new_s, lab in (
            ("records_r13_sec5.tex", "(0.07, 0.33, and", "(0.08, 0.33, and", edge_labels[0]),
            ("records_r13_sec5.tex", "and \\SI{0.47}{GeV/c})", "and \\SI{0.48}{GeV/c})", edge_labels[0]),
            ("records_r13_sec5.tex", "from its edges 0.075, 0.325, and 0.475.", "from its edges 0.075, 0.325, and 0.48.", edge_labels[0]),
            ("records_r13_sec5.tex", "differ by \\SI{0.005}{GeV/c}", "differ by \\SI{0.006}{GeV/c}", edge_labels[0]),
            ("records_noteapp_supplementary.tex", "edges \\SI{0.005}{GeV/c} from", "edges \\SI{0.006}{GeV/c} from", edge_labels[1]),
            # each printed copy of the step, changed or reworded out of the pattern, fails the all-copies row
            ("records_r13_sec5.tex", "differ by \\SI{0.005}{GeV/c} from", "differ by \\SI{0.006}{GeV/c} from", EDGE_STEP_ALL),
            # 2026-12-23: Sec. 5.1 prints no copy; the row still compares the rest with the records' edge sentence
            ("records_noteapp_supplementary.tex", "edges \\SI{0.005}{GeV/c} from those of Ref.~\\cite{MINERvA:2021owq}",
             "edges \\SI{0.006}{GeV/c} from those of Ref.~\\cite{MINERvA:2021owq}", EDGE_STEP_ALL),
            ("records_r21_202701.tex", "edges \\SI{0.005}{GeV/c} from those of Ref.~\\cite{MINERvA:2021owq}. It reports",
             "edges \\SI{0.006}{GeV/c} from those of Ref.~\\cite{MINERvA:2021owq}. It reports", EDGE_STEP_ALL),
            ("records_r21_202701.tex", "three $p_T$ edges \\SI{0.005}", "three $p_T$ bin edges \\SI{0.005}", EDGE_STEP_ALL)):
        t = text(src, base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   edge mutation {old_s!r} in {src}"); ok = False; continue
        trial = dict(base)
        trial[src] = t.replace(old_s, new_s)
        if dict((r[0], r[1]) for r in evaluate(trial)).get(lab, True):
            print(f"  NOT CAUGHT  {lab}: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      {lab}: {old_s} -> {new_s}")
    # The eigenmode-split rows (not in CHECKS): each word, letter or exponent changed must be rejected.
    for src, old_s, new_s in (
            ("records_noteapp_supplementary.tex", "Five of the six eigenvectors of $V_{\\mathrm{pub}}$", "Four of the six eigenvectors of $V_{\\mathrm{pub}}$"),
            ("records_noteapp_supplementary.tex", "in panels (a) and (c)--(f), concentrate", "in panels (a) and (c)--(e), concentrate"),
            ("records_noteapp_supplementary.tex", "in panels (a) and (c)--(f), concentrate", "in panels (a), (b) and (d)--(f), concentrate"),
            ("records_noteapp_supplementary.tex", "contributors, five are concentrated", "contributors, four are concentrated"),
            ("records_noteapp_supplementary.tex", "\\lambda_{\\max}\\lesssim10^{-8}$, while", "\\lambda_{\\max}\\lesssim10^{-9}$, while"),
            ("records_noteapp_supplementary.tex", "\\lambda_{\\max}\\lesssim10^{-8}$, while", "\\lambda_{\\max}\\lesssim10^{-7}$, while"),
            ("records_noteapp_supplementary.tex", "while the sixth lies", "while the fifth lies"),
            ("records_noteapp_supplementary.tex", "eigenvalue of $6\\times10^{-5}$", "eigenvalue of $5\\times10^{-5}$"),
            ("records_r03_twod.tex", "contributors, one lies in", "contributors, two lie in"),
            ("records_r03_twod.tex", "modes, the five in the", "modes, the three in the"),
            ("records_r03_twod.tex", "\\lesssim10^{-8}$). The", "\\lesssim10^{-9}$). The"),
            ("records_r03_twod.tex", "The sixth is a moderate", "The fourth is a moderate"),
            ("records_r03_twod.tex", "\\approx6\\times10^{-5}$", "\\approx6\\times10^{-6}$")):
        t = text(src, base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   mode mutation {old_s!r} in {src}"); ok = False; continue
        trial = dict(base)
        trial[src] = t.replace(old_s, new_s)
        bad_rows = [r[0] for r in mode_split_claims(trial) if not r[1]]
        if not bad_rows:
            print(f"  NOT CAUGHT  mode split: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      mode split ({bad_rows[0][:24]}...): {old_s} -> {new_s}")
    # The IBUB sentence (not in CHECKS): each word changed, and each planted readout, must be rejected.
    global IBUB_OVERRIDE
    for old_s, new_s in (("At both held-out GENIE v3", "At one held-out GENIE v3"),
                         ("at five and ten iterations", "at five and twenty iterations"),
                         ("iterations differs significantly from", "iterations differs slightly from"),
                         ("somewhat smaller on average", "somewhat larger on average")):
        t = text("records_noteapp_supplementary.tex", base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   IBUB mutation {old_s!r}"); ok = False; continue
        trial = dict(base)
        trial["records_noteapp_supplementary.tex"] = t.replace(old_s, new_s)
        if ibub_claims(trial)[0][1]:
            print(f"  NOT CAUGHT  IBUB: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      IBUB: {old_s} -> {new_s}")
    import copy

    def plant(what, fn):
        global IBUB_OVERRIDE
        nonlocal ok, caught
        data = copy.deepcopy({t: ibub_verified(t) for t in IBUB_TUNES})
        fn(data)
        IBUB_OVERRIDE = data
        try:
            rows = dict((r[0], r[1]) for r in evaluate(base))
        except ValueError:
            rows = {"refused": False}
        finally:
            IBUB_OVERRIDE = None
        if all(rows.values()):
            print(f"  NOT CAUGHT  IBUB planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      IBUB planted: {what}")
    plant("G18 K5 reading NOT RESOLVED APART", lambda d: d["G18"]["readings"]["K5"].__setitem__("reading", "NOT RESOLVED APART"))
    plant("AR23 K10 IBU median above OmniFold's",
          lambda d: d["AR23"]["readings"]["K10"]["summary"]["IBU"].__setitem__("median_abs_rel_pct", 0.9))
    plant("AR23 K5 IBU median 0.62 (range top moves)",
          lambda d: d["AR23"]["readings"]["K5"]["summary"]["IBU"].__setitem__("median_abs_rel_pct", 0.62))
    plant("G18 K10 smaller-cell count 118", lambda d: d["G18"]["readings"]["K10"]["summary"].__setitem__("cells_ibu_smaller_abs_bias", 118))
    plant("AR23 units 299", lambda d: d["AR23"]["C-COMPLETE"].__setitem__("units", 299))
    plant("AR23 one unit missing", lambda d: d["AR23"]["C-COMPLETE"].__setitem__("missing", ["u0007"]))
    plant("a tune's readout absent", lambda d: d.pop("AR23"))
    plant("G18 run verdict FAIL", lambda d: d["G18"].__setitem__("verdict", "FAIL"))
    import tempfile
    global STATE
    saved = STATE
    with tempfile.TemporaryDirectory() as tmp:
        dst = Path(tmp) / IBUB_DIR
        (dst / "G18").mkdir(parents=True)
        (dst / "RECORDS.SHA256SUMS.txt").write_bytes((saved / IBUB_DIR / "RECORDS.SHA256SUMS.txt").read_bytes())
        (dst / "G18" / "ibub_G18.json").write_bytes((saved / IBUB_DIR / "G18" / "ibub_G18.json").read_bytes() + b" ")
        STATE = Path(tmp)
        try:
            ibub_verified("G18")
            print("  NOT CAUGHT  IBUB: a readout byte-changed from its recorded sha256 was read"); ok = False
        except ValueError:
            caught += 1; print("  caught      IBUB: a readout byte-changed from its recorded sha256 is refused")
        finally:
            STATE = saved
    # The EVW5D claims (not in CHECKS): each sentence reworded, and each planted receipt, must be rejected.
    for old_s, new_s in (("cross section bit for bit.", "cross section to rounding."),
                         ("to single-precision rounding.", "to double-precision rounding."),
                         ("Each pair comes from one event whose", "Each pair comes from two events whose"),
                         ("so the weights need no further correction in any binning.", "so the weights need no further correction in the published binning."),
                         ("The flux enters as a single integrated value,", "The flux enters as a binned value,"),
                         ("undefined true $q_3$ or $W$ and enter", "undefined true $q_3$, $W$, or $E_{\\mathrm{avail}}$ and enter"),
                         ("have an undefined true $q_3$ or $W$", "lie outside the fine grid's $q_3$ or $W$ range"),
                         ("formed in any binning inside the truth phase space of Sec.~\\ref{sec:selection}",
                          "formed in any binning inside the fiducial region of Sec.~\\ref{sec:selection}")):
        t = text("records_r21_202701.tex", base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   EVW5D mutation {old_s!r}"); ok = False; continue
        trial = dict(base)
        trial["records_r21_202701.tex"] = t.replace(old_s, new_s)
        if all(r[1] for r in evw5d_claims(trial)):
            print(f"  NOT CAUGHT  EVW5D: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      EVW5D: {old_s} -> {new_s}")

    def plant5(what, fn):
        global EVW5D_OVERRIDE
        nonlocal ok, caught
        data = copy.deepcopy(evw5d())
        fn(data)
        EVW5D_OVERRIDE = data
        try:
            rows = dict((r[0], r[1]) for r in evaluate(base))
        except ValueError:
            rows = {"refused": False}
        finally:
            EVW5D_OVERRIDE = None
        if all(rows.values()):
            print(f"  NOT CAUGHT  EVW5D planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      EVW5D planted: {what}")
    plant5("step0b tuple multisets differ", lambda d: d["step0b"].__setitem__("c_tuple_multiset_equal", False))
    plant5("a signal cell without denominator",
           lambda d: d["run"]["controls"]["C-COMPLETE"].__setitem__("n_signal_without_denominator", 1))
    plant5("one pT bin's flux 0.1% high",
           lambda d: d["constants"]["flux_per_m2_per_POT_by_pt_bin"].__setitem__(3, 1.001 * d["constants"]["flux_per_m2_per_POT_by_pt_bin"][3]))
    # Joseph's two sentences of 2026-11-26: the outside-grid count, the code argument for its axes, and the phase space
    plant5("n_outside_grid 2802", lambda d: d["run"]["controls"]["C-FLOW"].__setitem__("n_outside_grid", 2802))
    plant5("C-FLOW rows not the truth-selected set",
           lambda d: d["run"]["controls"]["C-FLOW"].__setitem__("n_rows_equal_pass_truth", False))
    plant5("the grid's top pT edge 4.4", lambda d: d["constants"]["edges"]["pt"].__setitem__(-1, 4.4))
    plant5("a strict pT limit in the truth selection",
           lambda d: d["code"].__setitem__("u2d", d["code"]["u2d"].replace("pt_lo <= pt <= pt_hi", "pt_lo <= pt < pt_hi")))
    plant5("the dump given --pt-edges",
           lambda d: d["code"].__setitem__("sbatch", d["code"]["sbatch"].replace("--axes eavail", "--pt-edges 0,4.4 --axes eavail")))
    plant5("fine_index's last edge exclusive",
           lambda d: d["code"].__setitem__("decl", d["code"]["decl"].replace("last edge inclusive", "last edge exclusive")))
    plant5("the dump run with --full-phase-space",
           lambda d: d["code"].__setitem__("sbatch", d["code"]["sbatch"].replace("--axes eavail", "--full-phase-space --axes eavail")))
    # The 2,801 sentence's correction (2026-12-10): the sentinel trace's counts and the records it leans on
    plant5("a q3 sentinel row more", lambda d: d["sentinel"].__setitem__("q3", d["sentinel"]["q3"] + 1))
    plant5("a row with both sentinels", lambda d: d["sentinel"].__setitem__("both", 1))
    plant5("an E_avail sentinel row", lambda d: d["sentinel"].__setitem__("eavail", 3))
    plant5("fine_index < 0 not the sentinel rows", lambda d: d["sentinel"].__setitem__("fine_equal", False))
    plant5("another non-finite truth value", lambda d: d["sentinel"].__setitem__("other", (0, 0, 5)))
    plant5("the trace read other rows", lambda d: d["sentinel"].__setitem__("rows", d["sentinel"]["rows"] - 1))
    plant5("the trace read unbound weights", lambda d: d["sentinel"].__setitem__("weights_sha256", "00" + d["sentinel"]["weights_sha256"][2:]))
    plant5("the producer's sentinel not non-finite",
           lambda d: d["sentinel"].__setitem__("report", d["sentinel"]["report"].replace("stores non-finite truth as", "stores out-of-range truth as")))
    plant5("the producer's report counts other rows",
           lambda d: d["sentinel"].__setitem__("report", d["sentinel"]["report"].replace("(1,327 NaN q3, 1,474 NaN W)", "(1,474 NaN q3, 1,327 NaN W)")))
    plant5("another input npz", lambda d: d["constants"].__setitem__("input_npz_sha256", "00" + d["constants"]["input_npz_sha256"][2:]))
    plant5("no theta_mu gate in the selection",
           lambda d: d["code"].__setitem__("u2d", d["code"]["u2d"].replace("return math.atan2(pt, pz) < MAX_MUON_THETA_RAD", "return True")))
    trial = dict(base)        # Eq. (muon-fiducial) loses the muon-angle cut: the phase-space claim must fail
    trial["sec2_datasets.tex"] = base["sec2_datasets.tex"].replace(r"\theta_\mu<20^\circ,\quad", "")
    if all(r[1] for r in evw5d_claims(trial)):
        print("  NOT CAUGHT  EVW5D: Eq. (muon-fiducial) without the theta_mu cut"); ok = False
    else:
        caught += 1; print("  caught      EVW5D: Eq. (muon-fiducial) without the theta_mu cut")
    # The EVW2D claims: each sentence reworded, and each planted receipt, must be rejected.
    for old_s, new_s in (("reproduce the deposited 2D refined central values", "reproduce the deposited 2D central values"),
                         ("in the same order, as those of the sixteen-region", "in another order, as those of the sixteen-cell"),
                         ("agree exactly in single precision.", "agree exactly."),
                         ("They are the same rows,", "They are the same physical events,"),
                         ("keyed by its entry number in the input file", "keyed by its run and event number"),
                         ("It also carries its prior weight.", "It also carries its uncertainty."),
                         ("with unchanged code and inputs.", "with updated code and inputs."),
                         ("so they need no further correction in any binning, and", "so they need no further correction on our grid, and"),
                         ("and the flux is a single integrated value.", "and the flux is binned in $p_T$."),
                         ("any binning in $p_T$ and $p_\\parallel$ inside", "any binning in $p_T$, $p_\\parallel$ and $E_{\\mathrm{avail}}$ inside"),
                         ("Only these two grids were compared", "Many grids were compared"),
                         ("The weights give central values only,", "The weights give central values and uncertainties,")):
        t = text("records_r21_202701.tex", base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   EVW2D mutation {old_s!r}"); ok = False; continue
        trial = dict(base)
        trial["records_r21_202701.tex"] = t.replace(old_s, new_s)
        if all(r[1] for r in evaluate(trial)):
            print(f"  NOT CAUGHT  EVW2D: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      EVW2D: {old_s} -> {new_s}")

    def plant2(what, fn):
        global EVW2D_OVERRIDE
        nonlocal ok, caught
        data = copy.deepcopy(evw2d())
        fn(data)
        EVW2D_OVERRIDE = data
        try:
            rows = dict((r[0], r[1]) for r in evaluate(base))
        except (ValueError, KeyError, TypeError):
            rows = {"refused": False}
        finally:
            EVW2D_OVERRIDE = None
        if all(rows.values()):
            print(f"  NOT CAUGHT  EVW2D planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      EVW2D planted: {what}")
    ctl = lambda d, k: d["run"]["controls"][k]
    plant2("controls verdict FAIL", lambda d: d["run"].__setitem__("controls_verdict", "FAIL"))
    plant2("upload manifest: result_2d.npz stale", lambda d: d.__setitem__("upload", d["upload"].replace("| 2,696,230 | current |", "| 2,696,230 | **STALE** |")))
    plant2("upload manifest: another result_2d.npz", lambda d: d.__setitem__("upload", d["upload"].replace("`a0c5ef39a507f352", "`00c5ef39a507f352")))
    plant2("upload manifest: x not equal to er", lambda d: d.__setitem__("upload", d["upload"].replace("**bit for bit**: yes", "**bit for bit**: no")))
    plant2("upload manifest: er from another xsec.root", lambda d: d.__setitem__("upload", d["upload"].replace("from `xsec.root` `a5c13fc3", "from `xsec.root` `05c13fc3")))
    plant2("upload manifest: config pins other references", lambda d: d.__setitem__("upload", d["upload"].replace("pins `references.npz` at `1b214582", "pins `references.npz` at `0b214582")))
    plant2("same-events verdict DIFFERENT", lambda d: d.__setitem__("same", d["same"].replace("VERDICT SAME-ROWS-SAME-ORDER", "VERDICT DIFFERENT")))
    plant2("same-events one row off in float32", lambda d: d.__setitem__("same", d["same"].replace('"rows_over_1_ulp": 0}}', '"rows_over_1_ulp": 1}}')))
    plant2("same-events entries differ", lambda d: d.__setitem__("same", d["same"].replace('"entries_equal": true', '"entries_equal": false')))
    plant2("same-events exact in float64 too", lambda d: d.__setitem__("same", d["same"].replace('"max_abs_delta_float64": 2.381347563584768e-07', '"max_abs_delta_float64": 0.0').replace('"max_abs_delta_float64": 1.9073474462061313e-06', '"max_abs_delta_float64": 0.0')))
    plant2("same-events on another 5D weights file", lambda d: d.__setitem__("evw5d_hpss", d["evw5d_hpss"].replace("0fceefcd", "00ceefcd")))
    plant2("same-events T4 pT line short", lambda d: d.__setitem__("same", d["same"].replace("T4 truth_pt: exact 32849103/32849103", "T4 truth_pt: exact 32849102/32849103")))
    plant2("refinement clipped events", lambda d: d.__setitem__("log", d["log"].replace("clipped(2g-1<0) 0 events", "clipped(2g-1<0) 7 events")))
    plant2("refinement score below 0.5", lambda d: d.__setitem__("log", d["log"].replace("g in [0.533,", "g in [0.473,")))
    plant2("refinement score 0.54", lambda d: d.__setitem__("log", d["log"].replace("g in [0.533,", "g in [0.543,")))

    def plant3(what, fn):
        global REGRADE_VF_OVERRIDE
        nonlocal ok, caught
        data = copy.deepcopy(regrade_vf())
        fn(data)
        REGRADE_VF_OVERRIDE = data
        try:
            rows = dict((r[0], r[1]) for r in evaluate(base))
        except (ValueError, KeyError, TypeError):
            rows = {"refused": False}
        finally:
            REGRADE_VF_OVERRIDE = None
        if all(rows.values()):
            print(f"  NOT CAUGHT  REGRADE-VF planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      REGRADE-VF planted: {what}")
    ev = lambda d, k, r: d["rec"]["evaluations"][k][r]
    plant3("record not the committed one", lambda d: d.__setitem__("sha256", "0" * 64))
    plant3("another declaration revision", lambda d: d["rec"].__setitem__("declaration", "REGRADE-VF-DECLARATION.md rev 2"))
    plant3("G18 bias not resolved", lambda d: ev(d, "g18/minus2", "rule_i")["readings"].__setitem__("bias_resolved", "not resolved"))
    plant3("AR23 bias within 3 SE", lambda d: ev(d, "ar23/minus2", "rule_i").__setitem__("B", 2.9 * ev(d, "ar23/minus2", "rule_i")["se_boot"]["B"]))
    plant3("AR23 not separated", lambda d: ev(d, "ar23/minus2", "rule_i")["readings"].__setitem__("bias_vs_fluctuation", "not separated"))
    plant3("G18 bias larger", lambda d: ev(d, "g18/minus2", "rule_i")["readings"].__setitem__("bias_vs_fluctuation", "bias larger"))
    plant3("AR23 fall 0.80", lambda d: ev(d, "ar23/minus2", "rule_i").__setitem__("B", 0.20 * ev(d, "ar23/minus2", "before")["B"]))
    plant3("G18 fall 0.30", lambda d: ev(d, "g18/minus2", "rule_i").__setitem__("B", 0.70 * ev(d, "g18/minus2", "before")["B"]))
    plant3("before is not C_rep,0 (M_full 3.0)", lambda d: ev(d, "ar23/minus2", "before").__setitem__("M_full", 3.0))
    plant3("declaration drops the circularity", lambda d: d.__setitem__("decl", d["decl"].replace("The draws here are the same draws C_e^infl was fitted to.", "")))
    for rf, old_s, new_s in (("records_noteapp_statmethods.tex", "about two thirds at the first", "about three quarters at the first"),
                             ("records_noteapp_statmethods.tex", "by about half at the second", "by about a third at the second"),
                             ("records_r12_sec4.tex", "at the first tune, and less at the second", "at the second tune, and less at the first"),
                             ("sec4_closure.tex", "A clear mean offset remains", "No clear mean offset remains"),
                             ("sec4_closure.tex", "remains, so bias is part of the cause", "remains, but bias is not part of the cause"),
                             ("records_r12_sec4.tex", "this is a consistency check. An independent coverage test", "this is a coverage test. An independent coverage test")):
        t5 = base[rf]
        if t5.count(old_s) != 1:
            print(f"  NOT FOUND   REGRADE-VF mutation {old_s!r}"); ok = False; continue
        trial = dict(base)
        trial[rf] = t5.replace(old_s, new_s)
        if all(r[1] for r in evaluate(trial)):
            print(f"  NOT CAUGHT  REGRADE-VF: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      REGRADE-VF: {old_s} -> {new_s}")

    def plant4(what, fn):
        global T2A_OVERRIDE
        nonlocal ok, caught
        data = copy.deepcopy(t2a_g2r())
        fn(data)
        T2A_OVERRIDE = data
        try:
            rows = dict((r[0], r[1]) for r in evaluate(base))
        except (ValueError, KeyError, TypeError):
            rows = {"refused": False}
        finally:
            T2A_OVERRIDE = None
        if all(rows.values()):
            print(f"  NOT CAUGHT  T2A planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      T2A planted: {what}")
    plant4("AR23 mean-error term 13.6", lambda d: d["ar23"]["split"].__setitem__("ebar_Cplus_ebar_over_ndf", 13.6))
    plant4("AR23 spread term 0.05 larger", lambda d: d["ar23"]["split"].__setitem__("trace_Cplus_S_over_ndf", d["ar23"]["split"]["trace_Cplus_S_over_ndf"] + 0.05))
    plant4("G18 mean-error term 0.9", lambda d: d["g18"]["split"].__setitem__("ebar_Cplus_ebar_over_ndf", 0.9))
    plant4("tunes swapped", lambda d: d.update(ar23=d["g18"], g18=d["ar23"]))
    plant4("a G18 control failed", lambda d: next(iter(d["g18"]["controls"].values())).__setitem__("pass", False))
    for old_s, new_s in (("contribute \\fvval{t2a-bias-ndf-ar23} and \\fvval{t2a-bias-ndf-g18}", "contribute \\fvval{t2a-bias-ndf-g18} and \\fvval{t2a-bias-ndf-ar23}"),
                         ("The spread contributes \\fvval{t2a-spread-ndf-ar23} and \\fvval{t2a-spread-ndf-g18}", "The spread contributes \\fvval{t2a-spread-ndf-g18} and \\fvval{t2a-spread-ndf-ar23}"),
                         ("Bias dominates: small biases", "The spread dominates: small biases"),
                         ("small biases line up across the bins", "small biases cancel across the bins"),
                         ("so it is also larger than the covariance describes", "so it is no larger than the covariance describes")):  # App. A.5, 2026-12-24
        t5 = base["appD_reproducibility.tex"]
        if t5.count(old_s) != 1:
            print(f"  NOT FOUND   T2A mutation {old_s!r}"); ok = False; continue
        trial = dict(base); trial["appD_reproducibility.tex"] = t5.replace(old_s, new_s)
        if all(r[1] for r in evaluate(trial)):
            print(f"  NOT CAUGHT  T2A: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      T2A: {old_s} -> {new_s}")

    def plant5(what, fn):
        global C2_OVERRIDE
        nonlocal ok, caught
        data = copy.deepcopy(c2_records())
        fn(data)
        C2_OVERRIDE = data
        try:
            rows = dict((r[0], r[1]) for r in evaluate(base))
        except (ValueError, KeyError, TypeError):
            rows = {"refused": False}
        finally:
            C2_OVERRIDE = None
        if all(rows.values()):
            print(f"  NOT CAUGHT  C2 planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      C2 planted: {what}")
    hd = lambda d: d["corr"]["headline"]
    plant5("another record", lambda d: d.__setitem__("sha256", "0" * 64))
    plant5("IBU ratio 1.10", lambda d: hd(d).__setitem__("r_b_k10_ibu_over_published", 1.10))
    plant5("OF above IBU at rank 50", lambda d: d["corr"]["figure_spectra"]["C_OF"].__setitem__(49, 1.0))
    plant5("OF below published at the smallest rank", lambda d: d["corr"]["figure_spectra"]["C_OF"].__setitem__(204, 1e-95))
    plant5("OF participation 40", lambda d: hd(d).__setitem__("participation_ratio_of", 40.0))
    plant5("OF neighbor rho 0.05", lambda d: hd(d).__setitem__("neighbour_rho_pt_of", 0.05))
    plant5("a control failed", lambda d: d["corr"]["controls"]["C-PSD"].__setitem__("pass", False))
    for old_s, new_s in (("1.02 times its value", "1.20 times its value"),
                         ("at every eigenvalue rank except the smallest", "at every eigenvalue rank"),
                         ("correlates neighboring bins positively", "correlates neighboring bins negatively")):
        t3 = base["records_r11_trim.tex"]
        if t3.count(old_s) != 1:
            print(f"  NOT FOUND   C2 mutation {old_s!r}"); ok = False; continue
        trial = dict(base); trial["records_r11_trim.tex"] = t3.replace(old_s, new_s)
        if all(r[1] for r in evaluate(trial)):
            print(f"  NOT CAUGHT  C2: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      C2: {old_s} -> {new_s}")
    plant2("evw2d.done verdict FAIL", lambda d: d["done"].__setitem__("verdict", "FAIL"))
    plant2("a finding recorded", lambda d: d["run"].__setitem__("findings", ["C-COMPLETE"]))
    plant2("deposit copy not accepted", lambda d: d.__setitem__("deposit", d["deposit"].replace("ACCEPTED", "REFUSED")))
    plant2("another weights.npz in the deposit", lambda d: d["run"]["files_sha256"].__setitem__("weights.npz", "00" + d["run"]["files_sha256"]["weights.npz"][2:]))
    plant2("C-KEY rows one more", lambda d: ctl(d, "C-KEY").__setitem__("rows", ctl(d, "C-KEY")["rows"] + 1))
    plant2("key in another file", lambda d: d["constants"]["key"].__setitem__("omnifile_sha256", "00" + d["constants"]["key"]["omnifile_sha256"][2:]))
    plant2("no w_prior column", lambda d: d["constants"].__setitem__("columns", [c for c in d["constants"]["columns"] if c != "w_prior"]))
    plant2("a pinned file changed", lambda d: ctl(d, "C-PINS").__setitem__("pass", False))
    plant2("another CV input", lambda d: d["run"]["inputs_sha256"].__setitem__("CV", "00" + d["run"]["inputs_sha256"]["CV"][2:]))
    plant2("another argv", lambda d: d["run"].__setitem__("argv", d["run"]["argv"][:-2]))
    plant2("the declaration's unchanged-driver line edited", lambda d: d["code"].__setitem__("decl", d["code"]["decl"].replace("**One run of E_R's driver, unchanged:**", "**One run of E_R's driver, modified:**")))
    plant2("denominator rows differ", lambda d: ctl(d, "C-COMPLETE").__setitem__("denominator_rows", ctl(d, "C-COMPLETE")["denominator_rows"] - 1))
    plant2("flux spread two ulp", lambda d: ctl(d, "C-FLUX").__setitem__("spread", 2 * ctl(d, "C-FLUX")["ulp"]))
    plant2("phase space without the angle cut", lambda d: d["constants"]["constants"]["phase_space"].__setitem__("theta_max_deg", 90.0))
    plant2("a third validated grid", lambda d: d["constants"]["constants"]["validated_grids"].__setitem__("other", [0.0, 4.5]))
    plant2("validity says any grid", lambda d: d["constants"]["constants"].__setitem__("validity", "the central value; validated on any grid"))
    plant2("C-EXACT-ER max_rel 1.2e-11", lambda d: ctl(d, "C-EXACT-ER").__setitem__("max_rel", 1.2e-11))
    plant2("C-EXACT-PAPER on 204 cells", lambda d: ctl(d, "C-EXACT-PAPER").__setitem__("cells", 204))
    plant2("the run under another config", lambda d: d["run"].__setitem__("config_sha256", "00" + d["run"]["config_sha256"][2:]))
    plant2("config pins other references", lambda d: d["config"]["references"].__setitem__("sha256", "00" + d["config"]["references"]["sha256"][2:]))
    plant2("references er not E_R", lambda d: d["ref_meta"]["er"].__setitem__("sha256", "00" + d["ref_meta"]["er"]["sha256"][2:]))
    plant2("references paper not Tier 1's e", lambda d: d["ref_meta"]["paper"].__setitem__("sha256", "00" + d["ref_meta"]["paper"]["sha256"][2:]))
    plant2("E_R not the adopted result", lambda d: d["code"].__setitem__("decision", d["code"]["decision"].replace("adopt the refined 2D result E_R", "keep the earlier 2D result E_U")))
    plant2("regenA's E from another file", lambda d: d["code"].__setitem__("regenA", d["code"]["regenA"].replace("E: tier1/units_e/er.root (5171c7b8).", "E: tier1/units_e/er.root (00000000).")))
    trial = dict(base)
    trial["primer_body.tex"] = text("primer_body.tex", base).replace("in about half of the", "in about a third of the")
    if dict((r[0], r[1]) for r in evaluate(trial))[VERBAL[0][0]]:
        print("  NOT CAUGHT  verbal phrase removal"); ok = False
    else:
        caught += 1; print("  caught      verbal phrase changed")
    for what, lab, macro, new in (
            ("R01 twice R00", 0, "f-R01", "65.2"), ("R05 half R04", 1, "f-R05", "24.5"), ("R04 above R14", 2, "f-R04", "52.0"),
            ("R03 at low W", 3, "box-R03-W", "0--1.8"), ("R15 split in W", 4, "box-R15-W", "0--1.8"),
            ("two boxes absorbed", 5, "h2-nabsorbed", "2"), ("five boxes omitted", 6, "h2-nunreported", "5"),
            ("median bar above the shift", 7, "ens1-bar-median", "0.9")):
        trial = dict(base)
        pat = r"(\\@namedef\{fv@" + re.escape(macro) + r"\}\{)[^}]*(\})"
        trial["values_fived16.tex"], n = re.subn(pat, lambda m: m[1] + new + m[2], base["values_fived16.tex"])
        if n != 1 or dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[lab][0]]:
            print(f"  NOT CAUGHT  readability claim: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      readability claim: {what}")
    trial = dict(base)
    trial["values_landed.tex"], n = re.subn(r"(\\@namedef\{lr@stab-max\}\{)[^}]*(\})", lambda m: m[1] + "2.4" + m[2],
                                            base["values_landed.tex"])
    if n != 1 or dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[7][0]]:
        print("  NOT CAUGHT  readability claim: stab-max not the A3 maximum"); ok = False
    else:
        caught += 1; print("  caught      readability claim: stab-max not the A3 maximum")
    for what, lab, macro, new in (("G18 flags more bins than AR23", 8, "cov2d-g18-nflagged", "three"),
                                  ("a 2D joint containment", 8, "cov2d-ar23-joint", "1"),
                                  ("QA the largest quadrant difference", 9, None, None)):
        if READABILITY_CLAIMS[lab][0] in BEN_DRAFT_WAIVED:
            waived += 1; print(f"  waived      readability claim: {what} (BEN-DRAFT)"); continue
        trial = dict(base)
        if macro:
            pat = r"(\\@namedef\{lr@" + re.escape(macro) + r"\}\{)[^}]*(\})"
            trial["values_landed.tex"], n = re.subn(pat, lambda m: m[1] + new + m[2], base["values_landed.tex"])
        else:
            pat = r"(\\@namedef\{fv@cr-QA-dpct\}\{)[^}]*(\})"
            trial["values_fived16.tex"], n = re.subn(pat, lambda m: m[1] + "+2.000" + m[2], base["values_fived16.tex"])
        if n != 1 or dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[lab][0]]:
            print(f"  NOT CAUGHT  readability claim: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      readability claim: {what}")
    global IBUMSE_OVERRIDE
    rec = ibumse_record()
    for what, edit in (("an SD ratio above 1.055", lambda d: d["G18"]["headline"]["IBU10/OF"].__setitem__("med_sd_ratio", 1.07)),
                       ("an MSE ratio above 1.105", lambda d: d["AR23"]["headline"]["IBU10/OF"].__setitem__("med_mse_ratio", 1.12)),
                       ("an MSE ratio below 1", lambda d: d["AR23"]["headline"]["IBU5/OF"].__setitem__("med_mse_ratio", 0.99)),
                       ("IBU's |bias| above OmniFold's", lambda d: d["AR23"]["headline"]["IBU5"].__setitem__("med_abs_bias_pct", 0.9))):
        d = json.loads(json.dumps(rec))
        edit(d)
        IBUMSE_OVERRIDE = d
        try:
            got = dict((r[0], r[1]) for r in evaluate(dict(base)))[READABILITY_CLAIMS[10][0]]
        finally:
            IBUMSE_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  IBU/OF record: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      IBU/OF record: {what}")
    trial = dict(base)
    trial["values_landed.tex"], n = re.subn(r"(\\@namedef\{lr@ibumse-sd-pct\}\{)[^}]*(\})", lambda m: m[1] + "6" + m[2],
                                            base["values_landed.tex"])
    if n != 1 or dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[10][0]]:
        print("  NOT CAUGHT  IBU/OF printed percentage changed"); ok = False
    else:
        caught += 1; print("  caught      IBU/OF printed percentage changed")
    for what, macro, new in (("R07 not the smallest", "f-R15", "3.00"), ("a quadrant of five cells", "box-R08-pt", "0--0.7")):
        trial = dict(base)
        pat = r"(\\@namedef\{fv@" + re.escape(macro) + r"\}\{)[^}]*(\})"
        trial["values_fived16.tex"], n = re.subn(pat, lambda m: m[1] + new + m[2], base["values_fived16.tex"])
        if n != 1 or dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[2][0]]:
            print(f"  NOT CAUGHT  readability claim: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      readability claim: {what}")
    global RP_OVERRIDE, GENRESID_OVERRIDE
    rp = rp_record()

    def _rp_set(group, key, val):
        return lambda d: d["rec"]["item2"]["groups"][group].__setitem__(key, val)
    for what, edit in (("the middle ratio 1.45", _rp_set("B", "R", 1.45)),
                       ("the late group below 3 sigma", _rp_set("C", "sigma", 0.2)),
                       ("the early group NOT RESOLVED", _rp_set("A", "class", "NOT RESOLVED")),
                       ("a control not passed", lambda d: d["rec"]["item2"]["controls_passed"].remove("C2-MERGED")),
                       ("the middle group regrouped", lambda d: d["periods"].__setitem__("PB", "1G 1L"))):
        d = json.loads(json.dumps(rp))
        edit(d)
        RP_OVERRIDE = d
        try:
            got = dict((r[0], r[1]) for r in evaluate(dict(base)))[READABILITY_CLAIMS[11][0]]
        finally:
            RP_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  run-period record: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      run-period record: {what}")
    for what, fname, old_s, new_s in (("a printed ratio changed", "records_noteapp_supplementary.tex", "1.60, 1.40, and 1.53", "1.60, 1.41, and 1.53"),
                                      ("Sec. 3.2's middle group changed", "records_r11_trim.tex", "middle (1G--1M), and late", "middle (1G--1L), and late")):
        trial = dict(base)
        if base[fname].count(old_s) != 1:
            print(f"  NOT FOUND   run-period mutation {old_s!r}"); ok = False; continue
        trial[fname] = base[fname].replace(old_s, new_s)
        if dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[11][0]]:
            print(f"  NOT CAUGHT  run-period text: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      run-period text: {what}")
    gr = genresid_record()

    def _gr_res(name, cells, val):
        def edit(d):
            for x in d["series"]:
                if x["name"] == name:
                    for c in cells:
                        x["residual_pct"][c] = val
        return edit
    for what, edit in (("a positive high-pT margin", _gr_res("genie_mec", ["R13"], 1.0)),
                       ("only two close cells", lambda d: (_gr_res("genie_cv", ["R11", "R13"], -20.0)(d),
                                                           _gr_res("genie_mec", ["R11", "R13"], -20.0)(d))),
                       ("another covariance's bars", lambda d: d.__setitem__("covariance", "C_total_plus_C_resp"))):
        d = json.loads(json.dumps(gr))
        edit(d)
        GENRESID_OVERRIDE = d
        try:
            got = dict((r[0], r[1]) for r in evaluate(dict(base)))[READABILITY_CLAIMS[12][0]]
        finally:
            GENRESID_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  generator margins: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      generator margins: {what}")
    trial = dict(base)
    trial["records_r13_sec5.tex"] = base["records_r13_sec5.tex"].replace("is much smaller than the reported", "is larger than the reported")  # Sec. 5 rewrite: the row reads the records copy
    if dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[12][0]]:
        print("  NOT CAUGHT  generator margins phrase changed"); ok = False
    else:
        caught += 1; print("  caught      generator margins phrase changed")
    trial = dict(base)
    trial["main_note.tex"] = base["main_note.tex"].replace("in several by less than the reported", "in several by more than the reported")
    # Q12 (2026-12-12): the abstract margins row is READABILITY_CLAIMS[16] (a BEN-DRAFT row, BEN_DRAFT_ROWS); Q12's two
    # caption/appendix rows follow it, so it is no longer the last ([-1]).
    if READABILITY_CLAIMS[16][0] in BEN_DRAFT_WAIVED:
        waived += 1; print("  waived      abstract generator margins phrase changed (BEN-DRAFT)")
    elif trial["main_note.tex"] == base["main_note.tex"] or dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[16][0]]:
        print("  NOT CAUGHT  abstract generator margins phrase changed"); ok = False
    else:
        caught += 1; print("  caught      abstract generator margins phrase changed")
    global RPD_OVERRIDE
    rpd = rpd_record()

    def _rpd_t(x, v):
        return lambda d: d["rec"]["R1"]["t"].__setitem__(x, v)
    for what, edit in (("1G above 1L", _rpd_t("1G", 0.08)), ("a late playlist above 1L", _rpd_t("1O", 0.075)),
                       ("an early playlist beyond 2 sigma", _rpd_t("1D", 0.012)),
                       ("an early playlist within 2 R1 sigma, beyond 2 sigma_fixed (KI-113)", _rpd_t("1C", 0.019)),
                       ("R1 not computed", lambda d: d["rec"]["stage0"].__setitem__("branch", "DOES NOT SEE")),
                       ("the reference keeps X in", lambda d: d.__setitem__("decl", d["decl"].replace("leaving X out", "keeping X in")))):
        d = json.loads(json.dumps(rpd))
        edit(d)
        RPD_OVERRIDE = d
        try:
            got = dict((r[0], r[1]) for r in evaluate(dict(base)))[READABILITY_CLAIMS[13][0]]
        finally:
            RPD_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  run-period playlists: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      run-period playlists: {what}")
    trial = dict(base)
    trial["records_r11_trim.tex"] = base["records_r11_trim.tex"].replace("largest in 1L and 1M", "largest in 1G and 1M")
    if dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[13][0]]:
        print("  NOT CAUGHT  run-period playlists text"); ok = False
    else:
        caught += 1; print("  caught      run-period playlists text")
    global G4_OVERRIDE
    g4 = g4_levels()
    for what, edit in (("a late window level at 7%", lambda d: d.__setitem__("PC", (d["PC"][0], 1.071, d["PC"][2]))),
                       ("a late window level at 4%", lambda d: d.__setitem__("PC", (1.041, d["PC"][1], d["PC"][2]))),
                       ("a step not the script's", lambda d: d.__setitem__("PB", (d["PB"][0], d["PB"][1], False)))):
        d = dict(g4)
        edit(d)
        G4_OVERRIDE = d
        try:
            got = dict((r[0], r[1]) for r in evaluate(dict(base)))[READABILITY_CLAIMS[14][0]]
        finally:
            G4_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  run-period windows: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      run-period windows: {what}")
    for what, old_s, new_s in (("the window phrase", "formed from yields integrated over 8--15", "integrated over 8--15"),
                               ("5--6% changed", "also 5--6\\% above unity", "also 6--7\\% above unity")):
        trial = dict(base)
        trial["records_r11_trim.tex"] = base["records_r11_trim.tex"].replace(old_s, new_s)
        if trial["records_r11_trim.tex"] == base["records_r11_trim.tex"] or dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[14][0]]:
            print(f"  NOT CAUGHT  run-period windows text: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      run-period windows text: {what}")
    trial = dict(base)
    trial["values_fived16.tex"], n = re.subn(r"(\\@namedef\{fv@rp-pc-reco\}\{)[^}]*(\})", lambda m: m[1] + "1.30" + m[2],
                                             base["values_fived16.tex"])
    if n != 1 or dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[14][0]]:
        print("  NOT CAUGHT  run-period windows: rp-pc-reco not the step"); ok = False
    else:
        caught += 1; print("  caught      run-period windows: rp-pc-reco not the step")
    global FIG5_OVERRIDE, FIG5_PDF_SHA
    f5 = fig5_record()

    def _f5(key, x, v):
        return lambda d: d[key].__setitem__(x, v)
    for what, edit in (("a late playlist above 1G before unfolding", _f5("reco_step_pct", "1P", 4.0)),
                       ("an early playlist above 1G before unfolding", _f5("reco_step_pct", "1B", 4.0)),
                       ("a run period missing", lambda d: d["reco_step_pct"].pop("1O")),
                       ("after-unfolding points back in the record", lambda d: d.__setitem__("unfolded_t_pct", {})),
                       ("the dashed levels not G4's", lambda d: d["middle_reco_levels"].__setitem__("H", 1.03))):
        d = json.loads(json.dumps(f5))
        edit(d)
        FIG5_OVERRIDE = d
        try:
            got = dict((r[0], r[1]) for r in evaluate(dict(base)))[READABILITY_CLAIMS[15][0]]
        finally:
            FIG5_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  Fig. 5 record: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      Fig. 5 record: {what}")
    keep, FIG5_PDF_SHA = FIG5_PDF_SHA, "0" * 64
    try:
        got = dict((r[0], r[1]) for r in evaluate(dict(base)))[READABILITY_CLAIMS[15][0]]
    finally:
        FIG5_PDF_SHA = keep
    if got:
        print("  NOT CAUGHT  Fig. 5: an installed figure that is not the record's"); ok = False
    else:
        caught += 1; print("  caught      Fig. 5: an installed figure that is not the record's")
    trial = dict(base)
    trial["appD_reproducibility.tex"] = base["appD_reproducibility.tex"].replace("largest in the middle run periods", "largest in the late run periods")
    if dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[15][0]]:
        print("  NOT CAUGHT  Fig. 5 caption phrase"); ok = False
    else:
        caught += 1; print("  caught      Fig. 5 caption phrase")
    trial = dict(base)
    trial["main_note.tex"] = base["main_note.tex"].replace(
        "pseudo-experiments for the muon-only result and in only \\fvval{ll5d-njoint-min}",
        "pseudo-experiments for the sixteen cells and in only \\fvval{ll5d-njoint-min}")
    if READABILITY_CLAIMS[8][0] in BEN_DRAFT_WAIVED:
        waived += 1; print("  waived      abstract: the two joint counts' results swapped (BEN-DRAFT)")
    elif trial["main_note.tex"] == base["main_note.tex"] or dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[8][0]]:
        print("  NOT CAUGHT  abstract: the two joint counts' results swapped"); ok = False
    else:
        caught += 1; print("  caught      abstract: the two joint counts' results swapped")
    # The BEN-DRAFT waiver itself: each waived row's old sentence, put back, must fail its row (the waiver is stale)
    for i in BEN_DRAFT_ROWS:
        lab, f, sent, _ = READABILITY_CLAIMS[i]
        trial = dict(base)
        trial[f] = base[f] + "\n" + sent + "\n"
        if dict((r[0], r[1]) for r in evaluate(trial))[lab]:
            print(f"  NOT CAUGHT  BEN-DRAFT waiver: the old sentence of row {i} reappeared"); ok = False
        else:
            caught += 1; print(f"  caught      BEN-DRAFT waiver: the old sentence of row {i} reappeared")
    trial = dict(base)
    trial["records_r13_sec5.tex"] = base["records_r13_sec5.tex"].replace("about five times", "about three times")  # Sec. 5 rewrite: the row reads the records copy
    if dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[1][0]]:
        print("  NOT CAUGHT  readability phrase changed"); ok = False
    else:
        caught += 1; print("  caught      readability phrase changed")
    # 2026-12-19 rows E2 and E3 (F left on 2026-12-23, with its sentence): each printed number reworded. The two W
    # records (139.57 and 135 MeV) altered, or their bytes changed (sha pin).
    i_w, i_c, i_p, i_6 = (next(i for i, r in enumerate(READABILITY_CLAIMS) if r[0].startswith(p))
                               for p in ("Records r18, Sec. 4.3 (E2):", "Records (E3):", "Records r18, Sec. 4.2 (W peak):", "Records r18, Sec. 6 (W peak):"))
    for what, i, f, old, new in (
            ("Records r18, Sec. 4.3 (E2): residual 0.180", i_w, "records_r18_sec3to6_20261228.tex", "the residual is 0.179 of", "the residual is 0.180 of"),
            ("Records r18, Sec. 4.3 (E2): seeds to 0.181", i_w, "records_r18_sec3to6_20261228.tex", "give 0.179 to 0.180, and", "give 0.179 to 0.181, and"),
            ("Records r18, Sec. 4.3 (E2): 0.179 at 135 MeV", i_w, "records_r18_sec3to6_20261228.tex", "\\SI{135}{MeV} gave 0.180.", "\\SI{135}{MeV} gave 0.179."),
            ("Records r18, Sec. 4.3 (E2): limit 0.25", i_w, "records_r18_sec3to6_20261228.tex", "feature, within the limit of 0.20.", "feature, within the limit of 0.25."),
            ("Records (E3): 3.5 standard errors", i_c, "records_noteapp_supplementary.tex", "beyond 3.6 standard errors)",
             "beyond 3.5 standard errors)"),
            ("Records r18, Sec. 4.2 (W peak): 20% low", i_p, "records_r18_sec3to6_20261228.tex", "stays $4.1\\%$ below the truth", "stays $20\\%$ below the truth"),
            ("Records r18, Sec. 4.2 (W peak): the bins beside it too low", i_p, "records_r18_sec3to6_20261228.tex", "$3.1\\%$ and $2.6\\%$ too high", "$3.1\\%$ and $2.6\\%$ too low"),
            ("Records r18, Sec. 4.2 (W peak): the other seeds left out", i_p, "records_r18_sec3to6_20261228.tex", " low, and up to $9.4\\%$ with other seeds", " low"),
            ("Records r18, Sec. 4.2 (W peak): 20% allowed", i_p, "records_r18_sec3to6_20261228.tex", "with $4.6\\%$ allowed", "with $20\\%$ allowed"),
            ("Records r18, Sec. 4.2 (W peak): the claim that the shift averages out is back", i_p, "sec4_closure.tex",
             "We test this in simulated signal without background.", "The shift averages out in the $W$ projection. We test this in simulated signal without background."),
            ("Records r18, Sec. 6 (W peak): the cells meet a limit", i_6, "records_r18_sec3to6_20261228.tex", "low, and no limit was set for them", "low, within their limit"),
            ("Records r18, Sec. 6 (W peak): 4.1% read as the allowed offset", i_6, "records_r18_sec3to6_20261228.tex", "within the $4.6\\%$ allowed", "within the $4.1\\%$ allowed")):
        if base[f].count(old) != 1:
            ok = False; print(f"  NOT FOUND   {what}"); continue
        trial = dict(base); trial[f] = base[f].replace(old, new)
        if dict((r[0], r[1]) for r in evaluate(trial))[READABILITY_CLAIMS[i][0]]:
            print(f"  NOT CAUGHT  {what}"); ok = False
        else:
            caught += 1; print(f"  caught      {what}")

    def w_plant(name: str, edit, rows: tuple, what: str, pinned: bool = True) -> None:
        """One altered record (WINJ or WREC), its sha256 pinned anew unless told otherwise: each of these rows must fail."""
        nonlocal caught, ok
        d = json.loads((STATE / globals()[name + "_REL"]).read_bytes()); edit(d)
        saved, body = globals()[name + "_SHA"], json.dumps(d).encode()
        globals()[name + "_OVERRIDE"] = body
        if pinned:
            globals()[name + "_SHA"] = hashlib.sha256(body).hexdigest()
        try:
            res = dict((r[0], r[1]) for r in evaluate(dict(base)))
        finally:
            globals()[name + "_OVERRIDE"], globals()[name + "_SHA"] = None, saved
        for i in rows:
            if res[READABILITY_CLAIMS[i][0]]:
                print(f"  NOT CAUGHT  {READABILITY_CLAIMS[i][0][:20]} record: {what}"); ok = False
            else:
                caught += 1; print(f"  caught      {READABILITY_CLAIMS[i][0][:20]} record: {what}")

    def w_fit(k: int, peak: float):
        """Fit k with another value of its W spectrum in the peak bin, and the residual and ratio that belong to it."""
        def edit(d):
            f = d["fits"][k]
            f["unfolded_over_reference_W"][1], f["residual"] = peak, 1 - peak
            f["ratio"] = f["residual"] / f["injected"]
        return edit

    w_rows = (i_w, i_p, i_6)
    w_cell = lambda k, j, x: lambda d: d["fits"][k]["unfolded_over_reference_eavail_W"][j].__setitem__(1, x)  # noqa: E731
    w_plant("WINJ", lambda d: None, w_rows, "other bytes, unpinned", pinned=False)
    w_plant("WINJ", lambda d: d.__setitem__("outcome", "fails"), w_rows, "the outcome")
    w_plant("WINJ", lambda d: d["fits"].pop(), w_rows, "a seed is missing")
    w_plant("WINJ", lambda d: d["fits"].reverse(), w_rows, "seed 82 first")
    w_plant("WINJ", lambda d: d["fits"][0].__setitem__("ratio", 0.1791), w_rows, "a ratio that its spectrum doesn't give")
    w_plant("WINJ", w_fit(0, 0.95), (i_w, i_p, i_6), "seed 42 5% low, above the limit")
    w_plant("WINJ", w_fit(3, 0.95), (i_w,), "seed 72 5% low")
    w_plant("WINJ", lambda d: [w_fit(k, 0.9586)(d) for k in range(1, 5)], (i_w,), "all seeds below the 135 MeV value")
    w_plant("WINJ", lambda d: d["fits"][0]["unfolded_over_reference_W"].__setitem__(2, 0.974), (i_p, i_6), "a bin beside the peak too low")
    w_plant("WINJ", w_cell(0, 2, 1.022), (i_p, i_6), "a peak cell above 1")
    w_plant("WINJ", w_cell(4, 0, 0.88), (i_p, i_6), "a cell of seed 82 12% low")
    w_plant("WREC", lambda d: None, w_rows, "135 MeV: other bytes, unpinned", pinned=False)
    w_plant("WREC", lambda d: d["primary_bottom_line"].__setitem__("verdict", "FAIL"), w_rows, "135 MeV: the verdict")
    w_plant("WREC", lambda d: d["primary_bottom_line"].update(ratio=0.19, residual=0.19 * d["primary_bottom_line"]["injected"]), (i_w,), "135 MeV: ratio 0.190")
    w_plant("WREC", lambda d: d["primary_bottom_line"].__setitem__("tol", 0.25), w_rows, "135 MeV: limit 0.25")
    # The 3D spectrum and anchor, and the primer's corner paragraph: each planted record, and each sentence reworded,
    # must be rejected (the printed values' one-unit perturbations are in the CHECKS loop above).
    import copy as copy_3d
    global THREED_OVERRIDE, CAPGAP_OVERRIDE

    def _log_row(d, old, new):
        d["log"] = d["log"].replace(old, new)

    def _rep_row(d, old, new):
        d["report"] = d["report"].replace(old, new)
    t3 = threed()
    for what, edit in (
            ("P3 lowest bin 2.19e-38", lambda d: d["numbers"]["p3"].__setitem__("eavail_first", 2.19e-38)),
            ("P3 catch bin 6.8e-41", lambda d: d["numbers"]["p3"].__setitem__("eavail_catch", 6.8e-41)),
            ("P3 integral 3.08e-38", lambda d: d["extras"]["total3d"].__setitem__("p3", 3.08e-38)),
            ("the refined change 0.142", lambda d: d["vt"]["lit-3d-total-change"].__setitem__("refined_value", 0.142)),
            ("the refined scatter 3.8%", lambda d: d["vt"]["lit-3d-scatter"].__setitem__("refined_value", 0.038)),
            ("the change and scatter against E_U (purity_value)",
             lambda d: (d["vt"]["lit-3d-total-change"].__setitem__("refined_value", d["vt"]["lit-3d-total-change"]["purity_value"]),
                        d["vt"]["lit-3d-scatter"].__setitem__("refined_value", d["vt"]["lit-3d-scatter"]["purity_value"]))),
            ("part C's arm purity", lambda d: d["partc"].__setitem__("arm", "purity")),
            ("part C's central E_U", lambda d: d["partc"]["inputs"]["central"].__setitem__(
                "sha256", "4f5a1b6d44b9e7212b233650bb00bfb626ae65461e3bf8033cd67866dbd7eb2c")),
            ("part C on another 3D product", lambda d: d["partc"]["inputs"]["p3"].__setitem__("sha256", "00" + P3_SHA[2:])),
            ("part C on 204 cells", lambda d: d["partc"]["threeD_p3_vs_central"].__setitem__("n_cells", 204)),
            ("report2_extras on another 3D product", lambda d: d["extras"]["inputs_sha256"].__setitem__("p3", "00" + P3_SHA[2:])),
            ("the redraw log on another 3D product", lambda d: _log_row(d, f"[input] {P3_SHA[:12]}  ", "[input] 000000000000  ")),
            ("the report's P3 lowest bin 2.1910e-38", lambda d: _rep_row(d, "| 2.1810e-38 | **2.18e-38** |", "| 2.1910e-38 | **2.18e-38** |")),
            ("the report's P3 catch bin 6.842e-41", lambda d: _rep_row(d, "| 6.742e-41 | **6.7e-41** |", "| 6.842e-41 | **6.7e-41** |")),
            ("the report's P3 integral 3.0831e-38", lambda d: _rep_row(d, "| 3.0731e-38 | **3.07e-38** |", "| 3.0831e-38 | **3.07e-38** |")),
            ("the spectrum not monotonic (bin 3 above bin 2)",
             lambda d: _log_row(d, "  3  [0.40,0.80)  1.205e-38", "  3  [0.40,0.80)  1.905e-38")),
            ("the last bin [3, 50)", lambda d: _log_row(d, "  6  [3.00,100.00)  6.742e-41", "  6  [3.00,50.00)  6.742e-41")),
            ("the lowest bin [0.05, 0.1)", lambda d: _log_row(d, "  0  [0.00,0.10)  2.181e-38", "  0  [0.05,0.10)  2.181e-38")),
            ("the table's lowest bin not numbers.json's", lambda d: _log_row(d, "  0  [0.00,0.10)  2.181e-38", "  0  [0.00,0.10)  2.191e-38")),
            ("a bin's content moving the shares", lambda d: _log_row(d, "  5  [1.50,3.00)  4.173e-39", "  5  [1.50,3.00)  8.173e-39")),
            ("a bin missing from the table", lambda d: _log_row(d, "  4  [0.80,1.50)  7.438e-39", "  4 x[0.80,1.50)  7.438e-39"))):
        d = copy_3d.deepcopy(t3)
        edit(d)
        THREED_OVERRIDE = d
        try:
            got = all(r[1] for r in evaluate(dict(base)))
        finally:
            THREED_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  3D planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      3D planted: {what}")
    cg = capgap()

    def _gen(k, key, v):
        return lambda d: d["cap"]["generators"][k].__setitem__(key, v)

    def _band(old, new):
        return lambda d: d.__setitem__("log", d["log"].replace(old, new))
    for what, edit in (
            ("cap_share.json not the pinned record", lambda d: d.__setitem__("sha_ok", False)),
            ("the corner defined at W >= 2.2", lambda d: d.__setitem__("readme", d["readme"].replace(
                "Corner = E_avail ≥ 0.8 GeV and W ≥ 1.8 GeV", "Corner = E_avail ≥ 0.8 GeV and W ≥ 2.2 GeV"))),
            ("a 30 GeV cut", lambda d: d["cap"].__setitem__("Ecut_GeV", 30.0)),
            ("the data corner 1.3797e-38", _band("(data 1.3497e-38, data/gen=1.142)", "(data 1.3797e-38, data/gen=1.142)")),
            ("the data total 3.1699e-38 for GiBUU", _band("total=2.2152e-38 (data 3.0699e-38", "total=2.2152e-38 (data 3.1699e-38")),
            ("the data total 3.1699e-38 everywhere", lambda d: d.__setitem__("log", d["log"].replace("(data 3.0699e-38", "(data 3.1699e-38"))),
            ("the data corner 1.3797e-38 everywhere", lambda d: d.__setitem__("log", d["log"].replace("(data 1.3497e-38", "(data 1.3797e-38"))),
            ("GENIE CV's corner 1.20e-38 in cap_share.json", _gen("genie_cv", "corner_full", 1.20e-38)),
            ("NuWro's corner and log 1.14e-38 (corner 18%)", lambda d: (
                d["cap"]["generators"]["nuwro"].__setitem__("corner_full", 1.14e-38),
                d.__setitem__("log", d["log"].replace("hiE-hiW corner=1.1635e-38", "hiE-hiW corner=1.1400e-38")))),
            ("GENIE+MEC's total and log 2.95e-38 (overall 4%)", lambda d: (
                d["cap"]["generators"]["genie_mec"].__setitem__("total_full", 2.95e-38),
                d.__setitem__("log", d["log"].replace("total=2.8756e-38", "total=2.9500e-38")))),
            ("GiBUU's corner and log 8.2e-39 (corner 65%)", lambda d: (
                d["cap"]["gibuu_fluxfix"].__setitem__("corner", 8.2e-39),
                d.__setitem__("log", d["log"].replace("hiE-hiW corner=8.3993e-39", "hiE-hiW corner=8.2000e-39")))),
            ("GiBUU's total and log 2.26e-38 (overall 36%)", lambda d: (
                d["cap"]["gibuu_fluxfix"].__setitem__("total", 2.26e-38),
                d.__setitem__("log", d["log"].replace("total=2.2152e-38", "total=2.2600e-38")))),
            ("a corner share 13.9% (below 'about 15%''s 14.0)", _gen("genie_cv", "share_ge20_corner", 0.139)),
            ("a corner share 15.6% (above 'about 15%''s 15.5)", _gen("nuwro", "share_ge20_corner", 0.156)),
            ("a total share 7.6% (not '7%')", _gen("nuwro", "share_ge20_total", 0.076)),
            ("a total share 6.4% (not '7%')", _gen("genie_mec", "share_ge20_total", 0.064)),
            ("a supplied contrast outside the others' (corner share 20%)", lambda d: (
                d["cap"]["generators"]["genie_cv"].__setitem__("share_ge20_corner", 0.20),
                d["cap"]["generators"]["genie_mec"].__setitem__("share_ge20_corner", 0.20),
                d["cap"]["generators"]["nuwro"].__setitem__("share_ge20_corner", 0.20))),
            ("the README's contrast sentence", lambda d: d.__setitem__("readme", d["readme"].replace(
                "a contrast of 1.06–1.07, inside the others' 1.01–1.07", "a contrast of 1.06–1.07, above the others' 1.01–1.07"))),
            ("the README's reading", lambda d: d.__setitem__("readme", d["readme"].replace(
                "GiBUU's extra corner shortfall is its E_ν cap, not", "GiBUU's extra corner shortfall is partly its E_ν cap, not"))),
            ("a [band] line missing", _band("[band] NuWro:", "[band]  NuWro:"))):
        d = copy_3d.deepcopy(cg)
        edit(d)
        CAPGAP_OVERRIDE = d
        try:
            got = all(r[1] for r in evaluate(dict(base)))
        finally:
            CAPGAP_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  primer corner planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      primer corner planted: {what}")
    for f, old_s, new_s in (
            ("records_r13_sec5.tex", "It falls monotonically from $", "It falls from $"),
            ("records_r13_sec5.tex", "peaks at low recoil. It falls", "peaks at low recoil. It mostly falls"),
            ("records_r13_sec5.tex", "in the wide $[3,100]~\\mathrm{GeV}$ bin.", "in the wide $[3,50]~\\mathrm{GeV}$ bin."),
            ("records_r13_sec5.tex", "in the lowest bin to $", "in the second bin to $"),
            ("records_r13_sec5.tex", "lies in the $[3,100]~\\mathrm{GeV}$ bin.", "lies in the $[1.5,100]~\\mathrm{GeV}$ bin."),
            ("records_r13_sec5.tex", "lies below $0.8~\\mathrm{GeV}$", "lies below $0.4~\\mathrm{GeV}$"),
            ("records_r13_sec5.tex", "of the 2D result over the 205 reported muon bins.", "of the 2D result over the 224 muon bins."),
            ("records_r13_sec5.tex", "3.07\\times10^{-38}\\,\\mathrm{cm}^2$ per nucleon", "3.07\\times10^{-37}\\,\\mathrm{cm}^2$ per nucleon"),
            ("records_r13_sec5.tex", "of about $3.7\\%$ over the 205 bins.", "of about $3.7\\%$ over the 224 bins."),
            ("primer_body.tex", "With them supplied, GiBUU too falls short in the corner by about as much as overall.",
             "With them supplied, GiBUU still falls much further short in the corner than overall."),
            ("primer_body.tex", "above them in the corner and \\SIrange", "above them in the catch cell and \\SIrange"),
            ("primer_body.tex", "of the corner and \\SI{7}{\\percent} of everything.", "of the corner and \\SI{7}{\\percent} of the corner."),
            ("primer_body.tex", "\\SI{39}{\\percent} overall)", "\\SI{39}{\\percent} at low $W$)"),
            ("primer_body.tex", "make up about \\SI{15}{\\percent} of the corner", "make up about \\SI{16}{\\percent} of the corner"),
            ("primer_body.tex", "make up about \\SI{15}{\\percent} of the corner", "make up about \\SI{14}{\\percent} of the corner"),
            ("primer_body.tex", "of the corner and \\SI{7}{\\percent} of everything", "of the corner and \\SI{8}{\\percent} of everything"),
            ("primer_body.tex", "of the corner and \\SI{7}{\\percent} of everything", "of the corner and \\SI{6}{\\percent} of everything")):
        t = text(f, base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   3D/primer mutation {old_s!r}"); ok = False; continue
        trial = dict(base)
        trial[f] = t.replace(old_s, new_s)
        if all(r[1] for r in evaluate(trial)):
            print(f"  NOT CAUGHT  3D/primer: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      3D/primer: {old_s} -> {new_s}")
    for what, name, new in (("genRatioCornerHi 1.17", "genRatioCornerHi", "1.17"), ("gibuuTotal 1.40", "gibuuTotal", "1.40"),
                            ("genRatioTotGNLo 1.06", "genRatioTotGNLo", "1.06")):
        trial = dict(base)
        trial["values.tex"], n = re.subn(r"(\\newcommand\{\\" + name + r"\}\{)[0-9.]+(\})", lambda m: m[1] + new + m[2],
                                         base["values.tex"])
        if n != 1 or dict((r[0], r[1]) for r in evaluate(trial))[PRIMER_CORNER_CLAIMS[2][0]]:
            print(f"  NOT CAUGHT  primer corner macro: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      primer corner macro: {what}")
    # Audit fix batch 1: each new sentence reworded (often back to its old text), and each planted record, must be rejected.
    for f, old_s, new_s in (
            ("records_r11_trim.tex", "by more than their playlist-to-playlist scatter would give.",
             "by more than the variation among bootstrap replicas."),
            ("records_r11_trim.tex", "On the sixteen cells, the offsets of the twelve playlists also differ",
             "On the sixteen cells, every playlist shares its group's offset and the offsets also differ"),
            ("sec5_xsec.tex", "that of NuWro with its normalization is no longer certain", "that of NuWro is no longer certain"),
            ("sec5_xsec.tex", "turn up about 1 time in 40.", "turn up about 1 time in 400."),
            ("records_r11_trim.tex", "and passes both the truth and reconstruction selections is reconstructed",
             "and passes the truth selection is reconstructed"),
            ("records_r11_trim.tex", "of the reconstruction-weighted signal that originates in the cell",
             "of the selected truth events that originate in the cell"),
            ("records_r11_trim.tex", "in the other twelve. We report", "in the other twelve. Migrations make their truth "
             "integrals particularly sensitive to the simulated response. We report"),
            ("records_r11_trim.tex", "have a low fraction of their reconstruction-weighted signal reconstructed",
             "have a low fraction of selected truth events reconstructed"),
            ("records_r13_sec5.tex", "use the GENIE 2.12.10c build,", "use GENIE 2.12.6,"),
            ("records_r13_sec5.tex", "with the 2.12.10 cross-section tables of the Valencia", "with the 2.12.6 cross-section tables of the Valencia"),
            ("records_r13_sec5.tex", "carried by protons, pions, and photons (Sec.", "carried by protons, neutrons, pions, and photons (Sec.")):
        t = text(f, base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   audit 1 mutation {old_s!r}"); ok = False; continue
        trial = dict(base)
        trial[f] = t.replace(old_s, new_s)
        if all(r[1] for r in evaluate(trial)):
            print(f"  NOT CAUGHT  audit 1: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      audit 1: {old_s} -> {new_s}")
    global AUDIT1_OVERRIDE  # RPD_OVERRIDE is declared global above
    a1 = audit1()

    def _a1(key, old, new):
        return lambda d: d.__setitem__(key, d[key].replace(old, new))
    for what, edit in (
            ("NuWro total robust", _a1("nuwro", "stays rejected only through the Holm re-sort. At its frozen position it would be undetermined,",
                                       "stays rejected at its frozen position,")),
            ("NuWro shape not robust", _a1("nuwro", "- **NuWro shape, and both GiBUU tests:** stay rejected.",
                                           "- **NuWro shape, and both GiBUU tests:** stay rejected only through the Holm re-sort.")),
            ("stability over pass-reco only", _a1("h2code", "s1.sums(cmap, n, ft, wr, pt & pr)", "s1.sums(cmap, n, ft, wr, pr)")),
            ("stability = same / ts", _a1("h2code", '"stability": same / tr if tr > 0 else 0.0', '"stability": same / ts if ts > 0 else 0.0')),
            ("migration weighted by w_truth", _a1("h2code", "weights=wr[both], minlength=n * n", "weights=wt[both], minlength=n * n")),
            ("the declaration's range 0.16-0.30", _a1("h2decl", "R02, R06, R10 and R15 (0.16–0.25).", "R02, R06, R10 and R15 (0.16–0.30).")),
            ("GENIE 2.12.10 without c", _a1("genie", "export GENIE_VER=v2_12_10c ", "export GENIE_VER=v2_12_10  ")),
            ("2.12.10c cross-section tables", _a1("genie", "export GENIE_XSEC_VER=v2_12_10\n", "export GENIE_XSEC_VER=v2_12_10c\n")),
            ("another base tune", _a1("genie", "export GENIE_TUNE=DefaultPlusValenciaMEC", "export GENIE_TUNE=Default"))):
        d = dict(a1)
        edit(d)
        AUDIT1_OVERRIDE = d
        try:
            got = all(r[1] for r in evaluate(dict(base)))
        finally:
            AUDIT1_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  audit 1 planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      audit 1 planted: {what}")
    r0 = rpd_record()
    for what, edit in (("R2 EXCHANGEABLE-COMPATIBLE", lambda d: d["rec"]["R2"].__setitem__("outcome", "EXCHANGEABLE-COMPATIBLE")),
                       ("N0 SIZE_BIAS_g true", lambda d: d["rec"]["N0"].__setitem__("SIZE_BIAS_g", True)),
                       ("the licensed sentence changed", lambda d: d.__setitem__("decl", d["decl"].replace(
                           "by more than their playlist-to-playlist scatter would give.\"", "by more than bootstrap scatter.\"")))):
        d = copy_3d.deepcopy(r0)
        edit(d)
        RPD_OVERRIDE = d
        try:
            got = dict((r[0], r[1]) for r in evaluate(dict(base)))[AUDIT1_CLAIMS[0][0]]
        finally:
            RPD_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  audit 1 planted (run-period record): {what}"); ok = False
        else:
            caught += 1; print(f"  caught      audit 1 planted (run-period record): {what}")
    trial = dict(base)
    trial["values_fived16.tex"], n = re.subn(r"(\\@namedef\{fv@h2-lowstab-max\}\{)[^}]*(\})", lambda m: m[1] + "0.30" + m[2],
                                             base["values_fived16.tex"])
    if n != 1 or dict((r[0], r[1]) for r in evaluate(trial))[AUDIT1_CLAIMS[2][0]]:
        print("  NOT CAUGHT  audit 1: h2-lowstab-max printed 0.30"); ok = False
    else:
        caught += 1; print("  caught      audit 1: h2-lowstab-max printed 0.30")
    c, o = _absent_self_test(base, AUDIT1_ABSENT, "audit 1")
    caught += c; ok = ok and o
    trial = dict(base)
    # Ben's review round 2026-12-18: Sec. 2 defines E_avail term by term; the plant adds neutrons to it.
    trial["sec2_datasets.tex"] = base["sec2_datasets.tex"].replace("and the full energy of neutral pions and photons:",
                                                               "and the full energy of neutrons, neutral pions and photons:")
    if trial["sec2_datasets.tex"] == base["sec2_datasets.tex"] or dict((r[0], r[1]) for r in evaluate(trial))[AUDIT1_CLAIMS[5][0]]:
        print("  NOT CAUGHT  audit 1: sec2's definition changed"); ok = False
    else:
        caught += 1; print("  caught      audit 1: sec2's definition changed")
    for f, old_s, new_s in (  # audit 2: each new sentence, altered in meaning, must fail
            ("records_r12_sec4.tex", "draw the data statistics and the flux, interaction-model, GEANT hadron-interaction,",
             "draw the data statistics and the flux, interaction-model, GEANT hadron-interaction, prior-shape,"),
            ("records_r12_sec4.tex", "They apply the shifts of the reconstructed muon variables and the normalization as surrogates",
             "They draw the shifts of the reconstructed muon variables and the normalization as surrogates"),
            ("records_r12_sec4.tex", "as surrogates on the unfolded result.", "as surrogates on the pseudo-data."),
            ("records_noteapp_statmethods.tex", "and detector event-weight variations. Both apply",
             "and detector event-weight variations and the shifts. Both apply"),
            ("records_noteapp_statmethods.tex", "as surrogates on their unfolded outputs.", "as surrogates before unfolding."),
            ("records_noteapp_statmethods.tex", "For the muon cross section these are the reconstructed muon variables.",
             "For the muon cross section these are the reconstructed hadron variables."),
            ("records_noteapp_statmethods.tex", "carries the data result's shifts in relative form without testing them.",
             "remakes the shifts at each tune and tests them."),
            ("records_r12_sec4.tex", "Neither ensemble draws the run-period variations.",
             "Both ensembles draw the run-period variations."),
            ("records_r12_sec4.tex", "also omits the energy-response variations,", "also omits the flux variations,"),
            ("records_r12_sec4.tex", "its primary reading omits the neutron and proton transport bands.",
             "its primary reading includes the neutron and proton transport bands."),
            ("records_r12_sec4.tex", "would need these variations and tested shifts for the sixteen cells.",
             "would need nothing further for the sixteen cells."),
            ("records_r12_sec4.tex", "their own truths at these same tunes, before those surrogates.",
             "their own truths at these same tunes, after those surrogates."),
            ("records_r12_sec4.tex", "spread of the primary pseudo-experiments' raw errors",
             "spread of the secondary pseudo-experiments' raw errors"),
            ("records_r12_sec4.tex", "raw errors relative to their own truths", "raw errors relative to the data result"),
            ("records_r11_trim.tex", "from the event-weight and statistical variations the pseudo-experiments draw, before any "
             "surrogate is applied.", "from the event-weight and statistical variations the pseudo-experiments draw, with the "
             "surrogates applied."),
            ("records_r11_trim.tex", "set from the raw pseudo-experiment errors, without the surrogates",
             "set from the pseudo-experiment errors, with the surrogates"),
            ("records_r11_trim.tex", "The scaling also rescales the covariance contributions from those sources and",
             "The scaling leaves the covariance contributions from those sources unchanged and"),
            ("records_r11_trim.tex", "transport bands omitted from the primary pseudo-experiments,",
             "transport bands drawn by the primary pseudo-experiments,"),
            ("records_r11_trim.tex", "from those sources and from the neutron and proton transport bands",
             "from those sources and from the muon transport bands")):
        t = text(f, base)
        if t.count(old_s) != 1:
            print(f"  NOT FOUND   audit 2 mutation {old_s!r}"); ok = False; continue
        trial = dict(base)
        trial[f] = t.replace(old_s, new_s)
        if all(r[1] for r in evaluate(trial)):
            print(f"  NOT CAUGHT  audit 2: {old_s} -> {new_s}"); ok = False
        else:
            caught += 1; print(f"  caught      audit 2: {old_s} -> {new_s}")
    global AUDIT2_OVERRIDE
    a2 = audit2()

    def _a2(key, old, new):
        return lambda d: d.__setitem__(key, d[key].replace(old, new))
    for what, edit in (
            ("COV2D: the 36 bands not drawn", _a2("cov2d", "(interaction, GEANT and MINOS efficiency weight bands) | one endpoint",
                                                  "(interaction, GEANT and MINOS efficiency weight bands) | not drawn")),
            ("COV2D: the lateral drawn as universes", _a2("cov2d", "| **lateral** (5 bands) | the declared surrogate:",
                                                          "| **lateral** (5 bands) | drawn universes:")),
            ("COV2D: the error taken before the surrogates", _a2("cov2d", "after the lateral and normalization surrogates.",
                                                                 "before the lateral and normalization surrogates.")),
            ("cov2d.py: a non-muon lateral band", _a2("cov2dpy", '"MuonResolution", "Muon_Energy_MINERvA"',
                                                      '"HadronResolution", "Muon_Energy_MINERvA"')),
            ("COV2D: the run-period term drawn", _a2("cov2d", "**Not drawn:** C_PL_R,", "**Drawn:** C_PL_R,")),
            ("LL5D: detector bands not drawn", _a2("ll5d", "| **detector** | each of the 4 bands at either universe",
                                                   "| **detector** | none of the 4 bands")),
            ("LL5D: the normalization drawn before unfolding", _a2("ll5d", "| **normalization** | x̂ × (1 + 0.014 z)",
                                                                   "| **normalization** | pseudo-data × (1 + 0.014 z)")),
            ("LL5D: the lateral remade and tested", _a2("ll5d", "the lateral block is carried at each truth, not tested.",
                                                        "the lateral block is remade at each truth and tested.")),
            ("LL5D: C_resp drawn", _a2("ll5d", "**C_resp:** the nominal-response scope.", "**C_resp:** drawn.")),
            ("LL5D: the run-period term drawn", _a2("ll5d", "**C_PL,5D:** it is built from the data's run-period groups.",
                                                    "**C_PL,5D:** drawn.")),
            ("LL5D: GEANT n/p in the primary reading", _a2("ll5d", "**excluded from the primary reading** on both sides",
                                                           "**included in the primary reading** on both sides")),
            ("B5D: the laterals in D", _a2("b5d", "The laterals, the normalization and C_model are **not** in D,",
                                           "The laterals, the normalization and C_model are in D,")),
            ("b5d_build.py: D without the stat replicas", _a2("b5dpy", "return D + np.cov(R, rowvar=False, ddof=1)", "return D")),
            ("B5D: the errors with the surrogate", _a2("b5d", "These are raw, with no surrogate.", "These include the surrogate.")),
            ("b5d_build.py: the errors from surrogated outputs",
             _a2("b5dpy", 'E.append(cells(ll5d_dir, U, n) - cells(ll5d_dir, U, n, "xtrue_flat"))',
                 'E.append(cells(ll5d_dir, U, n, "xsec_surrogated") - cells(ll5d_dir, U, n, "xtrue_flat"))')),
            ("B5D: F_A without the laterals", _a2("b5d", "the stat and universe part plus the laterals and normalization at the data.",
                                                  "the stat and universe part only.")),
            ("A1: L acts on part of C_e", _a2("b5da1", "**An active L acts on all of C_e in band R's modes.**",
                                              "**An active L acts on the drawn part of C_e only.**")),
            ("A1: GEANT n/p in the primary toys", _a2("b5da1", "absent from the primary `minus2` toys.",
                                                      "drawn by the primary `minus2` toys.")),
            ("A1: V_F leaves GEANT n/p", _a2("b5da1", "An inflation of V_F therefore rescales these too.",
                                             "An inflation of V_F leaves these unchanged.")),
            ("b5d_build.py: the factors from the all reading",
             _a2("b5dpy", "prim = {k: v for k, v in ens.items() if k[1] == PRIMARY}",
                 "prim = {k: v for k, v in ens.items() if k[1] == SECONDARY}")),
            ("B5D: f-hat from the all toys", _a2("b5d", "**f̂_R = (1/2)(F̃_R(G18, minus2) + F̃_R(AR23, minus2))**",
                                                  "**f̂_R = (1/2)(F̃_R(G18, all) + F̃_R(AR23, all))**")),
            ("b5d_build.py: L scales one source's block, not C_e",
             _a2("b5dpy", "return L @ C_e @ L.T, L", "return C_e + L @ C_lat @ L.T - C_lat, L")),
            ("B5D: P_R from a source's eigenbasis", _a2("b5d", "ranks of **C_e's** own eigenbasis",
                                                        "ranks of **the laterals'** own eigenbasis"))):
        d = dict(a2)
        edit(d)
        if d == a2:
            print(f"  NOT FOUND   audit 2 plant {what}"); ok = False; continue
        AUDIT2_OVERRIDE = d
        try:
            got = all(r[1] for r in evaluate(dict(base)))
        finally:
            AUDIT2_OVERRIDE = None
        if got:
            print(f"  NOT CAUGHT  audit 2 planted: {what}"); ok = False
        else:
            caught += 1; print(f"  caught      audit 2 planted: {what}")
    c, o = _absent_self_test(base, AUDIT2_ABSENT, "audit 2")
    caught += c; ok = ok and o
    c, o = _absent_exemption_self_test(base)
    caught += c; ok = ok and o
    c, o = _batch3_self_test(base)
    caught += c; ok = ok and o
    c, o = _batch3w_self_test(base)
    caught += c; ok = ok and o
    c, o = _n12_self_test(base)
    caught += c; ok = ok and o
    c, o = _audit4_self_test(base)
    caught += c; ok = ok and o
    c, o = _audit5_self_test(base)
    caught += c; ok = ok and o
    c, o = _lit_self_test(base)
    caught += c; ok = ok and o
    c, o = _cite_self_test(base)
    caught += c; ok = ok and o
    c, o = _r7_self_test(base)
    caught += c; ok = ok and o
    c, o = _ibucov_self_test(base)
    caught += c; ok = ok and o
    c, o = _ben_freeze_self_test(base)
    caught += c; ok = ok and o
    c, o = _s6_2d_self_test(base)
    caught += c; ok = ok and o
    c, o = _h07_uses_self_test(base)
    caught += c; ok = ok and o
    c, o = _r9_self_test(base)
    caught += c; ok = ok and o
    c, o = _r10_self_test(base)
    caught += c; ok = ok and o
    c, o = _trim_self_test(base)
    caught += c; ok = ok and o
    c, o = _s5r_self_test(base)  # Sec. 5 rewrite 2026-12-08
    caught += c; ok = ok and o
    c, o = coverage139_rows.self_test(base, text)  # coverage at 139.57 MeV, 2027-01-01
    caught += c; ok = ok and o
    c, o = _hc_columns_135_self_test(base)
    caught += c; ok = ok and o
    c, o = _fold_self_test(base)  # the misfit to our own muon counts
    caught += c; ok = ok and o
    c, o = _v2_front_self_test(base)  # version 2 (2026-12-23)
    caught += c; ok = ok and o
    c, o = _rounding139_self_test(base)  # App. D.1's rounding paragraph, version 2
    caught += c; ok = ok and o
    c, o = _nominal139_self_test(base)  # Sec. 4.3's nominal closure test, version 2
    caught += c; ok = ok and o
    c, o = _fig2_139_self_test(base)  # Sec. 3.2, Fig. 2 and Sec. 6 at 139.57 MeV
    caught += c; ok = ok and o
    c, o = _weights139_self_test(base)  # App. D's weight numbers at 139.57 MeV
    caught += c; ok = ok and o
    c, o = _r11_self_test(base)
    caught += c; ok = ok and o
    c, o = _cpub_self_test(base)
    caught += c; ok = ok and o
    c, o = _gap1_self_test(base)
    caught += c; ok = ok and o
    c, o = _fn51_self_test(base)  # gap 4's plants retired 2026-12-07 (Joseph)
    caught += c; ok = ok and o
    print(f"SELF-TEST ::{'PASS' if ok else 'FAIL'} ({caught} perturbations rejected"
          + (f", {waived} waived BEN-DRAFT {BEN_DRAFT_DATE})" if waived else ")"))
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if not STATE.is_dir():
        if CANONICAL:
            print(f"SEC4-RECEIPTS :: FAIL -- the canonical layout has no receipts at {STATE}")
            return 1
        print(f"SEC4-RECEIPTS :: SKIP -- no receipts at {STATE} (standalone checkout); enforced by the canonical build")
        return 0
    if "--self-test" in argv:
        return self_test()
    rows = evaluate(load())
    for label, good, info in rows:
        status = ("WAIV" if info.startswith("WAIVED") else "ok  ") if good else "FAIL"
        print(f"  {status} {label}: {info}")
    ok = all(g for _, g, _ in rows)
    nw = sum(1 for _, g, i in rows if g and i.startswith("WAIVED"))
    print(f"SEC4-RECEIPTS :: {'PASS' if ok else 'FAIL'} ({sum(g for _, g, _ in rows) - nw}/{len(rows) - nw}"
          + (f", {nw} WAIVED BEN-DRAFT {BEN_DRAFT_DATE})" if nw else ")"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
