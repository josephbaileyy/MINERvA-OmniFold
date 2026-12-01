# Confirming Review of `change.diff` and `START_HERE.md`

Target guide: `/Users/josephbailey/codex-reports/lane-a4-20261201/router-read-3/START_HERE.md`  
Diff reviewed: `/Users/josephbailey/codex-reports/lane-a4-20261201/router-read-3/change.diff`  
Earlier read: `/Users/josephbailey/codex-reports/lane-a4-20261201/router-read-3/read2-report.md`  
Repository snapshot: `/Users/josephbailey/codex-reports/lane-a4-20261201/router-read-3/repo/` (`main` at `508492669`; tracked paths in `TREE-LISTING.txt`).

---

## 1. Status of Read 2's `PARTLY FIXED` Items and `WRONG` Statements

### Read 2 `PARTLY FIXED` items

1. **Read 2 Section 1, Item 1 (`Earlier Finding 1`: `build_all.sh` check explanations):** **FIXED**
   - **New text (`START_HERE.md:28-29`):** `"- **Build:** \`bash docs/analysis-note/build_all.sh\` builds all four. Its comments, in the header and beside each stage, explain what each of its checks guards."`
   - **Confirmation:**
     - Header comments (`docs/analysis-note/build_all.sh:11-81`) explain items 1–8 (`latexmk -g`, marker and source mtime checks, unresolved-reference log check, `check_body_pointers.py`, `--export-deposit`, `main_records.tex` and multiply-defined labels, and `check_note_records.py pin`).
     - Stage-side inline comments explain the remaining checks: `check_note_records.py probe` (`docs/analysis-note/build_all.sh:140-144`), `check_note_records.py entry-numbers` (`:146-153, 269-272`), `make_values_fived16.py --check` / `make_values_landed.py --check` / `make_supplemental.py --check` (`:155-168`), `check_dead_containment.py` (`:242-266`), `check_sec4_receipts.py` (`:275-280`), `check_frozen_numbers.py` (`:283-288`), `\fvpending` and `R06` PDF text checks (`:291-312`), deposit-export proofs (`:347-370`), and `check_posting_ready.py` (`:374-378`).

2. **Read 2 Section 1, Item 3 (`Earlier Finding 3`: `make_figures.sh` completeness / PET figures):** **FIXED**
   - **New text (`START_HERE.md:53-54`):** `"  - copied from a committed study, as the two PET-versus-GBDT comparison figures are (\`docs/analysis-note/PET_STUDY_SYNTHESIS.md\`). The other PET figures are made by \`make_figures.sh\`."`
   - **Confirmation:**
     - `docs/analysis-note/PET_STUDY_SYNTHESIS.md:33-36` copies two figure PDFs (`pet_gbdt_paired_differences.pdf` and `pet_gbdt_library_paired.pdf`, included in `docs/analysis-note/sec_pet_campaigns.tex:102, 111` and `docs/analysis-note/primer_body.tex:338`).
     - `docs/analysis-note/make_figures.sh:87-115` and `:158-166` generate and sync the other PET figures included in `pet_note.tex` (`docs/analysis-note/sec_pet.tex:71, 80, 96, 152, 159`: `pet_event_displays_energy_angle`, `pet_cardinality_withremnant`, `pet_vs_gbdt`, `pet_cloud_projection_validation`, and `pet_cloud_projection_xsec`, plus `pet_vs_gbdt_absolute` linked at `docs/analysis-note/app_history_pet.tex:83`).

### Read 2 `WRONG` statements

1. **Read 2 Section 2, `START_HERE.md:28-29` (second sentence):** **FIXED**
   - **New text (`START_HERE.md:28-29`):** `"Its comments, in the header and beside each stage, explain what each of its checks guards."`
   - **Confirmation:** `docs/analysis-note/build_all.sh:11-81` (header comments) and `docs/analysis-note/build_all.sh:126-168, 170-180, 241-312, 330-378` (comments beside each stage).

2. **Read 2 Section 2, `START_HERE.md:53` (now `START_HERE.md:53-54`):** **FIXED**
   - **New text (`START_HERE.md:53-54`):** `"  - copied from a committed study, as the two PET-versus-GBDT comparison figures are (\`docs/analysis-note/PET_STUDY_SYNTHESIS.md\`). The other PET figures are made by \`make_figures.sh\`."`
   - **Confirmation:** `docs/analysis-note/PET_STUDY_SYNTHESIS.md:33-36`, `docs/analysis-note/sec_pet_campaigns.tex:102, 111`, `docs/analysis-note/primer_body.tex:338`, `docs/analysis-note/sec_pet.tex:71, 80, 96, 152, 159`, and `docs/analysis-note/make_figures.sh:87-115, 158-166`.

---

## 2. Sentence-by-Sentence Check of `change.diff` Additions

- **Hunk 1 (`change.diff:11-12` / `START_HERE.md:28-29`):**
  - *"`- **Build:** `bash docs/analysis-note/build_all.sh` builds all four.`"* — **OK** (`docs/analysis-note/build_all.sh:112, 182-239`).
  - *"`Its comments, in the header and beside each stage, explain what each of its checks guards.`"* — **OK** (`docs/analysis-note/build_all.sh:11-81, 126-168, 170-180, 241-312, 330-378`).
- **Hunk 2 (`change.diff:21-22` / `START_HERE.md:53-54`):**
  - *"`  - copied from a committed study, as the two PET-versus-GBDT comparison figures are (`docs/analysis-note/PET_STUDY_SYNTHESIS.md`).`"* — **OK** (`docs/analysis-note/PET_STUDY_SYNTHESIS.md:23, 33-36`; `docs/analysis-note/sec_pet_campaigns.tex:93, 102, 111`; `docs/analysis-note/primer_body.tex:338`).
  - *"`The other PET figures are made by `make_figures.sh`.`"* — **OK** (`docs/analysis-note/make_figures.sh:87-115, 158-166`; `docs/analysis-note/sec_pet.tex:71, 80, 96, 152, 159`; `docs/analysis-note/app_history_pet.tex:83`).

VERDICT: PASS
