# CFS copy, set 1: the twelve 2D per-playlist universe event loops (cov2d, 2026-12-07)

**What and why (`docs/orchestration/DECISION-20261207-cfs-copy-three-sets.md`, set 1; Joseph: "the CFS is fine too").** The twelve
`/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_<PL>_universes_full.root` files
(171,136,616,965 B) are the only inputs from which the protected 2D merge `runEventLoopOmniFold_MEFHC_universes_full.root`
(sha256 `220c479e…`) can be rebuilt, and the only per-playlist form of the 2D universes (RPL (i)). They are exposed to
purge from 2026-12-09 (`retention-20261110/AT-RISK.md:53`) and have no HPSS or CFS copy (`AT-RISK.md:78`). They go to
`/global/cfs/cdirs/m3246/josephrb/universes-2d-per-playlist-20261207/`. Sets 2 (the protected merge) and 3
(`bank_sweep_5d_bkgaware`) follow in their own script, so set 1 does not wait on the protected-path handling.

**Not protected.** None of the twelve is one of cov2d's 36 protected paths, and no protected-atime record names any of
them. But their directory is an ancestor of protected paths, so it is never listed: each file is opened by exact path.

**Source atimes.** Every source read is `O_RDONLY|O_NOATIME|O_NOFOLLOW`, with no fallback, so atimes should not move.
Each file's lstat is checked after its read and again at the end. A change of inode, device, size, mtime or ctime is
fatal (rc 1). An atime move alone is **recorded, not fatal** (a `"step": "atime-moved"` line with before and after, and
the count in the last line). These files are not protected, and the sha256 carries their integrity (the director's
review). Nothing is touched to evade the purge: once the CFS copies are verified, the pscratch originals may purge from
12-09. **RPL (i) must then be told that its inputs live on CFS** at the path above (the director tells it when the copy
is verified).

**How it runs (attached, resumable: the director's option ii).** `connect_cfs_set1.sh <its sha> <cov2d token>` makes ONE
login connect (saul, `nice -n 19`, root_6_28's python under `env -i`, `-I -B -S`) and pipes `cfs_set1_copy.py` to it.
The ssh is held for the whole copy. Estimate: 25–45 min, for one source read with a streaming sha256, one write and one
CFS re-read per file; the 11-01 copy of 171 GB with three reads took 31 min. Local wall 7500 s, remote timeout 7200 s;
the cert must have 9000 s left. Rev 9 sees no Slurm job here; the window is held for the whole attached call, so no
other window can open while it writes.

- **One instance, and safe without it (agy's second read, the director's ruling 1).** The script holds an exclusive
  `fcntl` lock on `DEST/.cfs-set1.lock` for its lifetime: the first refusal (a second instance exits 9, or 1 if it
  wrote something; only EAGAIN/EACCES mean "another instance holds", any other `lockf` error is its own FAIL text).
  There is no receipt that GPFS honours `fcntl` locks between two login nodes, so the copy is safe by construction
  without it:
  - each process writes its own `<name>.partial.<host>.<pid>`, created `O_CREAT|O_EXCL|O_NOFOLLOW`, and its own record
    temp name, so no instance can truncate another's file;
  - a final name is taken with `os.link(partial, final)` then `unlink(partial)`, never a rename, so an existing final is
    never replaced: EEXIST is rc 1, "another instance finished this file; a human looks";
  - before each file, leftover `<name>.partial*` and record temp files of earlier or other instances are removed by
    exact listed names (a listing of DEST, our own new directory) and each is logged (`removed-leftover`); an orphan
    whose partial is removed fails at its own verify or link.
  So two live instances can at worst both copy a file, and only a verified partial of one process becomes a final (the
  test runs two instances with the lock disabled, in both orders). **Unreceipted assumption:** hard links work inside
  one CFS directory (GPFS supports them within a fileset). If `os.link` fails there, the first file stops with rc 1 and
  `CFS-SET1 FAIL <error>` after its verify, its verified partial left; nothing is lost.
- **No orphan reaches a final name.** A heartbeat line is printed every 256 MiB read (copy, CFS verify, resume re-hash),
  and a `verified` line is printed after the verify and before the record and the link. If the ssh pipe is gone, that
  next line raises `BrokenPipeError` and the process exits at once, before it can take a final name. The remote
  `timeout 7200` is the backstop. The start line carries the host and the pid, so an orphan can be named for a kill.
- **After a silent network drop (the director's note).** The remote process is not killed at once: it keeps copying
  correctly until sshd's TCP connection times out, then ends at its next heartbeat line. A rerun in that interval is
  refused by the lock (rc 9, "another instance holds") where the lock is honoured; where it is not, the rerun removes
  the orphan's partial and the orphan fails harmlessly at its verify or link. Either way that is the designed outcome,
  not a fault: **never remove `.cfs-set1.lock` by hand.**
- **A drop is safe.** Only partial files or verified finals exist. Each final's `<name>.sha256` record holds two lines:
  `<sha256>  <name>` and `source-key <ino> <dev> <size> <mtime_ns> <ctime_ns>`, the source state that was hashed. A
  rerun skips a final only if it is a regular file, its record is a regular two-line file of at most 4096 bytes (checked
  by lstat before it is opened, then opened `O_NOFOLLOW`), its re-hash equals the record, and the source's current key
  equals the recorded key. Anything else is rc 1 ("a human looks"), and a final is never overwritten. Nothing gets its
  final name unless source sha256 == CFS sha256.
- **Pass 1 refuses before writing (rc 9)** unless every source is a regular file owned by the running uid, with nlink 1,
  the 11-10 size and mtime, and is its own realpath. DEST_PARENT must be a directory that is its own realpath. Its lstat
  is recorded before the `mkdir` and at the end; it is not a gate, since the `mkdir` moves its mtime and ctime.
- **Source state before and after (the decision's condition 2).** Each source's size, inode, device, mtime, ctime and
  atime are printed in pass 1 (`pass1` lines) and after the last lstat (`source-after` lines) in `copy.jsonl`.

## Done, and verified

- **Done** means the launcher's `ssh-rc.txt` is `0` AND the last line of `copy.jsonl` starts `CFS-SET1 DONE files=12`.
  Both are checked only after the OUT is committed unread. An OSError prints `CFS-SET1 FAIL <type>: <message>` with
  rc 9 if nothing was written, else rc 1. Any other uncaught exception exits 1 with a Python traceback and no FAIL line. That is acceptable, because
  "done" needs the DONE line.
- **Verified** means a SECOND launch of the same launcher sha, under the same GO, after the first is done. Over complete
  finals it re-reads every CFS file from disk against its record and checks every source key, then prints 12
  `resume-skip` lines and DONE (the test's "second run" case). Only after this second launch does the director tell
  RPL (i) that its inputs live on CFS.

## Confirmations (the director's CONFIRM 1 and 2)

1. **DEST_PARENT `mkdir`/`lstat`.** `/global/cfs/cdirs/m3246/josephrb` is not one of the 36 protected paths, and a
   protected-atime record names none of it. The ban is on reading protected paths. An `lstat` and a `mkdir` of a new
   child read no protected file and list no directory. Its before/after lstat is in `copy.jsonl` (`dest-parent` lines).
2. **Receipts for what the script assumes on saul:**
   1. *realpath on saul equals itself for a real path.* B′'s run (`../protected-stream-20261206T181015Z/hpss-stdout.txt`,
      node login37) passed pass 1 for 8027 files ("pass 1: 8027 files"). That pass 1 requires `os.path.realpath(p) == p`
      for each (`../cov2d_protected_stream_hpss.sh:117`). 27 of those files lie under this SRC_DIR
      (`…/MINERvA-OmniFold/2d-unfolding/`, per `../stream-list.json`), so on 12-06 no component of SRC_DIR was a
      symlink (agy's open question 2). The script re-checks each source's realpath in pass 1.
   2. *root_6_28's python under `env -i … -I -B -S -` on stdin.* Listing B (`../listing-20261206T181445Z/`,
      `remote-command.txt` = `exec timeout -k 10 900 env -i PATH=/usr/bin:/bin LC_ALL=C …/root_6_28/bin/python3 -I -B -S -`,
      `ssh-rc.txt` 0) ran with `hashlib, json, os, socket, stat, sys, time` (`../cov2d_protected_listing.py:21-27`). B′'s
      `stream.py` ran under `-I -B -S` with `hashlib` and `tarfile`. **`fcntl` is not exercised in any receipt.** If its
      import fails on saul, the script exits 1 with a traceback before anything is written. If `lockf` fails, it stops
      with the "another instance holds" refusal and the error text (rc 9, or 1 after its `mkdir`). Either way nothing
      is copied.
   3. *O_NOATIME leaves atime unchanged on pscratch.* B′ read 8027 files `O_RDONLY|O_NOATIME|O_NOFOLLOW` and required
      lstat atime before == after for each ("originals after: 8027 of 8027 unchanged"). Its largest member was
      535,686,808 B (`../stream-list.json`). The twelve here are 2.0–30.9 GB, so large-file behaviour has no receipt.
      This is why an atime move is recorded, not fatal.
   4. *Owner uid of the twelve.* The 11-10 retention record holds size, atime and mtime only, with no uid. Ownership is
      therefore checked at run time: pass 1 refuses (rc 9, nothing written) any source not owned by the running uid.

**Known limit (shared gate, on cov2d's follow-up list).** The launcher's cert gate reads the local cert's end time. It
does not prove that the cert is the one ssh will present, nor that the NERSC side accepts it; a refused cert ends the
ssh at once (no write).

## Receipts

- `test_cfs_set1.py` (77 checks) -> `test-cfs-set1.out.txt`. It runs the copy on small fixtures. Cases: happy, with the
  record format and the lock file; the second (verification) run; heartbeats; each pass-1 refusal, including a
  non-owner and three DEST_PARENT forms; source changes before, during and after the read; atime moves recorded with
  rc 0; a CFS corruption; the OSError wrapper; a drop mid-file and the resume; a second instance while the first holds
  the lock; a broken stdout mid-file; and each resume refusal (tampered final, missing, empty, one-line, symlinked or
  directory record, changed source key, final a symlink or FIFO). Revision 3 adds: two instances with the lock
  disabled, in both orders; a final appearing before the link (EEXIST); the leftover partial and temp cleanup, and a
  leftover that is not a regular file; a broken stdout at the `verified` line; a FIFO record and one over 4096 bytes;
  `lockf` failing with ENOLCK; an OSError before any write (rc 9); the pid on the start line. It also checks the
  launcher's gates. The FILES rows
  are checked against the 11-10 record, and the live block's NOATIME, HOOK, PROGRESS_EVERY and UID statically.
- `mutants_cfs_set1.py` (69 mutants: 57 killed, 12 declared survivors with reasons) -> `mutants-cfs-set1.txt`.
- `report-agy.txt`: agy's read of the first draft (required findings 1–4 and 6 addressed). `report-agy-rev2.txt`: agy's
  read of revision 2 (defects 1, 2, 3 and 5 addressed in revision 3 under the director's rulings; 4 and 6 not required).

The OUT (`~/cov2d-data/cfs-set1/copy-<UTC>/`) is committed unread.
