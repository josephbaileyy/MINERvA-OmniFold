# The reading of the 1.67 study: PRELIMINARY

**This folder is closed to bias-plan (until the final method is chosen), COVFIX, tune-generator and data-truth.** The search tools leave it out.

**PRELIMINARY until `review` has calculated the shifts again with a program of its own.** That is still to come.

## Outcome

**Case 7 of the plan: version 2 does not change beyond rounding** when the measured available energy is multiplied by 1.67 instead of 1.17, in data and simulation alike.

| | sixteen cells (they decide) | all 350 printed bins (they don't) |
|---|---|---|
| Shift A, 1.67 minus 1.17, values as stored: largest | -0.041 σ (-0.34 %), cell R05 | -0.167 σ (-1.09 %), muon bin 2/13 |
| Shift B, mean over four rounding repeats, each with the same rounding in both runs | exactly 0 | exactly 0 |
| Bins of class 4, 5, 6, 7 | 0, 0, 0, 16 | 0, 18, 2, 330 |

σ is our total uncertainty from the new covariance with the scaling (`../../../../../v2-5d-own-weights-20261227/`). Without the scaling, and with the earlier printed uncertainties, the case is 7 too.

**The controls:**
- With 1.17 the program gives version 2's result again, equal in every cell.
- With 1.67, rounding repeat 1 and the events of 1.17, the result equals version 2's repeat 1 in every cell.
- With 1.67 in the data alone, the sixteen cells move by up to 8.6 σ. So the test can see a factor that acts.
- The factor moves no event above 100 GeV, in data, background or signal.

**What this does not say:** that 1.17 or 1.67 is right, or how a difference between data and simulation would act.

## Why shift A reaches 0.167 σ in one muon bin while shift B is exactly zero

**Shift A there is rounding of the stored values, not an effect of the factor.**

- **The fit sees only the order of the measured values.** A common factor keeps the order, so without rounding it changes nothing.
- **Shift A compares two runs in the stored number format (32 bits).** Multiplying by 1.67/1.17 rounds every value once more in this format. Neighboring values can then become equal. That changes some of the
  fit's boundaries between values slightly, and the result with them.
- **Shift B compares runs in a finer format (64 bits).** A rounding repeat first moves every value by up to half a unit in its last stored digit. The factor comes after that and is rounded only in the finer format, so the order stays. The result is then the same in all four pairs.
- **The plan expected this before the run,** from a test on made-up numbers with the same fit settings: with the factor, the fit changed in the stored format by about as much as from rounding, and in the finer format not at all.

**How large rounding is in that bin** (muon bin 2/13: 0.15 < pT < 0.25 and 15 < p∥ < 20 GeV/c):

| | % of the cross section | σ |
|---|---|---|
| spread s of the 20 rounding repeats of version 2 | 0.28 | 0.044 |
| the plan's limit for shift A, 3.5 · √2 · s | 1.40 | 0.215 |
| shift A | -1.09 | -0.167 |

- **Shift A is 3.9 times s there.** A difference of two independent runs has a spread of √2 · s, and shift A is 2.7 times that. It is the largest of the 350 in σ, and it lies inside the limit fixed before the run.
- **Over all 350 bins** shift A has a root mean square of 1.1 times √2 · s, close to what rounding alone gives. In the 205 muon bins it is 1.26 times.
- **Two muon bins are beyond the limit** (class 6): 9/12 and 9/13, with 0.53 % and 0.52 %, or 0.083 σ and 0.086 σ. The plan calls class 6 a small effect from events above 100 GeV. There are no such events here, and shift B is zero in both bins, so rounding is the only source we know of. Probably the 20 repeats
  underestimate it slightly in these bins.

## Files

| File | What it is | sha256 |
|---|---|---|
| `RESULT.json` | the reader's output with the saved shifts of all 350 bins | `d52e096dd6bc133a24f1a219d9efa250926ef162c5be5fd0c01607daf86a979b` |
| `reading.txt` | what the reader printed, copied from the session's record of the run | `a6cb9bfeeb03e4897bcb0b90d7d4452f1ad8977dbf68829c16268a28b89ca343` |
| `INPUTS.json` | every file the reader opened, with its sum | `e509d97e15347afe3135c87ded3cf4797d79606da1aa8d498730c13e31e6e519` |
| `table-scaled.tsv` | relative uncertainties of the 350 bins, new covariance with the scaling: decides the case | `02e4d57959e6806bf3becdf9da82051a3a3acfe19df2943b0446c05e11bd0de9` |
| `table-unscaled.tsv` | the same without the scaling | `6a834e10fbd125eec994892f8c6282e78e3dd4f6e206a9877ec9eb45d0db0c24` |
| `make_table.py` | makes both tables. From version 2's earlier files it gives the earlier table exactly, 350 of 350 | `2a551d95a47df04cb569ed23864549e4c0e8cb9eff28131b60430e456a44aa8e` |

- **Programs of the reading:** `../make_inputs.py` and `../read_factor167.py`. They ran once, on 2026-12-27 at 23:52Z, exit code 0, from d9f19c26349a77ce99d75033f8033beffc32f509. The director allowed the reading after seeing the tables' sums.
- **The job's log and the launch outputs** are in `../receipts/`. The eight products are not in the repository.
- **The numbers in the section on rounding** come from the saved shifts in `RESULT.json`; no product was opened again for them.
