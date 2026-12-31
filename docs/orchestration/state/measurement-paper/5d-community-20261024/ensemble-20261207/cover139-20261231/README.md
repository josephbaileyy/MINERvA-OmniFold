# Coverage test of binned IBU in five observables at 139.57 MeV (S296): the jobs

How often do binned IBU's intervals contain the truth, for the same 600 pseudo-experiments as in OmniFold's test? The declaration is bound:
`docs/orchestration/state/v2-20261130/binned5d-interval-20261231/DECLARATION.md.txt`, d16d7c88460f1becbd7333ad66af28ad6e5fb5b24d410d5c86c20d13f451666a (a byte-for-byte copy, as text). This package
authorizes nothing: each step needs its own signed line and its own window of cov2d. Nothing has run. Runs are planned from 16 January 2027, 06:00Z, to 2 February, 18:00Z.

| Step | What | Nodes of m5425 | Time limit | Node-hours at most |
|---|---|---|---|---|
| `trial` | two pseudo-experiments of each tune, the first two seeds | 1 | 0:30 h | 0.5 |
| `main` | the other 1,427 unfoldings, 12 of them repeats on another node | 2 at once | 2:30 h | 5.0 |

Expected: 1 to 3 node-hours for both. REF-G1-139's 2,180 units of the same method took 0.98 h on one node with 22 processes, about 36 s per unit; a pseudo-experiment reads 47 variations and takes longer.

**The declaration's limit is 10 node-hours for everything.** The trial predicts the whole, with a factor of 2 for many processes at once. Above 10 it stops with exit 7, `main` can't start, and the director is asked.

## What runs
- `nd-unfolding/ibu_cover139/ibu_cover139.py` unfolds: OmniFold's writer builds every experiment, and REF-G1-139's binned IBU takes the place of the unfolding.
- `run_cover139.py`, beside it, gives a node its share. One run of each kind goes first and is measured; then as many processes start as fit into the memory with 20 % to spare, at most 24.
- **A repeat never runs on the node of its first run.** `main` excludes the trial's node, the eight repeats of the covariance go to the other of its two nodes, and the job and `unpack_cover139.py` compare the names.
- If a process fails, nothing new starts. The finished files are archived all the same, but the fetch brings results only from a job that is done; otherwise logs alone.

## Where the files lie
- **Read:** the 736 files of `reads.txt`, without moving an access time (O_NOATIME, no fallback). 713 are OmniFold's list for the same variations; the others are the map of the missed events (the only one in the
  project space), the two gates' clipping files and the 20 shifted-muon files, which may be deleted from 12 February 2027. Every file is compared with its sha256 by the program that uses it. One folder is listed: `bank_v2`.
- **On scratch:** one new folder `cover139-<step>-<UTC>` per step: a sparse clone, logs, one archive per node. The unfolded files are made in the node's memory. Estimate: under 2 GB in all; the fetch refuses more than 3 GiB.
- **At home:** results only in the closed folder `/home/agent/ibu-chi-data/cover139-closed`, mode 700. It must be on the closed list before the first fetch. Everything else goes to `ibu-chi-data/cover139`.

## Steps
1. `trial/connect_cover139_trial.sh <its sha256> <token> submit`, after the job `… fetch <folder>`, then `python3 -I -B unpack_cover139.py fetch-<UTC> <that fetch's s.err>`.
   At home: control 1 for these four, and time, memory and size to the director. No unfolded value is looked at.
2. `main/connect_cover139_main.sh` in the same way. It refuses unless exactly one trial is done.
3. At home, with R = `<closed>/products`: the five comparisons of `ibu_cover139.py compare`, then `ibu_cover139_read.py` with `controls`, `limits`, `grade` and `offset`, each once. `review` recalculates with its own code.
   The full output is committed before any sentence is written.

`mk_cover139.py` writes the scripts from those of the 2D package (`../ibu2d-20261230`), which review has read; `--check` compares. `C` is the commit with the programs; while it is zero there is no launcher.

**Tests:** `tests/test_cover139.py` (11), one of which runs the programs' own 35 tests in a folder with the listed files alone. Planted faults, all noticed: 34 here (`tests/mutants_cover139.py`), 101 in the three programs
(`nd-unfolding/ibu_cover139/mutants_ibu_cover139.py`). Not tested before the real run: Slurm itself, and the speed and memory on a node.
