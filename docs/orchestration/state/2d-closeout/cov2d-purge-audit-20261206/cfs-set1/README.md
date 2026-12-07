# CFS copy, set 1: the twelve 2D per-playlist universe event loops (cov2d, 2026-12-07)

**What and why (the director's decision, 2026-12-07; Joseph: "the CFS is fine too").** The twelve
`/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_<PL>_universes_full.root` files
(171,136,616,965 B) are the only inputs from which the protected 2D merge `runEventLoopOmniFold_MEFHC_universes_full.root`
(sha256 `220c479e…`) can be rebuilt, and the only per-playlist form of the 2D universes (RPL (i)). They are exposed to
purge from 2026-12-09 (`retention-20261110/AT-RISK.md:53`) and have no HPSS or CFS copy (`AT-RISK.md:78`). They go to
`/global/cfs/cdirs/m3246/josephrb/universes-2d-per-playlist-20261207/`. Sets 2 (the protected merge) and 3
(`bank_sweep_5d_bkgaware`) follow in their own script, so set 1 does not wait on the protected-path handling.

**Not protected.** None of the twelve is one of cov2d's 36 protected paths, and none is named by a protected-atime
record; but their directory is an ancestor of protected paths, so it is never listed: each file is opened by exact path.

**Source atimes are left unchanged by intent.** Every source read is `O_RDONLY|O_NOATIME|O_NOFOLLOW`, with no fallback,
and each file's lstat (atime included) is checked after its read and again at the end. Nothing is touched to evade the
purge: once the CFS copies are verified, the pscratch originals may purge from 12-09. **RPL (i) must then be told that
its inputs live on CFS** at the path above (the director tells it when the copy is verified).

**How it runs (attached, resumable: the director's option ii).** `connect_cfs_set1.sh <its sha> <cov2d token>` makes ONE
login connect (saul, `nice -n 19`, root_6_28's python, as the 11-01 CFS copy on login37) and pipes `cfs_set1_copy.py`
to it. The ssh is held for the whole copy: estimated 25–45 min (one source read with a streaming sha256, one write,
one CFS re-read per file; 11-01's copy of 171 GB with three reads took 31 min); local wall 7500 s, remote timeout 7200 s;
the cert must have 9000 s left. A drop is safe by construction: only `<name>.partial` files or verified finals exist;
a rerun re-hashes each final against its `.sha256` record and skips it only if equal, and rewrites a stale `.partial`.
Nothing gets its final name unless source sha256 == CFS sha256. Rev 9 sees no Slurm job here; the window is held for
the whole attached call, so no other window can open while it writes.

**Receipts.** `test_cfs_set1.py` (36 checks: the copy on small fixtures, including a drop mid-file and the resume,
and the launcher's gates; the FILES rows are checked against the 11-10 record) -> `test-cfs-set1.out.txt`.
`mutants_cfs_set1.py` (26 mutants, 20 killed, 6 declared survivors with reasons) -> `mutants-cfs-set1.txt`.
The OUT (`~/cov2d-data/cfs-set1/copy-<UTC>/`) is committed unread.
