# Pairwise comparison of the four muon results in the 205 bins: PRELIMINARY (2026-12-28)

`pairs.py` compares our result, muon-only OmniFold, muon-only IBU, and Ref. [7] two at a time, with our uncertainties with and without the scaling. `pairs.json.txt` is its output
(sha256 79745f4aa3639677c9964dffb11e980be6d7b111b0519bb6dadf698970c5047b). The note's Table `tab:muon-pairs` prints the values with the scaling through `docs/analysis-note/make_values_note.py`.

A second program by another lane (note-exec, 2026-12-28), written without this one, gives the same medians, integrals, and counts in all twelve comparisons.

The counts are not a test: the results share data, flux, and simulation, and their correlations are not known.
