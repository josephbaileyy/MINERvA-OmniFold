# Claims audit of the v1 note (2026-12-01/02) and the structure reads (2026-12-02)

Receipts only. No reviewer wording is committed as note text. Audit findings reach the note through the batch PRs (batches 1 to 4), each with its own records.

## C1 to C10: the claims audit
- Ten chunks of the v1 note at note/v1 8bacc5476bbe5f8cc824f4f3791d002d5a39c745. Grok (grok-4.7, reasoning high, read-only sandbox) and codex-school2 (gpt-6.2-sol, high, read-only; codex-header.txt holds the model line) each read every chunk.
- Each chunk has prompt.txt, out.txt, rc.txt and stderr.txt (Grok), plus codex-prompt.txt, codex-out.txt, codex-rc.txt, codex-header.txt (the first 40 lines of the codex log) and INPUTS-SHA256SUMS.txt.
- The input copies (note sources, values files, page PDFs) are not committed. setup_chunk.sh regenerates them from note/v1 8bacc547, and INPUTS-SHA256SUMS.txt pins each one.
- C1 was first cut at p. 14 and rerun on pp. 9-15. C7's first codex run was superseded. Only the reruns are here.

## struct-read: unanchored structure reads (Joseph asked 2026-12-02 and approved this codex dispatch directly)
- The inputs were the v1 note at afd699a35dabebc9da67cd9b12f207bdda3f5698, as built from Overleaf b4b40d35: main_note.pdf, its pdftotext and the outline. INPUTS-SHA256SUMS.txt pins them, and outline.txt is kept.
- grok/ holds grok-4.7 (reasoning high, read-only). codex/ holds gpt-6.2-sol (high, read-only).

## struct-read-agy: agy on the three proposed changes
- Run with gemini-4-hydrogen-xhigh and --sandbox. Its brief was inputs/PROPOSED-CHANGES.md. pre.txt and post.txt show the inputs unchanged. All 20 of its quotes were checked verbatim against the note text before use.

## structure-draft: batch 3 items B3-9 to B3-11 (Joseph, 2026-12-02: "yes let's do this")
- apply_structure.py applies the items to a tree, and move_check.py gives the sentence-level move map. MOVE-CHECK-B3-9-11.txt is the map on main 82bfd060.
- The moved sentence and the three run-period units are byte-identical at their new lines. Every other difference is a named pointer edit, NEW text, or a deleted duplicate.
