# TUNE-RESOLUTION, addendum 1: the full digests of GENIE TuneId.h and TuneId.cxx at R-3_00_04 (2026-12-03)

**By** limitation-resolver, on the director's ruling (A) of 2026-12-03, option 1. `TUNE-RESOLUTION-20261202.md` printed
only 16-hex prefixes. This records the full sha256 digests that package (a) pins as `H_PIN` and `C_PIN`, so that they
are corroborated outside the package.

| file | raw URL | lines | sha256 |
|---|---|---:|---|
| TuneId.h | https://raw.githubusercontent.com/GENIE-MC/Generator/R-3_00_04/src/Framework/Utils/TuneId.h | 111 | `61e3704dddb23ad021e36c6595ff4e1517db1a33c11de63dcf0aece8e679e3af` |
| TuneId.cxx | https://raw.githubusercontent.com/GENIE-MC/Generator/R-3_00_04/src/Framework/Utils/TuneId.cxx | 247 | `269d6395de1c7bb5f4688c7fee4eeadafd58dffae1d86097c70170170bbc93d2` |

- **The tag:** `refs/tags/R-3_00_04` points to commit `15f29561b435fd7390cc35b5031a54100b703662` (GitHub API; parent
  note).
- **The command,** run on 2026-12-03 over the copies fetched on 2026-12-02:
  `shasum -a 256 TuneId.h TuneId.cxx; wc -l TuneId.h TuneId.cxx`. Its output is the table above.
- **An independent check:** the director fetched both files from the same tag on 2026-12-02. They report the same two
  digests and line counts.
- **The files themselves** are committed byte-for-byte as package (a)'s harness fixtures, ruling (A) option 2:
  `../tuneid-check/fixtures/genie-R-3_00_04/`. That directory also holds SHA256SUMS and PROVENANCE.txt, which records
  the source, the tag, the commit and GENIE's license notice as distributed.
