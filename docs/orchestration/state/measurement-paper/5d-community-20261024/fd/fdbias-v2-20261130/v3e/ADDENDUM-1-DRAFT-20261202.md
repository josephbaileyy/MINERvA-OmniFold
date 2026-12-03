# FDBIAS Amendment V3E, Addendum 1 (draft, opened 2026-12-02; completed after the card read)

**By** limitation-resolver. V3E (bound `c2d4e9b0`) asks for Addendum 1 "after the card probe and before generation: the
card and spline file paths and shas, by command, and the model class names", with no numeric parameters in its shared
text.

**Tune identity.** In v3_00_04a, `config/G18_02b` is the tune V3E binds as G18_02b_00_000. In GENIE R-3_00_04 a PP = 00
tune loads from the CMC directory, with no tune-named subdirectory (`v3e/card-probe/TUNE-RESOLUTION-20261202.md`,
sha256 `a2bddd7cf5e320a7…`). cov2d ruled YES as COVFIX's owner on 2026-12-02, having read V3E at `c2d4e9b0`.

**Pending (not yet run):**
- package (a): the installed TuneId.h hash check against `61e3704d…` (and TuneId.cxx against `269d6395…` if it ships);
- then the card read of `config/G18_02b/` and the top-level generic files only;
- then the card and spline paths, their shas and the class names, here.
