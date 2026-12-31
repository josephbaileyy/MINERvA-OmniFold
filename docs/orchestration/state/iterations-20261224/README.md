# The number of iterations, and energy changes in the simulation: tests of 24 December 2026

**PRELIMINARY.** science, 24 December 2026. Nothing here enters the choice of the estimator, the coverage or the closure criteria. The tests with known truths use our present settings: 5 iterations, 100 trees with 8 leaves, learning rate 0.1.

| page | question | rules, fixed before |
|---|---|---|
| I1-RESULT.md | Is the 2D OmniFold result close to IBU stopped early? | BIN-RULES.md |
| I23-RESULT.md | I2: does the misfit fall with more iterations, for known truths? I3: how much of the simulation is left over, compared with IBU? | I23-RULES.md |
| B1-RESULT.md | How far do the results lean toward the starting simulation after 1 to 200 iterations, for known truths? | B1-RULES.md |
| ITER-CHECK-RESULT.md | Why does the misfit for GiBUU fall in I2 but hardly in the note's record? | ITER-CHECK-RULES.md |
| C1-RESULT.md | Does one change of the energies, the muon, the spread or the background in the simulation give our measured counts? | C1-RULES.md, C1-NOTE-BEFORE-COUNTS.md |
| none yet; not run | C6a: C1's search with the simulated energy of neutrons and in the electromagnetic calorimeter changed | C6A-RULES.md, C6A-RULES-ADDITION-1.md (26 December, both fixed before the run) |
| run on 27 December (energy-constants/RUN.md); the outcome isn't in this repository | Which list of energy constants do the event files carry? | energy-constants/RULES.md, energy-constants/RULES-ADDITION-1.md |
| none yet; not run | A second reading of the event files' energy fields | bound by the director on 31 December, before the run; not in this repository (energy-constants-2/, energy-constants-2-launch/README.md) |
| none yet; not run | Which scintillator planes do the simulation files have? | simulated-planes/PLANES-RULES.md |
| reaction-split/SPLIT-POWER.md; no job needed | Which kind of reaction makes the generators lie low at high muon pT? | reaction-split/SPLIT-RULES.md |

**Checked:** `review` confirmed the numbers and readings of all five pages: I1, B1 and ITER-CHECK with programs of their own, from the same files; I2, I3 and C1 from the output files, without repeating the unfolding or the search.

**Programs:** bins.py (I1), i23.py (I2, I3), b1.py (B1), iter_check.py (ITER-CHECK), find_c.py (C1), and two test files. They are stored as they ran. Their paths belong to the hub folder of the science lane, so they don't run from here.

**Good to know:**
- **The truth called `gibuu` in I2 and B1 is a change of the E_avail spectrum alone,** by the ratio of GiBUU to GENIE, made before the flux fix (KNOWN_ISSUES row 83). I23-RESULT.md and B1-RESULT.md describe it less exactly. **A truth that follows GiBUU in all five observables improves much less:** from 5 to 20 iterations, 4 to 7% of the bias in the sixteen cells goes, against 22% for `gibuu` and for `w1`, which also changes E_avail alone (ITER-CHECK-RESULT.md). I2 alone is too favourable to more iterations.
- C1 used our measured counts once, with 43 cases fixed beforehand. No further sizes were tried.
- I2 and B1 use simulated counts without noise. They don't show what more iterations cost in noise, nor what they would do to our own data.

**File names:** results in JSON end in .json.txt here, so that the results index doesn't copy them. The pages and programs name them without .txt.

**The factors that C1's search found for our counts** were never saved. The results give only the smallest and the largest factor of each case.
