# Second part of the nominal closure criterion at 139.57 MeV: the reading and a second calculation

**PRELIMINARY.** Rules: `../SECOND-PART.md` (04f4da35…). Words for the note: `../OUTCOMES-20261226b.md` (b1a8d3a0…). Both were bound before the 100 resamplings existed.
**Closed for now** to COVFIX, tune-generator, data-truth and bias-plan (the director, 28 December 2026). The shared search leaves this folder out.

**The rule:** a quantity misses if |mean pull| > 0.5 and |t| > 3, both strictly. The mean pull is the mean offset of the 40 nominal pseudo-experiments, in units of sigma, the standard deviation over 100 resamplings of one other nominal pseudo-experiment. "Ratio" means |mean pull|.

## Result: outcome A
| set | verdict | quantities with \|t\| > 3 | largest ratio among them |
|---|---|---|---|
| the 153 quantities | meets | EW20 (ratio 0.4503, t = 3.08), EW21 (0.2333, 3.57), J40 (0.3287, 3.42) | 0.4503 |
| the sixteen cells | meets | none | – |

- **For the 153 quantities this is close to the limit.** Sigma from 100 resamplings is uncertain by about 7%. SECOND-PART.md, section 6, therefore asks for a warning when the largest ratio is 0.43 or more, and it is. **Another set of resamplings could have given the opposite answer.**
- **In the sixteen cells** no quantity has |t| > 3, so the second part is met there whatever the standard deviations are.
- **For the text only,** the largest ratio whatever t, rounded up: 0.46 among the 153 quantities (EW20), 0.43 among the sixteen cells (R02), 0.46 among the 42 (E_avail, W) cells (EW20).
- **This is a weaker test than SECOND-PART.md, section 3, expected.** That section takes the 40 pseudo-experiments and the 100 resamplings to scatter equally. They don't; see "The two spreads" below. The rule, its limits and the outcome don't change.
- The mean residuals and t were known before the run; only the standard deviations were new. They differ from those of 135 MeV by a fix of the resampling as well as by the pion mass, so their difference isn't an effect of the pion mass.

## How it was made
1. **The run:** job 64017870, `boot139-20261226`. 100 of 100 resamplings passed the form check. The log is in commit 1acce508542077483b580dc4fc3be7503ebaeda3.
2. **The one reading:** 27 December 2026, 19:09Z, by note-exec with `nd-unfolding/closure139/read_second_part.py` (3ab1f2ea…), after the director's yes. It ended without a refusal: the 100 files passed all checks of section 5, and the mean residuals and t were those of the two committed results.
3. **The second calculation:** by the lane loop-tests, from the two bound texts and the files alone, with its own program `second_calc.py`. It didn't see the first program or any value.
4. **The comparison:** its limits were fixed in `COMPARE-SECOND.md` at 19:09:40Z, before the second calculation started. By then note-exec had seen the first result. All agree: sigma within 8.4e-14 (relative), the mean pull within 5.8e-13, t within 4.8e-12. Verdicts, names, warning and outcome are the same.

## The two spreads, looked at after the reading
tier3-design noticed after the reading that the 100 resamplings scatter more than the 40 pseudo-experiments. loop-tests then compared the two. The director had bound its page (`spread/PAGE.md`, eb2f058e…) before any measured spread was opened.

R is the standard deviation of the 40 divided by that of the 100.

| set | median of R | page's prediction for the median |
|---|---|---|
| 139.57 MeV, the 153 quantities | 0.50 | 0.99 to 1.23 |
| 139.57 MeV, the sixteen cells | 0.88 | 0.99 to 1.23 |
| 135 MeV, the 153 quantities | 0.97 | 1.09 to 1.14 |

By the page's limit of three standard deviations, only the first is outside the range (15.4); the other two are outside it by 1.9 and 2.6.

- **The prediction failed for the 153 quantities at 139.57 MeV.** By the page's own rule, this alone doesn't tell why.
- **The likely reason was found after the comparison, so it isn't a test.** The corrected code keeps the fluctuation in the number of resampled simulated events. The earlier code divided it out, and the 40 don't have it (`spread/ANSWER.md`, section 2). `spread/PROOF-PAGE.md` describes a run that will test this. Its rules were bound on 28 December 2026, before the run; the run itself still needs a signed form.
- **What follows for the second part:** the mean pull is nearly |t| × R / √40. With R = 0.50, |t| = 3.6 gives only 0.29, below the limit of one half. (`spread/ANSWER.md` says 0.28, from the rounded 0.50.) Measured against the spread of the 40 instead, the ratios of EW21, J40 and EW20 would be 0.57, 0.54 and 0.49, so two of the three would be above one half.

## The words for the note: two versions
`words-1-FILLED.md.txt` holds the bound sentences of OUTCOMES-20261226b.md with the numbers filled in. `words-2-FILLED-3.md.txt` holds the sentences that the note uses. They differ because the bound sentences assumed equal spreads, and the question about the spreads came up only after the reading, from tier3-design. The outcome is A in both.

## Files
| file | what |
|---|---|
| `result.json.txt`, `result.txt` | the first program's output, unchanged; sigma, mean pull and t of every quantity, and the sha256 of all inputs |
| `second.json.txt` | the second program's output, unchanged. Its cell0 to cell15 are R00 to R15 |
| `second_calc.py` | the second program. It reads `contract.json` (`docs/orchestration/state/s5c/`) and `h2_definition.json` (`nd-unfolding/pv-ladder/readouts/`) from its own folder |
| `COMPARE-SECOND.md`, `compare_second.py`, `comparison.txt` | limits, program and output of the comparison. `python3 compare_second.py result.json.txt second.json.txt` repeats it |
| `words-1-FILLED.md.txt`, `words-2-FILLED-3.md.txt` | both versions of the words, by tier3-design, unchanged |
| `spread/PAGE.md`, `ANSWER.md`, `PROOF-PAGE.md` | loop-tests' bound page, its answer, and the rules of the run that will test it. The director bound `PROOF-PAGE.md` (0abd5fd2…) unchanged, so its opening lines still say "Draft 1, not bound" |
| `spread/prediction.json.txt`, `spread/measured.json.txt` | prediction (saved first) and measured spreads, unchanged. The three medians are `median_R` in `139.57 MeV, 153`, `139.57 MeV, 16` and `135 MeV, 153` |
| `spread/predict.py`, `measure.py`, `test_measure.py`, `check_formulas.py` | the programs of the page |
| `spread/look.py`, `look2.py` | what was looked at after the comparison; section 2 of the answer |

The programs in `spread/` are as they ran. They read `prediction.json` and `measured.json` without the ending `.txt`, take `second_calc.py` from a folder `../second`, and read files that aren't in the repository.

The products aren't in the repository. Each one's sha256 is in `result.txt`.
