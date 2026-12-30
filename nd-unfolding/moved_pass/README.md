# One pass over the simulation's event files

For the test of how the method should count simulated events whose true muon lies in the reported range but which fail another part of the phase space. Today they are subtracted as background. No measured data are used: the comparison opens the event file of version 2, which also holds the measured events, and takes only its simulated ones.

| file | what it does |
|---|---|
| `moved_dump.cpp` | reads one run period once and writes the background rows with their truth, for the rows that may move also each weight variation and the recoil energies, and the same for the ten shifted muon versions |
| `check_moved.py` | compares the new files with version 2's saved ones: rows, coordinates, weights, all exactly; true E_avail may differ by one float32 step |
| `run_moved.py` | private copy of one flux file, build, one process per run period, comparison |

The tests use stand-ins for MINERvA's classes (`mock/`) and made-up events. They need ROOT and a C++ compiler, and are skipped without them:
`python -B test_moved_dump.py`, `test_check_moved.py`, `test_run_moved.py`. The three `mutants_*.py` plant faults; on 30 December each one was found.

Launch package: `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/movedpass-20261226`.
