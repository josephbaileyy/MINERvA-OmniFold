# note-fig2labels-20261130: Fig. 2 (fig:xsec) labels without "published"

Joseph decided to stop calling Ref. [7] "published", because this note will be published too (2026-11-29, via
rewrite-helper and the director). This record changes Fig. 2's three labels that said so. Labels only: every drawing
operation, marker and page is unchanged.

| file | label before | label after |
|---|---|---|
| `MEFHC_5iter_xsec_proj_legend.pdf` | "Published (PRD 104, 092007)" | "MINERvA (PRD 104, 092007)" |
| `MEFHC_5iter_xsec_proj_legend.pdf` | "Tune v1 (published prediction)" | "Tune v1 (PRD 104, 092007)" |
| `MEFHC_5iter_xsec_proj_pt.pdf`, `_pz.pdf` | ratio y label "This work / published" (two lines) | "This work / MINERvA" (two lines) |

Installed (`make_figures.sh`, the block "2026-11-30 (Fig. 2, fig:xsec; ..."; `figs/SHA256SUMS`):

| file | sha256 | was (note-fig2bars-20261129) |
|---|---|---|
| `MEFHC_5iter_xsec_proj_pt.pdf` | 8d5a934f1a4c08da8675801d36a40170d75e5d26b082120c09923eb21da17b49 | 8f3c7445 |
| `MEFHC_5iter_xsec_proj_pz.pdf` | 89e0e56de465bb2d160c2772677da9c28f9c870bd9f37c0782900223766a571c | bc2a3230 |
| `MEFHC_5iter_xsec_proj_legend.pdf` | 3147a8e996ff9946a82c3d04d58dec30062de9067500f9d7cfc3ed9f070cd1b1 | 81b874b6 |

The caption's matching words are journal-editor's caption PR, which follows this one.

## Recipe

`tools/run_fig2labels.sh <W> <0|1> <tier1/units/e/er.root> <FR>`. This is note-fig2bars-20261129's `run_fig2.sh` arm 1
with one change: in arm 1, `tools/compose_fig2_r5.py` runs in r4's place.

- **Arm 0** is the installed recipe: `compose_fig2_r4.py`.
- **Arm 1:** `compose_fig2_r5.py` runs `compose_fig2_r4.py` unchanged, after checking its sha256 (a8c2525c).
  - A save hook placed under r4's sets the one ratio label. Every earlier edit, r4's included, has already run.
  - After r4 finishes, r5 calls r4's own `write_legend` with the new labels. It uses the same handles and the same font
    size r4 computed from the p∥ page's print scale, on the same \textwidth page with 2 columns.
- Both arms ran from this branch's tree at 1a2e8a5a (`runs/steps.txt`).

**The page is kept.** Each panel save, PDF and PNG, goes on the tight page that r4's label gives for that format.
- That page comes from a dry run of the same save with r4's label, recording the box `savefig` itself computes. It is
  then passed as an explicit box.
- "MINERvA" has no descender. Re-tightening around the new label alone would therefore move the page edge, and through
  the p∥ page's print scale, the legend's font.
- The hook stops unless the new label's own tight page lies inside r4's, its drawn position and style are unchanged,
  and it overlaps no other text.
- The legend strip is re-tightened by `write_legend` as r4 does. Its width stays 468 pt and its font is unchanged. Its
  height goes from 28.287 to 28.130 pt, because the new strings have no descenders. The note sets it by width, so
  nothing prints at a different size.

## Checks

**`tools/checks_fig2labels.py`: `runs/CHECKS.txt`, CHECKS PASS, 18 of 18.** These compare arm 1 against arm 0 and
against the installed figures (main 1a2e8a5a):
- **A.** Arm 0 equals the install, all three PDFs, with the creation date masked.
- **B.** For each panel:
  - the page (MediaBox) is identical;
  - the content stream is byte-identical once each text unit is replaced by a marker. A text unit is BT ... ET, with
    the `q ... cm ... Q` that places it;
  - all 9 Form XObjects (the markers) are byte-identical;
  - the text units are as many, and exactly one differs: the ratio label, whose start moves with its length because
    it is centred;
  - the words are arm 0's with "published" read as "MINERvA", once;
  - every differing PNG pixel lies in the label's column;
  - r4's record `r4.json` (every marker, bar, control and page r4 checked) is byte-identical in the two arms.
- **C.** For the legend strip:
  - 468 pt wide in both;
  - the font is arm 0's to the last bit (7.861156043987326 pt);
  - 2 columns, frameless;
  - the four labels as decided, and "published" is not among its words;
  - outside its text it draws the same operators in the same order. Only the handles' positions may move, with the
    labels' widths.

**`tools/negctl_checks_fig2labels.py`: `runs/negctl.txt`, 7 of 7 caught.** Each breaks one fact in a copy of arm 1, and
the named check must catch it:
- a drawn line moved 0.5 pt;
- a panel not relabelled;
- one pixel changed;
- r4's record changed;
- the strip 467 pt wide;
- the font 0.1% larger;
- a legend label still "published".

`runs/arms.sha256` lists both arms' outputs and both note-layout previews.
- The arm 0 preview is 94942dd2, the layout approved in #1513.
- The arm 1 preview is 3c0cb174. It went to rewrite-helper for Joseph.
- `runs/r5.json` is r5's record: for each panel and format, the page, the new label's own tight page, and the label's
  box; and the legend strip.
