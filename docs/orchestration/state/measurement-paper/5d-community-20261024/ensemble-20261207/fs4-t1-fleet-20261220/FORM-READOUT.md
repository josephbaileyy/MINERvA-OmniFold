# fs4 T1: the second readout (T1-READOUT-1227)

All rows of T1 are computed. The readout (job 63818826) stopped on 2026-12-24 before it computed anything: its list check refused the
20 fallback rows. #2926 repairs the check. Four steps finish T1. Each has its own signed line, a cov2d fence CLEAR and a window
token, and is one connect with `--check-only` first. **No step is ever retried: after a failure of any kind the next try needs a new line.**

| # | step | mode and arguments | token family | families= | needs | last start before the key's end |
|---|---|---|---|---|---|---|
| 1 | a new deploy | `deploy <M>` | `ACK-COV2D-FS4T1DEPLOY-…` | `-` | the pull request with this form is on main | 45 min |
| 2 | the failed readout's folders set aside | `aside-readout <M>` | `ACK-COV2D-FS4T1ASIDEREAD-…` | `-` | step 1 | 45 min |
| 3 | the check, then the job | `submit-readout <M>` | `ACK-COV2D-FS4T1SUBMITREAD-…` | `fs4t1_readout_main` | step 2 | 45 min |
| 4 | the results | `fetch readout <the new job's id> <since>` | `ACK-COV2D-FS4T1FETCHREAD-…` | `-` | the job has ended | 35 min |

**Day:** 27 December 2026, after version 2's second copy and the small upload (plan lines 44 and 46). Spare day: 28 December. The lines
end on 28 December 2026 at 23:59Z.

Command: `bash connect_fs4_t1.sh <launcher sha256> <token> <mode and arguments>`. The launcher's sha256 and M come from commands, as in
`GO-FORM.md`; its section "Before every step" holds here too. `<since>` and the job's id come from step 3's receipt (`utc.txt`, and the
`SUBMITTED JobId=` line).

**26 December:** step 1 is done (`receipts/deploy-20261226T013414Z`) and isn't repeated. Step 2 stopped at its own check and moved nothing
(`receipts/aside-readout-20261226T013827Z`): the check didn't know the empty folder `tasks`, which the job script makes in every log folder.
Steps 2, 3 and 4 go on with the repaired check, each with a new signed line; the days in those lines count.

**What each step does at NERSC**

1. **The deploy** writes a new folder, `/pscratch/sd/j/josephrb/fs4-t1-20261227-deploy`: at most 3,750 files and 1.5 GiB. The older deploys
   and the root aren't touched. The job checks that its deploy is at M and unchanged, so the repaired program needs a new one.
2. **Setting aside renames two folders. It submits nothing and deletes nothing.**
   - `log-readout-main` and `read` move from the root into the new folder `/pscratch/sd/j/josephrb/fs4-t1-20261222-aside-readout1`.
     The job and its programs refuse to run while the old ones are there.
   - It moves nothing unless job 63818826 has failed, no T1 job is queued, prep and run_0 to run_3 are done, the new folder isn't there,
     and the two folders are ours and hold exactly what the failed readout left: five files and the empty folder `tasks`. So a folder with a
     report is never moved. If they hold anything else, the step prints the names, moves nothing and stops.
   - If only one of the two renames succeeds, it says which and stops. It then can't be started again, and goes to the director.
   - Two new entries: the folder and its `DONE`.
3. **The check, then the job.**
   - First the usual checks: the deploy, the queue, prep and run_0 to run_3 done, step 2 done, exactly the seven known jobs in the
     ledger, T0's two files, the 121 at-risk files (100 sigma, 21 stability) at their sha256, the limit on files and space, no T1 job
     queued.
   - **Then the two comparisons, on the login node** (`nd-unfolding/fs4t1_tie_check.py`). The readout accepts two of its results only if
     they equal earlier ones in every bit: sigma from the 100 replicas (else G4(b) is INVALID), and RMS and MAX of T0's 18 closures
     (else it stops). The check repeats both with the readout's own functions and **one thread**. It reads the 100 sigma files,
     T0's 18 closure products and T0's two files in `read/`, without changing an access time, and nothing of T1. It ends itself after 10
     minutes. It prints `equal` or `not equal`, and for `not equal` how many values differ and the largest relative difference, never
     a value.
   - **Unless both are equal, nothing is submitted.** The director, tier3-design and fs4-readout then decide what "equal" may mean, before
     anyone sees a grade.
   - Then one job, `fs4t1_readout_main`: 1 GPU node in debug, 0:30, account m3246_g, waiting for no other job, **with one thread**. The
     submit command sets that; the job script is unchanged. Any readout this package submits now gets one thread.
   - Room reserved: 0.1 GiB and 100 files. Expected: under 10 MB and about 12 files.
4. **The fetch** reads only: the new job's log folder, `read/`, the ledger and the new job's own console. It takes the job by its number,
   and refuses if the ledger holds another readout than this one and 63818826. The output is committed locally, not pushed, before anyone
   reads it; cov2d's CLEAN comes first. Then only the director's order of reading holds: first whether the result is valid, then the grades.

**Time and node-hours.** With one thread, the job's three commands take 2 seconds for the main set in the end-to-end test here, on
made-up products of the real size, all of them read from a local disk. The failed job took 43 seconds at NERSC, with every check of the
script and the list step over all real products. So the job should take a few minutes at most. Slurm ends it after 30 minutes on one
node, so it can't use more than **0.5 node-hours**. T1 has used 14.69 so far without the pilots; `step_left` in `t1-go.txt` stays
34.3694, as it is the same for every job under this root.

**The code in the products is the code of this deploy.** The readout compares four digests in every product (`fb_pilot_probe.py`,
`fb_pilot_edges.py`, `fb_pilot_gates.py`, `fb_pilot_s.py`) with its own deploy's files. A test holds them equal at the two deploys that computed
the rows (391e1176, 94ef0dae) and at M.

**The limit on files and space** is the one in `GO-FORM.md`: 9,200,000 files and 18.4 TiB, with 30,000 files kept spare. Steps 1 and 3 check it.

**Not tested here:** the two comparisons on the real files. That is what step 3 finds out before it submits.

Approved by the director under Joseph's blanket approval, once signed.
