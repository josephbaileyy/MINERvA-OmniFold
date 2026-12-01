# READS-1601: two-family meaning read of PR #1601's PTMC passage, and the dispositions

**Gate:** DECISION-20261201-ptmc-note-sentence "Gates before merge", the two-family meaning read of the built PDF.
**Run by** rewrite-helper. **Dispositions** are the director's rulings of 2026-12-01, written up by journal-editor.

## Inputs (both readers saw the same four files)

| file | sha256 |
|---|---|
| main_note.pdf, built at `ca7a1adf` | `a34c401a59e56dc8b32f03e819a61d06372ec4a626a8450680463852ed2bd1be` |
| score.json.txt (rescore-20261201) | `d8d2c166a0239b82fbb9fd180913377bd72fda315400b76daae7b3aa8ce7140c` |
| PTMC-DECLARATION.md | `6d0a9a597fe853c580452e94af659aac1f9aaa1cf6a8eed4ddfea9b25588c3ef` |
| DECISION-20261201-ptmc-note-sentence.md at `ca7a1adf` | `88f1524e7d64b1728806883387c1b02b353a4e2cd234a8561cfe1017d8851111` |

The PDF's sha256 equals journal-editor's own build at `ca7a1adf`.

## Readers

- **Grok:** grok-4.7, high, read-only. Round 2 continued round 1's session. Both rounds rc 0 (`round1-2/grok/rc.txt`).
- **Codex:** codex-school2, `gpt-6.2-sol`, reasoning effort high, sandbox read-only, session
  `01a232c0-c7a7-7382-8f12-7aaeead91c1a`, resumed with -m for round 2. Both rounds rc 0
  (`round1-2/codex/rc.txt`). The model header is in `round1-2/codex/header.txt`.
- The prompts are `round1-2/prompt.txt` (round 1: accuracy, the referent, per-sentence clarity) and
  `round1-2/prompt2.txt` (round 2: the convention-effect question and the name for "the test above"). The outputs are
  verbatim in `round1-2/*/out.txt` and `out2.txt`. `SHA256SUMS.txt` lists every file.

## Findings and dispositions

| # | finding | readers | disposition (director, 2026-12-01) |
|---|---|---|---|
| 1 | Accuracy: every number matches score.json at 1 dp, and the passage stays inside sec. 5 row 2 and the does-not-license list | both PASS | No change. |
| 2 | "With this counting convention" points back clearly to "If we count as signal …" / "This convention therefore …" | both PASS | No change. |
| a | "The test above" (sentences 4 and 6) is ambiguous. Grok: "the T = 382.8 test". Codex: "the original benchmark (T = 382.8)" | both | **ACCEPT.** Both places become "the $T=\fvval{c2c1-T}$ test". |
| b | The caveat's "not isolated to" presupposes that the convention contributed. Grok proposes "cannot be attributed to". Codex proposes "so this comparison cannot determine whether the counting convention changed the reading" | both, round 2 | **ACCEPT codex's wording.** It stands on its own merits, because "not isolated to" presupposes a contribution. Grok's "cannot be attributed to" is rejected, because it reads as asserting no effect, which is also unlicensed. |
| c | Optional rephrasings: the "null distribution" wordings and "shared … within each pair" (codex, round 1) | codex | **DECLINE.** They lengthen sentences that are already plain and change no meaning. |
| d | "Production convention" is used nowhere else in the note. Grok proposed "(the Toolkit counting above)", and a follow-up proposed "the Toolkit's counting convention" | Grok, round 1 | **REJECT.** It is factually backwards. PTMC-DECLARATION.md, after "On record (production convention).": "**R** is OOFVC's reclassification … It follows the counting of MINERvA's released 2021 comparison code." The Toolkit-like counting is R's, not B's. The note agrees: "The MINERvA Analysis Toolkit counts … outside the truth phase space as signal", and "If we count as signal those … whose true muon is in the reported range" is R. B, the production convention, does not count them as signal. "The production convention", the declaration's name for B, stays. Defining the term in the note is a separate proposal, kept out of this PR. |
| e | Grok's per-sentence notes on sentences 1, 2, 3, 5 and 7 (round 1): "Fine" | Grok | No change. |

**A caution on (b), recorded at journal-editor's request.** Round 2's prompt stated the premise "The record forbids that
inference" before asking whether the comparison reads as a convention effect. That leads the reader. In round 1,
without that premise, Grok judged sentence 7 "Fine", and codex called it "Clear and faithful to row 2". The fix is
adopted on its own merits, not on round 2's finding alone. The confirming round on the changed sentences uses a
neutral prompt with no premise.

## Round 3: the confirming round (neutral prompt)

- **Reader:** grok-4.7, reasoning high, read-only sandbox, a fresh session (no --continue, so round 2's premise does
  not carry over). Run by rewrite-helper.
- **Status:** stderr is empty (`round3/grok/err.txt`, 0 bytes). Rewrite-helper reported rc 0. No rc file was written
  for this round.
- **Inputs:**
  - main_note.pdf built at `2772a0b2`, sha256 `c86bc3f883319261fd42e74d3d54f2adec04242c3e959f6d3c5a858ef69b0185`. This
    equals journal-editor's gate build.
  - score.json.txt `d8d2c166…`, PTMC-DECLARATION.md `6d0a9a59…`, and the DECISION at `2772a0b2`, `47d8966f…`. Each
    equals `git show 2772a0b2:` of its file.
- **Prompt:** `round3/prompt.txt`, sha256 `a984b845…`. It states no premise. It asks whether it is clear which test "the
  T = 382.8 test" refers to, and what the last sentence leads a reader to conclude about whether the counting convention
  changed the reading, and whether that is consistent with the facts.
- **Output:** `round3/grok/out.txt`, sha256 `c0bc256e…`, verbatim.
- **Findings:**
  - (1) "Yes. 'The T = 382.8 test' is the ten-iteration IBU–OmniFold comparison that opens the paragraph. That is the
    only test in the section with that statistic."
  - (2) "The cause is left open. The last sentence does not say that the counting convention changed the reading, and
    it does not say that the convention left the reading as it was. That matches the facts. No change to the wording
    is needed."
- **Disposition:** round 3 confirms (a) and (b). No further change is needed.
