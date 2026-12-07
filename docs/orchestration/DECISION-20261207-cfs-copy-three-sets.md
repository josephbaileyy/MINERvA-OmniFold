# DECISION 2026-12-07: three at-risk sets are copied from pscratch to CFS

**Signed** by the director, 2026-12-07. Joseph allowed CFS for this and may veto any part at any time.

**Builds on:**
- DECISION-20261130c-joseph-relax-reserved-acts, which makes the choice of what to copy the director's;
- DECISION-20261101-joseph-eventloops-copy-to-cfs, the earlier CFS copy of the twelve 5D event loops (a different
  set; see "What is already safe");
- DECISION-20261019-joseph-methods-first-and-measurement-compute and DECISION-20261022-joseph-measurement-scope-and-lanes,
  which record Joseph's 3 TB rule for his CFS area;
- `state/measurement-paper/5d-community-20261024/fd/retention-20261110/AT-RISK.md` (:53, :78), the purge exposure list.

## Joseph's words

Typed by Joseph in his `desk` session and read by the director in that session's transcript (the timestamps are the
transcript's):

- 2026-12-07T00:52:05.791Z, on backing up the protected sets: "you can do it on CFS but also is there other stuff on
  cfs that we don't need any more?"
- 2026-12-07T01:08:49.054Z, after the director's three-set plan was put to him: "the CFS is fine too".

## What is already safe (checked from the records before deciding)

- The twelve per-playlist **5D bkgaware** event loops (171,136,404,725 bytes) are on CFS since 2026-11-01, verified 12
  of 12. Their merge is rebuilt from them.
- The 2D files are a different set. The twelve **2D** per-playlist files total 171,136,616,965 bytes and the protected
  2D merge is 171,117,087,867 bytes; neither has a CFS or HPSS copy (`AT-RISK.md:78`; cov2d's record check, 2026-12-07).

## Ruling

Three sets are copied to `/global/cfs/cdirs/m3246/josephrb/`, about 414 GB in total, over the 3 TB rule for these
copies only.

| order | set | bytes | why | by |
|---|---|---:|---|---|
| 1 | the twelve 2D per-playlist files `2d-unfolding/runEventLoopOmniFold_<PL>_universes_full.root` | 171,136,616,965 | Exposed to purge from 2026-12-09. They are the only inputs from which the protected 2D merge can be rebuilt, and the only per-playlist form of the 2D universes. Remaking twelve dump-all event loops would cost more CPU than the allocation has left. | 2026-12-08 |
| 2 | the protected 2D merge `2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root`, exact bytes (sha256 `220c479e…`) | 171,117,087,867 | Every committed pin and access-time record names these bytes. A rebuilt merge is not guaranteed to be byte-identical. | after set 1 |
| 3 | `nd-unfolding/bank_sweep_5d_bkgaware` | about 71.6 GB | Protected; its window ends 2026-12-20. | after set 2 |

## Conditions

1. **cov2d owns each copy.** Each tool is a committed script with its sha256, read by the director and by one reader
   of a second model family before its GO. Each launch needs a director GO sent to cov2d directly, and cov2d's ack.
2. **A copy is done only when verified:** every CFS file is re-read and its sha256 equals the hash taken from the
   source stream; a second, verify-only run confirms it; the source's size, mtime, ctime, inode and access time are
   recorded before and after.
3. **Protected reads follow cov2d's table.** Sets 2 and 3 are protected paths: no login-node read of a protected CFS
   path, and a moved access time is an incident. Set 1 is not protected, but its directory is an ancestor of protected
   paths, so the tool records access times there too.
4. **Nothing is deleted** on pscratch or CFS by this decision. cov2d makes a read-only size inventory of
   `m3246/josephrb`; any removal is first a list to Joseph, then a manifest of literal paths, as
   Joseph required for unused scratch data on 2026-11-27.
5. **The receipts** (script, sha256 sums, logs, the verify run) are committed under cov2d's lane directory for each
   set, and this record's CATALOG row is updated with the verified byte counts.

## State at signing

- Set 1's tool is PR #1791. The director and one second-family reader both asked for changes (an orphaned-process
  race after a dropped connection; tying a resumed file to the source state that was hashed). No copy has run.
- Sets 2 and 3 have no tool yet.
