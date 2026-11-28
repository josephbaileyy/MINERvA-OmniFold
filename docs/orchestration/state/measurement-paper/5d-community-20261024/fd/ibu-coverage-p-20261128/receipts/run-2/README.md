# IBUCOV-P run 2: the readings (2026-11-28, 23:21:14Z–23:21:41Z) — APPROXIMATE

**Every IBU label here is APPROXIMATE: OmniFold's matrix, OmniFold's null, OmniFold's Δ_b(T).** Not citable for a
coverage statement about IBU; nothing from this study goes into the note (director, 2026-11-28). The matched answer is
IBUCOV-F's.

**The run:** from #1470's committed head `0e8486c6483c8665da5837d9c92280d65509a71b` (`head.txt`), under declaration §6
amendment 1. All four thread variables were unset: `env -u OMP_NUM_THREADS -u OPENBLAS_NUM_THREADS -u MKL_NUM_THREADS
-u VECLIB_MAXIMUM_THREADS`, the environment of OmniFold's committed T2A-G2R record. Its environment record:
- python 3.12.2, numpy 1.26.4, scipy 1.15.2;
- openblas64 0.3.23.dev, `MAX_THREADS=3`.

rc 0, status OK, stderr empty. The mutation receipt on these sources is `../mutation.txt` (57/57).

**The record:** `ibucov_p.json.txt` (the script's `ibucov_p.json`, byte for byte), sha256
`c15a8f4893cdc9413e380a2a5a505f2240d28fb8906bc83fb9b75221a6f7c8e9`. The inputs are in `inputs.sha256`, with the
`blocks_g2r` copies at `c060cb40…` and `55ad7cc4…`.
- **Why `.txt`:** cov2d's condition 3 keeps every IBU reading out of shared text outside the ibu-coverage folders.
  `tools/registry/results_index.py` reads only `.json` under its roots (rule R2). Under the plain name it would copy
  this record's values into RESULTS-INDEX.tsv, RESULTS-POPULATION.tsv and `docs/analysis-note/records_results_index.tex`.
- This follows T2A-G2R's `.json.txt` records (`fd/receipts-cov2d/g2r/t2a/c0/`).

**Every control passes at both tunes.** That includes C-T2A at 1e-10. C-G7's χ² relative difference is 9.7e-9 (AR23)
and 2.1e-8 (G18), against a tolerance of about 2e-3.

## The readings (R4, side by side; descriptive, nothing tested)
<!-- absence-ok: scoping of the declared R4 table (IBUCOV-P-DECLARATION.md section 3): it applies no test between methods by design -->

| tune | method | joint count of 300 (k_J) | mean χ²/ndf ± SE | flagged cells | spread-alone median p̂ | spread-alone χ²/ndf | T2A mean-error share |
|---|---|---|---|---|---|---|---|
| AR23 (ndf 204) | OF | 0 (190) | 16.41 ± 0.16 | 2 | 0.673 | 16.74 | 0.823 |
| | IBU10 | 0 (190) | 33.97 ± 0.57 | 10 | 0.660 | 35.19 | 0.280 |
| | IBU5 | 0 (190) | 20.68 ± 0.30 | 1 | 0.667 | 21.31 | 0.474 |
| G18 (ndf 205) | OF | 0 (192) | 25.03 ± 0.41 | 1 | 0.653 | 25.82 | 0.871 |
| | IBU10 | 0 (192) | 34.56 ± 0.62 | 16 | 0.640 | 36.02 | 0.305 |
| | IBU5 | 0 (192) | 23.55 ± 0.38 | 5 | 0.653 | 24.38 | 0.543 |

**R3 per ndf, ēᵀC⁺ē / tr(C⁺S):**

| method | AR23 | G18 |
|---|---|---|
| OF | 13.50 / 2.91 | 21.81 / 3.23 |
| IBU10 | 9.53 / 24.44 | 10.54 / 24.02 |
| IBU5 | 9.81 / 10.87 | 12.80 / 10.75 |

**The labels, as declared:**
- At AR23 and G18: "IBU10 UNDER-COVERS UNDER OMNIFOLD'S C_T′ (APPROXIMATE: OMNIFOLD'S MATRIX, OMNIFOLD'S NULL,
  OMNIFOLD'S Δ_b(T))" and "IBU5 UNDER-COVERS UNDER OMNIFOLD'S C_T′ (APPROXIMATE: OMNIFOLD'S MATRIX, OMNIFOLD'S NULL,
  OMNIFOLD'S Δ_b(T))".
- OmniFold: its committed UNDER-COVERS verdict, reproduced (C-G7).

## What this does and doesn't say (as sent to the director, verbatim)

By the declaration's §4 and nothing more:
- Against the covariance and null built for OmniFold, IBU's post-surrogate errors at K=10 and K=5 also have 0/300 joint
  containments at both tunes.
- OmniFold's mean χ² is mostly mean error (T2A share 0.82 / 0.87). IBU's is mostly spread at K=10 (0.28 / 0.31) and
  about even at K=5 (0.47 / 0.54). In other words, IBU's errors exceed C_T′ largely through scatter that OmniFold's
  matrix doesn't hold, which a matrix built for IBU would include.
- So these labels can't be read as "the failure is (or isn't) OmniFold-specific." That needs (F)'s own IBU covariance
  and null. Here the APPROXIMATE grade likely overstates IBU's undercoverage relative to (F); that direction is not
  measured. <!-- absence-ok: the director-approved scoping text (verbatim, as ruled 2026-11-28); 'not measured' scopes this APPROXIMATE grade against IBUCOV-F, the declared matched test that is to come -->
- No cause is stated.

<!-- absence-ok: the paragraph above is the director-approved scoping text (verbatim, as ruled 2026-11-28); 'not measured' scopes this APPROXIMATE grade against IBUCOV-F, the declared matched test that is to come -->

**Routing (director):** committed here beside `../run-stop-1/`. tune-generator's read ban is extended to
`fd/ibu-coverage-p-*/` and `fd/ibu-coverage-f-*/` before the merge. Nothing goes to tune-generator or the COVFIX lane.
