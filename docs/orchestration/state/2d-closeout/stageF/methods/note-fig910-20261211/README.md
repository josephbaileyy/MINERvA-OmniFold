# note-fig910-20261211: Figs. 9 and 10 merged into one sixteen-cell figure (Q10)

**Request.** Joseph's go of 2026-12-11, via director-note (Q10): install FIG-910 variant B2 into the note. It replaces
Fig. fived16-headline (the sixteen cell integrals) and Fig. sixteen-cell-generator-residuals (the generators' fractional
differences) with one full-width figure on a shared cell axis. Presentation only: no new number. Local, 0 node-h, no
remote host contacted.

**The figure.** `figs/fived16_combined.pdf` (sha256 d5054dba92ebb851a9f7bc9190010bc2cdf2d2afbba1bd9be254582c0cdb682b),
installed by `make_figures.sh` as `docs/analysis-note/figures/fived16_combined.pdf`.
- (a) The sixteen unfolded integrals f_i, with bars sqrt(V(5D)_ii), on the installed headline's log axis (2.5–65).
  The smallest (R07, 3.21) and the two largest (R04, 49.0; R14, 49.6) are labeled.
- (b) Per cell, (g_i − f_i)/f_i for the five predictions of tab:fived16-gen: filled markers on hydrocarbon (GENIE,
  GENIE + MEC, MINERvA Tune v1), open on carbon (NuWro, GiBUU; GiBUU on R00–R03 and R08–R11 only), over grey bands
  ±sqrt(V(5D)_ii)/f_i ("Propagated measurement uncertainty").
- Above (a), each muon quadrant's pT and p∥ range; below (b), the cells' E_avail, q3 and W ranges once.
- 7.0 × 5.805 in (`size_in` of the values file), PRD's full width.

**Producer.** `tools/make_fig_fived16_combined.py`, FIG-910's draft producer (`~/director-tools/hub/drafts/fig910-20261211/`,
variant B2) cut to B2 alone. Its inputs and checks are the two retired producers' own
(`note-vffigs-20261126/tools/make_fig_fived16_headline.py` and `make_fig_fived16_genresidual.py`, relabelled by
note-figlabels-20261129):
- the V_F data product (pin 1a37b082), the V_F with-arm readout (7034a08e) and the V_F gdefs (6c202b08b5d9ed0b), the
  prefixes `make_values_fived16.py` READOUTS pins, and `docs/analysis-note/values_fived16.tex`;
- before drawing: sqrt(diag) equals the record's relative sigma times f; each readout's f equals the data product's
  and its own g/f − 1 equals (g − f)/f; the printed per-cell (g − f)/f and carbon chi2 equal values_fived16.tex;
  GiBUU's cells are exactly those below p∥ = h2-mid-pz, which are R00–R03 and R08–R11; the three labeled integrals equal
  f-R04, f-R07 and f-R14 and are the two largest and the smallest;
- after drawing: every plotted point, bar and band is read back from its artist and asserted equal (identity check);
  the open markers are exactly the carbon series; every capital is at least 2 mm tall at the printed 7.0 in by its
  font's cap height; the legend lies inside the canvas; no two neighbouring cut values touch; the y and row labels
  clear the ticks and the cut values; the 3.21 callout ends left of R07's point.

**B2 as approved, and the one change.** director-note approved B2 (`fig910_B2.pdf`, 8d3abd6e…). The tracked producer
reproduced it byte for byte before the change. Then rewrite-helper's REVTeX test build (2026-12-11) set the rule that
every capital be at least 2 mm at the printed PRD width, measured by its `measure_fig_text.py`. B2 measured 1.569 mm:
its 8 pt labels with math are set in Computer Modern (cap ratio 0.683, 1.93 mm), and the rotated y labels' superscripts
read as main text (1.57 mm). So text with math is 8.5 pt (2.05 mm); plain DejaVu Serif text stays 8 pt (cap ratio 0.729,
2.06 mm); and both y labels are horizontal in the left margin, as the cell-definition rows are. director-note approved
the result, d5054dba, on 2026-12-11. Nothing else changed.

**Checks** (`tools/run.sh <worktree>`; output `runs/CHECKS.txt`, RUN :: PASS):
- two runs (env -i, empty HOME and MPLCONFIGDIR, BLAS threads 1; python 3.11.2, matplotlib 3.10.8, numpy 2.4.6) give
  byte-equal PDFs and values files;
- (b)'s bands and residuals equal the retired `note-vffigs-20261126/figs/fived16_genresidual_values.json` (bb901af8),
  the file check_sec4 pinned, exactly, key for key. So check_sec4's generator-margin rows move to the new values file
  unchanged in result;
- the values file's `pdf_sha256` is the PDF's;
- capitals (`tools/measure_caps.py`): rewrite-helper's `measure_fig_text.py` (copied here, sha256 50cdc814…) with its
  `spans()` and cap-height method unchanged, at scale = printed / natural width = 1.000. Smallest main capital 2.048 mm
  (cmmi10 at 8.5 pt), so CAPS-MAIN :: PASS. The only spans under 2 mm are sub- and superscripts (T, avail, 3, i, 40, 2),
  at 1.434 mm.

**In the note** (`sec5_xsec.tex`). One figure environment where Fig. fived16-headline was, at `\textwidth`: 6.5 in in
the article build, which director-note ruled on 2026-12-11 (the 2 mm rule is APS's, at PRD's 7.0 in, where the figure
prints at natural size). The merged caption is director-note's wording of 2026-12-11. Both labels stay on the figure
through `\paneltag` (preamble.tex), so `\ref{fig:fived16-headline}` prints "9(a)" and
`\ref{fig:sixteen-cell-generator-residuals}` prints "9(b)", in the note and in the records build.

**Retired.** The five active install lines of `fived16_headline.pdf` and `fived16_genresidual.pdf` in `make_figures.sh` are
commented out with a retirement note. The two files stay in `docs/analysis-note/figures/`, unused by any build, because
records cite them by path:
- `fd/runperiod-split-20261211/README.md:35` (the printed `figures/fived16_genresidual.pdf`, 5acb1a61…);
- `docs/analysis-note/history-cuts/sec5-20261208/sec5-old.tex.txt:124`;
- `fd/receipts-vf/decl/map-codex.txt`, `fd/receipts-vf/note-pr1378/reads/codex-mech-r1/run.txt` and `gemini-r2/out.txt`;
- `fd/receipts-ibub/rm-ibub-20261123/inventory.txt` and `session.out.txt` (a NERSC deploy listing).

**check_sec4.** GENRESID_REL/SHA move to `figs/fived16_combined_values.json`. Rows S5R-44 (the labeled values), S5R-45
(filled hydrocarbon and open carbon markers; GiBUU's eight cells) and S5R-46 (the bands are the diagonal alone and give
no calibrated significance) bind the caption to this values file and to the figure as installed. The C-PUBLISH
manifest is rebuilt: f-R04's caption site is +1 in each of fived16:nopl:g and fived16:with:g (2517 → 2519), and
items.tsv's two literal sites of the old fived16-headline caption move to the merged caption's opening.
