# Package (a) v2 byte read (bytes-2, at 40f7f134): dispositions (2026-12-03)

**By** limitation-resolver. Reads:
- codex-school `524d5e65…` (C): NOT READY;
- agy gemini-4-hydrogen-xhigh `5635a380…` (A): READY AFTER FIXES.

Both reports were read in full (C 33 lines, A 72 lines).

**The director's rulings (2026-12-03):** T1–T8 in scope. O-a–O-d as README limits. Pins: both options. Host key: yes.
Then fresh receipts, a delta-only read by each family on its own items, cov2d's fence (with T8's note) and a fresh
ack. v2.1 is at ``453f85e8`` (code, harness, mutants, fixtures, pins addendum) plus the next commit (README, these
dispositions, receipts).

## In scope: fixed

| # | finding | from | fix | case / mutant |
|---|---|---|---|---|
| T1 | `cd`/`mktemp`/log creation ran before stderr was redirected; an unwritable parent leaked a path | C Item 2; A Item 2.1 | `exec 2>/dev/null` is the first line, then `exec 2>>LOG` once OUT exists; `unset CDPATH` | `unwritable-parent` / `pre-log-stderr`; `usage-parent-missing` / `usage-parent-unchecked` |
| T2 | fstat/close OSError became INTERNAL; sockets and devices reached open; the /dev/null fd stayed open | C Item 1; A Item 1 | The leaf must be S_ISREG at its lstat, before any open. OSError from stat/open/fstat/read/close is ACCESS-ERROR. The /dev/null fd is closed after dup2 | `socket-leaf` / `leaf-type-after-open`; `fifo-leaf`, `dir-leaf` (the post-open check is backed by the pre-open one: `not-regular-ok` retired as equivalent); `eacces-leaf` / `leaf-eacces-as-absent` |
| T3 | Impossible cut-short prefixes accepted (NOT-REGULAR before any leaf), possible ones refused (INTERNAL during MATCH); non-canonical HDR versions | C Item 2; A Item 2.2 | `PHASE_REASONS` per phase (release, flavour, candidates, MATCH) and a canonical `[1-9]\d*\.(0|[1-9]\d*)` version | eleven `cut-*` cases / `val-*-phase-*`; `noncanonical-python` / `val-version-loose`; `python-3-10` |
| T4 | The KILL decision polled the leader only; expiry did not void a complete transcript; setpgrp unchecked | C Item 2; A Item 2.2 | perl refuses unless `setpgrp` succeeds. KILL follows if any GROUP member survives TERM. An expiry forces INVALID. Exit 0 also needs ssh rc 0 | `wall-term` (elapsed bound, no KILL, no survivor) / `no-wall`, `no-setpgrp`; `wall-kill` / `no-kill-escalation`; `wall-orphan` / `kill-polls-leader`, `expiry-ignored` |
| T5 | Digests compared inside `[` (status ignored); 'AC Power' accepted anywhere; copies' modes inherited | C Item 2 | `sha_of` checks the producer's status and the digest's form, captured into variables. pmset needs the exact line `Now drawing from 'AC Power'`. The copies are chmod 0600 | `no-ac-elsewhere` / `ac-anywhere`; `out-private` |
| T6 | Invalid raw captures could enter the commit workflow | C Item 4; A Item 4 | On INVALID: listing.* is moved to `quarantine-do-not-read/`, left out of SHA256SUMS, and `INVALID-DO-NOT-READ` is written. The README rule: never read or committed; escalate | every INVALID case asserts the quarantine / `no-quarantine`, `invalid-sums-include-listing` |
| T7 | Shim normalization; wall cases without elapsed/survivor checks; MATCH-only lie; validator-copy change; parent, wall-value, link, leaf, NOT-DIR, truncation and HDR cases; self-referential inventory check; text-only copy comparison | C Item 3; A Item 3 | The ssh shim passes exact bytes (file + Python transform), and `remote-bytes-exact` checks them. The timeout shim requires `-k 10 120`. All the listed cases are added. The runner compares each mutant's inventory with a BASELINE run and requires a nonzero exit. The production package runs against GENIE's real bytes (ruling (A) option 2), retiring the test copy and its text comparison | `harness-tid.py` (84 cases), `mutants-tid.py` (63 mutants) |
| T8 | §5's list omits /dev/null and the interpreter's own files | C Item 1 | The README states both, for cov2d's fence | README |
| (A) | The full pins lack corroboration outside the package | C Item 4; A Item 4 | `../../card-probe/TUNE-RESOLUTION-ADDENDUM-1-20261203.md` (full digests, URLs, tag commit, line counts, the command), and the two files as `fixtures/genie-R-3_00_04/` with PROVENANCE.txt and the license notice as distributed (the tag ships no LICENSE file) | `production-pins` (also checks the fixtures' digests) |
| (B) | SSH host-key policy depends on user config | C Item 2 | `-o StrictHostKeyChecking=yes -o UpdateHostKeys=no`; saul's key is in known_hosts (lookup rc 0, key not printed) | `ssh-once-exact-argv` / `host-key-unchecked` |

## Out of scope (README limits)

O-a: transcript authenticity rests on the ssh session (C Item 2). O-b: Joseph's ssh config and saul's shell startup
are trusted (C Item 2). O-c: hard links, bind mounts and CVMFS snapshot changes (C Item 1). O-d: same-user replacement
inside the private OUT (C Item 2).

## Not mutated (stated in mutants-tid.py)

- The validator's NUL/non-ASCII byte checks: equivalent mutants.
- The pre-ssh SENT-MISMATCH: ruling (d).
- O_NOFOLLOW, O_NONBLOCK and open_dir's post-open fstat type check: backed by the lstat type checks, so only a race
  could tell them apart.
- The OSError mapping for fstat, read and close: no fault injection is possible.
- The digest helper's status checks and chmod 0600: equivalent under an absolute shasum and umask 077.
- The connector's own ssh-rc exit condition: the validator already requires ssh rc 0.
- The stderr redirect to the log once OUT exists: stderr is already /dev/null from the first line (`pre-log-stderr` mutates that).
