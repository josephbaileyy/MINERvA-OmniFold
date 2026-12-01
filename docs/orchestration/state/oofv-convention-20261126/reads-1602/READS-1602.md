# READS-1602: the codex-school read of PR #1602's definition sentence, and the dispositions

**Gate:** the director's terms for #1602. One codex-school read checks whether the PTMC passage's "the production
convention" now maps clearly to the new sentence "Our production convention instead subtracts these events as
background."
**Run by** rewrite-helper. **Dispositions** are the director's rulings of 2026-12-01, written up by journal-editor.

## Run

- **Reader:** codex-school2, `gpt-6.2-sol`, reasoning effort high, sandbox read-only, session
  `01a23307-a718-7c83-bcc9-c92d096e6ac8`. The header is in `codex/header.txt`, and rc 0 is in `codex/rc.txt`.
- **Inputs:**

| file | sha256 |
|---|---|
| main_note.pdf, built at `0174d65d` | `adeca2c354f0e76796d2bfdf2ac389f2aba4e44cd24ea8acee35777ec4b21a28` |
| OOFVC-DECLARATION.md, `git show 0174d65d:` | `0f326b27b4fd…` |
| PTMC-DECLARATION.md, `git show 0174d65d:` | `6d0a9a597fe8…` |

- The PDF's sha256 equals journal-editor's gate build at `0174d65d`.
- **Prompt:** `prompt.txt` asks four questions with no premise:
  1. the referent of "This convention therefore";
  2. the referent of "with this counting convention";
  3. the meaning and definition site of "the production convention";
  4. agreement with the records.
- **Output:** `codex/out.txt`, verbatim. The prompt, output and rc are byte copies (cmp-equal) of rewrite-helper's
  files. `SHA256SUMS.txt` lists every file.

## Findings and dispositions

| # | finding | disposition (director, 2026-12-01) |
|---|---|---|
| 3 | "The production convention" is defined by "Our production convention instead subtracts these events as background.": "The exact label is repeated, so a careful reader has a clear referent. No fix needed." It agrees with OOFVC sec. 1.1, "background, subtracted" | **PASS.** This was #1602's purpose. No change. |
| 1, 2 | Both "This convention therefore" and "with this counting convention" resolve to R, but "A careful reader could take 'This convention' to mean the full MINERvA rule". Codex suggests "this in-range reclassification" | **ACCEPT, in a follow-up PR on #1602's merge.** The changes are "This reclassification therefore …" and "… with this reclassification and with one shared refinement …". The misreading codex names points to MINERvA's rule, not to the new production sentence, so #1602 did not introduce it. #1602 merges as the one sentence. |
| 4(i) | The R description, "count as signal those of these events whose true muon is in the reported … range", is broader than PTMC sec. 0, where some rows "enter neither population" | **DECLINE.** PTMC-DECLARATION.md:32-34, on r3's record: of the **544,162** in-grid-true νμ CC background entries, **536,518**, reconstructed in a cell of the grid, are appended to the selected signal, and **7,644**, "reconstructed outside the grid, enter neither population". Those 7,644 fall in no measured reco bin under either convention, so no printed quantity is misread. |
| 4(ii) | "The MINERvA Analysis Toolkit counts …" could be read as establishing what Ref. [7] used. OOFVC sec. 1.1 says "Parity with the 2021 publication's final production histograms has not been established." | **ACCEPT, in the same follow-up PR, as an accuracy fix in the record's own words.** The sentence becomes "MINERvA's released comparison code counts the selected …", bound to OOFVC-DECLARATION.md:47 ("this is the convention of MINERvA's released comparison code"). That line covers all three sources. |

## Follow-up (not in #1602)

- (1), (2) and (4ii) go in one PR on #1602's merge, with the edits, plants and rebinds set out above, the full gates
  plus FROZEN-NUMBERS, and one neutral Grok round as the last read on the paragraph.
- Flagged by journal-editor for the director, outside these rulings: sec6_conclusions.tex:23, "MINERvA Analysis
  Toolkit's signal convention does not account for it", carries the same attribution as 4(ii).
