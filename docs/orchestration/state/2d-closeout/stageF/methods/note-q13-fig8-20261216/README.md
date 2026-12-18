# note-q13-fig8-20261216: Fig. modedecomp gains a ratio panel

Q13 (director-note's work order, 2026-12-16; labels B picked 2026-12-17; note-exec). The note's Fig. 8
(`fig:modedecomp`, sec5_xsec.tex) stacks GENIE 2.12.10's modes and the added Valencia MEC under the refined 3D
dσ/dE_avail points. Q13 adds a lower panel: the refined 3D result divided by GENIE (grey points) and by GENIE +
Valencia MEC (orange points), with a line at 1. Points only, no band: the refined 3D projections are released as
central values only (UPLOAD-MANIFEST.md, "3D projections"). The two series sit ±2.5 pt either side of the bin centre.
The upper panel is unchanged apart from its axis labels and the removed exposure stamp.

## Product (`figs/`, SHA256SUMS)

| file | what | printed |
|---|---|---|
| `mode_decomp_mec_eavail_central.pdf` (cfbbfd75) | upper panel 1.80 in, ratio panel 0.80 in, 3×3 legend; 6.5 × 3.885 in | 6.5 in |

`fig8_ratio_data.json` holds every plotted number: bins, refined 3D, GENIE CV, Valencia MEC, both ratios, and the
plotted y values (asserted equal to the computed ratios), plus the axis label the redraw replaced and the caption's
wording of its unit.

The inputs: the family4 pickles (`note-figstyle-20261113/runs/family4/pickles`), composed by
`note-figpass-20261119/tools/compose_family4.py` unchanged, and `re1/run2/f/new/f_redraw3d.log`, opened only at its
pinned sha256 d6a6fafb (check_sec4's Q2_LOG_SHA). No new computing: 0 node-h, no remote host.

## Recipe

`bash tools/run.sh <worktree>` writes `runs/CHECKS.txt`, ending `RUN :: PASS`.

- **Arm 0** is the installed recipe as committed (note-figlabels-20261129/tools/run_labels.sh :81-86):
  `capture_palette.py` over `compose_family4.py` on the pickles, then note-figround-20261121's `strip_stamp.py`
  (pikepdf 9.4.2, in `~/note-exec-tools/pdfedit`, as that script's header requires). It renders pixel-identical
  (300 dpi) to the file installed before Q13, 474e918b.
- **Arm 1** is `tools/make_fig8_ratio.py --labels B`. It runs compose_family4.py through runpy with
  `Figure.savefig` captured, removes the stamp text (asserted present exactly once), and reads the plotted arrays back
  from the figure: the refined 3D points from the "unfolded data" container (asserted at the log's bin centres), the
  GENIE CV as the bottoms of the "data − GENIE-CV" outline, and the MEC as the MEC-coloured bars outside any container
  (each asserted to start at the CV). The bin edges come from the log (the bars are drawn narrower than their bins).
  It runs twice, byte-equal.
- `tools/checks_q13.py values` re-reads the log with separate code: the six bins below 3 GeV; refined 3D, CV and MEC
  round to the log's modedecomp and mec tables; both plotted series equal the computed ratios bit for bit.
- `tools/checks_q13.py caption` checks the note's Fig. 8 caption carries "Lower panel: the refined 3D result divided
  by each prediction." and the replaced axis unit (`caption_unit`), and that the plotted values lie between 0.1 and 10
  in that unit. check_sec4_receipts.py's `_q8_fig8` (row S5R-41) binds the same two sentences, the record's figure
  sha and the installed figure, so the gates enforce them too.
- `note-q12-fig2-20261212/tools/checks_q12.py pdftext`: no two text spans intersect (31 spans).
- `note-fig910-20261211/tools/measure_caps.py`: every span, scripts included (the Q11 rule), at least 2.0 mm at 6.5
  and 7.0 in: min any 2.135 mm and 2.299 mm. The figure installed before Q13 fails this rule ("38", "2" and "avail"
  at 1.569 mm), so any redraw had to change its labels.

Environments: figvenv (python 3.11.2, matplotlib 3.10.8, the pickles' version); pdfedit (pikepdf 9.4.2, arm 0 only);
rtvenv (PyMuPDF, fontTools) for measurement.

## Decisions

- **Labels B** (director-note, 2026-12-17): plain 9.3 pt axis labels, "Cross section", "Available energy (GeV)" and
  "refined 3D / prediction", the Fig. 2 convention from Q12. Variant A (the original labels at 12 pt, the size text
  with scripts needs) repeated what Joseph objected to on Fig. 2. With no unit on the axis, the caption says it:
  "Upper panel: the cross section dσ/dE_avail in units of 10^-38 cm^2 per GeV per nucleon." The producer refuses
  unless the label it replaces is exactly `$d\sigma/dE_{\rm avail}$\n($10^{-38}$ cm$^2$/GeV/nucleon)`.
- **Orange denominator**: CV + mec_only, the tops of the plotted orange bars, the figure's own stacking
  (compare_mec_eavail.py :103-106). The log's "CV+MEC" column is mec_tot from a separate Default+CCMEC GENIE run
  (:58) and differs by 0.3–1% per bin, so the producer checks only the log's MEC column. The caption does not tie the
  orange series to the text's "about half": the dip closure with this denominator is 51.6% (checks_q13.py prints it),
  the log's mec_tot line says 52%.
- **Height and page count**: the note was 28 pp with the 3.575 in figure. Built with Fig. 8 at 3.735, 3.885 and
  4.085 in, it is 29 pp each time (Fig. 8 moves from p. 19 to p. 20; about eight lines of references reach p. 29).
  3.585 in (upper 1.60, ratio 0.70) keeps 28 pp, but its ratio-axis tick labels crowd. director-note's rule
  (2026-12-17): do not cramp the ratio panel to save the page; 29 pp is acceptable. So 1.80 + 0.80 in.

## Ratios

| E_avail (GeV) | 0–0.1 | 0.1–0.2 | 0.2–0.4 | 0.4–0.8 | 0.8–1.5 | 1.5–3 |
|---|---|---|---|---|---|---|
| refined 3D / GENIE | 1.080 | 1.355 | 1.178 | 0.997 | 0.992 | 1.096 |
| refined 3D / (GENIE + MEC) | 0.995 | 1.218 | 1.068 | 0.924 | 0.982 | 1.096 |

## Installed

`docs/analysis-note/make_figures.sh` installs cfbbfd75 last (`install_current_fig`, NFR = this record's figs/), the
474e918b line marked layered. check_sec4_receipts.py `Q8_FIG8_SHA` = cfbbfd75.
