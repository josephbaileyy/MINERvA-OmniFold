# GENIE's two pion variations at 139.57 MeV

By limitation-resolver, 26 December 2026. **State (1 January 2027): has run once (job 64291711), and its GOs are used up.** The rule below holds. Another run would need its own signed GO and cov2d's window.

**CITABLE FOR:** what the job calculates, and the rule fixed before it.
**NOT CITABLE FOR:** the shifts themselves. They are in [`../RESULT-20270101.md`](../RESULT-20270101.md).

**Result:** at 139.57 MeV the largest shifts are 0.75% (`FrInel_pi`) and 0.79% (`FrAbs_pi`), each below 1% with two statistical errors added. eav139 confirmed both on 1 January 2027 with a program of its own, starting from the job's sums.

**Why:** the note says that GENIE's variations of pion rescattering in the nucleus (`FrInel_pi`) and of pion absorption (`FrAbs_pi`) change dσ/dE_avail by less than a percent, with 0.74% and 0.82% as the largest shifts. Both were calculated with 135 MeV subtracted per charged pion. Version 2 subtracts 139.57 MeV.

## The rule, fixed before the run

- **"Less than 1% in every bin" holds** if |shift| + 2 statistical errors is below 1% for both variations, at −1 and +1 sigma, in all seven E_avail bins at 139.57 MeV.
- **Otherwise** the note gives the largest shift as a number.
- **No answer at all** if a variation leaves the weights unchanged in any process: `readout.py` stops then, because a shift of 0 would pass the rule.
- The 135 MeV shifts come from the same events. They are shown beside the old 0.74% and 0.82% and decide nothing.

## What runs

One job, `pionfsi`, on one CPU node of m5425 for at most 30 minutes (0.5 node-hours).

- **Events:** 120 processes make 40,000 events each, 4.8 million together, on hydrocarbon from 0 to 50 GeV, with today's GENIE set-up. The old result had 2 million.
- **New events, on purpose:** the old event files may be deleted by NERSC at any time. The new ones use version 2's flux directly, so no later flux correction is needed.
- **Weights:** GENIE's own tool `grwght1p` at −1, 0 and +1 sigma, called as in `run_fsi_reweight.sh`.
- **Sums:** `pion_sums.py` adds up the weights per E_avail bin, for both mass values. These sums come home as text, with a table of times and the last lines of one process's logs, which can show single simulated events. The events stay in the node's memory and are deleted.
- **At home:** `readout.py` gives the shifts, their errors, and the rule's answer. The error comes from leaving out one process at a time.

**What a shift is:** a bin's share of all charged-current events with the variation's weights, over its share without them, minus 1. The variations move energy between particles and leave the total cross section alone, so this is the shift of dσ/dE_avail.

**What it reads besides its clone:** one file, GENIE's reduced cross-section table `gxspl_CH.xml.gz`, from the permanent copy that cov2d made on 29 December, because NERSC may delete the file on scratch. The job copies it without changing its access time and stops if its sum isn't the recorded one. If it's gone, the login step stops.

**Expected time:** about 10 minutes. From the first runs: 2 ms per event for making it, 4 ms per event and variation for the weights. GENIE is stopped 24 minutes after the start in any case.

| File | What it is |
|---|---|
| `3d-unfolding/genie/pion_fsi139/sbatch_pionfsi.sh` | the job |
| `3d-unfolding/genie/pion_fsi139/pion_sums.py`, `readout.py` | the sums; the result and the rule |
| `submit_remote.sh`, `fetch_remote.sh` | the login step (limits, a clone of the listed files, the job's tests, one held job, then released) and the read-only fetch, from `gensamples-20261224/measure`, here in `launch/` |
| `mk_pionfsi.py`, `connect_pionfsi.sh` | the launcher and its generator: small139-20261222's, with its name, title, output folder and two checksums changed |

**Check the launcher:** `python3 -B mk_pionfsi.py --repo <clone> --check`.
**Tests:** `python3 -B tests/test_pionfsi_launch.py` and `python3 -I -B 3d-unfolding/genie/pion_fsi139/test_pionfsi.py`.

**Not tested here:** the connection, NERSC's Python set-up, and GENIE itself. The test that reads ROOT files needs PyROOT, which this machine lacks. It runs at NERSC before the job is submitted, and the login step stops if it is skipped or fails.

**After the fetch:** cut `sums.jsonl` out of the fetch's output, check its sha256, then `python3 -B readout.py sums.jsonl --out result.json`.
