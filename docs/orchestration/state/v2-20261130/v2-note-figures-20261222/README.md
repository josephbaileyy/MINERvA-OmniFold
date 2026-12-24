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
- **Hatched bins:** a filled bin with fewer than 100 simulated events is hatched, because its value is poorly determined. The counts are ens-build's, from the
  central's kinematics table (`v2-projection-20261222/run-139/bin-counts.json`, #2659). The list is `FEW` at the top of the script:

  | figure | hatched bins (simulated events) |
  |---|---|
  | `q3_excess_projection`, panel (a) | E_avail 0.2 to 0.4 GeV with q3 below 0.2 GeV/c (39); 0.4 to 0.8 with 0.2 to 0.4 (87); 0.8 to 1.5 with 0.6 to 0.8 (36) |
  | `MEFHC_5iter_pull_full`, left panel | pT 2.5 to 4.5 with p-parallel 6 to 7 GeV/c (29). It stays in the histogram, the mean and the spread |
  | the others | none |

  The script stops if a listed bin is blank in the readout.
- **The colour scale is set by the bins that are not hatched** (director-note, 2026-12-22). A hatched bin beyond it gets the end colour, and the colour bar is
  pointed on that side. The printed value stays exact.
- **They have been drawn on made-up numbers only.** Such figures are stamped MADE-UP NUMBERS, and none is kept here.
- **GENIE:** the mean of the five draws of the neutrino axis (analysis definition). The ten files are pinned in the script. They are in the copy home `gencmp-20261222T050823Z`.
- **The 2p2h numbers for the text** are written to `figures.json`, by director-note's rules of 2026-12-22, fixed before any version-2 number existed:
  - share closed: (GENIE with 2p2h − GENIE) / (ours − GENIE), each integrated over the three bins below 0.4 GeV;
  - smallest and largest excess: 100 × (ours / GENIE − 1) over the same bins;
  - largest remaining gap: the largest 100 × (ours / GENIE with 2p2h − 1) there, with its bin;
  - the [3, 100] GeV bin's part of our total.
  - `sentences_hold` is false, with the reason, unless ours is above GENIE in all three bins and the share is between 0 and 100%.
- **The uncertainties are ours alone.** Predictions carry none, and no χ² or significance is drawn.
