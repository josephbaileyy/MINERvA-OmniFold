# How GENIE R-3_00_04 resolves a tune ID to a config directory (2026-12-02; the source answer for the V3E-wording question)

**By** limitation-resolver, under the director's ruling of 2026-12-02. Scope: GENIE's generic tune-resolution mechanism
only. **No file under any `config/G18_02*` was opened, and no page giving G18_02a/02b parameter values or predictions
was read.** The only files read are GENIE's `TuneId.h` and `TuneId.cxx` at tag R-3_00_04, fetched from the public
repository:
- https://raw.githubusercontent.com/GENIE-MC/Generator/R-3_00_04/src/Framework/Utils/TuneId.h (111 lines, sha256
  `61e3704dddb23ad0…`);
- https://raw.githubusercontent.com/GENIE-MC/Generator/R-3_00_04/src/Framework/Utils/TuneId.cxx (247 lines, sha256
  `269d6395de1c7bb5…`).

The tag ref `refs/tags/R-3_00_04` points to `15f29561b435fd7390cc35b5031a54100b703662` (GitHub API).

## The mechanism, quoted

`TuneId.h:46`: "The typical tune name in neutrino mode is : Gdd_MMv_PP_xxx". The name must match (`TuneId.cxx:143`)
`^([A-Za-z]+)(\d{2})_(\d{2})([a-z])_([a-z0-9]{2})_([a-z0-9]{3})$`. Group 5 is `PP` (TunedParamSetId) and group 6 is `xxx`
(FitDataSetId).

`TuneId.h:68-70`:
```
  // A tune can be a simple configuration of models or the ouput of a complete tuning procedure
  // This changes the position the tune files are stored so we need a quick way to know this
  bool   OnlyConfiguration()   const  { return (TunedParamSetId() == "00") ; }
```

`TuneId.cxx:117-120`:
```
string TuneId::TuneDirectory   (void) const {

  string dir = CMCDirectory() ;
  if ( ! OnlyConfiguration() ) dir += "/" + Name() ;
```

`TuneId.cxx:237-241` (CheckDirectory):
```
  if ( ! OnlyConfiguration() ) {
    if ( ! utils::system::DirectoryExists( TuneDirectory().c_str() ) ) {
      LOG("TuneId", pWARN) << "No " << Name() << " subdirectory found in " << CMC() ;
      return false ;
    }
  }
```

## What it means for `G18_02b_00_000`

- The name parses to CMC `G18_02b` with PP = `00`, so `OnlyConfiguration()` is true.
- `TuneDirectory()` is then `CMCDirectory()`, that is `<config>/G18_02b`, **with no `/G18_02b_00_000` appended**.
- CheckDirectory requires the tune-named subdirectory only when PP ≠ `00`.
- So in R-3_00_04, a `G18_02b_00_000` run loads its tune files from `config/G18_02b/` itself, and a
  `G18_02b_00_000` subdirectory is neither expected nor checked. This matches what card-r2 observed (`config/G18_02b`
  present, no `G18_02b_00_000` subdir) and explains r2's failure: line 91 required a directory GENIE never uses for a
  PP = 00 tune.

## What remains an inference

- **That UPS product `genie v3_00_04a` is built from GENIE tag R-3_00_04.** The `a` is read as a UPS build revision.
  This is not checked against the product's own sources. A later package could confirm it by hashing the installed
  `TuneId.h` against the sha above. That is a file outside `config/`, but it is on NERSC, so it needs its own design,
  ack and GO.
- Whether this resolution is within V3E's binding and cov2d's consent ("G18_02b (v3_00_04a, G18_02b_00_000)") is for
  COVFIX's owner (cov2d) and the director. This note supplies only the mechanism.
