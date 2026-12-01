# PTMC note passage: two-family meaning reads (2026-12-01)

The passage is DECISION-20261201-ptmc-note-sentence.md's, in `docs/analysis-note/sec3_twod.tex`
(`sec:results-benchmarks`). Each read ran from a fresh directory holding only copied inputs: the built
`main_note.pdf`, its pdftotext, the source diff and source, and a facts file (the re-score's `score.json.txt` and
receipt README, `PTMC-DECLARATION.md`, read 2 of REF-C2C1's C2-R1 scalars, and the DECISION record). Every input's
sha256 is in `inputs.sha256.txt`. The readers were:
- Grok (`grok-version.txt`), `--sandbox read-only -m grok-4.7 --reasoning-effort high` with the write tools
  disallowed; no sandbox warning (`grok-sandbox-warnings.txt` = 0);
- codex-school (`codex-model.txt`), `--sandbox read-only`, reasoning effort high.

**Read 1** (note at ccb56dd41):
- Grok: PASS.
- codex-school: FAIL, 1 finding (WRONG). "On the same replicas and modes" overstated what the arms share: the
  declaration's §0 has B "at the same seeds, N and rank", and §5 has "each arm has its own covariance, retained modes
  and bars".
- **Disposition: FIXED** at 22c8bd834. The sentence now reads "from the same bootstrap draws, with the same numbers
  of replicas and retained modes", and PTMC_CLAIMS binds both declaration phrases (3 more self-test cases).

**Read 2** (note at 22c8bd834; the prompt gives read 1's finding): Grok PASS; codex-school PASS.

Under the read cap, these are each reader's first and second reads.
