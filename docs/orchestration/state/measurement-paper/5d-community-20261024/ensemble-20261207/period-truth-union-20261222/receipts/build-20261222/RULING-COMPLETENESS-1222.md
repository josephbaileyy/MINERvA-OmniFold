# Ruling COMPLETENESS-1222: two completeness values above 1e-3 (the director, 2026-12-22)

It covers the two values over the limit in this folder's `README.md` and `report.json`: the largest |c - 1| of `period_PB` (1.39e-3) and of `bank`,
Flux universe 0 (0.202). c is a fine cell's summed event weights over its truth denominator. The limit stays 1e-3 for everything else.

## 1. `period_PB`: accepted

Two neighbouring cells, (1,3,2,1,1) and (1,4,2,1,1), differ by one event each, in opposite directions: 1 in 720 and 1 in 785. The same two cells
show it in the whole run, at 4.3e-4 of 2,294 events. One event sits on the other side of the p-parallel edge they share. The truths of all three
periods may be used as built.

This accepts these two cells at this input only. A third cell above 1e-3, or a larger value, is a new STOP.

## 2. `bank` (the weight-only universes): accepted for one route only

**Cause.** `runEventLoopOmniFold.cpp` (KNOWN_ISSUES 12) gives an event that was not reconstructed the central weight in every universe. The truth
denominator has each event's real universe weight. So c differs from 1 by design, and the comment there says so.

**Allowed:** any use in which each fine cell's total is the member's own `xsec_flat`, which the extraction has already divided by c. The union
histograms do this: `ensemble_common.cell_factors` scales the rows of a fine cell to that value.

**Not allowed:** summing a weight-only universe's per-event weights with completeness 1. That is wrong by c.

**What the readout must check, for every weight-only universe it reads:** its union histogram re-sums to its `xsec_flat` in every fine cell, relative
1e-12 (C-UNION (a)). The size of c is printed and has no limit for this class. Only one universe's c has been measured; the others are expected to
behave the same, because the code treats them alike.

The central member, the detector, lateral and response inputs and the periods keep the 1e-3 limit.

## 3. Not settled here: the stand-in weight inside the unfolding

The unfolding also uses these weights, so a weight-only universe is unfolded with a slightly wrong prior for events that were not reconstructed.
- **Why it should be small (an argument, not a measurement):** if the unfolding's weight is constant across a fine cell, dividing by c gives
  exactly the result that the real universe weights would give. What is left comes from how that weight varies inside a cell and from stopping after
  five iterations.
- **Version 1 has the same weight files,** so nothing here is new in version 2.
- **To do:** fs4-readout prices the leftover from committed records, with no NERSC use, by 2026-12-24T18:00Z, and says what the records cannot show.
  No covariance changes before the director has read it. If it is not negligible beside the band it enters, the text states it as a limit.

## 4. What this does not do

It changes no limit in `build_ptruth.py`, whose exit code 1 on these two values is right. It authorizes no run and no number.
