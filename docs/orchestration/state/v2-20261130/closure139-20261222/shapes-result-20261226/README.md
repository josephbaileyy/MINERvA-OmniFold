# Grades of the closure tests with five shape truths, 139.57 MeV

**PRELIMINARY,** until version 2 is released. By the rules of `../DECLARATION.md` (sha256 `534643a6…`), sections 4 and 7, and `../FIVE-SHAPES.md` (`caa82923…`) with its amendments 1 (`e3def083…`) and 2 (`daa2b5d0…`).

`result.txt` and `result.json.txt` are the program's output, unchanged. The second is its `result.json` under another name, so that the paths and sums in this finished record aren't taken for a live binding:

| file | sha256 |
|---|---|
| `result.txt` | `a44f54f4553bd8d4ee140b3d2346d4e81fb25250c93aeb9eb978acf0f8f35869` |
| `result.json.txt` | `c2a09e7087f59424921f943586ac50070584a3247f72f0677ed6c5a8d3f66ab5` |

## Outcome

A bias **exceeds the criteria** if any cell has |z| above 2 or if the χ² probability (16 degrees of freedom) is below 0.01. The covariance without the added fluctuation term is the bound test; the one with it is the reported uncertainty. The truth's own generator is left out of the model-spread term.

**Five truths were graded. All five are within the criteria, with both covariances. This is outcome 1 of amendment 2.**

| truth | left out | largest mean residual | without the term: largest \|z\| | probability | with the term: largest \|z\| | probability | |
|---|---|---|---|---|---|---|---|
| `stage0c_gibuu` | GiBUU | +10.7% (R06) | 1.79 (R06) | 0.12 | 1.54 (R06) | 0.79 | within |
| `W1` | NuWro | +4.2% (R10) | 0.64 (R06) | 1.0 | 0.55 (R06) | 1.0 | within |
| `W2` | GENIE with MEC | +1.0% (R15) | 0.12 (R15) | 1.0 | 0.11 (R15) | 1.0 | within |
| `W3` | NuWro | +9.1% (R10) | 1.06 (R10) | 0.069 | 1.01 (R10) | 0.66 | within |
| `closure_nuwro` | NuWro | −6.7% (R03) | 0.54 (R03) | 0.93 | 0.51 (R03) | 1.0 | within |

- **Within the criteria doesn't mean without bias.** `stage0c_gibuu` is off by 10% or more in four cells (R02, R06, R10, R15). Without the added term, its largest |z| of 1.79 isn't far from the limit of 2.
- **With nothing left out,** which has no trigger, no cell has |z| above 2 either.
- With the ten truths now repeated, only the GiBUU hybrid exceeds the criteria with the reported uncertainty. The $q_3$ tilt exceeds them only without the added term (`../generators-result-20261225/`, `../prior-tilt-result-20261224/`).

## Beside the 135 MeV result

| truth | without the term: largest \|z\|, probability | with the term |
|---|---|---|
| `stage0c_gibuu` | 1.76, 0.079 | 1.54, 0.70 |
| `W1` | 0.63, 1.0 | 0.56, 1.0 |
| `W2` | 0.12, 1.0 | 0.12, 1.0 |
| `W3` | 1.03, 0.038 | 0.98, 0.55 |
| `closure_nuwro` | 0.54, 0.83 | 0.51, 0.99 |

All five were within the criteria there too. **The difference between the two isn't the effect of the pion mass:** the pseudo-experiments and the covariances differ, and for `W1` and `W3` the GENIE sample behind the ratio too.

## What this doesn't show

- That the uncertainties cover these truths, or that the method is unbiased.
- Why a bias arises.
- Anything about the GiBUU hybrid: `stage0c_gibuu` changes only the available energy.
- Truths of one generator are not separate confirmations of each other.

It changes no number of version 2. When the covariance is made again with the missed events' own weights, these truths are graded again by the same rules, and both sets stay in the record.

## How it was read

- **Permission:** the director's row `GRADE-SHAPES` in `../ADDED-LINES.md`, on main since `dd75c3818acf14f5ac971bb58af68bce8d197703`, and their separate start.
- **Run:** once, on 26 December 2026 at 08:35:19Z, from a fresh clone at that commit, with `nd-unfolding/closure139/read_grades.py` (`4f1f96d5…`), exit code 0.
- **Inputs:** 80 pseudo-experiments (`../shapes-81.sha256`) and the noise-free `closure_nuwro`. No seed is repeated.
- **Before the result,** the program reproduced the committed 135 MeV grades.
- **First opened** by tier3-design at 12:56Z, after the director had confirmed the safe copy and bound amendment 2. Amendment 2 was written after the run and before anyone opened the result.
- **What the note says for each outcome:** `../OUTCOMES-CONTENT.md` (`d9af5968…`) was written before any of the three closure readings was opened, and bound on 26 December after these five truths had been opened. For them, amendment 2 governs where the two differ.
- **Recalculated by `review`** with its own program, `recalc-repeats.py` (`a3a37c44…`), written from the rules without looking at this one. Its output is `review-grades.json.txt` (`fb591623…`). All 504 numbers compared (biases, standard errors, z, χ² and probabilities, for both covariances, with the own generator left out and with nothing left out) agree to 3 × 10⁻¹¹ (relative), and so do the verdicts and the cells beyond 2. To run it, put `../generators-result-20261225/recalc-five.py` beside it. `review` also compared every number on this page. It didn't recalculate the 135 MeV table, which is this program's own output.
