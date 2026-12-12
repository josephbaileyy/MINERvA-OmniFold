# Q11b redraw recipes for note Figs. 4, 5 and 7

- **Fig. 4** — r6 reuses the installed r5 projection recipe, sizes labels and tick exponents for 3.43-inch panels, and labels the transverse projection (a) and the longitudinal projection (b). The 7-inch legend is the r5 strip.
- **Fig. 5** — r4 reuses the installed r3 map and histogram recipe, sizes the MathText subscript in `p_T` for a 7-inch figure, and labels the map (a) and the histogram (b).
- **Fig. 7** — `make_figs.py --fig2-wide` writes `paper_fig2_joint_wide.pdf` on one 7-inch page with (a) the ratio and (b) the difference. Each map has its own colour bar. Both layouts use the same array and cell-label preparation. The default release command still writes the stacked `fig2_joint_localization.pdf`.

The only planned changes to visible figure strings are the panel letters. The driver reports every added or removed string, including any new colour-bar tick strings selected for the wider layout.

## Laptop run

From the Q11b worktree, set `FR` to an absolute path for a new scratch directory and run:

```bash
W="$PWD"
bash "$W/docs/orchestration/state/2d-closeout/stageF/methods/note-q11b-20261212/tools/run_q11b.sh" "$W" "$FR"
```

The driver uses the spec defaults. Optional overrides are `ER`, `A`, `RC7`, `ROOTMPL`, `MPL`, `PDFEDIT`, and `MEASURE_PY`. The three explicit data inputs are SHA-256 checked. The installed projection and ancillary recipes additionally check the old-grid, Q and ancillary-table inputs. Use `Q11B_DRY_RUN=1` with explicit `ER`, `A`, and `RC7` to check the three input digests without creating a run directory or invoking a producer.

`runs/CHECKS.txt` records the clean worktree check, installed PDF digest checks, date-masked replay, ordered array and artist comparisons, text differences, collision checks, and all-span cap heights at 3.43 inches for each Fig. 4 projection, and 7.0 inches for the legend and Figs. 5 and 7. The captures retain the standard palette records and the original array dtypes and masks. The Fig. 4 and 5 redraw captures must contain exactly the expected new letters and preserve every existing string. The axes-free legend strip is checked by date-masked PDF equality. A successful run writes all five PDFs and `SHA256SUMS` in `figs/`. Figs. 5 and 7 require full-width placement in PRD.

**OPEN for director-note.** The wide Fig. 7 PDF draws (a) and (b), while the spec also calls for LaTeX `\paneltag{a}` and `\paneltag{b}`. Using both would duplicate the letters. The note include and its `check_sec4` binding need the director's choice.

## Offline tests

From the worktree root, set `Q11B_TEST_PY` to the offline Python interpreter.

```bash
"$Q11B_TEST_PY" -B docs/orchestration/state/2d-closeout/stageF/methods/note-q11b-20261212/tools/test_q11b.py
```

The tests use synthetic inputs. The ROOT replay is skipped offline, and PDF span extraction also requires PyMuPDF. The laptop driver requires the all-span check to pass before writing the figure manifest.

## CAPTION-DIFF

Proposed sentence replacements for `docs/analysis-note/sec5_xsec.tex`. All other caption sentences carry over.

**Fig. 4 — `fig:muon-projections`**

```diff
-Upper panels: transverse (left) and longitudinal (right, logarithmic axis) spectra of Ref.~\cite{MINERvA:2021owq} (black squares) and this analysis (red circles).
+Panel (a) shows the transverse spectrum. Panel (b) shows the longitudinal spectrum on a logarithmic horizontal axis. In each panel, the upper plot shows the spectrum of Ref.~\cite{MINERvA:2021owq} (black squares) and this analysis (red circles).
-Lower panels: our central values over those of Ref.~\cite{MINERvA:2021owq}.
+The lower plots in (a) and (b) show our central values divided by those of Ref.~\cite{MINERvA:2021owq}.
```

**Fig. 5 — `fig:muon-standardized-differences`**

```diff
-The left panel shows the differences on the muon momentum grid, and the right panel shows their distribution.
+Panel (a) shows the differences on the muon momentum grid, and panel (b) shows their distribution.
```

S5R-42 stays verbatim:

```tex
These are not statistical pulls (Sec.~\ref{sec:results-compare}).
```

**Fig. 7 — `fig:available-energy-hadronic-mass`**

```diff
-The left panel gives the ratio and the right panel the difference of the cell-integrated cross sections in units of $10^{-40}\,\mathrm{cm}^2$ per nucleon, projected onto $(E_{\mathrm{avail}},W)$.
+Panel (a) gives the ratio of the cell-integrated cross sections, and panel (b) gives their difference in units of $10^{-40}\,\mathrm{cm}^2$ per nucleon, for the projection onto $(E_{\mathrm{avail}},W)$.
```
