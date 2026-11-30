# Fig. 5 (fig:runperiod-steps), the approved redesign (2026-11-28)

**By** the limitation-resolver lane. This is the redesign Joseph approved on 2026-11-28, relayed by rewrite-helper and the director: Design R with the unanchored Codex session's changes, its render tweaks, and Joseph's colours. Every number is from committed records. The figure's caption and the §3.2 and §5.2 text are journal-editor's batch, which merges this branch and binds the values below.

## The figure

`docs/analysis-note/figures/runperiod_steps.pdf` (sha256 `21ae56bb225d315cb14d0b06c00eda2c8115dc823ed664231793c15c70d7b4ad`), installed by `make_figures.sh` from [`figs/`](figs/). The superseded note-figscales line gets a `layered (2026-11-28)` comment.

- **Left:** middle (1G–1M) over early (1A–1F), reconstructed. It shows G4's per-bin `reco_ratio` with data statistical bars and bin-width bars. Two dashed segments mark the levels q(1.5–8) and q(8–15) that define the step. They are computed exactly by G4's ratio() form on `work_proxy.npz`, and their ratio reproduces G4's printed 5.99% to 1e-9. The windows are filled #F0F0F0 (1.5–8) and #DCDCDC (8–15).
- **Right:** for each playlist, the step against the early group:
  - before unfolding: filled markers, note_palette `reco_data`, data statistical bars;
  - after the five-observable unfolding: t_X from `fd_rpd.json` R1, open markers in note_palette `this_work` (#c0392b), bars included, bootstrap standard deviations.
  The markers are offset horizontally by ±0.12. Thin separators mark the groups, under the headings Early, Middle and Late.
- The step's definition, $s = q(8\text{–}15)/q(1.5\text{–}8) - 1$, is printed above the right panel.

## The per-playlist reconstructed steps ([`fig5_values.json`](fig5_values.json))

**Definition.** For a playlist Y and a p∥ window R, a_Y(R) = Σ_R (D − B) / Σ_R S, summed over p_T. D is the data count; S and B are the signal and background simulation scaled to Y's data POT (`proxy_hists_meta.json`). L = [1.5, 8) and H = [8, 15) GeV/c, on the 16-bin analysis grid of `work_proxy.npz`.

**Reference: the same form as t_X** (`FD-RPD-DECLARATION.md:405-421`). A*_X(R) = Σ_Y e_Y a_Y(R) / Σ_Y e_Y over the early playlists, leaving X out when X is early, with e = `fd_rpd.json` `exposure_share`. Then s_X = [a_X(H)/A*(H)] / [a_X(L)/A*(L)] − 1. σ is first order, treating every a as independent (data Poisson, MC sum of squared weights). The reconstructed and unfolded steps therefore compare like for like, as both reviewers asked.

**Against the pooled-yield form.** The pooled-yield form is G4's ratio(), with the reference taken as the summed yields of the early playlists without X. The two forms differ by at most **0.0029 percentage points** (≤ 0.003; the producer checks ≤ 0.01).

| playlist | reconstructed s (%), same reference | pooled-yield s (%) | difference | unfolded t_X (%) |
|---|---:|---:|---:|---:|
| 1A | +0.06 ± 0.67 | +0.066 | -0.0029 | +0.45 ± 0.68 |
| 1B | +0.69 ± 1.34 | +0.695 | -0.0029 | -0.28 ± 1.33 |
| 1C | +0.40 ± 0.92 | +0.400 | -0.0027 | +0.05 ± 1.03 |
| 1D | -0.10 ± 0.56 | -0.101 | -0.0028 | -0.85 ± 0.54 |
| 1E | -0.78 ± 0.63 | -0.772 | -0.0029 | -0.32 ± 0.83 |
| 1F | +0.37 ± 0.55 | +0.367 | +0.0011 | +0.75 ± 0.71 |
| 1G | +3.82 ± 0.57 | +3.827 | -0.0026 | +3.96 ± 0.60 |
| 1L | +6.23 ± 1.73 | +6.235 | -0.0027 | +7.41 ± 1.42 |
| 1M | +7.94 ± 0.56 | +7.944 | -0.0027 | +8.77 ± 0.75 |
| 1N | +1.01 ± 0.62 | +1.009 | -0.0025 | +2.30 ± 0.65 |
| 1O | +1.30 ± 1.12 | +1.304 | -0.0025 | +2.20 ± 1.28 |
| 1P | +1.76 ± 0.93 | +1.765 | -0.0026 | +2.37 ± 1.08 |

## Run and checks

`bash tools/run_fig5.sh <W> <FR>` runs `tools/make_fig5_rfinal.py` under figenv `mpl3108` (Python 3.12.2, matplotlib 3.10.8), with SOURCE_DATE_EPOCH=0 and threads 1. It is laptop only, 0 node-h. Two independent runs gave byte-identical `runperiod_steps.pdf`, `fig5_values.json` and `checks.txt`.

The checks are in [`runs/CHECKS.txt`](runs/CHECKS.txt), CHECKS :: PASS. The producer refuses to write if any fails:
- every input is pinned by sha256;
- G4's printed middle step is reproduced;
- the same-reference and pooled-yield forms agree;
- **palette:** the after-unfolding markers and bars equal note_palette `this_work`; the before-unfolding and left-panel points equal `reco_data`; the two window fills are distinct and neither is `mc_background`;
- **collisions** ([`tools/collision_check.py`](tools/collision_check.py), on the drawn canvas at 220 dpi): every text against every marker, every line and bar segment, and every other text. 0 collisions;
- the legend and every text lie inside the 6.5 in canvas (the PDF is saved at the canvas, not cropped), and the PDF page is 468 pt wide;
- **fonts:** CID TrueType only, no sans.

## Inputs (sha256)

- `runperiod_values`: `f63074b1d8af178f6a1b14b48f5fb23ea42610e0a75c2c07d8b59b5e93ce0386`
- `work_proxy`: `42ce788bb28919c098041f14b5a4fb8b22aca06aa7f962ca38dd398149f23621`
- `proxy_meta`: `a71186e1c950f2059a1364ec61e3af4ebdf1bd74205f9cf7e0119862a351b9dd`
- `fd_rpd`: `c0b06cfd2d11d99fc9226d054e68b951231f5d02e81ea3abc80cf7f89b624658`

## Limits

- The reconstructed steps carry data statistical and MC-weight uncertainties only. The unfolded t_X carry RPD's bootstrap and MC-truth variance.
- The reconstructed and unfolded values share data, and no record gives their covariance, so the figure does not support a statistical comparison between the two.
- The step compares two finite windows; it does not locate a break at exactly 8 GeV/c.
- The cause of the step is unidentified, and these data cannot establish which period, if any, is right.
<!-- absence-ok: scoping statements about what the figure supports (no covariance between the two levels is defined in the records); not a claim that a result does not exist -->
