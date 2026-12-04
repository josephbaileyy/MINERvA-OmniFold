# Package (b) run 1 (2026-12-04): VALID FAIL NO-CANDIDATE, a path-layout design error, not a card verdict

**The launch.** One launch of v1 (crd-remote.py `93ebe131` = BOUND, validate-crd.py `221d645e` = VBOUND,
connect-crd.sh `c7397434`). It ran from the clean worktree at `cad44778`, on cov2d's `ACK-COV2D-LRCRD-20261204T005235Z`
(wrapper e95d1538, guard rev 6, GUARD CLEAR, launch by 00:58:00Z) and the director's GO. AC was re-checked at 00:52:55Z.
It launched at 00:53:05Z, ended at 00:53:10Z, with connector rc 1.
- The session line (`crd-exit-line.txt`): `CRD-EXIT rc=0 transcript=VALID verdict=FAIL err-bytes=0 out=GBHBGw`.
- `out-crd.GBHBGw/` was committed unread at `8d3bfd40` under the D2 allowlist: SHA256SUMS plus the six files it lists,
  all `shasum -c` OK. There was no quarantine.
- cov2d verified END and released the window at 00:56:26Z.

**listing.out** (`d0177b5b`), read after the commit with the director's OK:
- all three candidates ABSENT under `Linux64bit+3.10-2.17-c2-prof`;
- then `CRD VERDICT FAIL NO-CANDIDATE` at the count phase.

There are no MATCH or COUNT lines. The e17 flavour was never examined.

**The cause** (the lane's reading, accepted by the director). v1's CANDIDATES and COUNT_DIR were the tag's
source-relative paths (`config/…`), placed directly under the flavour directory. In the UPS install, the GENIE source
tree sits under `<flavour>/GENIE-Generator/`. Package (a)'s VALID PASS (`../../tuneid-check/run-1/out-tid.divmXj/
listing.out`) hashed `<flavour>/GENIE-Generator/src/Framework/Utils/TuneId.{h,cxx}` under both of these flavours. The
harness fixtures were built on the same wrong layout, so no case could catch it.

**The director's rulings (2026-12-04):**
- (1) The installed side is NOT ESTABLISHED: neither a pass nor a fail of the cards. No installed card was found, opened
  or hashed, and the seal is untouched. V3E's card condition stays open.
- (2) v1.1. CANDIDATES and COUNT_DIR take the `GENIE-Generator/` prefix, and the PINS keys stay tag-relative, mapped
  through the prefix. The fixtures are rebuilt on the real layout, with a case asserting the prefix equals package (a)'s
  proven tree root and a mutant that drops it. Then: full receipts, one delta-only read by codex-school2, the
  director's read, cov2d's fence on the new path list, and the director's GO.
- No relaunch of v1.

**The lesson:** derive install paths from a proven run, never from the source layout.
