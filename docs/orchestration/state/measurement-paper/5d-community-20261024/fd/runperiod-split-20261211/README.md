# Fig. 10 by run-period group: a descriptive approximation (2026-12-11)

**By** limitation-resolver, under the director's ruling of 2026-12-11 on an outside reviewer's run-period-split
suggestion. The ruling's v1 item: "commit item 4 as a receipt, labelled a descriptive approximation from the
pre-vf 5B unfolds". 0 node-h; local only.

**CITABLE FOR:** the approximate per-period residuals below and their signs, as computed from the two pinned files.

**NOT CITABLE FOR:**
- a per-period cross section;
- a significance;
- the vf result's own periods;
- note wording. The director rules that Fig. 10's sentence is a full-sample, central-value statement, and that it
  holds for the full sample. Any qualifying wording is note text, for director-note to decide.

## What it computes

Fig. 10 (`fig:sixteen-cell-generator-residuals`) plots r_i = (g_i − f_i)/f_i for each generator prediction g against
the full-sample unfolded cell integral f. 5B's period readout gives each period X's offset g_X,i in the double-ratio
sense: the period's (e) unfold over its own MC truth, relative to the exposure-weighted whole. For a flux-matched
prediction, the period's residual is then approximately

    r_X,i = (1 + r_i) / (1 + g_X,i) − 1.

The periods are 5B's: PA = 1A–1F, PB = {1G, 1L, 1M}, PC = 1N–1P. Their exposure shares are 0.533, 0.295 and 0.172.
The cells are the 8 high-p_T cells, R08–R15.

## Inputs (sha256-pinned in the script, which refuses any other bytes)

| file | sha256 |
|---|---|
| `fd/readout/fd_ct_5b_periods.json` (5B, 2026-10-30; `g_vs_5A.periods.<X>.g_5b`) | `a5b17895b1189543d773e94717e14cd9b1409535e366c96788f94bf6f40759db` |
| `2d-closeout/stageF/methods/note-vffigs-20261126/runs/genresidual/vf1/out/fived16_genresidual_values.json` | `bb901af8109066f21c806992f9d32638db418c0ace42badd5d6f183257ed0176` |

The printed `figures/fived16_genresidual.pdf` (`5acb1a61…`) is the note-figlabels-20261129 relabel of the vf1 output.
Its arm 0 is vf1's pdf `4400bd70…` (`note-figlabels-20261129/runs/arm0-final.sha256`), and the relabel changed
labels only. So vf1's values file holds the printed values.

## Result (`run/fig10-by-period.txt`)

- **Full sample:** every hydrocarbon prediction (GENIE 2.12.10, GENIE + Valencia MEC, MINERvA Tune v1) is below the
  data in every high-p_T cell, as Fig. 10 prints.
- **PA and PC:** the same.
- **PB:** MINERvA Tune v1 stays below data in every cell. GENIE and GENIE + MEC each flip marginally above data in some
  cells. Four residuals in all, each ≤ 0.06 of the reported per-cell σ:

| series | period | cell | residual | / σ_reported |
|---|---|---|---:|---:|
| GENIE | PB | R11 | +0.38% | +0.027 |
| GENIE + MEC | PB | R11 | +0.43% | +0.030 |
| GENIE + MEC | PB | R13 | +0.71% | +0.060 |
| GENIE + MEC | PB | R15 | +0.28% | +0.032 |

**Caveat:** 5B's unfolds are the 2026-10-30 zero-loop (e) unfolds, from before vf, and r is from the vf-with-E readout.
The approximation assumes the period offsets carry over between the two.

**v2:** the director ruled that per-group Fig. 10 and per-group Fig. 8 become readouts of the v2 ensemble's run-period
class (`ensemble-20261207/ENSEMBLE-DECLARATION.md:172,217`). They ride on that class's schedule, inside the post-v2
readout package with the Fig. 8 band.

## Files

- `fig10_by_period.py`: the computation. It refuses any input whose bytes differ from the pins, and a symlinked input.
- `test_fig10_by_period.py`: 13 tests. They cover the algebra, the real pinned inputs (the full-sample column equals
  Fig. 10's values, and the four PB flips are exactly those in the table), and the refusals. The receipt is `tests.txt`.
- `run/fig10-by-period.txt`: the output, from `fig10_by_period.py --root <repo> --out run`. Only the text render is
  committed: a JSON of metric values would enter the results index that the note prints, and this approximation is not
  a result.
