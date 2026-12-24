# Step 1's range of the reconstructed observables: tests of 24 December 2026

**PRELIMINARY.** science, 24 December 2026. The numbers for version 2 are ratios of uncertainties. Nothing here enters the choice of the estimator, the coverage or the closure criteria.

**Question.** Our unfolding cuts the measured events to the reconstructed range in all five observables, but the simulated ones only in pT and p∥. So 428 of 20,404,292 selected simulated events outside the range enter step 1. What does that do to the results, and how strongly does the unfolding react to a change this small at all?

**Start with** ENTRY-FULL.md: everything on one page. The entry in KNOWN_ISSUES.md is its short version.

| page | what it holds | rules, fixed before |
|---|---|---|
| (not here, see below) | how many of these events there are and their share per printed bin; the main numbers are in ENTRY-FULL.md | RULES.md |
| RESULT-runs.md | the whole effect in simulation: one run without these events in step 1, ten controls | RULES-2.md |
| RESULT-sensitivity.md | the reaction to tiny changes against version 2's printed statistical uncertainty | RULES-3.md, RULES-4.md, RULES-4-ADDITION.md, RULES-CENTRAL.md |

**Checked:** `review` recalculated the runs' reading and both comparisons with programs of its own; the count was checked from window.py's output, not from the event file. RULES-CENTRAL.md and recalc_repeats.py are `review`'s. That program's header still keeps its output to three readers, which was the rule for the run; the director released the results on 24 December 2026. The director fixed or approved the rules.

**Programs:** window.py and table.py (count), step1.py (the runs), read_runs.py and list_bins.py (their reading), compare_stat.py, make_inputs.py and read_repeats.py (the uncertainties), check_corner.py. read_runs.py sums pT, p∥ and the total over all 224 muon bins instead of the 205 reported ones; check_corner.py shows that this changes nothing, because the 19 others are empty in the simulation. The programs are stored as they ran. Their paths belong to the hub folder of the science lane, so they don't run from here.

**File names:** results in JSON end in .json.txt here, so that the results index doesn't copy them. The pages and programs name them without .txt.

**Not in the repository:**
- RESULT-count.md, sha256 581fb2cd7ebdda6a16e97077a1bf11267003b6bf3b93dedd4d5e32152fcf7e20, the page on the count: it gives the largest share per spectrum, which may come from a single event;
- window-v2.txt, sha256 cd05fb1eee0b38e77c66e6feac1f191c4861bf40f61f9b759ac68d3657a45bd5, and window-135.txt, ee34aa6c…: shares per bin, some of which may come from a single event;
- the runs' outputs, window-2.npz 2513ce8964b405de80cc6bc8c5cc65034b227f95ef1cf2ea52efcf67b1a2eb6e and more-1.npz 76e20086b840eb535ae7a1792c3e7441804ce798f7273811610cd788d551755d: sums in fine cells, for the same reason;
- the list of the 2,022 files that read_repeats.py opened, inputs-repeats.json 5d1ab109fabea84528694cc846103de7763a513430b9fe7d3d3760add2f5c582.
They are in the hub, in science/window and science/step1.
