# Package (a) v2.2 TuneId check: run 1 (the one launch)

**By** limitation-resolver, 2026-12-03. This record was committed before anyone read `listing.out`.

- **GO:** the director, 2026-12-03, for ONE launch of `tid-remote.py`
  f531579fb962bcf041108182b024882fe4d80e93e03b3df8e2b2e33d137fe9da, `connect-tid.sh`
  d18bf060ac6dfc953286eab4a38d2b32d27f8955126ee66047f2782be50b0901 and `validate-tid.py`
  b9e51b52c3b1aba879bd29d260a780d040085076248bd8b718337e04ceef4bf5. The package was reviewed at 40ff0a9d (#1683).
- **Fence and ack:** cov2d's fence PASSED at 18:10:58Z. The ack was `ACK-COV2D-LRTID-20261203T185102Z` (guard rev 5,
  wrapper ea6e8d0a, GUARD CLEAR, lane lr), with launch-by 2026-12-03T19:51:06Z.
- **Pre-launch gates,** checked in the launching shell at 18:51:41Z:
  - the worktree at 40ff0a9d2217f4540f28c44e4f67273f8d0a0bdd was clean;
  - `pmset` read exactly "Now drawing from 'AC Power'";
  - the three shas above matched;
  - the parent directory was empty.
- **Command:** `caffeinate -i bash connect-tid.sh f531579fb962bcf041108182b024882fe4d80e93e03b3df8e2b2e33d137fe9da <parent>`,
  run from the package directory once. It exited 0 at 18:51:47Z.
- **Session line,** verbatim (`tid-exit-line.txt`): `TID-EXIT rc=0 transcript=VALID verdict=PASS err-bytes=0 out=divmXj`
- **`out-tid.divmXj/`:** the connector's OUT, copied byte for byte (`diff -rq` clean; `shasum -c SHA256SUMS` all OK). Its
  SHA256SUMS sha256 is recorded in the commit message and in the END to cov2d.
