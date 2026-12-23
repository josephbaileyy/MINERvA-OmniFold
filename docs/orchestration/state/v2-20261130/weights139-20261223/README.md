# The released sixteen-cell weights at 139.57 MeV: what App. D says about them, measured

PRELIMINARY. Made by note-exec on 2026-12-23 at the director's request, for the paragraph `app:release-weights-16` of App. D. The weights themselves aren't in the
repository; Joseph decides about their release. No NERSC step was needed.

- **Program:** `nd-unfolding/weights139/measure_weights.py`, run once on the copy at home `central-20261222T053427Z`. **Output:** `weights139.json`, with every input's sha256.
- **Weights:** `data_b-_j-.w.npz`, sha256 `db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5`, the column that version 2's projection declaration pins.

| statement in App. D | 135 MeV (printed) | 139.57 MeV |
|---|---|---|
| events | 32,849,103 | 32,849,103 |
| without a true q3 or W | 2,801 | 2,801 (1,327 without q3, 1,474 others without W) |
| the weights reproduce the sixteen cells | to double-precision rounding | **to single-precision rounding:** within 7.1e-11 of each cell (largest in R05), 5.8e-8 in a fine cell |
| completeness differs from 1 in | 32 fine cells | **34** fine cells |
| by at most | 4.1e-4 | **4.3e-4** |
| neighboring pairs with equal and opposite differences | 16 | **17** |
| completeness 1 changes the sixteen cells by at most | 3.3e-6 | 3.3e-6 (R07) |
| flux | 6.243e-8 cm^-2 per POT, 1.2% below Ref. [7] | the same array, bit for bit: 6.2433e-8, 1.21% below 6.32e-8 |
| the run that wrote the weights reproduced the cross section | byte for byte | true for the cross section, bit for bit |

- **Single precision:** the 139.57 MeV weights are stored as `float32`. That is why the sentence about double-precision rounding doesn't hold for them.
- **Completeness:** no stored array is at home. The one that the result was divided by follows from the weights and the reported fine cells, to about 6e-8. The setup measurement of 2026-12-12
  (`setA-completeness-20261212`) read the stored array: 33 cells above 1e-5, at most 4.33e-4. The same comes out here; the 34th cell differs by 9.6e-6.
- **The pairs:** App. D calls the pattern "consistent with" events at a cell edge. Here each of the 17 pairs has exactly one event whose true variable equals the edge between the two cells in
  single precision, and its prior weight is the difference. Moving these 17 events gives the completeness without using the unfolded weights, and that is the one used for the comparison above.
- **"Byte for byte":** the run's control C-BIND compared its cross-section array with the one saved earlier (`5beac1b5…`) bit for bit: equal. The two files differ only in the entries that change with
  each run, such as the job number. The record is run.json `30f564ee…` in `refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out`. A repeat on a second node gave the same weights bit for bit
  (`central139-20261222/README.md`).

## The same rows as the two-dimensional weights

App. D says that the two-dimensional weights are on "the same rows, in the same order, as those of the sixteen-cell weights", with true pT and p_parallel equal in single precision. **This holds for
version 2's sixteen-cell weights too**, in all 32,849,103 rows. `nd-unfolding/weights139/same_rows_139.py` wrote `same-rows.json`.

- **Two steps.** The two-dimensional weights (`bf452352…`) aren't at home outside Joseph's deposit copy, which wasn't opened. The committed `release-zenodo-20261127/same-events/same_events.out`
  compares them with version 1's sixteen-cell weights (`0fceefcd…`) row by row: equal in all rows. Here version 1's weights are compared with the table of version 2's weights (`a207d63b…`)
  in the same way: equal in all rows.
- **The order is tested as well.** The rows have 32,849,099 different (pT, p_parallel) pairs, and no two neighboring rows share one.
- **Why it had to hold:** the 139.57 MeV event file was made from the 135 MeV one by changing only the true available energy and the completeness denominator
  (`eavail139/binding1/receipts/fetch-run2-20261203`).
- **What it doesn't say:** that two rows are the same physical event. No file has event numbers.
