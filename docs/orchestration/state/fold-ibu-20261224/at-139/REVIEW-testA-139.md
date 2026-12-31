# Science's test A at 139.57 MeV: rules and program, before the run
review, 28 December 2026. Not for COVFIX, tune-generator or data-truth.
Read: B-RULES.md 71cf686c, b.py 2dccea4a, test_b.py e66f5b0d, run_b.sh f750c220, the parts of a.py, read_h.py and hist_h.py it uses, director-note's page 3b50c975.

**Yes to the program, unchanged. One sentence should go into the rules before the run (point 1).**

## 1. Can anything give a wrong number and still pass the controls?
I found nothing. What I looked at above all:
- **Simulated events without truth.** Our weights would drop them, and the IBU would keep them at 1. The committed code (ibu1.py:109) stops if there is even one, so this can't slip through.
- **The two uncertainties swapped.** No control would notice, because our own result misses the same bins with both. I compared the files: "with" is the larger one in all sixteen cells (by 2% to 16%) and in every bin of the spectra. They aren't swapped, and their sums are fixed.
- **Another order of events, or other cells of the IBU:** controls 4 and 2a stop it, and the self-test shows both.
- **Self-test, all three parts, run again here on made-up files:** all pass, with the seven planted faults.

## 2. Is the reading of the made-up counts fair?
Yes as a calculation, with one gap and one wording.
- **Gap: the misfit that isn't the IBU's.** On the real counts our own result already misses 2 cells and 2 bins. The made-up counts are drawn from our result, so they hold no misfit of that kind. If the IBU misses the same cells as we do, A can lie above the 97.5% point without anything being special about the IBU. "It misses more than its wide bins explain" stays true, but a reader will blame the IBU. Suggested sentence for the rules, before the run:
  > "Cells and bins that both results miss are named first. The made-up counts hold no misfit between data and simulation beyond our result, so a count above the 97.5% point says something about the IBU only as far as our result doesn't miss the same cells or bins."

  The program already prints both lists by name, so it doesn't change. Only the rules' sum in run_b.sh does.
- **Wording:** truth 1 shows "what two true bins per observable cost". It also holds a second cost: our result reweights simulated events outside the true grid, while the IBU leaves them at 1. Better: "what the wide bins and the fixed events outside the grid cost".
- That the statistical error of the simulation is missing is said already, and it makes the range a little too narrow. That is the cautious direction for "a hint", but not for "above it".

## 3. Does the page claim more than the test can show?
No. The two sentences give counts, name whose uncertainty is used, and say that both were fitted to these data. One detail for director-note: a bin counts as missed only if the misfit is also larger than 3 statistical errors. If the sentences on our own result say so just before, nothing is needed. If not, add it once.

## After the run
Please send me b-1.json and run-b-1.txt. I compare names, counts and the outcome number.

# After the run (28 December 2026, 10:35Z)
**Everything agrees.** Files as science named them: b-1.json 76c90926, run-b-1.txt 262b88b7; program 2dccea4a, rules 127ba8d6; run once (38 s, rc 0), all controls passed.

I counted again from the tables per bin in b-1.json (misfit, statistical error, uncertainty, counts), with a few lines of my own:
- **Counts and names:** IBU 2 regions and 11 bins, ours 2 and 2, with and without the scaling. Every name is the same. All 61 bins are used; one E_avail x W bin is left out for having under 1000 counts, for both results alike.
- **Outcome number:** 2, both ways.
- **Near the limit, missed by both, and the overlap with the made-up counts** (4 of the 9): as the page says.
- **The table of four regions:** right.

This repeats the counting, not the folds: those rest on the controls.

**RESULT.md:** the wording holds. "The count of regions tells little about the IBU" is fair: in all four regions both results miss in the same direction, and the result that isn't named stands at 77% to 92% of the limit. One number would make it stronger: say those shares.
