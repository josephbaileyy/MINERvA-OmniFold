# Do MINERvA's files treat data and simulation alike? Range muons, q0 and the sum behind E_avail

**State:** the first look ran on 2026-12-23 and answered only part C. **This is the second look, not run yet.** Ordered by the director on 2026-12-23 (RECO-VARS-1223); line 18 of the NERSC plan. Written by limitation-resolver.

## The first look, and what was changed because of it
**The program and the rules below were changed after the first output had been seen.** The limits are the same as before (0.01, 0.1%, 1%, 0.003).

| Part | First look | Changed |
|---|---|---|
| A | Not read. MINERvA stores q/p in 1/GeV; the program multiplied it by a momentum in MeV, so no muon fell inside the histogram. The made-up test files had the same wrong unit | The unit. New rule: A is not read if fewer than 95% of the muons are inside the histogram. A test on real muons. Momentum bins now cover all momenta |
| B | Not read. The program took all events, and 16-17% of the simulation differed from its own other half by more than 0.1% | Only selected events, with exactly the cuts of the earlier check that found q0 to be a function of the sum (`measurement-paper/phase1/mp1/s0_inspect_q0_g2.py`, lines 119-127); a test compares the lines. The control now compares each tenth of the simulation with the other nine, because selected events are fewer. For the same reason the table is read between two events up to 2% apart (before: 0.5%); on a made-up curve with the known bends that adds far less than 0.1% |
| C, energy sum | The same in data and simulation, in 1A and 1B | Nothing; it runs again |
| C, muon fuzz | Left out: the tested sum doesn't hold in the simulation either | Dropped |

**If B's control fails again, B stays unread, and there is no third attempt before the release** (the director).

The first output is in `receipts/look-20261223T223412Z/`, made by the program at dfc2d8f5b22389d34846ebef268279dd68ced4cd.

A reading of the code found one deliberate difference: MINERvA scales the MINOS part of the muon momentum up by 3.6% in data only. For curvature muons our files show it. Range muons and q0 had not been compared.

## What runs
- `range_q0_look.py`: reads a few columns of five files, once, read only, with `O_NOATIME`. It prints counts, medians and largest differences, never a single event.
- `connect_range_q0.sh`: sends it to a NERSC login node. One connection, no job, nothing written there; one thread, 4 GB of memory and 15 minutes at most. It refuses with less than 35 minutes of the key left. Written by `mk_connect.py` from the coverage test's `connect139.sh`.
- `tests/test_range_q0_look.py`: the program on made-up files (needs uproot) and on real muons from November (`precharge-20261125/inputs/events`), the launcher against a stand-in for ssh.

| Part | Files |
|---|---|
| A, muons | November's muon file (all playlists), and the four files below. If November's file is gone, the four must do |
| B, q0, and C, the sums | one data and one simulation file each of playlist 1A (older processing) and 1B |

## How to read the result (fixed before the run)
| Printed | Outcome | Consequence |
|---|---|---|
| A, both classes, data and simulation | at least 95% of the muons inside the histogram | A can be read. Otherwise it is not read |
| A, curvature | data / simulation 1.036 within 0.01 | the control holds. Otherwise A is not read |
| A, range | 1.036 within 0.01 | range muons carry the scale too: no consequence |
| A, range | 1.00 within 0.01 | the scale is missing for range muons in data: to the director and Joseph before any release |
| A, range | anything else | no conclusion; to the director |
| B, control and data (selected events) | at most 1% of the events left out, in each of the two | B can be read. Otherwise no conclusion |
| B, control | each tenth of the simulation against the other nine: no difference above 0.1%, apart from at most 0.1% of the events | the control holds. Otherwise B is not read |
| B, data against simulation | the same bound | q0 is the same function in both: no consequence |
| B, data against simulation | more than that | q3 and W are not comparable between data and simulation: to the director |
| C, the energy sum | holds within 0.1% for at least 99.9% of the simulated events | the sum can be read. Otherwise it is left out |
| C, if readable | the same bound in data | the sum is made alike: no consequence. Otherwise to the director |

**Which files count for A.** November's file. The single files are a cross-check. If November's file is gone, both playlists must give the same outcome, the curvature control must hold in both, and the error of each range ratio must be at most 0.003. Otherwise there is no conclusion.

**B and C are read for each playlist on its own.** One deviation, in one playlist, is enough to go to the director. A missing part has no result; the others are still read.

**Supporting evidence for A.** The program also compares the momentum used with the stored range momentum. If that ratio is higher by 1.036 in data than in simulation, it shows the scale directly. If it is the same in both, it says nothing: the stored value may already contain the scale. (The first look points that way: the smallest ratio is about 1.002 in both.) It doesn't change the outcome in the table.

The allowance of 0.1% of the events covers the bends of the curve, where the table is read between two events.

## What this can't show
- Whether the energies themselves are calibrated alike in data and simulation. The checks compare sums and corrections made from them.
- Whether E_avail is right: C covers a sum that contains its two main inputs, not the inputs one by one, and not the muon fuzz.
- In A, a true difference between range and curvature momentum in data would shift the range ratio too.
