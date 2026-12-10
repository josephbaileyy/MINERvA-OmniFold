# ens_ll5d_lat.py: binding candidate for the LL5D pilot part (C-LAT and the Δ_b^∪ builder)

**By:** the limitation-resolver lane, the module's author (`e606c056`, 2026-12-08), 2026-12-10. **For:** the
compute-director, who binds its sha256 into the LL5D pilot-part package's bound code list (the director's ruling of
2026-12-10: C-SURR and C-LAT run in the pilot-part job). **Second read:** Copilot via ibu-chi (the director's routing).

## The files (code commit `0b70f2c7287904d03d14ad311f05fc6e368ec083`)

| file | sha256 |
|---|---|
| `nd-unfolding/ensemble/ens_ll5d_lat.py` | `1c5d1ea4e1a8860ad046870d81a36d8ab7f223cfea777d7a7aca4571b4f97c87` |
| `nd-unfolding/tests/test_ens_ll5d_lat.py` | `531ee1aa7492a5966389d40d366b2dac6eb0d2d5e3ec33ea8b2d9e9ccb38ec4e` |
| `nd-unfolding/tests/ens_ll5d_lat_mutation.py` | `060234c5abc9c2d3c4287a84a99d7f3ca9572593cd887fb5bb66605e9361e4d8` |

The receipts here ran on a clean `git archive` of `0b70f2c7287904d03d14ad311f05fc6e368ec083`; each file's sha256 was checked equal to the checkout's
before this table was written.

## What it does, and what it does not

- `lateral_delta_union`: Δ_b^∪ = x^∪(endpoint 1) − x^∪(endpoint 0). For MINOS, each endpoint is rescaled by its
  X01 factor at the union cell's PARENT fine pT bin before the difference. Any other band refuses a scale.
- `check_lat` (C-LAT, ENSEMBLE §3.3 :488-491, §5 :592): Δ_b^∪ × volume summed into the parent fine cells, then U₁₆,
  against LL5D's 16-cell Δ_b, to ≤ 1e-12 as max|miss| / max|Δ_b|. A vanished band needs an exact zero.
- `side_union`: reads a side file's `union_xsec`, refusing other fine or union edges (digests, then arrays) or shape.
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

## Receipts

- `tests.txt`: 16 tests, OK (rc 0).
- `mutation.txt`: baseline 16 of 16, and 20 of 20 mutants killed, each by its NAMED test (rc 0). The mutants cover:
  the MINOS rules (per endpoint, parent bin, required, other bands refused, shape); the endpoint order; the parent
  conservation (volumes, C order); the tolerance (constant and gate); the max-over-max convention (mean and per-cell
  denominators); the vanished band; the shape refusal; the side-file refusals; and the MINOS band name.
- `syntax.txt`: Python 3.9 parses all three files.

**This round's test changes:**
- Three tests added: the tolerance edge, the max-over-max convention, and the shape refusal.
- The parent-bin test now drives the builder itself. The first mutation run showed it only checked a hand-built Δ, so
  a wrong parent map in the builder survived it (19 of 20). After the fix, 20 of 20.

## Re-run

    LR_REPO=<a checkout holding 40112a3e7> python3 -B nd-unfolding/tests/test_ens_ll5d_lat.py
    LR_REPO=<same> python3 -B nd-unfolding/tests/ens_ll5d_lat_mutation.py
