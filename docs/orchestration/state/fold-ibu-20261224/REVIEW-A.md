# Test A (science): A-RULES.md c717cf37, a.py 922cf3e0, test_a.py df4a0909, read 2026-12-24T01:37:26Z: sound; two small changes to the controls, then the difference
I ran test_a.py (12 lines ok); a.py itself wasn't run. ref_g1.py and ibu1.py in code/ equal commit 7f429715.
- **Catching the spectrum:** right. unfold_ibu calls did.ibu by its module; the first call is "fold", with one recorded iteration the final result; control 2 (sixteen committed cells to 1e-6) and control 3 (own fold) would show a mix-up, also a dropped empty true cell.
- **Control 2:** right; 16 committed ratios, fold, K = 5.
- **Control 4a** adds up the weights directly and doesn't go through box_sums, which makes the sums for A to D. **4b** compares only the numbers 2 and 2, not which bins.
- **Reported uncertainty:** version 2's for both: right, it's the printed one.
- **Planted faults:** 7 of 9 caught. Not caught: box_sums without the factor; "above half" instead of "above the whole". The code is right in both.

# Difference, 2026-12-24T01:56:08Z: A-RULES.md 6ccb6d00, a.py f668db95, test_a.py 352d0969: nothing open, yes to one run
4a goes through box_sums (F and VF), 4b compares names; tests pass here.

# 2026-12-24T02:00:04Z: a.py c162f949, A-RULES f1d74c00, test 99d26d4c (three empty true cells): right, yes to the restart
The first start stopped with an IndexError before any number. My first reading had missed it.

# Result, 2026-12-24T02:07:30Z: A-RESULT.md 5f5d0e47, a-1.json bbedc6a0
Not for COVFIX, tune-generator, Codex or agy.
- **A = 2 and B = 11 confirmed** with check-a.py: counts, background and reported uncertainties taken from T1h's sums and the committed files, same lists of cells and bins. The E_avail x W folds add up to those of E_avail (0.2% off where the bin below 1000 counts is left out) and W. The fold per event itself wasn't made again (closed files).
- **11 hangs on one bin:** E_avail 0.1-0.2 misses by 6.857%, reported 6.845%. By the rules it counts.
- Boxes 2, 6, 10, 14 confirmed: pT below 0.7, q3 above 2, W below 1.8; none in a reported cell.
- **To correct:** the page says part of the IBU's 2 may come from averaging. It can't: the IBU has only one factor per wide cell, and control 3 shows that the fold with them is its own prediction. The R03 remark also compares the two results indirectly. What makes the comparison unfair is the version.
