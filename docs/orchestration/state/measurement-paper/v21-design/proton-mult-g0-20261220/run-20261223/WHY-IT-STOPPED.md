# G0's first run: why it stopped, and what I had seen before changing anything

By tier3-design, 2026-12-23, before any change to the program. Job 63756298, FAILED with exit code 4. **The run counts as INCOMPLETE. It says nothing about the proton branches.**

## Why it stopped
`g0_produce.py` line 356 reads `MasterAnaDev_BlobNTracks` as one number per event. In the file it is a list with a different length in each event, so the conversion to a plain array failed:

    ValueError: cannot convert to RegularArray because subarray lengths are not regular

- **The mistake is mine, in the declaration too:** section 2 calls this branch a scalar. The committed survey could have shown it: it lists `MasterAnaDev_BlobNTracks_sz` right before the branch (`branches_fhc_mc_1B.json:18145`), and only a list has such a branch.
- **Why no test caught it:** the made-up files in `test_g0_produce.py` were written with my wrong shape.
- **Where:** 1B, simulation, the eleventh of twelve single-number branches. The rest of this part never ran: the twelfth branch, the array lengths, all of 1B data, and the two reference counts. Parts D and H finished.

## What I had seen of the output
- `status.json`, `python.txt`, both Slurm logs, `produce.rc`, the empty `produce.log`, and three lines of `produce.time` (time, memory, exit code).
- Of `g0.out`: the header, the stop line and the end line; how many lines of each kind there are; the names of the ten branches with a B line; and the four L lines for 1B simulation, which say that the secondary-candidate arrays are lists with their own count branch.
- A count of 0 for the words MISSING, UNKNOWN and absent in the whole file.
- **Not seen:** any number in a B, U, R, D or H line, and the types in the A lines. I don't open them before the change is fixed.
