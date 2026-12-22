# The build of 22 December 2026 (PRELIMINARY, not released)

`build_ptruth.py` (`ab0ebd6d`) at `64d152b9`, on the tar `1affc9c7` and the four fine truths of `copyhome-20261222`'s `ptruth` set. Exit 1:
the truths are written, and two completeness values are over 1e-3. A first call exited 3 and left nothing, because the four fine
truths were still in separate folders. Nothing else differed between the two calls.

**The truths:** `/Users/josephbailey/fs4-data/ptruth/build-20261222/truth_{PA,PB,PC,ALL}.union.npz`, digests in `SHA256SUMS.txt`. In each, the fine truth
is reproduced exactly and the split bins add back to it within 8.2e-15.

**Completeness, largest |c - 1| over cells with content:**

| input | largest | over 1e-3? |
|---|---|---|
| period PA | 7.6e-4 | no |
| period PB | 1.39e-3 | **yes** |
| period PC | 3.7e-4 | no |
| period ALL, detector, lateral, C_resp | 4.33e-4 | no |
| bank (Flux universe 0) | 0.202 | **yes** |

**Ruling:** the director accepted both, each with conditions, in `RULING-COMPLETENESS-1222.md` beside this file. Read it before using either.
`RULING-COMPLETENESS-1222-AMENDMENT-1.md` corrects its section 3 and closes the question it left open.

**PB** is over in two cells, neighbours in p-parallel, with opposite signs: -1.39e-3 of 720 events and +1.29e-3 of 785. Each is the size of one
event, so one event sits on the other side of their shared edge in the denominator.

**The bank** is off by design of the event loop, not by this measurement. `runEventLoopOmniFold.cpp` (KNOWN_ISSUES #12 comment) gives every event that
was not reconstructed the CENTRAL weight as a stand-in, in every universe. The denominator uses each event's real universe weight.
- **Evidence:** in the 1,726 cells with over 1,000 events and a denominator shift above 2%, the numerator moves the same way and by less in 99.8%
  (median 85% of the denominator's shift). That is what a central stand-in for part of the events gives. The weights were not compared event by event.
- **Size:** the cross-section-weighted mean |c - 1| is 0.7%. By pT bin c - 1 runs from -0.03% to -1.6%. The 20% is one of the cells with under 10 events.
- **Version 1 has it too:** `Flux_0_wt` and `Flux_0_tdw` have the same sha256 in both versions' input lists, as do all 668 bank weight files.
- **Scope:** one universe of one band was measured. The code does this for every universe of the bank, so other weight-only bands are expected to have it.
- **Effect:** the extraction divides by c, which restores each cell's total to the real universe weight. A sum of per-event universe
  weights without c would be wrong by c. This check says nothing about what the stand-in does inside the unfolding itself.

`bank_check.py <s.out>` prints the numbers above (`bank_check.txt`).
