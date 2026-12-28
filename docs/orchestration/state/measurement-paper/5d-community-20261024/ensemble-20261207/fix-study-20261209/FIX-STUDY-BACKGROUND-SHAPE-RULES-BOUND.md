# Bound: rules for the background-shape test of the fix study

**The director bound `FIX-STUDY-BACKGROUND-SHAPE-RULES.md` on 24 December 2026,** at sha256 `d38acdc9532e0191609b4f35bef6aa62f6b5fc16d8a11d6eff2d0788e46d7f01`. The file is kept byte for byte, so its first lines still call it a draft.

- **Read by:** the `review` lane, 24 December: yes at `3ced1913…`. After that, one line changed as `review` had suggested: a true added error of 0.5σ is found in about 90% and 65% of cases, not 95% and 75%. An earlier version (`e6efba44…`) got a "not yet" and was never bound.
- **State at the binding:** the report with C1's G3 and G4 was closed. In the message that bound these rules, the director allowed its opening on one condition: only after the fetch from NERSC and cov2d's check of the copy (CLEAN). Neither tier3-design, who wrote the text, nor `review` had seen a result from it.
- **Files named by their sum, not on main at the binding:** bias-plan's proposal (`326d1d71…`) and science's table of printed bins (`bins.tsv` `102fd6cc…`).
- **The chance numbers** in section 4 come from two simulations with made-up scatter, one by tier3-design and one by `review`. Their programs are not part of this record.
- **It permits no run.** Each NERSC job needs its own GO.

## Clarification 1

**The director bound `FIX-STUDY-BACKGROUND-SHAPE-RULES-CLARIFICATION-1.md` on 24 December 2026,** at sha256 `36f18538945f5848e04007211aa8acc77dddddde129224375935986cf9001734`, also byte for byte.

- **Why:** two of the runs have no subtraction, so one of C1's four models is never fitted there and its checks can't exist. The clarification says which proof takes their place.
- **Read by:** the `review` lane, 24 December: yes at this sum.
- **State at the binding:** the director states that C1's output had not been fetched, so nobody could have opened it.
- It changes no run, no limit and no outcome.
