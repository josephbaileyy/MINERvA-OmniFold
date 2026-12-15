# F1 GENIE v3 inputs: CFS copy (f1-copy-20261215)

Owner: tier3-design. Status: **package drafted, NOT run.** Nothing here has connected to NERSC.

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
  - new names and new token families `ACK-COV2D-F1CFSCOPY-<UTC>` and `ACK-COV2D-F1CFSVERIFY-<UTC>`;
  - remote `timeout 1800` (was 600) and WALL 2100 (was 900). Copy reads and writes 1.21 GB and re-reads it twice, then
    verify re-reads it again; 119 kB fit in 600 s. The cert gate therefore needs ≥ 3000 s left.
- `test_f1_copy.py` (84 tests):
  - Records now check the 2 SUMS files and the survival receipt.
  - The fixture lays out the real three directories, plus a mode-000 stand-in for the protected sibling. During every
    run SRC_ROOT and f1b3 are mode 0111 (search, no read), so a listing of either would fail the run.
  - New tests: a linked source subdirectory, a source looked up in the wrong directory, "never listed", the one
    protected path under SRC_ROOT, and the diff is current. `test_pass1_mtime` is removed with the mtime pin.
- `mutants_f1_copy.py` (75 mutants):
  - PASS1_MTIME removed.
  - SRC_LISTED (a listing of a source parent) and OPEN_DIR_NOFOLLOW (equivalent in #2211; here a linked subdirectory
    makes it the only refusal) added.
  - Anchors re-pointed.

## Fence and COVFIX

- **Protected paths.** The test checks every path read and every directory opened, with all their ancestors, against
  cov2d's 36 (`pscratch-listing-20261212/package/prot.txt`, sha-pinned) and against the union of
  `cov2d_protected_paths` at HEAD.
- **The one protected path under SRC_ROOT** is a sibling of gen5d and gst under f1b3. The walk passes through f1b3
  with O_PATH only. That sibling is never opened, and neither script names it (tested).
- **Login × CFS.** The ban covers PROTECTED reads only (the director, corrected 12-15). This script reads no protected
  path.
- **cov2d confirmation.** At its fence, cov2d confirms that the new CFS directory needs no protection entry. If cov2d
  says the samples are COVFIX-relevant, the copy stops and goes back to the director
  (DIR-RULING-TIER3-COVFIX-EXPOSURE-20261214).

## Commands

Fleet python: `PATH=/home/agent/miniconda3/bin:$PATH PYTHONPATH=`.

```
python3 -B make_f1_copy.py            # fill SCRIPT_SHA, render the fleet blocks (after any f1_copy.py change)
python3 -B make_f1_copy.py --diff     # rewrite port-vs-2211.diff (after any change to the 5 files)
python3 -B make_f1_copy.py --check
python3 -I -B test_f1_copy.py
python3 -B mutants_f1_copy.py OUT.json            # ops slot GO first (nice 19, BLAS=1)
connect_f1_copy.sh <launcher sha256> ACK-COV2D-F1CFSCOPY-<UTC> copy --check-only   # under its GO and window
connect_f1_copy.sh <launcher sha256> ACK-COV2D-F1CFSCOPY-<UTC> copy
connect_f1_copy.sh <launcher sha256> ACK-COV2D-F1CFSVERIFY-<UTC> verify           # its own GO, after copy's OUT is committed
```

## Still to do before the GO request

1. A mutant run at the PR head, under an ops slot GO.
2. One second read.
3. cov2d's fence: the families F1CFSCOPY and F1CFSVERIFY, plus the protection confirmation above.
4. The GO request to the director, by 12-17 12:00Z.
