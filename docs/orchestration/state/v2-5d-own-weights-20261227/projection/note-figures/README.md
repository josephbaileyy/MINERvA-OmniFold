# The note's projected figures, new covariance, with the scaling: the main result: PRELIMINARY (2026-12-27)

Drawn by `nd-unfolding/v2_note_figures.py projected` (sha256 809847e4506712632799e7cd56d52c3b68a131b59571fcc1197a861efe2f3601) from this set's committed readout, the ten rebuilt GENIE files
at their pins and the list of outlined bins. The other set is in `../../without-scaling/projection/note-figures/`.

    v2_note_figures.py projected --readout docs/orchestration/state/v2-5d-own-weights-20261227/projection --genie /home/agent/ibu-chi-data/gencmp139-refs/refs/rebuilt --outline marks.json --out NEW

`marks.json` is `docs/orchestration/state/v2-20261130/model-bias-cover-20261224/marks.json` (tier3-design's, sha256 f0c7ed77e5b7ae9c061ea83668e87a1ba2d12f872fb9b6a0b9f9b0de9db47a92).
It names the bins whose error is more than twice the reported uncertainty with NuWro and with the GiBUU hybrid as the truth.

**Without GENIE's ten event files,** which aren't in the repository: give `figures.json.txt` of this folder as `--genie`. The program then takes GENIE's binned numbers from it (`two_p_two_h`), and refuses if it was drawn from another readout. On 28 December 2026 this gave every PDF and PNG file here, and below `../../without-scaling/`, byte for byte.

| Figure | Files | Looked at |
|---|---|---|
| Difference from MINERvA in the 205 bins | `MEFHC_5iter_pull_full.pdf` | every bin is drawn, the hatched one too |
| pT and p∥ spectra | `MEFHC_5iter_xsec_proj_pt.pdf`, `_pz.pdf`, `_legend.pdf` | both sets of points can be told apart |
| Available energy with 2p2h | `mode_decomp_mec_eavail_central.pdf` | the axis ends at 3 GeV, as before |
| Available energy and W | `paper_fig2_joint.pdf` | all 42 cells have a value and an uncertainty; three are outlined (W 3 to 100 GeV, available energy below 0.4 GeV) |
| Available energy and q3 | `q3_excess_projection.pdf` | the numbers can be read; one bin is outlined (available energy 0.1 to 0.2 GeV, q3 1.2 to 2 GeV/c) |

`figures.json.txt` is the program's `figures.json`, byte for byte: the drawn numbers and the sha256 of every input. The ten GENIE files it names aren't in the repository.
The drawn central values are the same in both sets; only our uncertainties differ. ens-build looked at every figure as an image.
