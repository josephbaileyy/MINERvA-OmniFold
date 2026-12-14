# note-q12-fig2-20261212: Fig. bkg-residual-note on the final estimator, joint cells to an appendix figure

Q12 (Joseph's design, director-note's work order, 2026-12-12; note-exec). The note's Fig. 2
(`fig:bkg-residual-note`) used to compare the deterministic purity control with the low-capacity refinement control.
Joseph's condition: if a committed closure exists for the final, high-capacity estimator on the same layout, show
that instead. It does. `s5e/cand/assess_receipt.json` (84266e30), `points.nominal`, is s5e candidate R on 40 fresh
background-inclusive experiments at nominal truth. R is the s5n family N (the low-capacity arm) with the refinement at
400 trees / 31 leaves (OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md :52, :75-79), the note's
`\estMultiD{}`. It uses the same 153 functionals in the same order as the two installed arms (asserted).

## Products (`figs/`, SHA256SUMS)

| file | what | printed |
|---|---|---|
| `paper_fig_bkg_residual.pdf` | main text: the 42 (E_avail, W) cells as two heatmaps on one colour scale, (a) "Binned purity subtraction" (deterministic purity control, 9) and (b) "Negative-weight subtraction" (`\estMultiD{}`, 40); every axis label and the colour-bar label at the 9 pt panel-title size | 6.5 in |
| `paper_fig_bkg_residual_cells.pdf` | App. B (`fig:bkg-residual-cells`): the 109 joint cells and the total, one row per p_T bin, three arms (purity 9, `\estLowCap{}` 60, `\estMultiD{}` 40); a refinement marker is filled where \|t\| > 3.6 | 6.5 in |

The inputs are three committed receipts, each opened only at its pinned sha256 (m3_common.INPUTS):
`s5c/d1/d1_summary.json` f5c802e3 (`groups.split_F2`), `s5n/stage1/dev_receipt.json` 1ef4096c (`grid.C3_nominal`),
`s5e/cand/assess_receipt.json` 84266e30 (`points.nominal`). The J decoding uses `s5c/contract.json` d54fd7c9 (jgrid).
No new computing: 0 node-h, no remote host.

## Recipe

`bash tools/run.sh <worktree>` writes `runs/CHECKS.txt`, ending `RUN :: PASS`.

- **Arm 0** is the installed recipe as committed: note-figlabels-20261129/tools/run_labels.sh :103-106,
  `capture_palette.py` over `note-figredraw-20261123/tools/fig_m3_background.py --variant P`. It renders
  pixel-identical (300 dpi) to the file installed before Q12, 11ce6129. That file was made with Matplotlib 3.10.1 in
  laptop miniconda; this VM uses figvenv with 3.10.8, so the bytes differ.
- **Arm 1** is `tools/make_fig2_final.py`. It is derived from fig_m3_background.py, imports its `m3_common.py` and
  `jgrid.py` unchanged, and runs twice, byte-equal.
- `tools/checks_q12.py values` re-reads the three receipts with separate code. Every heatmap value and strip point is
  equal bit for bit. The final arm's bold cells are exactly its \|t\| > 3.6 cells, and there are none. Each refinement
  marker is filled exactly when its \|t\| > 3.6: 60 for the low-capacity arm, 0 for the final.
- Fig. 2's panel letters follow Q11's rule. `make_fig2_final.py letters()` refuses unless each letter lies in its own
  panel's column, is nearer its own heatmap than the other heatmap or the colour bar, and overlaps no other text.
  The result is printed in CHECKS.txt.
- `checks_q12.py pdftext` finds no two text spans of either PDF intersecting.
- `note-fig910-20261211/tools/measure_caps.py` shows every capital at least 2.0 mm at 6.5 and 7.0 in.
- Text sizes follow note-q11a-panels-20261212's floor: 8 pt plain, 8.5 pt mathtext, 12 pt for text with scripts.
  The one exception is Fig. 2's axis and colour-bar labels, drawn at 9 pt, the panel-title size (director-note,
  2026-12-12: at 12 pt they dominated the figure). The y label is "Available energy (GeV), bin edges". With no
  subscript, no glyph is drawn smaller than 8 pt. (As $E_{\rm avail}$ at 9 pt, the subscript measured 1.52 mm.)
  The caption still defines the $(E_{\rm avail},W)$ plane.
- run.sh counts every span, scripts included (the Q11 rule): it fails unless measure_caps's "min any" is at
  least 2.0 mm for both PDFs at 6.5 and 7.0 in. The 87d9553d figure (min any 1.518 mm) is rejected.

Environment: figvenv (python 3.11.2, matplotlib 3.10.8, numpy 2.4.6). The recipe imports scipy through
nd-unfolding/s5c_coverage.py → s5c_samplesize.py (beta and binom; nothing drawn), so scipy 1.17.1 was added to figvenv
for Q12. Measurement uses rtvenv (PyMuPDF, fontTools).

## Numbers (`fig2_numbers.json`)

- Final estimator: largest \|residual\| 0.0915% over the 42 (E_avail, W) cells and 0.0976% over the J cells; total
  0.020%; no functional with \|t\| > 3.6. Over all 153 the receipt gives max \|t\| 2.69.
- Low-capacity control: J max 1.004%.

check_sec4_receipts.py binds Sec. 3.2's printed 0.09, 0.10 and 2.7 to the receipt at 84266e30 (`s5e_nominal()`).
The low-capacity 0.11–0.24% (VL151) now prints in App. B.

## Not claimed

The final estimator's overall s5e verdict is A_FAIL, on A3 numerical stability on data. Its sixteen-cell rerun is
App. A's `sec:higher-dimensional-calibration`. These figures show the nominal closure only.

## App. B withdrawn 12-13 (one-appendix structure)

Q12b (Joseph via director-note's work order, 2026-12-13; note-exec). Ben's restructure leaves the note with one
appendix. Joseph asked "is there any reason for us to even mention it?" about the low-capacity refinement control, and
the answer was no: after Q12 it has no visible role. So App. B (`app_bkg_closure.tex`, `app:bkg-closure`) and its
figure `fig:bkg-residual-cells` left the note, along with every note mention of `\estLowCap{}`:

- Sec. 3.2's joint-cell sentence;
- the Fig. 2 caption's pointer;
- the estimator list's sentence (Sec. 3, "Three further estimators").

What stays:
- This record keeps `figs/paper_fig_bkg_residual_cells.pdf` (b104a01e) and its producer, unchanged. tools/run.sh
  still draws and checks both PDFs.
- Fig. 2 (`paper_fig_bkg_residual.pdf`, 588a9eb2) is unchanged in the note.
- The low-capacity values (VL151: the 0.11%–0.24% highest-W range and the 1.0% joint maximum) are still checked in
  check_sec4_receipts.py, now against their verbatim records copy in `records_r11_trim.tex`.
