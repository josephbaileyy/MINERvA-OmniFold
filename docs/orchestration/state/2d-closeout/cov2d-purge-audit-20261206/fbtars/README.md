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

The OUT folder (`~/cov2d-data/fbtars/hpss-<UTC>/`) is committed unread, except `bundle.tar` itself, which stays local.

## Receipts

- `test_cov2d_fbtars_hpss.py`: runs the script against a fake ssh/hsi/hpssquota/GNU tar. The receipt is
  `test-fbtars.out.txt`.
- `mutants_cov2d_fbtars_hpss.py`: one exact substitution per mutant, in a temp copy. The receipt is
  `mutants-fbtars.txt`, which lists two declared survivors with reasons.
