# Form: the comparison with and without W

Two steps. Each needs the director's signed line with its own GO name, cov2d's fence CLEAR and a window token, and is one connection, with
`--check-only` first. **No step is retried:** after a failure of any kind the next try needs a new line.

| # | step | command after `bash connect_wstudy.sh <launcher sha256> <token>` | token family | families= |
|---|---|---|---|---|
| 1 | submit | `submit` | `ACK-COV2D-WSTUDYSUBMIT-…` | `wstudy` |
| 2 | fetch | `fetch wstudy-<UTC>` (the folder name from step 1's output) | `ACK-COV2D-WSTUDYFETCH-…` | `-` |

**Before each step:** `hub/NERSC-STOP` is absent; the launch clone is clean at the signed commit; the launcher's sha256 comes from a
command, not from this page; `python3 -B mk_wstudy.py --check` says OK four times. The launcher itself needs 35 minutes left on the key.

**1. The submit** changes this at NERSC:
- one new folder `/pscratch/sd/j/josephrb/wstudy-<UTC>` with 27 files, about 0.4 MB;
- one job `wstudy`: account m3246_g, one GPU node for its CPUs, regular queue, 2:00:00, no requeue. **At most 2.0 node-hours, about 1.3 expected.**

It refuses if a `wstudy` job is queued, a cov2d job has not ended, one of the 7 inputs is missing, or less than 5 GiB is free. If the job
doesn't show the right account, queue, nodes and time, it is cancelled at once.

**The job** runs 4 rows × 32 threads, 56 GiB each. It writes only in its own folder: about 150 more files, under 50 MB. It reads these seven files and changes none:
- `ensemble-stage-20261208/inputs/`: `of_inputs_5d.npz`, `bkg_dump.npz` (the copies fs4 T1 reads);
- `pv-ladder-20261024/`: the ratios `tune_v1`, `genie_mec`, `nuwro` and `gibuu`, and the product `L-5D-PV_e_tune_v1.npz`.

| the job ends with | meaning |
|---|---|
| 0 | all 33 products and the report are there. The log doesn't name the verdict |
| 2 | stopped before any row: a changed file, a missing link, the environment or the preflight |
| 3 | one of the first four rows failed; no other row started |
| 4 | a later row failed, or the time ran short; no analysis |
| 5 | the first four rows show that the rest doesn't fit into two hours; about 0.2 node-hours used |
| 6 | the analysis gave no report |
| 9 | a carried file changed during the job |

**2. The fetch** only reads: Slurm's record, the logs, each row's exit code, time and memory, the checksums, and `report.json`. The output
is committed before anyone reads it; cov2d's CLEAN comes first. **The products stay on scratch**, because they hold unfolded data cross sections and
this repository is public. Their sha256 come home.

**Nothing is deleted** in either step.

**A row that ran out of time or memory** is a missing resource, not a result about the comparison. The report counts only if all 33 rows are there.
