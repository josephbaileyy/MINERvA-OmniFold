# JOINT-139: the test cells and the ratio files at 139.57 MeV

**PRELIMINARY: everything in this folder was made for version 2 and is not released.** That includes the twelve `ratios/rho-*.npz` files.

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
- **The fine (F), merged-by-2 (M2) and merged-by-4 (M4) files of the four other generators:** built once each at `d31efc488c61622e74eb7b3be58efd87e84c1311` (`ratios12-build.txt`), after clarification 2 of
  amendment 2 was on main and the director had approved `ratios139.py` (`52b10fa534c335c6030f610f989ccb54c9a0fd0a275484d9da61e24029a7f3e5`). They were committed before the second program
  (`nd-unfolding/joint139_lists_check.py`) read them.
- **Superseded:** the first twelve files, at `929eb72b17035ed5152bd3b72169388ea235cb7d`. In 10 entries they set a cell back only because of rounding. They must not be used, and the reader refuses them.
- **Test cells with only one value** (amendment 2, part 1), as each file lists them in `one_value_cells`. The three numbers are: set back / none resolved / set back with one bin.

  | generator | F | M2 | M4 |
  |---|---|---|---|
  | GENIE (`genie_cv`) | 0 / 1 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
  | GENIE with MEC (`genie_mec`) | 0 / 1 / 0 | 0 / 0 / 0 | 1 / 0 / 0 |
  | NuWro (`nuwro_cv`) | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
  | GiBUU (`gibuu_cv`) | 0 / 3 / 0 | 5 / 0 / 0 | 0 / 0 / 0 |
- **Test cells that clarification 2 changed,** 10 entries, as each file lists them in `stats.changed_by_the_remainder_rule`:

  | generator | F | M2 | M4 |
  |---|---|---|---|
  | GENIE (`genie_cv`) | none | 10, 36 | 9 |
  | GENIE with MEC (`genie_mec`) | none | 27 | none |
  | NuWro (`nuwro_cv`) | none | 0, 27 | 10 |
  | GiBUU (`gibuu_cv`) | 198 | 36, 231 | none |
- **A smaller effect of the same rule:** where rounding left a remainder just above 0, the bins that share it had a ratio of at most 2.4e-11. It is now exactly 0. This concerns 11 more entries: F GENIE 106;
  M2 GENIE 27; M2 GiBUU 0, 27, 37, 225, 229, 240; M4 GENIE 36; M4 GiBUU 36, 63. These cells were not set back before either. `stats.remainder_counted_as_0` lists every cell with such a remainder. Every other
  ratio is the same as in the superseded files, bit for bit.
- **A trial build came before the approval.** While testing the change, note-exec built all twelve files in a scratch folder, and the second program, unchanged, agreed with all of them. The rule had been fixed
  before that. The trial's ratios equal the ones here bit for bit; only a field's name and the program's sha256 differ. The trial files were not used, and no r was computed.
- **The second program agrees** (`second-program.txt`, `second-program-lists.json`): `joint139_lists_check.py`, unchanged, read the committed files at `8bb177aa2e0291addf60775100b0b56c55abf869`. All three lists
  and every ratio agree in all twelve files.
- **Affected test cells,** counted once per generator over its three files: GENIE 1 of 109, GENIE with MEC 2 of 109, NuWro 0 of 109, GiBUU 6 of 72. All are below the limit of one fifth.

## Changed ratio files for r: `ratios-for-r/`

- **What they are** (amendment 2, part 2): the F, M2 and M4 files of the three generators with affected cells, with the cell's overall ratio in every affected cell and every other value unchanged.
  Only the noise-free fits for r use them, and every other program refuses them. NuWro has no affected cell, so it has none.
- **Program:** `nd-unfolding/joint139/rfiles139.py` as merged in `a4e62caef2b8b1cc616a2904a6beec07bfaf6bfb`: `count`, then `build` once per generator (`rfiles-build.txt`), on order 3's 139.57 MeV generator grids.
  Before that, `same_lists` confirmed that the second program found the same lists, affected cells and decisions.
- **Affected cells:** GENIE 224; GENIE with MEC 36 and 224; GiBUU 25, 34, 52, 106, 133 and 214.
- **Checked** with separate arithmetic that uses no project code: outside the affected cells every value is the unchanged file's, bit for bit; inside, every value is the cell's ratio of the two
  integrals recorded in the unchanged file, to 6e-16.
- No fit was made and no r was computed.

`SHA256SUMS` lists every file here.
