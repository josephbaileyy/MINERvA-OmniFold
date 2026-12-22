# V_F in version 2: the three band factors are carried from 135 MeV

By tier3-design, 2026-12-22. Records the director's ruling of 2026-12-22 (about 03:28Z), before the 139.57 MeV C_e is computed.

**CITABLE FOR:** which factors version 2 uses, and the noise check below.
**NOT CITABLE FOR:** the size of the pion-mass effect on the factors, or any coverage statement.

## The ruling

- Version 2 forms C_e^infl = L C_e Lᵀ with the factors measured at 135 MeV: 1.0912 (eigenmodes 1–4), 1.2924 (5–8) and 2.9774 (9–16). They are not derived again.
- **Full precision:** 1.0912132646494956, 1.29239214321498 and 2.977418559678081, from `docs/orchestration/state/ben-b-20261124/blocks5d-20261124/record/blocks5d.json` (sha256 `c465768b490acc96515c5340585b8ff1f14735254f269af605ffaf182ae521f9`, field `fluctuation.trigger`).
- L and the eigenmode ranks come from version 2's own C_e.
- This is the construction that `../eavail139/v1-declaration/EAVAIL139-V1-DECLARATION.md` section 3 calls Option R.
- **Label:** "Band factors derived from pseudo-experiments run on the 135 MeV version of this analysis."
- Where the text describes the factors, it also says that we expect the pion-mass effect to largely cancel and have not measured it. Measuring it is that declaration's Option F, a rebuild of the pseudo-experiments at 139.57 MeV (about 74 node-h). I found it planned, with no run.
  Search: V_F 139, C_e_infl 139, phi 139, Option F (LL5D at 139.57) @ 06351d6468a9a807c2cc5871e5312e0dae76f269

The factors are ratios: the pseudo-experiments' spread over the reference matrix, both at 135 MeV. That is why the effect should largely cancel.

## The check

**Question.** The 135 MeV reference used 50 statistical replicas and version 2 uses 2,000. If the factors came from noise in those 50 replicas, they should not be carried.

**Answer: noise in the 50 replicas does not explain them.** `phi_checks.py` gives, in `phi_checks.txt`:

| case | modes 1–4 | modes 5–8 | modes 9–16 |
|---|---|---|---|
| factors in use | 1.091 | 1.292 | 2.977 |
| mean from noise, measured statistical share | 1.000 | 1.000 | 1.002 to 1.005 |
| largest of 400 draws, the same share | 1.001 | 1.007 | 1.052 |
| mean from noise, statistical variance raised by 1.6 | 1.000 | 1.000 | 1.004 to 1.012 |
| mean if every mode were purely statistical | 0.560 | 0.906 | 2.342 |

**Limits of the check:**
- The correlations of the statistical block are assumed (0, −0.2 between neighbours, 0.3), not measured.
- It tests this one source of noise. It says nothing about the pion mass.

## Files

- `phi_checks.py` reads two committed files and refuses any other sha256: `s1_assembly.json` (81e5ef3f…) and `fd_data_product_cpl_C_e.csv` (222c4dd4…).
- It replaces three scripts that read a scratch folder. Its output equals theirs at the printed digits.
