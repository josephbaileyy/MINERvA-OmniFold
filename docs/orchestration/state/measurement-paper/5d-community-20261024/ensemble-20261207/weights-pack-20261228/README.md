# Version 2's per-event weights, packed for the release

**State:** second version of `../weights-pack-20261227`, written and tested on made-up data, not started. It authorizes nothing: each connection needs a plan line, the director's GO and cov2d's window.
Packing publishes nothing. The route and the publication are Joseph's decision.

A user who wants the uncertainty in bins of their own needs the weight of every event in every unfolding that makes version 2's covariance. These files lie
on scratch at NERSC, one per unfolding, and NERSC may delete them from about 5 February 2027. This job packs all 2,204 columns in 47
files, into the project space. After reading back, they are also the permanent copy (the director, 26 December 2026).

**Why a second version.** The first job (64039976, 28 December 2026) stopped while packing, after 46 of the 47 files: `HighQ2_1` has negative weights, and the program refused them.
They have been known since September: in `HighQ2_1` and `LowQ2_1`, and in no other variation (`docs/orchestration/EXCEPTION-20260927-s5p-pilot-negative-rate-resubmission.md`).
The director decided on 28 December to pack them exactly as version 2 used them; nothing is cut off. What changed:
- **The weights:** negative ones are allowed in exactly these two columns. The log gives their number and their share of the column's sum; a share above 1e-4 stops the job. In any other column a negative weight stops it, and a weight that isn't finite stops it everywhere, with a message of its own.
- **The factor of a fine cell**, cross section over sum of weights: right also where both are negative, and never negative itself. A sum of zero in a cell with a cross section stops the job, and so do opposite signs. The log gives the number of cells with a negative sum.
- **The target** is a new folder. The first one is incomplete and isn't a copy of anything; this job doesn't touch it. The login step still refuses a second submission, but passes over the first job's run folder.

`newbins.py` needed no change: it adds negative weights like any others. The made-up data now hold some, so its tests show that.

| | |
|---|---|
| Columns | the central unfolding; 2,000 statistical replicas; 10 with shifted kinematics; 8 for the detector response; 3 run periods and their 3 simulated truths; and 179 from `../missed-weights-20261226/runs`: flux 100, interaction 67, detector 8, starting shapes 4. `list.tsv` |
| Read | weights, results and event tables, about 320 GB on scratch and in the project space. The results of the 179 are read from inside the archives of their run. Each file is compared with its sha256. Those on scratch keep their access time; those in the project space are opened as usual, because no record shows that a node may keep it there |
| Written | `/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228`, a new folder, about 230 GB in fewer than 130 files |
| On scratch | one folder `wpack-<UTC>`, under 40 files and 20 MiB |
| Job | `weights_pack`, account m5425, two CPU nodes, limit 1 hour: at most 2 node-hours |

**Measured here on the real central file:** one column takes 4 s to pack and 1.4 s to read back, with 1.1 GB of memory; 131 MB become 102 MB. The event table takes 42 s.
With 21 processes on each node that gives about 5 minutes for packing if the disks keep up. The first job needed 7 minutes for it, and 2.5 minutes for the step before. Reading back hasn't been timed there, so the limit stays an hour.
Each process is held to 16 GiB of address space, so a node can't run out of memory.

## What the job does

1. **prepare:** one node writes `events.h5` (the event table: entry number, true p_T, p∥, E_avail, q3, W, prior weight, number of the fine cell). The other finds, for each
   of the 21 other event tables, which rows of the central table it has. The columns of `own-tables.h5` belong to these tables. If one isn't a part of the central table, it stops.
2. **pack:** each node packs every second file, each in a process of its own. Every column is lossless: single precision as version 2 wrote it, compressed. The three truths are the prior weights of their tables,
   in double precision. An event that an unfolding's own table lacks gets `not a number` if it has no true q3 or W; in a run period, an event of another period gets 0; any other missing event stops the job, already in step 1.
   Beside each file it keeps one factor per unfolding and fine cell, the cross section over the sum of the stored weights.
3. **verify:** each node reads the files that the **other** node wrote and compares every column with its source, bit for bit, and calculates its factors again. So nothing is read back from the memory of the node that wrote it.
4. **factors:** one node puts the factors of all unfoldings into `factors.h5`.
5. It writes `SHA256SUMS` and takes away the write permission.

It ends with `run/DONE` or `run/STOP`; without either it was cut short. It never replaces a file and never goes on from an earlier try: if the target folder is there, it stops.
What to do with a folder that a broken job left is the director's decision. No log holds a value of the measurement.

**The h5py wheel:** no record shows h5py in version 2's Python at NERSC. So the launcher sends the wheel (4.5 MB, from the Python package index) after the script on the same connection.
It lies outside git, in `/Users/josephbailey/ibu-chi-data/wpack-sent/`, and is compared with the sha256 in `mk_launch.py` before the connection and again at NERSC. It isn't installed: each node unpacks it
into its memory and removes it. Nothing is downloaded.

## Commands

    connect_wpack.sh <its sha256> <window token> submit
    connect_wpack.sh <its sha256> <window token> fetch wpack-<UTC>

Each adds `--check-only` to stop before it connects. The login step refuses while a job named `cov2d*` or `weights_pack*` is queued or running, if a listed input is missing,
or if less than 5,370 GB or 750,120 files are free in the project space.

## Files

| file | what it is |
|---|---|
| `pack_weights.py` | the program: rows, events, pack, verify, factors |
| `list.tsv`, `central-table.txt` | written by `mk_list.py` from ens-build's lists of 26 December (sha256 `88358cf95e5d89838de0b42373fcca1d1a561896c4bc298fc1ec10a7c3f7bedf`) and 27 December 2026 (the 179; `d2459772c4b062d2de8d3ba86375972199176f05ad41004f7ba02285a74993db`), and the records on main |
| `edges.npz`, `minos-0.npy`, `minos-1.npy` | the fine grid's edges, and version 2's correction for the MINOS energy scale per p_T row; written by `mk_constants.py` from version 2's records |
| `newbins.py` | the user's program: cross section and covariance in new bins, from the packed files |
| `job.sh`, `submit.tmpl.sh`, `fetch_remote.sh` | the job, the login step, the read-only fetch |
| `submit_remote.sh`, `connect_wpack.sh` | written by `mk_launch.py`: the login step with the package's files in it, and the launcher that ran for `../inputs-copy-20261227` with the changes listed there, the wheel among them |
| `mk_constants.py` | the constants for the user's program; with ens-build's `own.json` also the factors that flux and interaction use for events without a true q3 or W |
| `made_up.py`, `test_pack.py`, `test_newbins.py`, `test_constants.py`, `test_launch.py` | tests on made-up events and files; `test_pack.py` runs again on the login node before the job is submitted |
| `faults.py` | plants one fault at a time (35 in `newbins.py`, 36 in the packing, 25 in the launch); the tests have to notice each |

**Tests:** `python3 -B test_launch.py`, `test_pack.py`, `test_newbins.py`; they need numpy and h5py. With `WP_WHEEL=<the wheel>` and Python 3.11.14 with numpy 1.26.4, `test_launch.py` uses the real wheel.

For a closed box, `python3 -B mk_launch.py --repo <clone> --made-up <folder> --out <new folder>` writes the login step, the launcher and the fetch with made-up `list.tsv`,
`central-table.txt`, `edges.npz` and `minos-*.npy` and the real paths. Commands they need: `squeue`, `sacct`, `iris`, `cfsquota`, `lfs`, `sbatch`, `scontrol`, `scancel`, `srun`, and the Python named in `job.sh`. The login step reads the wheel after the script:
`cat submit_remote.sh <the wheel> | bash -s submit`.
