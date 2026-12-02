# FDBIAS V3E package (a): the installed TuneId hash check (2026-12-02; for the director's sha review; NOT RUN)

**By** limitation-resolver, on cov2d's condition (a) and the director's approval of `DESIGN-20261202.md` (`672d78ba…`).
The director made one change: a FIXED candidate-path list, with no `find`.

| file | sha256 | role |
|---|---|---|
| `tid-remote.sh` | `87723101706ede42f09e3b528986ff3d58df47ea5fff95e6cd71a1ff78116721` | the remote side: fixed lists only (2 flavours, 3 candidate paths each); `test -d`/`test -f`/`sha256sum` under `timeout 60`; it writes nothing |
| `connect-tid.sh` | `c891317616f6902f1b8bc0ae088637c3f09148a96e64a436a00c9795d0bbdca9` | the connector: GO, BOUND and sent-copy sha checks, the AC gate, a new OUT dir, `timeout 120` remote, a 180 s wall with TERM then KILL, the closed-list check; it prints one fixed line |
| `harness-tid.sh` | `d2a5531ecdb6b26d70f4d0470f01aa758e3583be0c788afbba33c81fa2662773` | the connector-boundary capture test: 25 cases (`receipts/harness.txt`) |
| `mutants-tid.py` | `d72f61c8f421b4563d838c6e5f11ed3e881086b19760949b1cd2cbd079a7fbbd` | 21 mutants, each killed by its named case; BOUND is rebound per mutant (`receipts/mutants.txt`) |

## What it reads

The release is `/cvmfs/larsoft.opensciencegrid.org/products/genie/v3_00_04a`.
- **Flavours:** `Linux64bit+3.10-2.17-c2-prof` and `Linux64bit+3.10-2.17-e17-prof`, the two r2 committed. Each is tested
  with `test -d`. There is no directory listing: the director's fixed-list rule, applied to the flavours too.
- **Candidates per flavour:**
  - `GENIE-Generator/src/Framework/Utils/TuneId.h`;
  - `include/GENIE/Framework/Utils/TuneId.h`;
  - `GENIE-Generator/src/Framework/Utils/TuneId.cxx`.

  Each is tested with `test -f` and, if present, `sha256sum`ed.
- **Sources for the layout (local, committed):** the v3_04_00 UPS product ships the source under
  `<flavour>/GENIE-Generator/src/Framework/...` (`fd/receipts-f1/amendment-1/probes/probe14.out:44`). Its UPS table sets
  `envSet(GENIE_INC, ${GENIE_FQ_DIR}/include)` and prepends `${GENIE_INC}/GENIE` to ROOT_INCLUDE_PATH
  (`fdbias-v2-20261130/probe-c/out-cvmfs-20261130/listing.out:348,361`). v3_00_04a's own table was not read, so its
  layout is inferred from the same product family. "No candidate exists" is its own FAIL verdict.
- **Symlinks (the director, 2026-12-02):** the flavour dir and every component of every candidate path are checked with
  `test -L` before any `test -d`/`test -f`/`sha256sum`, all of which would follow a link. A link is `FAIL LINK` and is
  never followed. Harness cases: link-candidate (into the G18_02b canary), link-intermediate (`include/GENIE` into
  `config/G18_02b`) and link-flavour, each with no canary hash in any capture.
- **Never touched:** any path not on the lists, including every `config/`, splines, xsec and plots, `/pscratch` and
  `$SEAL`.

**Pins:** TuneId.h `61e3704d…` and TuneId.cxx `269d6395…`, GENIE tag R-3_00_04
(`../card-probe/TUNE-RESOLUTION-20261202.md`).

## Verdicts (fail-closed)

- **PASS:** every flavour has ≥ 1 header candidate, every present header matches, and every flavour has the `.cxx`, which
  matches.
- **HEADER-ONLY:** the headers match, and no flavour ships the `.cxx`. The `.cxx` logic is then inferred from the header
  match plus the tag (cov2d's condition (a)).
- **FAIL**, one of:
  - FLAVOURS (a flavour dir is missing);
  - NO-CANDIDATE;
  - MISMATCH;
  - CXX-PARTIAL;
  - TEST-ERROR;
  - HASH-ERROR (this includes a timeout);
  - LINK.

A run without `TID END`, or with any line off the closed list, is not a verdict: `verdict=NONE`. **FAIL or NONE stops the
card step and goes to cov2d and the director.**

## The connector boundary

The session sees exactly one line: `TID-REFUSED <reason>` or `TID-EXIT rc=… end=… closed-list=… verdict=…
err-bytes=…`. Remote output, timestamps and the host stay in files in the OUT dir. `listing.out` is read into a
session only when `closed-list=PASS`. `listing.err`'s content is never printed, only its byte count. The capture
harness found and fixed one real leak in the first draft: bash's "Terminated"/"Killed" job notice (which names local
paths) reached stderr when the wall killed ssh. The `wait-notice` mutant guards it.

**Canaries:** each fixture has `config/G18_02a/TuneId.h`, `config/G18_02b/TuneId.h`, and two non-candidate files beside a
real candidate (`…/Utils/TuneId.h.orig`, `…/Utils/Other/TuneId.h`). Their names, bytes and hashes must not appear in
any capture (cases `canary-absent` and `pass`). The `cand-wander` mutant, which adds the non-candidate path to the list,
is killed by `canary-absent`.

## Run (only after: the director's sha review, a two-family read of these bytes, cov2d's fence re-check of the path list, and a fresh ack in a healthy window)

`caffeinate -i bash connect-tid.sh <sha256 of tid-remote.sh> out-tid-<date>`. The output is committed before it is read.
cov2d's guard is holding for eav139_b1 (job 62433042), so no ack is possible until that job is terminal.
