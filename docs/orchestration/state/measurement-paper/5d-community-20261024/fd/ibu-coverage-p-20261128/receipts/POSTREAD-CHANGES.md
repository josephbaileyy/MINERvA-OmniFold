# IBUCOV-P: every change from the Grok-read sources to the final sources (director's request, 2026-11-28)

- **The Grok-read sources:** `ibucov_p.py` `bfc44ded…`, `test_ibucov_p.py` `07e1143c…`, `mutants_ibucov_p.py`
  `994d585e…`.
- **The final sources:** the shas in `receipts/mutation.txt`'s `sources:` line, and `postread.diff` beside this file
  (unified diff, all three files).

## ibucov_p.py

| change | why |
|---|---|
| `APPROX` and the two label strings use "C_T′" and "Δ_b(T)" | Grok MINOR 3: the declaration's §4 label text, character for character |
| `load_modules` imports `fd_1b_mc` and includes it in the `__file__` check | Grok MINOR 6: `cov2d_score.score` imports it, and it was pinned by sha but not tied to the pinned file |
| `tune_core` wraps a new `_tune`. Any exception gives INVALID, with the controls that ran and INVALID labels; success carries `status: OK` | Grok MAJOR 2 (a `cov2d.Refusal` from the Cholesky cross-check escaped, with no record) and MINOR 4 (a failed tune dropped its passed controls and its §4 INVALID label) |
| `main` catches `Exception` around module loading and around each tune, and counts any non-OK tune as stopped | Grok MAJOR 2: never a traceback without a record; a tune is never reported OK without its readings |
| `write` relies on `json.dumps(allow_nan=False)` and turns `TypeError`/`ValueError` into the C-FINITE STOP record; `finite()` and `import math` removed | Grok MINOR 5 (a non-serializable value raised outside the handler). Mutation run 2 then showed `finite()` was redundant: two equivalent survivors, because `allow_nan=False` already refuses NaN and inf, `np.float64` included |
| the `copy` subcommand and `copy_blocks` removed; the CLI is `--repo --blocks-dir --out` | dead code. The sanctioned copy was a plain `cp` under cov2d's no-objection (`copy-log.tsv`), and the mode's two mutation survivors tested code that never ran |

## test_ibucov_p.py

| change | why |
|---|---|
| the synthetic tune at the real scale (SCALE 1e-39), with an ill-conditioned C_T (κ ~ 1e11) and C_model_abs = 0.1 diag(C) | Grok MAJOR 1: at O(1e-3) an absolute-tolerance bug, a loose C-OF and the Cholesky tolerance could not be seen |
| `stops` checks the INVALID record (status, why, no readings, INVALID labels) instead of a raised `Stop` | follows `tune_core`'s new contract |
| new: `test_small_relative_miss_fails_C_OF` | Grok MAJOR 1: kills `tol-of-loose` and `relclose-abs` |
| new: `test_failed_tune_keeps_the_controls_that_ran` | Grok MINOR 4 |
| new: `test_a_grader_refusal_is_an_invalid_tune` | Grok MAJOR 2 |
| new: `test_t2a_split_against_an_independent_computation` | Grok MAJOR 1: kills `t2a-order` and `t2a-share-spread` |
| new: `test_t2a_matches_detects_by_rank` | Grok MAJOR 1: kills `t2a-match-skip-byrank` |
| new: `test_spread_chi2_uses_C_minus_C_model` | Grok MAJOR 1: kills `spread-no-cmodel` |
| `test_labels` checks the literal declared text | Grok MINOR 3; kills `approx-dropped` |
| `test_rel_close` adds a 1e-40 pair | Grok MAJOR 1 |
| `test_write_refuses_nonfinite_and_unserializable` replaces `test_finite_and_write` | `finite()` removed; NaN, `np.float64` inf and an object each give the C-FINITE STOP record |
| new: `test_fd_1b_mc_is_the_pinned_file`, `test_a_planted_fd_1b_mc_is_refused` | Grok MINOR 6; mutation run 2's `mc-not-pathchecked` survivor |
| the two copy-mode tests removed; the CLI tests call the new CLI | copy mode removed |

## mutants_ibucov_p.py

| change | why |
|---|---|
| 11 mutants added after the read (Cholesky tolerance, the catches, status, ASCII labels, `fd_1b_mc`, `write`) | cover the new code |
| 7 mutants removed (`copy-*` ×3, `finite-*` ×3, `write-allow-nonfinite`); `write-allow-nan` added | their code was removed; `allow_nan` is now the guard |
| the count: 49 at the read, + 11, − 7, + 1 = **54** | |
| the suite runs `Core Pieces Cli` in that order with `-f` | a killed mutant fails before the slow subprocess tests; run 2 took 73 min |
