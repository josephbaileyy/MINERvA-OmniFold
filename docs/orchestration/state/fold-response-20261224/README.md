# Changed hadron responses and the folding test (tests T1j and B4)

science, 23 and 24 December 2026. **PRELIMINARY (not released).** Follows the folding tests in `../muon-fold-20261223/` (T1) and `../fold-hadronic-20261223/` (T1h) and the repeat of the background cleaning in `../fold-cleaning-20261224/` (T1f).

**The question:** can a changed response to protons, mesons, electromagnetic or other deposits explain why the five-observable result, passed back through the simulated detector, doesn't give back our counts?
- **T1j:** existing results of our data, unfolded with the normal and ten changed responses, each passed back through its own response.
- **B4:** fake data with a changed response, unfolded with the normal one; **C** is the control without a change.

**Read first:** `T1g-RESULT.md`. The sentence that the fixed rules give isn't the finding; the page says so and says what was found.

## The run
The sums come from one job at NERSC on 24 December (`nd-unfolding/cause_run/`, by bias-plan). They were read once, with programs and rules fixed before the output existed.

| fixed before the output | file | sha256 |
|---|---|---|
| rules and limits | `T1g-RULES.md` | `41ee50bfe5ee16ff1e9d056cf8823ceff2b1feda5469c800bc8ce8d5ded05726` |
| wording for "no sign" | `T1g-RULES-ADD-1.md` | `370eb03670b5e17edab2e5c1d0b7c17eec5f2c2f8357109609eda9ad3233d966` |
| reading program, read by review | `read_c.py` | `3a80895aa7e54364c049a33610056933e6484b1a9935d34372317653e446a494` |

## Files
| file | what it is |
|---|---|
| `read_c.py`, `read-c-1.json` | applies the rules; all printed numbers |
| `test_read_c.py`, `test_read_c.txt` | 41 checks of the program on made-up sums, and their output |
| `T1g-RESULT.md` | result page |
| `recalc_t1g.py`, `recalc-t1g-1.txt`, `REVIEW-t1g-result.md` | review's own recalculation from the job's sums, its output, and their report. **The table "at most" on the result page comes from here** |
| `check-t1g-result.py` | review's check of the printed numbers |
| `after_c.py` | science's estimates from the printed numbers, made afterwards. Only the table of cells still uses them |

**Kept out of this folder:** the job's 22 files with sums per bin, because some sums can hold a single event. They are in the hub; the list of their sha256 has the sha256
`8779b78119adf47857d8583b8bb9312ba28308e28f134359445fc516f59950ec`. "hub/" in the texts means the lanes' shared folder outside this repository. The programs need files from there and don't run from the repository alone.

**Differences from the files in the hub:** `T1g-RULES.md` and `T1g-RESULT.md` have one marker line more here (`absence-ok`), which a check of this repository asks for. Without that line they have the sha256 `41ee50bf…` above and `b32eb12026dd8ced54e0014e549c71c771734eada1749fac1a7a81d28824dac8`.

## Second reader
review read the rules and the program before the output existed. Afterwards they recalculated all values from the job's sums with their own program: the same numbers. Their changes are in `T1g-RESULT.md`.

## Not run
B1, B2, B3 and B5, named in the rules, need fake data with a truth like our data. No suitable truth was found, so the director dropped them. The rules name the tests T1k (withdrawn) and T1l for this; they have no record here.
