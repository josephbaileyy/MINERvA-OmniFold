# JOINT-139, amendment 2, clarification 1 (2026-12-23): test cells with only one filled bin

**By** tier3-design, for the director's binding. It clarifies part 1 of `AMENDMENT-2.md`, sha256 `109e76d24df78f2a38b8f6deba90852135d2d203378be3d3d095cebbc7941c13`, which is not edited. The limit of one fifth and everything else stay.
**The case:** a file's grid has simulated events in only one bin of a test cell, but the generator also has cross section in other bins there. The program sets the cell back to its overall ratio and counts it. By part 1 the cell is not affected, because one value is right for it. But part 1 also asks that the first way's number equal the file's count. Both can't hold, and a good file would be refused.
**Known when this was written:** as in amendment 2. As far as the author and the director know, nobody had looked for such cells in the real grids. fs4-readout found the case in made-up ones. The counts of its trial build, given in amendment 2, did not separate such cells.

**CANNOT AUTHORIZE:** a job, a copy or any NERSC contact.

## 1. Three lists for each file

| list | the cell | affected |
|---|---|---|
| 1. `set_back` | set back to its overall ratio, with more than one filled bin | yes |
| 2. `none_resolved` | not set back, more than one filled bin, but none with enough events for a ratio of its own | yes |
| 3. `set_back_one_bin` | set back to its overall ratio, with exactly one filled bin | no |

- **Filled** means: MnvTune's cross section in that bin of the file's own grid is above zero, so the bin has simulated events.
- **The check:** lists 1 and 3 together have as many cells as the file's count.
- **Affected cells** are those on list 1 or 2 of any of the generator's three files. A cell on list 3 of one file is still affected if another file has it on list 1 or 2.
- **The second program** makes the same three lists. All three must agree.
- **Tests:** a made-up cell for each list, and a cell with one filled bin that is not set back, which is on none.

## 2. Can a cell on list 3 make r look better than it is?

**No, not by being set back.** With one filled bin, the cell's integral allows only one ratio, and that is the one it gets. The file would be the same if the grid had only that bin. The merged grids are nested, so a coarser grid also has only one filled bin there:

| file with the cell on list 3 | step 1, fine to merged by 2 | step 2, merged by 2 to merged by 4 | effect on r |
|---|---|---|---|
| fine | none | none | none |
| merged by 2, not fine | can be there | none | can only make r larger |
| merged by 4 only | as usual | the real step to that grid | as for any cell in which that grid has one filled bin |

These are the steps between the hypotheses in that cell. In the unfolded result, neighbouring cells mix in, as everywhere.

**But r can't see one thing.** The generator's cross section in the empty bins is moved into the filled one, in all three files alike. So no step contains it, and neither does the shift. This is a limit of the tested hypothesis, not of r.

## 3. What the text says

- **If the fine file has cells on list 3,** with the number: "In [n] of the [N] tested cells, our simulation has events in only one fine bin, while [generator] predicts cross section in others too. The tested hypothesis moves it into that one bin, and our check of the bin size does not cover this."
- **Otherwise** nothing is added.
- `FREEZE.json` holds list 3 and its number for every file.
