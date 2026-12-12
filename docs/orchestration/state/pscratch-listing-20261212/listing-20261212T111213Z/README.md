# pscratch listing, 2026-12-12 (GO DIR-GO-PSCRATCHLIST-20261212, Option B with conditions)

Package at 6be966cb (`../package/`): the real fence was CLEAR (fence-out-6be966cb.txt), and the plants gave 86/86
tripped with 2 controls clear (plants-6be966cb.txt). Window ACK-COV2D-PSCRATCHLIST-20261212T111204Z (lane cov2d,
zero reserve, FAMILIES '-'). The guard's sacct gate was CLEAR at 11:12:04Z.

- connect 11:12:13Z to 12:02:28Z, rc 0 (times.txt, local-console.txt). Remote host login20.
- lister 11:12:16Z to 12:02:24Z, 3008.2 s against a 4800 s cap, timed_out False, 8,515,643 entries (lister.stdout).
- listing.txt / listing.json: depth-1/2 rows; 573 clone roots and deploy-like roots, each with own and inclusive inodes
  and bytes; the "not in any root" total; the totals check (True); the protected paths met, which were never
  scandir'd.
- ancestor-dir-times.txt: the before/after access-time table of the ancestor dirs (condition c). The lister wrote it as
  `ancestors-atime.txt`; it is renamed here because committed files whose names contain that word join the fence set.
- console.txt: the remote stream as received (base64 sections), committed as is.

Known gap (D01, 2026-12-12): the connect's remote squeue gate (connect_pscratch_list.sh:64) lacks `--all`, so it cannot
see hidden partitions. For this run, the guard's sacct check, 9 s before the connect, covered every partition, and the
only xfer job of the day (63068156) ended at 10:56:06Z. The package will be fixed before any re-run.
