# Why the misfit for GiBUU falls in I2 but hardly in the note's record: result

science, 24 December 2026. PRELIMINARY. `review` confirmed the numbers with a program of their own (check-iter.py) and corrected the explanation below. Rules: ITER-CHECK-RULES.md (9edcdca2…), written before the calculation. Program: iter_check.py (0f031a7f…). Numbers: iter-check-1.json. Simulated truths, no noise, present settings, 135 MeV simulation.

## Answer
**The two GiBUU truths behave differently; the measure alone doesn't explain it.** In the same measure, going from 5 to 20 iterations removes 22% of the bias for I2's `gibuu`, but only 4 to 7% for the record's GiBUU.

**They are different kinds of change:**
- **I2's `gibuu`** changes the spectrum of the available energy and nothing else on purpose: seven factors, one per E_avail bin, GiBUU's shape over GENIE's (eavail-ratio-gibuu-over-genie.json, 45cc3e0a…).
- **The record's GiBUU** (A7_gibuu) sets the simulation to GiBUU in fine cells of all five observables, where there are enough events.
- **`w1`** is of the first kind too (NuWro over GENIE, E_avail only), and it also loses 22%.

**So I2 was too favourable to more iterations:** its two truths that improve both change E_avail alone. That the kind of change is the reason is a description of two and one truths, seen afterwards. It isn't tested.

Bias: root mean square over the sixteen cells of (result − truth) / simulation, all cells equal.
| truth | runs | distance simulation to truth | bias after 5 | after 20 | removed | last |
|---|---|---|---|---|---|---|
| GiBUU in all five observables | record, 5 splits | 0.279 | 0.070 to 0.072 | 0.067 to 0.069 | 4 to 7% | |
| `gibuu`, E_avail only | I2 | 0.189 | 0.036 | 0.028 | 22% | 0.023 (40) |
| `w1`, E_avail only | I2 | 0.097 | 0.017 | 0.013 | 22% | 0.011 (40) |
| `w3` | I2 | 0.107 | 0.035 | 0.037 | −4% | 0.035 (200) |
| `q3` | I2 | 0.184 | 0.060 | 0.060 | 0% | 0.060 (30) |
| `q3` | record | 0.184 | 0.060 | 0.060 | 0% | |

**Control:** for `q3`, my calculation gives the record's numbers within about 1%, and the same distance from the simulation within 0.02%. So measure and runs are comparable.

## What it doesn't show
- What makes GiBUU in all five observables harder. It also lies further from the simulation (0.279 against 0.189), and the splits differ.
- How much the flux fix matters. I2's `gibuu` was made before it, but the faulty part is GENIE's in the ratio, and `w1` and `w3` have that too. My first version gave the older prediction as the reason; that was wrong.
- That X is wrong: X for I2's `gibuu` stays as it is. The fall by 40% in X and by 22% here belong together, since X is a square (0.78² = 0.61).

**The record's file:** docs/orchestration/state/measurement-paper/5d-community-20261024/fd/tier3-20261110/run-20261121/cluster/read/readout.json, b0362c38…; only its entries with present settings (B0) were read. `review` traced its GiBUU through the run's own inputs (rho-gibuu_cv-F.npz, d8f52112…) to the version after the flux fix.
