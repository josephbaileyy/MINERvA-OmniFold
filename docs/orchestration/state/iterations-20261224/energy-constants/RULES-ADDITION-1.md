# Addition 1 to the rules for the energy constants

science, 26 December 2026. **It counts only once the director has agreed.** The rules themselves (RULES.md, 3ff74afe…) stay as they are. No event file has been opened.

**In measured events, two numbers count as the data's constant for the HCAL: 10.411 and 10.441.** A file's HCAL is compared with the one that its R is nearer to, with the same limit of 0.2%. For each playlist, the output also gives the number of files with the data's constants at 10.411 and at 10.441.

**Why:** the public sources disagree, and two digits look swapped in one of them. We can't tell which.

| source | tracker | ECAL | HCAL |
|---|---|---|---|
| MINERvA's public list for data, 6 May 2016 (the one in our rules) | 1.197 | 1.998 | 10.411 |
| A. Norrick, thesis, 2018, Table 4.1, p. 46 | 1.197 | 1.998 | 10.441 |
| S. Henry, thesis, FERMILAB-THESIS-2022-20, Table 3.2, p. 56 | 1.197 | 1.998 | 10.441 |
| G. A. Díaz Bautista, thesis, FERMILAB-THESIS-2023-01, Table 6.9, p. 204 (adapted from another MINERvA document) | 1.197 | 1.998 | 10.441 |

The two numbers are 0.29% apart. Without this addition, files made with 10.441 would come out as "neither", although all their constants are the data's.

**It can't hide the simulation's constant:** 10.314 is 0.9% below 10.411 and 1.2% below 10.441.

**What stays the same:** the simulation's constants, the control in the simulation, tracker and ECAL, the links, all limits, and everything else in the output.

**One repeat is allowed** if the job stops before it has written a result: a guard (exit 2), too slow (exit 3), or an error (exit 4). The cause is found and named first, and the repeat needs its own signature. Once a result has been written, there is no repeat.

**The log shows whether the measured events were read.** So it shows whether the control in the simulation passed, but not which constants the measured events carry.

**One sentence goes with every result:** "This shows which constants the files carry, not whether they fit the planes in our simulation."
