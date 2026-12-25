# W injection at 139.57 MeV: grade by the declaration

PRELIMINARY. Simulation only.

## 1. Control at 135 MeV (section 3)

| quantity | found | declared |
|---|---|---|
| rows | 32846302 | 32846302 |
| pseudo-data rows | 20402537 | 20402537 |
| mean factor | 1.0529 | 1.0529 |
| injected feature | 0.231024 | 0.231024 |
| feature bins | [1] | [1] |
| ratio, seed 42 | 0.1798 (difference -0.0001) | 0.1799 within 0.010 |

**The control passes.**

## 2. The rule at 139.57 MeV (section 4)

Mean factor 1.0529 (at least 1.01), injected feature 0.231024 in W bin [1].

| seed | ratio | peak bin, unfolded over truth |
|---|---|---|
| 42 (decides) | 0.1793 | -4.14% |
| 52 | 0.1801 | -4.16% |
| 62 | 0.1803 | -4.17% |
| 72 | 0.1803 | -4.17% |
| 82 | 0.1803 | -4.16% |

**W meets its criterion:** ratio 0.1793 for seed 42, limit 0.20. Five seeds: 0.1793 to 0.1803.

## 3. Printed without a rule, seed 42

- W spectrum, unfolded over truth, six bins: +3.13%, -4.14%, +2.64%, -0.20%, -0.05%, -0.03%
- (E_avail, W) cells with W 1.1 to 1.4 GeV, E_avail upward: -9.24%, -3.17%, -2.21%, -4.42%, -7.95%, -8.22%, -8.45%. Range -9.24% to -2.21%.
- Allowed in the peak bin: 4.62%. Control, same bin: -4.15%; same cells: -9.42%, -3.22%, -2.22%, -4.43%, -7.96%, -8.13%, -8.35%
- The same cells, all five seeds: 42: -9.24% to -2.21%; 52: -9.39% to -2.21%; 62: -9.35% to -2.25%; 72: -9.38% to -2.19%; 82: -9.34% to -2.24%

Input sha256 26fbfc8b8d6ef46171c7cfe8360c457e11014dac22b3f1b052700190ffbc134b; program sha256 c71fafc5d38e593c5f75a262b470a64725c23a5881b6b6247f88dc1683961aa1.
