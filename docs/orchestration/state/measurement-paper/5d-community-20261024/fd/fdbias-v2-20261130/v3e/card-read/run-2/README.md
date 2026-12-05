# Package (b) run 2 (2026-12-05): v1.1, VALID PASS; the installed cards equal the tag's in both prof flavours

**The launch.** One launch of v1.1, bound by `DECISION-20261205-fdbias-cardread-v11-bound.md` (PR #1714) at
M = `dcd52d959ce02ecbc4fa438f928f6782beade87c`:
- crd-remote.py `73cf0c65` (BOUND), validate-crd.py `221d645e` (VBOUND), connect-crd.sh `8c6e04b4`, re-hashed in the
  clean launch worktree at M just before the launch;
- cov2d's `ACK-COV2D-LRCRD11-20261205T032654Z` (wrapper e95d1538, guard 1d12b1e2, GUARD CLEAR, launch by 04:26:54Z),
  on cov2d's FENCE CLEAR (fence-result `996e8be5`, re-run at main `8b2426f7`), and the director's GO;
- AC re-checked right before the launch. It launched at 03:27:21Z and ended at 03:27:27Z, with connector rc 0.

The session line (`crd-exit-line.txt`): `CRD-EXIT rc=0 transcript=VALID verdict=PASS err-bytes=0 out=ukOrR8`.

`out-crd.ukOrR8/` was committed unread at `e45a4019` under the D2 allowlist: SHA256SUMS plus the six files it lists,
all `shasum -c` OK. There was no quarantine. cov2d verified END from git objects, audited the clear text (no absolute
path, no directory entry name, no protected-path hit) and released the window at 03:30:53Z.

**listing.out** (`9cb388ad`), read after the commit:
- remote Python 3.6; both flavours `Linux64bit+3.10-2.17-c2-prof` and `Linux64bit+3.10-2.17-e17-prof` present;
- under each flavour's `GENIE-Generator/`, the three cards are regular files whose sha256 equal the tag's (step 0,
  `15f29561`): `config/CommonParam.xml` `36089e59…`, `config/G18_02b/ModelConfiguration.xml` `b84eec93…`,
  `config/G18_02b/TuneGeneratorList.xml` `8b805efc…`; MATCH `yes` for all six;
- COUNT 2 under each flavour: `config/G18_02b/` holds exactly those two regular files, as at the tag;
- `CRD VERDICT PASS -`, `CRD END`; listing.err empty; ssh rc 0.

The director verified listing.out from git (2026-12-05): MATCH yes ×6, COUNT 2 each, VERDICT PASS, no G18_02b numeric
value present. The output carries file hashes only, so V3E's seal is untouched.

**What it establishes.** The installed v3_00_04a G18_02b cards V3E binds (CommonParam, ModelConfiguration,
TuneGeneratorList) are byte-identical to GENIE R-3_00_04's in both prof flavours, and the tune directory holds nothing
else. The director accepted the outcome on 2026-12-05 and ruled Addendum 1's installed side ESTABLISHED for these three
cards (`../../ADDENDUM-1-DRAFT-20261202.md`). Splines stay deferred to the generation package (CR-2).
