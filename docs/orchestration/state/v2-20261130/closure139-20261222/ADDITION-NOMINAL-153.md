# CLOSURE-139, addition for the nominal test: the 153 quantities of the 135 MeV test (BOUND)

**By** tier3-design, 2026-12-23. **Bound by the director on 2026-12-23** (ruling CLOSURE139-153-1223) at sha256 `fb3068e595d1ba4ba731f9dac22ce4b6be63fe37b27f9fa8d43467875d17754d`. Only the title and these two sentences have changed since. **Nobody reads these quantities from the 139.57 MeV files before this text is on main.** It adds one reading to `DECLARATION.md` (534643a6…), which reads only the sixteen cells. Nothing in that text changes, and the sixteen cells' result stays "meets".

**Known when this was written:** the nominal result in the sixteen cells (PR #2768), which comes from the same 40 files. The 135 MeV result for the 153 quantities: none beyond 3.6 standard errors, largest |t| 2.69, largest mean residual 0.09% in the 42 cells and 0.10% in all. So the rule is taken over word for word, and nothing in it was chosen here.

**CANNOT AUTHORIZE:** a job, a fetch or any NERSC contact. None is needed. No version 2 number depends on the result.

## 1. Why

Fig. 2 of the note has two panels on one color scale: (a) purity subtraction, (b) our estimator, both in the 42 cells of available energy and W. Panel (a) now exists at 139.57 MeV. Panel (b), and the sentences on it in Sec. 3.2, exist only at 135 MeV. A figure with one panel from each version would mix the two.

## 2. What is read

- **Files:** the 40 nominal files, at the sha256s in `nominal-result-20261223/result.txt`. No other file.
- **Quantities:** the 153 of `s5c_coverage.reported_functionals`, in the order of `functional_names` in `s5e/cand/assess_receipt.json` (84266e30…): 42 cells of available energy and W, their sum, 109 joint cells and the total.
- **For each:** mean residual, standard error and t, as in section 3 of the declaration.

## 3. The rule

From C3 of the 135 MeV contract: "no reported functional with |mean residual|/SE > 3.6". Its second half needs pulls and can't be applied, as the declaration says for the sixteen cells. Any quantity with |t| between 3 and 3.6 is named, with no rule on it.

**How often it misses by chance:** with no true offset, at least one of 153 exceeds 3.6 about 13% of the time (Student t, 39 degrees of freedom, taken as independent). For the sixteen cells it is 1.4%.

## 4. What the text says

| result | text |
|---|---|
| **none beyond 3.6** | Sec. 3.2 and Fig. 2 change to 139.57 MeV together, both panels. Their sentences keep their form with the new numbers: within X% in every cell of the plane, and no tested quantity off by more than Y% or by more than Z standard errors. The caption's title stays |
| **some beyond 3.6, none of them among the 42 cells** | the same, but the sentence on all tested quantities gives how many miss, and the largest miss in percent and in standard errors. The title stays |
| **any of the 42 cells beyond 3.6** | the text gives how many miss, and the largest in percent and in standard errors. "No cell in (b) differs …" goes. The title goes to the director, who is told first |

- **In every case** the sentence on the sixteen cells stays, because it has its own rule. All 153 rows are committed.
- **Never:** that there is no bias, or that the uncertainties cover the truth.
- **Until this is read,** Sec. 3.2 and Fig. 2 stay at 135 MeV as a whole, labelled as now.

## 5. The reader

The nominal reader with the 153 quantities in place of the sixteen cells. Before it opens a real file:
- it reproduces the 135 MeV values above from the committed means and standard errors;
- on made-up files it finds a planted offset in the right quantity, reports none without one, and stops at a missing file or a wrong sha256;
- when it runs on the real files, it also recomputes the sixteen cells, and stops without printing if they differ from `result.json`;
- someone other than its author reads it.

One read. No pseudo-experiment is added afterwards.
