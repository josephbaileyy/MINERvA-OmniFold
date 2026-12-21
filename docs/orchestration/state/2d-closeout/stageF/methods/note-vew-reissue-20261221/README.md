# note-vew-reissue-20261221: the records' V_EW paragraphs follow the KI-113 reissue

Joseph decided to replace the deposited (E_avail, W) covariance with the KI-113 reissue (DECISION-20261221-joseph-ki113-covariance-reissue.md). note-exec's #2499 replaces the file: covariance_eavailW.npz, sha256 9921a88a…, 10,081 bytes. This change makes `app_release_records.tex` agree with it. It follows the director's VEW-ROW-1221 rulings and two addenda. The edits are accuracy corrections that follow from Joseph's replace, so they fall under the standing OK.

## Records paragraphs changed (R-FIX-8..12 in records-move-ledger-20261122.md)

| paragraph | change |
|---|---|
| V_EW identity row | Now names 9921a88a…, `covariance_eavailW.npz`, 10,081 B, with producer `item4_reissue.py` at 5a5e0c48 and no batch job. The values change: λ_min 4.359104e-92 → 2.653361e-91, λ_max 1.488215e-77 → 1.488198e-77, both measured on omni-fleet; condition number ≈3.4e14 → ≈5.6e13; √Tr 4.4552e-39 → 4.4553e-39. "26 to 42" is unchanged. |
| :65 "Conditioning." | Gains one dating clause. This paragraph is not a base RECORD paragraph, so it needs no ledger row. |
| :89 "The projection to (Eavail,W)" | Gains a qualifier: the reissue projects V_Z with its statistical block rebuilt from the KI-113-corrected replicas; z-cv.npz is unchanged. |
| :91 "Conditioning, and why no rank is quoted" | The values change: λ_min and λ_max; ratio 2.9e-15 → 1.8e-14; condition number; "fifteen" → "fourteen" orders; count at 1e-12 36 → 40; count at nε 41 → 42; "36 is the count" → "40 is the count". |
| release schema, Provenance | "the job of V_EW" becomes "the producing revision of V_EW (item4_reissue.py at 5a5e0c48)". |
| release example, step 4 | The numbers are unchanged, because they are what z-cv.npz reproduces. One sentence is added: the reissue adds M δC_stat M^T and is not reproduced from z-cv.npz alone (the largest change in a cell's σ is 1.3%). |

## Sources

- **Spectrum.** Computed from the committed candidate `setA-completeness-20261212/rebuild/out-20261221/reissue-prepared/covariance_eavailW.npz` with `numpy.linalg.eigvalsh`.
  - It matches note-exec's independent numbers (numpy 1.26.4) and #2499's `_build_report.json`.
  - Retained counts at cutoffs 1e-1 … 0 come from PLAN-20260918 §16.1a's method (λ > λ_max·rc): 2/7/11/17/26/29/32/40/42/42/42, and numpy's nε gives 42.
  - Control: the shipped 94679d6d reproduces the PLAN table exactly (…/36/41/42/42; nε 41).
- **The 1.3%.** `item4_cz.json` readings.sigma_EW_change_pct_summary.max = 1.3147.

## Guard (check_note_records.py, VEW-ROW-P5-1221)

Four of the five paragraphs were the outputs of R-RENAME-1/7/8/9 (map M-20261127-V). P5 now lets an R-FIX supersede such an R-RENAME only if two things hold. First, the R-FIX itself holds. Second, the fixed paragraph still carries the rename: no old string prints, and every new string does. infra-247's second read of 474008dc found a bypass: only the last of several R-FIX rows on one paragraph was read. It also found two latent false-FAILs, for a chained map and for a new string that contains its old one. The guard now reads every holding R-FIX row, and it judges clause (2) against the map-only rename with the entries applied in order (commit 3ef227c9). `selftest-97636baf.txt` is the self-test receipt at the guard sha 97636baf, run on a clean tree: 54/54 fired, 8/8 silent, and all 7 mutants were killed.
