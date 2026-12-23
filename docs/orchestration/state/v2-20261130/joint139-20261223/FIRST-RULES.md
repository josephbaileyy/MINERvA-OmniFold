# Joint generator tests at 139.57 MeV: what must be fixed before any input is built

**By** tier3-design, 2026-12-22, read at main 9f1ec126. All three rules are settled by the director (2026-12-22). They are bound only with the full declaration, after Joseph has seen the change to the 30 November decision. It is not the full declaration: that one is frozen after the spread matrix and the shifts exist, and before any calibration run (INVENTORY.md section 3, step 4).
**It runs only after** Joseph has seen the change to the 30 November decision (O1, 207.9 node-hours at 135 MeV). Until then the note keeps the 135 MeV test, labelled.

**Known before writing:** at 135 MeV all ten tests reject their generator. I have read the 135 MeV design and its records. No 139.57 MeV joint number exists. So these rules can't be blind to the 135 MeV answer. They are chosen by what is correct or by the old rule, and each says which way it pushes the result.

**Unchanged from the 135 MeV design** (`state/s5p/contract-amendment-5` to `-8`): five generators, two tests each, Holm at 0.05, the stopping rule, GiBUU only below 6 GeV/c, and the claim rule except for the factor in rule 3.

## Rule 1. Flux: draw the 100 flux versions with the neutrino-electron and IMD constraint weights

- **At 135 MeV:** each simulated experiment drew one of 100 flux versions with equal chance (`s5p_nullexp.py`, `draw()`).
- **Why change:** the sixteen-cell covariance already uses the constraint weights (`s1_assemble.py`, `flux_weights()`; file sha256 e38ad7d2…). KNOWN_ISSUES 104 records equal weights as a defect in another covariance, V_Z. The test should assume the same flux knowledge as the result it tests.
- **Which way it pushes:** probably towards rejection. The constrained flux spread is smaller: in the 2D result, equal weights make the flux term about 1.4 times larger. For the joint cells nobody has measured it. All ten were already rejected with equal weights, so this change can't be what creates a rejection that 135 MeV didn't have.
- **To know:** the weights are uneven. They act like about 19 equal versions, not 100 (`s1/readout/s1_assembly.json`). The draws stay independent, so the p-values stay valid.
- **The same draw** is used in the spread pilot, the calibration and the power runs. Mixing the two kinds is refused.
- **Check before the pilot, simulation only:** the weighted mean of the 100 versions against the central flux, per cell. It is reported. If it differs by more than 1% in any cell, it comes to the director before the pilot runs.

## Rule 2. Cells: keep the bin edges, and apply the old support rule again at 139.57 MeV

- **At 135 MeV:** 109 of 243 cells are tested. A cell is in if both its expected reconstructed signal and its true weight, at the data's exposure, are at least 1000. This uses simulation only.
- **Choice:** the same edges and the same rule on the 139.57 MeV simulation. The list is whatever comes out, with no hand edits.
- **Why not keep the 109:** two are near the limit, with 1,081 and 1,150 events, both in the lowest available-energy bin. The new pion mass moves events between available-energy bins. The nearest cell below the limit has 800.
- **A correction to our inventory:** `s5p_stage1_inspect.py` can't make this list. It only looks at cells that are already on it. `s5c_partition.py` scans all 243. I checked: the rule applied to its committed 135 MeV scan gives 109 cells.
- **Control first:** the rule must return exactly the 109 committed cells from the 135 MeV scan.
- **If the list changes,** the note gives the new number of cells and doesn't compare the 135 and 139.57 MeV p-values.
- **Edges:** the scan also makes its own edges from the event distribution. The 135 MeV edges are used, whatever it suggests.

## Rule 3. Ratio files: build 16, of which 12 are remakes and 4 are new

| files | number | used for |
|---|---|---|
| MnvTune, coarse (`nullsJ`) | 1 | the first hypothesis; ratio 1 everywhere |
| four generators, fine (`nullsF`) | 4 | the other four hypotheses |
| four generators, merged by 2 (`nullsM`) | 4 | the shift from limited fine-bin resolution, part of the claim rule |
| P1, P2 and P3 (`altR`) | 3 | power |
| four generators, merged by 4 (**new**) | 4 | how fast that shift shrinks with finer bins |

- **Not built:** nine of the 21 files of 135 MeV. Five were replaced before production. The other four are the repaired coarse files (`nullsJr`), whose job the four new files take over.
- **Order:** the cell list first, because the hypothesis files are made for the listed cells.
- **Guard, already ruled:** `s5p_truths.py` and `s5p_alt_ratios.py` write no 139.57 MeV file until they check the pion mass of the generator grid.

### The factor in the claim rule

- **The shift is the last step:** the result with the fine hypothesis minus the result with the hypothesis merged by 2 (`s5p_joint.py:225-233`). At 135 MeV the claim rule moved the simulated results by plus and minus 2 times this step, and reported 3 times.
- **New, from the director's ruling of 2026-12-22:** the factor depends on how fast the steps shrink.
  - r = size of (fine minus merged by 2) / size of (merged by 2 minus merged by 4), both measured with the test's own matrix W, over the cells that the generator is tested on.
  - If every further step shrinks by the same r, what is left after the last one is r/(1-r) times that step.
  - **The factor is the larger of 2 and r/(1-r), for every generator.** Factor 3 is still reported.
  - **If r is 1 or more, no rejection is claimed for that generator.**
- **Why no limit at 0.76:** r/(1-r) passes 2 at r = 0.67 and 3 at r = 0.75. Above 0.76 this rule equals the director's. Between 0.67 and 0.76 it is stricter.
- **Why not the coarse files:** the step from the 109-cell grid to the grid merged by 2 is much bigger than the last step in muon momentum, so r would come out too small. Number of bins per axis:

| grid | pT | p_parallel | available energy | q3 | W |
|---|---|---|---|---|---|
| test cells | 3 | 3 | 3 | 3 | 3 |
| merged by 4 | 6 | 4 | 4 | 4 | 3 |
| merged by 2 | 9 | 8 | 6 | 5 | 3 |
| fine | 14 | 16 | 7 | 7 | 6 |

- **The old numbers can't be reused.** The 0.45 to 0.76 at 135 MeV is a reviewer's own estimate (`REVIEW-20260927-s5p-admission-confirmation.md:49`), and I found no formula for it. The campaign record has other values, 0.50 to 0.86, for a different ratio: the last step against the whole distance from coarse to fine.
- **Freeze first** (director, 2026-12-22): r and each generator's factor come from simulation only. They are committed before any p-value of the data at 139.57 MeV is computed.
- **What stays uncertain, and is said with every claim:** the steps aren't equal on every axis, and two axes pull in opposite directions.
  - **W:** it has 3 bins both merged by 4 and merged by 2, so all of its structure sits in the last step. That makes r larger, which is the strict side.
  - **Available energy:** the last step only splits the bin from 0 to 0.2 GeV. So it says little about structure inside the other available-energy bins. That can make r and the shift too small, and no factor repairs it.
- **The tested hypothesis is still exact as stated:** the generator in each fine bin, and MnvTune's shape inside it.

## What the package must change in code

1. `s5p_nullexp.py`: the weighted draw. The weights file's sha256 and the weights go into every product.
2. The cell list is read from a new file. The old contract file stays as it is. These read it: `s5p_joint.py`, `s5p_pairdiff.py`, `s5p_prefreeze.py`, `s5p_seqstop.py`, `s5p_stage1_inspect.py`.
3. The two ratio programs: the pion-mass guard.
4. A small program for rule 2, with the 135 MeV control as a test.
5. `s5p_joint.py`: one factor per generator, taken from a file that holds r and the factor, and a refusal to claim a rejection if r is 1 or more.

## Not decided here

New random seeds, the node-hour limit, the number of simulated experiments, the job time limit, and the spread matrix. They belong to the full declaration.
