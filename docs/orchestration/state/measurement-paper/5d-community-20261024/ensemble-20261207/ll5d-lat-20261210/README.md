# ens_ll5d_lat.py: binding candidate for the LL5D pilot part (C-LAT and the Δ_b^∪ builder)

**By:** the limitation-resolver lane, the module's author (`e606c056`, 2026-12-08), 2026-12-10. **For:** the
compute-director, who binds its sha256 into the LL5D pilot-part package's bound code list (the director's ruling of
2026-12-10: C-SURR and C-LAT run in the pilot-part job). **Second read:** Copilot via ibu-chi (the director's routing).

**DIRECTOR BINDING (2026-12-10):** the compute-director bound `ens_ll5d_lat.py` `a9b41ee6d98fccc962c0f0c52a885046fa9a18c2556ea80af87ab0463217eb60`, `test_ens_ll5d_lat.py`
`186e850ebaf2996022b981b932b65040bddf90ab1d05caa7749bd94228585bd6` and `ens_ll5d_lat_mutation.py` `99bb2636d6a4e3a1bc55d65b9662c170cbc97e888fc44813c95ae3c338855dca`, measured at `42d88003`, on second read 1
(READY-WITH-CHANGES) and its delta (READY). Condition: if the pilot-part package pins a `v2_f2d_grade` commit other
than `40112a3e7`, both scripts are re-run at that pin before the GO.

## The files (code commit `839f79ba4b4ab79bc4f09426d683b8b12c27b32f`)

| file | sha256 |
|---|---|
| `nd-unfolding/ensemble/ens_ll5d_lat.py` | `a9b41ee6d98fccc962c0f0c52a885046fa9a18c2556ea80af87ab0463217eb60` |
| `nd-unfolding/tests/test_ens_ll5d_lat.py` | `186e850ebaf2996022b981b932b65040bddf90ab1d05caa7749bd94228585bd6` |
| `nd-unfolding/tests/ens_ll5d_lat_mutation.py` | `99bb2636d6a4e3a1bc55d65b9662c170cbc97e888fc44813c95ae3c338855dca` |

The receipts here ran on a clean `git archive` of `839f79ba4b4ab79bc4f09426d683b8b12c27b32f`; each file's sha256 was checked equal to the checkout's
before this table was written.

## What it does, and what it does not

- `lateral_delta_union`: Δ_b^∪ = x^∪(endpoint 1) − x^∪(endpoint 0). For MINOS, each endpoint is rescaled by its
  X01 factor at the union cell's PARENT fine pT bin before the difference. Any other band refuses a scale.
- `check_lat` (C-LAT, ENSEMBLE §3.3 :488-491, §5 :592): Δ_b^∪ × volume summed into the parent fine cells, then U₁₆,
  against LL5D's 16-cell Δ_b, to ≤ 1e-12 as max|miss| / max|Δ_b|. A vanished band needs an exact zero. Anything but
  16 cells on both sides refuses.
- **"Relative" is defined here, not in §3.3.** §3.3 says "≤ 1e-12 relative" for C-LAT without a definition. This module
  adopts the grader's C-SURR convention, max over max. A cell far below the largest is therefore held to 1e-12 of the
  largest, not of itself.
- **C-LAT sees parent integrals only.** It re-sums into the parent fine cells, so a wrong split of Δ_b^∪ between a
  sliver and the rest of its parent passes it. That is §3.3's contract; C-UNION (b) is the control for the split.
- `side_union`: reads a side file's `union_xsec`. It refuses missing members, other fine or union edges (digests,
  then arrays), and a wrong shape.
- **Not here:** the sign ε_b and C-SURR. They are tier3-design's grader (`v2_f2d_grade.lateral_signs`,
  `surrogate_union`, `surrogate_c16_check`), bound separately. Revision 4.6's §3.3 changes concern those, not
  C-LAT (the change log, :861).

## Against the current declaration

The module was drafted against revision 4.2 (`94564ffe`). Every §3.3 hunk from `94564ffe` to revision 4.6
(`6fa3a6b2`) was read. They move the sign rule (k the first argmax, ε_b frozen per band) and C-SURR's sum check;
C-LAT is unchanged.

## The grader the tests use

The tests take `s1_assemble`, `fd_1b_score` and the grader from ONE commit, `40112a3e7` (tier3-design's pin,
2026-12-08), checked by the grader's blob `2fa3c6376be84771bb386ac60751b3af5d3eaa52`. The grader functions these tests call (`lateral_signs`,
`surrogate_union`, `surrogate_c16_check`, `union_to_fine`, `omega_mask`, `volume`, `shape_of`) are
byte-identical between `40112a3e7` and origin/main `7722f084` (each function's source compared). If the pilot-part
package binds a grader at another commit, re-run these tests at that pin before the GO.

**Re-run at the pilot part's grader pin (2026-12-10).** The LL5D pilot part binds the grader at `7722f084`
(`nd-unfolding/v2_f2d_grade.py`, blob `e9c096e3…`), not `40112a3e7`. Both scripts were re-run on a `git archive` of
#2004's head `6c27c60d`, whose three files are byte-identical to merged main `e0886ba5` (module `a9b41ee6…`, test
`186e850e…`, harness `99bb2636…`). In the test, only the `GRADER_COMMIT` and `GRADER_BLOB` lines were substituted
(`grader-pin-7722f084.diff`). Results: `tests-at-7722f084.txt`, 17 tests OK; `mutation-at-7722f084.txt`, 22 of 22
mutants killed by their named tests.

## Receipts

- `tests.txt`: 17 tests, OK (rc 0).
- `mutation.txt`: baseline 17 of 17, and 22 of 22 mutants killed, each by its NAMED test (rc 0). Each kill is
  labelled FAIL (an assertion) or ERROR (an unexpected exception). The one ERROR is the missing-members mutant, whose
  planted defect is the KeyError itself. The mutants cover:
  the MINOS rules (per endpoint, parent bin, required, other bands refused, shape); the endpoint order; the parent
  conservation (volumes, C order); the tolerance (constant and gate); the max-over-max convention (mean and per-cell
  denominators); the vanished band; the 16-cell refusal (including the empty pair); the side-file refusals,
  including missing members; and the MINOS band name.
- `syntax.txt`: Python 3.9 parses all three files.

**This round's test changes:**
- Three tests added: the tolerance edge, the max-over-max convention, and the shape refusal.
- The parent-bin test now drives the builder itself. The first mutation run showed it only checked a hand-built Δ, so
  a wrong parent map in the builder survived it (19 of 20). After the fix, 20 of 20.

## Second read 1 and what changed

Read by ibu-chi with Copilot CLI (model auto, which resolved to gpt-6-luna; a pinned stronger model was unavailable),
at `e38c9188`. Its verdict was READY-WITH-CHANGES, with no blocker. ibu-chi reproduced 16 OK and 20 of 20
independently. The report stays with the reader. The dispositions, in this lane's words:

- **Fixed.** An empty reference and U₁₆ passed C-LAT for any Δ_b^∪, and a 1-cell reference would broadcast. C-LAT now
  refuses anything but 16 cells on both sides; tested, with two mutants.
- **Fixed.** A side file missing a member raised KeyError, not the controlled refusal. It now refuses; tested, with a
  mutant.
- **Fixed.** The shape mutants were killed by numpy errors, not by the assertions. The silent cases (a 1-cell
  reference, a rescale one factor too long) now come first in their tests, so those mutants FAIL. The harness labels
  each kill.
- **Documented, unchanged.** C-LAT constrains parent integrals only, and "relative" is max over max (above). Both are
  §3.3's contract as this lane reads it.
- **Not a defect.** The reader thought the tests import a module other than the candidate. That was an artifact of
  its packet; ibu-chi's own run at the sha refutes it.

## Re-run

    LR_REPO=<a checkout holding 40112a3e7> python3 -B nd-unfolding/tests/test_ens_ll5d_lat.py
    LR_REPO=<same> python3 -B nd-unfolding/tests/ens_ll5d_lat_mutation.py
