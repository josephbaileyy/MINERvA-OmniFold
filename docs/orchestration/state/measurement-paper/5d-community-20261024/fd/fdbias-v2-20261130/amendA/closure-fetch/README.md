# FDBIAS Amendment A, R1 item 2: the closure_nuwro one-file fetch (draft for the director's sha review; NOT RUN)

**By** limitation-resolver, 2026-12-03. **Under** DECISION-20261203-fdbias-retained-set-r1 (R1, item 2) and the
director's requirements of 2026-12-03. A local search of git history and the disk found no copy of closure_nuwro's
ratio file. Its bytes exist only on pscratch.

**The target**, derived from the producer and checked against two records (harness case `target-derivation`):
`/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/nuwro.json`, sha256 `38e47eb6…`.
- **The producer.** `nd-unfolding/pv-ladder/sbatch_pvl_prep.sh:35` writes `$OUT/prep/ratios`, and `:40` makes
  prep-SHA256SUMS from `$OUT/prep`, whose line 25 is `38e47eb6…  ./ratios/L-5D-PV/nuwro.json`.
- **The records.** `FD-PRR-DECLARATION.md:583` and `fd/gencmp-e2/INPUTS.sha256:15` name the full path at that sha.
- **Protected paths.** The union of `cov2d_protected_paths` over every `production-config.ready.json` (36 entries at
  `7a3d508c`, 2026-12-04) has no equal, under or above hit for the target or for its four deepest ancestors
  (`pv-ladder-20261024` and below). `/pscratch`, `/pscratch/sd`, `/pscratch/sd/j` and `/pscratch/sd/j/josephrb` are
  each above 35 entries. The remote only lstats those directories and opens them as directory fds; it never lists or
  reads them. No protected path appears in the package's code. (This replaces an earlier line that said a 37-entry
  union had no hit at all.)
- **atime.** The file and its ancestors appear in `fd/receipts-ref-g1/atime/atime_groups.txt` and
  `stat-all-20261105T154245Z.txt`. ref-g1's snapshot covers it, which is why the read is O_NOATIME, guarded, and goes to
  cov2d for a ruling first.

| file | sha256 | what it does |
|---|---|---|
| `cnf-remote.py` | (see the commit message) | The remote, from package (a)'s walk. Every ancestor is lstat'ed and opened as a directory fd with no-follow, never listed. It lstats the target's GUARDED fields (atime, mtime, ctime in ns, size, ino, dev), opens it `O_RDONLY\|O_NOFOLLOW\|O_NOATIME\|O_NONBLOCK`, fstats it (still regular, same ino/dev), reads it whole (at most 64 MiB) and lstats it again. Any atime change is `ATIME-MOVED` (an incident) and any other change is `GUARD-CHANGED`; neither writes a data line. Then the sha256 must equal PIN, or it is `MISMATCH`, with no data line. Only then is the data written, base64 in lines of 76. Without `os.O_NOATIME` it refuses before opening. Nothing is written on NERSC. |
| `validate-cnf.py` | | The local validator, from (a)'s, with one gate (ssh rc 0 and empty stderr) before any raw byte is read. It recomputes ATIME-MOVED, GUARD-CHANGED and MISMATCH from the STAT and SHA lines, decodes the data, and checks its length and sha256 against PIN. Only on a VALID PASS does it write `OUT/nuwro.json` (O_EXCL, 0600). |
| `connect-cnf.sh` | | The connector, (a)'s, with P1–P6 unchanged. On INVALID, the quarantine also takes any nuwro.json. On a VALID PASS, SHA256SUMS lists nuwro.json. One session line: `CNF-EXIT …` or `CNF-REFUSED …`. |
| `harness-cnf.py` | | 104 cases on a fixture-pinned copy (PIN replaced by the fixture's sha, BOUND rebound; `fixture-rebind-scoped` proves that is all). |
| `mutants-cnf.py` | | 86 mutants, each to be killed by its named case. |
| `test_mutants_cnf_runner.py` | | 16 tests of the runner's verdicts (2026-12-04, after the fetch; round 2), with no harness run. |

**Runner rule, after the fetch** (the director, 2026-12-04): `mutants-cnf.py` (now `ea2e3439d3fb45ef980ccf8232726fc2100db82c10b8ef3cd01e973a54749018`) applies the round-2 rule of every runner: INVALID and stop (exit 3) on a full disk or exceeded quota anywhere in the harness's
output, an infrastructure or negative errno line in the harness's own stderr (by symbolic name; any other errno counts
nowhere), an unreconciled tally, free space below 2 GiB at any 0.5 s sample, the runner's own timeout, or an OSError while
preparing or running a mutant; it refuses to start below 30 GiB free. `test_mutants_cnf_runner.py` (`f1be974bb6c510673e89d5a3249d9405210157927b9521f3a9d1eac71a4d76a2`, 16 tests) tests it. The fetch's receipts below were made by the earlier runner, whose campaign had no infrastructure
error (no `[Errno` in either receipt); the fetch itself is done.

**Receipts** (`receipts/`), both at head `b7a8a55c`, run from a separate clean worktree under nice 10 with threads 1
(head unchanged and tree clean at the end, 2026-12-04T03:06:20Z):
- `harness-v1.txt`: CASES 104 PASS 104 FAIL 0, RC=0.
- `mutants-v1.txt`: baseline 104 all PASS; MUTANTS 86; not killed by their target: 0; anchor errors: 0; RC=0.
- `mutants-v1-4f71a54d-BASELINE-FAILED.txt`: the first mutant run, at `4f71a54d`, kept as the record. Its baseline
  failed (rc 1, no case lines). The cause, found then: `harness-cnf.py` evaluated `HERE.parents[8]` eagerly as the
  default for `CNF_REPO`, and the runner's temporary copy has no such ancestor. `b7a8a55c` evaluates that default only when `CNF_REPO` is unset (the director approved).

**Harness seams, stated.** The ssh shim feeds the remote a harness-only prelude:
- macOS has no O_NOATIME, so the default prelude sets it to 0;
- `delnoatime` removes it;
- `atime`, `mtime` and `ino` alter the target's second lstat;
- `slowread` delays reads.

The fixture's atime is set an hour ahead, so macOS's relatime leaves it still. **`real-atime-update-caught` keeps a
past atime, and the guard catches the kernel's own atime update on a real read.** The first harness run found this before
the fixture fix: every read-through case returned ATIME-MOVED on macOS. The unit cases check that O_NOATIME is in the
open flags and that, without it, nothing is opened.

**Limits:**
- O_NOATIME's kernel effect on NERSC's Linux pscratch is not exercised locally. The guard is what proves it: an atime
  change is a FAIL and an incident.
- The ino/dev re-check after open is backed by the lstat type check, so only a race could separate them.

**Run, only after:** the director's sha review, the full mutant receipts, cov2d's protected-path check and full fence
(with a ruling on ref-g1's atime snapshot), a fresh ack, and the director's GO:
`caffeinate -i bash connect-cnf.sh <sha256 of cnf-remote.py named in the GO> <parent dir>`. That is one login-node ssh.
The record is committed before it is read. Then: commit nuwro.json, update and bind the manifest and pins, and get the
closure dispatch verdict.
