# ADDITIONAL READING of LL5D-139's pseudo-experiments: the five hadronic spectra with the reported uncertainty (draft 3)

**By** limitation-resolver, 30 December 2026, at the director's decision of 29 December 2026, 03:10Z, for the director's binding. `review` reads it first; ops-director or science gives the second yes, whoever knows none of these results.
**It must be bound before anybody opens a product of the 205-bin test's 3,900 new replicas,** and before the joint result of the two pairs (Amendment 4 to LL5D-139) is known to anybody who writes, reads or binds it.

**Purpose.** The bound tests ask how often the error bars cover the truth without three terms that the reported uncertainty has: the scaling of the fluctuations, the energy response and the run periods. This reading counts the same 300 pseudo-experiments per tune with those terms added. No new unfolding.

**No verdict.** The bound rules, counts, limits and verdicts stay as they are. This reading has no limit, no "low" and no "pass".

**CANNOT AUTHORIZE:** a run, a fetch or contact with NERSC; opening a file; a sentence in the note; a change to a number, an error bar or a factor.

## 0. What was known when this was written

- **The author knows no coverage result at 139.57 MeV.** The author does know the results of the 135 MeV tests, those of the hadronic spectra included, and version 2's result on data. <!-- absence-ok: this says what the author knew, not that a result does not exist -->
- **The director, who decided on this reading and binds it, and coverage-139, who writes the program, know both gradings at 139.57 MeV with 50 replicas.** `review`, who reads this rule, knows them too. The director and `review` also know counts in the sixteen regions with the scaling added, and the director knows later studies of the same pseudo-experiments. That is why every choice is fixed here and the program makes none.
- **coverage-139 also proposed changes to the first drafts of these choices:** controls 1 and 2, the shares behind the two chances, and the condition for a joint count. It proposed them without naming a result. The five choices of section 2 have not changed since the first draft.
- **Nobody knows a count with 2,000 replicas,** a joint count of a pair at 139.57 MeV, a count of the five spectra with any of the three terms, or any count with energy response or run periods.
- So this is a reading whose method was fixed before its numbers were known, but not a blind one.

## 1. What is used

- **Pseudo-experiments, bins and errors** are those of the bound reading: 300 per tune, reading `all`; the tested bins of E_avail, q3, W, E_avail with q3 and E_avail with W, 96 in all, 34 and 42 of them in the pairs. The error of a pseudo-experiment is formed once and is the same in all three readings.
- **C_test** is the bound reading's covariance at each tune, with 2,000 statistical replicas (numbers 1 to 50 of the main run, 51 to 2,000 of the 205-bin test), as Amendment 4 defines it (sha256 `53d0e3995a20eaa9426b838c123f28c47ec41c5c0e2c03f5d556f03990785546`).
- **X** is the tune's noise-free unfolded result, **F** our result on data, in the same bins.

Three readings, always side by side:

| reading | covariance |
|---|---|
| (1) tested | C_test |
| (2) with the scaling | C_test + D_scal |
| (3) reported | C_test + D_scal + D_resp + D_per |

## 2. The five choices

**1. Scaling: the groups of eigenvectors come from the tune's own C_e.**
- C_e is C_test without the generators' spread, on the sixteen regions of the measurement, at that tune.
- `fluctuation_block` is called on it unchanged: ranks 1 to 4, 5 to 8 and 9 to 16, by falling eigenvalue. It gives V_F.
- D_scal = W (V_F - C_e) W^T. W[b, R] is the share of region R's cross section, in the tune's X, that lies in bin b.
- Why: version 2 did the same with its own C_e and took over only the factors. The reading has to test that recipe.

**2. Energy response and run periods: carried over from data as relative uncertainties.**
- D_resp: for each of the four particle groups, half the difference of its two data unfoldings, times X / F bin by bin; the product with itself, summed over the four.
- D_per: `p_block`'s relative covariance times X X^T.
- X / F is taken in the graded bins, not in finer ones that are summed afterwards. It is printed for each bin, because the assumption is stretched where it is far from 1.
- If X or F isn't positive in one of the 96 tested bins, `prepare` stops, before any count.
- Why: both are known only from data, and the bound tests carry the muon terms over in the same way. **It stays an assumption, and the result says so.**

**3. The factors are version 1's three, unchanged,** from `blocks5d.json`, sha256 `c465768b490acc96515c5340585b8ff1f14735254f269af605ffaf182ae521f9`. They are the ones in our reported uncertainty. None is measured again, left out or adjusted.

**4. Expected counts: the made-up errors have the scaling, but not the energy response or the run periods.**
- **Readings (2) and (3):** 2,000,000 errors per tune and spectrum are drawn from C_test + D_scal: the laws and the Gaussian part of the bound targets, plus D_scal as one more Gaussian part. They are compared with the covariance of each reading.
- **Reading (1)** keeps its bound target: the one that Amendment 4's program writes for 2,000 replicas (`target_used_2000` in single bins, where it gives no verdict). It isn't the target with 50 replicas. The low chance uses it as it is, because it is already lowered by three standard errors of its draws. The high chance uses the same target raised by three instead. For single bins the files hold only the lowered one, so the program calculates back from it, with the 2,000,000 draws behind it. The printed expected count comes from this reading's own draws from C_test, which `prepare` writes; it differs from the bound target only by the noise of the draws. Beside it stands the number expected if the errors have the scaling and the covariance doesn't.
- **Second number for (2) and (3):** the same with errors drawn from C_test alone. The first number is the main one, whatever comes out.
- Why the scaling is in the draws: it stands for scatter that pseudo-experiments showed beyond their covariance. If the reported uncertainty is right, that scatter is in these 300 too.
- Why the other two are not: the pseudo-experiments never vary them. So in reading (3) the expected count is higher where these two terms are large, and close to that of reading (2) where they are small. The laws that aren't Gaussian can move it either way. **Each count is therefore compared with its own expected count, not with 68.27%.**

**5. No scaling outside the sixteen regions.** A bin gets it only for the part of its cross section inside them. The part in the four unreported regions gets none, as in the measurement. Each bin's share inside the regions is printed.

## 3. What is printed

**For each spectrum, tune, bin and reading:**
- the covered count of 300, and sigma relative to the truth's mean;
- the expected counts of choice 4;
- the chance of a count this low and of one this high. For the low one the expected share is lowered by three standard errors of the draws, for the high one it is raised by three. Both shares are printed. Reading (1) takes both shares from the bound target, as choice 4 says;
- X / F, and each bin's share inside the sixteen regions.

**For each spectrum, tune and reading:** the lowest count, with every bin that has it.

**The joint count** is made where the bound reading allows one. Each reading needs the three conditions of Amendment 4, section 2, for its own covariance and at both tunes. If one fails, the output says "no joint count" and names it. The other readings aren't affected. **It gets the same numbers as a single bin:** expected counts and both chances, from the same draws. The boundary is the 68.27% quantile of chi-squared with as many degrees of freedom as tested bins.

**Also printed, without a rule:** the ratio of the eigenvalues on the two sides of each group's edge. Near 1, the grouping there is partly chance.

**Seeds:** `seeds-spectra.json`, sha256 `a079a92116c8f54d9250ed92c99f138c3ed2d7f701ba9fb0b30d618d6f7a8277`: two for each tune and spectrum, none used before.

## 4. How the numbers may be used

tier3-design words the sentences. These points bind them:
- **The three readings appear together, with equal prominence,** each count with its expected count. This holds whichever way they come out, and for every bin or joint test that is quoted.
- **A wider reading takes back no bound "low",** and none is called a confirmation, a validation or a test passed.
- **Beside readings (2) and (3):** "The scaling was measured with pseudo-experiments of these same two generator tunes, at a pion mass of 135 MeV. So this reading is not an independent test of it."
- **Beside reading (3) also:** energy response and run periods are carried over from data as relative uncertainties, which is an assumption; the pseudo-experiments never vary them, so the count is compared with the expected count beside it.
- **Each count is compared with its own printed expected count, never with 68.27%:**
  - near it: the count fits the assumed scatter. That is no evidence that the energy response and the run periods have the right size;
  - above it: less scatter than assumed, for example because the scaling is too large here, or chance;
  - below it: more scatter or more bias than assumed, or chance.
- **Counts can't fall from reading (1) to (2) to (3),** apart from rounding, because the added terms only widen the error bars. So a rise is automatic and says nothing by itself. Wherever two readings are compared, the text says this.
- **Any statement about a spectrum gives its lowest bin** at each tune and in each reading, with its expected count and all ties. A low bin never stands only in the table while the text quotes others.
- **If the note quotes any number of this reading, it describes the reading** by these points. If it quotes none, it says that the reading exists and points to the table.
- **The chances hold for one count at a time.** Each reading has 96 bins at two tunes. If everything were right, on average up to about 5 of these 192 counts would still have a chance of 2.5% or less of being this low. It can easily be more, because neighboring bins move together. So a small chance in one bin is no finding by itself, and the number of such bins is given with it.
- **No cause is named from the difference of two readings.** It shows what the wider error bars do to the count, not that a term is right.
- **Every statement carries:** two GENIE tunes, 139.57 MeV, 300 pseudo-experiments per tune, 2,000 statistical replicas, and this: "The rule was fixed before these counts were known, but after the gradings with 50 replicas. People who decided on it, reviewed it and bound it knew those gradings and also counts in the sixteen regions with the scaling added."
- All bins are in one committed table, whatever they show.

## 5. Controls, each a stop with nothing written

1. **The bound reading comes back.** With the three terms off, the covariance in the program is the same to the last bit. Against the files of Amendment 4's program: the same counts, and sigmas to 1e-12.
2. **On data, the terms are version 2's.** With F in place of X, and "to 1e-10" always of the full reported sigma:
   - the sigmas of D_resp and D_per in every filled bin of the five spectra;
   - both whole matrices on the sixteen regions;
   - D_resp of each pair, summed over one observable, against the single spectrum.
   For D_per, the elements between two bins of a spectrum are checked on the sixteen regions only, because version 2 commits no such matrix.
3. **Version 1's C_e gives version 1's V_F,** to 1e-12.
4. **The five spectra made from sets of grid cells are the bound ones,** to 1e-12.
5. **The draws match the covariance they are drawn from** (`check_matched`). V_F - C_e has no eigenvalue below -1e-12 of its largest, and none of the sixteen modes is lost.
6. **On made-up files, an error planted in each term and each choice is found.** Among them: groups from the data's C_e; X / F left out or turned over; D_scal missing in the draws; D_resp put into the draws.

Every file is at its sha256, and the class verdicts of the main run, the repeated variations and the new replicas are PASS. The eight repeated replicas equal the main run's bit for bit.

## 6. Limits

- **The pseudo-experiments vary neither the energy response nor the run periods.** Reading (3) can show that the reported error bars are too small here. It can't show that these two terms have the right size.
- **The factors and the counts share the two tunes.** Other truths, NuWro or GiBUU for example, aren't tested.
- **The replicas are finite.** With 2,000, each statistical error is uncertain by about 1.6%, and the eigenvectors behind the scaling carry noise too. The expected counts take the covariances as exact.
- **The spectra share their events** with each other, the muon bins and the sixteen regions, and the three readings share their pseudo-experiments. No two of these results are independent.

## 7. Order

1. `review` reads this text, the second yes follows, and the director binds it by its sha256. It goes to main unchanged.
2. The program is `reported139.py` (#3115), with review's four changes (REVIEW-3115.md) and review's word on them, merged. **The merge commit and the program's sha256 stand in a line of the director before the result of the pairs is opened.**
3. Control 2 may be tried alone earlier, if the director allows it: it needs only data and version 2's committed files, no replica and no pseudo-experiment. It prints pass or stop and no value.
4. **The bound joint test of the two pairs is run first,** because control 1 needs its files. **This reading is then run whatever that result is.** If it isn't run, that and the reason are committed.
5. **prepare:** the covariances, the conditions and all expected counts are written, with their sums, before an error of a pseudo-experiment is formed. **read:** one run, on the prepared files. It stops if a covariance or a program differs from that step.
6. The sha256 and size of the output are committed before anyone reads it. The director opens it first. The output itself is committed after that, because the repository is public.

**After a stop** nothing of the reading is printed. A fault in the program is repaired and read by `review`, with a new line from the director. The output lists every such repair, with what was known by then. **No choice, seed, bin or factor of this rule changes after it is bound.** If one has to, that is a new rule, and the output says what was known by then, the joint result of the pairs included. If a fault is found after the output was opened, both outputs are committed and named.

**Sums of bins** (the numbers that Secs. 5.1 and 5.2 quote) aren't part of this rule. They get a page of their own, also bound before a new replica is opened, or they are not read in this way.
