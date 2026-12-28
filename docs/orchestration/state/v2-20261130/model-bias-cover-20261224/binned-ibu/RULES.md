# Is binned IBU's model bias about as large as ours, for the same simulated truths? Rules

science, 24 December 2026, for the director's question. **Written before any calculation;** four points changed after `review`'s first read, also before any run. Simulated data only, 135 MeV version, finished files, on this machine. No measured event is used, and G18 and AR23 stay closed.

**Known beforehand:** tier3-design's results for our unfolding (RESULT.md 579d06a5…, RESULT-SPECTRA.md), including the counts for each truth and the worst bins. From FD-PRR: in the sixteen cells, OmniFold is better than IBU for seven of ten truths. **Not known:** any IBU error in the bins of this test.

## 1. What is compared
- **Ours:** OmniFold in five observables, five iterations, from the 222 closure runs. The unfolded values per experiment come from tier3-design in a file of their own. **It is opened only after IBU's results are written down.**
- **IBU:** D'Agostini's method, directly in two observables, once in (E_avail, W) with 42 bins and once in (E_avail, q3) with 49 bins, of which the 34 reported ones count. Reconstructed and true bins are the same. A published measurement of such a spectrum would be made in this way.
- **The truths:** GENIE, GENIE with 2p2h, NuWro and GiBUU (16 experiments each). They decide the reading. Beside them, without a reading: W1, W2, W3, GiBUU's E_avail and the q3 tilt (20 each). The unchanged simulation (40) is the control.
- **Left out:** "NuWro relative to GENIE" (one run; its ratio file is only at NERSC) and MINERvA Tune v1.

## 2. The same experiments
Every experiment is rebuilt with its seed by the functions of the closure runs (`code/`, copied from main): the simulation is split into a half that unfolds and a half that plays the data, and the background likewise. For the four generators the counts are expected values, without random noise. For the others they are Poisson numbers.

**The weights of the four generators** are read back from the closure files: true cross section over the simulation's, in each of the 65,856 fine cells, with numerator and denominator from the same half of the events. Opened are only `union_xtrue`, `union_edges_0` to `_4` and, from `meta`, the fields for version, input file and name of the run. Never `union_xsec`.

**What still differs from our unfolding**
- **Cleaning:** ours removes the background with a trained classifier, IBU subtracts the simulated background. The IBU run without any background shows how much the background can matter.
- **The five-observable window** is the same for both. IBU uses the simulation for the few selected events whose true values lie outside it.

## 3. IBU
Start: the unfolding half of the simulation. Response and efficiency come from the same half. Result per bin: the simulation's cross section times the unfolded factor. The truth is the cross section of the half that plays the data, as in the closure runs.

**Iterations: five are the main result,** because our unfolding makes five and because our own comparison in the sixteen cells used five for both. Beside it: 1, 2, 3, 4, 7, 10, 15, 20, 30 and 50. By a web search (summaries only, not checked in the papers), MINERvA's papers have used three, four and ten. **So the reading is repeated at 3, 4 and 10.** If it changes there, the answer says so. The number isn't chosen by the result.

## 4. The error, counted in two ways
For each bin and truth, averaged over the experiments:
- **first way:** unfolded / truth − 1;
- **second way:** 1 − truth / unfolded, as for an uncertainty drawn around the result. The first way hides results that are far too low.

Both are divided by version 2's relative uncertainty σ of that bin. **σ is only a common yardstick here:** an IBU measurement would quote its own.

**The main output is the list of both errors side by side,** for every bin, truth and way. After it, for each truth, spectrum and method: root mean square of error/σ, median, largest, bins beyond σ and beyond 2σ, and the mean size of the error weighted with the true cross section. For E_avail below 0.4 with W above 3 GeV, unfolded / truth is given for both methods.

## 5. The reading
**Q = root mean square of our error/σ divided by that of IBU,** over the bins, for one truth and spectrum, after five iterations each.

| Q | for this truth |
|---|---|
| above 1.25 in both ways | our bias is **larger** |
| below 0.80 in both ways | our bias is **smaller** |
| from 0.80 to 1.25 in both ways | **about the same** |
| otherwise | **depends on the way of counting** |

A Q within two of its standard errors of a limit is marked "close to the limit" (experiments drawn again in pairs, 2,000 times).

| the four generators, for one spectrum | reading |
|---|---|
| Q at most 1.25 in both ways, for all four | **our bias isn't larger than IBU's** |
| "larger" for three or four | **our bias is larger than IBU's** |
| otherwise | **it depends;** the truths with Q above 1.25 in one way or both are named |

- **NuWro and GiBUU matter most,** since only there our error often exceeds σ. If either is "larger", the first line of the answer names it, whatever the overall reading.
- **If the reading at 3, 4 or 10 iterations differs from the one at 5, that stands in the first lines of the answer.** Without noise, more iterations should mostly shrink IBU's error, so 10 is probably the hardest comparison for us (`review`).
- A root mean square can hang on one bin. So Q is also given without the bin that is largest for us and the one that is largest for IBU. No reading hangs on that number.
- The limits 0.80 and 1.25 are my choice: a difference of a quarter would change little for a reader.

## 6. Controls (a failure stops the program, and so does any value that isn't finite)
1. Every opened file has its pinned sha256; the closure files say version 135 and the known input file.
2. **Reading back a known truth:** the weights of W3, read back from four closure files, agree with W3's ratio file within 10⁻⁶ in every cell with a true cross section.
3. **The 16 splits** of each generator give the same weights within 10⁻⁶ in every cell. The events without a weight carry less than 10⁻⁶ of the simulated cross section.
4. The rebuilt true cross sections agree with tier3-design's in every bin within 10⁻⁶, for all experiments. A wrong half of the simulation would show here. **Not checkable from home:** whether the random numbers of the five noisy truths are the same; the files here don't record them. For the reading that doesn't matter, because the four generators have none.
5. IBU given the fold of its own half returns that half's cross section within 10⁻⁹, after every number of iterations.
6. For the unchanged simulation, no bin is off by more than σ, in either way.
7. Subtracted counts below zero are set to zero and counted. More than 0.1% of the counts in any experiment: stop.

If control 2 or 3 fails, I tell the director before anything else.

## 7. What the answer can't say
- How large the bias of our real result is, or IBU's with real data.
- How IBU in five observables would do. In two observables it takes the shape of the other three from the simulation, and ours measures them. That is a real difference between the methods, not a flaw of the test.
- Whether another number of iterations or other settings would be better for us. **Nothing here is a criterion for the choice of the estimator.**
- Whether our uncertainty is right. "As large as IBU's" doesn't mean "covered".
