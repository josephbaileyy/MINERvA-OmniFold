# cov2d fence of the ENSEMBLE staging package (#1845)

limitation-resolver's package stages copies of the ENSEMBLE reruns' protected inputs into
`/pscratch/sd/j/josephrb/ensemble-stage-20261208`. It runs as three attached connects:
1. dtn01 reads the 701 bank files from cov2d's CFS set-3 copy;
2. saul gets 4 tars with `hsi -q get` and extracts 49 members;
3. saul measures a receipt over the 751 staged files and lstat's 8 'exist' paths.

cov2d writes the fence (ASK 4). This folder holds it, its plant trials and its result at the package's revised head.

**Status: rev 2 is CLEAR at M = f91d85be.** That is the merge of #1852, the package's BLOCKER fixes after
codex-school's re-read. The window, guard and check-only have run (`go-20261208/`), and the director's GO is pending.
Rev 1 was CLEAR at #1845 df3a820b, but the launcher and connect 1 changed after it (rev 2, below).

## The gates

Every path set is derived from `tables/stage-tables.json` and the scripts' own constants, not taken from the
package's `fence-paths.txt`. That file is cross-checked against the derived sets: the two must agree.

- **The launcher.**
  - The three scripts are pinned by sha.
  - The three remote commands, the hosts (dtn01 for A, saul for B and C) and the step order and walls
    (5700/5700/3900 s) are pinned exactly.
  - Each step is handed its own snapshot, `$SNAP_A/B/C`, from one private `mktemp -d`. Each snapshot is copied by
    exclusive create (noclobber) and hashed against its pin before any connect.
  - The one ssh call is pinned as text: `-F /dev/null`, no proxy, no agent forwarding, an explicit user, key and
    gated cert, IdentitiesOnly, and the step's snapshot on stdin.
  - There is no other ssh, scp, sftp, rsync, hsi or htar call.
- **The scripts.**
  - S, ROOTS, CFS and HSI equal the tables, and so do the embedded tables.
  - Listings are exactly connect 1's two calls (`$S/bank`, `$S/.partial`) and connect 3's one call (its staged
    directories). Connect 2 lists nothing.
  - There is no glob, walk, scandir, rename, replace, rmdir, remove, shutil, network call or tar extract.
  - subprocess appears only as connect 2's one `hsi -q get <part> : <hpss>`.
  - `os.unlink` appears only inside `guarded_unlink`.
  - Code never reads a tape row's `orig`.
  - The director's two lift guards in connect 1: `PY_WANT == (3, 9, 25)`, `MOUNTS == /proc/self/mounts`, and
    `lift_check()` running once before the first CFS lstat, with its python and gpfs refusals.
- **Every touched path vs the 36 and the union at M.** Touched means read, listed, lstat'ed or written, including
  the interpreters, the login dotfiles, `~/.netrc` and `/proc/self/mounts`. Any relation gates. An ancestor gates if
  it is a protected path or under one.
- **Login × CFS.** Connects 2 and 3 touch no `/global/cfs` path. Connect 1 on dtn01 is the only CFS reader, under the
  director's bac9e099 rev 4 lift and his two conditions.
- **The tape scope** (the director, in writing: `director-scope-20261208.txt`). The tape members' protected
  originals are exactly {9, 10, 12, 14, 15, 22, 23}, plus f0b.tar's 2 members, which map to none of the 36.
- **The tables.**
  - The 751 destinations are normalized paths under `$S`.
  - Member names are relative, with no `..`.
  - The 4 HPSS tars are pinned exactly.
  - The 8 exist paths are outside `$S`.
- **Atime-named files at M holding a token of a touched path.**
  - Six are NAMED. Four are fdbias-v2 amendA a0n fetch/submit records of the A7 rho files; two are
    receipts-ref-g1's records of pvl `nuwro.json`.
  - Each holds only 'exist' paths, which connect 3 lstat's. An lstat never moves an atime.
  - A named file holding any other token gates, and so does any unnamed hit.

## Files

- `fence_ens.py`, rev 2 (sha256 491a1e7d…; rev 1 was c10c9405…). Usage: `python3 fence_ens.py <M> <package dir> [<prot.txt>]`; exit 0 is
  CLEAR. prot.txt is `fence-pg-r19/prot.txt` (the 36).
- `fence-at-M-f91d85be.txt`: rev 2 at M. Its result: `failed gates: none`, `FENCE CLEAR`.
- `fence-at-df3a820b.txt`: rev 1 at #1845 df3a820b against main 778d7152, CLEAR. It is kept for the record; rev 1
  would not pass at M.
- `go-20261208/`: the window guard (`wrapper-ens.log.txt`, `guard-out.txt`; token ACK-COV2D-ENS-20261208), the
  launcher's check-only pass at M (`check-only.txt`), and the release at 09:53:55Z (`release-20261208.txt`). The
  release followed limitation-resolver's END: its launch under DIRECTOR-GO-20261208-ENSSTAGE-f91d85be ran
  09:44:15Z–09:51:31Z, with steps a, b and c all rc 0 and atime_moved 0. Its OUT is limitation-resolver's record,
  committed unread on its own branch.
- `fence_ens_plants.py`, which writes `fence-plants.txt`. Rev 2 ran 59 plants against the package at M (rev 1 ran
  53 at df3a820b). Each plant
  changes one thing and must come out NOT CLEAR with its own gate among the failed ones. The baseline is CLEAR.
  - What the plants change: line 36 of the 36, a script (with the launcher's pin re-filled), the tables, the
    launcher, `fence-paths.txt`, or the fence itself.
  - All 59 trip.
- `director-scope-20261208.txt`: the director's written scope and gate approval, verbatim.

## Limits

- The fence checks the text of the files at their pinned shas. A script that built some other destination at run
  time would not be caught here. It is caught by the package's tests, and by its sha, which changes with any byte.
- The ancestor gate is never the only gate to trip: a protected path equal to an ancestor of a touched path is
  related to that touched path too.
- `fence-paths.txt` has one cosmetic defect: a trailing `;` after `/usr/bin/hsi` on connect 2's interpreter line.

## Rev 2 (#1852's BLOCKER fixes; M = f91d85be)

These are the pins that changed, and each has a plant:
- **The launcher's snapshot root** is a FIXED path, the user's own temp directory
  `/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/ens-snap`, never `$TMPDIR` (B3).
  - `safe_dir` checks every component from `/` down: each must be a plain directory, owned by root or by us, with no
    group or other write. It runs on the parent and on the root before the mktemp. Its three tests are pinned.
  - The mktemp is `/usr/bin/mktemp -d "$SNAPROOT/ens.XXXXXX"`.
  - Any remaining use of TMPDIR or TPARENT fails.
- **Absolute local tools** (MAJOR 2): `CAFF="/usr/bin/caffeinate -is"`, `PERL=/usr/bin/perl`, `STAT=/usr/bin/stat`.
  The ssh block's first line is now `$CAFF "$PERL" ...`. The rest of the block is unchanged.
- **Connect 1's lift guard** reads `/proc/self/mountinfo`, not `/proc/self/mounts` (B1, B2). The fence pins
  `MOUNTS`, the gpfs refusal, and the new refusal of a later mount covering the chosen gpfs mount point. That path is
  now in connect 1's touched set.

Nothing else moved: SB, SC, the tables, the remote commands and hosts, and every NERSC path.
