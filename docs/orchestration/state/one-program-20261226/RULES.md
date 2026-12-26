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
- **Tests:** `test_one_program.py` and `test_select_variables.py`; `mutants.py` plants faults, and the tests must find all of them (`mutants.txt`: 52 of 52).

## The simulated files
- **Source:** the simulated events of the 135 MeV file `of_inputs_5d.npz` (sha256 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f) and the simulated background of `bkg_dump.npz` (2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955). Only the arrays named in `settings.json` can be read.
- **Two separate samples** of 3,000,000 events each. One is the simulation all three programs unfold with. Pseudo-data come from the other: whole events, drawn with a truth that differs from the simulation by up to 20% in pT and a slope in p∥, plus drawn background events.
- **The same events in both forms:** ROOT files for D and G, five-variable files for F. The ROOT files hold doubles that round to the stored single-precision values, as in the event loop's files.
- **Two variations:** event weights changed by up to 15% (background by 10%), and the measured muon momentum scaled by 1.01.

## The runs
24, listed in `settings.json`. All use seed 42, except where seeds are compared.
- **D with a refinement of 100 trees of 8 leaves** ("small"): seed 42 twice, seed 43, and both variations. For question 1.
- **G:** central, and both variations.
- **D with October's refinement,** 400 trees of 31 leaves: seeds 42 to 45, two bootstrap replicas and both variations.
- **F with the same refinement:** central; three runs with small coordinate shifts (201 to 203); replicas 1 and 2, with shifts 101 and 102 as in version 2; both variations.

## Changed after the director agreed to the plan, before any real test
Plan: `one-program-20261226/PLAN-comparison.md` in the hub, sha256 bf84b530bf85cddcbe444290627e10d68a94c5729a5dac903e83e404854e1bbe. Everything below was found by reading the code and by trials on made-up events (`madeup.py`). No simulated or real event of the experiment had been unfolded. The director agreed on 26 December.
1. **Refinement in question 1.** The plan said all three programs refine the background alike. That was wrong: G can only do 100 trees of 8 leaves; October and version 2 use 400 of 31. So D runs at 100/8 too when it is compared with G. The effect of the size is measured with D alone (its central run at both sizes) and printed; no limit hangs on it.
2. **Shifts instead of seeds for F.** The plan said four seeds for each program. In version 2's configuration the training seed changes nothing: all events set the trees' bin edges and none are drawn at random. So F's four runs differ by the coordinate shifts that version 2's replicas use, each less than half a single-precision step.

## How a difference is computed
In each of the 205 reported (pT, p∥) bins: **d = (other program − D) / D**, D's cross section of that bin being the denominator. The other 19 bins of the 14 × 16 grid are only checked for being zero or not, and that number is printed.
A reported bin without a single simulated event in the unfolding sample is left out and named. More than five such bins stop the comparison.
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
   - Central: the mean absolute difference over the 205 bins and the 16 pairs of a D run and an F run is **at most 1.5 times the yardstick.**
   - Replicas: the same, over the two pairs with the same replica number. Each variation: the same, with its one pair.
   - The printed difference of the central comparison is the mean over the 16 pairs, bin by bin.
4. **Bit for bit (question 3):** cross section and the weight of every simulated event, for a central run, a replica with its shift, and a weight variation. All bytes must agree. Controls: the unchanged file run twice gives the same bytes; another coordinate shift gives other bytes.

## What each outcome means
| comparison | outcome | meaning |
|---|---|---|
| G against D | within 1e-8 in every bin | the general program can replace the 2D driver at this refinement size |
| | not | not the same; I look for the cause and report it. Questions 2 and 3 don't depend on it |
| F against D | within the limit | **"the same within the training's own spread"**: F may make the 2D result |
| | outside the limit, but at most 0.1 of the statistical uncertainty on average and at most 0.5 in every bin | **not "the same program"**, but perhaps good enough for one program. **The director decides, with the numbers** |
| | anything else | different. No run at NERSC; I look for the cause |
| bit for bit | all bytes agree | the change is safe for 5D; it can be merged once version 2 is out |
| | not | the change stays off main; I report the cause before any limit is set |

- **An outcome holds for its own comparison.** If the central comparison passes and a replica or a variation does not, the note's 2D run waits for the director.
- **Limits stay as they are** once a real file has been unfolded. A second attempt with changed programs is a new version of these rules, and the first result stays in the record.

## What this comparison can't show
- It uses 3 of the 32.8 million simulated events, so its training spread is larger than the real one's. A difference much smaller than that spread stays unseen.
- Simulated events that were selected but lie outside the true phase space are left out of the simulated files; `make_sim.py` counts and prints them. Every true event of the simulated files is also in the truth denominator. So this comparison doesn't test how the programs treat the two exceptions.
- The checks at NERSC follow separately: the changed program makes version 2's released central weights once more, and the checksums must agree.

## Order
1. `review` reads these rules and the programs; the director binds them.
   - Here on omni-fleet, one process at a time with 3 threads, inside the slot that ops has given (at most 8 GB of memory).
2. `make_sim.py`, then `same_output.py` (question 3), then the 24 runs, then `compare.py`, once each. The programs keep finished runs and go on after a stop.
3. Results are committed as files ending in `.json.txt`, and the director gets the numbers.
