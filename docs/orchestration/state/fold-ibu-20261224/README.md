# Published muon result and binned IBU, passed back through the simulated detector (tests D and A)

science, 24 December 2026. **PRELIMINARY (not released).** Follows `../muon-fold-20261223/` (T1) and `../fold-hadronic-20261223/` (T1h).

**The question:** T1 and T1h passed our own results back through the simulated detector and compared them with our measured counts. These two tests do the same with
- **D:** MINERvA's published muon result, in 205 bins
- **A:** our binned IBU of five observables (REF-G1, two true bins in each observable, five iterations, 135 MeV version), in the sixteen cells and in the spectra of E_avail × W, E_avail, q3 and W

**Read first:** `D-RESULT.md` and `A-RESULT.md`.

**Test A again at 139.57 MeV,** with version 2's own uncertainties (28 December): `at-139/`.

## How the runs went
- **D:** one run. The rules weren't blind; they say what was known.
- **A:** the first start stopped with an error before it printed a number, because three of the 32 true cells hold no simulated events. After the fix and a second reading there was one complete run. The program and rules here are the ones of that run.
- **Control 4b of A failed.** As fixed beforehand, the numbers for our own result in that version (called C and D in the rules) aren't used. `a-1.json` still holds them under "ours", for the record only.

## Files
| file | what it is |
|---|---|
| `D-RULES.md`, `A-RULES.md` | rules, limits and controls, fixed before each run |
| `d.py`, `a.py` | the programs |
| `d-1.json`, `d-run-1.txt`, `a-1.json`, `a-run-2.txt` | all printed numbers |
| `test_a.py`, `test_a.txt` | checks of `a.py` on made-up events, and their output |
| `D-RESULT.md`, `A-RESULT.md` | result pages |
| `REVIEW-D.md`, `check-d.py`, `REVIEW-A.md`, `check-a.py` | the second reader's reports and programs |

**The IBU of test A** is made by the committed functions of commit `7f429715b296509e85cfce54e3017dbf71292180`, unchanged.

**Kept out of this folder:** the 32 factors of the IBU (one for each true cell), because they come from our counts. Their file has the sha256
`9bafcbaf8c98c75e313005f00eab84dde822d5b62b5f317bd6832837dde61773`. Also the summed counts that the programs read; their sha256 are in the programs.

"hub/" and the absolute paths in the texts mean the lanes' shared folder outside this repository. The programs need files from there and don't run from the repository alone.

## Second reader
review read the rules and programs before the runs and confirmed the numbers with their own programs. For A they started from the summed counts and the printed misfits; the fold per event wasn't repeated.
