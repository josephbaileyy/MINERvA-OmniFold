# Package (a): closure-1 dispositions (P1–P6 and the five limits)

**By** limitation-resolver, 2026-12-03. **Under** the director's ruling of 2026-12-03: "do P1–P6 as the last pass…". The
reads in this directory checked package (a) v2.1 at `691c136f`. codex-school (`codex-report.txt`) said NOT CLOSED, and
agy (`agy-report.txt`) said CLOSED. Both are committed at `7a86487c`.

Every item codex left open is listed below. Each maps either to a P item, with the harness case and mutant that kill
it, or to one of the five README limits (L1–L5) that the director accepted as written. A mutant counts as killed only
if the harness exits nonzero with the baseline inventory and fails the named case
(`receipts/mutants-v2.2.txt`). agy raised no open items.

## The P items

| P | what changed | killing case | mutant |
|---|---|---|---|
| P1 | The validator accepts `TID VERDICT FAIL INTERNAL` after all four MATCH lines as a VALID FAIL. | `cut-after-match-internal` (now VALID FAIL) | `val-after-match-internal-refused` |
| P2a | `quarantine()` writes `INVALID-DO-NOT-READ` before its mkdir and mv. `set -E` makes a failure inside it reach the ERR trap, and `cleanup_refuse` re-runs `quarantine` with errexit off. The marker therefore has two guards, and either alone suffices: the trial showed the single `marker-after-move` mutant survives through the second guard, so it is replaced by `marker-unprotected`, which removes both. | `quarantine-blocked` | `marker-unprotected`, `errtrace-gone` |
| P2b | The validator reads `ssh-rc.txt` and stats `listing.err` before it opens `listing.out`. That check in `main()` is the validator's one rc and stderr gate. | `validator-skips-raw-on-bad-rc` (a FIFO `listing.out` that no one writes) | `val-reads-before-rc` |
| P2c | The harness reads the ssh stub's own copy (`cap/sent.out`), never OUT's quarantine. On every INVALID case, `boundary()` requires a unique OUT, both listings in the quarantine and nothing else there, the marker, and a SHA256SUMS that names no listing. The canary scan covers OUT's top level only. | every INVALID case (the boundary is in `expect`) | `no-quarantine` (`forged-pass`), `invalid-sums-include-listing` (`damaged-leak`) |
| P3a | After a normal leader exit, any surviving member of ssh's group makes the run INVALID; it is KILLed through `signal_group`, and the kill is logged. | `group-survivor` | `survivor-unchecked` |
| P3b | An INT, TERM or HUP trap runs `cleanup_refuse`, which kills the group (pgid-checked), quarantines, and prints `TID-REFUSED INTERNAL`. | `interrupted` (SIGTERM after 2 s) | `no-interrupt-trap` |
| P3c | The validator runs under a perl `alarm 60`. Its failure is INVALID, even after it printed a VALID line. While adding these cases I found a defect: `set -E` also ran the ERR trap inside the `$(…)` subshell, which quarantined the listings from there and turned the run into `TID-REFUSED INTERNAL`. That was fail-closed but wrongly labelled. `cleanup_refuse` now only fails a subshell (`BASH_SUBSHELL`) and lets the main shell decide. | `validator-hangs` (a rebound copy with the alarm at 2 s), `validator-fails-after-valid-line` | `validator-alarm-gone`, `validator-failure-trusted`, `subshell-cleanup` |
| P3d | Elapsed time on the wall is bash `SECONDS`, not a count of sleeps. | `wall-term` (elapsed < 9 s at a 2 s wall) | `no-wall` (re-anchored on the SECONDS test) |
| P3e | Every signal goes through `signal_group`, which checks ssh's pgid against the recorded `PG` before signalling the group. Nothing is killed by name. | `wall-term`, `wall-kill`, `wall-orphan`, `group-survivor`, `interrupted` (each asserts no group member survives) | `no-kill-escalation`, `kill-polls-leader` (re-anchored) |
| P4a | Both copies are chmod 0600, so a 0400 source still gives 0600 copies. umask alone cannot do that, so my earlier equivalence claim was wrong. | `copies-0600-from-0400` | `copies-chmod-gone` |
| P4b | `sha_of` checks shasum's status and the digest's form, so an unreadable `tid-remote.py` is INTERNAL. My earlier equivalence claim, that an absolute path guarantees success, was wrong. | `unreadable-remote` | `sha-status-gone` |
| P4c | Fault injection replaces the blanket exclusion. Unit tests import `tid-remote.py` with `os.fstat`, `os.read` or `os.close` raising EIO and require `Stop ACCESS-ERROR`. | `unit-fstat-leaf-eio`, `unit-fstat-dir-eio`, `unit-read-eio`, `unit-close-eio` | `unit-leaf-fstat-unmapped`, `unit-dir-fstat-unmapped`, `unit-read-unmapped`, `unit-close-unmapped` |
| P5 | Before any copy, the mutant runner checks the PRODUCTION BOUND and VBOUND against the production files' sha256. Every kill also reconciles the harness's CASES tally with its per-case results. | the runner refuses to start on a stale binding; `production-bound` in the harness | (the runner's own precondition; see its docstring) |
| P6 | A `cand-extra` mutant adds a probe while keeping all six candidates. Damage and lying cases assert ssh rc 0 and err-bytes 0 (`INV0`) wherever the stub sends them. | `pass` (exact six FILE/ABSENT lines); every `INV0` case | `cand-extra` |

## What the full mutant run at 0dfb0afa found (fixed before the receipts)

The first full run of all 79 mutants, at `0dfb0afa`, left three survivors. Each was made redundant by P2b or P3e; none
is a missed test of a new item. I fixed all three, and each fix was verified killed alone:

- **`val-stderr-ok` and `val-rc-ok`:** these mutated `judge()`'s own rc and stderr check. Since P2b, `main()` checks both
  before it reads either raw capture, so `judge()`'s check could never decide anything. `judge()` no longer takes the rc
  or stderr. `main()` is the one gate, and both mutants now mutate it. They are killed by `stderr-with-valid-stdout` and
  `ssh-rc-nonzero`. VBOUND is rebound to the new `validate-tid.py`.
- **`no-setpgrp`:** with no process group, `signal_group`'s pgid check (P3e) falls back to ssh's own pid, which is
  enough for `wall-term`'s stuck stub. The mutant was still caught by `wall-kill`, `wall-orphan` and `group-survivor`,
  where a TERM-ignoring or orphaned child needs the whole group killed. It is retargeted to `wall-kill`.

## codex's open items, one by one

| codex item | open point | disposition |
|---|---|---|
| T2 | A cleanup error can replace a pending verdict. | **L2** |
| T2 | close, stderr setup and stdout writes and flushes lack per-operation alarms. | **L1** |
| T2 | Startup or termination can leave an incomplete transcript. | **L1**: the validator makes any incomplete transcript INVALID. |
| T3 | INTERNAL after all four MATCH lines is refused, and the harness expects that. | **P1** |
| T4 | Before expiry, the loop stops when the leader exits, even if a group member remains. | **P3a** |
| T4 | It counts sleeps. | **P3d** |
| T4 | It ignores signal failures. | **P3a/P3e**: a signal's status is not trusted. Liveness of the group is re-probed after TERM, after KILL and after a normal exit, and any surviving member makes the run INVALID. |
| T4 | No interruption cleanup. | **P3b** |
| T4 | No separate setup and validation deadlines. | **P3c** (validation). Setup makes no remote call: the local steps before ssh are bounded file operations under `set -Eeuo pipefail`. |
| T6 | The validator reads both raw files before checking the ssh status. | **P2b** |
| T6 | A quarantine failure before the marker leaves raw bytes unmarked. | **P2a** |
| T6 | The harness reads quarantined bytes. | **P2c** |
| T7 | Canaries detect tokens, not filesystem operations. | **L3** |
| T7 | `cand-wander` replaces a required candidate. | **P6** (`cand-extra`) |
| T7 | Several damage cases accept any ssh rc and stderr size. | **P6** (`INV0`) |
| T7 | The orphan case does not assert rc 0 or a complete transcript. | **P6**: `wall-orphan` asserts `INV0` (rc 0, err-bytes 0), a logged expiry, and no surviving member. |
| T7 | The timeout shim does not simulate escalation. | **L4** |
| T7 | No targeted validator-exception case. | **P3c** (`validator-fails-after-valid-line`, `validator-hangs`) |
| T7 | No digest-producer failure case. | **P4b** |
| T7 | The Python-version cases rewrite the header. | **L5** |
| T7 | The runner accepts any nonzero exit without reconciling case results with the tally. | **P5** |
| Exclusions | The blanket fault-injection exclusion is unsupported. | **P4c** |
| Exclusions | An absolute `shasum` path does not guarantee success. | **P4b** |
| Exclusions | `umask 077` cannot turn a copied 0400 file into 0600. | **P4a** |
| Item 2 | Quarantine failure can leave an unmarked raw capture. | **P2a** |
| Item 2 | The harness reads quarantined bytes and can pass without verifying the quarantine. | **P2c** |
| Item 2 | The new phase test endorses the parser error. | **P1** |
| Item 2 | The mutant baseline repairs both bindings before testing. | **P5** |

## The five limits (README "Limits", as the director accepted them)

- **L1:** per-operation alarms on close, stderr setup and stdout writes. The remote's outer `timeout -k 10 120` and the
  validator already make any truncated transcript INVALID.
- **L2:** a cleanup error replacing a pending verdict always yields a FAIL, never a PASS.
- **L3:** the canaries detect tokens and EACCES on open, not every filesystem operation. There is no local syscall tracing.
- **L4:** the timeout shim does not simulate KILL escalation.
- **L5:** the Python-version cases rewrite the HDR, because no local 3.6 exists.

## Still not mutated (mutants-tid.py's docstring)

- **The validator's NUL and non-ASCII byte checks:** the exact line schema rejects such lines.
- **The pre-ssh SENT-MISMATCH:** ruling (d), a race.
- **O_NOFOLLOW, O_NONBLOCK and the post-open fstat type checks:** each is backed by the lstat type check, so only a race
  could separate them. The fstat errno mapping is now covered by P4c.
- **The connector's own ssh-rc condition for exit 0:** the validator already requires rc 0.
- **The post-OUT stderr redirect:** stderr is /dev/null from the first line.
- **group_ok's pgid check:** a group leader cannot be moved to another group (EPERM).
- **Either marker guard alone:** each covers the other, and `marker-unprotected` removes both. The one difference, a SIGKILL inside the mkdir/mv window, cannot be trapped.
- **The elapsed-time source:** bash SECONDS, as asserted by `wall-term`'s elapsed bound.

codex judged the first five reasons valid. The last three are stated, not tested.
