# FDBIAS V3E package (a) v2.2: the installed TuneId hash check (2026-12-03; closure-1 last pass; NOT RUN)

**By** limitation-resolver. This builds `DESIGN-v2-20261202.md` (`d1c5b854…`, approved 2026-12-02) with the director's
rulings of 2026-12-02 ((a)–(d) and the Python version) and of 2026-12-03 on the v2 byte read (`reads/bytes-2/`:
codex-school `524d5e65…` NOT READY, agy `5635a380…` READY AFTER FIXES; dispositions in `reads/bytes-2/DISPOSITIONS.md`):
T1–T8 in scope, O-a–O-d as limits, both pin options, and the host-key tightening. v2.2 is the last pass the director
ruled on the closure-1 reads of v2.1 (`reads/closure-1/`: agy CLOSED, codex-school NOT CLOSED): P1–P6 and five limits,
each mapped in `reads/closure-1/DISPOSITIONS-closure1.md` to its killing case and mutant or to a limit line. Nothing
runs until the director's read of the delta, cov2d's fence re-check of the path list (below, with T8's note), and a
fresh ack and GO naming `tid-remote.py`'s sha256 below.

| file | sha256 | role |
|---|---|---|
| `tid-remote.py` | `f531579fb962bcf041108182b024882fe4d80e93e03b3df8e2b2e33d137fe9da` | The remote: Python (3.6-compatible), fed on stdin. It does a no-follow `dir_fd` walk from `/`, checks each leaf is a regular file BEFORE opening it, hashes it from its own fd, and gives distinct verdicts. It writes nothing. |
| `validate-tid.py` | `b9e51b52c3b1aba879bd29d260a780d040085076248bd8b718337e04ceef4bf5` | The local validator. It applies the full transcript schema, allows a cut-short FAIL only for a reason that can arise at that point, and recomputes MATCH and the verdict from the FILE and ABSENT lines and the pins. It requires a canonical remote Python version of 3.6 or later and records it. |
| `connect-tid.sh` | `d18bf060ac6dfc953286eab4a38d2b32d27f8955126ee66047f2782be50b0901` | The connector (bash 3.2). It binds BOUND (`tid-remote.py`) and VBOUND (`validate-tid.py`) with status-checked digests, checks GO and the exact AC line, and makes a private OUT dir. It runs one ssh with the exact `-o` list (host key checked) in its own verified process group, under a 180 s wall (TERM, then KILL to any surviving member). A wall expiry makes the run INVALID. It quarantines an INVALID run's raw bytes and prints one session line. |
| `harness-tid.py` | `5b81665f7fffa2a82a7deec074a6c7b5be2dcf8c357820733a417096d2ce13ce` | The capture harness: 96 cases on the PRODUCTION package and GENIE's real bytes, with chmod-000 canaries (`receipts/harness-v2.2.txt`). |
| `mutants-tid.py` | `fec5f6521882a1d31184672cc949ed93b6e51dadcf9cbf241a50c830c1e6197f` | 79 mutants. The runner first checks the production BOUND and VBOUND. Each mutant is killed only when the harness exits nonzero with exactly the baseline case inventory, a CASES tally that agrees with its per-case results, and a failure of the mutant's named case (`receipts/mutants-v2.2.txt`). Its docstring lists what is not mutated, and why. |
| `fixtures/genie-R-3_00_04/` | `TuneId.h` `61e3704d…`, `TuneId.cxx` `269d6395…` | GENIE's two public files at tag R-3_00_04, byte for byte, with SHA256SUMS and PROVENANCE.txt. PROVENANCE.txt records the URL, the tag, commit 15f29561…, and GENIE's license notice as distributed (ruling (A), option 2). |

The pins' full digests are also recorded outside the package in
`../card-probe/TUNE-RESOLUTION-ADDENDUM-1-20261203.md` (ruling (A), option 1); the director independently fetched and
hashed the same files. The v2.1 receipts (`receipts/harness-v2.1.txt`, `receipts/mutants-v2.1.txt`), v2's
(`receipts/harness-v2.txt`, `receipts/mutants-v2.txt`) and v1's (`receipts/harness.txt`, `receipts/mutants.txt`) stay
unchanged, SUPERSEDED-BY the v2.2 receipts. v1's bytes are in git at 15c15775; v2's at 40f7f134; v2.1's at 691c136f.

## What a result means

- **The release:** `/cvmfs/larsoft.opensciencegrid.org/products/genie/v3_00_04a`, walked component by component from `/`.
- **The flavours:** `Linux64bit+3.10-2.17-c2-prof` and `Linux64bit+3.10-2.17-e17-prof`, the two r2 committed. Each must
  be a real directory. No other flavour is inventoried (that would need a listing, which the fixed-list rule forbids).
- **The candidates per flavour:**
  - two headers: `GENIE-Generator/src/Framework/Utils/TuneId.h` and `include/GENIE/Framework/Utils/TuneId.h`;
  - one `.cxx`: `GENIE-Generator/src/Framework/Utils/TuneId.cxx`.
- **The pins:** TuneId.h `61e3704dddb23ad021e36c6595ff4e1517db1a33c11de63dcf0aece8e679e3af` and TuneId.cxx
  `269d6395de1c7bb5f4688c7fee4eeadafd58dffae1d86097c70170170bbc93d2`, GENIE tag R-3_00_04.
- **PASS:** in every flavour, at least one header is present and every present header matches; and every flavour's
  `.cxx` is present and matches. Two matching headers is a PASS.
- **HEADER-ONLY:** the headers pass, and every flavour's `.cxx` is verified absent at its one nominated path (ENOENT
  from the no-follow walk, never another error). This establishes absence at that path only, not release-wide. The
  `.cxx` logic is then inferred from the header match plus the tag (cov2d's condition (a)).
- **FAIL**, with a reason:
  - computed: NO-CANDIDATE, MISMATCH, CXX-PARTIAL;
  - from the walk: MISSING-RELEASE, FLAVOURS, LINK, NOT-DIR, NOT-REGULAR, ACCESS-ERROR, TIMEOUT, INTERNAL.
- **A transcript that is not VALID is not a verdict** (`verdict=NONE`). A FAIL or NONE stops the card step and goes to
  cov2d and the director.

## Handling an INVALID run (T6, the director: this matters most)

On `transcript=INVALID`:
- the connector first writes `OUT/INVALID-DO-NOT-READ`, so a failed move still leaves the marker (P2);
- it moves `listing.out` and `listing.err` into `OUT/quarantine-do-not-read/`;
- it leaves both files out of `SHA256SUMS`.

The validator reads `ssh-rc.txt` and the size of `listing.err` before it opens `listing.out`, so a run with a nonzero
ssh rc or any stderr is judged INVALID without reading either raw capture (P2). An interruption or an unexpected
failure also quarantines, and prints `TID-REFUSED INTERNAL`.

Those raw remote bytes are never read and never committed. Only `connect.log`, `ssh-rc.txt`, `remote-command.txt`,
`validator.py`, `INVALID-DO-NOT-READ` and `SHA256SUMS` may be committed. The run is escalated to cov2d and the director
under AMENDMENT-V3E's exposure rule. On a VALID run, `listing.out` is the validated closed list, and the OUT directory
is committed before it is read.

## The remote

- **Run as:** `exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -`, with the program
  on stdin. The production string passes no arguments; the harness appends a fixture root and a short alarm.
- **The walk:**
  - Each directory component is first lstat'ed on its parent's fd: a link is LINK, and anything not a directory is
    NOT-DIR. It is then opened `O_RDONLY|O_DIRECTORY|O_NOFOLLOW` relative to that fd and fstat'ed.
  - The leaf is lstat'ed: a link is LINK, and anything not a regular file is NOT-REGULAR. No socket, device or FIFO is
    ever opened. The leaf is then opened `O_RDONLY|O_NOFOLLOW|O_NONBLOCK`, fstat'ed and hashed from that same fd.
  - Any other errno from stat, open, fstat, read or close is ACCESS-ERROR.
  - Every operation runs under `signal.alarm` (20 s by default).
- **Output:** stderr goes to /dev/null first, and that fd is closed. stdout carries only, in a fixed order:
  - `TID HDR v2 <python M.m>`;
  - both `TID FLAVOUR` lines;
  - per flavour, three `TID FILE` or `TID ABSENT` lines;
  - four `TID MATCH` lines;
  - one `TID VERDICT`;
  - `TID END`.
- **Python on saul:** the version is not assumed. The remote reports `sys.version_info[:2]`, and the validator requires
  a canonical 3.6 or later and records it.

## The connector and the validator

- **Refusals, fixed words, never echoing input:** USAGE, GO-MISMATCH, BOUND-MISMATCH (both bound files), NO-AC,
  SENT-MISMATCH, INTERNAL.
  - NO-AC: `pmset` must succeed, and one line must be exactly `Now drawing from 'AC Power'`.
  - USAGE: wrong arguments, a parent that is not a directory, or a `TID_CONNECT_WALL` that is not an integer from 1 to
    180.
- **Nothing local reaches the session's stderr:** stderr is /dev/null from the first line, and the private log once OUT
  exists. `CDPATH` is unset.
- **OUT:** `mktemp -d <parent>/out-tid.XXXXXX`, mode 0700, with files at 0600. The session sees only the random suffix.
- **The sent bytes:** private copies of both bound files are hashed before ssh and again after. Any difference makes the
  transcript INVALID (`sent-copy-changed` in the log).
- **The wall:** 180 s, measured with bash `SECONDS`.
  - perl must succeed in `setpgrp`.
  - At expiry, TERM goes to ssh's process group. If any member is still alive 10 s later, KILL follows. Both are logged.
  - **An expiry makes the run INVALID whatever the transcript says.**
  - After a normal exit of ssh, any surviving member of its group is KILLed and logged, and the run is INVALID (P3).
  - Every signal goes through `signal_group`, which checks ssh's pgid against the recorded group first. Nothing is
    killed by name.
  - INT, TERM or HUP kills the group, quarantines, and prints `TID-REFUSED INTERNAL` (P3).
  - The validator runs under a perl `alarm 60`; its failure, even after a VALID line, is INVALID (P3).
  - `TID_CONNECT_WALL` (the harness only) may shorten the wall; the value is logged, never printed.
- **VALID needs:**
  - ssh rc 0 and empty stderr, both checked before stdout is read;
  - ASCII stdout with no NUL, every line newline-terminated, the last line exactly `TID END`;
  - the exact line schema;
  - a cut-short FAIL only for a reason that can arise at that point:
    - before the first FLAVOUR line: MISSING-RELEASE, FLAVOURS, LINK, NOT-DIR, ACCESS-ERROR, TIMEOUT, INTERNAL;
    - before the second: FLAVOURS and the walk errors;
    - among the candidate lines: NOT-REGULAR and the walk errors;
    - among or after the MATCH lines: INTERNAL only (P1);
  - the MATCH lines and the verdict recomputed locally and equal to the remote's.
- **The one session line:** `TID-EXIT rc=<ssh rc> transcript=<VALID|INVALID> verdict=<PASS|HEADER-ONLY|FAIL|NONE>
  err-bytes=<n> out=<suffix>`. Exit 0 only for a VALID PASS or HEADER-ONLY with ssh rc 0 and no wall expiry.

## The harness

- **The production package runs against GENIE's real bytes** (ruling (A), option 2). This retires ruling (a)'s test
  copy. Copies are used only to break BOUND or VBOUND.
- **The production command, exercised.** The ssh shim checks the exact option list and host, and counts invocations.
  It runs the production run-as string locally through a `timeout` shim that requires exactly `-k 10 120`. The remote's
  bytes reach OUT unchanged (`remote-bytes-exact`). Damage modes are applied by a Python transform of the exact bytes.
- **Canaries.** These are chmod 000:
  - `config/G18_02a` and `config/G18_02b`, with their files at the paths a followed link would reach;
  - the link-flavour target;
  - `Utils/Other/` and `Utils/TuneId.h.orig`, beside the real candidates.

  Their names, bytes and hashes are checked absent from stdout, stderr and every file under OUT, in every case.
- **Cases:**
  - every verdict;
  - links at every release component, the flavour, an intermediate, a header, the `.cxx`, and a dangling link;
  - a FIFO, a directory and a socket leaf;
  - NOT-DIR at an intermediate, at the release and at a flavour;
  - EACCES on a directory and on a leaf;
  - TIMEOUT;
  - the wall: TERM alone, with an elapsed bound and no surviving member; KILL; and a complete zero-exit transcript after
    expiry with a TERM-ignoring child;
  - forged, lying (all lines, or MATCH only), damaged, duplicated and unknown-line transcripts;
  - an old, a non-canonical and a 3.10 Python HDR;
  - eleven phase-specific cut-short FAILs;
  - every refusal, including a missing parent and an unwritable one (no session stderr);
  - the production pins, BOUND, VBOUND and run-as string;
  - a surviving group member, an interruption, a blocked quarantine, a validator that fails after a VALID line and one
    that hangs, 0400 sources, an unreadable `tid-remote.py`, and a raw capture the validator must not open;
  - unit fault injection: `os.fstat`, `os.read` and `os.close` raising EIO in `tid-remote.py` give ACCESS-ERROR;
  - and, on every INVALID case, T6's quarantine: a unique OUT, both listings in it and nothing else, the marker, and a
    SHA256SUMS that names no listing. The harness reads the ssh stub's own copy of what it sent, never the quarantine.

## Limits (the director's rulings)

- **O-a:** transcript authenticity rests on the ssh session to saul. The validator checks consistency, not
  authenticity.
- **O-b:** Joseph's ssh configuration (Match exec, KnownHostsCommand) and saul's shell startup before `env -i` are
  trusted. The host key is checked (`StrictHostKeyChecking=yes`, `UpdateHostKeys=no`). saul's key is in known_hosts
  (lookup rc 0; the key is not printed).
- **O-c:** hard links, bind mounts and CVMFS snapshot changes between candidate walks are not detected. CVMFS is a
  read-only catalog.
- **O-d:** the private 0700 OUT is trusted against same-user replacement between check and use.
- **(d):** the pre-ssh SENT-MISMATCH needs a race to reach, so it is not tested. <!-- absence-ok: a stated residual (ruling (d)), not a claim that a result does not exist -->
- **L1:** per-operation alarms on close, stderr setup and stdout writes. The remote's outer `timeout -k 10 120` and the
  validator already make any truncated transcript INVALID.
- **L2:** a cleanup error replacing a pending verdict always yields a FAIL, never a PASS.
- **L3:** the canaries detect tokens and EACCES on open, not every filesystem operation. There is no local syscall
  tracing.
- **L4:** the timeout shim does not simulate KILL escalation.
- **L5:** the Python-version cases rewrite the HDR, because no local 3.6 exists.

## Path list for cov2d's fence (DESIGN-v2 §5, with T8's note)

`/`, `/cvmfs`, `/cvmfs/larsoft.opensciencegrid.org`, `…/products`, `…/products/genie`, `…/genie/v3_00_04a`; the two
flavour directories; and under each flavour: `GENIE-Generator`, `GENIE-Generator/src`, `…/src/Framework`,
`…/Framework/Utils`, `…/Utils/TuneId.h`, `…/Utils/TuneId.cxx`, `include`, `include/GENIE`, `include/GENIE/Framework`,
`…/Framework/Utils`, `…/Utils/TuneId.h`. Each is lstat'ed, and opened only if it is the expected type.

**T8:** the remote also opens `/dev/null` (O_WRONLY, for stderr), and `/usr/bin/python3` loads its own standard library
modules (errno, hashlib, os, signal, stat, sys and their dependencies) from the system Python installation, before any
of the walk. Nothing else is opened, and nothing is written on NERSC.

## Run (only after the delta read, cov2d's fence and a fresh ack)

`caffeinate -i bash connect-tid.sh <sha256 of tid-remote.py named in the GO> <parent dir>`. One login-node ssh, under a
minute, with no job and no charge.
