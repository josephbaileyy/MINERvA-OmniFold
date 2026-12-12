# pscratch cleanup CANDIDATES, 2026-12-12 (ops-director; LIST ONLY, nothing deleted; deletions need a director GO)

Source: cov2d's committed listing 8b41b5ba (origin/ops/pscratch-listing-20261212,
docs/orchestration/state/pscratch-listing-20261212/listing-20261212T111213Z/listing.json; walk 11:12:16-12:02:24Z,
8,515,643 entries, totals check True). Builder: hub/pscratch_build_candidates.py.

## Rules applied (all in code)
- Top-level clone/deploy roots only, sized inclusive (each inode once).
- EXCLUDED, never listed: anything that equals, contains or sits under a protected path the walk flagged (1 root,
  52,327 inodes); a banned-family name (10 roots, 239,724 inodes; counted, not listed or read); not-complete status
  (0); newest mtime in the 72 h before the walk end = live campaigns (78 roots, 2,638,041 inodes).
- Oldest newest-mtime first. The "run" is the top-level dir the root sits in.
- receipts_named: the run's top dir is named in committed files on origin/main 80de62c7 (count). This is
  run-level, not per-root evidence. hpss: "y" only if a committed line names the dir together with hsi/htar/hpss;
  otherwise "unknown", never "n".

## Result
- 473 candidate roots in 199 runs: 5,072,141 inodes, 0.319 TiB in all.
- INODE target (>= 1.0M) is met by the 106 OLDEST runs (newest mtime <= 2026-10-28T00:41Z): 1,004,073 inodes,
  117.5 GiB. Of those 106 runs, receipts named 106/106, HPSS line 13 y / 93 unknown.
  Table: pscratch-cleanup-candidates-by-run-20261212.tsv rows 1-106; per root: ...-roots-20261212.tsv.
- SPACE target (>= 0.93 TiB) CANNOT be met from clones: all 473 hold only 0.319 TiB. Clone roots are ~94% of
  inodes, but space sits in data dirs (pscratch-space-dirs-20261212.tsv). One dir, /pscratch/.../minerva, holds
  10,732 GiB (2,567 files, last change 2026-08-03). All other old, non-PRESERVE dirs >= 20 GiB sum to ~0.55 TiB,
  and some overlap the clones.

## What follows (arithmetic from the receipt figures; the 85% / 90% lines are the director's targets)
- Inodes 88.5% now. After the 106-run cut (-1.0M) and LL5D production (+0.64M): ~85%. That is just at the line;
  extend the cut down the table for margin.
- Space 88.9% now. After the cut (-0.115 TiB) and LL5D (+0.119 TiB): ~88.9%. That is under the 90% GATE and
  over the 85% target.

## Decisions for the director (recommendation first)
1. GO for the inode cut: delete the 124 oldest runs' clone roots (rows 1-124; newest mtime <= 2026-11-02T16:55Z;
   1.5M inodes, 149 GiB). With LL5D that gives inodes ~79.9%, under the ~80% aim. The minimum is rows 1-106
   (~84.9%). Quota basis: receipt 327053b5, 8.85M of 10.00M inodes, 17.78 of 20.00 TiB. Before any delete, each run's
   owner or the GO checks that its receipts are on main; HPSS "unknown" rows need no HPSS copy, since they are
   code clones (git-dir) and rebuildable from git. Recommended.
2. Space: accept ~89% (under the 90% gate) for LL5D, OR name an owner to rule on the large data dirs
   (minerva 10.5 TiB; measurement-paper 175 GiB; r4slim 95 GiB; theirs_inputs 51 GiB; ...). Those are data, not
   code; whether they are on HPSS is unknown here. Recommendation: accept ~89%. Data deletion is a science call,
   not ops'.

## Ruling (acting director, 2026-12-12 ~12:3xZ)
APPROVED IN PRINCIPLE: the clone roots of the 124 oldest runs (delete-candidates-124.tsv: 322 roots,
1,525,403 inodes, 149.0 GiB). NO deletion GO yet:
1. cov2d runs a read-only dry-run per root under a fence with plants: HEAD on origin, `git status --porcelain
   --ignored` counts, untracked non-cache files. Any root that fails is EXCLUDED and listed with an owner.
2. cov2d is the deleter, under its own fence: exact committed root list (by sha), rm by exact path only, no
   globs, and a per-root receipt.
3. The DELETE GO comes from the director after reviewing the dry-run receipt. Target: done before LL5D
   production, 2026-12-13T04:00Z.
Space: accept ~88.9% after LL5D. No data-dir deletions; the large data dir goes to post-v2 with a named
science owner.
The builder script lives outside the repo (ops hub) because its exclusion pattern names banned families.
