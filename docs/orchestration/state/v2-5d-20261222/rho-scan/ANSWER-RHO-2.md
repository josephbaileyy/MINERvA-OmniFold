I opened only this folder and have seen no version 2 unfolded value, uncertainty or comparison with data. File 11 told me three facts about the old scan's numerics: near ρ = 1 the shape matrices of B and B' are nearly singular, T_s moves by 0.13% there with the order of assembly, and those points are far from the bar (not on which side). I know no other outcome of a scan. "Mine" marks a limit that no file fixes.

**Correction to my row A5.** "To their printed digits" was meant to test the code. Across two machines it would also test rounding. The two are now tested apart. This is fixed before anything is run.

## 1. What is reproduced, against what: both, in this order

| | Compared | Tests | Rule |
|---|---|---|---|
| 0 | The old script on the new machine, run twice | That the machine repeats itself | Identical |
| I | New script against old script: same old inputs, same machine and library | The new code | Identical |
| II | The old script on the new machine against the committed files | The machine | Section 2 |

New script against committed files needs no test of its own: it follows from I and II.

**In I, "identical"** means every printed character of all 16,016 rows of `scan.tsv`, and every number, flag and set in `run.txt`. Only dates, run times, paths, versions and labels are exempt. This can be met: the new script has to keep the old order of operations. Extra columns are allowed.

**One condition makes I worth something.** Grid, areas and the list of sources are arguments of the same functions that the new inputs use. There is no separate branch for the old inputs. I can't test what is new: reading the file, dividing by areas, the longer source list. The two shape χ² values, K3 and K7b do that.

## 2. Tolerances for II

**Weak rows.** A row is weak if the smallest eigenvalue kept in its matrix (A for T_s, M for T) is below 100·τ_n times the largest. That is 4.5e-11 for n = 204 and 4.6e-11 for n = 205. τ_n is file 9's; the factor 100 is mine. Reason: the relative error of T is at most about the matrix error over the smallest eigenvalue, and with an error of n·ε it reaches 1e-3 there. The definition needs no value of ρ and no new input. The new script prints the ratio, once I has passed.

| Quantity | Rule | Whose |
|---|---|---|
| T/205, T_s, T_s/r_s, ordinary rows | 1e-3 relative | mine, as in A5 |
| The same, weak rows | 1e-2 relative | mine: about eight times the known 0.13% |
| Ranks | Equal. Exception: an eigenvalue within τ_n of the cutoff (both relative to the largest) may fall on either side. That row is listed and its T, p_s and residual aren't compared | exception mine |
| Validity flags, C's eligibility, PASS or FAIL of each control | Equal, no exception | – |
| v | 1e-8 · v(0) | mine: a hundred times K4's 1e-10 |
| z | Relative, 1e-8 · v(0)/v(ρ); "zero variance" points must be the same | follows from v |
| p_s | Only its side of 0.05. It follows from T_s and the rank, and a harmless change in a large T_s changes a small p_s a lot | – |
| Residual | No limit. Print the largest absolute difference. It enters no rule, and I tests its code | – |
| Sets D_f, N_f, D, N and ρ* | Equal. A run's edge may move by one grid step only if T_s (or z) at that point is within its row's tolerance of the bar | exception mine |
| Anchors in `run.txt` | Their own tolerances in file 9 | file 9 |
| Tables in `run.txt` | The rule for that quantity, or one unit of the last printed digit if that is larger | mine |
| Achieved errors of controls, and eigenvalues at roundoff level | Not compared; the control must pass | – |

There is no separate rule "near ρ = 1". The weak-row rule finds that region by its cause, for each curve, grid and cutoff.

**For the new inputs** the same flag is printed. It changes no set. If an edge of a joint run, or ρ*, lies on a weak row, that point and its neighbor are confirmed with 50 digits before the note uses them.

## 3. If a comparison fails

- **0 fails:** fix the environment and start again. No tolerance changes.
- **I fails:** STOP. The new code is at fault until shown otherwise. Correct it and repeat all of I. The tolerance stays "identical", also if someone can explain the difference as rounding: then the old order of operations is restored. Repeating is harmless, because the old inputs say nothing about version 2.
- **II fails:** the new script isn't the cause. Compute with 50 digits from the same stored inputs, with the same cutoffs: every failing row, or, if there are more than 20, the worst one of each curve, grid and cutoff and every point where a set differs.
  - The new machine is within the row's tolerance of the 50-digit value at all of them: II passes. The committed file is then the less accurate one there. The director is told, and if a set or ρ* differs, the old scan's sentence in the note is checked too.
  - It isn't, or a flag, C's eligibility or a control differs: STOP, and the director rules. If the machine or library is changed, 0, I and II are all repeated.
- **In every case:** no value above ρ = 0 is computed on the new inputs before 0, I and II have passed. Failed attempts stay in the receipt. The limits above don't change after the first run.

## One point to settle at binding

File 11 lists a curve "C at 10·τ_205". File 9 doesn't define it: there, G1 uses τ_205. For I and II it is a curve like the others. For the new inputs, G1 at τ_205 decides whether C is eligible, as file 9 and my first answer say. The 10·τ_205 curve may be printed but enters no statement. If a later ruling made it the main one in the old scan, I haven't seen that ruling. The director must then say which one holds before the first run.

Nothing else here needs a value that I haven't seen.
