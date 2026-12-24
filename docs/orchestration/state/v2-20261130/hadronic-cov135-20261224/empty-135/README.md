# The 135 MeV list of empty bins

`empty.json` is the list that section 1 of `../DECLARATION.md` asks for. A bin is empty if no simulated event that passes the truth selection falls in it. The list comes from true coordinates only and holds no result.

- **Made once,** on 2026-12-24, by `nd-unfolding/v2_hadronic_cov_run.py empty` at 57875d8a22c077b50515f786287630febbb1cfd6 (#2878).
- **Read:** the column `fine_index` of version 1's `weights.npz` and of the 139.57 MeV table. No other column, and no pseudo-experiment.
- **Check passed:** from the 139.57 MeV table, the same function returned the committed 139.57 MeV lists exactly.
- **Outcome:** 15 empty bins in E_avail with q3, the same ones as at 139.57 MeV. None in E_avail, q3, W or E_avail with W. That leaves 34 and 42 bins of the two pairs to test, and all 20 single ones, unless a central value turns out to be zero or below (section 1).

The one run reads this file at this place and refuses a list that was made by other arithmetic.
