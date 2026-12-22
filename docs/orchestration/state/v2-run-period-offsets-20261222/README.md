# The 2D run-period offsets on the 16 cells (5A) and the audit of the run-period block, at 139

Nothing here is a result. PRELIMINARY (not released) applies to both readouts.

Order: the assembly, C_resp, **5A** (`v2_period_offsets.py`), the run-period block 5B (`v2_run_periods.py`), then **the audit**
(`v2_period_audit.py`). Both programs run version 1's own code, unchanged, with version 2's files.

## 5A

- **The 2D offsets are version 1's file** (`playlist_term.npz` c1723cb5), by the director's ruling of 2026-12-22. They come from
  the 2D result with purity-subtracted background, and the readout's label says so. **A sentence that quotes a comparison of 5A
  and 5B offsets must name that 2D result, or the comparison is redone with dbb067aa.**
- **The prior** is the MC truth on the fine grid, `truth_ALL.npz` (31f7fb97). It was made from 68635d04, not from the central
  value's own input 3fcf34c2, and the readout records that. Compared with the central's event table (a207d63b): the event counts
  are equal in all 65,856 fine cells, and the event weights are the 135 inputs' row by row. The weighted sums differ by at
  most 0.043% in 34 of 10,693 filled cells, and the differences cancel in total.

- **Checked on version 1's own inputs:** `fd_ct_readers.py period`, unchanged, remakes version 1's committed readout on this machine:
  777 numbers, largest relative difference 4.9e-16 (`v1_check.py`, `v1-check.txt`).

## The audit

- Version 1's audit starts by rebuilding the block from version 1's run directory. `v2_period_audit.py` replaces that one
  step. It shares no code with the block's builder, and takes the exposure shares from the 2D term.
- **Two manifests.** The 3 centrals come from the class `periods139` and the 30 replicas from `periods139r`, so the inputs file
  has `manifests`: {`centrals`, `replicas`}, each with its own path, digest and root folder. Each manifest must hold exactly
  its own part's members.
- **A superseded replica is refused.** `periods139` also made 30 replicas under the same file names, without the fix of
  KNOWN_ISSUES 113. Every product records its producer files' digests. The audit requires a replica's `s5n_pseudo.py`,
  `s5c_pseudo.py` and `s5c_unfold.py` to be those at a4fde1d9, whatever the tables and manifests say. The digests are of
  `git show a4fde1d9cae498d39161dd0478de95258db36c69:nd-unfolding/<file>`.
- All later controls, numbers and thresholds are version 1's, including the stop condition.
- It reads the 36 2D per-period unfolds from copies on this machine, at their recorded digests, with uproot instead of ROOT.
  The audit's own control A3 requires their data/MC ratios to be the 2D run-period term's to 1e-12, and 2D's committed noise
  share to come out again, so a wrong reader stops it.
- **That reader is checked on the real files.** With the 36 copies, at their recorded digests, the data/MC ratios equal the 2D
  run-period term's in all 3 x 205 cells to 4.4e-16, and version 1's control A3 passes unchanged on version 1's own inputs
  (`v1_2d_check.py`, `v1-2d-check.txt`).

## Tests

- `test_v2_period_offsets.py` (13) and `test_v2_period_audit.py` (21) use the made-up inputs of version 1's own tests. On the same
  numbers, both programs give version 1's readouts.
- `mutants_v2_periods.py`: 46 broken copies, 13 of the 5A program and 33 of the audit, all caught. A copy counts as caught only
  when a named test fails. `mutants-run-audit.txt` is the audit's run, at its present bytes. `mutants-run.txt` is an earlier run
  of both programs: its copies 1 to 13 are the 5A program's, whose bytes haven't changed since. Its copies 14 to 41 are of the
  audit as it was with one manifest.
