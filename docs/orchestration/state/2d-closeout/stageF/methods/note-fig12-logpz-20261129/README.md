# Fig. 12 (fig:negweight-ratio, negweight_ratio_2d.pdf): log p∥, cropped p_T, grey blanked cells, the outlier outlined (2026-11-29)

**By** the limitation-resolver lane, on Joseph's design (relayed by the director): a log p∥ axis, p_T shown to
2.5 GeV/c, the cells the producer blanks drawn light grey, and the most extreme bin outlined in white with its value
printed beneath the axes (candidate A). The director bound every script by sha256 before it ran. The ratio map is
unchanged.

## What the figure shows now

- p∥ on a logarithmic axis, with ticks at 2, 3, 5, 10, 20, 40 and 60 GeV/c. A tick at 1.5 would meet the p_T "0.0" at the
  corner.
- p_T from 0 to 2.5 GeV/c. The 2.5–4.5 GeV/c row lies wholly below the purity floor (below), so no drawn ratio leaves the
  figure.
- **Grey:** the cells the producer blanks, purity cross section at most 10⁻³ of its maximum (the rule in
  plot_negweight_ratio.py since the figure began). A blanked cell no longer looks like a ratio of 1.
- **The outlier:** the bin farthest from 1 (p_T 0–0.07, p∥ 1.5–2.0 GeV/c, ratio 0.873951) is outlined in white. The outline
  is a 2.6 pt line clipped to the cell, so 1.3 pt shows, all inside the cell. "outlined: −12.6%" is printed beneath the
  axes at their left edge, under that corner bin. The value is computed from the plotted array and equals values.tex's
  \nwWorstBin (−12.6), which Table 7 prints.
- The ±2% diverging scale (TwoSlopeNorm, 0.98–1.02), its extend arrows and the colour-bar label are unchanged.

## The cells, against the 2D measurement's reported set ([runs/mask-vs-reported.txt](runs/mask-vs-reported.txt))

Reported set: TotalCovariance diag > 0 in cov_ptpl_minerva_inclusive_6GeV.root (6c6dce72), the rule of
compare_to_paper_fullcov.py. Cells by [p_T bin, p∥ bin] on the 14×16 grid (gid = (ptbin−1)·16 + (pzbin−1)).

| | cells |
|---|---|
| grid | 224 |
| reported (diag > 0) | 205 |
| kept by the floor, drawn coloured | 178 |
| blanked by the floor, drawn grey | 46 = 19 not reported + 27 reported with purity below 10⁻³ × max |
| kept by the floor but not reported | 0 |

- The 27 reported cells below the floor lie at the low-p_T, high-p∥ edge, in the p∥ 40–60 column, and in the whole
  p_T 2.5–4.5 row. All 27 are listed in the receipt.
- **The crop removes 8 reported cells:** the p_T 2.5–4.5 row, p∥ 6–7 through 40–60 GeV/c. All 8 are below the floor, so
  none was drawn coloured.
- Grok's count of 19 "unreported" cells is the 19 cells outside the reported set. The grey marks all 46 blanked cells,
  Joseph's option (i).
- This map's p_T edges are the analysis grid's 0.07, 0.33 and 0.47 (uq/reported_cells.py); the published edges are 0.075,
  0.325 and 0.475, for the same 14 bins.

## Code (sha256, each bound by the director before it ran)

- `2d-unfolding/plot_negweight_ratio.py` 8eaf411b. The new flags are all off by default, so the default and print-style
  outputs are unchanged:
  - `--logx`;
  - `--pt-max`;
  - `--grey-unreported` (a second mesh beneath the ratio mesh, `edgecolors="face", linewidth=0`, so no seams);
  - `--label-outlier`;
  - `--label-at {upper-left, below-axes, column-grey}`.
- [`tools/run_fig12.sh`](tools/run_fig12.sh) 223347c0 runs the installed recipe, note-figfonts-20261128's
  run_negweight.sh (capture_palette.py, env -i, figenv/rootmpl3108, the fetched inputs checked against their
  SHA256SUMS), in four arms:
  - arm0: `--print-style`;
  - crop: adds `--logx --pt-max 2.5`;
  - finalA: crop plus `--grey-unreported --label-outlier --label-at below-axes` (the installed file);
  - finalB: the same with `--label-at column-grey`.
- [`tools/checks_fig12.py`](tools/checks_fig12.py) recomputes every check below ([runs/CHECKS.txt](runs/CHECKS.txt)).
- `docs/analysis-note/make_figures.sh`:
  - the negweight run line carries the final flags;
  - the label audit's install line (aacd20a2) carries a layered comment;
  - one install block from [figs/](figs/) (612376f8, figs/SHA256SUMS).

## Checks

1. arm0 reproduces the installed file (aacd20a2), equal once the date is masked.
2. Every arm0 artist, the ratio mesh included (data, colours, style), is present unchanged in crop, finalA and finalB:
   - crop adds none; only the axis scale, limits and ticks change;
   - finalA and finalB add exactly the grey QuadMesh and the white outline patch.
   All four arms print 178 populated bins, median 0.9995, min 0.8740, max 1.0157.
3. The label equals \nwWorstBin with the minus sign.
4. No overlapping words and no glyph off the page in any arm.
5. **Why candidate A.** finalB put "−12.6%" in the grey run above the bin's column (p∥ 1.5–2.5 at p_T 1.0–1.25), but the
   text runs about 0.04 in past p∥ 2.5 into a data cell: its box holds data-coloured pixels. No spot beside the corner
   bin is clean inside the axes. Its column is data up to p_T 0.85, and the tick labels "0.0" and "2" sit just outside
   it. So the label went beneath the axes (finalA), Joseph's choice.
6. **The largest departures and the grey cells' purity** ([runs/topdev.txt](runs/topdev.txt), from
   [`tools/topdev_fig12.py`](tools/topdev_fig12.py) b94020ce, read-only, on JE's request). The finalA plotted array is
   checked against the producer's rule recomputed from the inputs; they agree exactly. The five largest |r − 1| all lie
   in the lowest p∥ column (1.5–2.0 GeV/c): −12.6% (the outlined bin, p_T 0–0.07), −9.1%, −5.8%, −3.1% and −2.6% (p_T
   0.07–0.15, 0.15–0.25, 0.33–0.4 and 0.47–0.55). So the outlined bin is not the only one beyond a few percent. The 19
   unreported grey cells all have purity exactly 0. The largest blanked cell is 9.61 × 10⁻⁴ of the maximum and the
   smallest drawn cell 1.014 × 10⁻³, so "below 10⁻³" holds strictly. Inputs: the finalA capture, the fetched inputs
   (their SHA256SUMS) and cov_ptpl_minerva_inclusive_6GeV.root (6c6dce72).

The design rounds before this one (a leader line, then a black outline that the spines and the navy neighbours hid) are
recorded in the director's messages; only the final recipe is kept here.
