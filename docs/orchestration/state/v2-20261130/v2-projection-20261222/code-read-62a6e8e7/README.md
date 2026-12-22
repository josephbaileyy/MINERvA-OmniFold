# Read of the projection code at 62a6e8e7 (limitation-resolver, 2026-12-22)

**Verdict: the arithmetic follows DECLARATION V2-PROJ rev 2. Two changes are needed before the first real run.** Neither changes how a covariance is computed.

Read: `nd-unfolding/v2_projection.py`, `nd-unfolding/v2_projection_compare.py`, `nd-unfolding/v2_projection_figure.py` and the change to `nd-unfolding/v2_union_cells.py`, on branch `writer/v2-projection-20261222` at `62a6e8e707d0eb7821480195fd45a03187fa1eb4`. No unfolded version-2 value was opened.

## To change

1. **The number of replicas is not checked.** Section 3 declares 2,000 statistical replicas. The code takes `n_stat` from the assembly's inputs file and never compares it. The made-up run passes every control with 24, and neither output file names the number. Control 2 cannot catch it, because the assembly has the same number. Ask for `n_stat` = 2000, refuse otherwise, and write it in `projection.json`.
2. **A failed control 7 writes covariance values.** `matrix_problem` puts the smallest and the largest eigenvalue in its text, and that text goes into `controls.json`. That file is meant to hold no projected value when a control fails. Planted: "eigenvalue -2.018e-81 against 2.018e-78". Write the ratio only.

## Smaller

3. **Some failed controls leave no file.** Control 1, and control 2's check of the period truths, stop the program with a message and no `controls.json`. The stop is right, but the docstring and the README say that a failed control writes `controls.json`. Say which ones refuse instead, and keep the console output as the record.
4. **The GO is pinned but not checked to be committed.** The docstring says "the director's committed line", but a file outside any repository is accepted. `v2_projection_compare.py` already has `committed()`; use it here too.
5. **`sigma_by_block` holds groups of blocks.** Section 3 asks for "each block's own uncertainty per bin", and the bands are merged into flux, interaction and detector. tier3-design should say whether that is enough.

## Checked, no finding

- **Pins:** every sha256 in `PINS`, `V1` and the comparison's inputs is the declaration's. The four models' products match the committed C_model readout, whose verdict is PASS, and their union files match `copyhome-20261222/files.tsv`.
- **The member reader:** digest, definition, grid, link to the product and the fine sums, for every class. The added classes are not checked for their settings, but each is pinned, and control 2 compares their blocks with the accepted ones to 1e-10.
- **Order:** the GO, the ruling and the replay are checked before any member is opened. The replay must have been made by the same code. Sections 5 and 6 need a committed `controls.json` that passed.
- **Published files:** values, units and edges are right for MINERvA, the separate 2D result, the 2D IBU and the low-recoil table.
- **Tests:** all 38 pass here, in 37 s. The mutation run is ens-build's and was not repeated.

## Tried on the real simulation files

These hold no unfolded value. Only counts and completeness were printed.

- **Control 4 fails nothing** on the fetched histograms (`1affc9c7…`). Period PB's two cells sit exactly at the ruling's values.
- **No period truth is zero** in a bin that holds events, so that stop will not trigger.
- **The kinematics table:** 32,849,103 events, of which 2,801 have no true q3 or W. No event is of the kind the code refuses. The fine cell recomputed here equals the table's for every event.
- **Empty bins:** 15 of the 49 (E_avail, q3) bins, and none in the other nine binnings. The least filled reported muon bin has 29 events.

## Not covered

The real C_resp and run-period outputs, because their files were not part of this read. Their form is tested on made-up files only.

## The scripts

`plant_failures.py <nd-unfolding>`, `probe_simulation.py <nd-unfolding> <fs4-data/ptruth> <table.npz>` and `probe_table.py <nd-unfolding> <tar> <table.npz>`. `probe_table.py` was first given the tar of the fine truths, so its own control 4 lines meant nothing. The result above is from `probe_simulation.py`, on the right tar.
