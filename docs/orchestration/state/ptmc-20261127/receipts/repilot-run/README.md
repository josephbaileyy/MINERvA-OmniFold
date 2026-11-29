# PTMC re-pilot on NERSC: balance, retool, pilot, post-pilot (2026-11-29)

**Under** PTMC-BINDING-2 (`../../binding/PTMC-BINDING-2.md`, #1506, merge commit
`b216af901e52f4e38739b106dda83d55cf5f4dcf`).
- **Code:** M′ `337f84c5`.
- **Bound files:** `ptmc_remote.sh` `815b1034…` and `ptmc_launch.sh` `74e6111d…`.
- **The checkout:** every step ran from `~/ptmc-run-b2`, a clean checkout detached at `b216af90`, with 0 status lines
  before and after each step.
- **The cert:** valid from 2026-11-29T20:31:00 to 2026-11-30T20:32:17.

Each step had all four of these, in this order:
1. its own separate, unpiped cert check (`*/cert.txt`);
2. cov2d's fresh condition-(b) ack, under guard rev 2 (`36ca0da9…`), GUARD CLEAR;
3. the director's GO naming the step;
4. the end time reported to cov2d afterwards.

| # | step | ack | ran (UTC) | result |
|---|---|---|---|---|
| 0 | m3246 balance (`iris`, the 11-28 a0 method) | `ACK-COV2D-IRIS-20261129T203450Z` | 20:35:23–20:35:24 | m3246 project: 19834.3 of 20000.0 charged (165.7 left). m3246_g: 156335.0 of 180000.0 (`0-iris/iris-out.txt`) |
| 1 | `retool` | `ACK-COV2D-PTMCRETOOL-20261129T203559Z` | 20:36:39–20:37:07 | rc 0: `archived attempt 1 (job 62150363)`, the tool at M′, the deploy tree and the stage re-verified, the activation check passing (`1-retool/console.txt`) |
| 2 | `pilot` | `ACK-COV2D-PTMCPILOT-20261129T203803Z` | submit 20:38:44–20:39:09 | rc 0, the activation check passing, `pilot job 62251875` (`-N 2 -t 60`). sacct at 21:11:34Z: **COMPLETED 0:0**, 16:22, run 20:42:28–20:58:50 (`2-pilot/sacct-2111Z.txt`) |
| 3 | `post-pilot` | `ACK-COV2D-PTMCPOST-20261129T211216Z` | 21:12:53–21:13:18 | rc 0, **PROCEED** (`3-post-pilot/console.txt`) |

## The fix, on the real environment

The login-node activation check ran in `retool`, `pilot` and `post-pilot`, each with `rc=0`. The pilot's batch job
activated root_6_28 under the patched `pilot.sbatch` and ran all 8 units.
- So pilot attempt 1's failure no longer occurs on NERSC: `activate-binutils_linux-64.sh: line 68: ADDR2LINE: unbound
  variable` (`../pilot-diag/`).
- conda reported `CONDA_PREFIX=/global/homes/j/josephrb/.conda/envs/root_6_28`, as given, not resolved to
  `/global/u2`. The `readlink -f` comparison passes either way.

## The post-pilot decision (`3-post-pilot/console.txt`, verbatim there)

- **All 13 rules are true:** the job and every step COMPLETED, the files and pins receipts, all 8 units, C-NORM,
  C-FIX, C-MOVE-seed1, the C-SUPPORT table, the projection, the limit and the reservation.
- **C-SUPPORT:** 200 seeds, 0 failing seed-cells.
- **The timings:**

| quantity | value |
|---|---|
| t_R | 647 s (step `p_R_b1`) |
| o | 15 s = 982 − 967 (the longest step, `p_R_c`) |
| runtime | 6485 s |
| prior | 8 node-s (attempt 1: 4 s × 2 nodes, from sacct) |
| pilot | 1964 node-s |
| charged | 1972 node-s |
| projection | 34397 node-s = 9.555 node-h (≤ 11.5) |
| cap left | 43028 node-s |
| L | 143 min, from min(162, 43028 // 300), so the cap binds |
| reservation | 42900 node-s, within the cap left |

These were checked by hand against PTMC-DECLARATION §7. The 1.1× floor holds: 85800 ≥ 71335.

## The dry run before step 1 (`dry-run/`)

The bound launcher has no `--check-only` mode. Before any connect, `retool`'s local gates were run against a stub
`ssh` placed first on PATH, which was asserted before the run, so no connect was made.
- The stub received the expected options and the hop to login12 (`ssh-args.txt`).
- The bytes streamed on stdin hash to `815b1034…`, the bound remote (`ssh-stdin-sha256.txt`).
- A non-empty session directory and a non-login node each refused with rc 9.

## Next

The director's ruling: the replicas run on CPU m3246 as bound, at `-N 5 -t 143`, re-derived from fresh accounting
when they are submitted.
- **Their size:** about 9.0 node-h of runtime and 11.92 node-h reserved, within PTMC's committed 12.5.
- **Their order:** after IBUCOV-F's pilot cycle and COVFIX run 7, because cov2d gives no acks while a ptmc_ job is
  live.
- **What they need:** their own cert check, a fresh ack and the director's GO.

The `session-err.txt` files hold NERSC's login banner.
