# cov2d condition-(b) guard, rev 2 (cov2d, 2026-11-29)

Condition (b) applies to cov2d's own atime snapshots. Each one refuses while another lane's job that reads cov2d's
protected paths is queued or running, because a snapshot taken then would misattribute that job's reads. The
condition started with RDX (2026-11-12). The geanttw P0 binding (2026-11-26) carried it forward and states that it is
"enforced on cov2d's side".

Until now the condition lived as an inline `squeue` line in each connect script, and those lines named only rsn_,
e96data and rdx_. Later families were never added: geanttw_, oofvc_, ptmc_, precharge_c, ibuchi_, covfix_ and
center2d. The director asked on 2026-11-28 for all of them to go into code before any cov2d snapshot or fence connect.
That request came before the geanttw P2–P3 GO and before B3 run 6.

**Rev 2 (2026-11-29)** adds one family, `ibucovf` (IBUCOV-F, binding package #1486). The director asked for it
before any (F) connect. Nothing else in the guard changed. Rev 1 was guard sha256
b09d04cbcab3a64bd37e1143cf3de6916ab11f132a3f9dd58c287f85bafa03ef, merged at main 0dcef9a4 (#1465).

## Files

| file | role |
|---|---|
| `cov2d_condb_guard.sh` | The guard. It reads sacct only and fails closed. `GUARD CLEAR` means exit 0; anything else is `GUARD REFUSED` with exit 3. |
| `test_cov2d_condb_guard.sh` | A stub test. sacct, date, id, hostname and squeue are shims, and squeue must never be called. It runs 108 checks. |
| `mutate_cov2d_condb_guard.py` | The mutation driver. It makes 42 exact-string mutants of a temporary copy and leaves the guard itself untouched. |
| `test_cov2d_condb_guard.out.txt`, `mutants.txt` | The receipts: one run each, with the file shas in the header. The test gives ALL PASS (exit 0), and 42 of 42 mutants are killed. |

## What it checks

- **Families.** These job-name prefixes are matched case-insensitively at the start of JobName:
  `rdx geanttw oofvc ptmc precharge ibuchi covfix center2d ibucovf`.
  - They are written without the trailing `_` or `_c`, so a variant spelling refuses rather than slips through.
  - The test uses the job names the lanes' scripts on main actually submit: geanttw_p2_c2pre, geanttw_p3_slim,
    oofvc_units, oofvc_dump, ptmc_reps, ptmc_pilot, precharge_c, ibuchi_t1/rb/evl/ana and covfix_, plus rdx_s1_1A.
    No center2d Slurm job exists on main, so center2d_v2 stands in for one. For ibucovf the test uses the names in
    #1486's tests (head 60beb895): ibucovf_pilot, ibucovf_G18_1 and ibucovf_G18_2.
  - A new family is added on the single `FAMILIES=`
    line, as rev 2 added ibucovf. The test pins that line, so the test changes with it. The new sha goes to the director before the guard
    runs.
- **sacct rows.** The parsing is `cov2d_fence.sh` rev 3's (`../cov2d-fence-20261122/`, sha256
  7e81a721476da987a0e1262ab2054132bd8440cd49b0dc7a5c4f01d50a310738), with only the family match changed.
  - sacct must exit 0, and every line it writes must be a well-formed `JobID|JobName|State` row with a numeric
    JobID. Its stdout and stderr are merged, so an error it prints while exiting 0 refuses.
  - Every family row must be in a terminal state. The first word of State is checked against a closed set:
    BOOT_FAIL CANCELLED COMPLETED DEADLINE FAILED NODE_FAIL OUT_OF_MEMORY PREEMPTED TIMEOUT.
- **The window.** It is 14 days, which Perlmutter accepts and which covers the 48 h MaxWall.
- **The /dev/shm self-copy.** This rule is the same as the fence's.

## How cov2d uses it

- A cov2d atime-snapshot or fence connect runs the guard on the login node immediately before the snapshot and again
  immediately after it.
- The snapshot counts only if both runs print `GUARD CLEAR`. If either refuses, the snapshot is void, and the connect
  stops before reading anything it would attribute.
- The guard adds to the per-connect fences; it does not replace them. `cov2d_fence.sh` (run before other lanes'
  connects) is unchanged.

## Known gaps

- **Held jobs.** sacct's default listing omits a pending job with no EligibleTime (`sbatch --hold`, `scontrol hold`,
  array tasks held by a `%limit`), and it can lag slurmdbd briefly.
  - Running the guard after the snapshot as well as before narrows this window.
  - The director's GO for each family names its window, and that covers the rest.
<!-- absence-ok: states which awk this lane's own receipts ran under, not a claim that a result does not exist -->
- **awk on Perlmutter is untested.** The receipts ran with macOS awk (version 20200816). Perlmutter's awk is gawk. The
  awk text is rev 3's, which has run on Perlmutter, plus one POSIX change: `tolower($2) ~ fam`, with `fam` passed by
  `-v`.
  - The first live run prints `matching rows: N`. Check that line against sacct by hand before relying on a CLEAR.
