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

**Two ways of counting.** The rules fix the first: unfolded / truth − 1 against the relative uncertainty. **The second was chosen after the results had been seen,** because the first hides results that are far too low: the error divided by the unfolded value. Both are in the results, marked as what they are. The test of the share below E_avail = 0.8 GeV (`share_below08.py`) was also added after the results.

**Check:** the `review` lane recalculated the numbers from the 222 files with programs of its own and found no difference in the final version. It checked the numbers for binned IBU against the printout only.

## Decisions (director, 2026-12-24)
- Sec. 5.2 gets a short passage with the second count. It says that this count was chosen after the results, and it points to this repository for the first. It becomes final with Joseph's decision on the two two-dimensional plots. Its final words differ from both drafts at the end of `RESULT-SPECTRA.md`.
- **Two single ratios leave Sec. 5.2 after their values were known:** the first q3 bin at E_avail 0.4 to 0.8 GeV, and the largest ratio above 1.5 GeV. Reason: each differs from 1 by less than its own uncertainty, and in the simulated tests the unfolding alone can be off by as much (`RESULT-SENTENCES.md`, A2 and A5).
- The five generator truths at 139.57 MeV get the same two counts, under rules of their own, before those files are opened.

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
| `CLOSURE-FILES.tsv`, the list of the 222 files with their sha256 | `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/closure-source.tsv` |

**The JSON outputs are not in this folder.** The shared results index copies numbers out of every JSON file into a table that the two closed lanes can read. The text outputs hold the same results. sha256: `cover-1.json` `257031ddb4626b471b2c0a270f79b9b98b4d68dbdb046d98d69cb1eb73b95d5e`, `spectra-1.json` `b87cb3e175006a39b845b27cbd52f4313459b7afe371bb31f78e3d135a9016a8`, `second-1.json` `6d36d3b4a0258df53963b8cd23e502813bcd409c8cb690372737e804839c91a1`, `sentences-2.json` `86df8e38f2306838dc912f9b29fb74203b1806bba81855d150764e6c34fcbedb`.

`RESULT.md` here differs from the text that `review` read by one HTML comment, which the repository's check on absence claims asks for.

`share_below08.py` also needs `spectra_errors.py`, a small module with the same bin sums (sha256 `52563ad1075312800723c043a389da42dcabd13fa98249b15c69d355f2e7a802`). It isn't in this folder, because `review` hasn't read it yet.
