# CLOSURE-139, second part of the nominal criterion, at 139.57 MeV

**By** note-exec, 2026-12-26. Second reader: limitation-resolver. It is bound once the director has named its sha256 in writing. It adds one test to `DECLARATION.md` (534643a6…) in `docs/orchestration/state/v2-20261130/closure139-20261222/`, which left this part out because the resamplings didn't exist.

**This text holds no result.** It also gives no value that is already on record, because the second reader may not know them.

**CANNOT AUTHORIZE:** a job, a fetch or any NERSC contact; note text; a change to version 2. No version 2 number depends on the outcome.

`S5E` = `docs/orchestration/state/s5e`. `ENS` = `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207`.

## 1. The rule, unchanged

C3 of the 135 MeV contract (`S5E/contract-amendment-3-candidate-R-and-assessment.json`, f6d3791c…): "no reported functional with |mean residual|/SE > 3.6, and none with |mean pull| > 0.5 and |t| > 3".

The first part has been read. This text is about the second: **a quantity misses it if |mean pull| > 0.5 and |t| > 3, both strictly.** It is applied to the 153 quantities of `s5c_coverage.reported_functionals` and to the sixteen cells, as two sets.

**Terms,** as in `nd-unfolding/s5e_analyze_candidate.py` (cc00829e…):
- For pseudo-experiment i, `u_i` is the unfolded and `v_i` the true value of a quantity.
- `t` is the mean of `u_i/v_i - 1` over the 40 nominal pseudo-experiments, divided by its standard error (n - 1 in the spread).
- `sigma` is the standard deviation (n - 1) of the quantity over the 100 resamplings. One sigma for each quantity, in cross-section units.
- `mean pull` is the mean of `(u_i - v_i)/sigma` over the 40.
- "Ratio" means |mean pull|.

## 2. What was known when this was written

- The mean residuals and `t` at 139.57 MeV are on record for both sets. The author of this text and tier3-design have read them, so both know which quantities this part can concern.
- The standard deviations at 135 MeV are known, and with them an estimate of each ratio.
- tier3-design wrote the note's sentences for every outcome knowing all this (`OUTCOMES-20261226b.md`, b1a8d3a06b5ee1a752bbb69608b04563fdfa81f333d11a5168073d039943ac50; earlier versions, 1cb36670… and 099a5c9f…, no longer apply).
- Only the new standard deviations are unknown. The rule is older than every 139.57 MeV number.

## 3. How much this test can tell

With 40 pseudo-experiments the two halves of the condition are nearly the same number:

    ratio = |t| x (spread of the 40 pulls) / sqrt(40), up to rounding-size terms

- Checked on the committed 135 MeV receipt (`S5E/cand/assess_receipt.json`, 84266e30…): the two sides agree within 0.0016 for all 153 quantities.
- If the resamplings scatter as much as the 40 pseudo-experiments do, the ratio is 0.47 at |t| = 3, 0.50 at |t| = 3.16 and 0.57 at |t| = 3.6.
- A quantity that met the first part and has |t| > 3 therefore lands close to 0.5 by construction. Roughly, it misses with a chance of 40% just above |t| = 3 and 80% just below 3.6. This assumes normal scatter and a correct sigma; it uses no result.
- So this part adds little about the size of a bias. What it adds is whether the resamplings give a larger or a smaller spread than the 40 pseudo-experiments.
- **The rule is not changed because of this, and the run is not dropped.** The rule was fixed before. Changing it or leaving the run out now, with `t` known, would be a choice made after seeing results. The director decided this on 26 December 2026.

## 4. The run

| | 135 MeV (task lines `k5_b1` to `k5_b96` of `S5E/cand-dev-tasks.tsv`, eda66fde…) | here |
|---|---|---|
| program | `s5e_candidate.py --candidate R` | the same |
| settings | negweight-refined, truth nominal, amplitude 0, five iterations, estimator seed 42 | the same |
| lines | 20, five resamplings each | the same |
| pseudo-experiment | seed 700000 | **seed 819000** |
| resamplings | seeds 1 to 100 | **seeds 819001 to 819100** |
| inputs | the two 135 MeV files | `3fcf34c2…` (events), `d1ea28f5…` (background), as for the 40 |
| code | before the fix of KNOWN_ISSUES 113 | **1a08792570e688c0ff428a5d0c57848559b49531, with the fix**, as for the 40 |

**Why seed 819000.** At 135 MeV, the resampled pseudo-experiment was declared beforehand and was *not* one of the 40 that were tested (800000 to 800039). It was the first of an earlier set. At 139.57 MeV there is no earlier set, so one new nominal pseudo-experiment takes that place. The seed was fixed in this text before the pseudo-experiment existed. It isn't one of the 40 (816000 to 816039), so sigma doesn't share their random draws.

**Why new resampling seeds.** The old ones would reuse the random streams of the 135 MeV resamplings.

**Are the seeds unused?** The search for 819000 to 819999 written as a seed, in the campaign's state folders and `nd-unfolding` on main, found only event numbers, energies and file counts. They lie in s5e's range for this estimator (800000 to 819999). Not covered: the search tool's protected list and files that were never committed. cov2d's answer of 26 December 2026: no clash. None of 819000 to 819100, 10,819,001 to 10,819,100 and 20,819,001 to 20,819,100 (the resampling program's other two random streams) is used as a seed on main, in the folders of the 2D covariance or in the hub. cov2d can't see inside files at NERSC. The closest neighbors are 818000 to 818319, the four new test truths.

**Why the fixed code.** The old code divided each resampled result by its own resampled completeness. That is a known fault in exactly the quantity this run is for. Version 2's covariance and the 40 pseudo-experiments use the fixed commit. The director approved it on 26 December 2026, in place of the earlier order to use the code of the 135 MeV run. It is the only departure from that code. It means that the new sigmas and those of 135 MeV differ by the fix as well as by the pion mass and the seeds, so **their difference is never quoted as an effect of the pion mass.** Which way the fix moves the ratios isn't known to the author.

## 5. When the run is valid

All of these, checked without showing a cross section:
1. 100 files with exactly the expected names, one for each resampling seed. The program first writes a temporary file `boot_b<seed>.npz.partial-<number>.npz` and renames it when it is complete. A stopped line can leave such a temporary file. It is not counted, not fetched and never read.
2. Each records candidate R, the settings above, pseudo-experiment 819000, its own resampling seed, the two input checksums, and the program checksums of 1a087925.
3. The same shape as the 40 files, every value finite, the true cross section identical in all 100.
4. No two of the 100 unfolded results are identical, and no quantity has a sigma of zero.

**A resampling without a file** (crash, time or memory limit) is run again with its own seed, on its own GO, at most twice. The repeat uses the same code, inputs and settings, the same kind of node (NERSC's Perlmutter CPU nodes), 32 threads per line and eight lines side by side, as in the first job. That repeat also remakes one resampling that had passed. If the remade one isn't bit-identical, nothing is read and it goes to the director.

**A file that exists but fails a check** is not repeated. The run is then not valid, nothing is read, and the director decides.

**No resampling is left out or replaced, and none is added.** Fewer than 100 valid files is outcome E of `OUTCOMES-20261226b.md`.

## 6. The reading

One read, by a program that is on main, tested and read by someone other than its author before the 100 files are opened. It uses the functions of `read_nominal.py` and `read_nominal_153.py` in `nd-unfolding/closure139/`.

1. It checks the 40 nominal files against their recorded checksums, works out the mean residuals and `t` again for both sets, and compares them with the two committed `result.json` (153 quantities: 1517766f…; sixteen cells: f6cda105…), with one set of limits for both: 1e-12 for a mean residual and its standard error, 1e-7 for `t`, all absolute. These are the limits that `read_nominal_153.py` uses for the sixteen cells; the committed file of the 153 is compared the same way. **If they differ, it stops without showing a number. That is a fault, not an outcome.**
2. It checks the 100 files as in section 5.
3. It computes sigma and the ratios, applies the rule to each set, and names outcome A, B, C or D.
4. It says whether sentence N applies, **for each set by itself**, and names the set: a set that meets the second part gets N if its largest ratio among quantities with |t| > 3 is 0.43 or more; a set that misses it gets N if every ratio that misses is 0.57 or less. A clear miss in one set thus can't hide a close call in the other. **N never changes the outcome, and no second set of resamplings is run because of it.**
5. It writes the largest ratio over **all** quantities of a set, whatever their `t`, for three sets: the 153, the sixteen cells, and the 42 (E_avail, W) cells among the 153. These are for the text only, with two decimals, rounded up. They play no part in the rule or in N.
6. It writes the ratio, `t` and sigma of every quantity, and "no quantity with |t| > 3" for a set where that is so.

**Tests before the read,** on made-up files: a planted miss is found in the right quantity and set; ratios of exactly 0.5 and `t` of exactly 3 are no miss; each of the outcomes A to D comes out, and N in each set with and without the other; a missing file, a wrong checksum, a wrong seed, a repeated file and a changed record each stop it. The 135 MeV second part, recomputed from the committed 135 MeV receipt, gives that receipt's verdict.

**Then someone who wrote none of it recomputes sigma and the ratios independently.** No sentence is written before both agree.

**Not read here:** the spread of the pulls, coverage fractions, the joint distance and the width comparison (A2 and A5 of the contract). The new files would allow them. They need a text of their own before anyone computes them.

## 7. What the note says

`OUTCOMES-20261226b.md`, at the checksum in section 2, has the sentences for A to E. They are used as written there, and nothing else is said. The main text gives only the size of the offsets, in the same words for A to D. "Met" and "missed" stand in the records document, which also says what sections 3 and 4 say about this part of the criterion and about the corrected resampling. The new main text replaces sentences that Joseph has read, so it needs Joseph's yes. Results are committed in full, whatever they show.

## 8. Who may know the result

- **Until both calculations of section 6 agree:** only the director, tier3-design, note-exec and whoever recalculates it.
- **After that** it goes on main. It stays closed to COVFIX, tune-generator and data-truth.
- The 100 files go into a closed folder that exists before the fetch. limitation-resolver runs submit and fetch, and those print names, checksums and verdicts of the form check only.

## 9. Cost

Measured in job 63727618 (small139, same commit, inputs, settings and node type): a line of five nominal pseudo-experiments took 1,516 to 1,567 s with eight lines side by side. The 20 lines here are three rounds, about 78 minutes, **about 1.3 node-hours on one CPU node. Limit: 2.5.** A resampling repeats the fit of a pseudo-experiment. Its own time hasn't been measured for this estimator at 139.57 MeV on this node type, so the first round's times are in the log.
