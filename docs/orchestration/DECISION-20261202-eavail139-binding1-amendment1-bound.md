# DECISION 2026-12-02: EAVAIL139 binding 1, amendment 1 is bound, and the submit's M is named

**Signed** by the director, 2026-12-02 at about 18:25Z. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- `EAVAIL139-BINDING-1.md`, sha256 `7f62c8c885face428f0548a3f59c9e890593381717c94beeb40aa96cb7f741c3`, bound at M
  `bc4d70236e2acc74b40f4cc7eeca6d367c754b33`.
- The refused submit of 2026-12-02 at 15:31:56Z-15:32:13Z, rc 3, "REFUSED: an unfilled placeholder in the job
  script". Its receipts are in PR #1638.

## What is bound

`EAVAIL139-BINDING-1-AMENDMENT-1.md`, sha256 `54c55c1b8ab27c3c961bc978d881df02b48483370e44c4eb0be92a72eb4d7f6f`. It
changes only binding 1's pin table (§2):

| file | bound | amended |
|---|---|---|
| `eavail139_b1_connect.sh` | `3196cfd8…` | `6d834f11e9f734c5d8f4376bb5d6c375096be97df8e1bab33b04f86c92257015` |
| `fill_connect.py` (new) | — | `89559149eb03a98ca41bd6254fa2543db77a5fc21eb9376294512bf0ba3b660a` |
| `test_eavail139_b1_job.py` | `bc19ff66…` | `1872dfce…` |
| `mutants_eavail139_b1.py` | `304dede6…` | `85871ae0…` |

The amendment file keeps its DRAFT header, so its sha stays stable. This record is the binding.

**Reviews:**
- **The director's review of PR #1643 at `2970d3a5`.** The connect.sh diff from `bc4d7023` is line 122 only. Every pin
  re-hashed. The bound record is unedited.
- **cov2d's re-check (PASS).** It confirmed the one-hunk diff, the unchanged pins and the fence. It also ran the
  head's runtime fill on the real template itself: "no placeholder left".
- **The fix's own evidence.** Harness 55 passed, mutants 54/54 killed. Receipts are in `binding1/receipts/fix-20261202/`.

## The submit's M

**M = `70b63bc6b0864a6f66fcde61ffcfa506032920e3`.** It is PR #1643's pushed head, a merge of `2970d3a5` with main
`9ea5e4c5`. The director read the sha from `origin/fix/eav139-b1-connect-placeholders` and checked these files at M
from git objects (sha256 prefixes):
- connect.sh `6d834f11`, fill_connect.py `89559149`;
- AMENDMENT-1 `54c55c1b`, BINDING-1 `7f62c8c8`;
- job `9a73b85e`, config `da7ed231`, list `8573f1f7`, sbatch template `7a5e9c04`;
- `nd-unfolding/eavail139_patch.py` `52a5eda1`.

Main `9ea5e4c5` is an ancestor of M. Against main, M adds only #1643's own files (amendment, connect.sh,
fill_connect.py, the test and mutants files, and `receipts/fix-20261202/`) plus MANIFEST rows.

**Why M is not on main:** GitHub Actions had a major outage on 2026-12-02 (githubstatus.com: "Actions major_outage";
no record-checks run started after 16:49Z). So #1643 cannot pass hosted CI today.
- M passed the full local gate instead: ci_local.sh at M, "steps 46 fail=0", rc 0, checkout clean (ibu-chi, 18:06Z).
- #1643 still merges to main when hosted CI recovers, at the same head. If hosted CI then fails at M, the director
  records it against this run before any use of its results.

## Conditions for the submit

- A detached worktree at M, built with `new_wt.sh` (HEAD == M checked).
- The connect's own `--check-only` passes at M first. If any gate requires M to be on `origin/main`, the connect
  refuses (fail closed), and the submit waits for #1643's merge. M is not changed by hand to get around it.
- A fresh cov2d ack, after cov2d re-verifies at M.
- The director's GO.
- caffeinate, AC power, ServerAlive.
- The JobID is sent verbatim to cov2d and the director.

Binding authorizes nothing by itself.
