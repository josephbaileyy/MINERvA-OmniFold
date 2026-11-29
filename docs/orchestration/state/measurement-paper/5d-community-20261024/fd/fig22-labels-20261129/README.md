# The modes figure's labels (fig:fived16-modes, fd_g_fig_modes.pdf), 2026-11-29

**By** the limitation-resolver lane: the label audit's split-out Fig. 22 job, Joseph's picks of 2026-11-29 relayed by
the director, who approved the design and bound every script by sha256 before it ran.

## What changed

- **Row names** now use the note's short generator names: "GENIE", "GENIE + MEC" and "NuWro: CH". They were "GENIE 2.12.10 CV, no MEC",
  "GENIE 2.12.10 + Valencia MEC", "NuWro 21.09: CH". "MINERvA Tune v1: prior (not an independent prediction)" already
  read its short form and is unchanged. The versions are in the caption (appC_supplementary.tex, fig:fived16-modes, one
  added sentence; no gate binds the caption).
- **Negative distances** print with the minus sign U+2212 (six strings, −3.98σ … −4.28σ), not the hyphen.
- Every plotted number is unchanged (below).

## The renderer changed

The figure the note printed until now is the V_F chain's NERSC render, 889e175b (fd/with-vf/figures/, python 3.11.14,
numpy 1.26.4, matplotlib 3.10.8). A laptop cannot reproduce those bytes, so the installed file is now a **local** render
(figenv/rootmpl3108: python 3.11.18, numpy 1.26.4, matplotlib 3.10.8), and make_values_fived16.py FIGURES pins it:
`("fd/fig22-labels-20261129/figures", "6bd800cb")`. Its --check requires installed file = committed source = sidecar
pdf_sha256 = pin (PASS).
- **Arm 0:** `fd_g_figures.py` unchanged (5d2916cb, the blob NERSC ran), drawn locally. Its sidecar equals NERSC's in
  every field but the provenance ones (argv, code, versions, pdf digest): the whole plotted model, the six inputs'
  digests, the options, the labels and the controls.
- **Raster:** at 300 dpi, NERSC vs arm 0 differ in 75,999 pixels (48,015 by more than 64/255). This is the renderer, the
  known difference of about 76k pixels (note-vffigs-20261126/README.md).
- **Arm 1:** the label change. Its sidecar differs from NERSC's only in the three row labels and the six
  negative-distance strings (95 items compared, every number JSON-equal). Its raster differs from arm 0's in 12,891
  pixels, all in six row bands: the three labels and the three text rows that print a negative distance.

## Code (sha256; each bound by the director before it ran)

- `nd-unfolding/fd_g_figures.py` 3ce0b2c5:
  - `FIG_NAME`, used only by `modes_model`'s row labels;
  - `legend_text(name, names=None)` defaults to SHORT (ratio and sens unchanged);
  - `mode_text` prints the distance's sign as U+2212;
  - K7, for modes labels: the drawn name must be FIG_NAME[n] and the short names must differ, and SHORT[n] meets the unchanged prefix and qualifier rule against Stage G's label;
  - SHORT, REQUIRED and QUALIFIERS untouched.
- `nd-unfolding/fd_g_figures_check.py` d4bb0295 (imports nothing of the tool):
  - a written-out MODES_SHORT;
  - a modes label may be the declared name or its short form, and the label rule is checked on the declared name the short form stands for;
  - `nums()` reads U+2212 as "-".
  - It passes on the NERSC sidecars too (498 checks, 0 failed).
- `nd-unfolding/tests/test_fd_g_figures.py` c5b072b0: the modes labels and the distance regex. New: K7 refuses a non-short row name and a SHORT that breaks the label rule; the check refuses a wrong short name and a sign-flipped U+2212 distance. 47 tests OK ([receipts/tests.txt](receipts/tests.txt); the first run on 832955da had two test-side failures, both fixed).
- `docs/analysis-note/make_values_fived16.py` 6e2134c4: FIGURES re-pinned, with the reason.
- `docs/analysis-note/make_figures.sh` 42d89a16: the figure's first install line.

## Runs ([receipts/](receipts/))

[`tools/run_fig22.py`](tools/run_fig22.py) (dc55db61) `<W> <FR>` draws the modes figure as the V_F chain did, through
fd_gencmp_e.BOOT (imported from W):
- pins: the six digests the chain's figure step recorded (fd/receipts-vf/p1/run/run/chain.json);
- predictions: gencmp-e/rerun1/chain/pins/predictions-chdefs.json (857fe5ed);
- inputs: the committed V_F with-arm readouts and the H2 definition;
- flags: the chain's (gencmp-chdefs, "C_resp + C_PL5D + DeltaC_e").

It then runs W's fd_g_figures_check on its output and on fd/with-vf/figures.
- **Arm 0** (W = origin/main 998240d13): draw rc 0; check 126/0 on the arm, 498/0 on NERSC.
- **Arm 1** (W = this branch): draw rc 0 (K0–K8); the modified check 126/0 on the arm, 498/0 on NERSC.

[`tools/compare_fig22.py`](tools/compare_fig22.py) (525af112): COMPARE :: PASS
([receipts/compare-525af112-PASS.txt](receipts/compare-525af112-PASS.txt)):
- arm 0 equals NERSC but provenance;
- arm 1: exactly 3 labels changed as declared, MINERvA Tune v1's already short and unchanged, all 4 as declared, exactly 6 negative distances set with U+2212 (6 counted in the NERSC sidecar).

Its first version (76375f14) required 4 changed labels and failed, "3 of 4 labels changed"
([receipts/compare-76375f14-FAIL.txt](receipts/compare-76375f14-FAIL.txt)). The design had counted MINERvA Tune v1's
row, whose short name is its old name. The exact-count rule caught it, and the criterion was corrected with the
director's GO.

## The note

main_note built from this branch and from origin/main: 69 pages each, all 234 labels on the same pages
(fig:fived16-modes on p. 55), no undefined reference, no overfull box. make_values_fived16.py --check PASS;
check_dead_containment PASS (all four targets built); check_body_pointers, limitations_export --check and
check_sec4_receipts PASS.

**Not re-run:** the historical mutation definitions that quote the old source lines (fd/receipts-g-figures/declaration/
mutants_v2.py V13, fd/gencmp-e/a2/mutants_ea2.py) are receipts of their campaigns, and are not run again.
<!-- absence-ok: scopes this record (which receipts it re-runs), not a claim that a result or study does not exist -->
