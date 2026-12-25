# Binned IBU on simulated data with a known truth, in the sixteen cells at 139.57 MeV: rules (draft)

**By:** ibu-chi, 25 December 2026, for the director's task of the same day. **Not bound yet.** The director binds this text by 26 December, 12:00Z, after tier3-design has checked it.
**Simulation only.** **CITABLE FOR:** how our 5D binned IBU does on these simulated data, beside OmniFold. **NOT CITABLE FOR:** which method is right on the real data, or a coverage of either.
**CANNOT AUTHORIZE:** a job, opening a file, or a sentence of the note outside the ones below.

## Question
The note compares OmniFold and our 5D binned IBU on simulated data with a known truth, at 135 MeV. What comes out at 139.57 MeV, by the same rules?

The 135 MeV rules are `measurement-paper/5d-community-20261024/FD-PRR-DECLARATION.md`, sections 3.4, 3.5, 4, 5.2 and 5.3. **They hold here word for word, except for the changes listed below.** "OmniFold" below is what that file calls B0: five iterations, half of the simulation.

**What I knew before writing this**
- All results of the 135 MeV test, and the note's sentences about them.
- At 139.57 MeV, one thing about the tilt from `FIVE-SHAPES.md`, section 4: OmniFold's result exceeds the limits only with the covariance without the added fluctuation term.
- No other grade, bias or missing fraction at 139.57 MeV, of either method. <!-- absence-ok: this author's own knowledge at the time of writing, not a claim that no such result exists -->

**The program:** `nd-unfolding/ibu_truths139/ibu_truths139.py`, sha256 aef302ff6b8b3f57b384298444b82cef65d95c5b12934a226e2ac5dbe90b9f4f. It was tested on made-up events only. Its tests found all 84 planted faults (`mutants.txt`). After that, only the pinned sha256 of `read_grades.py` changed (PR #2957).

## The simulated data
- **Events:** version 2's `of_inputs_5d_v2.npz`, sha256 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f. The real data in it are never read. The program names every array it reads.
- **Background:** `bkg_dump.npz`, sha256 2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955. This is the 135 MeV file. The two arrays used here are byte for byte those of version 2's file, and the program checks the sha256 of each.
- **How they are made:** by `s5p_nullexp.build`, as for OmniFold. One half of the simulation, with the truth's weights, is the data. The other half does the unfolding. No statistical fluctuation is added.

| truth | first split (seed) | weights |
|---|---|---|
| MINERvA Tune v1 | 2170000 | none: this is the simulation's own truth |
| GENIE | 2170100 | ratio file at 139.57 MeV |
| GENIE with MEC | 2170200 | ratio file at 139.57 MeV |
| NuWro | 2170300 | ratio file at 139.57 MeV |
| GiBUU | 2170400 | ratio file at 139.57 MeV |
| q3 tilt, amplitude 0.3 | 2170400 | `q3_given_eavail_w` on top of Tune v1 |

- **The list is fixed.** The other known truths of the 135 MeV test follow in January, under their own line of the director.
- **Tune v1 is the prior.** At 135 MeV, "nominal" and "Tune v1" were the same hypothesis too. So its missing fraction is undefined, and its RMS bias is printed instead.
- **Four more splits for GiBUU:** 2170401 to 2170404. They only set how large a difference must be to count, and OmniFold's files are at the same splits. The prior's truth is taken at the same split each time.
- **Ratio files:** `v2-20261130/joint139-20261223/inputs/ratios/`, at the sha256 that CLOSURE-139 names. The program checks each.

## The two methods
- **IBU:** REF-G1's, unchanged. D'Agostini's update with the background as a known term, two true bins in each of the five observables, results summed to the sixteen cells. Iterations: 1, 2, 3, 4, 5, 10, 20, 50, 200. **Five is the primary number.** The version with the background subtracted is printed beside it and read by nothing.
- **OmniFold:** the committed runs, five iterations each. For the five generators, `xsec_flat` of CLOSURE-139's half-simulation files (list `v2-20261130/closure139-20261222/half-80.sha256`, sha256 33a2954b61e6577b8d8aac441b2b13c185929783ccfb4b931947afe0f284122b). For the tilt, `xs_k5` of the run B0 of TRUE-WEIGHTS-139.

## The quantities
With X̂ the unfolded cell, X the true one and P the prior's at the same split:
- **Missing fraction:** ρ = −Σ b d / Σ d², with d = (X − P)/P and b = (X̂ − X)/P, over the cells with |d| ≥ 0.01. At ρ = 1 the result is the prior. At ρ = 0 the change is fully recovered. Below 0 the method moves too far. With fewer than two such cells it is undefined.
- **Grade:** the relative bias X̂/X − 1 in the sixteen cells. **Flagged** means p < 0.01 (χ², 16 degrees of freedom), or |z| > 2 in some cell.

### The uncertainty behind the limits
**Both methods are graded with version 2's covariance of the OmniFold result.** IBU has no covariance of its own in this test. The same was true at 135 MeV.
- **The test** uses the covariance without the added fluctuation term (`v2-5d-20261222/fd/with-cpl/block/cpl_block.npz`, sha256 49d031a700552e3b613b30cf21100a9076beb0693a64d547866374066608d22b). The one with the term (`…/with-vf/block/vf_block.npz`, sha256 c3261d16e17b067cc40218abf3b9d5c89d28da599f457c16f7c9bba5a7ff2e8b) is printed beside it. Both are read as in CLOSURE-139, by its own functions, with the noise term zero.
- **Model spread:** the truth's own generator is left out of it: MEC for GENIE with MEC, NuWro for NuWro, GiBUU for GiBUU, and none for Tune v1, GENIE and the tilt. This is CLOSURE-139's table.

## The readings
1. **How far each method moves,** for GiBUU and the tilt at the first split:
   - ρ ≥ 0.05: "too little"
   - ρ ≤ −0.05: "too far"
   - between: "within 0.05"; in the note, "within 5%"
2. **IBU against OmniFold (PR-2a),** for GiBUU and the tilt: Δ = ρ(IBU, 5) − ρ(OmniFold), against δ = max(0.05, 9.03 s).
   - s is the standard deviation of Δ over GiBUU's five splits. For the tilt this is a transfer, as at 135 MeV.
   - Δ ≤ −δ: "IBU retains less". Δ ≥ δ: "IBU retains more". Otherwise "same".
   - 9.03 was set for twelve readings. For the four here it would be 6.76. I keep 9.03. The larger limit makes "same" easier to reach, and "same" is what allows sentence 2 below.
3. **More iterations (PR-2b):** ρ at 200 against ρ at 5, with 0.05: "falls", "rises" or "flat". For the record only.
4. **Flags (PR-3):** which truths are flagged with each method. A method "clears at these truths" if neither GiBUU nor the tilt is flagged; otherwise it "does not clear at these truths". New flags are named, and the label "without new flags" isn't used. This reading is descriptive.

## What the note may say
The place is Sec. 4, "Binned IBU", and one sentence in the conclusions. The whole table is in the record. The only number that may go into the text is the limit δ.

**Sentence 0, how far OmniFold moves:** "For GiBUU and the $q_3$ tilt, OmniFold …", from reading 1 for OmniFold at the first split. It is the same number as TRUE-WEIGHTS-139's (B0 after five iterations), so the two can't disagree. That study's own text covers Sec. 4.1, 4.4 and 3.1, not this sentence.
**Sentence 1, how far IBU moves:** "On the same simulated data, our 5D binned IBU, with only two true bins in each observable, …"

| reading 1 | the rest of either sentence |
|---|---|
| too far, both | "moves too far from the prior in both tests." |
| too little, both | "moves too little from the prior toward the truth in both tests." |
| within 0.05, both | "on average recovers the change to within 5% in both tests." |
| different | the phrase for GiBUU with "for GiBUU", then "and" and the phrase for the tilt with "for the tilt" |

"On average" is there because ρ averages over the cells: a single cell can be further off.

**Sentence 2, only where reading 2 is "same":** "For {GiBUU / the tilt / both}, the missing fractions of the two methods differ by less than {δ, rounded up to two decimals}, the smallest difference that we count."

**For sentences 3 and 4: OmniFold's flag must be the published one.** OmniFold is graded here at one split, but in CLOSURE-139 with the mean over many, so the two can differ. OmniFold's word comes from its committed grade there, with the same covariance. Where the flag here says otherwise, the note gives IBU's flag only. In sentence 3 the phrase is then "with IBU, {truth} is flagged" or "with IBU, {truth} is not flagged". The reader makes this comparison, and the record names each difference.

**Sentence 3, the flags of GiBUU and the tilt.** One phrase for each, joined by "and", or by "but" where they differ:

| OmniFold | IBU | phrase |
|---|---|---|
| flagged | not | "with IBU, {truth} is no longer flagged" |
| flagged | flagged | "with IBU, {truth} is still flagged" |
| not | flagged | "{truth} is flagged with IBU, but not with OmniFold" |
| not | not | "{truth} is flagged with neither method" |

**Sentence 4, the other generators** (Tune v1, GENIE, GENIE with MEC, NuWro). Each is named.
- Flagged with IBU only: "IBU is also flagged for {names}, which OmniFold passes."
- Flagged with IBU, where OmniFold's flag here differs from its committed grade: "IBU is also flagged for {names}."
- "Also" is left out if IBU is flagged for neither GiBUU nor the tilt.
- Flagged with OmniFold only: "OmniFold is flagged for {names}, and IBU is not."
- Flagged with both: "Both methods are flagged for {names}."
- No other generator flagged with IBU: "IBU is flagged for none of the other generators."

**Sentence 5, always:** "Both methods are judged with the covariance of the OmniFold result, before we enlarged it (Appendix A.5), because this test gives IBU none of its own." If a flag named in sentence 3 or 4 is different with the added term, one more sentence says so: "With the enlarged covariance, {truth} is {not} flagged with {method}."

**Sentence 6, always, until January's truths are read:** "In the 135 MeV version, IBU is flagged for three other truths that OmniFold passes, and for which we have not repeated IBU." They are W3, stage0c_gibuu and closure_nuwro (November's readout, PR-3, `IBU_K5`, `new_flags`; the fourth there, NuWro, is repeated here).

**Conclusions.** The sentence changes only if both of its halves are at 139.57 MeV. Otherwise all of it stays, with "135 MeV". If it changes:
- Its first half, "retain part of the starting distribution", needs "too little" for OmniFold in both tests. Otherwise it takes the phrase of sentence 0.
- Its second half takes the phrase of sentence 1: "moves too far from it", "moves too little from it", or "on average recovers the change to within 5%".

**"Flagged"** stands for whatever word the note's appendix uses for this rule when the text is final.

**If there is no result in time,** the present sentences stay, with "135 MeV". That holds if the reading and the recalculation aren't both done by 29 December, 18:00Z, or if a control fails.
**If only the tilt's file is late** (29 December, 06:00Z), sentences 0 to 3 are about GiBUU only, with "in the GiBUU test" for "in both tests", and "clears" is not used. One sentence keeps the tilt's older result: "In the 135 MeV version, OmniFold moves too little for the $q_3$ tilt and IBU too far, and with IBU the tilt is no longer flagged."

**Not allowed, whatever comes out:** that one method is better, that IBU confirms or contradicts the measurement, or a cause for the difference.

## Changes from the 135 MeV rules
| 135 MeV | here | why |
|---|---|---|
| 135 MeV files, one split 991000 for all truths, floor splits 994001 to 994004 | 139.57 MeV files, each truth at its first split of CLOSURE-139, floor splits 2170401 to 2170404 | OmniFold's committed runs are at these splits |
| twelve truths | five generators and the tilt | the director's list; the others follow |
| IBU's data captured from OmniFold's own queue line | built again here by the same function | the run is at home. Control 3 compares truth and data with OmniFold's files |
| covariance of the 135 MeV result | version 2's, without the added term; with it beside | the same rule as CLOSURE-139 |
| twelve primary readings | four | only IBU's readings are repeated |
| R-ID, R-SUP | left out | descriptive there, and read by nothing |
| only the difference between the methods is read | reading 1 too: "too little", "too far", "within 0.05" | the note says how far each method moves. The limit is FD-PRR's 0.05 |
| IBU with the background as a known term only | the version with the background subtracted is printed too | read by nothing |
| label "without new flags", over twelve truths | not used; new flags are only named | there are six truths here |
| control C-IBU(a): REF-G1's NuWro closure to 1e-12 | control 2: two of November's experiments to 1e-9 | see control 2 |

## Controls. If one fails, there is no reading
1. The sha256 of every input, and of every program file that computes a number.
2. **The same code at 135 MeV:** the prior and the tilt at split 991000, for all nine numbers of iterations. ρ and RMS bias agree with November's committed readout to 1e-9 (relative). Why not 1e-12: November's numbers come from another machine with other library versions, and small rounding differences can add up over the sums and 200 iterations. 1e-9 is still far below every limit here. The result is known already, so it may be read at once.
3. **The same simulated data as OmniFold's,** for each experiment: the true cross section in every bin, and eight sums over the data, agree to 1e-12 (relative). The program prints only "equal bit by bit", "equal to 1e-12" or "not equal".
4. Every number is finite, and every true cell is above zero.

## Order
1. tier3-design checks this text, and the director binds it. `review` reads the rules and the program, with its yes by 27 December, 18:00Z. Otherwise the test waits for January.
2. The director's line names the program's sha256 and the files it may open. Nothing opens a file before that.
3. Control 2 runs, then the one run of `unfold`. It writes one new file into the closed folder `ibu-truths139-closed` and prints no result. Its sha256 goes to the director. Nobody opens it, not even its author.
4. A run is repeated only after a machine fault that left no output.
5. The reading waits for REF-G1's limits to be pushed, and for the director's line in `BOUND.md`. That line names the tilt's file only after the reading of TRUE-WEIGHTS-139 is written, because the file is one of the 36 which that study reads together. Otherwise the tilt stays out. Then tier3-design runs `read`, and `review` recalculates the result with its own program.
6. The record gives the libc6 version of the run: this machine's was updated on 25 December, 06:31Z. If a control fails by a last digit, no limit is loosened.
7. All numbers go into the record, whichever way they come out. Lanes that mustn't see results of this kind get none.
