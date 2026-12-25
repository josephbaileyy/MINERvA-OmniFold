# TRUE-WEIGHTS-139: record

By tier3-design. The rules are `TRUE-WEIGHTS-139.md` (sha256 `8a0cdad327095a4ccf69fa505b03819e15e9d3a5ba71b1f79566b3799a5e166d`) and `TRUE-WEIGHTS-139-CLARIFICATION-1.md` (sha256 `3b9d7bf8052f7a48e5773092d7843e7f940e58132dc4cc169b4ab60e028fe42a`), both bound by the director on 2026-12-25.
This file holds no result. The result gets a folder of its own.

## Written on 2026-12-25, before any of the 36 files exists

1. **The programs.** `nd-unfolding/tier3/t3p139_probe.py` (`d2c7b87cc20adb5fc90c8c81650e6b282e905dfdf7a12a048cc60076f73c9c3c`) makes the 36 files. `nd-unfolding/tier3/t3p139_read.py` reads them once. The director's start names the sha256 of the list of the 36 files.
2. **The rule is Tier 3's own program.** The quantities, limits, classes and labels come from `t3p_read.py` (`f4c221dda95fbbdf2318f7fcdde57b9e1b7fb265e85b13e1dea15341cf069295`), whose functions are called unchanged. `t3p139_read.py` changes only what section 2 of the rules names.
3. **Which 135 MeV check the reader passed.** The 135 MeV files are not here. So all readings were made again from the quantities in the committed 135 MeV readout, and they equal the committed readings exactly. The step from the files to these quantities was tested on made-up files with known answers, as section 5 of the rules allows. The reader repeats the first check at every start.
4. **What the lost part of C-PAIR means.** At 135 MeV, bit-by-bit comparisons with an earlier study showed that following the unfolding step by step does not change it, for both truths and at 5, 10, 20 and 50 iterations. Here that is shown for GiBUU at five iterations only. For more iterations, and for the tilt, it rests on C-TRACE and on the 135 MeV comparison with the same loop.
5. **C-P, the second calculation of the prior.** `prior_again` uses numpy only. In a fine bin with events, the efficiency correction cancels the number of events, so the prior there is `denom_nd` divided by flux, targets, exposure and bin volume. The calculation therefore tests which bins have events in the half used, the file's constants and the bin volumes.
6. **C-ZERO refers to the half that is unfolded.** Only there is a true weight of 0 replaced by 1e-4. The record of the result gives the number of these events and the largest change, both for that half.
7. **The results are not independent of two others.** The five half-simulation files are also behind the hybrid's grade and the joint test. Neither may be quoted as confirming the other.
