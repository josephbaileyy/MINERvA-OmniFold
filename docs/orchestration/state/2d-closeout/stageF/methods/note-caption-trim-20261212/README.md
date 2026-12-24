# Q16: caption trim (note-exec, 2026-12-12)

Presentation only: no number, figure or result changes. Joseph approved the caption drafts on 2026-12-12T00:00Z
(`source/DECISION.md`, relayed by director-note). The drafts are `source/drafts.tex`, sha256
111ba212af205545da69521e65d65d90c45cbd565ad607b91d7e8d8b83bb43f8.

## What changed (printed labels as in the built note)

| Figure | Change | Words before → after |
|---|---|---|
| Fig. 9 (sixteen-cell integrals and generator differences) | whole caption from drafts.tex | 209 → 104 |
| Fig. 4 (muon momentum projections) | whole caption from drafts.tex | 164 → 105 |
| Fig. 3 (run-period step) | whole caption from drafts.tex | 120 → 93 |
| Fig. 8 (2p2h mode decomposition) | whole caption from drafts.tex | 119 → 77 |
| Fig. 7 ($E_{\mathrm{avail}}$–$W$ excess) | last sentence only | 90 → 78 |
| Fig. 5 (standardized differences) | last sentence only | 83 → 68 |

Sec. 3 also loses the sentence "The 3D and 4D results are reported as central values only." The paragraph's next
sentence stays. Fig. 2 is not in this round. Word counts come from `tools/caplen.py`; its output is in `runs/caplen.txt`.

## How it was applied

From `docs/analysis-note` of a worktree at main f0fdc911:

1. `python3 -I tools/apply_q16_text.py <worktree> source/drafts.tex` replaces the four whole captions and the two last
   sentences, and deletes the Sec. 3 sentence. Every anchor must occur exactly once, and the script writes nothing
   unless every edit applies.
2. `python3 -I tools/apply_q16_checks.py <worktree>` re-pins the `check_sec4_receipts.py` rows and plants and moves the
   C-PUBLISH anchor (below).
3. `build_manifest.py --strict` (Python 3.12) rebuilds the C-PUBLISH manifest. CPUB_SHA is then 363f0f09 and
   CPUB_NSITES is 2512.

## Bindings (director-note's plan of 2026-12-11/12)

- S5R-44 is retired, because the caption no longer names the labeled values. Its printed-value and ordering plants go
  with it. Its pdf_sha256 plant moves to S5R-45. The figure still prints those labels, and the Q10 producer asserts
  them.
- S5R-45 and S5R-46 are re-pinned to the trimmed Fig. 9 sentences, and the "diagonal" plant is dropped.
- S5R-30 keeps Sec. 5.1's sentence. Its helper no longer requires the Fig. 4 caption to repeat that sentence.
- S5R-41 becomes "Red points: the refined 3D result, which has no reported uncertainty."
- S5R-42 becomes "These are not statistical pulls (Sec.~\ref{sec:results-compare})."
- B3-5 and plant B35 are re-pinned to "(statistical uncertainties)", the Fig. 3 trim. director-note approved this on
  2026-12-12. The record check is unchanged.
- The B38c and GONE plants are re-anchored to the text that survives.
- C-PUBLISH: the caption sites for f-R04, f-R07, f-R14 and f-unit drop out, so the count goes from 2519 to 2512.
  `literal:12#undercoverage` moves to Sec. 3's sixteen-cell sentence "the joint shortfall at held-out tunes". The new
  Fig. 9 caption cites that paragraph (sec:result-uses). director-note approved this on 2026-12-12.
- Limitations register (`docs/analysis-note/limitations-export.tsv`): the trim removed two rows' anchors, so each row was
  re-anchored by hand in the second commit, following director-note's ruling of 2026-12-12. `limitations_export.py
  --write` was not used, because it would rewrite about 80 rows.
  - n40 was anchored to the old Fig. 8 outline sentence. It now points to sec2_datasets.tex "one with GENIE's default
    channels, which exclude MEC,".
  - q03 was anchored to the deleted Sec. 3 sentence. It now points to sec5_xsec.tex "They have central values only, so
    every comparison in this subsection is between central values."
  - `--check` now gives present 0, reanchor 5, records 84, review 0, the same counts as main f0fdc911.
