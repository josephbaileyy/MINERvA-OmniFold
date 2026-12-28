# Step (iv) T1, erratum 6: the run jobs on gpu_regular, TL 0:45, one row per lane

**By:** the limitation-resolver lane, 2026-12-20. **Ruled:** DIR-RULING-T1-SHAPE-1220 (option (ii)). **Path:**
DIR-RULING-T1-PATH-1220: T1 binds to main's bytes on T0's parent `sbatch_fs4_t0.sh` sha256 `b5db39b9…`. #2230 does
not enter this path. This erratum authorizes no compute; the compute-director GOs each submit.

## Why

T1 as built runs every mode on debug, TL 0:30, one row per lane. The budget for a row is TL 1800 s less `RESERVE_S`
300 (`sbatch_fs4_t1.sh:59`), so 1500 s. T0 FULL 63514793 measured the following (`t0-readout-20261217/first-results-full-63514793.txt`, run block):

| quantity | measured |
|---|---|
| rows | 101 |
| mean row | 909 s |
| maximum row (node-7) | 1319.6 s |
| job start to first lane start | 43 s |
| last lane end to job end | 10 s |
| T0 smoke 63392854, slowest unfold | 1364 s (DIR-RULING-T0-FULL-SHAPE-1218) |

A T1 row would need 1373–1417 s, a headroom of only 83–127 s (5.5–8.5%). T1 has 202 rows against the 101 measured,
and each T1 row adds a member-set install and a product write, which are not measured. A row over about 1447 s is a
Slurm kill. The kill fails an 8-node job and breaks the afterok chain, and then this erratum would be needed anyway.
<!-- absence-ok: scoping statement: T0's rows have no member-set install, so T0's records cannot time it; not a claim that a T1 measurement does not exist -->

## The change

1. **Run modes only** (`run 0..3`, `run fallback`): QOS `regular` (GPU QOS `gpu_regular`), TimeLimit `00:45:00`,
   still one row per lane (8 rows per node, as the queue files already shard). They are literals in the runner, not
   GO arguments, so a run job refuses any other QOS or TimeLimit at readback. `RESERVE_S` stays 300.
2. **prep and readout are unchanged:** debug, 0:30. Prep rows are ≤ 609 s, and the readout has no lanes.
3. **Derivation class:** the changed lines are `qos-time-nodes` (E2's allowlist). No new class is created, and no
   T0-fix line is touched. The parent stays `b5db39b9`.
4. **Chain plan** (t1-code README, "The sbatch lines"): the run lines carry `--qos=regular --time=00:45:00`
   (constraint gpu, account m3246_g, as T0 FULL). The readback checks QOS gpu_regular and TimeLimit 00:45:00.
5. **The per-node cap (CAP_LEFT/nodes), to verify in the re-derive.** The plan passes 2.4 to an 8-node run job,
   which is 0.3 node-h (1080 s) per node. The gate charges a node's node-hours so far plus its shard's projected
   remainder against that (`sbatch_fs4_t1.sh:33-34,76`). One measured T0 row is 909–1320 s, so 0.3 looks tighter
   than the rows themselves, at 0:30 as well as at 0:45. **Proposed:** CAP 0.6 per node (≤ (2700 − 300)/3600 =
   0.667), which gives run 0–2 = 4.8, run 3 = 1.2 and fallback = 1.8. The readout's 0.3 is unchanged. tier3 should
   confirm the gate's charge unit before this number binds.

**Tests and mutants (tier3, in the re-derive):**
- run modes refuse debug, refuse 0:30 and refuse 1:10;
- prep and readout refuse regular;
- the derivation table's rows are re-classed;
- mutants: a run mode back to debug; a run mode accepting any TimeLimit; prep widened to regular.

## Price and wall clock (for the director)

**GPU node-h against T1's ceiling of 30 (E3):**
- **TimeLimit-bound sum**, which the charge guard enforces: prep 8 × 0.5 = 4.0, run 0–2 = 3 × 8 × 0.75 = 18.0,
  run 3 = 2 × 0.75 = 1.5, readout 0.5, so **24.0**.
- **Expected** at the measured 909 s per row: **about 12**.
- The fallback set (3 nodes × 0.75 + 0.5 = 2.75) is a later GO.

**Queue wait:**
- **Measured, on regular:** T0 FULL 63514793, 8 × gpu_regular, TL 1:10, waited about **11m10s** from submit to start.
  The submit was between 04:01:55Z and 04:02:03Z (`fs4-t0-fleet-20261214/receipts/full-20261220T040152Z/s.out.txt`:1,15,28),
  and the start was 04:13:13Z (cov2d status; the job's own `start=` line is 04:13:53Z). This is one sample, not a
  distribution.
- **Serial-chain estimate,** using that one sample as the wait for each regular job:
  - prep: debug wait + ≤ 0:11;
  - each run job: about 0:11 wait + about 0:17 run, so about 1:50 for the four;
  - readout: debug wait + ≤ 0:30;
  - **about 2.5–3 h from the first submit,** if regular's wait holds near 11 min. Each regular wait adds directly,
    because the chain is serial.
