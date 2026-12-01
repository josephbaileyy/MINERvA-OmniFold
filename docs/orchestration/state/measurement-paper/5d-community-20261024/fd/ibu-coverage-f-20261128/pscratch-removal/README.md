# The pscratch removal (IRREVERSIBLE on scratch; CFS is only read)

**Why.** IBUCOV-F's stage stopped at the pscratch quota gate on 2026-11-29: 92.3 % after staging, against a limit of
90 % (`../receipts/connects-20261129/`). Joseph authorized freeing unused scratch on 2026-11-27, and approved this set:
- A = `nd-unfolding/active_universe_5d/standard/merged`;
- `pet-final-design-20260925`;
- `pet-improvement-20260922`.

The read-only manifest job (`../pscratch-manifest/`) found all three ELIGIBLE, with 0 problems, on 2026-11-30
(`../pscratch-manifest/receipts/fetch-20261130T200328Z/`). This package removes exactly what that manifest verified,
0.844 TiB in all, after re-measuring each file and its CFS copy immediately before the unlink.

**The director's rulings (2026-11-30).**
1. One xfer batch job. The manifest took 2.29 h, under the 10 h threshold for one job per item. The re-hash of both
   sides just before each unlink is the second measurement.
2. An item's root directory is removed only if it ends up empty, last, by `unlinkat(AT_REMOVEDIR)` from its parent's
   descriptor.
3. Nothing outside the list is ever deleted. An unlisted entry is kept, along with its parents, and logged.
4. After a KEEP, the job goes on with the rest of the item. If more than 1 % of an item's files and links are KEEP,
   that item STOPs.
5. ABSENT is neither a removal nor an error, so a re-run (on its own GO) can finish an INCOMPLETE item. The fetch shows
   the union of the logs covering every key.
6. The CFS side is strictly read-only, opened with O_NOATIME. Every KEEP is reported to the director.

Two more:
- The job refuses unless the committed list's sha256 equals the pin and every item is ELIGIBLE in the fetched
  `summary.json`.
- Before the submit, the director sends Joseph a one-line FYI with the item list and sizes. Since
  DECISION-20261130c, data deletion is the director's call, so the FYI is not a hold.

**Binding:** `PSCRATCH-REMOVAL-BINDING.md`, M = `de6d541d` (the merge of #1580), with the T11 check, the authority and
the accepted open item.

## Files

| file | what |
|---|---|
| `build_removal_list.py` | builds the list, local. It runs on the fetched manifest `out/`, whose `SHA256SUMS` must hash to the committed receipt's. It writes `removal-list.tsv`, a deterministic `removal-list.tsv.gz`, and `removal-config.json`, which pins the list, its gzip and `summary.json` by sha256 |
| `removal-list.tsv.gz`, `removal-config.json` | the committed list (one line per scratch entry: item, kind, relative path, size, mtime_ns, sha256 or link target) and its config |
| `ibucovf_remove_job.py` | the job on NERSC (Python 3.6, standard library only) |
| `ibucovf_remove_check.py` | the local re-check of the fetched runs: per run, and the union over runs |
| `ibucovf_remove.template.sh`, `make_driver.py`, `ibucovf_remove.sh` | the driver (submit, fetch), rendered with five pins: the job, the checker, the config, the gzip and the manifest's `summary.json` |
| `test_ibucovf_remove.py` | the tests. The job's inputs are made by running the bound manifest job over fake trees and then the builder. The driver is run against a fake NERSC |
| `mutants_ibucovf_remove.py` | the mutants, applied to a copy, with the class-list guard |

## The job, per item

- **The roots.** It opens `src_dir` and `cfs_dir` from "/", one component at a time, with O_NOFOLLOW; a symlinked
  ancestor stops the item untouched. A missing scratch root makes every entry ABSENT.
- **Names.** Each directory is listed before anything in it is touched. A name holding a tab, newline, carriage return
  or backslash, which the TSV log cannot hold intact (the manifest job refuses them too), STOPs the item. The STOP
  carries a fixed reason, never the raw name.
- **Each listed entry**, walked by directory descriptor in byte order, directories after their contents. Only single
  names are passed to the OS.
  - **A regular file.** lstat it: it must be a regular file with the listed size and mtime_ns. Open it O_RDONLY |
    O_NOFOLLOW | O_NOATIME and sha256 it, with its identity checked at the open and again after the read. Then do the
    same for its CFS copy. Both digests must equal the list's, and a last lstat must show the scratch file unchanged;
    only then is it unlinked.
  - **A link.** lstat it: it must be a link whose target, and its CFS counterpart's target, equal the list's. The link
    itself is unlinked, and it is never followed.
  - **A directory.** It is removed only if it is empty after its listed contents. Anything unlisted inside it is logged
    UNLISTED, and is kept along with the directory and its parents. A directory whose CFS counterpart cannot be opened
    keeps everything below it.
- **The 1 % stop.** When KEEP exceeds 1 % of the item's files and links, the item STOPs. Every entry not yet decided is
  NOTREACHED, and nothing more is touched.
- **An error mid-walk.** An I/O error such as ESTALE also STOPs the item, with the reason "error: <type> <strerror>",
  and the job goes on to the next item. If the log itself cannot be written, the job stops. Either way
  `summary.json` and `SHA256SUMS` are still written. A short write is retried until the line is whole. If a write
  fails after part of a line is out, the log is torn: nothing more is written to it (no NOTREACHED, no STOP), the job
  stops, and the checker rejects the run (exit 7) because of the torn last line.
- **The item's root** is removed from its parent's descriptor, only if it is empty and is the directory that was
  walked (the same device and inode).
- **The log.** `out/removal.log`, created O_EXCL and fsync'd every 1000 lines, has one line per decision: UNLINK,
  ABSENT, KEEP, RMDIR, KEEPDIR, UNLISTED or NOTREACHED, then ROOT or STOP for each item. Then `summary.json` and
  `SHA256SUMS`.
- **Exit codes.** 0 when every item is COMPLETE; 8 when some item is INCOMPLETE or STOPPED; 7 on a refusal before any
  removal. The job script prints `JOB-RC <code>` and ends 0 for codes 0 and 8, so Slurm records COMPLETED 0:0 and the
  fetch saves the log either way. Any other code fails the job.

## The connects (each run: submit, then fetch; each on its own cov2d ack and director GO)

    IBUCOVF_LOG=… IBUCOVF_REMOVE_RUN=1 /bin/bash <M>/…/pscratch-removal/ibucovf_remove.sh submit OUT M
    IBUCOVF_LOG=… IBUCOVF_REMOVE_RUN=1 /bin/bash <M>/…/pscratch-removal/ibucovf_remove.sh fetch JOBID OUT M

- **Submit.**
  1. Local gates, all before any connect:
     - the five pins, plus IBUCOV-F's decide and jobs;
     - a clean checkout at M, on origin/main;
     - the config's list, gzip and summary digests;
     - the cert, with at least 2 h left.
  2. The fence.
  3. The canonical-path check of every item's two directories and the namespace's parent.
  4. `sbatch --test-only`.
  5. A new namespace, `/pscratch/sd/j/josephrb/ibucovf-removal-r<RUN>`, which must not exist.
  6. The five uploads, re-hashed remotely.
  7. `sbatch --parsable`, logged as `JOBID 86400 ibucovf_remove`.
- **Fetch.** Only after the job is terminal: there is no status mode, so a RUNNING job refuses with exit 7.
  1. One sacct row: COMPLETED 0:0, xfer, m3246.
  2. The job's stdout and stderr, its RESULT line, and exactly one `JOB-RC 0` or `JOB-RC 8` line.
  3. A tar of `out/`, with no symlinks.
  4. `ibucovf_remove_check.py` over this run and every earlier run named in `IBUCOVF_REMOVE_PRIOR`.
  Exit 0 when every item is COMPLETE over the runs; 8 when they agree and some item is not.

Over the runs, a key is gone when one run removed it (UNLINK or RMDIR, at most once) or found it ABSENT. Once removed,
it may only be ABSENT later. The root is gone on a ROOT line saying RMDIR or ABSENT; a STOP line never counts.

One submit at a time: the submit takes an atomic local lock, `ibucovf-remove-submit.lock`, a directory beside
`IBUCOVF_LOG`. It holds the lock from the fence's squeue snapshot to the logged job id, and refuses while any
`ibucovf_remove` job is queued or running. A refusal before `sbatch` releases the lock. After `sbatch` was attempted,
the lock stays, because the job may exist. A held lock refuses every later submit until someone checks squeue and
sacct and removes it by hand.

The driver refuses a configured path, or an `IBUCOVF_REMOVE_PRIOR` path, outside `[A-Za-z0-9._/-]`, since the remote
loop splits on spaces. A lost `sbatch --parsable` reply refuses with the instruction to check squeue and sacct and
not resubmit, because the job may exist.

The job is named `ibucovf_remove`, an `ibucovf_` family name, and is not in the closed name set of cov2d's guard rev 4.
The director ruled out a new exemption on 2026-11-30: a 2–3 h job does not justify a guard change. Instead, the job runs
in a quiet window that the director picks once the package is approved, when nothing else needs cov2d's acks; the ack
request says so, so that cov2d can plan around it. The fetch comes only after cov2d's guard shows the job terminal.

**The items and sizes** (for the director's one-line notice to Joseph before the submit), from the fetched manifest:

| item | scratch directory | files | links | dirs | bytes |
|---|---|---|---|---|---|
| pet-final-design-20260925 | `/pscratch/sd/j/josephrb/pet-final-design-20260925` | 338,284 | 62 | 28,763 | 348,916,031,687 |
| pet-improvement-20260922 | `/pscratch/sd/j/josephrb/pet-improvement-20260922` | 131,248 | 44 | 13,815 | 40,457,232,097 |
| active_universe_5d_standard_merged | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/active_universe_5d/standard/merged` | 20 | 0 | 0 | 538,449,139,091 |
| **total** | | 469,552 | 106 | 42,578 | 927,822,402,875 (0.844 TiB) |

## Evidence

- `receipts/tests.txt`: the suite on the final sources, 107 tests, OK (Builder, Job, Check, Driver).
- `receipts/mutation.txt`: mutation run 5 on the final sources. 91 of 91 mutants killed, 3 at a time; every source
  re-hashed after the run, unchanged.
- Superseded mutation runs:
  - run 1: 46/60. Each of its 14 survivors was a check whose test another check also caught, and each test now
    isolates its check.
  - run 3: 75/79. The new kept-path rules also caught 4 tests' tampered logs, which were then re-isolated.
  - run 4: 86/86, before read 4's fixes.
  - Not kept: run 2, stopped with `kill -INT` once read 2 meant source changes (38/38 killed by then); and a first
    attempt at run 5, which died on ENOSPC (a full shared disk) at its first copy.
- `reads/grok-{1,2,3,4}-20261130/`: four Grok reads, each from a directory of copied inputs, none with a BLOCKER.
  Every MAJOR is fixed, with a test and a mutant:
  - **read 1, 4 MAJORs:**
    - an error mid-walk left keys unlogged;
    - short log writes were not handled;
    - raw unlisted names went into the log;
    - the fetch refused the job's own exit 8.
  - **read 2, 3 MAJORs:**
    - a root fstat error skipped NOTREACHED;
    - an fsync error gave a key a second line;
    - a missing ancestor was read as a removed item.
  - **read 3, 3 MAJORs:**
    - the missing-root loop and the ROOT line were logged outside the handler;
    - a torn line could be followed by another;
    - the checker accepted ABSENT roots or directories with actions below them.
  - **read 4, 2 MAJORs:**
    - an fsync error inside the NOTREACHED recovery dropped the rest;
    - two submits could race past the squeue check.

**Open item, for the director's review.** Read 4 was the review cap (the director, 2026-12-01). Its two MAJORs, and
its MINORs, are fixed and verified by tests and mutants only; no fifth read checked them.

## Known limits

- Between a file's last identity check and its unlink there is a window. A writer that replaces the file inside it would
  have its new file removed. Nothing writes these trees: both the scratch copies and the CFS copies are closed
  preservations.
- If a log write fails before any byte of a file's UNLINK line is written, that key is logged NOTREACHED although it
  is gone. (A write that fails after some bytes tears the log instead; see above.) The checker accepts that line (the run is not COMPLETE, exit 8), and a re-run logs the key ABSENT. A key
  whose line was fully written is never logged a second time: it counts as logged before the periodic fsync.
- CFS symlinks are read with `readlink` on the name. Linux's O_PATH ignores O_NOATIME, so these 106 link inodes are the
  one CFS operation that may update an atime (relatime permitting). No cov2d atime list names them. The manifest job
  read them the same way.
- Some checks are defense in depth, and no single mutant can show them, because another check catches the same case:
  - the lstat type check before a directory is opened (the open's O_NOFOLLOW also refuses a link);
  - the template's gzip pin, besides the config's own gzip digest check;
  - the summary pin, besides the config's own summary digest check.
- The fake NERSC sets O_NOATIME to 0 (macOS has none). The test that the job passes it uses a spare flag bit.
