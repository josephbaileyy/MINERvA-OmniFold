#!/usr/bin/env python3
"""Q16's check edits (note-exec, 2026-12-12), after apply_q16_text.py: check_sec4_receipts.py rows re-pinned to the
trimmed captions per director-note's binding plan, and the C-PUBLISH undercoverage anchor moved to Sec. 3. Each anchor
must occur exactly once; nothing is written unless every edit applies. The CPUB_SHA/CPUB_NSITES re-pin is a separate
step, after build_manifest.py --strict has rebuilt the manifest.
usage: python3 -I apply_q16_checks.py <worktree>"""
import sys
from pathlib import Path

W = Path(sys.argv[1])
CS4 = W / "docs/analysis-note/check_sec4_receipts.py"
ITEMS = W / "docs/orchestration/state/v2-20261130/eavail139/option-r/c-publish/items.tsv"
c = CS4.read_text()
it = ITEMS.read_text()


def sub(t, a, b, what):
    assert t.count(a) == 1, (what, t.count(a), a[:90])
    return t.replace(a, b)


# S5R-30: the Fig. muon-projections caption no longer repeats the statement; the row's sentence is Sec. 5.1's
c = sub(c, '''    """The two results share data and much of the flux model: the statement Fig. muon-projections' caption and the records' comparison
    statistics make (text consistency; no number)."""
    return ("The two results share data and much of the flux model.}" in s["sec5_xsec.tex"]
            and "the cross-covariance from the shared data and systematics is unavailable" in text("records_noteapp_statmethods.tex", s))''',
        '''    """The two results share data and much of the flux model: Sec. 5.1's statement (the row's sentence) and the records'
    comparison statistics (text consistency; no number). Q16 (2026-12-12): Fig. muon-projections' caption no longer repeats it."""
    return "the cross-covariance from the shared data and systematics is unavailable" in text("records_noteapp_statmethods.tex", s)''',
        "S5R-30 helper")
c = sub(c, '''    ("S5R-30 Sec. 5.1: the two results share data and much of the flux model, so they are not independent (Fig. muon-projections caption; "
     "records comparison statistics)",''',
        '''    ("S5R-30 Sec. 5.1: the two results share data and much of the flux model, so they are not independent (records "
     "comparison statistics)",''', "S5R-30 row")

# S5R-41 and S5R-42: the trimmed last sentences
c = sub(c, '''    ("S5R-41 Fig. modedecomp caption: the refined 3D points carry no error bars; the projection has no reported "
     "uncertainty, so no significance (UPLOAD-MANIFEST.md 3D projections: central values only; installed figure 474e918b)",
     "They carry no error bars because the refined 3D projection has no reported uncertainty, so the comparison makes no "
     "statement of significance.", _q8_fig8),''',
        '''    ("S5R-41 Fig. modedecomp caption: the refined 3D points have no reported uncertainty (UPLOAD-MANIFEST.md 3D "
     "projections: central values only; installed figure 474e918b)",
     "Red points: the refined 3D result, which has no reported uncertainty.", _q8_fig8),''', "S5R-41 row")
c = sub(c, '''    ("S5R-42 Fig. muon-standardized-differences caption: not statistical pulls, since the covariance between the two "
     "results is not public (Sec. 5.1's sentence; R10-4's quad4 design)",
     "These are not statistical pulls: a test against the combined uncertainty would need the covariance between the "
     "two results, which is not public.}", _q8_pulls),''',
        '''    ("S5R-42 Fig. muon-standardized-differences caption: not statistical pulls, for the reason Sec. 5.1 gives (the "
     "covariance between the two results is not public: Sec. 5.1's sentence; R10-4's quad4 design)",
     "These are not statistical pulls (Sec.~\\\\ref{sec:results-compare}).}", _q8_pulls),''', "S5R-42 row")

# S5R-44 retired (the caption no longer names the labeled values); S5R-45 and S5R-46 re-pinned
a = c.index('    ("S5R-44 Fig. fived16-headline (a) caption:')
b = c.index('    ("S5R-45 Fig. sixteen-cell-generator-residuals (b) caption:')
assert c[a:b].count("_q10_labeled),\n") == 1
c = c[:a] + c[b:]
c = sub(c, '''     "Filled markers are predictions on hydrocarbon: GENIE 2.12.10 without and with the Valencia MEC contribution (GENIE "
     "and GENIE + MEC) and MINERvA Tune v1. Open markers are on carbon: NuWro 21.09 and GiBUU 2019, which covers only "
     "R00--R03 and R08--R11.", _q10_markers),''',
        '''     "Filled markers are on hydrocarbon: GENIE 2.12.10 without and with the Valencia MEC contribution and MINERvA Tune "
     "v1. Open markers are on carbon: NuWro 21.09 and GiBUU 2019, which covers only R00--R03 and R08--R11.", _q10_markers),''',
        "S5R-45 row")
c = sub(c, '''    ("S5R-46 Fig. sixteen-cell-generator-residuals (b) caption: the grey bands are +-sqrt(V_ii)/f_i, the diagonal alone, "
     "and give no calibrated significance (fived16_combined_values.json; Sec. 3's S1c sentence; installed figure)",
     "show $\\\\pm\\\\sqrt{(\\\\CrepFiveD)_{ii}}/f_i$ about zero, from the diagonal of $\\\\CrepFiveD$ alone, and give no "
     "calibrated significance for generator comparisons.", _q10_band),''',
        '''    ("S5R-46 Fig. sixteen-cell-generator-residuals (b) caption: the grey bands are +-sqrt(V_ii)/f_i and give no "
     "calibrated significance (fived16_combined_values.json; Sec. 3's S1c sentence; installed figure)",
     "The gray bands show $\\\\pm\\\\sqrt{(\\\\CrepFiveD)_{ii}}/f_i$ and give no calibrated significance", _q10_band),''',
        "S5R-46 row")
a = c.index("\ndef _q10_labeled(")
b = c.index("\ndef _q10_markers(")
c = c[:a] + c[b - 1:]

# B3-5 (Fig. runperiod-steps right panel): the trimmed bar sentence
c = sub(c, '''    ("B3-5: Fig. 5 right: data and simulation statistics before unfolding; bootstrap and simulation-truth after "
     "(make_fig5_rfinal.py a_sig; fd_rpd.py r1_reading, t_noise)", "sec3_strategy.tex",
     "Right: $s$ for each run period before unfolding (data and simulation statistical uncertainties) and after the "''',
        '''    ("B3-5: Fig. 5 right: statistical uncertainties (data and simulation) before unfolding; bootstrap and "
     "simulation-truth after (make_fig5_rfinal.py a_sig; fd_rpd.py r1_reading, t_noise)", "sec3_strategy.tex",
     "Right: $s$ for each run period before unfolding (statistical uncertainties) and after the "''', "B3-5 row")

# text plants re-anchored
P = (('            ("B35", "sec3_strategy.tex", "before unfolding (data and simulation statistical uncertainties)", '
      '"before unfolding (data statistical uncertainties)"),',
      '            ("B35", "sec3_strategy.tex", "before unfolding (statistical uncertainties)", '
      '"before unfolding (systematic uncertainties)"),'),
     ('''            ("B38c", "sec5_xsec.tex", "and the central prediction below $E_{\\\\mathrm{avail}}=0.4~\\\\mathrm{GeV}$. The stacked",
             "and the central prediction below $E_{\\\\mathrm{avail}}=0.8~\\\\mathrm{GeV}$. The stacked")):''',
      '''            ("B38c", "sec5_xsec.tex", "and the central prediction below $E_{\\\\mathrm{avail}}=0.4~\\\\mathrm{GeV}$. Gray histograms:",
             "and the central prediction below $E_{\\\\mathrm{avail}}=0.8~\\\\mathrm{GeV}$. Gray histograms:")):'''),
     ('            ("GONE", "sec5_xsec.tex", "The two results share data and much of the flux model.}", '
      '"The two results share data and much of the flux model, so the comparison is descriptive.}"),',
      '            ("GONE", "sec5_xsec.tex", "The two results share data and much of the flux model, so they are not independent.", '
      '"The two results share data and much of the flux model, so the comparison is descriptive."),'),
     ('''              ("S5R-41", S5, "They carry no error bars because the refined", "They carry error bars because the refined"),
              ("S5R-41", S5, "makes no statement of significance.", "makes a statement of significance."),
              ("S5R-42", S5, "These are not statistical pulls:", "These are statistical pulls:"),
              ("S5R-42", S5, "the two results, which is not public.}", "the two results, which is public.}"),''',
      '''              ("S5R-41", S5, "Red points: the refined 3D result,", "Red points: the refined 4D result,"),
              ("S5R-41", S5, "which has no reported uncertainty.", "which has a reported uncertainty."),
              ("S5R-42", S5, "These are not statistical pulls (", "These are statistical pulls ("),
              ("S5R-42", S5, "pulls (Sec.~\\\\ref{sec:results-compare}).}", "pulls (Sec.~\\\\ref{sec:results-tension}).}"),'''),
     ('''              ("S5R-44", S5, "the smallest, $\\\\fvval{f-R07}$ (R07)", "the smallest, $\\\\fvval{f-R06}$ (R06)"),
              ("S5R-44", S5, "the two largest, $\\\\fvval{f-R04}$ (R04)", "the two largest, $\\\\fvval{f-R12}$ (R12)"),
              ("S5R-44", "values_fived16.tex", "\\\\@namedef{fv@f-R04}{49.0}", "\\\\@namedef{fv@f-R04}{49.1}"),
''', ""),
     ('''              ("S5R-46", S5, "from the diagonal of $\\\\CrepFiveD$ alone, and give no", "from all of $\\\\CrepFiveD$, and give no"),
              ("S5R-46", S5, "and give no calibrated significance for generator", "and give a calibrated significance for generator"),''',
      '''              ("S5R-46", S5, "and give no calibrated significance (Sec.", "and give a calibrated significance (Sec."),'''),
     # record plants: S5R-44's printed-value and ordering plants retire with it; the pdf_sha256 plant moves to S5R-45
     ('''            ("S5R-44", "R07's printed value moves", "GENRESID_OVERRIDE", {**gr, "printed": {**gr["printed"], "R07": "3.22"}}),
            ("S5R-44", "R06 below R07", "GENRESID_OVERRIDE", {**gr, "f_1e-40": {**gr["f_1e-40"], "R06": 3.0}}),
            ("S5R-44", "the values file describes another PDF", "GENRESID_OVERRIDE", {**gr, "pdf_sha256": "0" * 64}),''',
      '''            ("S5R-45", "the values file describes another PDF", "GENRESID_OVERRIDE", {**gr, "pdf_sha256": "0" * 64}),'''))
for a, b in P:
    c = sub(c, a, b, a[:60])
assert "_q10_labeled" not in c and '"S5R-44' not in c

# C-PUBLISH: literal:12#undercoverage moves to Sec. 3's sixteen-cell paragraph
old = "literal:12#undercoverage\tcaption\t-\tsec5_xsec.tex|\\caption{All three hydrocarbon predictions\t"
new = "literal:12#undercoverage\tliteral\t-\tsec3_strategy.tex|the joint shortfall at held-out tunes\t"
it = sub(it, old, new, "items literal:12#undercoverage")
ln = [x for x in it.splitlines() if x.startswith("literal:12#undercoverage\t")]
assert len(ln) == 1
it = it.replace(ln[0], ln[0] + "; Q16 (2026-12-12): the trimmed caption drops the undercoverage clause; the site moved to "
                "Sec. 3's sixteen-cell paragraph (the joint shortfall at held-out tunes), which the caption cites (sec:result-uses)")

CS4.write_text(c)
ITEMS.write_text(it)
print("wrote check_sec4_receipts.py, items.tsv")
