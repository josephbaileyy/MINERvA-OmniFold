# The note's version-2 figures, other than the four-way one

Drawn by `nd-unfolding/v2_note_figures.py` (limitation-resolver, 2026-12-22). Tests: `nd-unfolding/tests/test_v2_note_figures.py`.

## Ready now: `muon_separate_2d.pdf` (Appendix D)

- **sha256:** `88111e6cbcf6131e7b20a4a15d4b159a37e77de4e500658126e5ed58e6848357`
- **What it shows:** our separate 2D result, summed to pT and to p-parallel, on our own pT edges. Bars are its covariance summed the same way: the replica covariance with the run-period term, and without the prior-shape term. The lower panels show the same uncertainty in percent.
- **Input:** `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/g2r/re2shapes/run2/g2r/outA/cov2d_Q_205.npz`, sha256 `ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295`, which holds the result (`x`), its bins (`cells`) and the covariance (`Q`). The plotted numbers are in `muon_separate_2d.json`.
- **This is not a projected number,** so it does not wait for the first-number GO.
- **To redraw it:** `python3 nd-unfolding/v2_note_figures.py separate2d --out DIR`. If the covariance changes, change the path and sha256 in `Q2D` at the top of the script.

## Waiting for the first-number GO: the other five

`python3 nd-unfolding/v2_note_figures.py projected --readout DIR --genie DIR --out DIR`

| file | from |
|---|---|
| `MEFHC_5iter_xsec_proj_legend`, `_pt`, `_pz` | the readout, MINERvA's result with its covariance, and its own Tune v1 prediction |
| `MEFHC_5iter_pull_full` | the readout |
| `q3_excess_projection` | the readout |
| `paper_fig2_joint` | the readout |
| `mode_decomp_mec_eavail_central` | the readout, and GENIE 2.12.10 at 139.57 MeV with and without Valencia 2p2h |

- **It computes no projection.** Our values and uncertainties are read from ens-build's readout, and a readout is refused if its controls did not pass, its projection file changed afterwards, its comparison was made from another projection, or its definition is not 139.
- **They have been drawn on made-up numbers only.** Such figures are stamped MADE-UP NUMBERS, and none is kept here.
- **GENIE:** the mean of the five draws of the neutrino axis (analysis definition). The ten files are pinned in the script. They are in the copy home `gencmp-20261222T050823Z`.
- **The 2p2h numbers for the text** are written to `figures.json`, by director-note's rules of 2026-12-22, fixed before any version-2 number existed:
  - share closed: (GENIE with 2p2h − GENIE) / (ours − GENIE), each integrated over the three bins below 0.4 GeV;
  - smallest and largest excess: 100 × (ours / GENIE − 1) over the same bins;
  - largest remaining gap: the largest 100 × (ours / GENIE with 2p2h − 1) there, with its bin;
  - the [3, 100] GeV bin's part of our total.
  - `sentences_hold` is false, with the reason, unless ours is above GENIE in all three bins and the share is between 0 and 100%.
- **The uncertainties are ours alone.** Predictions carry none, and no χ² or significance is drawn.
