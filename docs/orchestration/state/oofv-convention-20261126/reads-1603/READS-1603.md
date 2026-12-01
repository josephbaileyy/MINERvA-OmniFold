# READS-1603: the neutral Grok round on PR #1603's four changed sentences, and the dispositions

**Gate:** the director's terms for #1603. It is one neutral Grok round on the changed sentences, the last read on the
paragraph.
**Run by** rewrite-helper. **Dispositions** are the director's rulings of 2026-12-01, written up by journal-editor.

## Run

- **Reader:** grok-4.7, reasoning high, read-only, fresh session. `grok/rc.txt` reads "rc=0", and `grok/err.txt` is
  0 bytes.
- **Inputs:**

| file | sha256 |
|---|---|
| main_note.pdf, built at `e10e4c6e` | `dec20a924a5009fec899916f3f96b21565c1a7dfb769ce4cd295d9c130a95be6` |
| OOFVC-DECLARATION.md, `git show e10e4c6e:` | `0f326b27b4fd…` |
| PTMC-DECLARATION.md, `git show e10e4c6e:` | `6d0a9a597fe8…` |

- The PDF's sha256 equals journal-editor's gate build at `e10e4c6e`.
- **Prompt:** `prompt.txt` states no premise. It asks what each "this reclassification" refers to, whether the first
  or last sentence says anything about how Ref. [7] produced its histograms, and whether anything is inconsistent with
  the records.
- **Output:** `grok/out.txt`, verbatim. The prompt, output and rc are byte copies (cmp-equal) of rewrite-helper's
  files. `SHA256SUMS.txt` lists every file.

## Findings and dispositions

| # | finding (Grok, quoted) | disposition (director, 2026-12-01) |
|---|---|---|
| Q1 | Both "this reclassification"s are "the 'If we count as signal…' operation: only the subset whose true muon is inside the reported pT–p∥ range" | **PASS.** No change. |
| Q2 | "Neither the first nor the last sentence says how Ref. [7] filled its histograms. … That matches the records." | **PASS.** No change. |
| Q3a | "Section 6 does over-assign the negative result to the released comparison code's full signal convention". The records call R an approximation to it: OOFVC-DECLARATION.md:177-178, "**Moved rows with a true muon outside the grid stay in the background** (the director's ruling 3). This is an approximation to MINERvA's truth-overflow handling." Also PTMC-DECLARATION.md:37, caveat (i) | **ACCEPT, as a factual scope fix.** sec6:23 becomes "…also has no identified cause, and the reclassification of Sec.~\ref{sec:results-benchmarks} does not account for it." That names what was tested. Grok's two-sentence version is declined, and Sec. 3.1 needs no matching change. The overclaim predates #1603: the v1 text "MINERvA Analysis Toolkit's signal convention does not account for it" made the same claim. |
| Q3b | "The defining sentence is also wider than R": the 7,644 rows "reconstructed outside the grid 'enter neither population'". Grok proposes a three-way-split rewrite of the Sec. 3.1 definition | **DECLINE, as in READS-1602 (4i). It goes on the follow-up list.** OOFVC-DECLARATION.md:159-162, verbatim: "**Rows reconstructed outside the grid are not appended.** Under MINERvA's in-grid numerator they appear in neither the numerator nor the denominator. For IBU the choice cannot matter: the result is s_K · denominator / Σ_i M_ij, and T cancels (§2.1). For E_R, appending them as misses would add rows that MINERvA's construction does not have." So R's handling of those rows follows MINERvA's in-grid construction, and the printed distances are the ones it produces. Grok's own wording, that "the OmniFold distance in the 'therefore' depends on it", refers to the alternative of appending them, which the record rejects. |

## Verification of the Q3a fix (mechanical, no model round, per the director)

- `OOFVC_CLAIMS` row 5 is rebound to the new sentence. It binds decl. 1.1:47, decl. 1.3's ruling-3 lines (177-178) and
  PTMC caveat (i) (line 37).
- Plants:
  - "reclassification of Sec." becomes "signal convention of MINERvA's released comparison code of Sec.",
  - the negation, "does not account for it." becomes "accounts for it.",
  - record plants on the ruling-3 "approximation" line and on PTMC caveat (i).
- A pdftotext phrase check shows the new sentence printed once and the old one not at all. The full gates and
  FROZEN-NUMBERS ran on the commit's pushed head. The results are in the PR.
