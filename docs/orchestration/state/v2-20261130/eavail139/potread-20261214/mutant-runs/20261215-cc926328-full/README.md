# Mutant run at cc926328 (eav139, 2026-12-15)

- Head: cc926328a2c9ddd7e72d69504cbcbffbdd64f8ee, the package after the read-1 fixes plus the runner's Ran-count census. The tree was clean before and after.
- Result: `MUTANTS killed=97/97 survivors=-`, rc 0. Wall time 01:50:25Z to 02:45:28Z.
- Gates: LIVE and BASELINE both rc 0. Ran counts live/copy: 26/26, 50/50, 28/28. Skips 0 and 0 by reason, so 0
  power-predicate skips.
- Files: `full-run.txt` (the runner's output, verbatim), `baseline-only.txt` (the census check at this head, made
  before START), `slot-log.txt`.
- Read 2 (codex-school2, at fc5ce801; this head differs from fc5ce801 only in the runner) found new defects. The
  package changes after it, and the mutants it adds or re-anchors get their own targeted receipt.
