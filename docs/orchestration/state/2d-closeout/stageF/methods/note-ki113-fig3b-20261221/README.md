# note-ki113-fig3b-20261221: Fig. runperiod-steps panel (b) with the KI-113-fixed bars

Requested by the director on 2026-12-21, after #2484 (KNOWN_ISSUES 113 items 2/4) merged at
8049025a62040d8d6c0385bd92009ce1c81bf777. It is an accuracy correction under the standing OK
(DIR-RULING-NOTE-ACCURACY-STANDING-OK-1219), so it goes in the round digest with before and after.

## What changes

In panel (b) of `fig:runperiod-steps` (`sec3_strategy.tex`), the after-unfolding error bars are now
`item2_rpd.json` `readings.sigma_fixed`. That is RPD R1's sigma_X rebuilt from the KI-113-fixed replicas:
`setA-completeness-20261212/rebuild/out-20261221/item2_rpd.json`, sha256 6c853bb4…, produced by `item2_rpd.py`.
Before this change the bars were `fd_rpd.json` R1 sigma.

Nothing else moves. The points are still `fd_rpd.json` R1 t_X. Panel (a) and the before-unfolding points and bars are
unchanged. `runs/CHECKS.txt` gives the per-playlist bars before and after. They change by a factor between 0.8839 (1C)
and 1.1150 (1P).

## Printed text

No printed sentence changes. Each sentence that rests on these bars:

- **Caption, `sec3_strategy.tex`:** "after the five-observable unfolding (bootstrap and simulation-truth uncertainties)".
  It still holds: sigma_fixed = sqrt(SD_k(t_X,k)^2 + tn_X) (`item2_rpd.py:77`), with the same t_noise term (`:75`).
  Guard row B3-5 now binds those lines and the new `us =` line.
- **Caption:** "persists at similar magnitude after unfolding" and "largest in the middle run periods (1G–1M)".
  These read t_X only, which is unchanged.
- **Records document, `records_r11_trim.tex`:** "consistent with zero in the early playlists". It holds against the
  new bars. The largest early |t_X|/sigma_fixed is 1.43 (1D), against the bound of 2. `_rpd_playlists` now checks
  both R1's sigma and sigma_fixed. A planted mutant (1C at t = 0.019: inside 2 R1 sigma, outside 2 sigma_fixed) shows
  the new check fires.
- **Not covered here: Sec. 3.3's printed `rpd-s0` ± `rpd-s0-sigma`.** That is the stage-0 sigma, not item 2's output.
  KI-113 item 5 covers it (DIR-RULING-KI113-ITEM5-1221).

## Recipe

`bash tools/run.sh <worktree>`. It is local, uses 0 node-h and contacts no remote host. It runs
`tools/make_fig3b_ki113.py` twice; the two outputs must be byte-equal. It then compares `fig5_values.json` with
`note-q11a-panels-20261212`'s. Every leaf must be equal except:
- `unfolded_sigma_pct`, which must be exactly 100 × sigma_fixed;
- `code_sha256`;
- the added `inputs_sha256.item2_rpd`.

The script also runs `checks_q11a.py pdftext`. `make_fig3b_ki113.py` is `make_fig3_col.py` with:
- the item2 pin;
- two checks: item2's t equals R1 t, and its sigma_produced equals R1 sigma, both to rtol 1e-9
  (KI113-ITEM2-REPRO-TOL-1221);
- the `us =` line;
- the import path of `collision_check.py`.

Installed by `make_figures.sh`, layered after `note-q11a-panels-20261212`. `check_sec4_receipts.py` pins FIG5_DIR,
FIG5_VALUES_SHA and FIG5_PDF_SHA to this record.
