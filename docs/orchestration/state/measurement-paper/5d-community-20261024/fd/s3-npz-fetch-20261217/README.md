# S3 GENIE v3 npz fetch from the F1 CFS copy (s3-npz-fetch-20261217)

Owner: tier3-design. Status: **PACKAGE DRAFT, not run.** Tests 61/61 OK on the fleet (dev scale under an ops
clear; run ended 2026-12-17T19:33:21Z). Still to come, in order: the mutant run on an ops slot; one P01-gated critical read; the PR; the GO
request. No NERSC action has been taken for this package.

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
once at the start and once at the close. It never opens the 7 other finals or the lock; the trace test checks this.
It reads nothing outside DEST, and nothing on pscratch.

## Files

- `s3_fetch.py` (remote, read-only) runs on a Perlmutter login node as `python3 -I -B -S - fetch`, with the file on
  stdin. In order:
  - DEST_PARENT is walked from `/` one component at a time, O_PATH and O_NOFOLLOW. DEST is opened once, O_NOFOLLOW,
    through the parent's descriptor. Every later open, lstat and listing goes through DEST's descriptor.
  - DEST must be ours and hold exactly the F1 copy's 20 names.
  - For each file: `SOURCE.SHA256SUMS` holds the pin line exactly once; the record's line 1 is `<pin>  <name>` and its
    line 2 is a `source-key` line of 5 integers; the final is checked on its descriptor (regular, ours, one link, the
    pinned size) before any read, then read and hashed against the pin; the descriptor and the name are unchanged
    after the read.
  - Closing check: the listing again, the keys of every name read, and DEST still the directory opened (a fresh walk).
  - Only then does one `{"step": "file", ..., "b64"}` line per file carry the bytes. A failure sends no bytes.
  - The last line is `CFS-S3FETCH DONE files=2 bytes=3239816` or `CFS-S3FETCH FAIL <reason>`. Exit 0, 1, or 2 for
    usage.
- `s3_unpack.py` (local) checks the bytes again and writes them:
  - the pins come from `s3_fetch.py`'s constants block and must equal the committed f1b3-SHA256SUMS lines;
  - the jsonl must end in the DONE line, and each `file` line must follow a `verified` line for the same pin;
  - strict base64; each file's size and sha256 must be the pin;
  - `--out` must be new; `<name>.partial` is written O_EXCL and given its name by `os.link`;
  - then `FETCHED-SHA256SUMS` and `fetch-meta.jsonl` (the jsonl with each `b64` replaced by its length), and a
    read-back check.
- `connect_s3_fetch.sh` is the launcher, ported from `../f1-copy-20261215/connect_f1_copy.sh`:
  - one mode, `fetch`; the token family `S3NPZFETCH`; WALL 600 s; remote `timeout -k 10 300`; one attached connect;
  - every F1 gate, unchanged: GO sha, script pin, power predicate, cov2d window rev 13 with families `-`, cert gate in
    the one form plus the step re-check, `.tape` scan, receipts. Output goes to `$OUTROOT/fetch-<UTC>/fetch.jsonl`.
- `make_s3_fetch.py` fills `SCRIPT_SHA`. `--check` verifies the fill, no CR and mode 755. `--diff` writes
  `port-vs-f1copy.diff`, the full diff against the F1 package at `1a0038290c6b48b5d375fb909685f6c6d87993de`.
- `test_s3_fetch.py` has 61 tests: Records, Fence (the protected union plus the 36; an AST rule allowing no write call
  and only descriptor-relative opens), Generator, Fetch (fixtures, including a symlink at each level, a replacement
  mid-read, DEST renamed before the close, a traced run), Unpack, and Launcher (fake ssh, ssh-keygen, pmset and date).
- `mutants_s3_fetch.py` holds 67 named mutants (fetch 23, unpack 10, connect 31, make 3) with the F1 runner and scoring.

## Fence

- Not one path read, listed or walked is a protected path, or under or above one (`Fence`, against the union of every
  committed protected list and the 36 of `pscratch-listing-20261212/package/prot.txt`).
- ATIME: these CFS finals are our F1 copy, not on cov2d's protected list. The ban on login nodes reading CFS covers
  PROTECTED reads only (the director, 2026-12-01). Each final's atime before and after is recorded in its `verified`
  line.
- COVFIX: nothing here reaches the tune-generator lane or any COVFIX input.

## Order of work

1. Tests, dev scale under an ops clear: **61 OK** (2026-12-17T19:33:21Z, 11.6 s).
2. Commit and push; MANIFEST.
3. One critical read, P01-gated, through `bash ~/director-tools/hub/outside_read.sh <packet> <record> -- <argv>`
   (codex-school, HIGH floor), before the mutants (FC3). Commit p01-filter.txt and packet-manifest.txt with it. The
   packet holds this package's files and, under `old/`, the F1 package's files at the port base, in place of
   `port-vs-f1copy.diff`: the diff carries the tests' lock-file literal outside a test file, which the P01 filter
   refuses (first attempt, 2026-12-17, nothing sent).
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

The GO sha is taken of the launcher's path while bash reads its open file, so a rename of the launcher during a run is
not detected. This applies to every launcher; the F1 package discloses it too.
