# FDBIAS V3E package (a) v2: the installed TuneId hash check (2026-12-02; for the byte read; NOT RUN)

**By** limitation-resolver. This builds `DESIGN-v2-20261202.md` (`d1c5b854…`), which the director approved on 2026-12-02
after both families found v1 NOT READY (`reads/bytes-1/`: codex-school `f0b41071…`, agy `3679ab05…`). It includes the
director's rulings of 2026-12-02 on the four deviations (a)–(d) below, and on recording the remote Python version.
Nothing runs until these bytes have a two-family read, cov2d's fence re-check of the path list, and a fresh ack in a
healthy window.

| file | sha256 | role |
|---|---|---|
| `tid-remote.py` | `28908783263899a982f564051d844f205a3b7130846c44b0b25d5a921a5befbc` | The remote: Python (3.6-compatible), fed on stdin. It does a no-follow `dir_fd` walk from `/`, hashes each leaf from its own fd, and gives distinct verdicts. It writes nothing. |
| `validate-tid.py` | `03a68f0fd4d6369e7ccfc318bac7a71d2e6e920d8e008f3be83d04398cba06cc` | The local validator. It applies the full transcript schema and recomputes MATCH and the verdict from the FILE and ABSENT lines and the pins. It requires the remote's Python to be 3.6 or later and records it. |
| `connect-tid.sh` | `c88a8a7882e801f42b7731a02baa55baad592ab3c9aeeba4867cc60b2c92f36c` | The connector (bash 3.2). It binds BOUND (`tid-remote.py`) and VBOUND (`validate-tid.py`), checks GO and the AC gate, and makes a private OUT dir. It runs one ssh with the exact `-o` list, in its own process group, under a 180 s wall (TERM, then KILL). It prints one session line. |
| `harness-tid.py` | `0d9bfe6c8fd85a8160826aeb6c1b14acc62b05bcc8be94faa382689efb2accd8` | The capture harness: 52 cases, with chmod-000 canaries (`receipts/harness-v2.txt`). |
| `mutants-tid.py` | `058516113f2ad39b2c894615ec5de3762672bc28c79bb7e7232961d859012d89` | 42 mutants, each killed only by an assertion failure of its named case with the full case inventory printed (`receipts/mutants-v2.txt`). Not mutated: the validator's NUL and non-ASCII byte checks (equivalent mutants, since the exact line schema already rejects such lines; the cases run) and the pre-ssh SENT-MISMATCH (ruling (d)). |

**v1 is replaced at the same paths.** `connect-tid.sh` is now v2; `tid-remote.sh`, `harness-tid.sh` and the v1
`mutants-tid.py` are removed from the tree. v1's bytes are in git at 15c15775: `tid-remote.sh` `87723101…`,
`connect-tid.sh` `c8913176…`, `harness-tid.sh` `d2a5531e…`, `mutants-tid.py` `d72f61c8…`. The byte-1 reports cite those
bytes. v1's receipts stay unchanged as `receipts/harness.txt` and `receipts/mutants.txt`, SUPERSEDED-BY the v2 receipts.

## What a result means

- **The release:** `/cvmfs/larsoft.opensciencegrid.org/products/genie/v3_00_04a`, walked component by component from `/`.
- **The flavours:** `Linux64bit+3.10-2.17-c2-prof` and `Linux64bit+3.10-2.17-e17-prof`, the two r2 committed. Each must
  be a real directory. No other flavour is inventoried (that would need a listing, which the fixed-list rule forbids).
- **The candidates per flavour:**
  - two headers: `GENIE-Generator/src/Framework/Utils/TuneId.h` and `include/GENIE/Framework/Utils/TuneId.h`;
  - one `.cxx`: `GENIE-Generator/src/Framework/Utils/TuneId.cxx`.
- **The pins:** TuneId.h `61e3704d…` and TuneId.cxx `269d6395…`, GENIE tag R-3_00_04
  (`../card-probe/TUNE-RESOLUTION-20261202.md`).
- **PASS:** in every flavour, at least one header is present and every present header matches; and every flavour's
  `.cxx` is present and matches. Two matching headers is a PASS.
- **HEADER-ONLY:** the headers pass, and every flavour's `.cxx` is verified absent at its one nominated path (ENOENT
  from the no-follow walk, never another error). This establishes absence at that path only, not release-wide. The
  `.cxx` logic is then inferred from the header match plus the tag (cov2d's condition (a)).
- **FAIL**, with a reason:
  - computed: NO-CANDIDATE, MISMATCH, CXX-PARTIAL;
  - from the walk: MISSING-RELEASE, FLAVOURS, LINK, NOT-DIR, NOT-REGULAR, ACCESS-ERROR, TIMEOUT, INTERNAL.
- **A transcript that is not VALID is not a verdict:** `verdict=NONE`. A FAIL or NONE stops the card step and goes to
  cov2d and the director.

## The remote

- **Run as:** `exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -`. The program comes
  on stdin. The production string passes no arguments. The harness appends a fixture root and a short alarm, the only
  two optional arguments.
- **The walk:**
  - Each directory component is first lstat'ed on its parent's fd: a link is LINK, a non-directory NOT-DIR.
  - It is then opened `O_RDONLY|O_DIRECTORY|O_NOFOLLOW` relative to that fd, and fstat'ed.
  - The leaf is lstat'ed, opened `O_RDONLY|O_NOFOLLOW|O_NONBLOCK`, fstat'ed (it must be a regular file), and hashed from
    that same fd.
  - Every operation runs under `signal.alarm`: 20 s by default.
- **Output:** stderr goes to /dev/null first. stdout carries only, in a fixed order:
  - `TID HDR v2 <python M.m>`;
  - both `TID FLAVOUR` lines;
  - per flavour, three `TID FILE <f> <rel> <sha256>` or `TID ABSENT <f> <rel>` lines;
  - four `TID MATCH` lines;
  - one `TID VERDICT`;
  - `TID END`.

  A walk FAIL may cut the sequence short, but it is always followed by VERDICT FAIL and END.
- **Python on saul (the director, 2026-12-02):** the version is not assumed. The remote reports `sys.version_info[:2]`
  in its HDR line. The validator requires 3.6 or later (the code is 3.6-compatible) and records the version in
  `connect.log`.

## The connector and the validator

- **Refusals, fixed words, never echoing input:** USAGE, GO-MISMATCH, BOUND-MISMATCH, NO-AC, SENT-MISMATCH, INTERNAL.
  - BOUND-MISMATCH covers both bound files (ruling (c)).
  - NO-AC: `pmset` must succeed and report 'AC Power'.
  - USAGE also covers a `TID_CONNECT_WALL` that is not an integer from 1 to 180 (ruling (b)).
- **OUT:** `mktemp -d <parent>/out-tid.XXXXXX`, mode 0700, with files at 0600 (umask 077). The session sees only the
  random suffix. After OUT exists, every local stderr goes to `connect.log`, including bash's job notices.
- **The sent bytes:** private copies of both bound files are hashed before ssh and again after. Any difference makes the
  transcript INVALID (`sent-copy-changed` in the log).
- **The wall:** 180 s. TERM to ssh's process group, then KILL after 10 s, both logged. `TID_CONNECT_WALL` (the harness
  only) may shorten it. The value used is logged as `wall Ns` and never printed.
- **VALID needs:**
  - ssh rc 0 and empty stderr;
  - ASCII stdout with no NUL, every line newline-terminated, the last line exactly `TID END`;
  - the exact line schema, with the remote's Python at 3.6 or later;
  - for a complete sequence, the MATCH lines and the verdict recomputed locally and equal to the remote's;
  - a cut-short FAIL only with a walk reason, at a point where that reason can arise.
- **The one session line:** `TID-EXIT rc=<ssh rc> transcript=<VALID|INVALID> verdict=<PASS|HEADER-ONLY|FAIL|NONE>
  err-bytes=<n> out=<suffix>`. Exit 0 only for a VALID PASS or HEADER-ONLY.

## The harness, and the rulings it rests on

- **(a) Pins (ACCEPTED).** Fixture bytes cannot hash to the real pins. The cases therefore run a test copy that differs
  from production only in the two pin literals, with BOUND and VBOUND rebound to it. Three production cases close the
  gap:
  - `production-remote-is-tested-copy` and `production-connector-is-tested-copy` (no difference beyond those lines);
  - `production-pins` (the real values);
  - `production-bound` (BOUND/VBOUND are the production shas).

  Production has no pin hook.
- **The production command, exercised.** The ssh shim checks the exact option list, host and run-as string, and counts
  invocations (1). It runs the production run-as string locally through a `timeout` shim that requires `-k`.
- **Canaries.** These are chmod 000:
  - `config/G18_02a` and `config/G18_02b` with their files, including at the target a followed `include/GENIE` link
    would reach;
  - `Utils/Other/` and `Utils/TuneId.h.orig`, beside the real candidates.

  Any open of them is EACCES, so a passing case cannot have touched them. Their names, bytes and hashes are also
  checked absent from stdout, stderr and every OUT file in every case.
- **Cases:**
  - the verdicts;
  - links at an ancestor (`genie`, `v3_00_04a`), the flavour, an intermediate and the candidate;
  - a FIFO leaf, a directory leaf and a file where a directory should be;
  - EACCES (ACCESS-ERROR, not absent) and a slow operation (TIMEOUT, on a 64 GiB sparse file with a 1 s alarm);
  - the wall's TERM and KILL;
  - forged, lying, damaged and leaky transcripts;
  - an old-Python HDR;
  - every refusal, including the three malformed `TID_CONNECT_WALL` values.
- **(d) A residual, untested (ACCEPTED):** the pre-ssh SENT-MISMATCH refusal (the copy of a file just hashed) needs a
  race to reach, so it is neither tested nor mutated. The post-ssh `sent-copy-changed` path is tested. <!-- absence-ok: a stated residual of this harness (the director's ruling (d)), not a claim that a result does not exist -->

## Path list for cov2d's fence (unchanged from DESIGN-v2 §5)

`/`, `/cvmfs`, `/cvmfs/larsoft.opensciencegrid.org`, `…/products`, `…/products/genie`, `…/genie/v3_00_04a`; the two
flavour directories; and under each flavour: `GENIE-Generator`, `GENIE-Generator/src`, `…/src/Framework`,
`…/Framework/Utils`, `…/Utils/TuneId.h`, `…/Utils/TuneId.cxx`, `include`, `include/GENIE`, `include/GENIE/Framework`,
`…/Framework/Utils`, `…/Utils/TuneId.h`. Each is lstat'ed and opened; nothing else is opened, and nothing is written on
NERSC.

## Run (only after the byte read, cov2d's fence and a fresh ack)

`caffeinate -i bash connect-tid.sh <sha256 of tid-remote.py named in the GO> <parent dir>`. One login-node ssh, under a
minute, with no job and no charge. The OUT dir is committed before it is read.
