# Form: the comparison with and without W

Two steps in one form, both signed at the same moment. Each has its own GO name and its own line from the director, needs cov2d's fence CLEAR
and a window token, and is one connection, with `--check-only` first. **No step is retried:** after a failure of any kind the next try needs a new line.

| # | step | GO name | command after `bash connect_wstudy.sh <launcher sha256> <token>` | token family | families= |
|---|---|---|---|---|---|
| 1 | submit | `GO-WSTUDY-SUBMIT-1227` | `submit` | `ACK-COV2D-WSTUDYSUBMIT-…` | `wstudy` |
| 2 | fetch | `GO-WSTUDY-FETCH-1227` | `fetch wstudy-<UTC>` | `ACK-COV2D-WSTUDYFETCH-…` | `-` |

- **The fetch may run once the job has ended, however it ended.** So a failed job's logs come home without a new signature.
- **The fetch's folder comes from the submit's record,** the line `SUBMITTED job=<number> PW=<folder>`, and nowhere else. Record: branch
  `lane/w-study-receipts-20261227`, file `receipts/submit-<UTC>/s.out.txt` in this folder. It is committed unread and pushed, and read after cov2d's CLEAN. cov2d's
  fence takes the commit and accepts only that folder.
- **Both lines end on 31 December 2026, 18:00Z.** A step that hasn't run by then needs a new line.

**The fence** is cov2d's, built on the scripts of this folder and approved by the director separately. Its sum isn't written here or in the lines:
each line asks for "fence CLEAR at the merge commit". If `connect_wstudy.sh`, `submit_remote.sh`, `fetch_remote.sh` or `INPUTS-WSTUDY.sha256` changes, it is rebuilt.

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

**Are they still there?** The first two were checked by T1's submit on 24 December 2026. The other five are from October; the model-spread run of
19 December used them with the checksums pinned here (`ensemble-20261207/model-spread-b-20261211/receipts/fetch-20261219T233328Z/s.out`).
cov2d's read-only size step, planned for 27 December, looks at these five again. If one is missing, the submit stops before any job.

| the job ends with | meaning |
|---|---|
| 0 | all 33 products and the report are there. The log doesn't name the verdict |
| 2 | stopped before any row: a changed file, a missing link, the environment or the preflight |
| 3 | one of the first four rows failed; no other row started |
| 4 | a later row failed, or the time ran short; no analysis |
| 5 | the first four rows show that the rest doesn't fit into two hours; about 0.2 node-hours used |
| 6 | the analysis gave no report |
| 9 | a carried file changed during the job |

**2. The fetch** only reads: Slurm's record, the logs, each row's exit code, time and memory, the checksums, and `report.json` if there is one.
After a job that didn't finish it ends with code 3, because files are missing. That is no failed connection: what there is came home.
**The products stay on scratch**, because they hold unfolded data cross sections and this repository is public. Their sha256 come home.

**The fetch's output holds the verdict** (the director, 24 December 2026):
1. It is committed locally, unread and **not pushed**, under a title that says only what ran.
2. cov2d checks it on this machine and says CLEAN without naming the verdict or a number.
3. The director reads `report.json` first and decides whether it is pushed. Until then nobody else reads it, the author included.
4. COVFIX and `tune-generator` must not see it, before or after.

**Nothing is deleted** in either step.

**A row that ran out of time or memory** is a missing resource, not a result about the comparison. The report counts only if all 33 rows are there.
