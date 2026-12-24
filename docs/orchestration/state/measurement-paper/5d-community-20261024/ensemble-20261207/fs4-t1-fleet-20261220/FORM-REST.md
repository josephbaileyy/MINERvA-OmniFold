# fs4 T1: the rest of the chain (T1-EXIT-1224)

Job 63796800 (run_1) failed on 2026-12-24: ROOT crashed in an exit routine after a row was done. prep and run_0 are complete and
stay. Four steps run the rest. Each has its own signed line, a cov2d fence CLEAR and a window token, and is one connect with
`--check-only` first. **No step is ever retried: after a failure of any kind the next try needs a new line.**

| # | step | mode and arguments | token family | families= |
|---|---|---|---|---|
| 1 | a new deploy | `deploy <M>` | `ACK-COV2D-FS4T1DEPLOY-…` | `-` |
| 2 | run_1 set aside | `aside <M>` | `ACK-COV2D-FS4T1ASIDE-…` | `-` |
| 3 | the four jobs | `submit-rest <M>` | `ACK-COV2D-FS4T1SUBMITREST-…` | `fs4t1_run_1,fs4t1_run_2,fs4t1_run_3,fs4t1_readout_main` |
| 4 | the results | `fetch rest <four ids> <since>` | `ACK-COV2D-FS4T1FETCHREST-…` | `-` |

Command: `bash connect_fs4_t1.sh <launcher sha256> <token> <mode and arguments>`. The launcher's sha256 and M come from commands, as in
`GO-FORM.md`; its section "Before every step" holds here too.

**Last starts, counted back from the end of the key:** steps 1 to 3 need 45 minutes, step 4 needs 35. The jobs themselves run
without the key.

**What each step changes at NERSC**

1. **The deploy** writes a new folder, `/pscratch/sd/j/josephrb/fs4-t1-20261224-deploy`: at most 3,750 files and 1.5 GiB. The two older
   deploys and the root aren't touched. A new one is needed because each job checks that its deploy is at M and unchanged.
2. **Setting run_1 aside changes files, submits nothing and deletes nothing.**
   - It first compares each product of run_1 with the sha256 in its sidecar. The result, one line for each of the 50 rows, is in
     the receipt before anything moves. A product that differs doesn't stop the move, because none of run_1's products is used.
   - Then it renames `log-run-1` and those products and sidecars into the new folder
     `/pscratch/sd/j/josephrb/fs4-t1-20261222-aside-run1`, with a list of them.
   - It refuses, and moves nothing, unless run_1 is the failed job 63796800, no T1 job is queued, prep and run_0 are done, no
     later job has started, and the new folder isn't there yet.
   - At the end it checks that every other file under the root, prep's and run_0's included, is as before: the same file, size
     and time.
   - It is no job and uses no node-hours. It makes at most 9 new entries: 2 files and 7 folders.
   - If it stops half-way, `LIST.tsv` in the new folder names every file, there is no second try, and it goes to the director.
3. **The four jobs:** run_1 and run_2 (10 nodes, 0:45), run_3 (8 nodes, 0:45), the readout (1 node, 0:30). Each waits until the one
   before has ended well. Account m3246_g, GPU. The step refuses if a product or log of run_1 to run_3 is still in the root.
   New files: within the 12,000 and 3 GiB already reserved for the rerun.
4. **The fetch** reads only. The output is committed before anyone reads it; cov2d's CLEAN comes first.

**The limit on files and space** is the one in `GO-FORM.md`: 9,200,000 files and 18.4 TiB, with 30,000 files kept spare. The director set
it for the steps of that form, so these four need the director's word for it. Steps 1 and 3 check it; steps 2 and 4 don't.

**Node-hours:** at most 21.5 (7.5 + 7.5 + 6.0 + 0.5). 11.79 of the ceiling of 40 are used, so 28.21 are left. `step_left` in
`t1-go.txt` stays 34.3694: it's the same for every job under this root, and each job takes off what the ones before it used,
the failed one included.

**If a row fails again,** the job stops as before, and so do the ones after it. The new exit code only leaves out what happens after a
row's own end. A stopped chain goes back to the director.

**If the submit names missing at-risk files,** nothing was submitted. The put-back in `GO-FORM.md` (step 6) then needs its own line.

Approved by the director under Joseph's blanket approval, once signed.
