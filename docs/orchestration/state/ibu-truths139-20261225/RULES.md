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

**The program:** `nd-unfolding/ibu_truths139/ibu_truths139.py`, sha256 e8f90d81ccfdc13730b6ded9e6c95240fbeb78f23869ff5a9ade8991fc3b6e96. It was tested on made-up events only. Its tests found all 84 planted faults (`mutants.txt`).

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
   - 9.03 was set for twelve readings. Here there are four, and I keep it.
3. **More iterations (PR-2b):** ρ at 200 against ρ at 5, with 0.05: "falls", "rises" or "flat". For the record only.
4. **Flags (PR-3):** which truths are flagged with each method. A method "clears at these truths" if neither GiBUU nor the tilt is flagged; otherwise it "does not clear at these truths". New flags are named. This reading is descriptive.

## What the note may say
The place is Sec. 4, "Binned IBU", and one half-sentence in the conclusions. **How far OmniFold itself moves is TRUE-WEIGHTS-139's result,** and its sentence comes from there. No number of this test goes into the text. The whole table is in the record.

**Sentence 1, how far IBU moves.** "On the same simulated data, our 5D binned IBU, with only two true bins in each observable, …"

| reading 1 for IBU | the rest of the sentence |
|---|---|
| too far, both | "moves too far in both tests." |
| too little, both | "moves too little in both tests." |
| within 5%, both | "recovers the change to within 5% in both tests." |
| different | the phrase for GiBUU "for GiBUU", then "and" and the phrase for the tilt "for the tilt": "moves too far", "moves too little", or "recovers the change to within 5%" |

**Sentence 2, only where reading 2 is "same".** "For {GiBUU / the tilt / both}, the difference between the two methods stays below the limit that we set in advance."

**Sentence 3, the flags of GiBUU and the tilt.** One phrase for each, joined by "and", or by "but" where they differ:

| OmniFold | IBU | phrase |
|---|---|---|
| flagged | not | "with IBU, {truth} is no longer flagged" |
| flagged | flagged | "with IBU, {truth} is still flagged" |
| not | flagged | "{truth} is flagged with IBU, but not with OmniFold" |
| not | not | "{truth} is flagged with neither method" |

**Sentence 4, the other generators** (Tune v1, GENIE, GENIE with MEC, NuWro). Each is named.
- Flagged with IBU only: "IBU is also flagged for {names}, which OmniFold passes." The words "which OmniFold passes" need OmniFold unflagged here and in CLOSURE-139's committed grade with the same covariance. A name that fails the second condition goes into its own sentence: "IBU is also flagged for {names}."
- Flagged with OmniFold only: "OmniFold is flagged for {names}, and IBU is not."
- Flagged with both: "Both methods are flagged for {names}."
- No other generator flagged with IBU: "IBU is flagged for none of the other generators."

**Sentence 5, always:** "Both methods are judged with the covariance of the OmniFold result, because this test gives IBU none of its own."

**Conclusions:** the half-sentence "while our 5D binned IBU, with only two true bins in each observable, moves too far from it" keeps its place. Its verb phrase becomes that of sentence 1. "On the 135 MeV version of this analysis" goes only if OmniFold's half of the sentence is at 139.57 MeV too.

**If there is no result in time,** the present sentences stay, with "135 MeV". That holds if the reading and the recalculation aren't both done by 29 December, 18:00Z, or if a control fails.
**If only the tilt's file is late** (29 December, 06:00Z), the tilt stays out of sentences 1 to 3, "in both tests" becomes "for GiBUU", and "clears" is not used.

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

## Controls. If one fails, there is no reading
1. The sha256 of every input and every program file that is used.
2. **The same code at 135 MeV:** the prior and the tilt at split 991000, for all nine numbers of iterations. ρ and RMS bias agree with November's committed readout to 1e-9 (relative). Its result is known already, so it may be read at once.
3. **The same simulated data as OmniFold's,** for each experiment: the true cross section in every bin, and eight sums over the data, agree to 1e-12 (relative). The program prints only "equal bit by bit", "equal to 1e-12" or "not equal".
4. Every number is finite, and every true cell is above zero.

## Order
1. tier3-design checks this text, and the director binds it. `review` reads the rules and the program, with its yes by 27 December, 18:00Z. Otherwise the test waits for January.
2. The director's line names the program's sha256 and the files it may open. Nothing opens a file before that.
3. Control 2 runs, then the one run of `unfold`. It writes one new file into the closed folder `ibu-truths139-closed` and prints no result. Its sha256 goes to the director. Nobody opens it, not even its author.
4. A run is repeated only after a machine fault that left no output.
5. The reading waits for REF-G1's limits to be pushed, and for the director's line in `BOUND.md`. Then tier3-design runs `read`, and `review` recalculates the result with its own program.
6. All numbers go into the record, whichever way they come out. Lanes that mustn't see results of this kind get none.
