# Closure errors of the 135 MeV version against version 2's reported uncertainties

tier3-design, 24 December 2026, as the director asked. **PRELIMINARY.** Simulated data only, and version 2's reported values and uncertainties; no unfolding was run for this.
**Closed to the COVFIX and tune-generator lanes** (hub and repository folder, since 2026-12-24T03:58:06Z).

## What was done
222 closure runs with known truths were compared with the uncertainties that version 2 reports, in six sets of bins: (E_avail, W), (E_avail, q3), E_avail, q3, W and the sixteen cells. Then the sentences of the note's Sec. 5.2 were checked against the same errors.

| text | what it is | written |
|---|---|---|
| `RULES.md`, `RULES-SPECTRA.md`, `RULES-SENTENCES.md` | the rules of the three calculations | each before its calculation |
| `RESULT.md` | (E_avail, W) and the sixteen cells | after |
| `RESULT-SPECTRA.md` | the other hadronic spectra | after |
| `RESULT-SENTENCES.md` | the note's sentences | after |

**What was known when the rules were written.** `RULES.md` was written before any of these results. `RULES-SPECTRA.md` and `RULES-SENTENCES.md` were written before their own calculations, but with the results of the earlier ones already known; both say so in their first lines.

**Two ways of counting.** The rules fix the first: unfolded / truth − 1 against the relative uncertainty. **The second was chosen after the results had been seen,** because the first hides results that are far too low: the error divided by the unfolded value. Both are in the results, marked as what they are. Also added after the results: the test of the share below E_avail = 0.8 GeV (`share_below08.py`), the count for GiBUU below 10 GeV/c (`after_result.py`), the count without the thin bins (`after_thin.py`), and the rule for the outlined bins (`mark_bins.py`, below).

**Check:** the `review` lane recalculated the numbers from the 222 files with programs of its own and found no difference in the final version. It checked the numbers for binned IBU against the printout only.

## Decisions (director, 2026-12-24)
- Sec. 5.2 gets a short passage with the second count. It says that this count was chosen after the results, and it points to this repository for the first. Its final words differ from both drafts at the end of `RESULT-SPECTRA.md`.
- **Two single ratios leave Sec. 5.2 after their values were known:** the first q3 bin at E_avail 0.4 to 0.8 GeV, and the largest ratio above 1.5 GeV. Reason: each differs from 1 by less than its own uncertainty, and in the simulated tests the unfolding alone can be off by as much (`RESULT-SENTENCES.md`, A2 and A5).
- **Both two-dimensional plots stay in the note** (Joseph's decision, logged by the director at 04:20:39Z), with the passage, and the worst bins get an outline.
- The five generator truths at 139.57 MeV get the same two counts. Their rules were fixed before those files are opened: `FIVE-TRUTHS-AMENDMENT-2.md` in this folder (sha256 `d6e8c223443b61719cc39fc41b0aec036023c3c010a8c703271a85f0656c8f93`). It amends `../closure139-20261222/FIVE-TRUTHS.md` and is here because this folder is closed to the COVFIX and tune-generator lanes.

## The outlined bins
`marks.json` holds the bins that the note outlines in the (E_avail, W) and (E_avail, q3) plots. **Rule, the same for both:** the error is more than twice the reported uncertainty with NuWro and also with the GiBUU hybrid as the truth, by the second count. The director suggested it after the results were known. By the first count, no bin would be outlined. `mark_bins.py` makes the list, and `mark-bins-1.txt` also gives the bins that only one of the two generators misses. `review` got the same bins with a program of its own.

## The change of the pion mass in the prior
`prior_shift.py` compares the prior's hadronic spectra at 135 and at 139.57 MeV. No unfolded value is used. The note's sentence on this at the start of Sec. 4 comes from the first part of `prior-shift-1.txt`. The second part shows why the 40 nominal closure files can't be used for the comparison: they hold half of the simulated events, so bins without an event in that half are empty. `review` got the same numbers with a program of its own.

## Programs and inputs
The first call of `cover.py` stopped at an input check before any result (`RULES.md`, correction 1). The first output of `cover_sentences.py` came from a wrong W limit in one share; it is kept as `sentences-first-run-wrong-W.txt`.

| program | output |
|---|---|
| `cover.py` | `cover-1.txt` |
| `cover_spectra.py` | `spectra-1.txt` |
| `after_result.py`, `after_thin.py` | `after-result-1.txt`, `after-thin-1.txt` |
| `cover_second.py` | `second-1.txt` |
| `cover_sentences.py` | `sentences-2.txt` |
| `share_below08.py` | `share-below08-1.txt` |
| `mark_bins.py` | `mark-bins-1.txt`, `marks.json` |
| `prior_shift.py` | `prior-shift-1.txt` |

The programs read their inputs from this machine's folders. The 222 closure files are not in the repository. All other inputs are, with the same bytes:

| name in the programs | file on main |
|---|---|
| `projection.json` | `docs/orchestration/state/v2-5d-20261222/projection/projection/projection.json` |
| `vf139.csv` | `docs/orchestration/state/v2-5d-20261222/fd/with-vf/data-product/fd_data_product_vf_cells.csv` |
| `vf135.csv` | `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf/data-product/fd_data_product_vf_cells.csv` |
| `prr.json` | `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-prr/read/cluster/readout.json` |
| `f0b.json` | `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-cpl/readout/fd_f0b_readout.json` |
| `h2.json` | `nd-unfolding/pv-ladder/readouts/h2_definition.json` |
| `bin-counts.json` | `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-projection-20261222/run-139/bin-counts.json` |
| `operands.npz` | `nd-unfolding/gbdt_model_dependence/inputs/operands.npz` |
| `CLOSURE-FILES.tsv`, the list of the 222 files with their sha256 (224 rows; the other two are files that stay closed and were not used) | `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/closure-source.tsv` |

**The JSON outputs end in `.json.txt` here.** The bytes are the programs' own. The shared results index copies numbers out of every `.json` file into a table that the two closed lanes can read, and this ending keeps them out of it. Only these files hold the error and the uncertainty of every bin; the text outputs hold the counts, the medians and the missed bins. sha256: `cover-1.json.txt` `257031ddb4626b471b2c0a270f79b9b98b4d68dbdb046d98d69cb1eb73b95d5e`, `spectra-1.json.txt` `b87cb3e175006a39b845b27cbd52f4313459b7afe371bb31f78e3d135a9016a8`, `second-1.json.txt` `6d36d3b4a0258df53963b8cd23e502813bcd409c8cb690372737e804839c91a1`, `sentences-2.json.txt` `86df8e38f2306838dc912f9b29fb74203b1806bba81855d150764e6c34fcbedb`.

`RESULT.md` here differs from the text that `review` read by one HTML comment, which the repository's check on absence claims asks for.

`share_below08.py`, `mark_bins.py` and `prior_shift.py` also need `spectra_errors.py`, the small module in this folder with the same bin sums (sha256 `52563ad1075312800723c043a389da42dcabd13fa98249b15c69d355f2e7a802`). `review` has read it.

## Repeat with another covariance (`repeat/`)
`repeat/repeat.py` runs the nine programs above again with another covariance and changes nothing else. It takes the two files that hold the uncertainties (the projections and the sixteen cells) with their sha256, copies the programs into a new folder, replaces the two places and their sums there, and starts them in the same order. It refuses files whose bins, central values or prior differ from those used here. `repeat/old-sums.json` has the sums of the programs, rules and inputs of 24 December. `repeat/test_repeat.py` checks that today's files give all 14 outputs of this folder byte for byte, that twice the uncertainty gives half of every error in units of it, and that fifteen faults are refused, among them one new uncertainty file together with an old one.

## The hadronic spectra of the five generators at 139.57 MeV (`cover_generators.py`)
The program for `FIVE-TRUTHS-AMENDMENT-2.md`, by the director's ruling of 27 December 2026 (`RECORD.md` of the closures). It counts three times in one sitting: with the amendment's `projection.json`, and with the new covariance with the scaling and without it. It stops unless `RECORD.md` names both new files. `test_cover_generators.py` uses made-up files only (36 tests), and `plant_cover_generators.py` plants 93 faults, each of which a test notices. This folder gets the result when the reading has been made.
