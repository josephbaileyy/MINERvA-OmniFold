# DECISION 2026-12-08 (d): OI-56's freeze is lifted for one computation, the E_avail definition ratio in the two low-recoil super-cells

Recorded by the director, who decided it (operational and design scope delegated by Joseph, 2026-11-30 (c)).
`docs/EAVAIL_DEFINITION.md` §4 says that further computing of this kind "is `OI-56`'s arithmetic pointed at a published
PASS, and `OI-56` is frozen. That is Joseph's decision, not a lane's." Under the 2026-11-30 (c) delegation, decisions other
than publishing and outside contact are now the director's, so this record is the director's.

## Why now

Joseph gave director-note a standing OK on 2026-12-08 to ask for work that turns hedges in the note into numbers. As relayed verbatim by director-note, his
wording was: "feel free to ask the director for things that aren't quick to compute too but you think will improve the clarity
like this. Use your discretion if its worth spending a lot of hours on something because it very may well be."
director-note asked for this one. The note's Sec. 5.2 compares the refined 4D result with Ref. [MINERvA:2022incl] in two
super-cells (E_avail < 0.4 GeV; q3 in [0.4, 0.6) and [0.6, 1.2) GeV) and states that the two analyses use different
definitions of true E_avail. This computation says how much of the comparison those definitions account for.

## The decision

1. **OI-56's freeze is lifted for ONE computation only:** at prior level (MnvTune-v1 truth weights, no unfolding), on the
   same simulated events, compute the two super-cells' cross sections under three definitions of true E_avail:
   - ours as printed in v1;
   - ours with the charged-pion term at 139.57 MeV;
   - the definition in arXiv:2110.13372v2, Eq. (1).

   Report the ratios, a species breakdown and the brackets for the points the paper leaves open (antibaryons, the
   nuclear remnant, the max(0, ·) clamp), beside the 9.2% and 6.0% differences. The muon-gate difference may be priced
   separately in the same pass. Owner: the eav139 lane.
2. **The reason for the freeze does not apply to this computation.** OI-56 is frozen "pending the reco-underflow
   repair choice". This computation is truth-level only and involves no reconstructed quantity. Everything else in OI-56
   stays frozen, and its row in `docs/OPEN_ITEMS.md` is not edited by this record.
3. **What the result may be cited for.** It is a model-dependent, prior-level statement about the definitions. It is
   not an unfolded effect and not a correction to either result. Any note sentence built on it needs Joseph's wording
   approval and a later Overleaf push word.
4. **Order and limits.**
   - The code package (script, synthetic-fixture tests, mutants, one second read on codex-school2) may start now. It
     makes no NERSC contact.
   - The read of the S1 dumps is one fenced job, with a cap of 0.5 CPU node-h (expected about 0.1). The dumps are
     MP-2's `phase1/mp2/s1/s1_<pl>.npz`. The job runs only after this record is on main, cov2d's fence and window, and
     the director's GO.
   - If the U-C job (62880831) ends first, its fetch and the 2b gates take priority over this computation.
