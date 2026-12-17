# DECISION 2026-12-17: S3 gate (b), the held-out-tune replicas: in this campaign, and A2's coinciding seeds accepted

Decided by the director (DIR-RULING-S3-GATEB-20261217, 2026-12-17). Drafted by tier3-design at the director's
request, for the director's review. Operational and design scope was delegated by Joseph on 2026-11-30 (c).

## Context

- **S3** is the 16-cell generator-prediction rows for the GENIE v3 tunes AR23 and G18
  (`state/measurement-paper/5d-community-20261024/fd/s3-tunes16-20261217/README.md`). Its step 4, the join with data
  values, stays CLOSED until gates (a) and (b) are committed (DIR-RULING-S3-ROWS-OWNER-20261217).
- **Gate (b)** requires the held-out-tune replicas (2 × 2,000 statistical replicas at G18 and AR23) to be bound
  before anyone sees an S3 row next to data. So S3 cannot shape that choice.
- **What was already bound.** LL5D amendment A2 rev 4.2 (2,000 statistical replicas per held-out tune) was bound in
  `DECISION-20261209b-director-binds-ll5d-a2-a3.md`, item 1, at
  `state/measurement-paper/5d-community-20261024/LL5D-AMENDMENT-A2-STAT2000.md`, sha256
  `03eb10688fc83b86b75f6c9bc7d0a3822e48d34e23e4d5fd2ae7a1f6627afbca`. On 2026-12-17 the file still had that sha256.
  - A2's mechanism changes no byte of `nd-unfolding/ll5d_b.py` (A2 §2).
  - The ensemble wrapper `nd-unfolding/ensemble/ens_ll5d_b.py` (`a2_plan`, `a2_override`) sets
    `ll5d_b.STAT_REPLICAS` to ids 1..2,000 only for a `stat` call at `g18` or `ar23`, and restores it afterwards.
  - No ll5d_b diff is made and no in-flight launch package is re-pinned.
- **Left open by A2 and by ENSEMBLE**, each with a written default, with no ruling recorded before today:
  - the ENSEMBLE row on whether these replicas are in this campaign;
  - A2 §6 item 2, the coinciding seeds.
  This record rules both.

## The decision

1. **The held-out-tune replicas, 2 × 2,000, are in this campaign: YES, `union_xsec` only, with no truth operand.**
   - This is the row's own default:
     `state/measurement-paper/5d-community-20261024/ensemble-20261207/ENSEMBLE-DECLARATION.md:792`, "the held-out-tune
     replicas, 2 × 2,000, in this campaign | director | yes, `union_xsec` only (no truth operand)".
   - Cited at that file's sha256 `f6b5137e2da9f0faa073bb1df77194ab6b71976c5bfe91f69e7e24dacbdb9fab` (revision 4.8,
     last changed by `0d09795e747880b4c301ffc745bcef552d1c0c24`).
   - The `stat` role writes `xsec_flat` only (`nd-unfolding/ll5d_b.py:253-260`), and `stat` is not in
     `ens_ll5d_b.XTRUE_ROLES`. So each replica's side file holds `union_xsec` and no `union_xtrue`.
2. **A2 §6 item 2, the coinciding seeds above id 50: ACCEPTED as is.**
   - There is no disjoint jitter offset, and no revision of A2 or of ENSEMBLE.
   - The bound is A2's own, at `state/measurement-paper/5d-community-20261024/LL5D-AMENDMENT-A2-STAT2000.md:181-186`:
     > For a sample covariance (ddof 1) of N replicas with P such pairs, the expected value of each element changes by
     > at most 2P / (N (N − 1)) times the product of the two standard deviations. With P = 1,900 and N = 2,000 that
     > is 3,800 / 3,998,000 = 9.505 × 10⁻⁴, for any ρ. This holds for replicas that are identically distributed given
     > the tune's one Poisson realization. It bounds the mean of C_stat only, not its full distribution.
   - A2's own recommendation (`:263`) is to accept them.

## The evidence

- **The test.** `nd-unfolding/tests/test_a2_real_writer.py`, unchanged since `8312c0a150feb8d4dd168acee522f91cc9e1f15f`
  (first version `946cdae4d4fe688e2f89c26192f20e5d878c5096`; the second adds limitation-resolver's owner-read
  checks (a)–(d)). It tests the wrapper's override against the real writer, with only the estimator stood in:
  - ids 51 and 2,000 reach the estimator at both tunes, with `stat_seed`, `bootstrap_seed` = b and `jitter_seed` =
    100 + b;
  - the written product's members are exactly `xsec_flat` and `meta`;
  - id 2,001 is refused inside the override, and ids 51 and 2,000 are refused outside it;
  - `ll5d_b.STAT_REPLICAS` is restored, by identity and by value, after success, a refusal and a crash;
  - non-stat roles are unchanged;
  - `run_unfold` calls none of `items`, `remade` or `products_digest`;
  - `ll5d_b.py` is byte-equal to its bound sha256.
  14 tests, OK.
- **The mutant record:** `state/measurement-paper/5d-community-20261024/ll5d-a2-real-writer-20261217/mutants-20261217T190134Z/`.
  - It ran at head `e2507ad00682ad8bbc70a31790126baaee049253` under an ops GO (FC2), 19:01:34–19:01:55Z.
  - The baseline passed, and 15 of 15 mutants were KILLED. The mutants cover `a2_plan`, `a2_override` and the
    writer's stat path.
  - Attempt 1, at `8312c0a1`, stopped at its baseline before any mutant ran. Its copy lacked imported code. The record
    is kept beside the good run.
- **limitation-resolver's owner read** of the test, booked for 2026-12-19, 10:00–16:00Z (OWNER-READ-PENDING).

## When gate (b) closes

Gate (b) closes when all three are committed: this record, the mutant record and limitation-resolver's owner read.
Then S3's step 4 may open, with its owner decided at that time (DIR-RULING-S3-ROWS-OWNER-20261217). The ceiling is
2026-12-19T18:00Z.

## What this does not do

- It authorizes no run, NERSC contact or grading.
- The two launch conditions of DECISION-20261209b item 3 still hold for any `ll5d_b` production work: the exact
  member set in `rerun_check_dir`, and the verdict coming only from `verify-verdict`.
- It changes no reported number and no bound file.
