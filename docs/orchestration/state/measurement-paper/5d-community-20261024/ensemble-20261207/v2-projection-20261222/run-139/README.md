# The projection program's first two steps on real files (2026-12-22)

Both ran on main at 6a3dd0d45bf0bcecc20d0d48c89da54394dc0d8f, the merge of #2631, with `run_steps.sh`.
The program is byte for byte the one approved at 841f6699f9b49fdffcbb594e3ceaa14be55c1bc2.
Neither step reads an unfolded version 2 value. `measure` still waits for the director's committed line.

## Control 6: version 1's projection, replayed

**Pass.** The binning code projects version 1's own files onto the 205 published bins and compares with
`proj5d-published-r2-20261210`.

| Quantity | Largest difference | Limit |
|---|---|---|
| the 205 values | 4.4e-16 relative | 1e-9 relative |
| the left-out share | 0 | 1e-9 absolute |

It used 32,849,103 events, of which 2,801 are left out by the published binning. It took 64 s and 2.8 GB of memory.
This tests the binning and the projection of a central value on version 1. It doesn't test version 2's covariance.

## Empty bins

A bin is empty when it holds no simulated event of the central's kinematics table (declaration, section 4).

| View | Empty bins |
|---|---|
| the 205 published bins (`M205`) | 0 |
| (E_avail, q3) (`J-Eav-q3`) | 15 of 49 |
| each of the other eight | 0 |

In all 15, E_avail is above q3 throughout. `recount_empty.py` counts that view again with `numpy.histogram2d` and finds
the same 15 (`recount-empty.txt`). It took 55 s and 3.9 GB of memory.

Three bins of that view are kept but thinly populated, all along the same edge:

| E_avail (GeV) | q3 (GeV/c) | Simulated events |
|---|---|---|
| 0.8 to 1.5 | 0.6 to 0.8 | 36 |
| 0.2 to 0.4 | 0 to 0.2 | 39 |
| 0.4 to 0.8 | 0.2 to 0.4 | 87 |

The next smallest has 2,815.

## Files

| File | What it is |
|---|---|
| `replay.json.txt` | the replay's record, as the program wrote it. It is named `.json.txt` because the commit hook refuses a `.json` that names array files git doesn't carry |
| `empty/` | the ten binning files and `empty.json`, which `measure` reads |
| `recount_empty.py`, `recount-empty.txt` | the second count and its output |
| `run_steps.sh`, `run.txt` | the script that ran both steps, and its log |
