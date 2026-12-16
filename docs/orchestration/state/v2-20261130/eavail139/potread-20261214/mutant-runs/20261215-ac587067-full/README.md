# Mutant run at ac587067 (eav139, 2026-12-15)

- Head: ac58706748af2c3568ae20506037c863f8020462, the PR #2204 head after the read-2 fixes, the merge of main
  026685c4 and the MANIFEST commit. The tree was clean before the run, and nothing in the worktree changed during it.
- Result: `MUTANTS killed=108/108 survivors=-`, rc 0. Wall time 06:28:12Z to 07:34:29Z. 108 KILLED lines, none
  SURVIVED or SKIPS-CHANGED.
- Gates: LIVE and BASELINE both rc 0. Ran counts live/copy: 27/27, 52/52, 29/29. Skips 0 and 0 by reason, so 0
  power-predicate skips.
- Files: `full-run.txt` (the runner's output, verbatim), `baseline-only.txt` (the census check at this head, made
  before START), `plant.txt` (`--plant-no-git` at this head: BASELINE rc 1, "baseline failed; nothing run", runner
  rc 2), `slot-log.txt`. <!-- absence-ok: quotes the runner's own output line for the planted failure -->
- This full run covers every mutant read 2 added or re-anchored. It replaces the targeted read-2 receipt that the
  cc926328 receipt's README planned.
