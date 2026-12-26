# Lines the director added for the readings of the closure study at 139.57 MeV

`nd-unfolding/closure139/read_grades.py` reads this file. It looks for one row for each reading and takes no result without it. Only the director decides on a row.

## The closures with a tilted prior and the nominal grade

Added by the director on 24 December 2026:

```
GRADE-PRIOR-TILT BOUND 2026-12-24 without 49d031a700552e3b613b30cf21100a9076beb0693a64d547866374066608d22b with c3261d16e17b067cc40218abf3b9d5c89d28da599f457c16f7c9bba5a7ff2e8b shifts 473206c8a67e2b579dd37c794bd978e8961ab0d9b8e96f60a3f120e51c03bffc
```

The three files, each with the sum in the row above:
- without: `docs/orchestration/state/v2-5d-20261222/fd/with-cpl/block/cpl_block.npz`
- with: `docs/orchestration/state/v2-5d-20261222/fd/with-vf/block/vf_block.npz`
- shifts: `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/cmodel139-20261222/readout/cmodel_5d_139.json`

**The row alone doesn't start the reading.** The director gives the start separately. If one of the three files changes before that, the check of the row is repeated.

## The closures with the five generators

Added by the director on 25 December 2026, after the joint test's `FREEZE.json` was bound:

```
GRADE-GENERATORS BOUND 2026-12-25 without 49d031a700552e3b613b30cf21100a9076beb0693a64d547866374066608d22b with c3261d16e17b067cc40218abf3b9d5c89d28da599f457c16f7c9bba5a7ff2e8b shifts 473206c8a67e2b579dd37c794bd978e8961ab0d9b8e96f60a3f120e51c03bffc files 33a2954b61e6577b8d8aac441b2b13c185929783ccfb4b931947afe0f284122b
```

The four files, each with the sum in the row above:
- without, with and shifts: the same three files as for the first row
- files: `half-80.sha256`, beside this file. It lists the 80 half-simulation files, 16 for each generator, each with its sum.

**This row doesn't start the reading either.** The director gives the start separately. If one of the four files changes before that, the check of the row is repeated.

## The closures with the five truths that change one to five observables

Added by the director on 26 December 2026, after the two lists were rebuilt from the bound task list and the fetched sums:

```
GRADE-SHAPES BOUND 2026-12-26 without 49d031a700552e3b613b30cf21100a9076beb0693a64d547866374066608d22b with c3261d16e17b067cc40218abf3b9d5c89d28da599f457c16f7c9bba5a7ff2e8b shifts 473206c8a67e2b579dd37c794bd978e8961ab0d9b8e96f60a3f120e51c03bffc files 8ed77ee4f6eedea695c2041ea501ce3c7c8945cd5dac1dcb00828e8a89ec3071 ratios 857766a3a5c7418d21e86c42414913bd9d147c4f0303053a99eb7071c55fbe16
```

The five files, each with the sum in the row above:
- without, with and shifts: the same three files as for the first row
- files: `shapes-81.sha256`, beside this file. It lists the 80 pseudo-experiments, 20 for each of four truths, and the NuWro closure file, each with its sum.
- ratios: `shapes-ratios.sha256`, beside this file. It lists the five ratio files that define the truths.

**This row doesn't start the reading either.** The director gives the start separately. If one of the five files changes before that, the check of the row is repeated.
