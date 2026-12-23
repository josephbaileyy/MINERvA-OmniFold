# Do MINERvA's files treat data and simulation alike? Range muons, q0 and the sums behind E_avail

**Not run yet.** Ordered by the director on 2026-12-23 (RECO-VARS-1223); line 18 of the NERSC plan. Written by limitation-resolver.

A reading of the code found one deliberate difference: MINERvA scales the MINOS part of the muon momentum up by 3.6% in data only. For curvature muons our files show it. Range muons and q0 had not been compared.

## What runs
- `range_q0_look.py`: reads a few columns of five files, once, read only, with `O_NOATIME`. It prints counts, medians and largest differences, never a single event.
- `connect_range_q0.sh`: sends it to a NERSC login node. One connection, no job, nothing written there; one thread, 4 GB of memory and 15 minutes at most. It refuses with less than 35 minutes of the key left. Written by `mk_connect.py` from the coverage test's `connect139.sh`.
- `tests/test_range_q0_look.py`: the program on made-up files (needs uproot), the launcher against a stand-in for ssh.

| Part | Files |
|---|---|
| A, muons | November's muon file (all playlists), and the four files below. If November's file is gone, the four must do |
| B, q0, and C, the sums | one data and one simulation file each of playlist 1A (older processing) and 1B |

## How to read the result (fixed before the run)
| Printed | Outcome | Consequence |
|---|---|---|
| A, curvature | data / simulation 1.036 within 0.01 | the control holds. Otherwise A is not read |
| A, range | 1.036 within 0.01 | range muons carry the scale too: no consequence |
| A, range | 1.00 within 0.01 | the scale is missing for range muons in data: to the director and Joseph before any release |
| A, range | anything else | no conclusion; to the director |
| B, control and data | at most 1% of the events left out, in each of the two | B can be read. Otherwise no conclusion |
| B, control | no difference above 0.1% in the simulation against itself, apart from at most 0.1% of the events | the control holds. Otherwise B is not read |
| B, data against simulation | the same bound | q0 is the same function in both: no consequence |
| B, data against simulation | more than that | q3 and W are not comparable between data and simulation: to the director |
| C, each sum | holds within 0.1% for at least 99.9% of the simulated events | the sum can be read. Otherwise it is left out |
| C, each readable sum | the same bound in data | that sum is made alike: no consequence. Otherwise to the director |

**Which files count for A.** November's file. The single files are a cross-check. If November's file is gone, both playlists must give the same outcome, the curvature control must hold in both, and the error of each range ratio must be at most 0.003. Otherwise there is no conclusion.

**B and C are read for each playlist on its own.** One deviation, in one playlist, is enough to go to the director. A missing part has no result; the others are still read.

**Supporting evidence for A.** The program also compares the momentum used with the stored range momentum. If that is 1.036 in data and 1 in simulation, it shows the scale directly. If it is 1 in both, it says nothing: the stored value may already contain the scale. It doesn't change the outcome in the table.

The allowance of 0.1% of the events covers the bends of the curve, where the table is read between two events.

## What this can't show
- Whether the energies themselves are calibrated alike in data and simulation. The checks compare sums and corrections made from them.
- Whether E_avail is right: C covers sums that contain its inputs, not the inputs one by one.
- In A, a true difference between range and curvature momentum in data would shift the range ratio too.
