# PTMC-BINDING-2: the re-pilot (option B) at M′ (DRAFT for the director, 2026-11-29)

**Drafted by** ibu-chi, at the director's request. It takes effect when the director merges it, and each NERSC step
then needs its own GO.

**Authority.**
- Joseph chose option B ("yes lets continue with option B", directly to the director, 2026-11-29).
- The design: `../PTMC-REPILOT-DESIGN.md` (#1502, sha256 `6a6d3b94…`).
- The diagnosis: `../receipts/pilot-diag/` (#1496; line numbers corrected in #1501).
- The code: #1505, receipts in `../receipts/repilot-code/`.

## 1. What is bound

**M′ = `337f84c5f358c5795565555c85065ee5a612551d`**, the merge commit of #1505. Its `2d-unfolding/ptmc` is
byte-identical to the tested head `7661197760580e1635f352eae11c46cfa466cc0c` (the diff is 0 lines).

M's `bound/` was moved aside without content change in `dda18509df867ac1bd226bef0b8c7f57a3422d6f`, to
`2d-unfolding/ptmc/launch/bound-M-ace6e555/`. PTMC-BINDING-1 keeps binding those files at `launch/bound/` in
`a8a6dc42`.

`bash 2d-unfolding/ptmc/launch/fill_pins.sh 337f84c5…` then wrote a fresh `launch/bound/`. Its output is
`fill_pins-M2-output.txt`.

| file | sha256 | how |
|---|---|---|
| `launch/bound/ptmc_remote.sh` | `815b1034e139c7f8b40a723289533663a786819d484213241c929e27a79b318b` | the template (`91d89578…`) with only `TOOLC` (M′) and `DRIVER_SHA` filled. A diff against the template shows only those two lines |
| `launch/bound/ptmc_launch.sh` | `74e6111d5cc4a2d01ce3913aec92156d6f110298ec2390c6782a2903777901d6` | the template (`fa734a5e…`) with `ptmc_remote.sh`'s sha filled |
| `launch/bound/PINS.txt` | `a042ffbe4e2bd5278736f6629b1a805faa36b404ec1969da3a86bda12cc6c8eb` | fill_pins' listing |
| `launch/bound/PINS.json` | `bf7a95afa62f21236c62ae219e02a911425bba84ccab3469267148d85407fc68` | **carried forward byte for byte** from BINDING-1 (below) |

**`PINS.txt` against BINDING-1's.** These change: the tool commit (M → M′), `ptmc_remote.sh`, `ptmc_launch.sh`,
`pilot.sbatch` (`f3cf23cf…`), `replicas.sbatch` (`8978457a…`) and `ptmc_pilot_post.py` (`ec9d509d…`). These do not:
the deployed driver (`b5c1c9f0…`), `ptmc_stage_d4.py` (`e4ee170b…`), `make_tree.sh` (`8b531b55…`) and
`ptmc_driver.diff` (`d1f7072e…`).

**Why `PINS.json` carries forward.**
- Option B reuses `$R`'s deploy tree, which was built at M on 11-28. Its digests are in `$R/logs/deploy.sha256`, and
  `retool`'s `deploy_ok` re-checks them. Scoring therefore still uses a local tree built at M, as BINDING-1 says
  (`make_tree.sh <dir> archive <repo> /pscratch/sd/j/josephrb/ptmc-20261128/stage`).
- Its four `own` pins (`make_tree.sh`, `ptmc_lib.py`, `ptmc_run.py`, `ptmc_score.py`) equal M′'s files, recomputed by
  `git show 337f84c5:… | sha256`.
- Its `rows`, `join` and `roounfold_lib_sha256` equal the bound `ptmc_remote.sh`'s `ROWS_SHA`, `JOIN_SHA` and
  `LIB_SHA`, and its tree driver equals `DRIVER_SHA`.

**Bound by this binding as well:**
- The attempt-1 pin `ATTEMPT1_JOB=62150363` in the bound `ptmc_remote.sh`. `test_launch.py`'s `Attempt1Pin` checks it
  against `../receipts/pilot-diag/sacct-20261129T1343Z.txt`: FAILED, 1:0.
- **The prior-charge rule.**
  - `post-pilot` and `replicas` take attempt 1's charge from a fresh `sacct -X` of `logs/pilot-attempt1.jobid`
    (`ElapsedRaw × NNodes`, exactly one `ptmc_pilot` row on 2 nodes, else STOP). They pass it as `--prior-node-s`.
  - `ptmc_pilot_post.py` counts it in the projection (≤ 11.5 node-h), the cap left, L and the reservation.
  - `post` charges three allocations.
  - Attempt 1 is expected at 4 s × 2 nodes = 8 node-s.
- **The approved design amendments** (`../receipts/repilot-code/README.md`):
  - the login-node activation check runs before the claim in pilot, post-pilot, replicas and post;
  - its details (subshell, nounset assertion, `sleep 1 || stop`, the `find -newer` guard);
  - no duplicate rename checks (NIT 3 waived).

## 2. How each step runs

**Where it runs from.** A clean checkout, **detached at this binding's merge commit**. That commit carries M′'s
`2d-unfolding/ptmc` and the new `launch/bound/`. For every step:
- the directory must be new and empty, under `~/ptmc-sessions/`;
- the node is `login12`, or another login node the director names;
- the output is not piped.

**Each step on its own GO, on the next cert,** in this order. Before each GO, all of the following:
- **(a)** a separate, unpiped cert check: `TZ=UTC ssh-keygen -L` to a file, its status checked alone, and at least
  20 min left. No session opens after expiry minus 20 min.
- **(b)** cov2d's fresh condition-(b) ack, under its guard in force (rev 2 or later). Its end time goes to cov2d after
  the session.
- **(c)** the director's GO, naming the step.

| # | step | command | expected | node-h |
|---|---|---|---|---|
| 1 | `retool` (login) | `bash 2d-unfolding/ptmc/launch/bound/ptmc_launch.sh retool ~/ptmc-sessions/g-retool login12` | `archived attempt 1 (job 62150363)`, the tool at M′, the deploy tree and the stage re-verified, the activation check `rc=0`, `retool done` | 0 |
| 2 | `pilot` (login, then the batch job) | `… ptmc_launch.sh pilot ~/ptmc-sessions/h-pilot login12` | the activation check `rc=0`; `pilot job <N>` on `-N 2 -t 60` | about 0.4 (at most 2 reserved) |
| 3 | `post-pilot` (login), once the pilot is terminal (sacct, as on 11-29) | `… ptmc_launch.sh post-pilot ~/ptmc-sessions/i-post-pilot login12` | `--prior-node-s 8`; the decision (the C-SUPPORT table, t_R, o, projection, L) and PROCEED or STOP | 0 |

**What `retool` does on NERSC** (`ptmc_remote.sh` mode `retool`).
- **Before its claim, it only reads:** `$R`'s state, `sacct -X` of job 62150363, `squeue` and the fence.
- **After `claims/retool`, it writes in `$R`:**
  - `logs/retool/`;
  - the two renames `logs/pilot.jobid` → `logs/pilot-attempt1.jobid` and `claims/pilot` → `claims/pilot-attempt1`;
  - a `git fetch` and checkout of M′ in `$R/tool`, from GitHub.
- It touches no input under CFS or r3, and stages no second copy of the protected CV.
- **On any STOP after the claim,** the claim holds and nothing is retried. The step records show how far it got, and
  the case goes to the director.

**After step 3.**
- `replicas`, then `post` and `fetch`, run as BINDING-1 binds them, with the bytes bound here. Each needs its own GO,
  cov2d's ack and a cert check.
- A STOP at any step goes to the director, and nothing is rerun.
- Per PTMC-DECLARATION §7, no job is submitted whose node count times time limit exceeds the cap left (12.5 node-h,
  pilot and retries included).

## 3. What is unchanged

These stay as PTMC-BINDING-1 and the declaration bind them:
- the statistic, the units, the seeds, the controls and the readings;
- `$R` = `/pscratch/sd/j/josephrb/ptmc-20261128`, with its deploy tree and its stage, the latter pinned by
  `stage_ok`;
- the replica layout;
- the time-limit rule;
- the budget: the projection is about 10.2 node-h plus attempt 1's 0.002, against the 11.5 STOP and the 12.5 cap.
