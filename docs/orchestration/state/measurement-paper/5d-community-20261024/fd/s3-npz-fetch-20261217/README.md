# S3 GENIE v3 npz fetch from the F1 CFS copy (s3-npz-fetch-20261217)

Owner: tier3-design. Status: **RUN, OK** (2026-12-18; see Run below). Read 1 (codex-school, high): FAIL; each finding fixed or
disclosed (`reads/read1/dispositions.txt`). Read 2 (the delta read, same reader): FAIL; each finding fixed, tested, or
put outside the threat model below, with the reason (`reads/read2/dispositions.txt`). Tests after both: 86/86 OK on the
fleet. The director accepted the read-2 dispositions (no read 3). Mutants: 97/97 killed at a49b0895 (run 3). Next:
PR #2281 (merged at 58be010f); the GO.

## Run

| GO | cov2d window | FENCE_OUT | launch | UTC | rc | result |
|---|---|---|---|---|---|---|
| DIR-GO-S3NPZFETCH-20261218 | ACK-COV2D-S3NPZFETCH-20261218T022349Z | fence_s3npz r1 `b772a431` at M, CLEAR | omni-fleet, detached at `58be010f` | 02:24:15–02:24:18Z | 0 | `CFS-S3FETCH DONE files=2 bytes=3239816` |

- `--check-only` passed every gate at 02:24:08Z, then the one fetch connect ran, with no retry. The OUT dir was committed
  unread at a9444dba (`receipts/fetch-20261218T022415Z/`, fetch.jsonl sha256 4b4813d5).
- `s3_unpack.py`: `S3-UNPACK OK files=2`. Both npz equal their pins and are added with `git add -f` in
  `npz-20261218T022415Z/`: ar23 `8105f5b2`, 1,619,792 B; g18 `218832c6`, 1,620,024 B.

## Threat model

The checks guard against wrong bytes and against any access outside DEST, caused by stale, partial, mis-pinned,
mis-pathed or concurrently changing files: another run, a stale or edited copy, a wrong path, a file that grows or
is replaced during the read. They do not claim to hold against a hostile process running as the same user while the
tool runs, racing our own DEST or `--out`. Such a process could simply edit these scripts or the checkout, so no check
inside the package can bind it. Read 2 named such races; `reads/read2/dispositions.txt` lists them.

## Why

S3 (DIR-RULING-S3-ROWS-OWNER-20261217) needs the two GENIE v3 5D cross-section files, `genie_v3_ar23_xsec5d.npz` and
`genie_v3_g18_xsec5d.npz`, on the laptop and fleet as generator-prediction inputs for `../s3-tunes16-20261217/`. Their
only copies are on NERSC:

- the F1 CFS copy, `/global/cfs/cdirs/m3246/josephrb/f1-genie-v3-copy-20261215/` (COPY DONE and VERIFY DONE
  2026-12-17; `../f1-copy-20261215/receipts/`);
- the pscratch originals, which this package never touches.

The director's route (A) ruling of 2026-12-17: "ported from connect_f1_copy.sh, full package path (fail-closed gates,
tests, mutants on an ops slot, one P01-gated read via outside_read.sh, families "-", cov2d fence)". PR:head is due
2026-12-19T12:00Z.

## What it reads

The pins below are the F1 copy's own: `../receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS` (lines `gen5d/<name>`) and
`../f1-copy-20261215/f1_copy.py` FILES. `Records` tests both, and also checks that the committed COPY (`copied`) and
VERIFY (`verify-ok`) receipts name both files at these sha256 values.

| file | bytes | sha256 |
|---|---|---|
| genie_v3_ar23_xsec5d.npz | 1619792 | 8105f5b28073e5b34880d31b0908397a4afd53aa8d8b66821f3419f9096d56fe |
| genie_v3_g18_xsec5d.npz | 1620024 | 218832c68faedba958efaa4c50de5754f9d37d5b15e0d028839dc0ad82577a8a |

From DEST the script reads only these two finals, their two `.sha256` records and `SOURCE.SHA256SUMS`. It lists DEST
once at the start and once at the close. It never opens the 7 other finals or the lock. It reads nothing outside DEST,
and nothing on pscratch. The trace test checks every traced call as an exact multiset.

## Files

- `s3_fetch.py` (remote, read-only) runs on a Perlmutter login node as `python3 -I -B -S - fetch`, with the file on
  stdin. In order:
  - DEST_PARENT is walked from `/` one component at a time, O_PATH and O_NOFOLLOW; a `.`, `..` or empty component is
    refused before the walk.
  - Every name, DEST included, is opened O_PATH | O_NOFOLLOW (no data access, no atime) and checked on that descriptor
    before it is reopened for reading through `/proc/self/fd/<n>`, which reopens that same inode. DEST must be a
    directory of ours. A file must be one regular file of ours with one link, no larger than its bound (4096 bytes for
    a record and the sums file; the pinned size for a final), or it is refused unread. File reads use O_NOATIME and
    never read past the bound.
  - DEST must hold exactly the F1 copy's 20 names.
  - For each file: `SOURCE.SHA256SUMS` holds the pin line exactly once; the record's line 1 is `<pin>  <name>` and its
    line 2 is a `source-key` line of 5 integers; the final's sha256 must be the pin; its key (inode, device, size,
    mtime, ctime) and its name's must be unchanged after the read.
  - Closing check: the listing again, the keys of every name read, then a fresh walk: DEST_PARENT must be the
    directory first walked, and DEST's name in it must still be the DEST read (an lstat through the parent's
    descriptor). These two walks, that lstat, and the `/proc/self/fd/<n>` reopens (each of an inode already opened
    O_PATH and checked) are the only accesses not through DEST's descriptor. DEST's reopen uses O_NOATIME too.
  - Only then does one `{"step": "file", ..., "b64"}` line per file carry the bytes. A failure before the send sends
    no bytes; a broken pipe during the send can leave a prefix (see "Disclosed").
  - The last line is `CFS-S3FETCH DONE files=2 bytes=3239816` or `CFS-S3FETCH FAIL <reason>`. Exit 0, 1, or 2 for
    usage.
- `s3_unpack.py` (local) checks the bytes again and writes them:
  - its own PINS must equal `s3_fetch.py`'s FILES and the f1b3-SHA256SUMS lines, both read with `git show HEAD:`, so
    an uncommitted edit changes nothing (no inherited GIT_* variable, no replace objects; FILES is read as a literal
    from the AST, and nothing from HEAD is executed); exactly the two names;
  - the jsonl is read once; it must end in the DONE line; only `file` lines carry `b64`; each `file` line must follow
    a `verified` line for the same pin and carry the pin's size and sha256;
  - strict base64; the decoded bytes must be the pin;
  - `--out` must be new (0700 while written, 0755 at the end). Each `<name>.partial` is written O_EXCL and linked to
    its name with its descriptor still open; the name must then be that descriptor's inode;
  - then `FETCHED-SHA256SUMS` and `fetch-meta.jsonl` (the validated lines, each `b64` replaced by its length), and a
    read-back that must find the same inode and the pin;
  - on any refusal, `--out` and every name in it are removed; if that fails, the refusal says so ("a human looks").
- `connect_s3_fetch.sh` is the launcher, ported from `../f1-copy-20261215/connect_f1_copy.sh`:
  - one mode, `fetch`; the token family `S3NPZFETCH`; WALL 600 s; remote `timeout -k 10 300`; one attached connect;
  - every F1 gate, unchanged: GO sha, script pin, power predicate, cov2d window rev 13 with families `-`, cert gate in
    the one form plus the step re-check, `.tape` scan, receipts. Output goes to `$OUTROOT/fetch-<UTC>/fetch.jsonl`.
- `make_s3_fetch.py` fills `SCRIPT_SHA`. `--check` verifies the fill, no CR, and the mode: executable by all, no special bit, not world-writable (0755 or
  0775; exact 0755 failed the first mutant baseline in a umask-002 checkout). `--diff` writes
  `port-vs-f1copy.diff`, the diff of the 5 ported files against the F1 package at
  `1a0038290c6b48b5d375fb909685f6c6d87993de`. `s3_unpack.py` is new and has no counterpart there.
- `test_s3_fetch.py` has 86 tests: Records; Fence (the protected union plus the 36; an AST rule allowing no write call,
  and only the descriptor forms above); Generator; Fetch (fixtures: a symlink, FIFO, hard link or other owner at a
  name, a `..` component, an oversized sums file, a replacement mid-read, DEST or its parent swapped before the close,
  a record rewritten before the close, an exact traced run); Unpack (a fixture git repo; hooks for a swapped partial,
  a planted partial, a replaced final, a re-written jsonl, a failure mid-write); and Launcher (fake ssh, ssh-keygen,
  pmset, date and mkdir; umask 022 inherited, so a missing `umask 077` shows).
- `mutants_s3_fetch.py` holds 97 named mutants (fetch 30, unpack 24, connect 37, make 6) with the F1 runner and
  scoring. Its "Not mutants" list gives the reason for each gate without one.

## Fence

- Not one path read or listed is a protected path, or under or above one. Not one walked ancestor is a protected path
  or under one; an ancestor may be above one, since it is walked O_PATH and never read or listed. `Fence` checks this
  against the union of every committed protected list and the 36 of `pscratch-listing-20261212/package/prot.txt`.
- ATIME: these CFS finals are our F1 copy, not on cov2d's protected list. The ban on login nodes reading CFS covers
  PROTECTED reads only (the director, 2026-12-01). Each final's atime before and after is recorded in its `verified`
  line.
- COVFIX: nothing here reaches the tune-generator lane or any COVFIX input.

## Order of work

1. Tests, dev scale under an ops clear: 61 OK at 34d61826; 81 OK after the read-1 fixes; **86 OK** after read 2's.
2. Commit and push; MANIFEST.
3. One critical read, P01-gated, through `bash ~/director-tools/hub/outside_read.sh <packet> <record> -- <argv>`
   (codex-school, HIGH floor), before the mutants (FC3). Commit p01-filter.txt and packet-manifest.txt with it. The
   packet holds this package's files and, under `old/`, the F1 package's files at the port base, in place of
   `port-vs-f1copy.diff`: the diff carries the tests' lock-file literal outside a test file, which the P01 filter
   refuses (first attempt, 2026-12-17, nothing sent). Read 1: FAIL; fixes and dispositions in `reads/read1/`; a delta
   read of the fixes follows, with the same reader and gate.
4. Mutants as one serial FC1-light slot run (about 5 min), at the pushed head:
   `python3 -I -B mutants_s3_fetch.py mutant-runs/<run>/mutants.json`. Commit the record as text.
5. PR; hosted record-checks at the exact head.
6. GO request to the director, with the launcher sha from `shasum -a 256 connect_s3_fetch.sh`, and a cov2d window
   (token family S3NPZFETCH, one UTC stamp; families `-`).
7. Run (laptop, Joseph's cert): `bash connect_s3_fetch.sh <sha> <token> fetch --check-only`, then the same without
   `--check-only`.
8. Commit OUT under `receipts/fetch-<UTC>/` **before** reading it. Then
   `python3 -I -B s3_unpack.py --jsonl receipts/fetch-<UTC>/fetch.jsonl --out <new dir>`, and `git add -f` the two npz
   (`*.npz` is gitignored) as generator-prediction inputs for S3.

## Disclosed, not fixed here

- The GO sha is taken of the launcher's path while bash reads its open file, so a rename of the launcher during a run
  is not detected. This applies to every launcher; the F1 package discloses it too.
- DEST is read through the descriptor opened at the start. If our DEST directory is moved during the run, the reads
  follow that same directory (our own copy, whose names are each checked), and a move undone before the closing walk
  is not seen. No protected path can be reached this way: every name is opened through that descriptor and checked as
  one regular file of ours with one link before it is read.
- A broken pipe during the send leaves a prefix of the payload in `fetch.jsonl` with no DONE line. The fetch exits 1
  and the unpacker refuses any transcript without the DONE line.
