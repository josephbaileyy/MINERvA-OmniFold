# Two repeat runs on version 2's committed results (limitation-resolver, 2026-12-23)

**PRELIMINARY (not released).** Both ran after the director's V2-OPEN (03:35:41Z). They show that committed files follow from their inputs. They use the same programs as the
originals, so they are not independent methods, and they authorize no claim or note text.

## 1. The generator comparisons `defs`, `ch` and `native`: every number identical

- **Compared with:** `docs/orchestration/state/v2-5d-20261222/fd/gencmp/readout/` at 734734e2c89a345b972e6b7b4f429109addefc3c (infra-247's closed run).
- **How:** `fd_gencmp139.py` (fe350710…, the same bytes as in the closed run) through `v2_run_zen.py`, one thread, OpenBLAS core Zen before and after. The references were
  rebuilt from the home copies of the three generator jobs. `R.npz` is c290c5614a19d4975f6af5cf8e64172c0c5dda89d539f597a001a365e8edf0de; `ch` read the two Stage G readouts of that commit.
- **Result:** 2,960 + 1,288 + 732 = 4,980 numbers and 1,331 other entries, none different (`generator-comparisons.txt`). `compare_readouts.py` leaves out the
  entries that belong to one run: command line, input lists, paths, access times and the digests of the references and of `defs.json`.
- **Cells:** the 16 cells of version 2's data product have the same edges in all five variables as version 1's.

## 2. The note's five projected figures, drawn a second time

- **Readout:** `docs/orchestration/state/v2-5d-20261222/projection/` at 3d084bfee731a69f064e0f6247f27be63ae939b9 (#2739). Program: `v2_note_figures.py projected`, as on main.
- **Result:** drawn through `v2_run_zen.py` like ens-build's, `figures.json` is byte-identical to the committed `note-figures/figures.json.txt` at
  6b4ff71d609a0cf77b5628f52cd75dc9b29b66b4 (e5c9a29b832f1935e6babfd57ebae9f3fee5827829ebc317700c63f4647b1d4b). The figures for the note are ens-build's.
- **An earlier drawing without the Zen setting** (5c0fa425cf91a19f70a4a3a108f097741592cdb54318f5f41f93a16bf3415f73), my omission, differed in 4 of 422 numbers, by at most
  2.2e-16 relative: MINERvA's uncertainty in four pT bins.
- **Looked at:** the pictures of that earlier drawing; nothing to fix. In the muon difference map the hatched bin 216 (29 simulated events) is at +0.56 of MINERvA's uncertainty, inside the colour scale.
