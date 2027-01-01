# The interaction types of the simulated signal in the sixteen regions

**PRELIMINARY. State:** done. Job 64108021 ran and was fetched on 29 December 2026; the result is in [RESULT.md](RESULT.md), the numbers in `types.json`. A new connect would need the director's signed line and cov2d's window again.

**Question** (asked for by the director on 28 December 2026): which share of the simulated signal in each of the sixteen regions comes from quasielastic scattering, 2p2h, resonances, and deep inelastic scattering? It is MINERvA Tune v1 before unfolding, so no result of the data goes in.

**How:** version 2's event table doesn't hold the interaction type. The twelve files of October (`docs/orchestration/state/measurement-paper/phase1/mp2`) do, for every simulated signal event in the row order of version 1. So the program first shows that the rows are the same events: p_T and p_parallel have to be equal in every row, bit for bit. If one row differs, it stops and writes nothing. The regions and the weights are version 2's.

| step | what it does |
|---|---|
| `submit` | one job in the shared queue, 16 of a node's 256 CPUs for at most 30 minutes: at most 0.03 node-hours on m5425. A few files in a new folder on scratch |
| `fetch` | the logs and the table, as text |

It only reads the permanent copies in the project space, each held to its sha256: `permanent-mp2-s1-20261228` (13.7 GB) and version 2's event table in `permanent139-2to5-20261226`.

**The codes:** 1 QE, 2 RES, 3 DIS, 8 2p2h, from MINERvA's tutorial (`studies/PerEventVarByGENIELabel.h` at commit 5fdc3f86). All others together are "other"; which codes occur is printed.

**After the fetch,** at home: `table.py types.json home-totals.npz`. The job's sums over all types have to equal those that we calculated from our own copy of the event table before the job; then it prints the shares with the statistical uncertainty of the simulation.

    ./connect_inttypes.sh <sha256 of connect_inttypes.sh> <cov2d's token> submit [--check-only]
    ./connect_inttypes.sh <sha256 of connect_inttypes.sh> <cov2d's token> fetch <PW name> [--check-only]

`submit_remote.sh` and `connect_inttypes.sh` are written by `mk_launch.py`, the launcher from the one that ran for `inputs-copy-20261227`; its gates are unchanged. `regions.npz` is written by `mk_regions.py` from the constants of the packed weights.

## Tests

`test_int_types.py` compares every number with a plain loop over made-up events. `test_launch.py` runs the login step, the job and the fetch with stand-ins for Slurm. They need numpy and connect to nothing. All 43 planted faults were noticed (28 December 2026).
