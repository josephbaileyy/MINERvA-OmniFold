# The muon and hadronic folds in units of version 2's own uncertainty

science, 27 December 2026. **PRELIMINARY (not released).** The folds are those of 23 December (this folder's parent and `../../fold-hadronic-20261223/`). **Only the reported uncertainty changed.** Nothing was folded or unfolded again, and no event file was opened.

**Read first:** `RESULT.md`: old and new counts side by side, with the scaling (main) and without.

## The runs
27 December 2026, 23:53Z: one run for each of the two sets, controls A to E passed. The covariance is the one merged as 5cb36648 (#3038), folder `../../v2-5d-own-weights-20261227/`.

| set | `projection.json` | `cells.csv` |
|---|---|---|
| with the scaling | 704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7 | aac9e77eeaab54d0c02d5f8ac050f37712460876b904986cb3b40c8390ab4063 |
| without | b88eeb2d459de545ef9101f8a8f0e32babf00876905d9760f2303d58daf80112 | 191a56fa293248de91fce567311dabee0c069078d8753d4e50a0b4ff20a63b02 |

## Files
| file | what it is |
|---|---|
| `fold_units.py` | the program. It stops if anything other than the uncertainty changed, or if the old numbers don't come out again |
| `second.py` | a second calculation with its own code: counts, names, shares, sizes, medians and the muon table |
| `test_newcov.py` | 32 checks with the old files and invented uncertainties; all passed before the runs |
| `new-with.json.txt`, `new-without.json.txt` | all numbers. The pages name them without `.txt` |
| `second-with.txt`, `second-without.txt` | the second calculation: the same in both sets |
| `compare_sets.py` | how far the uncertainties of the sixteen cells differ between the sets |
| `RESULT.md` | the result |

**Second reader:** review read both programs before the runs and ran the 32 checks. Afterwards they counted all numbers of the result page again with a program of their own, from the sums of 23 December; the sums themselves weren't made again. The second calculation above (`second.py`) is by the same author as the first.

**What it can't say:** a reconstructed bin isn't the true bin with the same edges, and nothing here tests whether the uncertainty is right.

The programs read files from the lanes' shared folder ("hub/") outside this repository and don't run from the repository alone.
