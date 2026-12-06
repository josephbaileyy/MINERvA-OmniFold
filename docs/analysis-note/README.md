# Publication deliverables and completion plan

This directory builds three audience-specific documents, and one internal records document, from shared sources:

| Deliverable | Driver | Purpose |
|---|---|---|
| Analysis note | `main_note.tex` | Complete technical and validation record of the scalar (GBDT) analysis |
| PET note | `pet_note.tex` | Companion note: point-cloud (PET) method development, split from the analysis note on 2026-10-12 |
| Primer | `main_primer.tex` | Short internal orientation |
| Records document (internal, never posted) | `main_records.tex` | The analysis note's records since 2026-10-21: provenance of the records it cites, fixed identities and audit record, test-suite discipline, superseded values and withdrawn results. The note cites it as `NoteRecords2026` (`technote.bib`), by tag or heading |

**Retired: the short paper.** `main_paper.tex` (the short paper), retired 2026-11-21:
`git show evidence/short-paper-retired-45402896:docs/analysis-note/main_paper.tex` (`main`'s tag; likewise
`paper_body.tex` and the figures `paper_fig1_validation.pdf`, `fd_g_fig_ratio.pdf`, `paper_fig_deformation.pdf` under
`figures/`). The rewrite branch's tag `evidence/short-paper-retired-a54f255e` holds the same five paths, with a
different `paper_fig1_validation.pdf` blob. Development branch `origin/draft/methods-short-20261109`. The removal
records are in `docs/POST_PUBLICATION_REORG_PLAN.md`, *Family short paper, 2026-11-21* (the rewrite branch) and
*Family short paper, 2026-11-21 (main)*. Mentions of the paper elsewhere in this directory are historical.

Build and containment checks run together:

```bash
bash build_all.sh
```

`build_all.sh` must produce all four PDFs and prove that struck values reach only the records
document and the PET note: not the posted analysis note or the primer. The records
document is built last, because its references into the note resolve through `main_note.aux`. The PDFs are generated outputs; the tracked sources and figures in this
directory are the publication inputs.

If biber exits with code 2 and no error line, right after "Found BibTeX data source", the shared biber-darwin unpack cache is broken (2026-12-06). Rebuild with `PAR_GLOBAL_TMPDIR` set to a fresh private directory of your own, remove that directory by its literal path afterwards, and leave the shared cache alone, because other sessions may be running biber.

**Manual checks (not run by CI or `build_all.sh`).** Run these by hand when you touch the figure or file named,
because they need an environment CI does not have:
- **fig:eavailWband** (`figures/eavailW_band.pdf`):
  `bash docs/orchestration/state/s5p-eavailw-pin-20261202/check_eavailw_current.sh <figenv/rootmpl3108 python> <figenv/pdfedit python>`.
  It regenerates the figure from its committed inputs through both recorded producers and must print `CHECK PASS`. A
  deliberate redraw changes the expected digests: re-install through `make_figures.sh` and update the check's record
  in the same change.

## Scope of this plan

This page is navigation, not evidence or authorization. It records publication
work that can proceed without inspecting a covariance-derived significance;
scientific states and decisions live in the routed `OI-*` records and receipts.

## Priority while the scalar-5D work is active

Put most effort into protecting and completing the scalar-5D covariance and response-robustness
critical path. Use parallel publication capacity on the five packages below. A useful allocation is
approximately 70% critical-path support and 30% covariance-independent publication preparation.

### 1. Fix the inference contract before reading significances

- Name the primary generator-comparison statistic and the covariance projection it consumes.
- Fix the tested projections, bin masks, rank/inversion treatment, and generator set before reading
  covariance-derived significances.
- Prefer a global test on the full `(E_avail, W)` plane. Treat the high-`E_avail`, high-`W`
  region as localization after the global comparison unless its boundaries have an independently
  documented, pre-data origin.
- State how data-selected localization and any multiple comparisons will be handled.
- Define what each possible result can support: a global discrepancy, descriptive localization,
  method validation only, or no covariance-dependent claim.

This is a prospective analysis contract, not permission to calculate or quote a new significance.

### 2. Make the paper figures ready to receive the adopted covariance

- Rework the 2D reproduction figure so the uncertainty comparison and a ratio or residual panel are
  visible rather than described only in prose.
- Put physical bin ranges and fully specified color-bar quantities on the joint
  `(E_avail, W)` figure instead of exposing only bin indices.
- Reserve a single, traceable interface through which the adopted scalar-5D covariance supplies
  projected bands, correlations, and test statistics.
- Keep central values visually distinct from uncertainty-dependent annotations so a provisional
  plot cannot be mistaken for the final result.
- Reflow the PRL draft so the headline figure is part of the argument rather than isolated after the
  references.

### 3. Assemble the compact validation supplement

The paper should point to a small, quantitative validation package containing:

- lower-dimensional marginal anchors;
- injected-shape closures for every added observable;
- iteration and classifier-family stability;
- detector migration, phase-space support, and acceptance diagnostics;
- detector-response-mismatch robustness, once its governed result lands; and
- the exact distinction between estimator validation, uncertainty coverage, and physics adoption.

Do not convert an open coverage or response question into a passing statement by summary. The
supplement must inherit the controlled state of each source result.

### 4. Prepare the public result package

Define the release schema before the final numbers are available:

- reporting bin edges and canonical flattened-bin ordering;
- central-value and covariance object names, units, and normalization;
- projection matrices and row-index maps;
- provenance metadata and digests;
- generator predictions used by the paper; and
- one minimal example that reproduces a published projection from the released trunk.

The released covariance and every lower-dimensional product should be mechanically traceable to the
same adopted scalar-5D object.

### 5. Support provenance at the projection boundary

Close the routed projection-receipt gap before producing publication projections. In particular,
`OI-129` requires the projected covariance itself to be digested after the output file is closed and
the stored row-index object to be read back and checked independently of the in-memory array that
wrote it. Do not retrofit immutable historical receipts; make the next projection self-verifying.

## Paper work to defer until the scientific result lands

Do not finalize:

- the headline significance or generator interpretation;
- a title or abstract that presupposes the covariance outcome;
- the final high-`E_avail`, high-`W` claim strength;
- covariance-dependent conclusions in the note, primer, or paper; or
- a publication-results tag.

If the covariance is adopted and the response study supports the result, the paper can lead with the
localized generator discrepancy. If the uncertainty is adopted but weakens that discrepancy, lead
with the completed five-observable measurement and treat the localization descriptively. If no
candidate becomes adoptable, the external paper is not a completed cross-section result and should
not imply otherwise.

## Source map

| Need | Read or edit |
|---|---|
| Full note driver and section ordering | `main_note.tex` |
| PET note driver and section ordering | `pet_note.tex` |
| Primer driver and narrative | `main_primer.tex`, `primer_body.tex` |
| Shared measured-value macros | `values.tex` (all builds); `values_inference.tex` (joint-test numbers) |
| Where each topic lives (the note's own map, "Where to find it") | `sec_intro.tex` |
| 2D validation, including fixed-truth coverage | `sec_validation.tex`, `app_response_mismatch.tex` |
| Scalar higher-dimensional central values | `sec_3d.tex` (`E_avail`, `q3`), `sec_eavailw.tex` (`W`, the `(E_avail,W)` plane) |
| Five-axis estimator validation, model dependence, 5D coverage, adopted 5D covariance | `sec_5d.tex` |
| Calibrated joint generator tests (complete record; the article's Sec. VI is a summary of it) | `sec_joint.tex`, numbers in `values_inference.tex` |
| Uncertainty construction and inference rules | `sec_systematics.tex`, `app_statmethods.tex` (general methods and the 2D comparison), `app_statmethods_nd.tex` (N-D and inference) |
| PET diagnostic studies and the full-event `C_stat` construction (the PET note since 2026-10-12) | `sec_pet.tex`, `sec_pet_campaigns.tex`, `app_cstat.tex`; the PET note's records and audit trail `app_provenance_pet.tex`, `app_history_pet.tex` |
| The analysis note's pointer to the PET note | `app_pet_pointer.tex` (keeps the `sec:pet` label) |
| References between the two notes (by section title) | `\notesec`, `\petsec` in `preamble.tex` |
| Guide to the appendices (methods, release and code, and where the records are) | `app_guide.tex` |
| Struck values, withdrawn arguments, superseded constructions (the only file allowed `\dead{}` in each strike-carrying build) | `app_history.tex` (records document, `main_records.tex`; out of the posted note since 2026-10-21), `app_history_pet.tex` (PET note) |
| Provenance tags of the records the note cites (cited as `Ref.~\cite{NoteRecords2026}, \texttt{tag}`) | `app_provenance.tex` (records document) |
| Record parts of the release and codebase appendices (identity table, audit record, test-suite discipline) | `app_release_records.tex`, `app_codebase_records.tex` (records document); the reader parts stay in `app_release.tex`, `app_codebase.tex` |
| Proof that the records move lost nothing, that every citation dropped by the thinning (DECISION-20261022) is listed with a target that exists, and the pin of its citation | `check_note_records.py` (probe and `--self-test`, run in the canonical checkout, where P8 reads THIN_BASE; `pin` and `--self-test-pin`, run by `build_all.sh`), `records-move-ledger.md`, base inventory `docs/analysis-note/records-inventory-base.json` |
| Generated figure inputs | `figures/`, `make_figures.sh` |
| Build and containment behavior | `build_all.sh`, `test_build_all.py`, `check_dead_containment.py`, `check_body_pointers.py` |

Before changing a claim or measured value, follow the evidence route in the repository `AGENTS.md`.

## Relationship to repository organization

Broad layout moves are deferred until after the publication-results freeze; see
`docs/POST_PUBLICATION_REORG_PLAN.md`. Until then, prefer small front doors such
as this one, accurate source maps, and removal of duplicated paper prose.
