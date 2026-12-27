# The final method: stable and least biased, together

bias-plan, 27 December 2026, for the director. DRAFT 2, with the blind reader's answer; not bound. It authorizes nothing. **Not for science, COVFIX or tune-generator.**
Joseph, 26 December: "I would prefer an estimator that has no rounding error and also minimal bias".
**[R]** = the reader's sixth answer, `blind-answer-6.md`, `9d15c4e520f24884399db69363209b209b1f1bc1342656c21fc76c3a749c3a7e`, shortened here; where the short form differs, the file counts. **[P]** = my proposal. I wrote both drafts without opening any stability result that is still closed to me.

## The rule for the second round

1. **Stability is a condition [R].** The test comes after the first test and before the verdict, as a yes or no. A method that fails is skipped in the ranking. How far below the limits a method lies never counts.
2. **The limits are the existing ones:** 25 pairs of runs on the same simulated data, each run with its inputs shifted by at most half a unit in the last digit. Averaged over the pairs, the shift of the 153 reported quantities may be at most 0.3 statistical uncertainties in the median and 1.0 at the largest (`FD-STAB-DECLARATION.md`, lines 162 to 165). If tier3-design's proposal of 28 December changes a limit, that happens before the first method of this round is tested [P].
3. **Bias decides among those that pass:** the smallest G goes first, as before [R].
4. **Which limits hold against today's method,** which fails the rounding test [R]:

| step | limits |
|---|---|
| verdict | U ≤ 1.05 in each set, and G ≤ 1.00 (was 0.90) |
| final test | U(G) ≤ 1.05 (was: G ≤ 0.95 and U(G) < 1); R ≤ 1.05 in each set; the separate limits as before |

5. **"Smaller error" may be claimed** only if the final test also gives G ≤ 0.95 and U(G) < 1 [R].
6. **If the method in use after the first round passes the rounding test, the old limits apply** [R].
7. **A method without a separate stable part** is compared with today's complete method, in the verdict and in the final test [R].
8. **If no method meets both conditions, today's method stays.** No limit is loosened, no runner-up is tried. The publication says that today's method fails the test, gives the rounding effect of each quantity, and includes it in the uncertainty [R].
9. **Each method is tested once, complete and frozen** [R], so with noise and background [P]. One that fails can come back only with a changed part, and is then a new method [P, from the fourth answer]. If the software or the type of computer changes, the test is repeated once before the final test [R].

The first round runs as it is bound.

## The facts the reader asked for

| question | answer |
|---|---|
| Whose statistical uncertainty divides the shifts? It should be today's for every method | It is: one fixed list for today's method, pinned by checksum (`FD-STAB-DECLARATION.md`, section 4.2). It must be used for every new method too |
| Does the first test demand a gain? | Yes, 10%. No first test of this round has run. So the demand becomes G ≤ 1.00: `ADDENDUM-1-first-tests.md` |
| Has anyone seen results of the second round? | No, there are none |
| Are there hours for 50 more runs per method? | About 0.9 node-hours for each method at the measured time of today's method [E], so 3 for three methods. Hours after 19 January aren't assured. The number of methods stays at three until you know; it can only be lowered before the first tests start |

## What this means for the list

**A better method that still uses today's trees can't win any more, unless it passes the rounding test.** Today's trees don't pass it, and candidates 1, 3, 5, 8 and 9 keep them. I expect them to fail [E]. So I propose [P]:
- **Their ideas are tested together with a loop that can pass,** first of all candidate 10: more detector information with smooth fits (1 + 10), and true protons and pions with smooth fits (3 + 10). Each combination is a method of its own, with its own first test.
- **The first tests of 1, 3 and 1 + 3 with trees are still useful:** they show cheaply whether an idea lowers the bias at all. They stay as planned, and test 0 too.
- **Candidate 10 moves to the front.** Its program comes first, before those of 2, 5, 7, 8 and 9.
- **The ranking takes only methods that have passed both tests,** so trees don't take a place from anyone.
