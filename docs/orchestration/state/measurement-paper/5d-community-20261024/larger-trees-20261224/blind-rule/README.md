# The blind rule: which file is what

The rule says when a new unfolding method may replace today's. A reader who knew none of our results wrote it, and the director bound it on 24 December 2026.

| File | What it is |
|---|---|
| `blind-question.md`, `blind-answer.md` | the first question, and the rule itself |
| `blind-question-2.md`, `blind-answer-2.md` | three open points, and the same reader's answers |
| `blind-question-4.md`, `blind-answer-4.md` | a second round of new methods: how many may be judged, how they are chosen, when it ends. **Bound** on 25 December. It was asked with the rule and the earlier answers attached |
| `blind-question-5.md`, `blind-answer-5.md` | may the full uncertainties of the first round's method be computed before the second round ends? **Bound** on 26 December. It replaces one sentence in section 7 of the fourth answer. It covers these two rounds only, not the method of the current release |
| `RULE-APPLICATION.md` | how both are applied. **Bound** on 24 December as it stands; its title still says "draft 3" |
| `FINAL-TEST-TRUTHS.md` | which truths the final test uses, and what its report must say. It carries out the reader's third answer. It replaces two places in `RULE-APPLICATION.md` |
| `KEPT-SHAPES.md` | how two of the kept shapes are defined and drawn. **Bound** on 25 December |

## Words that aren't explained in RULE-APPLICATION.md

- **"The page"** is bias-plan's plan for one final estimator, written for the director. It isn't in this repository.
- **"Step E", the final test,** takes the place of "step 4" in `../DECLARATION.md`. There, a method that passed step 1 would have been tested alone at the held-back truths. Now only the finished combination of main loop and stable part is tested, once. So the held-back shapes stay unused until then. Step 1 itself is unchanged.
- **"The six kept truths"** and **"the reserve truth"** were the plan of 24 December. `FINAL-TEST-TRUTHS.md` replaces it: four kept shapes count, and two complete models used earlier are a guard.
- **D1 to D4** are step 1's development truths. **K1 to K6** in the list of starts stand for the final test's six truths; `KEPT-SHAPES.md` says which is which.

## The random starts

`nd-unfolding/larger_trees/starts.tsv` lists the start of each of the 240 runs: 80 of the rule's own check, 40 of the verdict and 120 of the final test. None occurs twice. The list was drawn before the first of these runs.

**What a start does.** It is the training seed of the run. With the settings used here a training seed changes nothing: all rows are used for the bin edges, and there is no bagging and no feature sampling (measured in `docs/orchestration/state/measurement-paper/phase1/mp1/S1-REPORT.md`). What does change a result is a tiny move of the inputs. In the check, the start of each run of the copy therefore also sets how its inputs are moved. Today's method runs on the inputs as they are.
