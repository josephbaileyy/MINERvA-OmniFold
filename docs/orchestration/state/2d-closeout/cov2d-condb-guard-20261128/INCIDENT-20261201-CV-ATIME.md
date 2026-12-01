# Incident 2026-12-01: a protected CV file's atime moved during an O_NOATIME read

This is cov2d's attribution record for one atime change on a cov2d-protected path. The director asked for it on
2026-12-01, under DECISION-20261130c. Any later cov2d snapshot, fence or check that sees this file's atime at
1796125705808655907 must treat it as this event, not as an unknown reader.

## The event

| field | value |
|---|---|
| file | `/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root` (sha256 43f8cc16…, IBUCOV-F's `$CV`) |
| protected | yes: equal to an entry of `cov2d_protected_paths` in `fd/rpd-reco/d2s0e1-20261127/production-config.ready.json` (blob 44e92534 at main 653c2194) |
| atime before | 1792770770214610703 = 2026-10-23T15:52:50.214611Z |
| atime after | 1796125705808655907 = 2026-12-01T11:48:25.808656Z |
| reader | tier3-design's IBUCOV-F stage connect, BINDING-2 M ac6d6257, login staging by `ibucov_f_remote.py` (sha256 38eb4099…) on a saul login node |
| open flags | `O_RDONLY\|O_NOATIME\|O_NOFOLLOW` (`ibucov_f_remote.py:34-37`). No EPERM was raised. |
| cov2d ack | `ACK-COV2D-IBUCOVFSTAGE2-20261201T114629Z` (guard rev 5, login36, CLEAR at 11:46:29Z) |
| connect window | 2026-12-01T11:47:0x to 11:48:30Z (tier3-design's END) |
| last earlier lstat | today's IBUCOV-F purge, 11:33:59 to 11:34:13Z: atime still 1792770770214610703 |
| receipt | tier3-design's commit 32ba5607 (branch `receipts/ibucovf-stage-20261201`), committed before reading: `stage-20261201T114703Z/stage-login.err` |

The helper's refusal line, verbatim:

```
REFUSED: /global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root atime moved (1792770770214610703 -> 1796125705808655907); /pscratch/sd/j/josephrb/ibucov-f-run1/stage/runEventLoopOmniFold_MEFHC.root removed
```

- The digest check runs before the atime check (`ibucov_f_remote.py:92-98`) and passed, so the whole file was read
  once.
- The helper removed the partial copy and stopped. The other 6 login sources and the 10 DTN laterals were not opened.
- The times were converted from nanoseconds by command.

## What it does to cov2d's evidence

- **Atime pre/post lists.** None of the 209 tracked files on main 653c2194 with `atime` in the path names this file.
  So no open cov2d atime window includes it, and no snapshot pair is broken.
- **Past receipts.** The receipts that record the old value 1792770770… stay true as records of their own time. On
  main 653c2194 these are EVW2D's `stat-sources-before/after`, `receipts-cov2d` control2a/staging/scoping/pseudo,
  ref-c2c1's stage and preconditions listings, and IBUCOV-F's 11-29 purge `stat.tsv`.
- **Checks from now on.** Any check that compares this file's atime with 1792770770214610703 must cite this record.
  The new baseline is 1796125705808655907.
- **IBUCOV-F's own gates.** tier3-design confirmed on 2026-12-01 that no IBUCOV-F gate compares a source atime against
  a stored one. `ibucov_f_decide.py` purge and quota use path, kind and size, and only print atime. The in-process
  before/after lstat in `stage` and `fetch` is the only atime gate, and it is what caught this move. A re-stage is not
  tripped by the new value.
- **Condition (b).** The guard did what it was built for. No guard family job was live (CLEAR at 11:46:29Z), and the
  only reader in the window is the acked connect, so the change is attributed and nothing is misattributed. What
  failed was one of the ack's own terms: O_NOATIME did not hold on this node and filesystem.

## What changes

- **Freeze (director, 2026-12-01).** No lane reads any of the 36 protected paths, from any node, by any method, until
  cov2d and the director rule.
- **Suspension (cov2d).** cov2d gives no ack for a read of a protected path that relies on O_NOATIME until that pair of
  node type and filesystem has been shown safe. Acks for connects that read no protected path are unaffected.
- **Diagnostic (cov2d, director's GO).** The O_NOATIME probe runs on probe files that cov2d creates, never on a
  protected path. It covers:
  - three node types: login, DTN and one compute job;
  - two filesystems: CFS and pscratch;
  - three code paths: the probe's own open, `ibucov_f_remote.py`'s copy routine, and EAVAIL139 Part 2's
    `read_noatime`;
  - each with a plain-read positive control.

  Its receipt will give each combination as SAFE, UNSAFE or INCONCLUSIVE. Bindings that read protected paths must
  cite a SAFE combination.

## Earlier reads of this file

- Guard README (rev 4 notes) and PTMC's 11-28 stage record one O_NOATIME DTN copy of this file. The atime stayed at
  2026-10-23. That value was over 24 h old at the time, so relatime would have updated it on a plain read.
- OOFVC's declaration (`OOFVC-DECLARATION.md:468`) describes one `dd iflag=noatime` read of it.
- IBUCOV-F's declaration (`IBUCOV-F-DECLARATION.md:297`) describes one O_NOATIME copy "as IBUB staged it".
- The probe's table will say which node types those reads used.
