# Tests T1j and T1g: does the method cause the misfit, or a wrong simulated hadron response?

science, 23 December 2026. Written before the run and before the truth for T1g was calculated. Approved by the director (CAUSE-RUN-1223): one job with everything for at most 1.2 node-hours, or two jobs for at most 1.0 and 0.8. bias-plan builds the program, `review` reads rules and programs, the director signs.

**Known beforehand:** T1, T1e, T1h, T1f, T1i, and from the October run that a changed response moves the unfolded result by up to 0.4σ (single particles) or 0.97σ (whole recoil ±4%).

## What runs
**T1j, our data, nothing unfolded again.** Our data were unfolded with the normal response and with ten changed ones. Each result is passed back through **its own** response and compared with the counts minus **its own** background.

**T1g, fake data.** All unfolded with the normal response and version 2's settings (five observables, 5 iterations, 100 trees, 8 leaves), without random noise and without background. Fake data and unfolding use the same simulated events.

| part | truth | response in the fake data | |
|---|---|---|---|
| C | the simulation | normal | control |
| B1 | the new truth | normal | the method alone |
| B2 | the new truth | normal | B1 continued to 10 iterations |
| B3 | the new truth | normal | missed events get their true weights |
| B4 | the simulation | ten changed ones | a wrong response alone |
| B5 | the new truth | ten changed ones | both |

**The changed responses:** T1j has protons, mesons, electromagnetic, other and cross-talk, each up and down. T1g has the first four and the whole recoil, each up and down.
**The new truth** is the test spectrum of T1l (T1l-RULES.md), if it's like our data in the sixteen cells and in E_avail × W. Otherwise B1, B2, B3 and B5 are dropped. No spectrum of the withdrawn test T1k is used.

**Two jobs are possible.** If `review` hasn't confirmed T1l by the time everything else is ready to launch, the first job runs without the new truth: T1j, C and B4. The other parts then follow in one second job. **C runs in both jobs,** and every part is read against the C of its own job. Rules and limits are the same either way, and the results of the first job change nothing in the second.

**Order:** C, B1 and B4 first, then B2, B3, B5.
**Parts are read one by one, and only if complete.** The whole recoil ±4% forms parts of its own, "B4 recoil" and "B5 recoil". If one case fails, only its part is lost. B1 counts as complete after iteration 5.

| part | needs |
|---|---|
| T1j | the normal and all eight particle changes; cross-talk is printed if it's there |
| B4 | C and its eight particle changes |
| B1 | C |
| B2, B3 | C and B1 |
| B5 | C, B1 and its eight particle changes |
| B4 recoil, B5 recoil | as B4 and B5, only described |

## Sizes and their sources
| change | size | source |
|---|---|---|
| protons, mesons, electromagnetic | 3.5%, 5%, 3% | the uncertainties in MINERvA's own event files, the same as in MINERvA's public analysis code. By our records they agree with test beam data (arXiv:1501.06431, agreement of about 3 to 4%) |
| other, cross-talk | 20% each | the event files; for "other" also the public code. **We know of no measurement behind them.** |
| whole recoil | 4% | chosen in our group for an exploratory study, at the level of agreement in the test beam (0.35 to 2.0 GeV/c). **Not a MINERvA uncertainty** |

I took these from our records and didn't check them again in the paper or the code. No size comes from our misfit.
**Beside every result that depends on "other", cross-talk or the whole recoil** stands: "size from MINERvA's files, no measurement known" or "size: our own choice".

## What is calculated
Three sets of bins: the **sixteen cells**, **E_avail × W** (T1h's 41 used bins) and the **muon bins** (T1's 205). For each result and set, with the totals taken out:
- **misfit** m = counts / fold − 1 per bin; e = its statistical error, always the one of our data with the normal response
- **X** = Σ m²/e²; **distance** Z = the same for the simulation before unfolding; **q** = √(X/Z)
- **L** = the 3σ limit for n bins (36.2 for 16; the program calculates the others)
- **likeness** of two misfits: 1 = the same pattern, 0 = nothing in common

**m₀** is our data's misfit with the normal response (T1j).

### Combining the four particles
Protons, mesons, electromagnetic and other are changed together, by z standard deviations each. Per particle, D = half the difference between the up and the down misfit, and K = their average minus the misfit without a change.
- **T1j:** which z makes m₀ + Σ z·D smallest?
- **B4:** which z makes m₀ − Σ z·D smallest, with D from the fake data?
- **B5:** the same as B4, with B1's misfit subtracted from m₀ first

Each z stays between −2 and 2. **Four free numbers,** the same in every bin of a set. Cross-talk and the whole recoil aren't in the combination; they are printed alone.
**Share explained** = 1 − (X that remains) / (X of m₀).
- **Small effects:** if the X of a particle's D is below L, only this particle is left out of the combination.
- **Beyond one standard deviation** nothing was simulated. So the fit is repeated with the square term, z·D + z²·K. If the reading changes, it is "can't tell".
- **If a z ends at ±2,** the sentence says so.

### How much would chance explain?
Four free numbers always reduce the misfit, even with meaningless patterns. Misfits are smooth from bin to bin, and smooth patterns easily resemble each other. My first limits ignored that and were far too low (`review`). So the program calculates the limit:
- **2000 random smooth patterns** per set, seed 20261224. Each is a sum of random numbers, one per bin, smoothed over neighbouring bins, with the total taken out and scaled to the X of m₀.
- **Smoothing:** weights exp(−d²/2), d = distance in bin numbers, over all variables of the set. For the sixteen cells, the pattern is made in T1h's boxes and averaged over the boxes of each cell, weighted with the counts.
- Every pattern is fitted like m₀: with the job's own D and z between −2 and 2.
- **c95 and c99** are the shares that 95% and 99% of these patterns stay below. They are calculated for T1j, B4 and B5 separately and printed before the readings.

## Readings, separately for each set. The first rule that applies counts

**T1j and B4 (share explained)**
| reading | rule |
|---|---|
| **explains at least half** | at least 50% and at least c99 |
| **explains a part** | at least c99, but less than 50% |
| **no sign** | below c95 |
| **can't tell** | everything between |

If c99 is above 90% in a set, the combination can't decide anything there: "can't tell" for this set, whatever the share. **If that happens in the sixteen cells or in E_avail × W, there is no main sentence about the response at all,** and nobody looks for another way afterwards.

**B1 (the method alone)**
| reading | rule |
|---|---|
| **misses like the data** | X above 2L, q at least half of the data's q, and likeness with m₀ at least 0.7. By chance, smooth patterns reach 0.7 in 4 to 9% of cases (`review`) |
| **misses, but in another pattern** | X above 2L and q at least half of the data's, likeness below 0.7 |
| **fits** | X at most L |
| **misses less than the data** | everything else |

If Z of the new truth is so small that half of the data's q would stay below 2L: can't tell.

**B2 and B3,** only if B1's X is above 2L: X falls by at least 50%: **a main reason for the method's misfit**; by less than 10%: **not a reason**; otherwise **a part**. The method's misfit isn't automatically our data's misfit.

**B5:** the share of what remains after B1, m₀ − m(B1), that the four particles explain, with limits as for B4. The share of the whole m₀ is printed beside it.

## What the outcomes mean
**A main sentence needs all of this:**
1. the same reading in the sixteen cells and in E_avail × W;
2. for "explains at least half": the z from the sixteen cells, **unchanged**, also explain at least half in E_avail × W. Both sets come from the same events, so the same reading twice isn't enough;
3. for T1j and B4 together: **their z agree.** For every particle in both combinations they differ by at most 1, and none has opposite signs with both above 0.5 in size.

If one is missing, there's no main sentence, and each set is described.

| T1j | B4 | B1 | sentence |
|---|---|---|---|
| explains at least half | explains at least half | doesn't miss like the data | **A wrong hadron response can explain at least half of the misfit,** with changes of the size z. How much remains is said beside it |
| explains at least half | explains at least half | misses like the data | Both can produce it: a wrong response and the method alone. Which one it is stays open |
| not "explains at least half" | any | misses like the data | **Our method alone can produce the misfit.** B2 and B3 say whether iterations or missed events matter |
| one "explains at least half", the other "no sign" | | any | **Contradiction** about the response: the two views don't agree. Can't tell |
| one "explains at least half", the other "a part" or "can't tell" | | doesn't miss like the data | A hint of the response, not more |
| T1j "explains at least half", B4 anything less | | misses like the data | **Our method alone can produce the misfit.** About the response: a hint, or a contradiction if B4 says "no sign" |
| both "a part" | | doesn't miss like the data | A wrong response can explain a part |
| any | any | misses in another pattern | The method alone leaves a misfit of this size, but not this one. It's described; the response is read by the rows above as if B1 didn't miss like the data |
| no sign | no sign | ran, and fits or misses less | Neither the four particles within two standard deviations nor the method with this truth explains the misfit. If B5 explains at least half of the rest: only both together |
| no sign | no sign | not run or dropped | The four particles within two standard deviations don't explain the misfit. The method alone wasn't tested |
| everything else | | | **Can't tell** |

**B1's sentence stands on its own:** if B1 misses like the data, our method alone can produce the misfit, whatever the response reads.

**If B1's truth isn't "like our data",** B1 isn't used in this table. The sentences then speak of the response only and say that the method wasn't tested with a suitable truth.
**If B1 hasn't run or was dropped,** the same holds: the rows are read as if B1 didn't miss like the data, and every sentence adds: "The method alone wasn't tested here and could produce the misfit too." T1j and B4 can still give the sentence about the response.

**B1 has to be read together with T1l:** OmniFold sees only reconstructed values. The closer the test spectrum comes to our counts after the detector, the more B1 has to repeat our data's misfit.

The muon bins are read on their own and get their own sentence.

**Always printed, without a reading:** every single changed response with X in all three sets; z also with a limit of one standard deviation; the z of T1j beside those of B4 (they should agree); m in R02, R03, R07, R10 and R11; the totals; every iteration of B1.

## What it can't show
<!-- absence-ok: scope of this test, not a claim that no such result exists -->
- **Neutrons aren't varied.** q3 and W are built from the whole recoil energy, so a wrong neutron response stays untested.
- Response errors that depend on energy, a wrong resolution, the muon response, and the shape of the simulated background.
- How the learner reacts to **random noise**: the fake data have none. Counting noise alone gives a misfit of about 16 in the sixteen cells, the data have 2751. A run with noise doesn't fit into the limit. **This is untested, and the result page must say so.**
- The new truth is rather easy for the method. If B1 doesn't miss, that speaks only for spectra of this kind.
- "Can explain" is not "is the cause".

## 135 and 139.57 MeV
Everything uses the 139.57 MeV files. Only the reconstructed values with ±4% whole recoil come from the 135 MeV files, after a comparison row by row. T1h and version 2's main result used another event file (2,801 more rows). Control 2 checks whether what we learn here carries over to T1h.

## Controls
1. All inputs have their recorded sha256. In all changed files the events and true values equal the normal file's, row by row. Otherwise: stop.
2. **m₀ is T1h's and T1's misfit:** √(Σ(m₀ − m)²/e²) at most 10% of √(Σ m²/e²) in every set. Otherwise the readings hold for these files only, and the page says so first.
3. **C fits:** X at most L in every set. Otherwise the T1g parts of that job aren't read. If C runs twice, both must give the same sums to 10⁻⁹; if they don't, the page says so.
4. **A perfect unfolding fits:** for the normal response, the sums with true weights equal the fake counts to 10⁻⁹. The fake data come only from events that pass the truth selection.
5. **The changes add up:** for each particle that isn't left out as small, √Σ(K/e)² is at most a quarter of √Σ(D/e)². The misfit without a change is m₀ for T1j, C for B4 and B1 for B5. If a particle fails in a set, the combination isn't read in that set.
6. The new truth's distance is calculated again from the 139.57 MeV files, and so is its name ("like our data" or not). Those numbers, for exactly the events in the fake data, count. If the truth is "like our data" at home but not there, it's called "a strong changed truth". B1, B2, B3 and B5 are then read by the same limits, but every sentence about them names that truth and makes no statement about our data.

## Handling
- **What the job saves:** sums in T1's 224 muon bins and T1h's 1176 boxes, per result and iteration. Single boxes can hold one event. So the file stays in the hub and doesn't go into the repository, to Codex, agy or the outgoing filter without the director's word.
- **The table of factors for the new truth comes from our counts.** It stays out of the public repository; only its sha256 goes there.
- **No choice from the results:** nobody picks a "better" response, other settings or another truth from them. They enter no rule for estimators, coverage or closure, and version 2 doesn't change because of them.
- A second reader outside this round confirms the result before anyone uses it.

## Changed on 23 December, before the run, after `review` had read version 4f0b0a2b…
New: chance limits from smooth patterns instead of random directions, the test with unchanged z, the agreement of T1j and B4, the square term, the rule for small effects, and a complete table of outcomes. "Most likely cause" became "can explain at least half". The old versions are in `old/`.
Later the same day: T1k was withdrawn, so the new truth now comes from T1l; the parts can be read one by one and in two jobs (director); the whole recoil has parts of its own (bias-plan). No limit changed.
