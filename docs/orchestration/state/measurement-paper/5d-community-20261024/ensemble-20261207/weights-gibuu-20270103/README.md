# GiBUU's column of the packed per-event weights, made again

**PRELIMINARY. State:** written and tested on made-up data, not started. It authorizes nothing: each connection needs a plan line, the director's GO and cov2d's window. It publishes and uploads nothing.

Our uncertainty has a term for the starting shape of the simulation. One of its unfoldings started from a GiBUU prediction that left out the events with a negative weight (`KNOWN_ISSUES.md`, 178).
ens-build's job `../unfold2d-20261226/gibuu` ran it again with the corrected prediction and kept every event's weight. This job puts these weights into the packed files for the release:

| file | what changes |
|---|---|
| `starting-shapes.h5` | the column `gibuu`; the other three stay |
| `factors.h5` | the factors of `gibuu`; those of the other 2,203 unfoldings stay |

| | |
|---|---|
| Read | the packed files of `../weights-pack-20261228` (122 files, 204 GB); the weights and results of the four starting shapes, and the repeated old run: 7 files |
| Written | ONE new folder, `/global/cfs/cdirs/m3246/josephrb/unbinned-weights-gibuu-20270103`: 5 files, about 0.6 GB. The packing job's folder is only read |
| On scratch | one folder `wgibuu-<UTC>`, about 0.6 GB in under 300 files and links |
| Job | `weights_gibuu`, account m5425, one CPU node, limit 4 hours: at most 4 node-hours. The check alone took 3,445 s in December |

## What the job does

1. **Control.** The same job of ens-build repeated the old unfolding. Its weights have to equal the packed column `gibuu` in all 32,849,103 events, bit for bit. If not, nothing is made.
2. **Counts** for the users' README: negative weights, fine cells with a negative sum, and weights that aren't finite. `pack_weights.py` stops at a negative weight in this column, as in December.
3. **The two files,** by `pack_weights.py` of the packing, unchanged, with its list and one new row (`row.tsv`). They are made in the run folder, read back against their sources, and compared with the old ones: only `gibuu` may differ. `factors.h5` is also compared with its 47 parts.
4. **Into the project space:** a new folder, which mustn't exist before. The files are read there again and compared with their sums.
5. **December's check again,** on the package as a user will have it, with the two new files among the old ones: `newbins.py` and the test user's `ownbins.py` in ten binnings, and last every old packed file against its sum.
   `compare.py` isn't run: it would compare with the old covariance. The comparison with the new one, with December's limits, happens at home.

It ends with `run/DONE` or `run/STOP`; without either it was cut short. If it stops after step 4, the new folder stays, and a second job would refuse it: what happens then is the director's decision.
The logs hold names, counts, sums, sizes and times, no value of the measurement. The fetch sends the 20 results as one tar, and the sums and sizes of the new files in the log. The new files stay at NERSC; the upload reads them there.

## Commands

    connect_wgibuu.sh <its sha256> <window token> submit <sha256 of the packing job's SHA256SUMS>
    connect_wgibuu.sh <its sha256> <window token> fetch wgibuu-<UTC>

Each adds `--check-only` to stop before it connects. The login step refuses while a job named `cov2d*`, `weights_pack*`, `weights_check*` or `weights_gibuu*` is queued or running, if an input is missing, if the new folder exists,
or if the project space has less than 5,121 GB or 750,010 files free. The fetch's exit code 5 means: the results came home, but the old files' checksums are open, so they haven't passed.

## Files

| file | what it is |
|---|---|
| `gibuu_column.py` | the list with its new row, the control, the counts, and the comparison of new and old |
| `row.tsv`, `repeat.txt` | the corrected run's row, and the repeated run: paths and sums from ens-build's job 64343045 |
| `job.sh`, `submit.tmpl.sh`, `fetch_remote.sh` | the job, the login step, the read-only fetch; from `../weights-check-20261228` |
| `submit_remote.sh`, `connect_wgibuu.sh` | written by `mk_launch.py`. It takes the packing's and the check's programs from their own folders, held to their sums |
| `test_launch.py`, `faults.py` | tests on made-up data; `faults.py` plants 41 faults, one at a time, and the tests notice each |

**Tests:** `python3 -B test_launch.py` needs numpy and h5py; `WG_WHEEL=<the wheel>` with Python 3.11.14 and numpy 1.26.4 uses the real wheel.
For a closed box: `/pscratch`, `/global/cfs` and `/dev/shm` are made up by the tests themselves; they use `squeue`, `sacct`, `iris`, `cfsquota`, `lfs`, `sbatch`, `scontrol` and `scancel` as stand-ins.
