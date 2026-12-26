# Do the 2D driver, the general program and the 5D program give the same 2D result? Rules for the comparison

**By:** ibu-chi, 26 December 2026, for the director's task of the same day. **Not bound yet:** the director binds this text after `review` has read it together with the programs.
**Simulation only.** The real data in the event file are never opened.
**CITABLE FOR:** whether these three programs agree on the simulated data described here. **NOT CITABLE FOR:** a physics result, or which unfolding method is right.
**CANNOT AUTHORIZE:** a job at NERSC, a run on real data, or a merge of the changed `s5c_unfold.py`.
**This branch stays off main for now:** version 2's records and the comparison REF-G1-139 pin `s5c_unfold.py`. A change on main before version 2 is out, or before REF-G1-139 has been read, would void its replay of 26 December.

## Questions
1. Does the general program give the same 2D cross section as October's 2D driver?
2. Does version 2's 5D program, given only pT and p∥, give the same 2D cross section as October's 2D driver, as far as the training allows?
3. With all five variables, does the changed `s5c_unfold.py` give the same output as the unchanged one, bit for bit?

Joseph has decided that a 2D run with version 2's program replaces October's separate 2D result in the note's next version. Nothing goes to NERSC before 2 and 3 are answered.

## The programs
Folder `nd-unfolding/one_program/`. Every setting, limit, input and checksum is in `settings.json`; the programs stop if a file differs from it.

| | file | how it runs |
|---|---|---|
| D | `2d-unfolding/re2/re2_driver.py` | unchanged, with October's options |
| G | `nd-unfolding/unfold_nd_omnifold_unbinned.py` | unchanged, with no extra variable |
| F | `nd-unfolding/s5c_unfold.py` with the new `select_variables`, through `s5p_numerics.unfold_one` | version 2's configuration, five-variable files, variables pT and p∥ |

- `make_sim.py` makes the simulated files, `programs.py` runs D, G and F, `compare.py` judges them, `same_output.py` answers question 3.
- **Tests:** `test_one_program.py` and `test_select_variables.py`; `mutants.py` plants faults, and the tests must find all of them (`mutants.txt`: 68 of 68).

## The simulated files
- **Source:** the simulated events of the 135 MeV file `of_inputs_5d.npz` (sha256 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f) and the simulated background of `bkg_dump.npz` (2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955). Only the arrays named in `settings.json` can be read.
- **Two separate samples** of 3,000,000 events each. One is the simulation all three programs unfold with. Pseudo-data come from the other: whole events, drawn with a truth that differs from the simulation by up to 20% in pT and a slope in p∥, plus drawn background events.
- **The same events in both forms:** ROOT files for D and G, five-variable files for F. The ROOT files hold doubles that round to the stored single-precision values, as in the event loop's files.
- **Two variations:** event weights changed by up to 15% (background by 10%), and the measured muon momentum scaled by 1.01. The changed weights are stored as in version 2's input files: weights in single precision, the truth denominator summed from doubles.

## The runs
26, listed in `settings.json`. All use seed 42, except where seeds are compared.
- **D with a refinement of 100 trees of 8 leaves** ("small"): seed 42 twice, seed 43, and both variations. For question 1.
- **G:** central, and both variations.
- **D with October's refinement,** 400 trees of 31 leaves: seeds 42 to 45, two bootstrap replicas with seeds 42 and 43 each, and both variations.
- **F with the same refinement:** central; three runs with small coordinate shifts (201 to 203); replicas 1 and 2, with shifts 101 and 102 as in version 2; both variations.

## Changed after the director agreed to the plan, before any real test
Plan: `one-program-20261226/PLAN-comparison.md` in the hub, sha256 bf84b530bf85cddcbe444290627e10d68a94c5729a5dac903e83e404854e1bbe. Everything below was found by reading the code and by trials on made-up events (`madeup.py`). No simulated or real event of the experiment had been unfolded. The director agreed on 26 December.
1. **Refinement in question 1.** The plan said all three programs refine the background alike. That was wrong: G can only do 100 trees of 8 leaves; October and version 2 use 400 of 31. So D runs at 100/8 too when it is compared with G. The effect of the size is measured with D alone (its central run at both sizes) and printed; no limit hangs on it.
2. **Shifts instead of seeds for F.** The plan said four seeds for each program. In version 2's configuration the training seed changes nothing: all events set the trees' bin edges and none are drawn at random. So F's four runs differ by the coordinate shifts that version 2's replicas use, each less than half a single-precision step.
3. **After `review`'s reading of commit 9ce7e07f** (report `REVIEW-one-program.md`, sha256 2414bcc1ddf8e2bafee79e0f1c40253f12e68106648d316dd3bdff5220bfc317): the limit on the common shift; "the same" also needs both limits against the statistical uncertainty; `select_variables` accepts weights in single precision (1e-6 per cell instead of 1e-9); the events without a true W are counted.
4. **After a trial of all runs on 250,000 made-up events with these limits** (`trials-made-up-events.json.txt`): the replicas got their own yardstick, from two more runs of D. A replica trains on weights from a Poisson draw, so its training scatters more than the central one's; with the central yardstick two correct programs missed the limit (0.0135 against 0.0130). The same trial had a bin that one replica left empty, hence the rule for such bins.

## How a difference is computed
In each of the 205 reported (pT, p∥) bins: **d = (other program − D) / D**, D's cross section of that bin being the denominator. The other 19 bins of the 14 × 16 grid are only checked for being zero or not, and that number is printed.
A reported bin without a single simulated event in the unfolding sample is left out and named. More than five such bins stop the comparison.
A replica can draw none of a bin's few events. A bin that both programs then give as zero is left out of the replicas' comparison and named, again five at most. Zero in F alone counts as a difference; zero in D alone stops the comparison.
For every comparison `compare.py` prints:
- the mean, the mean absolute and the median absolute difference;
- **the largest difference, with its bin;**
- **the same difference divided by the 2D result's statistical uncertainty in that bin:** mean, median and largest with its bin.
  - **Uncertainty:** the square root of the diagonal of October's statistical covariance, `result-products-2d/V_2D_statistical.csv` of the release package, sha256 3976d81a94a391322236fc6ebd67de966edb3d7afbb610b5a3c46dcfb1e46e5b. The director allowed this file on 26 December. The program checks its checksum and that its 205 bins are the reported ones, in the same order.
  - **Both are taken as absolute numbers** in the cross section's units: the difference d times the mean cross section of D's four seeds, divided by the uncertainty. The simulated cross section isn't the measured one, but it has the same normalization, so this is a measure of size, not an exact pull.

## Limits
1. **G against D (100/8):** at most 1e-8 in every one of the 205 bins, for the central run and both variations.
2. **Controls:** D twice with seed 42 must meet that limit; D with seed 43 must not. If either control fails, no comparison counts.
3. **F against D (400/31):**
   - Yardstick: the mean absolute difference between two seeds of D, over the 205 bins and the six pairs of the four seeds.
   - Yardstick for a common shift, **r**: the mean signed difference over the 205 bins, for each of the same six pairs, as root mean square.
   - Central: the mean absolute difference over the 205 bins and the 16 pairs of a D run and an F run is **at most 1.5 times the yardstick.**
   - Replicas: the same over the two pairs with the same replica number, but with their own yardstick: the mean absolute difference between seeds 42 and 43 of D, over both replicas. Each variation: the central yardstick, with its one pair.
   - **Common shift:** the mean signed difference over the bins and pairs of a comparison is, up or down, at most 3 times what seeds alone would give: **1.5 r for the central comparison** (four runs against four: 3 × r/2), 2.1 r for the two replicas (3 × r/√2), with r scaled up by the ratio of the two yardsticks, 3 r for each variation (one pair). Four seeds fix r only roughly, so a program that differs only like a seed still misses this limit in about 6% of cases, and at least one of the four limits in about 16%.
   - **Against the statistical uncertainty:** at most 0.1 on average and at most 0.5 in every bin.
   - The printed difference of the central comparison is the mean over the 16 pairs, bin by bin. The size against the statistical uncertainty uses this mean.
   - The same sizes are printed for the six pairs of D's seeds. A single pair (each variation) holds the training scatter of both runs, so it can miss 0.1 without any difference between the programs; these six pairs show whether that is so.
4. **Bit for bit (question 3):** cross section and the weight of every simulated event, for a central run, a replica with its shift, and a weight variation. All bytes must agree. Controls: the unchanged file run twice gives the same bytes; another coordinate shift gives other bytes.

## What each outcome means
| comparison | outcome | meaning |
|---|---|---|
| G against D | within 1e-8 in every bin | the general program can replace the 2D driver at this refinement size |
| | not | not the same; I look for the cause and report it. Questions 2 and 3 don't depend on it |
| F against D | mean absolute difference, common shift and both limits against the statistical uncertainty met | **"the same within the training's own spread"**: F may make the 2D result |
| | small against the statistical uncertainty, but the mean absolute difference or the common shift is outside its limit | **not "the same program"**, but perhaps good enough for one program. **The director decides, with the numbers** |
| | mean absolute difference and common shift within their limits, but not small against the statistical uncertainty | like another seed, but this comparison can't show that the difference is small. **The director decides, with the numbers** |
| | anything else | different. No run at NERSC; I look for the cause |
| bit for bit | all bytes agree | the change is safe for 5D; it can be merged once version 2 is out |
| | not | the change stays off main; I report the cause before any limit is set |

- **An outcome holds for its own comparison.** If the central comparison passes and a replica or a variation does not, the note's 2D run waits for the director.
- **Limits stay as they are** once a real file has been unfolded. A second attempt with changed programs is a new version of these rules, and the first result stays in the record.

## Events without a true W
The 135 MeV file holds 2,801 true events without a true W. In five variables they lie outside every bin; in pT and p∥ they count.
- **Central run and its replicas:** they count like every other event, in the simulation and in the truth denominator.
- **Detector and other event-weight variations:** version 2's files give these events their central weight (`s5p_input_dumps.py`). So in 2D they don't vary.
- **Files with shifted kinematics:** version 2's files don't hold them at all. So in 2D such a variation comes out lower by about their share of the bin.
- **The simulated files here** hold them in all programs and vary them like the others, so this comparison doesn't show either effect.

`make_sim.py` counts them in the whole event file and writes their share of the true weight for every (pT, p∥) bin. `compare.py` prints the largest share with its bin, and the share divided by the statistical uncertainty.
- **At most 0.01 of the statistical uncertainty in every reported bin:** version 2's input files are used as they are, and the record of the 2D run gives the largest share.
- **More in any bin:** before the 2D run the missing events are added to the shifted files from the central file, unshifted. The director decides whether the weight variations are made again for them.

## What this comparison can't show
- **It covers no real input file of a variation.** Neither a shifted file nor a weight file from `s5p_input_dumps.py` is read here; only their form is copied. The first real one of each kind is checked at NERSC before the 2D run.
- With five variables `select_variables` hands back its input unchanged. So question 3 shows that the new functions disturb nothing; it doesn't test the selection itself. Question 2 and the tests do.
- It uses 3 of the 32.8 million simulated events, so its training spread is larger than the real one's. A difference much smaller than that spread stays unseen.
- Simulated events that were selected but lie outside the true phase space are left out of the simulated files; `make_sim.py` counts and prints them. Every true event of the simulated files is also in the truth denominator. So this comparison doesn't test how the programs treat the two exceptions.
- The checks at NERSC follow separately: the changed program makes version 2's released central weights once more, and the checksums must agree.

## Order
1. `review` reads these rules and the programs; the director binds them.
   - Here on omni-fleet, one process at a time with 3 threads, inside the slot that ops has given (at most 8 GB of memory).
2. `make_sim.py`, then `same_output.py` (question 3), then the 26 runs, then `compare.py`, once each. The programs keep finished runs and go on after a stop.
3. Results are committed as files ending in `.json.txt`, and the director gets the numbers.
