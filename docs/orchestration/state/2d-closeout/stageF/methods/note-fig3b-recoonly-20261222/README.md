# note-fig3b-recoonly-20261222: Fig. runperiod-steps without the after-unfolding points

Ruled by tier3-design on 2026-12-22 (ruling 4 of V2-GROUPD-1222), for the version of the note with the 139.57 MeV results.

## What changes

Panel (b) of `fig:runperiod-steps` (`sec3_strategy.tex`) now shows only the points before unfolding. The after-unfolding
points were five-observable results of the 135 MeV version, and they have not been rerun. Their legend entry and their input
(`item2_rpd.json`) go with them. Panel (a) and the before-unfolding points and bars are unchanged.

`fig5_values.json` equals `note-ki113-fig3b-20261221`'s at every leaf that stays. `code_sha256` changes, and
`unfolded_t_pct`, `unfolded_sigma_pct` and `inputs_sha256.item2_rpd` leave.

## Printed text

- The caption no longer says that the step "persists at similar magnitude after unfolding".
- "Largest in the middle run periods (1G-1M)" is now tested before unfolding only. The middle steps are 3.8%, 6.2% and
  7.9%, and every other run period's is at most 1.8%. The script refuses to draw if this stops holding.
- `check_sec4_receipts.py` binds the caption and the bars to this record (FIG5_DIR, FIG5_VALUES_SHA, FIG5_PDF_SHA, B3-5).

## Recipe

`bash tools/run.sh <worktree>`. It is local, uses 0 node-h and contacts no remote host. It draws twice (the outputs must be
byte-equal), compares the values with the earlier record, and runs the PDF text-overlap check. Output: `runs/CHECKS.txt`.
Installed by `make_figures.sh`, layered on `note-ki113-fig3b-20261221`.
