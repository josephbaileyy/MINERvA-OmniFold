# IBUCOV-P run 1: STOP on C-T2A at both tunes (2026-11-28, 21:03:03Z–21:03:14Z), recorded unrepaired

**The run:** from PR #1470's head `48d821e6cac7a21fee6fda7b2c39b22c41c7eb67` (`head.txt`), local, with all four thread
variables = 1, as the declaration's §6 then required. rc 8 (`rc.txt`); stderr empty.

**The record:** `ibucov_p.json`, sha256 `1e1b0a532abad25184c8be01c584d27240f419c9b8bae9cb78a7da46512f51c5`. It holds
the controls and the INVALID status at each tune. **It holds no reading and no IBU number.** The OmniFold controls run
first (§5), C-T2A failed, and no IBU estimate was put through `errors` or `score`.

| control | AR23 | G18 |
|---|---|---|
| C-PIN-IBUB, C-SEEDS, C-FLAT, C-ID, C-DELTA | pass | pass |
| C-OF (1e-12) | pass | pass |
| C-G7 (χ² relative difference against tol) | pass (1.8e-9 / 2.2e-3) | pass (1.0e-8 / 2.1e-3) |
| C-SA (1e-12) | pass | pass |
| **C-T2A (1e-10)** | **FAIL** | **FAIL** |

## Diagnosis (OmniFold only; the committed T2A-G2R record against this code's split)

**Differences at threads = 1:**

| quantity | AR23 | G18 |
|---|---|---|
| split totals (mean χ², ēᵀC⁺ē, tr(C⁺S)), max relative | 7.9e-9 – 8.1e-9 | 1.0e-8 – 1.2e-8 |
| mean-error share, relative | 4.9e-11 | 1.9e-10 |
| `b_k`, max relative (rank) / median | 6.6e-6 (196 of 204) / 1.5e-10 | 1.4e-6 (202 of 205) / 1.4e-10 |
| `f_k`, max relative (rank) / median | 6.8e-7 (203) / 1.9e-11 | 5.1e-7 (203) / 2.0e-11 |
| λ_k/λ_1, max relative (rank) / median | 2.7e-7 (202) / 2.0e-12 | 5.1e-7 (203) / 1.5e-12 |

**The committed record's own precision readout** (numpy eigh against scipy `evr`, `t2a_g2r_<T>.json` `precision`):

| quantity | AR23 | G18 |
|---|---|---|
| `lambda_rel_diff_max` | 1.0e-6 | 1.3e-6 |
| `max_d` | 1.3e-6 | 9.5e-7 |
| `split_rel_diff` (ēᵀC⁺ē, tr(C⁺S)) | 1.0e-8, 8.3e-9 | 1.8e-8, 2.9e-8 |

**What reproduces the record, and what does not:**
- With **no** thread variable set (OpenBLAS's default; numpy 1.26.4, scipy 1.15.2, OpenBLAS 0.3.23.dev,
  `MAX_THREADS=3`), both tunes reproduce at 1e-10, with no differing field.
- With `OPENBLAS_NUM_THREADS` = 2 or 3 and the other three at 1, the record still differs.

**The cause:** the eigensolve of C_T′ (κ ≈ 1e11) depends on the BLAS thread path. The differences sit at the record's
own precision scale and grow toward the weak ranks.

**The ruling (director, 2026-11-28): option (A).** Run in the committed record's environment (no thread variable set),
with every tolerance unchanged, and compute the IBU readings in that same environment. This is declaration §6
amendment 1. Option (B), loosening C-T2A after seeing the differences, was rejected.

**Files:** `ibucov_p.json`, `stdout.txt`, `stderr.txt` (empty), `rc.txt`, `start.txt`, `end.txt`, `head.txt`, and
`inputs.sha256` (the code and the two `blocks_g2r` copies, still `c060cb40…` and `55ad7cc4…`).
