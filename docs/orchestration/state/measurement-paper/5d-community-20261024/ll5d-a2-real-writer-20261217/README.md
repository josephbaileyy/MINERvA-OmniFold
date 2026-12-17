# S3 gate (b): A2's stat-id override tested against the real writer, with mutants

**Owner:** tier3-design. **Rulings:** DIR-RULING-S3-GATEB-20261217 and `../../../../DECISION-20261217-director-s3-gate-b.md`.
**Status (2026-12-17):** limitation-resolver's owner read CLEARED it, after one delta read. `reads/lr-owner-read-1-20261217.txt`
found NOT YET at #2275 (1 MAJOR, 2 MINOR). r2 fixes all three, and `reads/lr-delta-read-2-20261217.txt` CLEARED r2 at
`b7b59ca2`, with one NIT, now fixed. The r2 record has 20 tests and 17/17 behavioural mutant kills. Gate (b)'s three parts are
DECISION-20261217, this mutant record and the owner read.

## What this is

- **What A2 does.** LL5D amendment A2 rev 4.2 (bound, DECISION-20261209b) lets `nd-unfolding/ll5d_b.py` make stat
  replica ids 51..2,000 at G18 and AR23 without changing a byte of it. The ensemble wrapper
  `nd-unfolding/ensemble/ens_ll5d_b.py` (`a2_plan`, `a2_override`) sets `ll5d_b.STAT_REPLICAS` to 1..2,000 for one
  stat call only, then restores it.
- **What was tested before.** `nd-unfolding/tests/test_ens_ll5d_b.py` tested that override with a stand-in writer.
- **What this adds.** `nd-unfolding/tests/test_a2_real_writer.py` tests it with the real writer. Only the estimator is
  a stand-in.

## Files

| file | what |
|---|---|
| `nd-unfolding/tests/test_a2_real_writer.py` | 20 tests (r2): the wrapper's own entry point `ens_ll5d_b.run` with the real writer (WrapperEntry: ids 51 and 2,000, the ExitStack order, a swallowed crash, 2,001, a missing reference argv, the record's `a2` and `stat_replicas_after`); a data-truth stat call at the writer and through the wrapper; and, from r1, the override's scope at both tunes, restoration by identity and value, no truth operand on the written product, the real modules unpatched, `ll5d_b.py` at its bound sha256 |
| `mutants_a2_real_writer.py` (here) | 17 one-replacement mutants (r2 adds M16, the ExitStack order in `cap.call_writer`, and M17, the override not passed to it) of `a2_plan`, `a2_override`, `call_writer` and the writer's stat path; a kill counts only when a test other than the bound-sha256 pin fails, and each mutant's failing test ids are recorded; in one `git archive` copy of every tracked `.py` at HEAD |
| `mutants-20261217T191523Z/` (here) | **the r2 record:** at head `9cd8f3f95c8cc768c136a6d8925402d544c1fe8e`, baseline OK, **17/17 KILLED, each by at least one behavioural test** (failing test ids per mutant in `mutants.json`), 19:15:23–19:15:54Z (ops GO) |
| `mutants-20261217T190134Z/` (here) | the r1 record: at head `e2507ad00682ad8bbc70a31790126baaee049253`, baseline OK, **15/15 KILLED**, 19:01:34–19:01:55Z (ops FC2 GO). `mutants.json` holds each mutant's verdict and test tail; `run.txt` is the console log with START and END |
| `mutants-20261217T185641Z/` (here) | attempt 1 at `8312c0a150feb8d4dd168acee522f91cc9e1f15f`: a **baseline STOP** (rc 1, 0/15 run). The copy held only `nd-unfolding/`, and the chain imports code outside it. Fixed in `8503753e` and `e2507ad0`, which change only the runner |

## Commands

The fleet python, from the checkout root, with a clean tree:

    PYTHONPATH= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 nice -n 19 python3 -B nd-unfolding/tests/test_a2_real_writer.py
    PYTHONPATH= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 nice -n 19 python3 -B \
      docs/orchestration/state/measurement-paper/5d-community-20261024/ll5d-a2-real-writer-20261217/mutants_a2_real_writer.py \
      --repo . --out <new scratch dir>

## Limits

- `stat_meta_checks`' negative cases are tested in `test_ens_ll5d_b.py`, not here.
- The estimator is a stand-in (`test_ll5d_b.fake_unfold`), so this measures the plumbing and the scope of the
  override, not an unfold.
- Through `ens_ll5d_b.run`, the stand-in estimator never calls `s5c_unfold`, so the union capture refuses just after
  the writer's product write and the run ends in the wrapper's STOP by design. The side-file PASS path is tested with
  a stand-in writer in `test_ens_ll5d_b.py`. The real estimator needs ROOT, which the fleet host lacks.
- WrapperEntry builds `mods` with `load_modules`' identity checks, not by calling it. Its git and origin checks refuse
  an edited tree and the mutant copy; they are tested in `test_code_guard.py`.
