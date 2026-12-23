# DECISION 2026-12-19: Joseph's wording for Sec. 1's closure-test sentence (intro:17)

Joseph's decision, relayed by the desk session to the director and recorded in the director's ledger
(`~/director-tools/hub/resume/director.md`). The ledger entries, verbatim:

- 2026-12-19T19:25Z intro:17 wording chosen by Joseph ("the second"): "Our differential cross section measurement
  includes closure tests and propagated uncertainties, and the closure tests also show where the unfolding falls short
  (Sec. 4)." Still HELD pending go/Ben.
- 2026-12-19T19:46Z Joseph: intro:17 GO (one-sentence wording) -> tier3 PR + Ben FYI via director-note.

sec_intro.tex is in Ben's frozen span (DECISION-20261205, RECORD-20261209-ben-marker-moved-to-sec2). This is Joseph's
own edit of it, as in DECISION-20261210-joseph-abstract-sec1-wording.md, so `check_sec4_receipts.py`'s BEN-FREEZE pin
for sec_intro.tex moves. sec2_datasets.tex and main_note.tex are unchanged. director-note sends Ben an FYI.

1. **sec_intro.tex:17, first sentence.**
   - Was: "Our differential cross section measurement includes a full set of closure tests and uncertainties."
   - Now: "Our differential cross section measurement includes closure tests and propagated uncertainties, and the
     closure tests also show where the unfolding falls short (Sec. 4)."
   - Why: "a full set of closure tests" overstated them. Sec. 4 reports closure tests the unfolding fails (the
     held-out-tune bias, the 5D statistical coverage). Joseph's wording is used as written. The sentence carries no
     C-PUBLISH manifest site.

## Consequences in the checks

- BEN-FREEZE: sec_intro.tex re-pinned a33e99bd... -> the new file's sha256, with a comment.
- Carried to Overleaf by director-note in the next push round (DIR-RULING-NOTE-ACCURACY-STANDING-OK-1219).
