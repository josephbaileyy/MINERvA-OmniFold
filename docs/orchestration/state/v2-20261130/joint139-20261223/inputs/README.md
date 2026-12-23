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

- **Program:** `nd-unfolding/joint139/ratios139.py` at the same commit, on order 3's 139.57 MeV generator grids.
- **Here so far, 4 of 16:** `J-mnvtune_v1` (exactly 1 everywhere, because MnvTune is the simulation itself) and the three alternatives for power, `P1`, `P2` and `P3`.
  J was built after the cell list had been committed (`06a4619bb64aa45bfd5f2181e0fef1abbd6dc962`).
- **Still to come:** the fine, merged-by-2 and merged-by-4 files of the four other generators. They wait for amendment 2, part 1 (#2753).
- `SHA256SUMS` lists every file here.
