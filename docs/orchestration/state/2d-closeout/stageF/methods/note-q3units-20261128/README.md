# q3 in GeV/c on every printed figure (2026-11-28)

**By** the limitation-resolver lane, on Joseph's go relayed by the director. This is the figure side of readability item 5 (11-27): q3 is a momentum, so its axes read GeV/c. W and E_avail stay in GeV. The change is presentation only: every plotted array of every figure here is equal to its unchanged recipe's.

## What changed

| figure (docs/analysis-note/figures/) | where it prints | label |
|---|---|---|
| `control_plots.pdf` | Fig. 1 of the note | "$q_3$ (GeV)" → "$q_3$ (GeV/$c$)" |
| `q3_excess_projection.pdf` | Fig. 7 (the joint panel's x axis and the q3 marginal) | the same, twice |
| `control_corner.pdf` | Fig. 18 | the same, twice |
| `migration_resolution.pdf` | the primer (`primer_body.tex:25`) | "$q_3$ (GeV) truth bin" → "$q_3$ (GeV/$c$) truth bin" |

**Code** (seven lines in five files):
- `nd-unfolding/make_control_plots.py:41` and `nd-unfolding/plot_control_corner.py:43`: the q3 axis title.
- `note-figstyle-20261117/text_fixes.tsv`, the two q3 rows (palette_lib's figure-specific text edits): the producer's raw "q3 [GeV/c]" and "q3 [GeV/c] (low edge)" now become "$q_3$ (GeV/$c$)" and "$q_3$, low edge (GeV/$c$)". The other five rows are unchanged.
- `note-stepedges-20261121/tools/compose_q3_steps.py:42`: XLAB[1], the q3 marginal's expected and final labels.
- `nd-unfolding/q3_excess_projection.py:137, 149`: the raw strings "q3 [GeV]" become "q3 [GeV/c]", for consistency (the director's request). They don't print in the note's recipe, because text_fixes.tsv replaces them. They print only in the producer's default, unstyled output.

`docs/analysis-note/make_figures.sh` gains one `install_current_fig` block from [`figs/`](figs/) (`figs/SHA256SUMS`). The line each entry supersedes gets a `layered (2026-11-28)` comment.

**Named exception:** `pet_vs_gbdt_uncertainty_overlay.pdf` still prints "q3 (GeV)". It is installed in figures/ but no `.tex` of any document includes it (checked by `tools/checks_q3.py`). The director ruled that it is listed, not changed.

## Recipes

[`tools/run_q3.sh`](tools/run_q3.sh) `<W> <FR>` (sha256 `f852ffea…`, the director's OK) runs each figure's installed recipe from committed dumps on the laptop. It uses figenv `mpl3108` (Python 3.12.2, matplotlib 3.10.8) and `pdfedit` (pikepdf 9.4.2), with SOURCE_DATE_EPOCH=0 and BLAS/OpenMP threads 1.
- **control_plots, q3_excess_projection:** `note-tune-v1-legends-20261126/README.md` "Regeneration": `palette_run.py` over `make_control_plots.py --from-arrays family1b/dumps/control_plots_ext_arrays.npz --extended-display --print-style`, and `compose_q3_steps.py` over `q3_excess_projection.py --from-arrays family5/dumps/q3_arrays.npz --print-style`. Each is followed by `note-figround-20261121/tools/strip_stamp.py`.
- **control_corner:** note-figstyle-20261113 family 1 (`make_figures.sh`, the family 1 comment): `plot_control_corner.py --from-arrays family1/dumps/control_corner_arrays.npz --print-style`, then `strip_stamp.py`.
- **migration_resolution:** the same family 1 line: `make_control_plots.py --from-arrays family1/dumps/control_plots_arrays.npz --print-style`. It has no stamp.

Arm 0 is W at main `76c8e371b`, unmodified. Arm 1 is the same W with the edits above. The installed files are arm 1's ([`figs/`](figs/)).

## Checks ([`runs/CHECKS.txt`](runs/CHECKS.txt), `python3 tools/checks_q3.py <arm0> <arm1> <W> 76c8e371b`: CHECKS :: PASS)

- **Arm 0 reproduces the installed file.**
  - control_plots and q3_excess_projection are byte-equal.
  - control_corner and migration_resolution are EQUAL-MOD-DATE: every byte is equal once the creation date, the xref and the trailer /ID are masked. SOURCE_DATE_EPOCH=0 writes a 6-byte shorter date (note-figfonts-20261128's `equal_mod_date.py`).
- **The data are unchanged.** Every drawn array and the artist index are equal between the arms (`compare_captures.py`). The only text changes are the q3 titles, listed in full, at unchanged sizes.
- **Fonts:** CID TrueType only, with no sans.
- **Overlaps:** each new file has exactly arm 0's overlapping pairs. Fig. 7's 6 pairs are the rotated y labels' word boxes, the same in the installed file.
- **Units:** pdftotext of each new file shows only "q3 (GeV/c)".
- **Every installed figure, with arm 1's four in place:** no q3 axis is in GeV except the named exception, and the check confirms that no `.tex` names that file.
