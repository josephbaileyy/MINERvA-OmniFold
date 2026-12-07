# HPSS second copy of IBUCOV-F fetch-bulk's 4 raw tars (cov2d, 2026-12-07)

**Why.** IBUCOV-F's fetch-bulk (`fetch-bulk-20261206T235621Z`, jobs 62744020/027/035/044) carried its products home in
4 transport tars (89 MB). On the director's ruling, the receipts PR (#1785, receipt commit `2cd97bc8`) records the tars
by sha in `tars.tsv` and does not commit them; the tars themselves stay in the local commit `f710ad58` and in
`~/ibucov-data/connects/fetch-bulk-20261206T235621Z/tar/`, both on the laptop. The director asked for a durable second
copy, and agreed on HPSS (about 0.02% of the 512 GiB quota). No CFS copy.

**What it reads.** Only the 4 local tars and two git records. Nothing on pscratch or CFS is read or written, so no
protected path is involved; the only remote state written is the HPSS directory
`/home/j/josephrb/ibucovf-fetchbulk-tars-20261206/` (plus a pilot file there, removed, and a `mktemp -d` under the login
node's `/tmp`, removed).

## The script

`cov2d_fbtars_hpss.sh <GO sha of the script> <cov2d window token> [--check-only]`. It runs only on the director's GO
for its sha, inside cov2d's held window. The steps, their order and the exit codes are in the script's header. In short:

1. **Local:** gates (GO sha, ssh, AC, window token, cert); the two records pinned by git blob id (`tars.tsv` blob
   `ce212a3e` at `2cd97bc8`, `SHA256SUMS` blob `a49fc847` at `f710ad58`). Each tar's size and sha256 must equal both
   records. One GNU-format bundle is built and re-hashed member by member.
2. **Remote:** a prep step (quota fits, the target names are absent, a put/get pilot round trip, GNU tar on the login
   node). Then the put to a `.part` name, hashcreate + hashverify, a read-back compared by `cmp` and sha256, and GNU
   `tar -tvf` of a second read-back. Only when all of these pass, `hsi mv` to the final name.

**Stdin.** The prep, hash, tar -tvf and rename steps are each a small script fed to `bash -s` on ssh's stdin. Every
`hsi`, `hpssquota` and `tar` call in them reads `/dev/null`; only the pilot put reads its own file. So no remote tool can
consume the rest of the script. The real-system evidence that `hsi` does not eat a `bash -s` script is B′'s own run
(`../protected-stream-20261206T181015Z/`: a stdin-fed script with bare `hsi` calls, every later step ran); the
redirect is defence in depth. The test's fakes drain stdin on every verb but put, which models the worst case; the
unchanged first draft (`b2d91060`) fails that test. Step 6 reports "listed" only when one `ls -l` row names the final
file with the bundle's size and the remote script reached its `MV-DONE` marker (from the director's review).
`mv.sh` runs `hpssquota` after the `mv` and the `ls -l`, under `set -e`, before `MV-DONE`. So if `hpssquota` fails
there, the run reports FAILED (rc 1, not "listed") although the rename has succeeded (agy's second read, minor;
the director: no change). **That FAILED means "look": the archive is then already at its final name.** Check it
with `hsi ls -l` before any rerun; a rerun would refuse, since the final name exists.

**Leftover pilot.** The prep refuses a target directory that already holds the archive, part or pilot name. The real
`hsi ls -l` may not list dot names, so a pilot `.fetch-bulk-tars-….put-pilot` left by an earlier failed run might not be
seen. That is harmless: the pilot put overwrites it and the pilot rm follows. The archive and part names have no dot
and are always seen.

## Committing the OUT (unread)

The OUT folder `~/cov2d-data/fbtars/hpss-<UTC>/` is committed unread. `bundle.tar` (89 MB, always present) and a
`readback.tar` kept after a failed compare are never committed. The copy into the repo takes only this explicit list
(a file that a run did not write is skipped):

```
run.log script-sha256.txt members.txt bundle.txt bundle.sha256 expected-tvf.txt rc.txt
prep.sh prep.txt prep.err put.txt put.err hash.sh hash.txt readback.err readback.txt
tvf.sh tvf.txt tvf.err tvf-names.txt tvf-check.txt mv.sh mv.txt
```

For example: `for f in <list>; do [ -f "$OUT/$f" ] && cp -p "$OUT/$f" "$DEST/"; done`. Before `git add`, check that
no file in `$DEST` is over 1 MB and that neither `bundle.tar` nor `readback.tar` is there. Stage `$DEST` by explicit
paths only. The folder's SHA256SUMS then lists the copied files, plus `bundle.sha256`, which holds the bundle's sha256
(the HPSS copy's sha256 is the same: step 4).

## Receipts

- `test_cov2d_fbtars_hpss.py` (37 checks, ALL PASS): runs the script against a fake ssh/hsi/hpssquota/GNU tar whose
  verbs drain stdin. The receipt is `test-fbtars.out.txt`.
- `mutants_cov2d_fbtars_hpss.py`: one exact substitution per mutant, in a temp copy. The receipt is
  `mutants-fbtars.txt`: 35 mutants, 31 killed, 4 declared survivors with reasons (sums-compare, prep-exit9, and the
  mutual backstops mv-rc and mv-done).
