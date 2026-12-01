# Confirming Review of Revised `START_HERE.md` and `README-row.diff`

Target guide: `/Users/josephbailey/codex-reports/lane-a4-20261201/router-read-2/START_HERE.md` (commit `28f3aae8`)  
README change: `/Users/josephbailey/codex-reports/lane-a4-20261201/router-read-2/README-row.diff`  
Earlier read: `/Users/josephbailey/codex-reports/lane-a4-20261201/router-read-2/read1-report.md`  
Repository snapshot: `/Users/josephbailey/codex-reports/lane-a4-20261201/router-read-2/repo/` (`main` at `508492669`; tracked paths in `TREE-LISTING.txt`, 33,705 paths).

---

## 1. Status of the 10 items from `read1-report.md`

### Earlier findings (7 items)

1. **Earlier Finding 1 (`build_all.sh` check explanations; was `START_HERE.md:26`):** **PARTLY FIXED**
   - **Revised text (`START_HERE.md:28-29`):** `"- **Build:** \`bash docs/analysis-note/build_all.sh\` builds all four. Its header comments explain what each of its checks guards."`
   - **Assessment:** Replaced the incorrect pointer to `docs/analysis-note/README.md` with `docs/analysis-note/build_all.sh`, where the checks are actually explained. However, the header comments (`docs/analysis-note/build_all.sh:11-81`, before `set -euo pipefail` at line 82) only explain items 1–8 (`latexmk -g`, marker/source mtime checks, unresolved-reference log check, `check_body_pointers.py`, `--export-deposit`, `main_records.tex`/multiply-defined labels, and `check_note_records.py pin`). The remaining checks (`check_note_records.py probe` at lines 140–144, `check_note_records.py entry-numbers` at lines 146–153 and 269–272, `make_values_fived16.py --check`/`make_values_landed.py --check`/`make_supplemental.py --check` at lines 155–168, the `check_dead_containment.py` contract at lines 242–266, `check_sec4_receipts.py` at lines 275–280, `check_frozen_numbers.py` at lines 283–288, `\fvpending`/`R06` PDF text checks at lines 291–312, and `check_posting_ready.py` at lines 374–378) are explained in inline comments in the script body, not in the header comments.

2. **Earlier Finding 2 (`VALIDATION_LEDGER.md` cutoff; was `START_HERE.md:33-34`):** **FIXED**
   - **Revised text (`START_HERE.md:40-42`):** `"- **\`VALIDATION_LEDGER.md\`** (repository root) lists verified values, newest first, each with a link to its decision and its record. Its last measurement entry is dated 2026-10-24. Later results are traced through the records pinned by the generators above."`
   - **Assessment:** Drops `"Start there to trace a number"`, states that the last measurement entry is dated `2026-10-24` (`VL177` at `VALIDATION_LEDGER.md:3-11`), and directs readers to the records pinned by the generators (`make_values_fived16.py`, `make_values_landed.py`, alongside `values.tex`/`check_sec4_receipts.py` in the bullets above) for later results.

3. **Earlier Finding 3 (`make_figures.sh` completeness; was `START_HERE.md:41`):** **PARTLY FIXED**
   - **Revised text (`START_HERE.md:49-53`):**
     `"- \`docs/analysis-note/make_figures.sh\` records how most figures were made. Each install block names the record that produced the figure and the sha256 of the file it installed."`
     `"- A few figures are made otherwise:"`
     `"  - drawn by a script in the same folder, for example \`plot_fived16_correlations.py\`;"`
     `"  - copied from a committed study, as the PET figures are (\`docs/analysis-note/PET_STUDY_SYNTHESIS.md\`)."`
   - **Assessment:** Changed `"each figure"` to `"most figures"` and accounted for `plot_fived16_correlations.py` (`fived16_correlations.pdf`) and `PET_STUDY_SYNTHESIS.md`. However, calling the copied figures `"the PET figures"` contradicts `docs/analysis-note/PET_STUDY_SYNTHESIS.md:33-36` and `docs/analysis-note/make_figures.sh:87-115`: only the two `gbdt_comparison` PDFs (`pet_gbdt_paired_differences.pdf` and `pet_gbdt_library_paired.pdf`) are copied per `PET_STUDY_SYNTHESIS.md:33-36`, whereas the five other PET figures included in `sec_pet.tex` (`pet_event_displays_energy_angle`, `pet_cardinality_withremnant`, `pet_vs_gbdt`, `pet_cloud_projection_validation`, `pet_cloud_projection_xsec`) are run in `make_figures.sh:87-115`.

4. **Earlier Finding 4 (`docs/orchestration/MANIFEST.tsv`; was `START_HERE.md:56-58`):** **FIXED**
   - **Revised text (`START_HERE.md:69-72`):**
     `"- **\`docs/orchestration/MANIFEST.tsv\`** has a row for each record and receipt under \`docs/orchestration/\`. Some generated data files, such as \`.npz\` arrays, have none."`
     `"  - Its \`class\` column says whether a file is \`LIVE\`, \`ARCHIVAL\`, \`MACHINE\` (a receipt) or \`DEAD\`."`
     `"  - For some archival records, its \`canonical_successor\` column names what replaced them."`
   - **Assessment:** Accurately reflects that the 240 tracked paths under `docs/orchestration/` missing from `MANIFEST.tsv` are all `.npz` files, includes the `DEAD` class (`MANIFEST.tsv:561`), and qualifies `canonical_successor` as populated only for some archival records (10 of 234 `ARCHIVAL` rows).

5. **Earlier Finding 5 (lagging `*_STATUS.md` files; was `START_HERE.md:62-63`):** **FIXED**
   - **Revised text (`START_HERE.md:76-78`):**
     `"- \`2d-unfolding/\`, \`3d-unfolding/\` and \`nd-unfolding/\` hold the two-, three- and higher-dimensional analyses."`
     `"  - Each keeps a \`*_STATUS.md\` with its workstream's history."`
     `"  - Those files can lag the note. For the current result, follow the note's records rather than a STATUS file."`
   - **Assessment:** Explicitly warns that `*_STATUS.md` files can lag the note and directs readers to the note's records for the current result.

6. **Earlier Finding 6 (`publication/` and `docs/publication/` vs current Zenodo deposit; was `START_HERE.md:66`):** **FIXED**
   - **Revised text (`START_HERE.md:81-82`):** `"- \`publication/\` and \`docs/publication/\` hold the October release candidates and their checks. The current deposit's package is under \`docs/orchestration/state/release-zenodo-20261127/\` (above)."`
   - **Assessment:** Scopes `publication/` and `docs/publication/` to the October release candidates and checks, and points to `docs/orchestration/state/release-zenodo-20261127/` for the current deposit's package.

7. **Earlier Finding 7 (`ARCHIVAL` `canonical_successor`; was `START_HERE.md:85-86`):** **FIXED**
   - **Revised text (`START_HERE.md:101-102`):** `"- **Dated records in \`docs/orchestration/\`** whose \`MANIFEST.tsv\` class is \`ARCHIVAL\` are history. Where the row names a \`canonical_successor\`, read that instead."`
   - **Assessment:** Qualifies `"read that instead"` with `"Where the row names a canonical_successor"`, matching the 10/234 populated `ARCHIVAL` rows in `MANIFEST.tsv`.

### Earlier omissions (3 items)

8. **Earlier Omission 1 (`check_sec4_receipts.py` and provenance comments in `values.tex`/`values_inference.tex`):** **FIXED**
   - **Revised text (`START_HERE.md:37-39`):**
     `"  - \`values.tex\` and \`values_inference.tex\` carry comments that name the source of each number."`
     `"- **\`docs/analysis-note/check_sec4_receipts.py\`** runs in every build of this repository. It recomputes printed values in \`values.tex\`, \`sec3_twod.tex\`, \`appB_negweight.tex\`, \`appC_supplementary.tex\` and the primer from their committed receipts."`
   - **Assessment:** Both `check_sec4_receipts.py` and the source comments in `values.tex` and `values_inference.tex` are now documented.

9. **Earlier Omission 2 (current `RC11` Zenodo deposit and replay package under `docs/orchestration/state/release-zenodo-20261127/`):** **FIXED**
   - **Revised text (`START_HERE.md:66-67, 81-82`):**
     `"  - \`release-zenodo-20261127/\`: the replay package of the Zenodo deposit that Appendix D cites (\`rc11/\`, and \`UPLOAD-MANIFEST.md\`);"`
     `"The current deposit's package is under \`docs/orchestration/state/release-zenodo-20261127/\` (above)."`
   - **Assessment:** Explicitly locates `release-zenodo-20261127/`, `rc11/`, and `UPLOAD-MANIFEST.md`.

10. **Earlier Omission 3 (`main_records.tex` Part I `records_r01_intro.tex`–`records_r10_reproducibility.tex` and `app_provenance.tex`):** **FIXED**
    - **Revised text (`START_HERE.md:23-27`):**
      `"  - \`main_records.tex\`, the internal records document, never posted. Its Part I (\`records_r01_intro.tex\` to \`records_r10_reproducibility.tex\`) follows the note section by section. It holds detail moved out of earlier versions of the note, and a source comment beside each passage names where it came from. Its Part II holds the provenance of the records the note cites (\`app_provenance.tex\`, where the note's record citations resolve) and the note's history (\`app_history.tex\`)."`
    - **Assessment:** Explicitly documents Part I (`records_r01_intro.tex`–`records_r10_reproducibility.tex`), the moved supporting detail with source comments, and `app_provenance.tex`.

---

## 2. Statement-by-statement verdicts (`START_HERE.md` and `README-row.diff`)

### `README-row.diff`
- **Line 9:** `| Read the analysis note, trace its text, figures and numbers to their sources, and tell current material from history | \`START_HERE.md\`, a short reader's guide |` — **OK** (accurately summarizes `START_HERE.md:3-4` and links to `START_HERE.md`, the new file introduced in commit `28f3aae8`, added to the `## Where to start` table at `README.md:23-24`).

### Intro (`START_HERE.md:3-5`)
- **Lines 3–4:** *"This page is for a reader of the analysis note who wants to find where its text, figures and numbers come from, and to tell the current material from history. It quotes no result."* — **OK** (verified across `START_HERE.md:1-102`).
- **Lines 4–5:** *"For the full map, see `README.md`. For the routing that agents follow, see `AGENTS.md`."* — **OK** (`README.md:21-41`; `AGENTS.md:1-100`).

### `## The note` (`START_HERE.md:7-29`)
- **Line 9:** *"**Source:** `docs/analysis-note/`. The driver is `main_note.tex`."* — **OK** (`docs/analysis-note/main_note.tex:1-161`, `TREE-LISTING.txt`).
- **Lines 10–16:** *"It inputs `part1_intro.tex` to `part6_validity.tex`. Each part inputs one section file: `sec_intro.tex`: Introduction; `sec2_method.tex`: Data and unfolding methodology; `sec3_twod.tex`: Two-dimensional benchmark against MINERvA; `sec4_higherdim.tex`: Hadronic observables; `sec5_multidim.tex`: Five-observable cross section; `sec6_conclusions.tex`: Discussion and conclusions."* — **OK** (`main_note.tex:81-87`; `part1_intro.tex:2`–`part6_validity.tex:2`; `sec_intro.tex:1`, `sec2_method.tex:1`, `sec3_twod.tex:1`, `sec4_higherdim.tex:1`, `sec5_multidim.tex:1`, `sec6_conclusions.tex:2`).
- **Line 17:** *"The appendices are `appA_methods.tex` to `appD_reproducibility.tex`."* — **OK** (`main_note.tex:146-153`).
- **Lines 18–19:** *"A `.tex` file in that folder that `main_note.tex` does not reach belongs to another document (below) or is history."* — **OK** (all 57 top-level `.tex` files in `docs/analysis-note/` outside `main_note.tex`'s `\input` closure are reached by `pet_note.tex`, `main_primer.tex`, or `main_records.tex`, except the three unreached legacy files `app_guide.tex`, `app_negweight.tex`, and `sec_method.tex`).
- **Lines 20–22:** *"**The other documents built from the same folder:** `pet_note.tex`, the companion note on the point-cloud (PET) studies; `main_primer.tex`, a short orientation;"* — **OK** (`pet_note.tex:2, 22-23`; `main_primer.tex:2, 10-12`; `docs/analysis-note/README.md:5-9`).
- **Lines 23–27:** *"`main_records.tex`, the internal records document, never posted. Its Part I (`records_r01_intro.tex` to `records_r10_reproducibility.tex`) follows the note section by section. It holds detail moved out of earlier versions of the note, and a source comment beside each passage names where it came from. Its Part II holds the provenance of the records the note cites (`app_provenance.tex`, where the note's record citations resolve) and the note's history (`app_history.tex`)."* — **OK** (`main_records.tex:2, 62, 70-72, 78-80, 97-128`).
- **Lines 28–29 (first sentence):** *"**Build:** `bash docs/analysis-note/build_all.sh` builds all four."* — **OK** (`docs/analysis-note/build_all.sh:112, 182-239`).
- **Lines 28–29 (second sentence):** — **WRONG**
  - **Guide (`START_HERE.md:28-29`):** `"Its header comments explain what each of its checks guards."`
  - **Contradiction:** `docs/analysis-note/build_all.sh:11-81` (the header comments before `set -euo pipefail` at line 82) only explain items 1–8 (`latexmk -g`, marker/source mtime checks, unresolved-reference log check, `check_body_pointers.py`, `--export-deposit`, `main_records.tex`/multiply-defined labels, and `check_note_records.py pin`). The checks run at `docs/analysis-note/build_all.sh:140-168, 242-312, 374-378` (`check_note_records.py probe`, `check_note_records.py entry-numbers`, `make_values_fived16.py --check`, `make_values_landed.py --check`, `make_supplemental.py --check`, the `check_dead_containment.py` contract, `check_sec4_receipts.py`, `check_frozen_numbers.py`, the `\fvpending`/`R06` PDF text checks, and `check_posting_ready.py`) are explained in inline comments alongside those stages, not in the header comments.

### `## The numbers in the note` (`START_HERE.md:31-44`)
- **Lines 33–36:** *"**`docs/analysis-note/values*.tex`** hold the printed numbers. `values_fived16.tex` and `values_landed.tex` are generated by `make_values_fived16.py` and `make_values_landed.py`. Each generator reads the committed records it pins by sha256, and its `--check` fails if the committed file drifts from a fresh run."* — **OK** (`main_note.tex:9-12`; `values_fived16.tex:1`, `make_values_fived16.py:6, 30-160, 2503-2506`; `values_landed.tex:1`, `make_values_landed.py:6-14, 29-65, 305-308`).
- **Line 37:** *"`values.tex` and `values_inference.tex` carry comments that name the source of each number."* — **OK** (`values.tex:7-242`; `values_inference.tex:4-45`).
- **Lines 38–39:** *"**`docs/analysis-note/check_sec4_receipts.py`** runs in every build of this repository. It recomputes printed values in `values.tex`, `sec3_twod.tex`, `appB_negweight.tex`, `appC_supplementary.tex` and the primer from their committed receipts."* — **OK** (`build_all.sh:279-280`; `check_sec4_receipts.py:5-6, 1550-1887`).
- **Lines 40–42:** *"**`VALIDATION_LEDGER.md`** (repository root) lists verified values, newest first, each with a link to its decision and its record. Its last measurement entry is dated 2026-10-24. Later results are traced through the records pinned by the generators above."* — **OK** (`VALIDATION_LEDGER.md:3-11` for `VL177` dated `2026-10-24`; `make_values_fived16.py`, `make_values_landed.py`).
- **Lines 43–44:** *"**`docs/orchestration/registry/RESULTS-INDEX.tsv`** indexes results by record. It is generated by `tools/registry/results_index.py`."* — **OK** (`tools/registry/results_index.py:69-74`, `TREE-LISTING.txt`).

### `## The figures` (`START_HERE.md:46-53`)
- **Line 48:** *"`docs/analysis-note/figures/` holds the PDFs that the documents include."* — **OK** (`preamble.tex:46-48`, `TREE-LISTING.txt`).
- **Lines 49–50:** *"`docs/analysis-note/make_figures.sh` records how most figures were made. Each install block names the record that produced the figure and the sha256 of the file it installed."* — **OK** (`docs/analysis-note/make_figures.sh:169-750`).
- **Lines 51–52:** *"A few figures are made otherwise: drawn by a script in the same folder, for example `plot_fived16_correlations.py`;"* — **OK** (`docs/analysis-note/plot_fived16_correlations.py:1-24`, `appC_supplementary.tex:178`).
- **Line 53:** — **WRONG**
  - **Guide (`START_HERE.md:53`):** `"- copied from a committed study, as the PET figures are (`docs/analysis-note/PET_STUDY_SYNTHESIS.md`)."`
  - **Contradiction:** `docs/analysis-note/PET_STUDY_SYNTHESIS.md:33-36` copies only two figure PDFs (`pet_gbdt_paired_differences.pdf` and `pet_gbdt_library_paired.pdf`, included in `docs/analysis-note/sec_pet_campaigns.tex:102, 111` and `docs/analysis-note/primer_body.tex:338`). The other five PET figures included in `pet_note.tex` (`docs/analysis-note/sec_pet.tex`: `pet_event_displays_energy_angle`, `pet_cardinality_withremnant`, `pet_vs_gbdt`, `pet_cloud_projection_validation`, and `pet_cloud_projection_xsec`) are produced by `docs/analysis-note/make_figures.sh:87-115` and synced at lines `158-166`.

### `## Records and receipts` (`START_HERE.md:55-72`)
- **Lines 57–60:** *"**`docs/orchestration/`** holds the dated records: `DECISION-*`, `FINDING-*`, `RECORD-*`, plans, verdicts and handoffs. Two indexes route into them: `CATALOG.md`, by topic; its `## Current work` section is the place to start; `FINDINGS.md`, which indexes the findings."* — **OK** (`TREE-LISTING.txt`; `docs/orchestration/CATALOG.md:30-1946`; `docs/orchestration/FINDINGS.md:66-161`).
- **Lines 61–68:** *"**`docs/orchestration/state/`** holds the receipts, meaning the machine outputs of each run, with their inputs and hashes: `measurement-paper/5d-community-20261024/`: the five-observable measurement; `2d-closeout/`: the two-dimensional closeout, including the covariance fix (`covfix-20261122/`) and the records behind the note's figures (`stageF/methods/`); `release-zenodo-20261127/`: the replay package of the Zenodo deposit that Appendix D cites (`rc11/`, and `UPLOAD-MANIFEST.md`); `v2-20261130/`: the work started for a second version."* — **OK** (`TREE-LISTING.txt`; `docs/orchestration/MANIFEST.tsv:1054-1056`; `docs/analysis-note/appD_reproducibility.tex:8-10`; `docs/orchestration/CATALOG.md:260`).
- **Lines 69–72:** *"**`docs/orchestration/MANIFEST.tsv`** has a row for each record and receipt under `docs/orchestration/`. Some generated data files, such as `.npz` arrays, have none. Its `class` column says whether a file is `LIVE`, `ARCHIVAL`, `MACHINE` (a receipt) or `DEAD`. For some archival records, its `canonical_successor` column names what replaced them."* — **OK** (`docs/orchestration/MANIFEST.tsv:1-25505` has 25,504 rows vs 25,744 tracked `docs/orchestration/` paths in `TREE-LISTING.txt`, with all 240 unindexed paths being `.npz` files; `class` values are `MACHINE`, `LIVE`, `ARCHIVAL`, and `DEAD` at line `561`; 10 of 234 `ARCHIVAL` rows carry a non-empty `canonical_successor`).

### `## Code` (`START_HERE.md:74-83`)
- **Lines 76–78:** *"`2d-unfolding/`, `3d-unfolding/` and `nd-unfolding/` hold the two-, three- and higher-dimensional analyses. Each keeps a `*_STATUS.md` with its workstream's history. Those files can lag the note. For the current result, follow the note's records rather than a STATUS file."* — **OK** (`2d-unfolding/2D_OMNIFOLD_STUDY_STATUS.md`, `3d-unfolding/3D_OMNIFOLD_STATUS.md`, `nd-unfolding/ND_OMNIFOLD_STATUS.md`, `TREE-LISTING.txt`).
- **Lines 79–80:** *"`omnifold_nn/` is the vendored OmniFold package, used by the PET studies. `unbinned_unfolding/` and `MINERvA101/` hold the edited files of the upstream packages."* — **OK** (`README.md:12-17, 93`; `TREE-LISTING.txt`).
- **Lines 81–82:** *"`publication/` and `docs/publication/` hold the October release candidates and their checks. The current deposit's package is under `docs/orchestration/state/release-zenodo-20261127/` (above)."* — **OK** (`TREE-LISTING.txt` has no post-October files under `publication/` or `docs/publication/`; `docs/analysis-note/appD_reproducibility.tex:8-10`).
- **Line 83:** *"`reproduction/s5p/` replays the joint five-dimensional generator tests."* — **OK** (`reproduction/s5p/README.md:3-24`).

### `## What is history` (`START_HERE.md:85-102`)
- **Lines 87–89:** *"**Removed material** is kept at pushed `evidence/*` tags, recoverable with `git show <tag>:<old-path>`. `docs/POST_PUBLICATION_REORG_PLAN.md` lists each removal and its tag. `docs/orchestration/CATALOG.md`, `## Frozen pre-compaction evidence`, maps old paths to tags."* — **OK** (`docs/POST_PUBLICATION_REORG_PLAN.md:8-10`; `docs/orchestration/CATALOG.md:2298-2340`).
- **Lines 90–91:** *"**`nd-unfolding/pet/`** holds diagnostic, simulation-only studies. None of them adopts a product. Its `README.md` names the record where each campaign ends."* — **OK** (`nd-unfolding/pet/README.md:6-19`).
- **Lines 92–94:** *"**The joint five-dimensional generator campaign (s5p) is finished.** Its end is recorded in `docs/orchestration/DELIVERY-20261006-s5p-campaign-terminal.md`, and its run records are in `docs/orchestration/state/s5p/`."* — **OK** (`docs/orchestration/DELIVERY-20261006-s5p-campaign-terminal.md:1, 21`; `TREE-LISTING.txt`).
- **Lines 95–99:** *"**Inside `docs/analysis-note/`:** `archive/2026-08-23-pre-restructure/` holds the frozen PDFs from before the August restructure; `history-cuts/` holds text cut from earlier versions; `records-reorg/` holds the tooling of the November records reorganization; `release-package-20260922/` holds a September package that was never shipped (its README says so)."* — **OK** (`docs/analysis-note/archive/2026-08-23-pre-restructure/README.md:1-14`; `docs/analysis-note/records-reorg/README.md:1-20`; `docs/analysis-note/release-package-20260922/README.md:1-11`; `TREE-LISTING.txt`).
- **Line 100:** *"**`docs/sep-09-presentation/`** holds the materials of the 2026-09-09 talk."* — **OK** (`docs/sep-09-presentation/DECK.md:1`).
- **Lines 101–102:** *"**Dated records in `docs/orchestration/`** whose `MANIFEST.tsv` class is `ARCHIVAL` are history. Where the row names a `canonical_successor`, read that instead."* — **OK** (`docs/orchestration/MANIFEST.tsv:3, 20-28`).

---

Summary: 2 `PARTLY FIXED` items in Section 1 and 2 `WRONG` statements in Section 2.

VERDICT: FAIL (4 findings)
