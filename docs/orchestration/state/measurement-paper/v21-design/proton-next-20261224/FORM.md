# Form: the small proton run

Two steps in one form, both signed at the same moment. Each has its own GO name and its own line from the director, needs cov2d's fence CLEAR
and a window token, and is one connection, with `--check-only` first. **No step is retried:** after a failure of any kind the next try needs a new line.

| # | step | GO name | command after `bash connect_pnext.sh <launcher sha256> <token>` | token family | families= |
|---|---|---|---|---|---|
| 1 | submit | `GO-PNEXT-SUBMIT-0102` | `submit` | `ACK-COV2D-PNEXTSUBMIT-…` | `pnext` |
| 2 | fetch | `GO-PNEXT-FETCH-0102` | `fetch pnext-<UTC>` | `ACK-COV2D-PNEXTFETCH-…` | `-` |

- **The fetch may run once the job has ended, however it ended.** So a failed job's logs come home without a new signature.
- **The fetch's folder comes from the submit's record,** the line `SUBMITTED job=<number> PW=<folder>`, and nowhere else. Record: branch
  `lane/proton-run-receipts-20270102`, file `receipts/submit-<UTC>/s.out.txt` in this folder. It is committed unread and pushed, and read after cov2d's CLEAN. cov2d's
  fence takes the commit and accepts only that folder.
- **Both lines end on 5 January 2027, 18:00Z.** A step that hasn't run by then needs a new line.

**The fence** is cov2d's, built on the scripts of this folder and approved by the director separately. Its sum isn't written here or in the lines:
each line asks for "fence CLEAR at the merge commit". If `connect_pnext.sh`, `submit_remote.sh`, `fetch_remote.sh` or `INPUTS-PNEXT.sha256` changes, it is rebuilt.

**Before each step:** `hub/NERSC-STOP` is absent; the launch clone is clean at the signed commit; the launcher's sha256 comes from a
command, not from this page; `python3 -B mk_pnext.py --check` says OK three times. The launcher itself needs 35 minutes left on the key.

**1. The submit** changes this at NERSC:
- one new folder `/pscratch/sd/j/josephrb/pnext-<UTC>` with 14 files, about 0.2 MB;
- one job `pnext`: account m3246_g, one GPU node for its CPUs, debug queue, 30 minutes, no requeue. **At most 0.5 node-hours, 0.2 to 0.4 expected.**

It refuses if a `pnext` job is queued, a cov2d job has not ended, the input is missing, or less than 5 GiB is free. If the job
doesn't show the right account, queue, node and time, it is cancelled at once.

**The job** writes only in its own folder: two text files, the logs, and `events.npz` with a row per event (below 1 GB), which stays on scratch. It reads and changes nothing else:
- the file of the selected events, `nd-unfolding/g2_fullevent/merged/runEventLoopOmniFold_G2_FPS_MEFHC.root`. The job checks its sha256 (9a16331f…), as the second run did;
- playlist 1B's AnaTuples, from the second run's two lists.

| the job ends with | meaning |
|---|---|
| 0 | both programs are done. The log doesn't name a result |
| 2 | stopped before the reading: a changed file or one of the two environments |
| 3 | the fits are done, but the data part of the reading stopped |
| 4 | the reading stopped; no fit |
| 5 | the fits stopped, a control failed, or the time ran short |
| 9 | a sent file changed during the job |

**2. The fetch** only reads: Slurm's record, the logs, the two text files, checksums and sizes. The file with a row per event never comes home.

**The fetch's output** is committed unread and pushed under a title that says only what ran. After cov2d's CLEAN, tier3-design reads it by the bound rule and
gives the answer. After a failed control the text file holds no result, only the reason.

**Nothing is deleted** in either step. The run doesn't start the next step of the proton program (G1).
