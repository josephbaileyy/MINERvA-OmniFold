# fs4 T1 cells: the gated fleet driver (fs4-readout lane)

This package launches the fs4 T1 chain from the omni-fleet host (DIR-RULING-T1-FLEET-PKG-1220). It is derived from
`../fs4-t0-fleet-20261214` (its gates, pins, quota gate, readback and fetch pass check are kept) and carries the chain
of `../fix-study-20261209/step4/t1-code/README.md` ("The sbatch lines the chain plan must carry") at erratum 6's
shapes (`STEP4-T1-INTERFACE-SPEC-ERRATUM-6.md`, DIR-RULING-T1-SHAPE-1220). Every digest in the scripts is computed by
`make_t1_fleet.py`. Re-measure digests from the files; do not copy them from here.

**PROVISIONAL until its last edit.** `make_t1_fleet.DEPLOY_M` is origin/main at the package's start (84e664d7). The
job, `nd-unfolding/sbatch_fs4_t1.sh`, changes with tier3's erratum-6 re-derive (its own readback of QOS and TimeLimit).
When that lands, the package's last edit sets DEPLOY_M to the GO's M, runs `make_t1_fleet.py`, then the tests and the
mutant run at the new head. No GO may name this package before that edit.

## Files

| file | role |
|---|---|
| `connect_fs4_t1.sh` | the launcher (P-form, rendered for the fleet). It runs every gate locally, then makes one ssh step |
| `login_t1.sh` | sent as the launcher's verified snapshot: `bash -s <mode> <M> [<STEP_LEFT>]` on a NERSC login node |
| `fetch_t1.sh` | sent as the launcher's verified snapshot: `bash -s main\|fallback <readout job id>`. It writes a tar to stdout and nothing else |
| `make_t1_fleet.py` | fills the login's SUMS block from the blobs at DEPLOY_M, its T0M_SHA/T0R_SHA from T0 FULL's committed fetch receipt, then SL_SHA/SF_SHA, then renders the power predicate + portability block. `--check` exits 1 on drift |
| `test_t1_fleet.py` | 106 tests (Generator 8, Bound 3, Launcher 34, Login 43, Fetch 18). Login and Fetch are Linux-only, so on the fleet nothing skips |
| `mutants_t1_fleet.py` | the mutant runner: 198 mutants (connect 55, login 111, fetch 27, generator 5), a sparse shared clone of a committed head, baseline and skip census, cleanup in a finally |

## Modes: six, each its own GO and its own cov2d token family

Job names are cov2d's FAMILIES (fence_t1_fleet r0.1). ROOT is `/pscratch/sd/j/josephrb/fs4-t1-20261210`; the deploy
is `$ROOT-deploy`. Neither path is a literal in the connect: they live in the login's and fetch's constants blocks.

| mode | argv after `<launcher sha> <token>` | token family | families= in the lock block | remote |
|---|---|---|---|---|
| deploy | `deploy <M>` | `ACK-COV2D-FS4T1DEPLOY-…` | `-` | clone into the deploy, check out M, M on origin/main, the 60 bound files at M |
| queue | `queue <M>` | `…FS4T1QUEUE-…` | `-` | `fs4_t1_queue.py` into ROOT, its 46 files against the deploy's `fs4_t1_queue.sha256`, 2 input pins |
| submit | `submit <M>` | `…FS4T1SUBMIT-…` | names all six: `fs4t1_prep`, `fs4t1_run_0` … `_3`, `fs4t1_readout_main` | the main chain, one connect, six sbatch lines (below); needs a committed `t1-go.txt` |
| submit-fallback | `submit-fallback <M>` | `…FS4T1SUBMITFB-…` | names `fs4t1_run_fallback` and `fs4t1_readout_fallback` | the fallback pair; needs `t1-go.txt` with the fallback lines |
| fetch main | `fetch main <readout job>` | `…FS4T1FETCHMAIN-…` | `-` | sacct of the readout job and of every job in the charge ledger, then the fixed list's tar |
| fetch fallback | `fetch fallback <readout job>` | `…FS4T1FETCHFB-…` | `-` | the same for the fallback set (its ledger may hold the main set's jobs too) |

Each NERSC step needs its own GO line (the director, 2026-12-20). `--check-only` runs every gate and connects nothing.

## The chain (LR's ruling 2; erratum 6)

All lines carry `-A m3246_g -C gpu --gpus-per-node=4 --exclusive --no-requeue` and `--output=$ROOT/%x_%j.out`, and
run under `env -i HOME PATH T0_LANES=8` (8 lanes per node, one row per lane).

| job | nodes | -q / readback QOS | --time | CAP_LEFT (LR's ruling 6) | dependency |
|---|---|---|---|---|---|
| fs4t1_prep | 8 | debug / gpu_debug | 00:30:00 | 2.4 | none (readback `(null)`) |
| fs4t1_run_0, _1, _2 | 8 each | regular / gpu_regular | 00:45:00 | 4.8 | afterok on the job before |
| fs4t1_run_3 | 2 | regular / gpu_regular | 00:45:00 | 1.2 | afterok on run 2 |
| fs4t1_readout_main | 1 | debug / gpu_debug | 00:30:00 | 0.3 | afterok on run 3 |
| fs4t1_run_fallback | 3 | regular / gpu_regular | 00:45:00 | 1.8 | none |
| fs4t1_readout_fallback | 1 | debug / gpu_debug | 00:30:00 | 0.3 | afterok on the fallback run |

The TimeLimit bound is 24.0 node-h for the main set and 26.75 with the fallback, under the ceiling of 30
(`Login.test_the_chains_node_hours_are_the_rulings`). Every afterok line also carries `--kill-on-invalid-dep=yes`
(LR's ruling 1a, 2026-12-20: KEEP, on exactly those six lines; a dependency that can never be met ends the job
rather than leaving it pending. Test: `Login.test_kill_on_invalid_dep_is_on_exactly_the_six_afterok_lines`;
mutants runkill, readkill, fbkill). CAP_LEFT is conditional on tier3 confirming the gate's charge unit.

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
the generated sha256), the pscratch quota (LR's ruling 5: main 3 GiB / 12000 inodes, fallback 0.5 GiB / 1500, at most
90% after) and that no `fs4t1_` job is queued.

## t1-go.txt (LR's rulings 1 and 3)

LR writes it and commits it in this package. The launcher reads it from HEAD and refuses an uncommitted change.

```
M=<40 hex>
step_left=<decimal in (0, 30], at most 4 decimals>
ceiling=30 (E3, DIR-RULING-EW-WITNESS-ACCEPT-20261219)
t0out=/pscratch/sd/j/josephrb/fs4-20261210b
t0_manifest_sha256=7ae20ea015d23ca11eb08ba1b8f642c6caa17549059f5204d032b361513bdb26
t0_readout_sha256=51fddc1adf1410a441b5e2bd447c1bcd3abe640bbe297ec3a75b95b7a142ef9a
gate=DIR-RULING-T1-SHAPE-1220
```

The three T0 values must equal the login snapshot's T0OUT, T0M_SHA and T0R_SHA (one source: `make_t1_fleet.py`, from
T0 FULL's committed fetch receipt `../fs4-t0-fleet-20261214/receipts/fetch-full-20261220T062512Z`). submit refuses a
file with the fallback lines. submit-fallback needs two more lines, which LR adds only after the director rules that
the credit failed:

```
main_receipt=docs/orchestration/<the main fetch's committed receipt>
fallback_go=DIR-GO-<…>
```

The receipt must hold a passing `pass-check.txt`, `root/log-readout-main/READOUT` = 0, DONE in `log-prep` and
`log-run-0` … `log-run-3`, and no STOP or FAILED anywhere under `root/log-*`. step_left goes to every job as its
STEP_LEFT.

## Fetch

`fetch_t1.sh` checks that the readout job is one ended record named `fs4t1_readout_<set>`. It then checks every
`charge/<id>` (each job records itself there before any refusal): each must be one ended record whose name is in the
set's families, and the readout job must be among them. Then come a listing and the KI-117 partial check (any
`*.partial-*` under ROOT STOPs with exit 4 and nothing is tarred). The tar holds a fixed list: each log's DONE, STOP,
FAILED, READOUT, SHA256SUMS, env.log, readout.log, members.log and node-*/{STOP,STEP,*.start,*.end}; members.json,
rows.json, `read/products-<set>.tsv`, `read/fs4t1-{manifest,readout}-<set>.json`, `charge/*` and every
`fs4t1_*_<id>.out`.

The chain verdict (LR's ruling 1b): the fetch prints exactly one `chain-verdict:` line, from the set's own jobs in
the ledger in id order (main: the six; fallback: its pair). `completed (<n> jobs)` only if every one is COMPLETED 0:0.
Otherwise the first job that is not decides: a failed job (any other ended state) with every later job CANCELLED
(Slurm's --kill-on-invalid-dep, DependencyNeverSatisfied) is `stopped behind <id> <name> <state> <exit>`; a CANCELLED
first with every later job CANCELLED is `cancelled at …`; anything else is `unexplained: …`. The launcher refuses a
fetch with no or two such lines, records it in `chain-verdict.txt` and prints it after FETCH-PASS; a fetch that passes
is transport, and the verdict is the set's result. Tests: `Fetch.test_a_failed_run_job_and_its_cancelled_successors_are_stopped_behind_it`,
`test_other_chain_states`, `test_the_fallback_verdict_is_its_own_pair`, `Launcher.test_the_chain_verdict_is_recorded_and_must_be_one_line`.

The launcher's pass check is T0's: ssh rc 0, one `tar_rc=0` line, the count equal to the tar's
members, every member a regular file on the list. Members named `*.out|*.err|*.log` are renamed `.txt`. Commit the
OUT (without fetch.out) before reading it.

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

## Commands

```
/usr/bin/python3 -B make_t1_fleet.py --check
/Users/josephbailey/miniconda3/bin/python3 -B -m unittest test_t1_fleet.Generator test_t1_fleet.Bound test_t1_fleet.Fetch
/Users/josephbailey/miniconda3/bin/python3 -B -m unittest test_t1_fleet.Launcher     # about 80-105 s
/Users/josephbailey/miniconda3/bin/python3 -B -m unittest test_t1_fleet.Login        # about 30 s
/Users/josephbailey/miniconda3/bin/python3 -B mutants_t1_fleet.py --head <committed sha>   # hours: ops slot GO first
```

Run the tests with nice 19, one thread per BLAS library, and TMPDIR in a private directory. The whole module takes
over 2 minutes, so it needs an ops slot. The mutant runner runs each target's mutants against its own classes: a
login or fetch mutant against Login or Fetch, a connect mutant against Launcher, all with Generator. The generator's
mutants run every class.
