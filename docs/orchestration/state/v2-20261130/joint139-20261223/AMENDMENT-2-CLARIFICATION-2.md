# JOINT-139, amendment 2, clarification 2 (2026-12-23): a remainder that is zero except for rounding

**By** tier3-design, for the director's binding (ruling JOINT139-REMAINDER-1223). It adds to `AMENDMENT-2.md`, sha256 `109e76d24df78f2a38b8f6deba90852135d2d203378be3d3d095cebbc7941c13`, and its clarification 1, sha256 `f15f448230c7a83124835f70cb0b0996a0818c7a3b9a3dc981091fbf68b59a60`. Neither is edited. The limit of one fifth and everything else stay.

**CANNOT AUTHORIZE:** a job, a copy, any NERSC contact, or computing r.

## 1. What happened

- **The rule for a test cell:** bins with enough simulated events get a ratio of their own. The other bins share the remainder, which is the generator's cross section in the cell minus that of the bins with their own ratio. If the shared ratio is below 0 or above 10, the whole cell is set back to its overall ratio.
- **The fault:** in some cells the bins with their own ratio carry all of the generator's cross section. The remainder is then exactly 0, and the other bins should get the ratio 0. `s5p_truths.py` finds the remainder by subtraction and can get about -2e-16 of the cell's cross section. That is below 0, so it sets the cell back. With +2e-16 it would not have.
- **How it was found:** on 2026-12-23 the second program (#2754), which adds up the remainder directly, stopped on the first twelve real files. They differ in 10 entries, spread over 7 of the 12 files.

## 2. The rule

**A remainder within 1e-12 of the generator's cross section in the test cell, on either side of 0, counts as 0.** The bins that share it get the ratio 0, and the cell is not set back.

- **Why 1e-12:** `s5p_truths.py` already uses this tolerance when no bin is left to share the remainder. It is far above the rounding seen and far below the 1e-9 to which every file must keep the cell's integral.
- **Outside this tolerance** nothing changes, on either side.
- **Where:** in `ratios139.py`, for the fine, merged-by-2 and merged-by-4 files of all four generators, and for their three lists. `s5p_truths.py` and the second program stay as they are.

## 3. What it changes

- **In a cell that was set back only by rounding,** the file now has the shape that the declaration describes. The cell leaves the list, unless another of the generator's files has it there for a different reason. Its steps then count in r.
- **If the file is the fine one,** the tested hypothesis changes in that cell too, from MnvTune's shape to the generator's. The shift k F d1 follows from the new files.
- **The rule can only shorten the lists of affected cells.** Whether r becomes larger or smaller is not known.

## 4. Known when this was written

- **Nobody has computed r** at 139.57 MeV. The author has opened no 139.57 MeV ratio file.
- **The number of affected test cells was known, without and with this rule:**

| generator | without | with |
|---|---:|---:|
| GENIE | 4 | 1 |
| GENIE+MEC | 3 | 2 |
| NuWro | 3 | 0 |
| GiBUU | 8 | 6 |

- **No generator crosses the limit of one fifth because of the rule.** GiBUU, with the most affected cells and the fewest tested ones, has 8 or 6 of its 72 (at most 14 are allowed).
- **The 135 MeV files were made without this rule.** The counts for them in amendment 2 can include such cells. The director has the cells counted from the committed files later. No 135 MeV file or result is changed here.

## 5. Checks before the files are used

- **Made-up cells** with a remainder just inside and just outside 1e-12, on both sides of 0. Inside, the cell keeps its shape and the shared ratio is exactly 0. Outside, the result is that of `s5p_truths.py`.
- **All twelve files are built again, once,** and committed before they are compared. The files at `929eb72b17035ed5152bd3b72169388ea235cb7d` are superseded and stay in the history.
- **The second program must agree** with all three lists and every ratio. Any difference goes to the director.
- **Each file lists the cells that this rule changed.** `FREEZE.json` gives their number.
