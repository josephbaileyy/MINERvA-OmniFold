# fs4 T1 cells: the gated fleet driver (fs4-readout lane)

This package launches the fs4 T1 chain from the omni-fleet host (DIR-RULING-T1-FLEET-PKG-1220). It is derived from
`../fs4-t0-fleet-20261214` (its gates, pins, quota gate, readback and fetch pass check are kept) and carries the chain
of `../fix-study-20261209/step4/t1-code/README.md` ("The sbatch lines the chain plan must carry"). Every digest in the
scripts is computed by `make_t1_fleet.py`. Re-measure digests from the files; do not copy them from here.

**Now: the second readout (T1-READOUT-1227).** All rows are computed. The first readout (job 63818826) stopped at its list check, which #2926
repairs. `FORM-READOUT.md` has the four steps: a new deploy, `aside-readout`, `submit-readout` and `fetch readout`. The readout now runs with one
thread, and `nd-unfolding/fs4t1_tie_check.py` repeats its two exact comparisons on the login node first.

**Before it: the rest of the chain (T1-EXIT-1224, 2026-12-24).** The rerun's prep and run_0 finished. run_1 (job 63796800) failed because
ROOT crashed in an exit routine of one row that was already done (KNOWN_ISSUES 176). Three things follow, each with its own signed
line; `FORM-REST.md` has them in order:

- Every row now runs through `nd-unfolding/fs4_row_exit.py`, so a new deploy. Receipt: `receipts/row-exit-20261224/`.
- `aside` compares run_1's products with their sidecars and moves them, with its log, out of the root. It deletes nothing.
- `submit-rest` submits run_1, run_2, run_3 and the readout. prep and run_0 stay as they are.

**The rerun under T1 erratum 8.** The first T1 run (2026-12-21) stopped when run job 0 ran out of memory. Its
scripts were pinned to ceed9166 and are in git at 9da08db4; its receipts are in `receipts/`. The rerun uses a new root,
a new deploy, at most 8 rows a node by declared memory, and a one-node pilot first.

**The first pilot failed on 2026-12-23: the node ran out of memory** (see "Runs at NERSC" below). Erratum 7 gave B0 stability rows 15.9 GiB, and they need
43.4. Erratum 8 has two memory classes (stability 44 GiB, every other row 29.3), 38 run nodes instead of 26, run jobs of 0:45 only, a ceiling of 40, and a
second pilot. Erratum 7's scripts are in git at 8a6dcdf5.

**DEPLOY_M.** One deploy serves the second pilot and the rerun. `make_t1_fleet.DEPLOY_M` is the commit that carries erratum 8's queue and pilot. The
deploy mode requires it on origin/main, so nothing can start before that pull request is merged, with a merge commit. If the job, the queue, the
pilot, the readout or DEPLOY_M changes, run `make_t1_fleet.py`, `cone_check.py`, the tests and the mutants again before any GO names
this package.

## The partial deploy (the director, 2026-12-23)

A full clone holds about 66,000 files, and pscratch had room for about 65,000. So the deploy is a sparse clone: only the 22
folders of `make_t1_fleet.CONE` (the login's CONE block), each one whole, and the files directly in their parent folders. That is
about 3,700 files with git's own. All of git's objects are still
there. A real clone of f29eab3b made this way on 2026-12-23 held 3,698 files and folders, 0.86 GB.

- **The deploy stops** if git is older than 2.36, if the checkout holds other folders than the list, if it has a sparse index, or
  if it holds more than 3,750 files. Every later mode checks the folder list again (`cone_ok`), because `git status` is clean
  with a folder missing.
- **The risk is a missing file.** `cone_check.py static` derives what the pilot and the main chain import, name, read or list in
  a queue row, and fails on anything outside the list (`Cone` in the tests runs it, so it runs again for every DEPLOY_M).
  `cone_check.py trace` runs the T1 suites inside such a copy and looks at every file they open. Receipts:
  `receipts/cone-20261223-erratum8/` for this DEPLOY_M, `receipts/cone-20261223/` for the one before.
- **What it caught:** the first list, made from the bound files, lacked 24 named files and folders. Among them were a file of
  `2d-unfolding` that each row hashes while it runs, the LightGBM record the readout reads, and two checksum lists. Leaving out
  any one of the folders makes the check fail.
- **Not shown here:** a run of the real programs on the staged data at NERSC. That is the pilot.

**The quota limits are absolute** (the same ruling): 9,200,000 files, with 30,000 of them kept spare, and 18.4 TiB, for the deploy, the
pilot and the main chain, each with a fresh reading. The ruling doesn't name the fallback, so that keeps the edge of the 90%
rule: 8,991,000 files and 17.991 TiB. A quota printed as less than 20 TiB or 10,000,000 files stops every step.

## Files

| file | role |
|---|---|
| `connect_fs4_t1.sh` | the launcher (P-form, rendered for the fleet). It runs every gate locally, then makes one ssh step |
| `login_t1.sh` | sent as the launcher's verified snapshot: `bash -s <mode> <M> [<STEP_LEFT> <RUN_TL>]` on a NERSC login node |
| `fetch_t1.sh` | sent as the launcher's verified snapshot: `bash -s main\|fallback\|pilot <id>,<id>,... <since>` (the set's submitted ids, in chain order, and the submit receipt's utc.txt start). It writes a tar to stdout and nothing else |
| `putback_t1.sh`, `putback_pack.py` | the put-back of the at-risk scratch files: the remote script, and the local packer of the tar it reads |
| `make_t1_fleet.py` | fills the login's SUMS block from the blobs at DEPLOY_M and its CONE block from `CONE`, its T0M_SHA/T0R_SHA from T0 FULL's committed fetch receipt, then SL_SHA/SF_SHA, then renders the power predicate + portability block. `--check` exits 1 on drift |
| `test_t1_fleet.py` | 156 tests (by class: `python3 -m unittest -v`). Login, Fetch and Putback are Linux-only, so on the fleet nothing skips |
| `cone_check.py` | shows that the partial deploy holds everything the jobs use (`static`, `trace`), and compares two deploy commits (`compare`) |
| `mutants_t1_fleet.py` | the mutant runner: 340 mutants, a sparse shared clone of a committed head, baseline and skip census, cleanup in a finally |
| `GO-FORM.md` | the steps of the second pilot and the rerun, each with its own GO line |
| `FORM-REST.md` | the steps of the rest of the chain (T1-EXIT-1224) |

## Modes: each its own GO and its own cov2d token family

Job names are cov2d's FAMILIES (fence_t1_fleet r0.1). ROOT is `/pscratch/sd/j/josephrb/fs4-t1-20261222`; the deploy
is `/pscratch/sd/j/josephrb/fs4-t1-20261224-deploy`; the second pilot's directory is `/pscratch/sd/j/josephrb/fs4-t1-pilot-20261223`. The deploys before it
(`fs4-t1-20261222-deploy`, `fs4-t1-20261223-deploy`) and erratum 7's pilot (`fs4-t1-pilot-20261222`) are still there; deleting them needs its own GO. No path is a literal in the connect: they live in the login's and fetch's constants blocks.

| mode | argv after `<launcher sha> <token>` | token family | families= in the lock block | remote |
|---|---|---|---|---|
| deploy | `deploy <M>` | `ACK-COV2D-FS4T1DEPLOY-…` | `-` | the quota, a sparse clone of the CONE folders at M, M on origin/main, the file cap, the folder list, the 64 bound files at M |
| queue | `queue <M>` | `…FS4T1QUEUE-…` | `-` | `fs4_t1_queue.py` into ROOT, its 60 files against the deploy's `fs4_t1_queue.sha256`, 2 input pins |
| pilot | `pilot <M>` | `…FS4T1PILOT-…` | `fs4t1_pilot` | one sbatch line, 1 node; needs the deploy, not the queue |
| fetch pilot | `fetch pilot <id> <since>` | `…FS4T1FETCHPILOT-…` | `-` | sacct of the job, then a tar of the plain files in `records/` and the console |
| pilot-clean | `pilot-clean <M>` | `…FS4T1PILOTCLEAN-…` | `-` | only if the pilot was killed before its own clean-up: deletes its `products/`, unread |
| putback | `putback <M>` | `…FS4T1PUTBACK-…` | `-` | only if a check named missing at-risk files: writes back the ones that are gone |
| submit | `submit <M>` | `…FS4T1SUBMIT-…` | names all six: `fs4t1_prep`, `fs4t1_run_0` … `_3`, `fs4t1_readout_main` | the main chain, one connect, six sbatch lines (below); needs a committed `t1-go.txt` |
| aside | `aside <M>` | `…FS4T1ASIDE-…` | `-` | after run_1 failed: the comparison of its products with their sidecars, then the move into `fs4-t1-20261222-aside-run1`, beside the root; nothing deleted |
| submit-rest | `submit-rest <M>` | `…FS4T1SUBMITREST-…` | names `fs4t1_run_1`, `_2`, `_3` and `fs4t1_readout_main` | those four sbatch lines; prep and run_0 done, run_1 set aside; needs the main form of `t1-go.txt` |
| submit-fallback | `submit-fallback <M>` | `…FS4T1SUBMITFB-…` | names `fs4t1_run_fallback` and `fs4t1_readout_fallback` | the fallback pair; needs `t1-go.txt` with the fallback lines |
| fetch main | `fetch main <the six ids> <since>` | `…FS4T1FETCHMAIN-…` | `-` | sacct of the named jobs and of every job in the charge ledger, then the fixed list's tar |
| fetch rest | `fetch rest <the four ids> <since>` | `…FS4T1FETCHREST-…` | `-` | the main set's files after `submit-rest`; the ledger also holds prep, run_0 and the failed run_1 |
| fetch fallback | `fetch fallback <the two ids> <since>` | `…FS4T1FETCHFB-…` | `-` | the same for the fallback set (its ledger may hold the main set's jobs too) |
| fetch rowlogs | `fetch rowlogs <id> <since>` | `…FS4T1FETCHROWLOGS-…` | `-` | sacct of the failed job, then a tar of the task logs that `ROWLOGS` in `fetch_t1.sh` names, and nothing else (20 MB at most) |

Each NERSC step needs its own GO line (the director, 2026-12-20). `--check-only` runs every gate and connects nothing.

## The chain (LR's ruling 2; errata 6 and 8)

All lines carry `-A m3246_g -C gpu --gpus-per-node=4 --exclusive --no-requeue` and `--output=$ROOT/%x_%j.out`, and
run under `env -i HOME PATH T0_LANES=8` (8 lanes per node, one row per lane).

| job | nodes | -q / readback QOS | --time | CAP_LEFT (LR's ruling 6; readouts 0.1 by LR's later ruling) | dependency |
|---|---|---|---|---|---|
| fs4t1_prep | 8 | debug / gpu_debug | 00:30:00 | 2.4 | none (readback `(null)`) |
| fs4t1_run_0, _1, _2 | 10 each | regular / gpu_regular | 00:45:00 | 6.0 | afterok on the job before |
| fs4t1_run_3 | 8 | regular / gpu_regular | 00:45:00 | 4.8 | afterok on run 2 |
| fs4t1_readout_main | 1 | debug / gpu_debug | 00:30:00 | 0.1 | afterok on run 3 |
| fs4t1_run_fallback | 5 | regular / gpu_regular | 00:45:00 | 3.0 | none |
| fs4t1_readout_fallback | 1 | debug / gpu_debug | 00:30:00 | 0.1 | afterok on the fallback run |

The run jobs' time limit is t1-go.txt's `run_tl`, and only 00:45:00 is accepted. It goes to `sbatch --time`, to the readback and to
the run job's eighth argument. A run job's CAP_LEFT is 0.6 node-h a node, which leaves 240 s before the first task.

The TimeLimit bound of the main set is 33.0 node-h. With the 5.10 and 0.29 already charged and the second pilot's 1.25, that is 39.64,
within erratum 8's ceiling of 40 (`Login.test_the_chains_node_hours_are_the_rulings`). The fallback
isn't covered by it. Every afterok line also carries `--kill-on-invalid-dep=yes` (LR's ruling 1a, 2026-12-20: on exactly
those six lines; a dependency that can never be met ends the job rather than leaving it pending. Test:
`Login.test_kill_on_invalid_dep_is_on_exactly_the_six_afterok_lines`; mutants runkill, readkill, fbkill).

Each line is read back with `scontrol show job` (stdout only, one of each key): JobId, JobName, Account=m3246_g, QOS
exactly, NumNodes `n` or `n-n`, TimeLimit exactly, Features `gpu` or `gpu&a100`, and Dependency `(null)` or
`afterok:<the job before>` with an optional `(unfulfilled)`/`(fulfilled)`. The two forms seen, `(null)` and
`afterok:<id>(unfulfilled)`, are from the committed Perlmutter readback in
`../arrays-a-run-20261211/fetch-20261211T051000Z/s.out`. `(fulfilled)` and a bare `afterok:<id>` are accepted by
reasoning, not from a seen readback (LR's ruling 2: either can only mean the predecessor ended OK in the seconds before
the readback). `(null)` on a dependent line STOPs. Test: `Login.test_the_dependency_forms_slurm_prints_pass`.
On any mismatch, or a missing job id after the first line, the login scancels every job this connect submitted,
newest first, then STOPs 5. A failed scancel is named, the rest are still cancelled, and the STOP says a job may
still be queued.

Before the first sbatch the submit modes check: the deploy (at M, clean, the bound bytes), the queue's sums, a fresh
root (submit: no `charge`, `log-*`, `members.json` or `read`; submit-fallback: the charge ledger, run 0–3 DONE with no
STOP or FAILED, the main READOUT 0 and no fallback logs), the input pins (NPZ, BKG and T0 FULL's two read/ files at
the generated sha256), the 121 at-risk files (below), the pscratch quota (LR's ruling 5: main 3 GiB / 12000 inodes, fallback 0.5 GiB / 1500; the limits
are under "The partial deploy") and that no `fs4t1_` job is queued.

## The second pilot (erratum 8, section 3)

`pilot` submits `nd-unfolding/sbatch_fs4_t1_pilot.sh` on 1 node for at most 1:15 (1.25 node-h), under `env -i`, so none of
the script's test settings can reach the job. It STOPs if the pilot's directory or an old console is there. What the job
does and leaves is in `../fix-study-20261209/step4/t1-code/README.md` ("The one-node pilot").

- **After it:** `fetch pilot` brings the records and the console home. It never deletes anything. If `records/DELETED` is
  missing it says so, and leaves `products/` and `logs/` alone.
- **`pilot-clean`** is for a job that was killed outright. It STOPs while any fs4t1_ job is queued, unless
  sacct shows exactly one pilot job, ended, besides the first pilot's (63735228), and if `products/` is missing or a link. It deletes only that folder, whose
  literal path is in the script (`CLEAN`), and prints the number of files. The logs stay, unopened.

### The first pilot at NERSC (2026-12-23, erratum 7's scripts)

Approved by the director under Joseph's blanket approval (GO-T1-DEPLOY-1223, GO-T1-PILOT-1223), one connect each. Deploy commit
f29eab3b4b4f7981f16df51bc48cb423a906b1e4; the readout there is `fs4t1_readout.py` with sha256
53dfc3cf4c5930edc9f2a11bd1e6c3d050d1b6510e6187602b556371009a732b. The pilot doesn't run the readout.

| step | receipt | result |
|---|---|---|
| deploy | `receipts/deploy-20261223T042915Z/` | exit 0; 3,695 files of at most 3,750; the 63 bound files are their bytes at that commit |
| pilot, submit | `receipts/pilot-20261223T043915Z/` | exit 0; job 63735228, 1 node, 1:15, gpu_regular, read back as asked |
| pilot, result | `receipts/fetch-pilot-20261223T052137Z/` | **FAILED, exit 1:0, after 1,038 s (0.29 node-hours).** GO-T1-FETCHPILOT-1223 |

**What the pilot showed.** Six of its seven rows finished. `fs4_T1B0_stability_j15` was killed after 282 s: "Detected 1 oom_kill event in StepId=63735228.0".
- **Memory:** the seven peaks add up to 260 GiB on a 251 GiB node. R stability took 43.3 GiB, R other 28.9 to 29.0, and B0 stability 43.0 to 43.4 where
  15.9 was declared. No B0 row that is not a stability row ran, so that class still has no peak measured in T1.
- **Time:** the longest row took 999.8 s (`fs4_T1R_stability_j46`). After the first 282 s only six rows shared the node.
- **Left at NERSC:** the pilot's records, its console and the failed row's log, unopened. Its products were deleted unread.

### The second pilot at NERSC (2026-12-24, erratum 8's scripts)

Approved by the director under Joseph's blanket approval (GO-T1-DEPLOY-1223, GO-T1-PILOT-1223 and GO-T1-FETCH-PILOT-1223, signed 2026-12-23T16:36:00Z),
one connect each. Deploy commit 391e1176719eacf0de3b286e0ecfe979cd507289. The pilot doesn't run the readout.

| step | receipt | result |
|---|---|---|
| deploy | `receipts/deploy-20261224T002711Z/` | exit 0; 3,717 files of at most 3,750; the 63 bound files are their bytes at that commit |
| pilot, submit | `receipts/pilot-20261224T003204Z/` | exit 0; job 63793218, 1 node, 1:15, gpu_regular, read back as asked |
| pilot, result | `receipts/fetch-pilot-20261224T013252Z/` | **COMPLETED, exit 0:0, after 888 s (0.25 node-hours).** All five rows finished |

**The REPORT's line is "run jobs of 0:45".** t = (999.84 + 77) × 1.016 = 1,094.1 s, against the limit of 2,160 s. The longest row of both pilots is the first
one's `fs4_T1R_stability_j46`.

| row | time | peak | declared |
|---|---|---|---|
| `fs4_T1R_stability_j47` | 792.7 s | 43.50 GiB | 44 |
| `fs4_T1B0_stability_j16` | 854.2 s | 43.44 GiB | 44 |
| `fs4_T1B0_stability_j17` | 763.6 s | 43.40 GiB | 44 |
| `fs4_T1B0_B_P3g` | 776.5 s | 29.12 GiB | 29.3 |
| `fs4_T1B0_B_W3` | 768.7 s | 29.05 GiB | 29.3 |

- **Every class now has a peak measured in T1**, and no finished row of either pilot is over its declared value. The closest are 0.50 GiB under 44 and
  0.18 GiB under 29.3. The queue packs a node to 1.25 × the declared sum ≤ 240 GiB.
- **Not shown here:** the time with a node packed to the queue's limit. This pilot had five rows on its node, the first one six or seven.
  **For whoever reads the rerun's result:** a row that runs into its time limit is a resource failure, not a result about the estimator.
- **Left at NERSC:** the pilot's records and console. Its products (10 files) and the logs of finished rows were deleted unread.
- **Charged so far:** 5.0956 (the stopped root: prep 397 s and run job 0 1,896 s, on 8 nodes each) + 0.2883 (first pilot) + 0.2467 (second pilot) = 5.6306
  GPU node-hours. That leaves 34.3694 of 40 as `step_left`; the main set's TimeLimit bound is 33.0.

### The rerun at NERSC (2026-12-24): stopped at run job 1

Approved by the director under Joseph's blanket approval, one signed line for each step. Deploy commit 391e1176719eacf0de3b286e0ecfe979cd507289.

| step | receipt | result |
|---|---|---|
| queue | `receipts/queue-20261224T020953Z/` | exit 0; 60 queue files at their committed sums |
| submit | `receipts/submit-20261224T021653Z/` | exit 0; six jobs, 63796798 to 63796803 |
| main fetch | `receipts/fetch-main-20261224T051751Z/` | 634 files; "stopped behind 63796800 fs4t1_run_1 FAILED 1:0: 3 successor(s) cancelled" |
| two row logs | `receipts/fetch-rowlogs-20261224T054736Z/` | the logs of `fs4_T1R_stability_j50` and `_j51` |

| job | state | time | rows |
|---|---|---|---|
| prep, 63796798 | COMPLETED | 379 s on 8 nodes | 60 of 60 done |
| run_0, 63796799 | COMPLETED | 995 s on 10 nodes | 50 of 50 done |
| run_1, 63796800 | **FAILED 1:0** | 919 s on 10 nodes | 48 done, 1 failed, 1 cut off |
| run_2, run_3, the readout | CANCELLED, never started | 0 | none |

**Why it stopped:** `fs4_T1R_stability_j50` had finished its work and was leaving with code 0. ROOT then crashed in one of Python's exit
routines, and the process ended with 129. The job stops at the first failed row, and `_j51` on the same node was cut off with it. It
is no result about the estimator, and neither memory nor time ran out. The product of `_j50` was already under its final name; whether
it matches its sidecar is not checked yet.

**The time with full nodes is now measured:** the longest finished row took 920 s, against a run job's limit of 2,700 s. No row
went over its declared peak: at most 43.61 GiB of 44, and 29.23 of 29.3.

**Charged:** 6.1589 GPU node-hours for this run, 11.7895 in all, so 28.2105 of the 40 are left. No readout ran, so there is no
result. What follows is ruled in T1-EXIT-1224 (#2873).

## The 121 at-risk scratch files

The readouts read 121 files in two older scratch folders. NERSC may delete a file 56 days after its last read. They were
copied home on 2026-12-22 (`../t1-atrisk-copy-20261222`).

- **submit and submit-fallback check all 121** on scratch against that copy's receipt, before any sbatch. Every missing or
  different file is named. The check doesn't renew the files' access times.
- **`putback` restores the ones that are gone**, under its own GO. It sends the copies from home, checked against the receipt
  before sending, before writing and after writing. If a file on scratch differs from the receipt, it names it and writes
  nothing. It never replaces a file.
- **Between the submit and the readout** a file can still disappear. The readout would then stop, and only it would
  have to run again after a put-back.

## t1-go.txt

LR writes it and commits it in this package. The launcher reads it from HEAD and refuses an uncommitted change. The rerun's
names the second pilot's receipt; the first run's is in git at 9da08db4.

```
M=<40 hex>
step_left=<decimal in (0, ceiling], at most 4 decimals: the ceiling less every GPU node-h charged to fs4t1_ jobs>
run_tl=00:45:00
ceiling=40 (T1 erratum 8, section 5)
t0out=/pscratch/sd/j/josephrb/fs4-20261210b
t0_manifest_sha256=7ae20ea015d23ca11eb08ba1b8f642c6caa17549059f5204d032b361513bdb26
t0_readout_sha256=51fddc1adf1410a441b5e2bd447c1bcd3abe640bbe297ec3a75b95b7a142ef9a
gate=T1-ERRATUM-8
pilot_receipt=docs/orchestration/<the second pilot's committed fetch receipt>
```

The three T0 values must equal the
login snapshot's (one source: `make_t1_fleet.py`, from T0 FULL's committed fetch receipt
`../fs4-t0-fleet-20261214/receipts/fetch-full-20261220T062512Z`).

**The second pilot's receipt decides whether there is a submit.** It is refused unless the pilot's fetch passed, `records/DELETED` is there, and its
REPORT has all 5 rows finished, no row over its declared peak, and the line for run jobs of 0:45. The first pilot's receipt is refused.

submit refuses a file with the fallback lines. submit-fallback needs two more lines, which LR adds only after the director
rules that the credit failed:

```
main_receipt=docs/orchestration/<the main fetch's committed receipt>
fallback_go=DIR-GO-<…>
```

The receipt must hold a passing `pass-check.txt`, `root/log-readout-main/READOUT` = 0, DONE in `log-prep` and
`log-run-0` … `log-run-3`, and no STOP or FAILED anywhere under `root/log-*`. step_left goes to every job as its
STEP_LEFT.

## Fetch

`fetch_t1.sh` takes the set's submitted job ids in chain order (main 6, fallback 2), copied from the submit receipt's
`SUBMITTED JobId=` lines into the fetch GO line, plus `<since>`, that receipt's `utc.txt` start. The launcher checks
the ids' form (job ids: no leading zero or sign, at most 12 digits, no blank), count and order, and the form of since. The fetch checks that each id is a single ended record named after
its family at that place, with the readout last. Each id's sacct Submit, read with `TZ=UTC SLURM_TIME_FORMAT=standard`,
must fall within [since, since + 1800 s], the submit connect's wall. LR's condition (2026-12-20): a hand-copied list
must map one to one onto the set. A duplicate or swapped id fails the order check; a missing or extra id fails the
count; an id at the wrong place fails the name check; an id from an older chain (T0, or an earlier attempt) fails the
Submit window. If sacct ignored TZ, it would print Pacific times 8 h before since, which is refused, not accepted.
Tests: `Fetch.test_the_ids_map_one_to_one_onto_the_set`, `test_an_id_from_an_older_chain_is_refused`,
`test_usage_of_since`, `Launcher.test_the_fetch_ids_must_be_job_ids` (lists of the right count and order that only the
form check refuses: a mutant run at bc1eb133 found cfidsre survived without it). Mutants: fidsdup, fidsorder, fidsn, fjobname, fsincelo, fsincehi, fsubre, ftz, ftimefmt,
fsincere, csincere, cfidsre.
**For the fetch GO writer (LR, 2026-12-20):** copy the ids and `<since>` from the newest submit receipt of the set, and
name that receipt's path in the GO line. An older T1 attempt's ids, copied together with that attempt's own since,
form a coherent set that the fetch cannot tell apart; families keep T0 out, so only an earlier T1 attempt can do this. It then checks every
`charge/<id>` (each job that starts records itself there before any refusal): each must be a single ended record
whose name is in the set's families, and a ledger job from this set's own chain must be one of the given ids. The
readout does not have to be in the ledger. A job Slurm cancels before it starts (--kill-on-invalid-dep,
DependencyNeverSatisfied) never writes its entry, so in a stopped chain the ledger holds only the jobs up to the
failed one (infra-247's delta read, 2026-12-20). **Known limit (infra-247's second delta read):** a chain in which
no job ever started (prep cancelled while pending, or the whole chain cancelled before prep ran) has no ledger, and
the fetch STOPs 3 at "the charge ledger has no plain entry". Nothing ran and nothing was charged; sacct of the ids
alone answers it, under the cov2d status route. Then come a listing and the KI-117 partial check (any
`*.partial-*` under ROOT STOPs with exit 4 and nothing is tarred). The tar holds a fixed list: each log's DONE, STOP,
FAILED, READOUT, SHA256SUMS, env.log, readout.log, members.log, node-*/{STOP,STEP,*.start,*.end} and
node-*/tasks/*.time; members.json, rows.json, `read/products-<set>.tsv`, `read/fs4t1-{manifest,readout}-<set>.json`,
`charge/*` and every `fs4t1_*_<id>.out`. Plus T0 FULL's per-task GNU time records, `T0OUT/log-full/node-*/tasks/*.time`
(fetch_t1.sh's block now holds T0OUT, as the login's does), tarred under the member prefix `t0/` (a missing or linked
`T0OUT/log-full` gives none; `t0 times: <n>` is printed). This is T1-SHAPE-1221 (i): the measured per-row peak RSS
(S, B) for the K-stability-rows rule, 0 node-h. Task logs (`tasks/*.log`) stay unfetched. The launcher takes a
`.time` member only as `<log>/node-<k>/tasks/<id>.time` or `t0/log-full/node-<k>/tasks/<id>.time` (TRE).

The chain verdict (LR's ruling 1b): the fetch prints exactly one `chain-verdict:` line, from the set's given jobs in
id order (main: the six; fallback: its pair). `completed (<n> jobs)` only if every one is COMPLETED 0:0.
Otherwise the first job that is not decides: a failed job (any other ended state) with every later job CANCELLED
(Slurm's --kill-on-invalid-dep, DependencyNeverSatisfied) is `stopped behind <id> <name> <state> <exit>`; a CANCELLED
first with every later job CANCELLED is `cancelled at …`; anything else is `unexplained: …`. The launcher refuses a
fetch with no or two such lines, records it in `chain-verdict.txt` and prints it after FETCH-PASS; a fetch that passes
is transport, and the verdict is the set's result. Tests: `Fetch.test_a_failed_run_job_and_its_cancelled_successors_are_stopped_behind_it`,
`test_other_chain_states`, `test_the_fallback_verdict_is_its_own_pair`, `Launcher.test_the_chain_verdict_is_recorded_and_must_be_one_line`.

The launcher's pass check is T0's: ssh rc 0, one `tar_rc=0` line, the count equal to the tar's
members, every member a regular file on the list. Members named `*.out|*.err|*.log` are renamed `.txt`. Commit the
WHOLE OUT before reading it, fetch.out included as fetch.out.txt (RULE OCC governs, the director 2026-12-21: the
out_commit_check requires every OUT file; the T1 failure-path receipt, #2513, is committed so).

## infra-247's read (at f5d1e8d8) and what changed

- F1 (MAJOR): a client gone mid-chain. Under ssh -T stdout is a pipe, so a lost client killed bash at its next echo,
  with jobs queued and no readback or cancel. submit now ignores PIPE as well as INT, TERM and HUP. The chain runs to
  its end or to its cancel. Test: `Login.test_a_client_gone_mid_chain_does_not_stop_the_readback_or_the_cancel`
  (without PIPE, bash dies with -13). Mutant: sigpipe. A job that sbatch made without printing an id is looked up with
  `squeue -n <job name>` and cancelled with the rest (`test_a_job_made_without_an_id_is_found_by_name_and_cancelled`,
  mutant lostid). The stronger form, `sbatch --hold` then release after every readback, changes ruling 2 and is put to
  LR.
  **Recovery:** if a submit step ends without SUBMIT-OK (ssh rc not 0, or a STOP not followed by "cancelled"), read the
  "Submitted batch job" ids in the step's `s.out.txt`. Check them with squeue, under the cov2d status route, and
  scancel any still queued under their own GO line. The root is then not fresh: a re-submit needs the director's ruling.
  **Known limit (LR's ruling on F1 option (a), 2026-12-20: `--hold` not adopted).** If a login dies between submits,
  job 1 can be left runnable with a partial chain behind it. That is fs4t1_prep in main, or fs4t1_run_fallback in
  fallback. `cancel_all` cannot help after a login death, because it only cancels the ids that the same connect
  collected. Recovery is the step above: find the jobs by squeue name under the cov2d status route, then scancel them
  under their own GO line. Exposure is at most job 1's TimeLimit × nodes: prep 8 × 00:30 = 4.0 node-h, fallback
  5 nodes, 3.75 node-h. The job runs under its own CAP_LEFT and the STEP_LEFT the submit passed.
  If infra-247 still wants (a), it goes to the director.
- F2: the bound job must take the login's shapes. `Bound.test_the_job_at_m_is_erratum_7s_and_takes_the_logins_shapes`
  parses the job's per-mode QOS_WANT/TL_WANT/QOS_GPU at DEPLOY_M and requires them to equal RUN_*/DBG_*. It also
  requires the job to be `make_t1_fleet.JOB_SHA256`.
- F3: the fresh-root test now names all 11 paths. F4: submit-fallback also requires prep's DONE and no STOP or FAILED in
  prep's log or any node's (`log_done`).
- The job accepts `regular_*` for run jobs, so the GPU binding rests on this login's exact readback: QOS `^gpu_regular$`,
  Features and Account. `Login.test_each_readback_field_is_checked` covers `regular` and `gpu_regular_1`.

## The four records cov2d's fence flagged (DIR-RULING-T1-BOUND-RECORDS-1220)

cov2d's fence found four BOUND records that name protected paths. The ruling's default was to unbind any record
whose content no T1 job or script reads. All four are read, so all four stay bound (option (i)). Code read at
DEPLOY_M 84e664d7:

- `relocation.json`: read at fs4_t0_entry.py:140 and fs4t1_readout.py:515. Its staged roots (npz, bkg, bank,
  detector_dir) ARE opened, so the no-opened-path statement is not made for it; cov2d's gate (c) checks those four
  roots against the protected list. Its original roots only feed `forbidden()`, which refuses any row that touches them.
- `stage0/INVENTORY.sha256`: read at fs4_manifest.py:206 (reused_pins, via fs4t1_manifest.py:479 in the readout job).
  Used only for sha lookups; no path from it is opened.
- `s5c/contract.json`: read at fs4t1_readout.py:518, which goes on to s5c_coverage.py:48-58. Only the numeric
  partition_J edges and supported_cells are read.
- `s5e/cand-assess-tasks.tsv`: read at fs4_t1_queue.py:66 (c3_argv). Every absolute path in its rows is overwritten
  (--npz, --bkg, --out); in the queue rebuilt at M, OTHER = 0.

LR confirmed that no T1 job opens a path taken from the last three. Separate finding, passed to gate (c): one
FD-STAB-sourced `--alternative` absolute path per cell is opened by estimator_stability_probe.py:654.

## Differences from T0, disclosed

- `none_queued` takes squeue's own status. In `login_t0.sh`, `squeue | awk` took awk's status, so a failed squeue read
  as "none queued". Test: `Login.test_under_bash_e_the_chain_and_its_cancel_still_run`. Mutant: queuedrc.
- `--kill-on-invalid-dep=yes` on every afterok line (above).
- The queue reads six repo records that are not in the bound list. Each is sha256-pinned in the code
  (`fs4_t0_entry._pinned`), and queue_ok checks the queue's output against `fs4_t1_queue.sha256`
  (`Login.test_the_queue_reads_six_records_beyond_the_bound_list_each_pinned_in_code`). Four are under s5p state; per
  the director's 12-17 rule their paths are not printed here, and the test finds them only from the queue's own
  FileNotFoundError.
- An empty sacct answer for the readout job counts as one empty record. It is still refused, as a name mismatch
  (exit 3).

## Open points of the readout (Codex on #2728; the director, 2026-12-23)

None of them can change T1's verdict, and a change now would move DEPLOY_M and every hash. So they wait.

- **With the next change of `fs4t1_readout.py`:** D1, the H2 definition is checked by sha256 and then opened a second time; D2, the
  LightGBM record is used but not listed under `pins`; D3, the same for the T0 manifest.
- **In a test-only PR:** D5, the staged files' exact digests; D7, the complete list of `pins` for T1's own command line.
- **The pilot's and the main run's receipts** say which readout was used: the sha256 of `fs4t1_readout.py` at DEPLOY_M.

## Commands

```
/usr/bin/python3 -B make_t1_fleet.py --check
/Users/josephbailey/miniconda3/bin/python3 -B cone_check.py static      # trace: about 1 minute, Linux with strace
/Users/josephbailey/miniconda3/bin/python3 -B -m unittest test_t1_fleet.Generator test_t1_fleet.Bound test_t1_fleet.Cone test_t1_fleet.Fetch test_t1_fleet.Putback
/Users/josephbailey/miniconda3/bin/python3 -B -m unittest test_t1_fleet.Launcher     # about 200 s: split it
/Users/josephbailey/miniconda3/bin/python3 -B -m unittest test_t1_fleet.Login        # about 70 s
/Users/josephbailey/miniconda3/bin/python3 -B mutants_t1_fleet.py --head <committed sha> --shard <i>/<n>   # hours in all: ops slot GO first
```

Run the tests with nice 19, one thread per BLAS library, and TMPDIR in a private directory. The whole module takes
over 2 minutes, so it needs an ops slot. The mutant runner runs each target's mutants against its own classes: a
login or fetch mutant against Login or Fetch, a connect mutant against Launcher, all with Generator. The generator's
mutants run every class.

## Mutant receipts

**Erratum 8: every planted fault is caught, 478 in all (package 309, job runner 96, pilot 73).** Head 494215ef, 2026-12-23, 15:02:22Z to
16:19:56Z, CPU threads 2 to 6, nice 19.
- `mutants-run8-494215ef-shard0.txt` to `-shard2.txt`: the package, 309 of 309. Baseline PASS (147, clone == live).
- `mutants-run8-494215ef-runner.txt`: `tests/fs4_t1_runner_mutation.py`, 96 of 96.
- `mutants-run8-494215ef-pilot.txt`: `tests/fs4_t1_pilot_mutation.py`, 71 of 73. The other two were gaps in the tests; no script changed.
  One fault's text did not occur in the code, so it was never planted. The other took away the job's check that its folder is new; `mkdir`
  then refuses the folder too, and the test could not tell which of the two had stopped the job. Now it looks for the check's own message.
- `mutants-run9-alone.txt`: both, with the test-only fix, and the six other faults of the changed test; all caught. Also two runner faults
  ("the queue files are not checked", "a run job's task count is not read"): run 8 was paused while they were tested, and a test's time
  limit goes on during a pause. Alone and without a pause, both are caught.
- `mutants-run9-package.txt`: goceil38 and gpanyline again. Of the 42 package faults that took 60 s or more in run 8 (the shortest time
  limit in those tests), only these two had no earlier run in which the same test caught them.

**The rerun's package: 294 of 294 killed.** ops slot of 2026-12-22, two shards, CPU threads 6 and 7, idle class.
- `mutants-run5-a8823d53-shard0.txt` and `-shard1.txt`: head a8823d53, 13:50:03Z to 15:56:41Z. Baseline PASS (137, clone == live). 291
  killed, each by a named test, 3 survived, 0 invalid, 0 undone, of 294.
- The three survivors were gaps in the tests; no script changed. fpmember: nothing checked the pilot fetch's own list of files. pblink
  and pklink: the link in the test led to the wrong bytes, so the hash check caught it first.
- The fix is test-only: `Launcher.test_a_pilot_fetch_takes_only_the_pilots_records_and_console`,
  `Putback.test_a_link_at_home_is_not_packed`, and a link to the right bytes in
  `Putback.test_a_different_file_on_scratch_stops_it_before_any_write`.
- `mutants-run6-survivors.txt`: those three at the head with the fix, which its first line names.

**The partial deploy's mutants: 25 of 25 killed.** `mutants-run7-2d9fa5ee-shard0.txt` to `-shard2.txt`: head 2d9fa5ee, 03:40:15Z to 03:59:56Z, three
parts on CPU threads 5 to 7. These are the 25 that are new or whose text changed; the other 285 are as in run 5 and run 6.

The runs below are of the first T1 package.

Both runs used ops slot 2 HEAVY, with START/END rows in hub/mutant-slots.txt, threads 1 and nice 19. Each ran in a
sparse shared clone of the named head. Census: clone and live each count the same tests, with no skips.

- `mutants-run1-bc1eb133.txt`: head bc1eb133, 2026-12-20T21:46:17Z to 2026-12-21T00:12:06Z, rc 3. Baseline PASS
  (114). 220 killed and 1 survived (cfidsre: the connect's fetch job-id pattern, which no test reached), of 221.
- The fix (f9d20d5a, DIR-OK-T1-FIX-F9D2-1221) is test-only: `Launcher.test_the_fetch_ids_must_be_job_ids`.
- `mutants-run2-f9d20d5a.txt`: head f9d20d5a, 2026-12-21T02:22:00Z to 04:51:34Z, rc 0. Baseline PASS (115). 221
  killed, 0 survived, 0 invalid, 0 undone, of 221. No mutant was killed by a timeout or a generator refusal: each one
  was killed by a named test's FAIL or ERROR (the `by=` column). This meets the director's bar of 221/221 killed with
  0 invalid.
- `mutants-run3-0f421090.txt` (FS4-LOGINRC-1221, #2508): `--only pignrc` at 0f421090, BASELINE PASS (116), pignrc KILLED.
- T1-SHAPE-1221 (i), the task time fetch: 10 new mutants (ftasktime, ft0times, ft0dirlink, ft0filelink, ft0prefix,
  ft0count; ctrelog, ctrerunk, ctrefull, ctredeep); flink and fsaid re-anchored to the edited lines with the same
  intent. `mutants-run4-8a45fb05.txt` (DIR-OK FS4-TIMEFETCH-1221; ops slot 1, 2026-12-21T22:53:26Z to 23:04:48Z): `--only`
  those 12 at 8a45fb05, rc 0, BASELINE PASS (117, clone == live), 12 killed, 0 survived, 0 invalid, 0 undone.
