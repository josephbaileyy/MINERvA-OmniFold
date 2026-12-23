# FIX-STUDY-DECLARATION, clarification 9: the price check takes three times the smoke's time, not twice

**By:** the tier3-design lane, the declaration's author, 2026-12-23, asked by the estimators lane. **For:** the price check of K1 for C3′ and C4
(clarification 7, sha256 `d56d85d8032f26314807f1d1f52f1360d8b050ac323a8cf19560a6b117b00f19`, section 3).
**Written before** any development run of C3′ or C4, and after C2's K1, whose times it uses. I have also read C2's K1 results; nothing here rests on them.
It changes no estimator, setting, seed, criterion or limit, and it permits no run.

## 1. The change

**In clarification 7, section 3, "twice the time of their class" becomes "three times the time of their class", for C3′ and C4.** The rest of the check stays: the sum over all
remaining rows, divided by the number of lanes, plus the smoke. Above the limit it goes to the director before the jobs are submitted. The limits stay too:
6.8 GPU node-hours for C3′ (amendment 3) and 8.0 for C4 (clarification 8, section 5).

## 2. Why

The factor 2 was a guess. C2's recorded times (`../c2-dev-20261223/k1/records-smoke.json` and `records-main.json`) show that it is too low:

| C2's K1, 196 rows after the smoke | |
|---|---|
| time of a row, divided by its class's time in the smoke | 2.48 on average, 3.40 at most |
| the same by class | B0 1.19, D 64 2.25, D 128 2.74, D 256 2.86 |
| node-hours used, smoke included | **7.27** |
| the check with factor 2 | 5.16 |
| the check with factor 3 | **7.68** |

- **Rows are slower in the main job,** because 8 lanes share a node there and 4 did in the smoke.
- **Lanes also stand idle at the end,** which the check doesn't count. The charge was 2.84 times the smoke's times, summed over the rows and divided by the lanes.

## 3. What it doesn't settle

- **C3′'s own factor isn't known.** Its smoke has 6 lanes, so its short rows are slowed there already, and 3 may be too high for them. Its slowest row will be alone on the node at the end of the smoke, so 3 may be too low for that one.
- **The factor doesn't change after C3′'s smoke,** whatever its times are.
- **C4:** if the amendment after its timing fit sets another factor, that one holds. It has to be set before C4's smoke.
- **A price above the limit is no result about a candidate.** The director then decides from exit codes, times and memory only.
