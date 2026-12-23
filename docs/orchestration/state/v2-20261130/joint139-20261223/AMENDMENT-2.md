# JOINT-139, amendment 2 (2026-12-23): test cells in which a ratio file has only one value

**By** tier3-design, for the director's binding (JOINT139-R-FALLBACK-1223). It adds to `DECLARATION.md`, sha256 `65c72679e16b6f22c067110ab1d35090888e2bb9b4aa557f70a2b3ecbf027acc`, and `AMENDMENT-1.md`, sha256 `2f041925f00179dac0af7f9b4783bbf904642cce253278e3944a74ea17c22e47`. Where they differ, this text holds.
**Why:** r compares two steps, fine to merged by 2 and merged by 2 to merged by 4. In some test cells a ratio file gives the whole cell one value. A step to or from such a cell is a step to the test cell's own size, so r doesn't measure how the steps shrink there. fs4-readout found this.
**Known when this was written:**
- No r, at either pion mass, has been seen by the author, and the author has opened no 139.57 MeV ratio file.
- **Counts from the 139.57 MeV grids were known when the limit in part 3 was chosen.** fs4-readout had built the 16 ratio files once as a trial, on the 139.57 MeV generator grids with the 109 old cells, and deleted them by 2026-12-23T05:03:29Z. It reports that it saw only counts, the integral check and the shapes of the merged grids, no ratio value, and that it computed no r. Its counts, first way of part 1 only: for GiBUU 7 cells in the merged-by-2 file, 1 in the fine file and 0 in the merged-by-4 file. Of these, 6 and 1 are cells that GiBUU is tested on. For the others: at most 2 in any file.
- **The counts in the committed 135 MeV files,** over all 109 cells: for GiBUU 10 in the merged-by-2 file and 1 in the fine file. For the others: at most 1 in any file. No merged-by-4 file is committed there.
- **Correction:** the version bound first (sha256 `396681393f2d61da83b0f4c68e510c9a238450f4e435c7d55012950d653276ef`) said that fs4-readout's counts came from the 135 MeV files and were all in cells that GiBUU is tested on. Both were wrong. No rule and no limit was changed in this correction.
- What else the author has seen is in section 1 of the declaration.

**CANNOT AUTHORIZE:** a job, a copy or any NERSC contact.

## 1. Which cells

- **A file has one value in a test cell** if its grid has more than one bin with simulated events there, but the same ratio is used for all of them. That happens in two ways: the program sets the cell back to its overall ratio, or no bin in it has enough events for a ratio of its own. Today's record counts only the first way.
- **Not such a case:** a cell in which the merged grid has only one bin anyway. One value is then the right one.
- **The ratio program writes the list of these cells** into each file, with the way it happened. The number for the first way must equal the count that the file already has.
- **An affected cell of a generator** is one on such a list for its fine, its merged-by-2 or its merged-by-4 file. Only cells that the generator is tested on count.

## 2. What happens to them

**For r, all three cases are treated alike.** In every affected cell, all three files get the cell's overall ratio. Both steps then start and end at the same hypothesis there, and the cell brings no step of its own into r. The noise-free fits are repeated with these files, and r is formed from them as declared: all test cells, the same W.

**For the hypothesis and the shift, nothing changes.** The simulated experiments follow the unchanged fine file, and d1 in the shift k F d1 comes from the unchanged files. What that means in an affected cell:

| the file with one value | r | the shift k F d1 |
|---|---|---|
| fine | cell brings no step | the hypothesis has MnvTune's shape in this cell. d1 is the step from there to the generator's merged-by-2 shape |
| merged by 2 | cell brings no step | d1 is the whole step from the test cell's size to the fine bins, so it is not understated |
| merged by 4 | cell brings no step | not affected |
| fine and merged by 2 | cell brings no step | d1 has no step there either. The shift doesn't cover the shape in this cell |

- **Without an affected cell,** r is formed from the 12 declared fits, and nothing is repeated.
- **Cost:** at most 12 more noise-free fits, about 0.3 node-hours at the declared 0.025 each. They count towards the setup's limit of 12.
- **The r of the unchanged files is not used.** It is printed in `FREEZE.json` beside the other one, labelled "not used".

## 3. Too many affected cells

- **The limit:** if more than one fifth of the cells that a generator is tested on are affected, r says too little about that generator. It is then treated like r of 1 or more: no calibration, no power runs, and its two tests stay in the family with p = 1 and the state "no claim".
- **Why one fifth:** r then comes from at least four fifths of the cells. It is a round number and a judgement, not derived. By the counts known when it was chosen, every generator is below it: in the trial build GiBUU had at most 7 of its 72 tested cells, and in the 135 MeV files at most 11 of 72. Those counts don't include the second way of part 1, so the final numbers can be higher.
- **The count decides,** before any of the generator's noise-free fits for r is read. Nobody may change the limit after the final 139.57 MeV ratio files exist.

## 4. What the text says

- **Up to the limit, with affected cells:** "For [generator], [n] of the [N] tested cells don't enter our check of the bin size, because there are too few simulated events in them or because the ratio could not be formed in finer bins." If the fine file is among them, also: "In [m] of these cells the tested hypothesis has the generator's cross section but MnvTune's shape inside the cell."
- **If a cell has one value in both the fine and the merged-by-2 file,** the condition on the bin size says so, with the number of cells: the shift doesn't cover them.
- **Above the limit:** "We make no claim for [generator]: in [n] of its [N] tested cells the bin size could not be checked." The test is listed as not made. It is never called "not rejected".

## 5. Checks (added to control 6)

- The lists are remade from the predictions by a second program and must be the same.
- The changed files keep the generator's integral in every test cell, relative 1e-9. Outside the affected cells they equal the unchanged files exactly.
- A made-up case for each of the two ways, and one cell with a single merged bin, must be sorted correctly.
- `FREEZE.json` holds the lists, the changed files, both values of r, and the count for each generator.
