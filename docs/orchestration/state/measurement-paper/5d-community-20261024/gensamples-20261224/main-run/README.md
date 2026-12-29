# The larger GENIE and NuWro samples: the main run

**State:** written and tested on stand-ins, not run. It authorizes nothing: before any event is made, the director binds the declaration, and each connection needs a plan line, the director's GO and cov2d's window.

**Why:** in today's samples only 131 GENIE and 227 NuWro events have a neutrino energy of 40 to 50 GeV. The question, the weights, the checks and what follows from them are in the declaration. Not for version 2.

**What runs:** one job, `gensamples`, on one CPU node of m5425 for at most 3 hours. The measuring job (`../measure`, 29 December 2026: 240 of 240 steps good, 205 seconds) gave time, memory and size. From its table
`plan_pieces.py` calculates the list of processes, `3d-unfolding/genie/larger_samples/plan.tsv`:

| sample | 0 (NuWro 0.5) to 10 GeV | 10 to 50 GeV | 50 to 100 GeV |
|---|---|---|---|
| GENIE | 32 × 625,000 | 20 × 500,000 | 4 × 250,000 |
| GENIE with 2p2h | 32 × 625,000 | 20 × 500,000 | 4 × 250,000 |
| NuWro on hydrocarbon | 50 × 400,000 | 25 × 400,000 | 5 × 200,000 |

- **Price:** 1.28 node-hours expected, 3 at most.
- **An upper limit for NuWro:** converting 10,000 events took less time (22 s) than converting 5,000 (26 s), because the short processes all start converting at once. So the whole 22 s count as time per event. NuWro will probably be faster.
- **Seeds** 7200000 to 7200191, one for each process.

**What it reads,** each with O_NOATIME and compared with `inputs.sha256` before the first event: GENIE's reduced cross-section table (its checksum is the one the measuring job read) and the six files with neutrino directions. The table comes from
its permanent copy in the project space, made on 29 December 2026, because NERSC may delete the one on scratch at any time. The directions come from scratch.
No older record holds a checksum of the table. That it's the table of today's samples is tested by the declaration's third check, the total cross section.

**What it leaves:** nine files of sums, GENIE's cross-section graphs, the table of processes and logs, below 1 GB. The events stay in the node's memory and are deleted. A run that has started is never continued or repeated by these scripts.

**At home:** the fetch's output holds the generators' cross sections and stays on our machine; its names and checksums are committed before anybody reads it. `unpack_main.py` writes the ten files if each is what the job made.
It refuses a job that hasn't ended by itself with its own `DONE`, and a fetch that isn't complete.
Then `3d-unfolding/genie/larger_samples/compare_today.py` makes the declaration's checks, before any comparison with data.

| File | What it is |
|---|---|
| `mk_gensamples.py` | writes the next two from the measuring job's, which have run; with `--check` it compares them |
| `submit_remote.sh` | the login step: queue, balance and scratch limits; a clone of the listed files at a fixed commit; the tests of the job and of the filling program; one held job, checked, then released |
| `connect_gensamples.sh` | the launcher |
| `3d-unfolding/genie/larger_samples/sbatch_gensamples.sh` | the job |
| `fetch_remote.sh`, `unpack_main.py` | the read-only fetch, and its unpacking at home |
| `tests/test_gensamples_launch.py` | tests of all of them. `FILL_PY=<a Python with ROOT>` also runs the filling program's tests from the clone; one test calculates `plan.tsv` again from the measuring job's receipt |

**Not tested here:** the connection, the clone from GitHub, NERSC's own Python setup and the generators with this many events.
