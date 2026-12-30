# Data and simulation varied separately: 200 replicas each in five variables

DRAFT by ens-build, 28 December 2026, for the director by 6 January. Not for the release. The covariance doesn't change, whatever comes out. Nothing has run.

## 1. Question
How much of version 2's statistical variance comes from the data, and how much from the finite simulation? Printed for each of the sixteen cells and each of the 205 muon bins: the two variances, each over the whole one.

**What we do with the answer,** fixed now, for the simulation's share in the median of the sixteen cells:
- **half or more:** we recommend a larger simulated sample for the next version, with the share for each cell.
- **a quarter or less:** we say that a larger sample would help little.
- **between:** both numbers are printed, without a recommendation. The page for the next version decides cell by cell.

200 replicas give each variance to about 10 %, so a share near one half is known to about 4 points in each cell.

## 2. One switch for two uses
A new small module, `nd-unfolding/one_program/part_replica.py`, agreed with loop-tests on 28 December and written. My five tests and loop-tests' own seven pass; review hasn't read it yet. `s5n_pseudo.bootstrap_replica` keeps its bytes.

    part_replica(exp, b, vary)      # vary: one or more of "data", "simulation", "background"

- It calls `bootstrap_replica` for replica b, with all three streams as in version 2 (data b, simulation b + 10,000,000, background b + 20,000,000). Then the streams that aren't named get their central weights back.
- **Here, "data only" is `data`, and "simulation only" is `simulation` + `background`:** the background template comes from the simulated sample. All three together equal version 2's replica b bit for bit; a test checks it.
- So the data-only run, the simulation-only run and version 2's own replica b share their random numbers.
- **loop-tests** splits differently: data with background, and simulation alone. So the function names the streams, and every product records them by name.

## 3. Runs
- 400 unfoldings of the real data: b = 1 to 200, each once with `data` and once with `simulation` + `background`, in all five variables, with version 2's settings.
- **Before them, on the same node:** b = 1 with all three streams must equal version 2's replica 1 bit for bit. If not, nothing else starts.
- **Price:** 689 s for eight side by side, so 9.6 node-hours on m5425; limit 15 (director).
- **Files:** one archive per node, under 400 files and 1 GiB on scratch. The per-event weights aren't kept: they would take 52 GB, and the question doesn't need them.

## 4. Do the two variances add up?
V_d and V_s are the two variances over the 200 replicas, and V is the variance of **the same 200** of version 2. R = (V_d + V_s) / V.

If the two parts are independent and simply add, R still differs from 1 by chance, because the two sets of random numbers correlate a little in 200 draws. I simulated this 1,500 times with version 2's own statistical correlations, for data shares of 20, 50 and 80 %:

| | by chance, 99 % of the cases | limit |
|---|---:|---:|
| sixteen cells: largest difference of R from 1 | at most 0.29 | 0.30 |
| sixteen cells: median of R, difference from 1 | at most 0.06 | 0.07 |
| 205 bins: median of R, difference from 1 | at most 0.022 | 0.03 |
| 205 bins: number of bins that differ by more than 0.15 | at most 16 | 20 |

All four must hold. **Printed beside them, without a limit:** for each replica the remainder "all three together minus data-only minus simulation-only, plus the central value", and its variance over V. The three runs share their random numbers, so this remainder has no chance part of its own. It shows directly what belongs to neither side, such as the trees' reaction to any change of the weights.

## 5. If they don't add up
- The shares aren't quoted as shares. We print the three numbers for each cell (data alone, simulation alone, remainder) and say that the two sources don't simply add in this method.
- No limit is changed, and no replicas are added to repair it.
- The covariance stays: version 2's replicas vary both at once, so a remainder is already in them.

## 6. Order
Director's yes to this page; the job's program and tests; one reading by review for both uses; form. It waits for the 2D run's steps and needs nothing from them.
