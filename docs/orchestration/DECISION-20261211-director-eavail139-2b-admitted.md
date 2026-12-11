# DECISION 2026-12-11: 139.57 MeV S1 2b (U-C) admitted on G3 + G5 + C-ZERO-SEED

Decided by the director (director-bailey, 2026-12-11; operational and design scope delegated by Joseph, 2026-11-30
(c)). Written up by the ens-build lane at the director's request. The admission's place was fixed by
`DECISION-20261208c-director-eavail139-2a-admitted-2b-own-job.md` ruling 3 (2b is its own U job, "U-C") and by
`state/v2-20261130/eavail139/admission-2b/ADMISSION-2B.md` §1 (on `ALL PASS`, "the lane reports the run receipt to
the director, who records 2b's admission").

## The ruling, verbatim

> 2b ADMISSION: ADMITTED. I verified admission-2b/receipts/run-20261209/gate/stdout.txt:454 at 258a4217 (on main):
> "ALL PASS 2b-admission (G3 175 universes, G5 100 seed products, C-ZERO-SEED 80 pairs)".

## The evidence

- **The job.** U-C, `62880831` `eav139_u1c`, COMPLETED 0:0
  (`state/v2-20261130/eavail139/binding-u1/receipts/fetch-uc-20261209/sacct-job.txt:1`). The fetch is in the same
  directory.
- **The gate.** `admission-2b/eavail139_2b_gates.py` at code head `b4c9b77b0c0e1fcc1c7848d622227f363b20844b`
  (`receipts/run-20261209/head.txt`) ran from 2026-12-09T09:59:29Z to 09:59:37Z with rc 0
  (`receipts/run-20261209/gate/{start_utc,end_utc,rc}.txt`). It printed 454 lines, the last being
  "ALL PASS 2b-admission (G3 175 universes, G5 100 seed products, C-ZERO-SEED 80 pairs)"
  (`receipts/run-20261209/gate/stdout.txt:454`). The receipt was committed in `258a4217`.
- **The review.** The 2b package's receipts commit `2888e954` (60 tests OK; 84/84 mutants killed at `e02442ea`) and
  read r1 (`admission-2b/reads/r1/`).

## What it allows, and what it does not

- As ADMISSION-2B.md §1 fixes it: S1's order-4 assembly may use the 175 universes and the 80 + 20 seed products at
  139.57 MeV, and C-ZERO-SEED's pass allows the zero seed term to be printed (EAVAIL139-V1-DECLARATION.md §4).
- It is NOT the ENSEMBLE's 139 production. The ensemble's `139` members run in the reference-free mode under C-INPUT
  against `inputs-139.sha256` (ENSEMBLE-DECLARATION.md §0.1). That manifest and the arrays are separate work.
- Like 2a's admission, it authorizes nothing else.
