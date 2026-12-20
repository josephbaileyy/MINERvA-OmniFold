# FIX-STUDY-DECLARATION.md rev 1.1, amendment 1: the backup arm's pseudo-data gates may run in parallel

**By:** the compute-director, 2026-12-20, on Joseph's question via the desk ("if we run c2 and c3' and c4 in parallel
they don't really influence each other right?"). **Status: DRAFT until tier3-design's second read**; binding when that
read passes and this file merges. The declaration (sha256 `1ac714959105b9fa…`, bound by `DECISION-20261209f`) is not
edited; this file amends it, as erratum 1 did.

**Written before any result exists for C2, C3′ or C4.** None of them has opened, been configured or run
(`DECISION-20261220b-director-fix-study-g3-not-yet.md`). So nothing here can be chosen after a result.

## What changes

1. **Opening, for G3 and G4 only.** C2 (H-RFF), C3′ (H-SPL) and C4 (H-MLP) may each enter G3, and then G4, as soon as
   that candidate's configuration, basis, λ and edge or knot files are selected by §6.2's pseudo-data development rule,
   frozen and hashed (§1.1). They no longer wait for §6.1's opening conditions or for an earlier candidate to stop
   (§1.1 "the next candidate"; §1.2; §1.3's G2 row "C2 opens").
2. **C4 keeps its prerequisite.** C4 enters G3 only after its C-REPEAT-DET pilot (§6.3) has passed (§1.1 row C4).
3. **Each run is still its own GO** from the compute-director, priced in GPU and CPU node-h like every step (§8).

## What does not change

- **G5 order and the one-trial rule** (§1.1, FSD:87): G5 runs at most once per candidate, in the order
  C1 → C2 → C3′ → C4. A candidate's G5 trial may start only when every earlier candidate has stopped (a FAIL at any gate,
  a G5 FAIL, a G7 FAIL, or the director ending its route). **Pseudo-data results never reorder the candidates**, and
  never skip one: a later candidate that passes G3 and G4 first still waits.
- §1.1's G4 exception (Joseph's, recorded before that candidate's G5) and every gate's bars, precedence and outcomes.
- §6.2's selection rule, on pseudo-data development only, frozen before G3, with nothing tuned on data.
- §1.6: version 2 runs on the current estimator until a candidate passes G5 and G7.

## Why this is safe

The order exists to protect the real-data trials: one look at data per candidate, in an order fixed in advance. G3 and
G4 read pseudo-data only (§4, §7). Running them early, for candidates that are computationally independent, reads no
data and changes no G5 decision. The only cost is the node-hours for the pseudo-data gates of candidates that may never
reach G5, if an earlier candidate passes.
