# Correction to regions.json's caveat string (2026-12-05; records note, the record is not regenerated)

**The record.** `regions.json` (sha256 `5b333635650b120b849da879493596ce5a49f00e3d89c572010a755f4d00c88b`, unchanged) line 57, `regions.caveat`, reads: "field-standard
uncertainty: statistical and systematic universes, without the inflation, bias, response or run-period terms of the
reported covariance, and without a coverage test".

**The error.** "without the … bias … terms of the reported covariance" implies the reported covariance has a bias term.
It has none. The note says so at `docs/analysis-note/sec5_multidim.tex:58` ("the covariance includes no bias term")
and `:167` ("Both $\CrepTwoD$ and $\CrepFiveD$ omit a bias term estimated from these closures"), at main
`530ed746`.

**The correct reading** (the director, 12-05; it matches the note's R11 text): the field-standard uncertainty comes from
statistical and systematic universes and has no coverage test. It **omits the inflation, response and run-period terms
of the reported covariance; the reported covariance includes no bias term.**
<!-- absence-ok: "no coverage test" is this item's scoping (the director's 12-05 order); "includes no bias term" is the note's own statement, cited above (sec5_multidim.tex:58, :167) -->

**What changes.** No number, and no byte of `regions.json`. This note is the record of the corrected wording.
- `../README.md` is corrected in place.
- `../DESIGN.md:97-98` (the approved design) carries an erratum pointing here, and its bound sentence is kept as
  written.
- The string in `../regcov.py` is on the README follow-up list, not edited: editing it would change the code with no
  rerun.
