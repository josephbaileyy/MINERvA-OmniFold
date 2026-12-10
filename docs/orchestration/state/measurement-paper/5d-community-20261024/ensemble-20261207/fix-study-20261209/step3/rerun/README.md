# Fix study step (iii): the ONE rerun of PILOT-FB-S

**By:** the limitation-resolver lane. It authorizes no compute: each connect in `RERUN-PLAN.txt` needs cov2d's
FENCE CLEAR and the compute-director's GO.

## Why

Job 62947303 read **INCOMPLETE** (`../run/receipts/fetch-62947303/`). Round 1 passed every gate, but its wall time,
976 s, tripped the bound runner's projection stop, 3 × w1 > 2,900 s, by 31 s. Prep had already used 609 s of the
3,000 s limit.

## The compute-director's ruling, 2026-12-10 (recorded here as it ruled)

1. **One rerun**, with a derived runner:
   - a fresh root, `pfbs-20261210`; the deploy and stage are reused;
   - `--time 1:15:00`;
   - the projection limit is 3 × w1 ≤ TL − prep − 300 s.
   - **Nothing else changes.** The allowlisted-diff test and a mutant per changed rule check this.
2. **The witness:** the rerun's prep edges and round-1 products must equal 62947303's byte for byte (A0R, the
   E1/E2/E3 bases, E1 j1–4). Where bytes legitimately differ, they are compared by the Q2 rule: arrays bitwise, and
   meta minus a closed list. A mismatch is a STOP. This shows the rerun is a pure repeat, not a second draw, since S3
   has already been computed.
3. **The cap:** step (iii)'s cap is raised from 0.9 to **1.4 node-h**, debited from step (iv)'s 12.

## The files

- `nd-unfolding/sbatch_pfb_s_rerun.sh`: derived from the bound `sbatch_pfb_s.sh` (sha256 `fc135606…`) by
  `nd-unfolding/tests/pfb_s_rerun_derived.py`. The test rebuilds it and requires byte equality. The changed parent
  lines are 1 (a header), 8 (`--time`), 122 (the root), 126 (`JOBT0`, the job's start), 181–182 (the TimeLimit
  preflight) and 266–267 (the projection).
  - The TimeLimit preflight is now a literal `01:15:00`. The bound analyzer's `slurm-limit` hardcodes ≤ 0:50:00, so
    it cannot be used.
  - "prep" in the projection is everything before round 1: preflight, setup and G0. That is conservative.
  - The runner lives outside the deploy (`pfbs-20261210-runner/`). sbatch runs a spool copy, so `$D` stays the bound
    deploy at its pin, clean.
- `nd-unfolding/fb_pilot_s_rerun_read.py`:
  - `read` calls the bound analyzer's `analyze` with `root_declared` = the rerun root. The bound `main()` has no
    argument for it; the output is identical otherwise.
  - `witness` is the director's item 2. `VOLATILE` = slurm_job, slurm_step, seconds_load, seconds_unfold,
    gate_seconds. Sidecars and traces also drop `product_sha256`, because the npz bytes carry zip timestamps. Any
    other difference is listed and is a STOP, including a field that is not in the list but differs legitimately.
    The compute-director rules on those.
- `tests_laptop.txt`: 23 tests, rc 0.
- `mutation.txt`: 14/14 killed:
  - one mutant for each changed runner rule (time, root, TimeLimit, the projection's constant, margin and prep term,
    an extra changed line);
  - eight for the witness and the read.

## Price

- Expected: 609 + 3 × 977 ≈ 3,540 s on one exclusive node, about 1.0 node-h.
- Limit: 1.25 node-h at the 1:15:00 limit, under the 1.4 cap.
- Lane-hours so far: about 1.5.
