# The blind rule: which file is what

The rule says when a new unfolding method may replace today's. A reader who knew none of our results wrote it, and the director bound it on 24 December 2026.

| File | What it is |
|---|---|
| `blind-question.md`, `blind-answer.md` | the first question, and the rule itself |
| `blind-question-2.md`, `blind-answer-2.md` | three open points, and the same reader's answers |
| `RULE-APPLICATION.md` | how both are applied. **Bound** on 24 December as it stands; its title still says "draft 3" |

## Words that aren't explained in RULE-APPLICATION.md

- **"The page"** is bias-plan's plan for one final estimator, written for the director. It isn't in this repository.
- **"Step E", the final test,** takes the place of "step 4" in `../DECLARATION.md`. There, a method that passed step 1 would have been tested alone at the held-back truths. Now only the finished combination of main loop and stable part is tested, once. So the held-back shapes stay unused until then. Step 1 itself is unchanged.
- **"The six kept truths"** are truths that nobody has used to choose a method; the two held-back shapes are among them. All six are named in the final test's own form, before its first run.
- **"The reserve truth"** replaces a kept truth that isn't free in time. The same form names it.
- **D1 to D4** are step 1's development truths. **K1 to K6** in the list of starts stand for the six kept truths.

## The random starts

`nd-unfolding/larger_trees/starts.tsv` lists the start of each of the 240 runs: 80 of the rule's own check, 40 of the verdict and 120 of the final test. None occurs twice. The list was drawn before the first of these runs.

**What a start does.** It is the training seed of the run. With the settings used here a training seed changes nothing: all rows are used for the bin edges, and there is no bagging and no feature sampling (measured in `docs/orchestration/state/measurement-paper/phase1/mp1/S1-REPORT.md`). What does change a result is a tiny move of the inputs. In the check, the start of each run of the copy therefore also sets how its inputs are moved. Today's method runs on the inputs as they are.
