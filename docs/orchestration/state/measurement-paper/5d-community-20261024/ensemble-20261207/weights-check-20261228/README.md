# The packed per-event weights, checked as a user would use them

**PRELIMINARY. State:** done on 28 December 2026, job 64086672. **The result is in `RESULT-20261228.md`:** the release condition is met with a documented deviation; two strict limits are not met in the 205 muon bins.
This is the second version; the first try, job 64077201, was cut off at its limit of one hour, and no result came home. The package authorizes nothing: each connection needs a plan line, the director's GO and cov2d's window.
The packing it needs is done: job 64069911 of `../weights-pack-20261228`, fetched on 28 December 2026. The sha256 of its SHA256SUMS, the argument of `submit`, is
`6177ef1cad8a834f4bf86bb5fd971b7a246f60993f6316679e07ba22dd4de546`.

The release will hold the weight of every event in all 2,204 unfoldings, and a program that turns them into a cross section and covariance in bins of the user's choice.
How a user calls it and reads its results is in the README of the release, not here. This job runs that program at NERSC
on the real packed files, in ten binnings for which version 2 has its own result. The files stay there; only the results come home.

| | |
|---|---|
| Read | the packed files in the project space, `/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228`, 122 files, 204 GB |
| Written | one folder `wcheck-<UTC>` on scratch, about 60 MB in about 100 files; nothing in the project space |
| Job | `weights_check`, account m5425, one CPU node, limit 4 hours: at most 4 node-hours |

## What the job does

1. `newbins.py`, with 47 processes, for ten binnings: `eavail`, `pt_pz`, `pt`, `pz`, `total`, `q3`, `W`, `eavail_q3`, `eavail_W`, and the sixteen cells.
2. `compare.py`, the comparison that a user runs, on all ten.
3. `ownbins.py`, a second program for the same ten, written by a test user (the lane coverage-139) who knew only the description of the files.
4. `check_factors.py`: `factors.h5` against the packing job's parts of it, bit for bit, for each of the 2,204 unfoldings. The reason is below. A difference stops the job. After this step the job writes `run/RESULTS`.
5. `check_sums.py`: every packed file against its sum. A file that isn't read after 3,000 s is named, and the others go on. The job then ends with STOP.

It ends with `run/DONE` or `run/STOP`; without either it was cut short. `DONE` needs all five steps. If only step 5 is missing or failed, the fetch still sends the results, with the line `CHECKSUMS OPEN` and exit code 5:
they haven't passed until every file is at its sum. A difference that `compare.py` finds is named in `DONE` and doesn't stop the job, so that the results come home.
No log holds a value of the measurement.

**What the first try showed.** `newbins.py` with 8 processes, on files that the node hadn't read before, took 370 s for `eavail` and at most 9,402 MiB of memory for all processes together: the numbers for the README for users.
It read the 200.6 GB of weights in that time, about 540 MB/s. After it, 24 `sha256sum` at once hadn't finished the 204 GB in 3,228 s, less than 63 MB/s together. `sha256sum` reads 32 KiB at a time, and a compute node reads the project space through
a forwarding layer. An earlier `sha256sum` on a compute node got 6 to 12 MB/s from there (`RE2-J0-REPORT.md`, D1). So the small reads are the likely cause. It isn't proven: that log named no file, and one hanging file would have looked the same.
`check_sums.py` therefore reads 4 MiB at a time, names every file when it ends, and stands last.

**At home, after the fetch:** `compare_all.py` compares the two programs' results. `check_strict.py` applies the limits that were fixed before the packing (plan of 26 December 2026). It accepts only this folder's `constants.json` and `comparison/`, and the accepted covariance's references, each by its sum:

| | what | limit |
|---|---|---|
| B | the value of each statistical replica, in the sixteen cells and the 205 muon bins | 1e-10 |
| C | the central value | 1e-10 |
| D | the covariance of each source, over the two bins' total uncertainties; how much of it, see below | 1e-9 |
| E | each source's own uncertainty, where it is above 0.01% of the bin | 1e-4 |
| F | both totals, as D | 1e-9 |

Limit B can be applied only to the 2,000 replicas. Version 2's records keep no single values of the other 203 unfoldings; for those, D holds source by source, which is not a comparison value by value. Limit A, the packed columns against
their sources bit for bit, belongs to the packing job.

**What D covers.** Version 2 kept full matrices only in part, so D compares:
- in the sixteen cells: every element of every source, and of each variation in flux, interaction, detector, shifted kinematics and response;
- in `pt_pz`, `pt`, `pz` and `total`: every element of each variation in flux and interaction; in `pt_pz` also of the statistics;
- in all ten binnings: each source's variance in each bin. The correlations between bins are checked there only in the sum, by F.

**The factors.** An unfolding's factor in a fine cell turns the sum of its weights there into its cross section. The packing job calculated the factors, left them in `factor-parts/`, calculated them a
second time from the source, and compared the two bit for bit. It wrote `factors.h5` from the parts afterwards, and didn't read it back. The results alone wouldn't show every error there: 34 of the 100 flux variations each carry
less than 1/10,000 of the flux weights. So step 4 compares every unfolding's row.

**What the ten results can't show.** They are results in ten binnings. Two errors would pass: one that moves weight between events of the same fine cell and bin, and one in the values of a variation that leaves its covariance as it is.
Against the first stands the packing job's comparison of every column with its source, bit for bit. Against the second stands `compare_all.py`: it compares every unfolding's value in every bin with the second program's, and also the labels,
the edges and the shares. Both programs read the same packed files, so an error in those files is for the packing job's comparison to find, and for step 4. `compare.py` is looser: it is the quick check for users.

**The 100 flux weights** in `constants.json` are MINERvA's: the first 100 of the 1,000 entries of
`data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt` in its public parameter archive MParamFiles, the table that its library MAT loads for the medium-energy flux. Our copy, with sha256 `e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2`, is
`docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt`.

## Commands

    connect_wcheck.sh <its sha256> <window token> submit <sha256 of the packing job's SHA256SUMS>
    connect_wcheck.sh <its sha256> <window token> fetch wcheck-<UTC>

Each adds `--check-only` to stop before it connects. The argument of `submit` comes from the packing job's fetch, so the GO names the files that are checked; the login step refuses if the folder holds others.
It also refuses while a job named `cov2d*`, `weights_pack*` or `weights_check*` is queued or running, and if scratch holds the folder of an earlier try, except the first one's, `wcheck-20261228T151956Z`. That one stays untouched.

## Files

| file | what it is |
|---|---|
| `newbins.py`, `compare.py` | the programs for users, the same as in `../weights-user-20261227` |
| `constants.json` | what `newbins.py` needs beside the packed files; it goes into the release. `sources` says where each constant comes from |
| `name_sources.py` | gives `sources` its full paths, after comparing the sums |
| `comparison/` | version 2's own cross section, uncertainties and total covariance in the ten binnings, with and without the scaling, and the bins; it goes into the release |
| `check_factors.py`, `check_sums.py` | steps 4 and 5 |
| `ownbins.py`, `compare_all.py` | the test user's program, and its comparison |
| `check_strict.py` | the limits B to F, at home |
| `job.sh`, `submit.tmpl.sh`, `fetch_remote.sh` | the job, the login step, the read-only fetch |
| `submit_remote.sh`, `connect_wcheck.sh` | written by `mk_launch.py`: the login step with the package's files in it, and the launcher that ran for `../weights-pack-20261227` with the changes listed there |
| `test_launch.py`, `test_strict.py`, `faults.py` | tests on made-up data; `faults.py` plants 54 faults in the launch, one at a time, and the tests have to notice each |

**Tests:** `python3 -B test_launch.py` needs numpy and h5py. With `WC_WHEEL=<the wheel>` and Python 3.11.14 with numpy 1.26.4, it uses the real wheel.
`python3 -B test_strict.py` makes references with invented numbers, and results out of them: they pass, and each planted change is noticed. With `STRICT_REFS=<the references>` it does the same with the accepted
covariance's own references and `comparison/`; that run is by hand, because they lie elsewhere.
