# cov2d fence of the ENSEMBLE staging package (#1845)

limitation-resolver's package stages copies of the ENSEMBLE reruns' protected inputs into
`/pscratch/sd/j/josephrb/ensemble-stage-20261208`. It runs as three attached connects:
1. dtn01 reads the 701 bank files from cov2d's CFS set-3 copy;
2. saul gets 4 tars with `hsi -q get` and extracts 49 members;
3. saul measures a receipt over the 751 staged files and lstat's 8 'exist' paths.

cov2d writes the fence (ASK 4). This folder holds it, its plant trials and its result at the package's revised head.

**Status: CLEAR at #1845 df3a820b, against main 778d7152.** The fence runs again at the merge commit M before the
window, guard and check-only, and before the director's GO.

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

- `fence_ens.py` (sha256 c10c9405…). Usage: `python3 fence_ens.py <M> <package dir> [<prot.txt>]`; exit 0 is
  CLEAR. prot.txt is `fence-pg-r19/prot.txt` (the 36).
- `fence-at-df3a820b.txt`: the fence at #1845 df3a820b against main 778d7152. Its result: `failed gates: none`,
  `FENCE CLEAR`.
- `fence_ens_plants.py`, which writes `fence-plants.txt`. It ran 53 plants against the package at df3a820b. Each plant
  changes one thing and must come out NOT CLEAR with its own gate among the failed ones. The baseline is CLEAR.
  - What the plants change: line 36 of the 36, a script (with the launcher's pin re-filled), the tables, the
    launcher, `fence-paths.txt`, or the fence itself.
  - All 53 trip.
- `director-scope-20261208.txt`: the director's written scope and gate approval, verbatim.

## Limits

- The fence checks the text of the files at their pinned shas. A script that built some other destination at run
  time would not be caught here. It is caught by the package's tests, and by its sha, which changes with any byte.
- The ancestor gate is never the only gate to trip: a protected path equal to an ancestor of a touched path is
  related to that touched path too.
- `fence-paths.txt` has one cosmetic defect: a trailing `;` after `/usr/bin/hsi` on connect 2's interpreter line.
