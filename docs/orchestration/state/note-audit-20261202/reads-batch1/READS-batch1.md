# READS-batch1: the two-family read of audit fix batch 1, and the dispositions

**Gate:** DECISION-20261202-note-stays-open-during-bens-read.md item 1. A change of meaning needs a two-family read
(Grok plus codex-school, from copied inputs). A pure clarity edit needs none.
**Run by** rewrite-helper on 2026-12-01. **Dispositions** are rewrite-helper's, under the director's rulings of
2026-12-02. They are written up here by journal-editor.

## Run

- **Prompt:** `prompt.txt`. It asks, for each of Items 1, 2, 3, 4 and 6, whether AFTER is supported by the cited
  records without claiming more, whether BEFORE is wrong or unsupported, and whether AFTER reads clearly. It asks for a
  verdict of ACCEPT, ACCEPT-WITH-FIX or REJECT.
- **Grok:** `grok/out.txt`, rc 0 (`grok/rc.txt`), stderr 0 bytes (`grok/stderr.txt`).
- **codex-school:** `gpt-6.2-sol`, reasoning effort high, sandbox read-only, session
  `01a234d9-b574-7130-b7d9-89eb2e80ba9c`. The output is `codex/out.txt`, and rc 0 is in `codex/rc.txt`.
  `codex/header.txt` holds lines 2-12 of the run's log, which is not committed (267,757 bytes).
- **Byte copies.** `prompt.txt`, `grok/out.txt`, `grok/rc.txt`, `grok/stderr.txt`, `codex/out.txt` and `codex/rc.txt`
  are cmp-equal to rewrite-helper's files. `inputs/DRAFT-EDITS.md.txt` is cmp-equal to the readers' `inputs/DRAFT-EDITS.md`.
  The `.txt` suffix keeps it out of the declaration scans. `SHA256SUMS.txt` lists every file here.
- **Inputs.** Each record and source the readers saw is blob-equal to `origin/main` at `d5c61173`, by `git hash-object`
  against `git rev-parse origin/main:<path>`:
  - `docs/analysis-note/sec4_higherdim.tex`, `sec5_multidim.tex`, `sec6_conclusions.tex`, `values_fived16.tex` and
    `records_r06_limitations.tex`.
  - `docs/orchestration/DECISION-20261020-joseph-nuwro-ch-claim.md`.
  - `docs/orchestration/state/release-zenodo-20261127/UPLOAD-MANIFEST.md`.
  - `docs/orchestration/state/measurement-scoping/pv-ladder/H2-DEFINITION-DECLARATION.md`.
  - `docs/orchestration/state/measurement-paper/5d-community-20261024/` `FD-RPD-DECLARATION.md`, `LL5D-DECLARATION.md`,
    `FD-CT-3B-REPORT.md`, `COV2D-DECLARATION.md` and `fd/receipts-rpd/run/readout/fd_rpd.json`.
  - `nd-unfolding/pv-ladder/h2_definition.py`.
  - The readers' `main_note.pdf` has sha256 `d37f99f88566ef0324b59f3b1e55bf6b1edea47fbecaf4f54fc8fde54deda3dd`, as
    rewrite-helper supplied it.

## Verdicts and dispositions

| item | Grok | codex | final text |
|---|---|---|---|
| 1, Table 5, 3D/4D Released | ACCEPT | ACCEPT-WITH-FIX: "are deposited" overstates the status, since UPLOAD-MANIFEST.md:3 says nothing was uploaded | codex's fix taken: "release package", not "deposited" |
| 2, sec5 run-period sentence | ACCEPT | ACCEPT-WITH-FIX: move the sentence to the end of the paragraph, so "this step" keeps the p∥ step as its referent | codex's move taken |
| 3, sec5:122 coverage draws | ACCEPT | ACCEPT-WITH-FIX: also align the earlier §5 wording that says the pseudo-experiments omit both | **deferred** (below) |
| 4, Table 5, NuWro | ACCEPT | ACCEPT-WITH-FIX: "weakens" in place of "depends on" | declined: at its frozen position the total-rate decision "would be undetermined" (DECISION-20261020:7-8), so "depends" holds |
| 6, sec4:72 stability | ACCEPT-WITH-FIX: the weighted population, and delete the unsupported sentence | ACCEPT-WITH-FIX: a weight fraction, not an event count | both readers' population taken. "Particularly sensitive" and its replacement "most … migrate" are deleted |

**Item 3 is deferred** (the director, 2026-12-02). The pins found a conflict that the batch did not address.
- sec5:49 says the V_F scaling "also enlarges sources the pseudo-experiments do not draw, such as shifts to
  reconstructed observables and the normalization".
- Those are the LL5D toys (FD-VF-ADDITION-DECLARATION.md:8, "the factor measures the toy spread relative to LL5D's
  rebuilt reference block"), and LL5D-DECLARATION.md:159-160 applies the lateral and normalization surrogates to them.
- Item 3 therefore goes to batch 2, paired with whatever the records support for sec5:49 (a wording change, or no
  change), with its own read.

**Clarity edits, no read** (DECISION-20261202 item 1):
- 7b, the Table 3 caption (the same population as item 6).
- 5, sec4:21, "the GENIE 2.12.10c build" with "the 2.12.10 cross-section tables" (`setup_genie.sh:25`, `:27`).
- 13, sec4:12, "the visible recoil energy carried by protons, pions, and photons" (§2's definition, `sec2_method.tex:48`).

## Bindings

`check_sec4_receipts.py`'s AUDIT1_CLAIMS binds each new sentence to its record. Sentence plants and record plants are in
its self-test.
