# ERRATUM 1 to FD-1B-DECLARATION.md: the lateral dumps can be re-made without new event loops (2026-12-07)

**By** `ibu-chi-squared-issue`, at the director's request of 2026-12-07, which asked for the correction to be made
"by an erratum line, not by editing the bound declaration".

**Corrects** [`FD-1B-DECLARATION.md`](FD-1B-DECLARATION.md), whose file sha256 begins `07d0e0b6b722c7de` and which
[`FD-1B-BINDING.md`](FD-1B-BINDING.md) binds (`:7`). The declaration is not edited, so its bound sha256 still holds.

**The error.** Line 99, in the lateral row of the nuisance table, says: "**the 5D lateral dumps no longer exist.**
`$P/s5p-20260926/lateral/` is empty, and only the 10 lateral unfolds remain (`cluster-reads.out`; S1-DECLARATION
choice 11). Re-dumping would need new event loops."
- That the dumps no longer exist is right. They were removed by a recorded cleanup: `state/s5p/campaign-state.json:295`
  (2026-09-27T15:05Z), "the ten lateral-endpoint dumps (12 GB) removed after their ten endpoint unfolds exist
  (runs/s3/latunf); … reproducible from the committed omnifiles with s3-latdump-tasks.tsv".
- "Re-dumping would need new event loops" is wrong. A dump reads one merged event-loop output (`--omnifile`) and the
  CV npz (`state/s5p/s3-latdump-tasks.tsv`). The ten merged files survive: they were copied on 2026-10-12 to
  `/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged/`, with equal
  SHA256SUMS (`state/2d-closeout/stageB/diagnostics/copy/`, commit bb255f03).

**The corrected sentence:** "Re-dumping needs no new event loop: `s5p_input_dumps.py lateral` re-reads the surviving
merged files (project-disk copy) with `state/s5p/s3-latdump-tasks.tsv`'s arguments; it was not done for 1B."

**What it changes:** nothing that was bound or run. 1B's lateral treatment stays its declared surrogate, and its
verdicts are unchanged. The re-dump itself is declared, as its own step, in
`ensemble-20261207/ENSEMBLE-DECLARATION.md` §8.
