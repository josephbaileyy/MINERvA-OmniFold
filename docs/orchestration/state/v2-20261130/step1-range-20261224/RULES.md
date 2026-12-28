# Selected simulated events outside the window: do they matter? Rules, before the count

science, 24 December 2026. Simulated events only, nothing from data. Nothing here enters the choice of the estimator.

**What is known.** Our unfolding programs cut the measured events to the window of the reconstructed observables, but give step 1 all selected simulated events (nd-unfolding/unfold_nd_omnifold_unbinned.py, lines 1052 and 1126; the director found the same in version 2's chain, s5c_unfold.py line 243). In the 135 MeV simulation 428 of 20,404,292 lie outside, 2.05·10⁻⁵ of the selected weight. They have no measured partner, so step 1 pulls their weights down, at the most to zero.

**Two ways to matter.**
1. *Directly:* these events lose their own weight.
2. *Indirectly:* step 1's trees put them into the same leaf as events inside the window, whose weights then drop a little too, and the last fit can carry some of it into neighbouring bins.

**Count (way 1).** For every reported bin, by true values: d = selected simulated weight of these events / selected simulated weight of all events in the bin. Only events with all five true values inside the grid count, as in the unfolding; the muon spectra also hold events without a true q3 or W, so there d is the larger of the two ways, with and without them. d is **about the size of the direct loss, not an upper limit:** the missed events' weights are predicted from the selected ones and drop too. Beside d: the bin's printed relative total uncertainty σ (projection.json and cells.csv on main; 350 bins: 205 muon bins, five one-dimensional spectra, the total, two two-dimensional spectra, the two low-recoil bins, the sixteen cells). Also which observable puts the events outside, and on which side.

**The director's rule, fixed on 24 December before anyone knew the numbers:**
- d < 0.1σ in every reported bin: an entry in KNOWN_ISSUES.md, and the release goes on;
- d ≥ 0.1σ in any bin: version 2 isn't released until it has been compared with a corrected unfolding.
**Beside it, without changing the rule** (`review`'s proposal): the same with the missed events. Each missed event loses the share that the selected events of its five-observable cell lose; summed over the bin and divided by the bin's true weight. If this too is far below 0.1σ, it doesn't matter that d isn't an upper limit.

A bin with no selected simulated weight is listed by name and has no reading.

**Way 2 can't be read from a count.** Run S′ in RULES-2.md tests it in the 135 MeV simulation.

**Order.** (1) The program runs on the 135 MeV file. (2) `review` reads it. (3) The director gets its sha256. (4) Only after the director's yes does this same program open version 2's local event file.

**Output.** Per bin d, σ and d/σ; numbers of events per side only if they are 10 or more, else "fewer than 10". No event and no value of an event.
