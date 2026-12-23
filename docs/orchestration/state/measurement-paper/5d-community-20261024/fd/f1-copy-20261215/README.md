# F1 GENIE v3 inputs: CFS copy (f1-copy-20261215)

Owner: tier3-design. Status: **COPY DONE and VERIFY DONE, 2026-12-17.** The 9 files (1,210,079,023 B) are on CFS at
`/global/cfs/cdirs/m3246/josephrb/f1-genie-v3-copy-20261215/`, certified against the committed sha256 pins by both modes
(`receipts/copy-20261217T142225Z/`, `receipts/verify-20261217T182715Z/`; see Result). Before the runs: read 1 FAIL, fixed
(`reads/read1/`); read 2 FAIL, fixed or disclosed and ACCEPTED (`reads/read2/`); mutants 87/87 killed
(`mutant-runs/run3-1a003829/`).

## Why

DIR-ACCEPT-F1-SURVIVAL-20261215 accepted the F1 survival stat. That run found all 9 F1 inputs on pscratch
(`../f1-survival-20261214/f1-survival-session.txt`: ALL-FOUND 9/9, login24 2026-12-14T06:08:21Z, atime 46.7 d). The
director said to "pull the copy request forward" and to have the copy done by 12-21 at the latest, because the
pscratch purge reaches these files around 12-23. The F1 copy design was ACCEPTED on tier3-design's defaults on 12-15:

- copy all 9 paths;
- write them to a NEW CFS directory, `/global/cfs/cdirs/m3246/josephrb/f1-genie-v3-copy-20261215/`;
- check sha256 against the committed sums before and after the copy;
- refuse anything that already exists, is linked, is not a regular file or is extra; never delete.

ETA (accepted): GO request by 12-17 12:00Z, copy landed 12-18.

## What it copies

The table lists 9 files, 1,210,079,023 B in total, all under `/pscratch/sd/j/josephrb/fd-f1-20261027/`. Each file is
pinned by its size (from the survival receipt) and by its sha256 (from the committed
`../receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS` and `../receipts-f1/run/cluster/f1a/f1a-SHA256SUMS`). The test
checks every row against all three records.

| dir | files |
|---|---|
| f1b3/gen5d | genie_v3_{ar23,g18}_xsec5d.{npz,meta.json} (4) |
| f1b3/gst | genie_v3_{ar23,g18}_ALL.gst.root (2; 603 MB and 598 MB) |
| f1a | flux_phi_t_0_100.root, graphs_AR23_20i_00_000.root, graphs_G18_10a_02_11b.root (3) |

DEST is flat because the 9 basenames are distinct. A finished copy holds 20 names: the 9 files, 9 `.sha256` records,
`SOURCE.SHA256SUMS` and `.f1-copy.lock`.

## Route: a port of LR's merged login package (PR #2211)

`../../../v2-20261130/gen5d-refs-cfs-20261215/` is LR's reviewed, run-proven login-node CFS copy:

- it walks descriptors with dirfd;
- it reads sources with `O_NOATIME`, so their atime does not move and their purge clock is not reset;
- copy and verify are separate modes, each with its own GO and cov2d window;
- it carries the cert, window, power and tape gates.

I chose to port it rather than write an xfer job or adapt E's driver. **`port-vs-2211.diff` is the full diff**, written by
`make_f1_copy.py --diff`; `test_the_port_diff_is_current` fails if the committed diff drifts. In substance:

- `f1_copy.py`:
  - SRC_DIR becomes SRC_ROOT plus `SUBDIRS = ("f1b3/gen5d", "f1b3/gst", "f1a")`.
  - Each source directory is reached by `walk()` to its parent (O_PATH, never read or listed) and opened once through
    that descriptor. `SFD` is a dict keyed by subdir.
  - FILES rows are (subdir, name, size, sha256). There is **no mtime pin**: no committed record holds whole-second
    mtimes, since the survival receipt gives days. Integrity rests on size, sha256 and the ino/dev/size/mtime/ctime key
    taken at pass 1, which must hold through the run.
  - CAP is 1.5 GiB (TOTAL 1.21 GB). Login read_noatime was cleared SAFE at 2 GiB.
  - Extensions .root, .npz and .meta.json are allowed. Counts change from 8/18 to 9/20.
  - The verdict tag is `CFS-F1COPY` and the lock is `.f1-copy.lock`.
- `connect_f1_copy.sh`:
  - new names and new token families F1CFSCOPY and F1CFSVERIFY (a token reads like `ACK-COV2D-F1CFSCOPY-20261217T120000Z`; that stamp is an
  example). The token check is now the generic ack-token line older CFS launchers use, then the family and one UTC
  stamp on the rest of the token (P01: the outside-read filter allows only that line's form);
  - remote `timeout 3000` (was 600) and WALL 3300 (was 900). Copy mode moves 7.26 GB logical: the pre-copy hash
    read, the copy read, the CFS write, the partial's hash, the post-link hash and its internal verify (1.21 GB each);
    a standalone verify adds 1.21 GB. That is 2.4 MB/s averaged over 3000 s; there is no full-size timing measurement.
    The cert gate needs 4200 s left at preflight and 3600 s before the connect.
- `test_f1_copy.py` (91 tests after read 2):
  - Records now check the 2 SUMS files and the survival receipt.
  - The fixture lays out the real three directories, plus a mode-000 stand-in for the protected sibling. SRC_ROOT and
    f1b3 are mode 0111 (search, no read) in the copy-then-verify, "never listed" and trace runs and in the linked-f1b3
    case (its target too). The swap tests open them up for their own renames, so the permission bits are a backstop
    there; the primary check is the trace, which records every filesystem call of a full copy and verify.
  - New tests: a linked source subdirectory, a source looked up in the wrong directory, "never listed", the one
    protected path under SRC_ROOT, and the diff is current. `test_pass1_mtime` is removed with the mtime pin.
  - Read 1 added: one source tree as opened (swap between opens, parent rebuilt, directory replaced, linked f1b3), the
    pre-copy hash (wrong pin, same size other bytes), a runtime trace of every filesystem call, and decoys of each
    source in the next directory.
- `mutants_f1_copy.py` (87 mutants after read 2; PIN became PREHASH_PIN):
  - PASS1_MTIME removed.
  - SRC_LISTED (a listing of a source parent) and OPEN_DIR_NOFOLLOW (equivalent in #2211; here a linked subdirectory
    makes it the only refusal) added.
  - Anchors re-pointed.

## Read 1 (FAIL) and its fixes

The read-1 records are in `reads/read1/`. Read 1 ran before ops' P01 outside-read rule. The gate, run over the same
packet afterwards with no reader, refuses it; the director waived that read (DIR-WAIVER-P01-PREGATE-20261215,
`reads/read1/p01-waiver.txt`). The dispositions file lists each fix and the P01 rework.
- One source tree as opened: `open_sources()` walks SRC_ROOT once and descends f1b3 once; `still_src()` at the close
  re-names every directory.
- Pass 2 hashes every source against its pin before DEST exists (rc 9, nothing written).
- The trace test and the decoys.
- The token check is the generic ack-token line plus a family check on the rest of the token.

## Read 2 (FAIL) and its fixes

Records: `reads/read2/` (through the P01 gate; attempt 1 in `reads/read2-attempt1/` got no report because of a provider
content flag). Dispositions: `reads/read2/dispositions.txt`.
- Fixed:
  - walk() checks its path lexically, without realpath(), which stat()ed a link's target before refusing it.
  - The trace records open flags (ancestors must be O_PATH) and both names of every link. It rejects `.`/`..`
    components and wraps rename, replace, rmdir, chmod, utime, readlink and access too.
  - PASS1_SIZE, PAR_ONCE, READ_WRONG_DIR and STILL_SRC_LEAF now fail their named tests for the stated reason.
  - WALK_REALPATH is added. The linked-f1b3 target is search-only too.
- Disclosed (scope of a path check, not a defect): a concurrent rename of the source tree by the same user.
  - What holds:
    - Both modes certify DEST's bytes against the committed sha256 pins, never against the source path.
    - The source tree is opened once, by identity. still_src() checks at the close that every name still reaches
      the directory the run used.
  - What no path check can exclude:
    - a rename after that last check;
    - a rename between the opens that makes pass 2 read a same-name file in a directory the run opened. That
      file must then match its pin or the run ends rc 9 with nothing written.
  - Neither path lists the root or f1b3, and neither names the protected sibling.
  - The real precondition: during the window nothing renames fd-f1-20261027. It is josephrb's scratch tree, it has
    no scheduled writer, and cov2d's fence for F1CFSCOPY/F1CFSVERIFY (still to come) is to hold the window.

## Fence and COVFIX

- **Protected paths.** The test checks every path read and every directory opened, with all their ancestors, against
  cov2d's 36 (`pscratch-listing-20261212/package/prot.txt`, sha-pinned) and against the union of
  protected-path lists committed at HEAD (the JSON key the test greps).
- **The one protected path under SRC_ROOT** is a sibling of gen5d and gst under f1b3. The walk passes through f1b3
  with O_PATH only. That sibling is never opened, and neither script names it (tested).
- **Login × CFS.** The ban covers PROTECTED reads only (the director, corrected 12-15). This script reads no protected
  path.
- **cov2d confirmation.** cov2d's early answer (12-15): the new CFS directory needs NO protection entry. cov2d gave no
  COVFIX verdict and pointed to the director's ruling (DIR-RULING-TIER3-COVFIX-EXPOSURE-20261214). The director had
  said the 9 paths and the new directory are on neither the tune-generator list nor the 36. The formal fence answer
  comes at the fence request. f1b3 may be only an O_PATH ancestor; a listing of f1b3 or of the root STOPs.

## Commands

Fleet python: `PATH=/home/agent/miniconda3/bin:$PATH PYTHONPATH=`.

```
python3 -B make_f1_copy.py            # fill SCRIPT_SHA, render the fleet blocks (after any f1_copy.py change)
python3 -B make_f1_copy.py --diff     # rewrite port-vs-2211.diff (after any change to the 5 files)
python3 -B make_f1_copy.py --check
python3 -I -B test_f1_copy.py
python3 -B mutants_f1_copy.py OUT.json            # ops slot GO first (nice 19, BLAS=1)
connect_f1_copy.sh <launcher sha256> <F1CFSCOPY token> copy --check-only   # under its GO and window
connect_f1_copy.sh <launcher sha256> <F1CFSCOPY token> copy
connect_f1_copy.sh <launcher sha256> <F1CFSVERIFY token> verify           # its own GO, after copy's OUT is committed
```

## Result (2026-12-17)

| mode | GO | cov2d window | launch main | FENCE_OUT (rev 2.1) | UTC | rc | verdict |
|---|---|---|---|---|---|---|---|
| copy | DIR-GO-F1-COPY-20261217 | ACK-COV2D-F1CFSCOPY-20261217T142147Z | `b3b26efb` | `0dee255d`, CLEAR | 14:22:25–14:22:34Z | 0 | `CFS-F1COPY DONE mode=copy files=9 bytes=1210079023 atime_moved=0` |
| verify | DIR-GO-F1-VERIFY-20261217 | ACK-COV2D-F1CFSVERIFY-20261217T182626Z | `81e89c66` | `69af9a5f`, CLEAR | 18:27:15–18:27:19Z | 0 | `CFS-F1COPY DONE mode=verify files=9 bytes=1210079023 atime_moved=0` |

- Both ran with launcher `connect_f1_copy.sh` 6ce01f26 and script `f1_copy.py` e1066e28 (= SCRIPT_SHA).
- Each ran from a run-only worktree at its launch main, `--check-only` first: copy cert 70490 s, verify cert 55814 s.
- Each OUT was committed before it was read: copy at `4514c198` (PR #2267), verify at `21ab46a5`.
- No source changed. Both modes recorded every source key unchanged, and atime_moved is 0 in both.
- The guard's CFS line at the copy window: `cfs_gib=8125.0 cfs_quota_gib=102400.0`.
- **CFS paths for consumers:** `/global/cfs/cdirs/m3246/josephrb/f1-genie-v3-copy-20261215/`. It is flat, with the 9 basenames
  of the table above, plus a `<name>.sha256` record for each, `SOURCE.SHA256SUMS` and `.f1-copy.lock`.
- KNOWN_ISSUES KI-133 is CLOSED as moot: no later F1 window needs its precondition.
