# note-fig1-ben-20261218: Fig. control (control_plots.pdf) after Ben's review

Ben asked (Overleaf, 2026-12-12) to remove the grey comment inside Fig. 1 and to label the data "MINERvA open data" or
similar rather than "Data". Joseph approved the change. His Codex session (codex-school2) made it, published it to the
Overleaf-linked repository as commit cbc965cf (2026-12-16T06:23Z), and handed it over for integration
(handoffs/codex-school2.TO-director-note.md).

- `figs/control_plots.pdf`: the file at Overleaf cbc965cf (= a728557f), sha256 in `figs/SHA256SUMS` (7977a8fa...).
- `make_control_plots.patch`: the producer change, nd-unfolding/make_control_plots.py: the errorbar label "Data" becomes
  "MINERvA open data", and the ax_leg.text "Wide final intervals are compressed" / "wide catch bins not drawn" is removed.
  It is applied in the same commit.

Checks (director-note, 2026-12-18):
- `pdftotext -raw` of the new file against the previously installed 2f90b1a2 differs in exactly two strings: "Wide final
  intervals are compressed" is removed, and "Data" becomes "MINERvA open data". No other text changed.
- The page size is unchanged (479.197 x 392.791 pt). Matplotlib is 3.10.8 in both.

Open: a byte-for-byte re-run of the installed recipe (note-figlabels-20261129's run_labels.sh) with the patched producer
has not been done. That is a follow-up, so the pin's provenance is the published file plus the two-string text check
above.
