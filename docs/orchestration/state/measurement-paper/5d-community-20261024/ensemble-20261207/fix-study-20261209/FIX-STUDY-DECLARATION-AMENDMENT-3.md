# FIX-STUDY-DECLARATION.md rev 1.1, amendment 3: two more values of c for C3′

**By:** the tier3-design lane, 2026-12-23. **Ruled by** the director the same day (C3P-GRID-1223).
**Written after C2's K1 had been read, and because of it** (`../c2-dev-20261223/README.md`, "The result of K1": no setting of C2 passes).
**Written before** any development row of C3′ or C4 has run. It permits no run: each NERSC job needs its own GO from the director.

## 1. The change

- **C3′'s grid is λ = c × N_rows with c ∈ {10⁻², 10⁻³, 10⁻⁴, 10⁻⁵, 10⁻⁶}.** The last two are new. N_rows stays 3,289,238.
- It replaces "λ is selected from the same grid" for C3′ in section 6.2, and the grid in clarification 2, section 1, item 4.
- **No further value is added for C3′ after its first row has run, whatever it shows.** The smoke's rows are rows of K1, so its first row is the first.

## 2. Why

- C2's bias fell with c in all three groups of settings, down to the smallest value. With the declared grid, a failure of C3′ could then come from the penalty alone,
  and would not show whether the splines can describe the background.
- C3′ has the same kind of penalty as C2, and had the same three values.
- **A check on made-up data without noise** (`c3p-grid-20261223/`; made-up densities, `spl_refine.py`'s and `srff_refine.py`'s own basis functions). The numbers are
  the bias of the refined weights in 42 cells, for three made-up backgrounds, from the flattest to the steepest:

| | c = 10⁻² | 10⁻³ | 10⁻⁴ | 10⁻⁵ | 10⁻⁶ | 10⁻⁷ |
|---|---|---|---|---|---|---|
| C3′, median (%) | 1.6 / 2.7 / 4.1 | 0.9 / 1.6 / 2.0 | 0.6 / 0.7 / 1.5 | 0.5 / 0.7 / 1.0 | 0.3 / 0.5 / 0.5 | 0.2 / 0.4 / 0.5 |
| C3′, largest (%) | 20 / 40 / 40 | 11 / 17 / 19 | 5.6 / 7.2 / 13 | 3.4 / 4.7 / 8.7 | 2.1 / 3.8 / 5.7 | 1.6 / 3.3 / 4.1 |
| C2 with D = 256, median (%) | – / 8.2 / 13 | – / 3.6 / 5.5 | – / 1.4 / 2.8 | – / 1.1 / 1.9 | – / 1.0 / 1.9 | – / 1.0 / 1.9 |
| iterations of C3′'s fit | 21 to 24 | 50 to 60 | 125 to 146 | 393 to 452 | 727 to 1,005 | 1,781 to 2,373 |

  "–": not run. These sizes say nothing about the real bias: the same check gives C2 a few times the bias that K1 measured. Only the trend is used.
- **10⁻⁷ is left out,** because it came close to the limit of 3,000 iterations and gained little.
- **What this does not promise:** C3′ may fail K1 at every value. The check shows some bias at 10⁻⁶ too.

## 3. What follows

| | before | now |
|---|---|---|
| K1 rows, with B0 | 80 | **120:** five settings and B0, 20 seeds each |
| limit of the price check for K1, 1.5 × rows × 0.037910 (clarification 8, section 5) | 4.5 GPU node-hours | **6.8** |
| smoke rows (clarification 8, section 5) | the three settings and B0 | **the five settings and B0** |
| C3′'s unfolds at most, development and G3 + G4 (amendment 2, section 6) | 292: 11.07, with the cap 16.60 | **412: 15.62, with the cap 23.43** |

- The last row leaves out B0's rows, as amendment 2 does. K2 and K3 run only for settings that pass K1.
- **Small c takes longer.** The smoke times each setting by itself. If the price check is above the limit, it goes to the director first, as before.
- **A stop at max_iter is a result:** the setting is ineligible, and the row doesn't run again.

## 4. The code change and the freeze gate

- **`smooth_candidate.py` accepts only the three old values, for C2 and C3′ alike.** It changes before C3′'s smoke (the director's choice): C3′ accepts exactly
  the five values, and C2 keeps its three. Tests show both, and that every other value is refused. `review` reads the change.
- **This is allowed now.** C2's last counted run has ended, and C3′'s code freeze starts only with its smoke's first row (clarification 7, section 3).
- **C3′'s part of the freeze gate (run G6) does not run again before the smoke,** as long as the change touches only which values of c are accepted. That check comes
  before any fit and doesn't enter it. The smoke then runs all five values through the changed file on the real simulated inputs.
- **The smoke does not replace the gate for the counted runs.** It takes the development route, and G3 and G4 use `fs4_sm_entry.py`, which only the gate has run. So **G6 passes
  again on the final files, with the selected setting's own configuration, before C3′'s first G3 or G4 row.** It is a job of its own with its own GO. If no setting is selected, it isn't needed.
- **If the change touches anything else,** G6 runs again before the smoke, with c = 10⁻⁶, the value that needs the most iterations.

## 5. What does not change

- **Seeds, criteria, tie rule and order.** Ties go to the larger λ. Tol 1e-10, max_iter 3,000 and 32 threads stay.
- **The knots, the basis and the boundary** (clarification 2), and the penalty of the pair blocks (clarification 6).
- **C2.** Its result stands, and it gets no new setting.
- **C4.** It has no λ, so the question doesn't arise in this form. Its weight decay, epochs and architectures stay as amendment 2 fixes them. In the same check, one
  2 × 64 network with C4's optimiser and number of steps left 0.7% in the median and 2.1% at most for the middle background. That is about C3′'s size at 10⁻⁵, or smaller.
