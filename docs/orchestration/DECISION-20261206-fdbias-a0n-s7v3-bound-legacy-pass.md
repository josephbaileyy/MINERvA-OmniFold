# DECISION 2026-12-06: FDBIAS Amendment A §7 v3 (paired recompute) is bound, and A0-N legacy PASSES for all 11 truths

**Signed** by the director, 2026-12-06. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c, which makes this the director's;
- DECISION-20261203-fdbias-retained-set-r1 (R1: all 11 truths, conditional);
- DECISION-20261205-fdbias-package-v23-bound (adapters I, II and III);
- the FDBIAS record of 2026-12-06 (#1761), which made A0-N the open item.

## Why §7 changed

A0-N part 1 (record b43925c5) found 10 of 11 truths FAIL the old rule that every product of a truth carries the same
xtrue. The code shows why: each product's truth is built from a seed-chosen half of the MC
(`s5c_pseudo.split_key_for`, `half_mask`; `s5n_pseudo.true_xsec`). So cross-product agreement was a false premise.
- It came from the reads, and was checked only on synthetic fixtures.
- FD-F0 itself already graded each product against its own xtrue (`fd_f0_regrade.py:711-746`).

## What is bound

§7 v3, `AMENDMENT-A-S7-PAIRED-DRAFT-20261206.md` (sha256 38d655bc…), as merged by #1773 at
**M = 803348bbf9161d335a8f61bd6124037e8c6e3957**. Each product is checked against its own truth, recomputed from:
- the pinned inputs (`of_inputs_5d.npz` 07fccc1a…);
- its recorded seed and split key, tied to its file name and to FD-F0's seed block;
- its truth's committed ratio or hypothesis file;
- the recorded producer code, where every `*.py` digest must resolve to a git version.

The comparison uses §7's existing per-bin, support-mask, norm and 16-integral tolerances.
- Today's files are used, with `truthpath-diff-1` as the committed proof that the truth path is value-identical
  across the versions products used.
- closure_nuwro is replayed through `pvl_lib.closure_inputs` (the full MC, ratio 38e47eb6).
- Stated limits: the s5p_truths version is inferred; the main() wiring is outside the truth-path walk and can only
  make a product FAIL, never pass falsely.

**The job package at M:** connect-a0n-job.sh 04d0d8bd, a0n_job.py 2e3c3e75, the sbatch template e2cad89d,
readset-job.tsv 1e593747, recompute.py b1ec73b4 and replay.json 41f0095e.

## Evidence

- **Reads.** codex-school2 r1 and r2, both NOT READY, every point fixed. The director's closure review of v3
  (90d49744..888621c4) stands in for a third read, under the stop rule.
- **Tests.** recompute: 22 tests, 32/32 mutants. Job: 33 tests, connect 25, mutants 28/28. Local real-schema tests
  reproduce producer products bitwise and catch planted bump, seed, r and split-key errors.
- **The run.** Job 62751622 (fdb_a0n, debug, 1 node), COMPLETED 0:0 in 143 s; fetch receipts in #1776 (merge
  4411fb28).
  - **RESULT ok: 201/201 products PASS across all 11 truths, with zero residual**: max failing bins 0, mask
    mismatches 0, worst ratio to tolerance 0.0.
  - The canary phase was all PASS. The staged inputs were read O_NOATIME. closure_nuwro's atime was unchanged
    (strict-A). Only the 4 declared fine-ρ atimes moved.
- **Preservation.** The original inputs have HPSS copies (xcov and gencmp-e2 files.sha256). Every product and fine-ρ
  path is in the 11-11 retention archive.

## What this does and does not do

- It discharges A0-N for the LEGACY pass of R1.
- It does NOT release FDBIAS. The release still needs:
  - the 139.57 inputs aligned;
  - the partition and slot manifest;
  - a production A0-N on 139.57 products;
  - the director's written release (rev 2 §10).
  Those wait on EAVAIL139's v2 products.
- A7_mnvtune's r ≡ 1 (its null has numerator equal to denominator) is recorded for the package.

Binding authorizes nothing by itself.

## Disclosure rule

cov2d's condition 3 applies.
