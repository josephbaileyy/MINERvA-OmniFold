# note-q14b-fig1-20261218: Fig. control reads "Events / bin", dashed unity line

Q14b (director-note's Q14 work order, Fig. 1 part; deferred until round 12 landed; pulled forward by the director
2026-12-18; note-exec on omni-fleet). Base: main 2b12b4e2. Figure only: no note text changes.

## What changed
- `nd-unfolding/make_control_plots.py`: the spectrum panels' y label "Events (POT-scaled)" becomes "Events / bin", and the
  ratio panels' unity line `R.axhline(1.0, ...)` gets `ls="--"`. The bins are not width-divided, so "Events / bin" is
  exact; the caption already says both data and simulation are "normalized to the data exposure".
- `figs/control_plots.pdf` (a49b70b8, SHA256SUMS) is installed by make_figures.sh over round 12's 7977a8fa.

## Recipe and checks
`bash tools/run.sh <worktree>` writes `runs/CHECKS.txt`, ending `RUN :: PASS`. It runs the installed recipe
(note-q3units-20261128/tools/run_q3.sh :27-:30: capture_palette.py over palette_run.py over make_control_plots.py
`--from-arrays family1b/dumps/control_plots_ext_arrays.npz --extended-display --print-style`, then strip_stamp.py :46)
with figvenv (python 3.11.18, matplotlib 3.10.8) and pdfedit (pikepdf 9.4.2), SOURCE_DATE_EPOCH=0, threads 1. No new
computing: 0 node-h, no remote host.
- Arm 0, the producer at 2b12b4e2, reproduces the installed 7977a8fa byte for byte. That closes the "Open" item of
  note-fig1-ben-20261218 (its pin's provenance was the published Overleaf file).
- Arm 1, the edited producer, runs twice byte-equal and equals `figs/` and the installed file. The producer's other
  product (migration_resolution) is unchanged.
- `tools/checks_q14b.py` (PyMuPDF): the text layer differs from arm 0 only in the two y labels; same page size; five
  dashed horizontal paths in arm 1, none in arm 0; the producer carries both edits once.
  `runs/check-negative-arm0.txt`: the same checks with arm 0 in both places and the unedited producer: 3 FAILs.

## Measured, not changed (for director-note)
- The "1.58 mm scripts": the axis-label subscripts (T, ∥, avail, the 3 of q3) are 6.51 pt in the PDF (matplotlib
  mathtext's 0.7 x 9.3 pt), cap height ~1.57 mm printed at 6.5 in; the log-axis exponents are 5.81 pt (~1.40 mm). A bump
  means larger label fonts (layout change) or a mathtext patch, so it is not made.
- The ratio panels are fixed at 0.77-1.30 (`R.set_ylim`). Ratio maxima: pT 1.262, p_par 1.463 (the 40-60 GeV bin, whose
  ratio point is therefore not drawn), E_avail 1.291, q3 1.251, W 1.305 (half clipped). Unchanged here; raising the
  limit is director-note's call.
- The caption (sec2_datasets.tex:62) is inside Ben's frozen span (BEN_FREEZE_PINS, marker at :135), so the work order's
  error-bar sentence is not added here. Proposed for Joseph through director-note: "The statistical uncertainties of the
  data and the simulation are smaller than the markers; no systematic uncertainty is shown." (Data at most 0.80% per bin,
  simulation at most 0.41%: `derr` = sqrt(N) of the unweighted data histogram; the ratio band is MC stat only.)
