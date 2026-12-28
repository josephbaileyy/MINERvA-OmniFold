# The packed per-event weights, checked as a user would use them

**PRELIMINARY. State:** written and tested on made-up data, not started. It authorizes nothing: each connection needs a plan line, the director's GO and cov2d's window.
It can only start after the job of `../weights-pack-20261228` has ended and its fetch is home.

The release will hold the weight of every event in all 2,204 unfoldings, and a program that turns them into a cross section and covariance in any bins. This job runs that program at NERSC
on the real packed files, in ten binnings for which version 2 has its own result. The files stay there; only the results come home.

| | |
|---|---|
| Read | the packed files in the project space, `/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228`, about 230 GB |
| Written | one folder `wcheck-<UTC>` on scratch, about 60 MB in about 100 files; nothing in the project space |
| Job | `weights_check`, account m5425, one CPU node, limit 1 hour: at most 1 node-hour |

## What the job does

1. `newbins.py` once, with 8 processes, on files that this node hasn't read yet. Its time and memory go into the README for users.
2. Every packed file against its sum.
3. `newbins.py` for the other nine binnings: `pt_pz`, `pt`, `pz`, `total`, `q3`, `W`, `eavail_q3`, `eavail_W`, and the sixteen cells.
4. `compare.py`, the comparison that a user runs, on all ten.
5. `ownbins.py`, a second program for the same ten, written by a test user (the lane coverage-139) who knew only the description of the files.

It ends with `run/DONE` or `run/STOP`; without either it was cut short. A difference that `compare.py` finds is named in `DONE` and doesn't stop the job, so that the results come home.
No log holds a value of the measurement.

**At home, after the fetch:** `compare_all.py` compares the two programs' results. `check_strict.py` applies the limits that were fixed before the packing (plan of 26 December 2026):

| | what | limit |
|---|---|---|
| B | the value of each statistical replica, in the sixteen cells and the 205 muon bins | 1e-10 |
| C | the central value | 1e-10 |
| D | every element of each source's covariance, over the two bins' total uncertainties | 1e-9 |
| E | each source's own uncertainty, where it is above 0.01% of the bin | 1e-4 |
| F | both totals, as D | 1e-9 |

Limit B can be applied only to the 2,000 replicas. Version 2's records keep no single values of the other 203 unfoldings; for those, D holds source by source, which is not a comparison value by value. Limit A, the packed columns against
their sources bit for bit, belongs to the packing job.

**The 100 flux weights** in `constants.json` are MINERvA's: the constraint of the flux by neutrino-electron scattering and inverse muon decay, from the file
`data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt` of its package MParamFiles. Our copy, with sha256 `e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2`, is
`docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt`.

## Commands

    connect_wcheck.sh <its sha256> <window token> submit <sha256 of the packing job's SHA256SUMS>
    connect_wcheck.sh <its sha256> <window token> fetch wcheck-<UTC>

Each adds `--check-only` to stop before it connects. The argument of `submit` comes from the packing job's fetch, so the GO names the files that are checked; the login step refuses if the folder holds others.
It also refuses while a job named `cov2d*`, `weights_pack*` or `weights_check*` is queued or running.

## Files

| file | what it is |
|---|---|
| `newbins.py`, `compare.py` | the programs for users, the same as in `../weights-user-20261227` |
| `constants.json` | what `newbins.py` needs beside the packed files; it goes into the release. `sources` says where each constant comes from |
| `name_sources.py` | gives `sources` its full paths, after comparing the sums |
| `comparison/` | version 2's own cross section, uncertainties and total covariance in the ten binnings, with and without the scaling, and the bins; it goes into the release |
| `ownbins.py`, `compare_all.py` | the test user's program, and its comparison |
| `check_strict.py` | the limits B to F, at home |
| `job.sh`, `submit.tmpl.sh`, `fetch_remote.sh` | the job, the login step, the read-only fetch |
| `submit_remote.sh`, `connect_wcheck.sh` | written by `mk_launch.py`: the login step with the package's files in it, and the launcher that ran for `../weights-pack-20261227` with the changes listed there |
| `test_launch.py`, `test_strict.py`, `faults.py` | tests on made-up data; `faults.py` plants 23 faults in the launch, one at a time, and the tests have to notice each |

**Tests:** `python3 -B test_launch.py` needs numpy and h5py. With `WC_WHEEL=<the wheel>` and Python 3.11.14 with numpy 1.26.4, it uses the real wheel.
`python3 -B test_strict.py constants.json comparison <the references>` makes results out of the references themselves: they pass, and each planted change is noticed.
