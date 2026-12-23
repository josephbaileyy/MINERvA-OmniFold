# JOINT-139: the test cells and the ratio files at 139.57 MeV

Made by note-exec on the fleet VM on 2026-12-23, by the director's approval after #2750. No data event and no unfolded result was used.

## Test cells: `cells139.json`

- **Program:** `nd-unfolding/joint139/cells139.py` at `14b9a50184a291f2e515dc719271e09b1c5e6a97`: `control` (`cells139-control.txt`), then `make` once (`cells139-make.txt`).
- **Input:** the 139.57 MeV event file, sha256 `3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f`. Only its simulated arrays were read.
- **Result: 109 cells, the same ones as at 135 MeV.** None was added or dropped. GiBUU is tested on 72 of them (p_parallel below 6 GeV/c).
- **Edges:** the 135 MeV edges, as declared. `s5c_partition.py` would have chosen the same ones from this simulation.
- **Compared with the two committed 135 MeV scans:** the expected reconstructed signal is identical in all 243 cells, because the pion mass enters only the true
  available energy (`eavail139/binding-u1/EAVAIL139-BINDING-U1.md`: the change leaves every reconstructed column equal). The true weight differs in 132 cells, by at most 2.3%; its sum is the same.

## Ratio files: `ratios/`

- **Program:** `nd-unfolding/joint139/ratios139.py`, on order 3's 139.57 MeV generator grids.
- **`J-mnvtune_v1` and the three alternatives for power, `P1`, `P2` and `P3`:** built at the same commit as the test cells. `J-mnvtune_v1` is exactly 1 everywhere, because MnvTune is the
  simulation itself. It was built after the cell list had been committed (`06a4619bb64aa45bfd5f2181e0fef1abbd6dc962`).
- **The fine (F), merged-by-2 (M2) and merged-by-4 (M4) files of the four other generators:** built once each at `8cd30739682df3c5679b534fad4824773a38dbbb`, after #2753 and #2754
  (`ratios12-build.txt`). They were committed before the second program (`nd-unfolding/joint139_lists_check.py`) read them.
- **Test cells with only one value** (amendment 2, part 1), as each file lists them in `one_value_cells`:

  | generator | F: set back / none resolved / set back with one bin | M2 | M4 |
  |---|---|---|---|
  | GENIE (`genie_cv`) | 0 / 1 / 0 | 2 / 0 / 0 | 1 / 0 / 0 |
  | GENIE with MEC (`genie_mec`) | 0 / 1 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
  | NuWro (`nuwro_cv`) | 0 / 0 / 0 | 2 / 0 / 0 | 1 / 0 / 0 |
  | GiBUU (`gibuu_cv`) | 1 / 3 / 0 | 7 / 0 / 0 | 0 / 0 / 0 |
- `SHA256SUMS` lists every file here.
