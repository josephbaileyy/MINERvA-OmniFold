# FDBIAS Amendment V3E, Addendum 1 (draft, opened 2026-12-02; tag side filled 2026-12-03; installed side NOT ESTABLISHED after run 1, 12-04; v1.1 next)

**By** limitation-resolver. V3E (bound `c2d4e9b0`) asks for Addendum 1 "after the card probe and before generation: the
card and spline file paths and shas, by command, and the model class names", with no numeric parameters in its shared
text. **This file carries no numeric parameter value**, and the sealed card copies are never committed.

**Tune identity.** In v3_00_04a, `config/G18_02b` is the tune V3E binds as G18_02b_00_000. In GENIE R-3_00_04 a PP = 00
tune loads from the CMC directory, with no tune-named subdirectory (`v3e/card-probe/TUNE-RESOLUTION-20261202.md`,
sha256 `a2bddd7cf5e320a7…`). cov2d ruled YES as COVFIX's owner on 2026-12-02, having read V3E at `c2d4e9b0`.

**Package (a), the installed TuneId check: PASS.** On 2026-12-03 the one launch (`v3e/tuneid-check/run-1/`, committed
before it was read at `9d35553f`, PR #1685) printed `TID-EXIT rc=0 transcript=VALID verdict=PASS err-bytes=0`. The
installed TuneId.h (`61e3704d…`, src and include) and TuneId.cxx (`269d6395…`) equal GENIE R-3_00_04's in both prof
flavours. The director accepted it on 2026-12-03, and it clears V3E's TuneId condition.

## The cards at the public tag (step 0; the director's ruling CR-1 of 2026-12-03)

The card read is limited to config/G18_02b/ itself plus the top-level generic file V3E's CommonParam row needs (ruling
(b) of 2026-12-02). The tag `R-3_00_04` resolves to commit `15f29561b435fd7390cc35b5031a54100b703662`. Command:
`python3 -I v3e/card-read/step0/fetch-g1802b.py <sealed dir>` (sha256 `0d6fe853…`). It ran once, at 2026-12-03
19:37:18Z, and its stdout was committed before it was read (`v3e/card-read/step0/run/stdout.txt`, at `31ef09d8`):

| path at the tag | size (bytes) | sha256 |
|---|---:|---|
| `config/CommonParam.xml` | 13189 | `36089e5907c3a02a143146ea009089cec247fea1f984cb211385ed7535fe4eda` |
| `config/G18_02b/ModelConfiguration.xml` | 8380 | `b84eec936d4a6378925b57cb279eec2effad002906bea407bc7a1cb218368a00` |
| `config/G18_02b/TuneGeneratorList.xml` | 4305 | `8b805efc5d0f98200b7ff7509ca2a8c75686da1a83bab3aba920ed59e0c64f0c` |

## The model class names (step 0b)

Command: `python3 -I v3e/card-read/step0/extract-classes.py <sealed dir>` (sha256 `2b80ed0e…`). It prints only strict
`genie::Name` tokens from `type="alg"` parameters, never a parameter name, a Config selector or a value. It ran once,
and its stdout was committed before it was read (`v3e/card-read/step0/run-0b/stdout.txt`, at `0742df02`):
`EXTRACT PASS classes=24`.

- `config/CommonParam.xml`: BBA07ELFormFactorsModel, TransverseEnhancementFFModel.
- `config/G18_02b/ModelConfiguration.xml`: AhrensNCELPXSec, AivazisCharmPXSecLO, AlamSimoAtharVacasSKPXSec2014,
  BardinIMDRadCorPXSec, BergerSehgalCOHPiPXSec2015, BergerSehgalRESPXSec2014, DummyPXSec, EmpiricalMECPXSec2015,
  FGMBodekRitchie, GLRESPXSec, H3AMNuGammaPXSec, HNIntranuke2018, IMDAnnihilationPXSec, KovalenkoQELCharmPXSec,
  LwlynSmithQELCCPXSec, NNBarOscDummyPXSec, NuElectronPXSec, PaisQELLambdaPXSec, QPMDISPXSec, ReinDFRPXSec,
  RosenbluthPXSec.
- `config/G18_02b/TuneGeneratorList.xml`: EventGenerator.

(All are in the `genie::` namespace.) They agree with V3E §1's L1/L2 classification:
- the nuclear model `FGMBodekRitchie`;
- the 2p2h class `EmpiricalMECPXSec2015`;
- Berger–Sehgal resonance (`BergerSehgalRESPXSec2014`);
- the CCQE class `LwlynSmithQELCCPXSec`;
- the transport `HNIntranuke2018`.

## Pending

- **Package (b), the installed side: NOT ESTABLISHED** (the director, 2026-12-04). This is a NERSC hash check of these
  three files under each prof flavour of v3_00_04a against the shas above, plus a count of non-directory entries in the
  tune's directory (2 at the tag). It is built on package (a)'s bound pattern, with no copy and no NERSC write.
  - **Run 1, 12-04: NO-CANDIDATE from a path-layout design error; not a card verdict.** It used v1 at `cad44778`
    (`v3e/card-read/run-1/`, committed unread at `8d3bfd40`): `CRD-EXIT rc=0 transcript=VALID verdict=FAIL`. All three
    candidates were ABSENT under the c2-prof flavour, and the transcript stopped at the count phase, so the e17
    flavour was never examined. v1 looked for the cards at `<flavour>/config/…`. In the install, the GENIE source tree
    sits under `<flavour>/GENIE-Generator/`, the root package (a)'s PASS hashed under (`v3e/tuneid-check/run-1/`). No
    installed card was found, opened or hashed, and the seal is untouched. V3E's card condition stays open.
  - **Next: v1.1** (the director, 2026-12-04). CANDIDATES and COUNT_DIR take the `GENIE-Generator/` prefix, and the PINS
    keys stay tag-relative, mapped through the prefix. The harness fixtures are rebuilt on the real layout, with a case
    tying the prefix to package (a)'s proven tree root and a mutant that drops it. Then: full receipts, one delta-only
    read by codex-school2, the director's read, cov2d's fence on the new path list, and the director's GO. Until it
    passes, the table above is the tag's and not yet the installed product's.
- **Splines: deferred to the generation package** (the director, 2026-12-03, CR-2), per ruling (b): package (b) touches
  no spline. The generation job hashes the published `G1802b00000` files into its sealed log, and the session sees
  counts only. V3E §1's splines row and this addendum's spline row are filled from that record.
