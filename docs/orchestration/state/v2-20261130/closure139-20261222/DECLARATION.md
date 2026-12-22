# DECLARATION CLOSURE-139 (BOUND, rev 3): closure tests of the five-observable result at 139.57 MeV

**By** tier3-design, 2026-12-22. Read by limitation-resolver at rev 2. **Bound by the director on 2026-12-22** (ruling CLOSURE139-BIND-1222) as rev 3, sha256
`870badfd926442f35dfa881c7ea47c41c4605be04e2f07da8b34e49ad2cc5340`. Only the title and this paragraph have changed since.
**Nobody opens a result before this is bound.** The jobs may run earlier.

**CANNOT AUTHORIZE:** a run, a fetch or a NERSC contact; note text; any change to version 2.
**No version 2 number depends on any result here,** whatever it shows.

Repository facts were read at origin/main `7bbaf911d8593371b9a1f4b1a0c47843f722b312`, and the task list at `695fc2dcd03995f0c42237c42ea1c321ec23c7c4` (PR #2642).
`P` = `docs/orchestration/state/measurement-paper/5d-community-20261024`. `S5E` = `docs/orchestration/state/s5e`.

## 1. What is run

| test | truth | pseudo-experiments | seeds | lines of the task list |
|---|---|---|---|---|
| **nominal** | the starting simulation itself | 40 | 816000–816039 | 5–12 |
| **tilt** | momentum transfer tilted at fixed available energy and W (`q3_given_eavail_w`, amplitude 0.3) | 20 | 817000–817019 | 13–16 |

- **Task list:** `P/ensemble-20261207/small139-20261222/tasks-139.tsv`, sha256 `853f0a1f32964063f6f316923b7d40da86fb60ba434d79e8b4806910807f168e`. Its lines 1–4 are other work and are not covered here.
- **Same as at 135 MeV:** the program and its settings (`s5e_candidate.py --candidate R`, five iterations, estimator seed 42), the two truths' formulas, and the number of pseudo-experiments.
- **Changed:** the two input files, now `3fcf34c2…` (events) and `d1ea28f5…` (background) with available energy at 139.57 MeV, and the seeds. The tilt keeps its formula. Its values are computed from the new available energy.
- **Why new seeds:** the old ones would give nearly the same random draws as at 135 MeV, and those draws already passed the nominal test there. note-exec found no earlier use of the new ones. Its search didn't cover
  protected files or scratch files that were never committed. cov2d's answer, "clash" or "no clash", is due before the GO.
- **Cells:** the sixteen cells of `nd-unfolding/pv-ladder/readouts/h2_definition.json` (`b6790761…`), and only those. The finer cells in the files are not read under this text.

## 2. Which 135 MeV conditions carry over

| 135 MeV condition | source | here |
|---|---|---|
| **nominal:** no cell with a mean residual beyond 3.6 standard errors | `S5E/contract-amendment-3-candidate-R-and-assessment.json` (`f6d3791c…`), C3 | **word for word.** The standard error comes from the 40 pseudo-experiments, so no covariance is needed |
| nominal: no cell with a mean pull above 0.5 and beyond 3 standard errors | the same, C3 | **can't.** A pull needs an uncertainty from 100 resamplings of one nominal pseudo-experiment. Those exist only at 135 MeV |
| nominal: spread of the pulls, joint distance, width | the same, A2 and A5 | **can't,** for the same reason |
| stability under another estimator seed or row order | the same, A3 | not part of this rerun |
| **tilt:** listed if any cell has \|z\| above 2, or if the χ² probability is below 0.01 | `P/FD-F0-DECLARATION.md` (`f60336d4…`) section 4 and `P/FD-F0b-DECLARATION.md` (`f2727f38…`) | **the rule word for word; its covariance can't** (section 4) |
| **nominal, graded against the covariance:** the tilt's rule, with no generator left out | `P/FD-F0-DECLARATION.md` section 4, group "prior" | **the rule word for word; its covariance can't** (section 4) |
| both grades with only the statistical and model-spread terms ("model-only") | the same | dropped. At 135 MeV it was descriptive, with no trigger |
| fraction of the shift still missing (ρ) | `P/FD-PRR-DECLARATION.md` | **can't.** It is defined on noise-free runs from another study. The note's values stay at 135 MeV, labelled, until that study is rerun |
<!-- absence-ok: this table says which 135 MeV conditions this rerun can apply, and why; the 135-only inputs are named in each row -->

**What dropping the pull condition loses:** very little. It needed |t| above 3, and anything above 3.6 already fails. So it could only have added cells with |t| between 3 and 3.6.
The record names any such cell, with no rule on it.

## 3. The nominal test

For each pseudo-experiment and cell, the residual is `r = unfolded / truth − 1`. With the mean and the spread over the 40 (n − 1 in the spread), `t = mean / (spread / √40)`.

- **Meets the criterion:** |t| is at most 3.6 in all sixteen cells.
- **Misses it:** |t| is above 3.6 in at least one cell.

**How sharp it is.** With no true offset, one of the sixteen cells exceeds 3.6 about 1.4% of the time (Student t, 39 degrees of freedom, cells taken as independent). At 135 MeV the standard errors were 0.019% to 0.036% of a cell, and the
largest |t| was 2.10. With errors like those, a true offset of about 0.07% to 0.13% is found half the time. **A miss can therefore be real and still far too small to matter,** so its size is always given with it.

**This can be read as soon as the text is bound** and all 40 files have passed their form check.

## 4. The tilt, and the nominal truth's grade

**The rule, unchanged.** `b` is the mean of `r` over the 20 pseudo-experiments, and `N` is their covariance divided by 20. `C` is version 2's covariance on the sixteen cells, relative to version 2's central values.
- Per cell: `z = b / √(C + N)`, from the diagonal.
- Jointly: `χ² = bᵀ (C + N)⁻¹ b`, with 16 degrees of freedom.
- **What `C` contains:** at 135 MeV its terms grew in stages (F0, then F0b with the detector-response term, then the run-period term). Version 2 uses the last stage, and so does this text.
- **Exceeds the criteria:** any |z| above 2, or a probability below 0.01. **Within them:** neither.
- The whole covariance is used, because the tilt is not one of the generators in the model-spread term.
- **Printed beside, with no trigger:** the same grade with NuWro left out of the model-spread term, as declared at 135 MeV.
- These are triggers for saying something in the text, as at 135 MeV. They are not a coverage test. The bias is fixed, not random, so the probability only describes its size.

**Which covariance.** Version 2's own, and never the 135 MeV one.
- **The test** uses it *without* the added fluctuation term. The note's present sentence on the tilt is about that one ("the uninflated covariance").
- **Beside it,** the same numbers *with* the term. Both are reported, and each is named.
- **Which file and key.** In version 1's layout, which version 2's chain is set up to reuse:

| matrix | file | key |
|---|---|---|
| without the term (the test) | `cpl_block.npz` | `C_total_plus_C_resp_plus_C_PL5D` |
| with the term | `vf_block.npz` | `C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e` |

- **Not `C_total` from version 2's assembly.** It lacks the detector-response, run-period and fluctuation terms.
- The sixteen central values (`f`) are in both files, so the reader takes them from there. **No program here sums version 2's central values over an axis or a cell.** If version 2's files turn out different, the director's line (below) names the right ones.

**Order.** The tilt files stay closed until version 2's covariance is final and the director has added one line to this text with both files' names and sha256s.
That way nobody sees the tilt's bias while the covariance could still change. The form check may open the files before that. It reads names, hashes, headers, shapes and whether the values are finite, and prints no value.

**The nominal truth is graded by the same rule,** with its 40 pseudo-experiments in place of the tilt's 20, and no generator left out. The matrices, the two results (without the term as the test, with it beside) and the order are the tilt's.
- This grade is read at the same time as the tilt's. The 3.6 test in section 3 can be read earlier. That doesn't change this rule, which is fixed now.
- It asks another question than section 3: not whether an offset can be seen, but whether it matters next to the uncertainty. At 135 MeV the largest |z| was 0.01 with or without the term, and the probability was 1.

**The tilt at 135 MeV, for comparison:** without the term, the probability was 9 × 10⁻⁶ and the largest |z| was 1.55, so the tilt was listed by its probability alone. With the term, they were 0.13 and 1.48, and it was not listed.
The 9 × 10⁻⁶ includes the run-period term (`P/FD-CT-5B-ADDITION-REPORT.md`). `P/FD-F0b-REPORT.md` prints 6.4 × 10⁻⁶, from before that term. Both are right for their stage.

## 5. No mixing of the two definitions

- A 139.57 MeV result is graded only against version 2's covariance, and a 135 MeV result only against the 135 MeV one.
- The two may stand side by side, each labelled with its mass and its covariance.
- Their difference is never quoted as the effect of the pion mass. The seeds and the covariance differ too.
- The two sets of pseudo-experiments are never pooled.

## 6. What each result lets the text say

| result | the text may say |
|---|---|
| nominal meets | "When the truth is the prior, the sixteen cells meet the closure criterion (no mean residual beyond 3.6 standard errors)", now for 139.57 MeV |
| nominal misses | how many of the sixteen cells miss the criterion at 139.57 MeV, the largest mean residual in percent and in standard errors, and that all sixteen met it at 135 MeV. Once version 2's covariance is final, also the residual over that cell's uncertainty. **The sentence that the cells meet the criterion goes** |
| nominal within the bias criteria | that any mean offset at the prior truth is small next to version 2's uncertainty, with the largest \|z\|. This doesn't replace the 3.6 sentence, and it doesn't undo a miss |
| nominal exceeds the bias criteria, with or without the term | that the unfolding is biased by more than the criteria allow even when the truth is the prior, with the cells and both covariances named. **No sentence may then say that the method closes.** It goes to the director at once as a possible fault, because at 135 MeV the largest \|z\| was 0.01 |
| tilt exceeds, without the term | the tilt exceeds the bias criteria at 139.57 MeV when compared with the uninflated covariance, by its probability, by named cells, or by both |
| tilt exceeds, with the term too | the same, and that the added term does not cover it |
| tilt within, without the term | the tilt's bias is within the criteria at 139.57 MeV, and exceeded them at 135 MeV. **It may not say that the bias is gone:** the largest residual is given |
| nominal or tilt exceeds only with the term | can't happen if the files are right: the term only widens the covariance, so χ² and every \|z\| can only fall. The reader stops, and it goes to the director as a fault |
| not read yet | tested at 135 MeV, not yet at 139.57 MeV |
<!-- absence-ok: this table fixes what the text will say for each possible outcome; it does not claim that a result is missing -->

- **Never, from these results:** that the uncertainties cover the truth, that the method is unbiased, or that it is validated for real data. The pseudo-data and the unfolding share one detector simulation.
- **Nor why the tilt's shift is lost.** The note's sentences on the cause, and on agreement at detector level, come from other 135 MeV studies and stay labelled as such.
- A miss changes no version 2 number and starts no retuning. The director hears of it first. If something already printed is wrong because of it, that goes to Joseph.
- **The full result is committed, whatever it shows.**

## 7. The rest of the family

The other closure and generator-shape reruns use section 4's rule, without a new declaration. **Each enters by one added line, bound by the director before its results are opened,** which gives:
1. the truth, its 139.57 MeV ratio file and that file's sha256;
2. the task list's sha256, and seeds not used before;
3. the generator family left out of the model-spread term, from this table.

| truth | pseudo-experiments at 135 MeV | left out of the model-spread term |
|---|---|---|
| NuWro shapes, W1 and W3 | 20 each | NuWro |
| GENIE 2p2h shape, W2 | 20 | GENIE with MEC |
| GiBUU available-energy shape (Stage 0c) | 20 | GiBUU |
| full generator truths: NuWro, GENIE with MEC, GiBUU hybrid | 16 each, noise-free, on different halves of the simulation | its own |
| full generator truths: GENIE without MEC, MINERvA Tune v1 | 16 each, the same | nothing. GENIE with MEC left out is printed beside the first, with no trigger |
| NuWro closure | 1, noise-free (`N` = 0) | NuWro |
| GENIE v3 tunes G18 and AR23 | 20 each, and 1 noise-free closure each | nothing. GENIE with MEC left out is printed beside, with no trigger |

- **Why leave a generator out:** version 2's covariance contains the spread between generators. Testing a generator against a covariance that already holds its own shift would prove little. This is the 135 MeV rule (`FD-F0-DECLARATION.md` section 4).
  The result with nothing left out is printed beside it, labelled as such.
- **G18 and AR23 are also the coverage run's truths.** Their results here stay closed until the coverage run at 139.57 MeV (LL5D-139) has been graded, because that text allows no look at the bias at these truths before all its pseudo-experiments exist.
- **Not in the family:** the six reweighted alternatives P1r to P3g. At 135 MeV they were descriptive only, and they belong to the joint generator tests.
- **The note's GiBUU sentence** is about the hybrid truth, so only that row can update it. The available-energy shape can't.
- **What each may say:** at this truth, the bias is within the criteria or exceeds them, with the named cells and the covariance used. Truths of one generator are not counted as separate confirmations.
- **How many:** the text gives the number of truths tested and the number that exceed the criteria, not only the ones that do.
- **A different rule, number of pseudo-experiments or truth formula needs its own declaration.** So do the coverage run, the ρ study and the step-by-step tests.

## 8. Reading

- **All or nothing:** a test is read only when every one of its files exists and has passed the form check. A crashed pseudo-experiment is rerun with its own seed. It is never replaced or left out.
- **One read each.** The nominal files are read twice, by two fixed rules: section 3's, then section 4's. No pseudo-experiments are added afterwards.
- **Two programs.** `nd-unfolding/fd_f0_regrade.py` loads version 1's covariance first and grades all of its truths, so it can't be used as it is.
  - *The 3.6 test:* a small reader that opens no covariance.
  - *The nominal grade, the tilt and the family:* a reader with 135's own formulas and version 2's files.
- **Before either opens a real file:**
  - it reproduces committed 135 MeV values: the nominal t in each cell from the committed means and standard errors, and the tilt's largest |z| (1.553 and 1.484) from its committed means, standard errors and the two 135 MeV matrices. This check
    may use a 135 MeV matrix, because it grades a 135 MeV result;
  - on made-up files, a planted offset well above the limit is reported in the right cell, and none is reported without it. A missing file, a wrong input sha256 or a 135 MeV pseudo-experiment stops it;
  - someone other than its author reads it.
- **It prints** the mean residual, standard error and t per cell; for the nominal grade and the tilt also z, χ² and the probability for both matrices; and the sha256 of every input. It prints no version 2 central value.
