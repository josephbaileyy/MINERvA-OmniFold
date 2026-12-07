# MEMO 2026-12-07: A7_nuwro fails A0's ratio coverage. The bound texts, the counts, and the options

**By** limitation-resolver, on the director's request of 2026-12-07 (after the run-2 fetch END). Records only, 0 node-h,
no input opened. **It binds nothing.** The ruling is the director's (rev 2 §7: "the director rules before A3"). A
second-family read comes before it.

**Draft 2** answers agy's second-family read (`reads/a7nuwro-memo-1/report-agy.txt`, sha256 b9072a08…, verdict
REVISE, no BLOCKER). All seven MINOR findings are taken: three citation fixes, the precedence framing in (a), the
single read in (c), option 2 made consistently conditional, and two added options (4 and 5). The recommendation moves
from option 2 to option 5.

**The result** (`a0n/cov-run-2/fetch/OUT-fetch/out/coverage.jsonl`, job 62792852, PR #1806): 11 truths, PASS 10, FAIL 1.
A7_nuwro: `"required": 32849103, "required_r_le_0_or_nonfinite": 4, "required_nonfinite": 0, "required_r_min": 0.0,
"first_row_indices": [3507725, 9226331, 12393683, 18551873]`. The other ten PASS. NuWro's other members are W1
(r_min 0.835), W3 (0.246) and closure_nuwro (0.507).

Paths are relative to `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/` (FB)
unless they start with `docs/` or `nd-unfolding/`. Shas below were hashed by command at 26cb807d.

## (a) The bound texts

**Rev 2** (`FB/AMENDMENT-A-DRAFT-20261202.md`, sha256 105d826a…; its header, :1, reads "bound 2026-12-02 by the
director", and DECISION-20261202-fdbias-buildset-amendment-bound:7 cites it as bound at that sha).
- :58-61, the families: "NuWro: W1, W3, A7_nuwro, closure_nuwro".
- :251, A0's criterion: "**Ratio coverage:** finite, strictly positive ratios on every required reco-passing **and**
  truth-passing row."
- :266-275, the failure rule, in full:

  > *The failure rule* (bound now, applied before any build residual exists):
  > - a failing truth is reported, never approximated;
  > - **if a family loses every member, the amendment stops**;
  > - if a family loses some members:
  >   - the survivors take equal shares;
  >   - the loss is recorded;
  >   - **the director rules before A3** on whether the reduced family still stands for its V_prior row;
  >   - surviving reweights do not stand in for a generator-prior row automatically;
  > - a per-truth adapter is a separately priced package;
  > - the inventory and price (§8) scale to the truths retained.

**(b1)** (`FB/AMENDMENT-A-BUILDSET-DRAFT-20261202.md`, draft 5, sha256 00e934e5…, bound by the same decision :12-14).
- :81, §3's heading: "The same-law check (binds; fail-closed; after A0-L and A0-N's alignment, before any attrition
  decision)".
- :85-87, the operands: "each truth's applied truth-side multiplier from the bound production dispatch … compared on
  the non-empty union of truth-passing and reco-passing rows of the production bank".
- :88-89: "The check stops on ±Inf, NaN, a non-positive multiplier, a shape or dtype mismatch, or an incomplete
  comparison."
- :90-92: "the check covers **all 11 build truths**. … A missing or invalid vector for any truth stops."
- :93-94: "Anything else stops for a ruling: another match (in any family), a split pair, or any stop above."
- :117-120, §4 items 1-3: "§3's check runs first, on all 11 truths. If it cannot be completed, stop. … If it passes,
  later A0 feasibility failures follow §2's general rule. Rev 2 §7's ruling on a family that loses members applies".
- :8: (b1) amends rev 2 ("weighting (bound `105d826a`, file `AMENDMENT-A-DRAFT-20261202.md`, "rev 2")").

**DECISION-20261203-fdbias-retained-set-r1** (`docs/orchestration/`).
- :18-19: "The retained set is R1: all 11 truths … as the conditional path through the bound amendment."
- :22-23: R2 and R3's "exclusions would be choices made after A0-L, which neither rev 2's failure rule nor (b1) covers."
- :26-28: "A0-N's agree-or-FAIL rule, (b1) §3's exact comparison and rev 2 §7's failure rule all still apply. A reduced
  set may come only from a genuine feasibility failure after a successful partition, as the memo's lawful attrition
  contingency states, ruled per family under rev 2 §7."
- :29-30: if closure_nuwro's dispatch proves impossible, "the disposition (stop, or a new amendment to (b1)) comes back
  to the director". The memo it adopts says the same at `FB/amendA/RETAINED-SET-MEMO-20261203.md`:103-109 ("only from
  genuine A0 feasibility failures *after* a successful §3 partition"; otherwise "stop or defer, not a reduced set by
  choice"). The same memo's §1, `RETAINED-SET-MEMO-20261203.md`:57-60, says: "An option that drops any of them *before*
  §3 cannot complete §3, and under (b1) §4 item 2 that stops the amendment. The only way round is a new amendment to
  (b1), which is not proposed here." Its plan expected NuWro's zero-ρ coverage check in legacy A0-N (:135-136) and
  feasibility losses only after the signed partition (:142-143).

**Where the partition stands.** It has not been signed. DECISION-20261206-fdbias-a0n-s7v3-bound-legacy-pass:56-61
lists "the partition and slot manifest" among what the release still needs, waiting on EAVAIL139's 139.57 products.
Search: `git ls-files docs/orchestration | grep -i partition` @ 26cb807d returns only s5c/b1/partition_scan_{1,2}.json
and an s5p packing file. None of them is FDBIAS's partition record.

**Do the texts make this a STOP or a partial loss? Read alone, rev 2 §7 gives a partial loss. The later texts settle
precedence, and they give a STOP unless (b1) is amended.** (Draft 1 said the texts "pull in different directions"; the
second read showed that understates how far the bound texts already settle it.)
- *Rev 2 §7 alone:* A7_nuwro is a failing truth in a family that keeps W1, W3 and closure_nuwro. That makes it a
  recorded partial loss: survivors at equal shares, and the director rules before A3 on the reduced NuWro row.
- *(b1) §3-§4 and R1:26-28, which govern:* (b1) amends rev 2 (:8), and R1:26-28 places rev 2 §7's attrition after a
  successful partition. The failure arrives **before** the partition. §3 must cover all 11 and stops on a
  non-positive multiplier. If A7_nuwro's production multiplier is 0 on union rows, its vector is "invalid". The §3
  check then "stops for a ruling" (:93-94), and §4 item 2 says that if the check "cannot be completed, stop".
  Attrition under rev 2 §7 is not reachable, because §4 item 3 opens it only after §3 passes. The retained-set memo
  (:57-60) names the only way round: a new amendment to (b1).
- *A caveat on timing.* §3's operands are **production** vectors on the **production** bank (139.57), and they do not
  exist yet. This run measured the legacy path (recompute.py's producer on the pinned of_inputs). The production
  dispatch for A7_nuwro is adapter (ii), `FB/amendA/adapters/adapter_ii.py`. It pins the same `nd-unfolding/s5p_truths.py`
  (40b6506d…, CODE_PINS :23) and the same `fine_ratio` model at amplitude 1.0 (`model_for` :26-29), and the same hypothesis file
  names the same rho npz. So the production vector is **predicted** to carry the same zeros wherever production rows
  fall in those fine cells. That is not yet measured. Adapter (ii)'s own docstring (:4-6) lists "NuWro's zero-rho cells
  against the required rows" as an A0-N item. The release still needs "a production A0-N on 139.57 products", which
  waits on EAVAIL139 (DECISION-20261206-fdbias-a0n-s7v3-bound-legacy-pass:59-61).
  Search: `git ls-files FB/amendA | grep -i -E '139|production|prod-'` @ 6347ec40 (0 files).
- *A second reading issue.* Rev 2 :251 says "reco-passing **and** truth-passing". The checker used the union
  (`a0n/a0n_coverage.py`:103, `pass_reco | pass_truth`; docstring :8 "pass_reco OR pass_truth"), and every truth's
  required count equals all rows (32849103). (b1) §3's domain is explicitly the union (:86). Under an intersection
  reading of :251, the A0 count could be smaller, possibly zero. The run did not record the 4 rows' flags (see (c)).
  The union is the domain (b1) uses, so the §3 conclusion above does not depend on how :251 is read.

## (b) "rho_min 0, 5,853 fallback cells" against "4 required rows"

- **Correction of the citation.** `docs/orchestration/state/s5p/campaign-state.json`:287 says the NuWro fine null "has
  rho = 0 in fallback cells where NuWro predicts nothing (allowed by amendment 6)", and that `s5p_truths.fine_weight`
  then refused every non-positive weight and was repaired to refuse only negative ones. It gives **no count**. The
  figures 0.0 and 5,853 are the stats of the committed null itself:
  `docs/orchestration/state/s5p/ratios/nullsF/null-nuwro_cv-F.json` has "fine_cells_fallback": 5853 (:722),
  "fine_cells_resolved": 4037, "rho_min": 0.0, "fallback_clip": [0.0, 10.0], with rho npz `rho-nuwro_cv-F.npz` sha256
  c5e10bd0…. My resume note pointed at the wrong file for the number.
  Search: `git grep -F 5853` in docs/orchestration and nd-unfolding (non-json) @ 26cb807d finds no other FDBIAS source.
- **What 5,853 counts.** The producer is `nd-unfolding/s5p_truths.py` `fine_ratio` (:165-205).
  `acc["fine_cells_fallback"] += int(fb.sum())` with `fb = inc & ~resolved & (D > 0)`. So it counts **fine grid cells**
  (of the 5D fine binning, inside the 109 carrying coarse cells) that are unresolved but have MnvTune content. It
  counts them whatever their rho value. Every fallback cell of a coarse cell gets one rho, rfb = (N_c − N_resolved) /
  D_fallback (:190, :197). Resolved cells have rho ≥ 0.1 (clip, :174). A coarse cell whose remainder ratio leaves fallback_clip reverts to N_c/D_c (:192); the stats record 0 such reversions. So rho = 0 occurs only on the fallback cells of a coarse
  cell whose numerator lies entirely in its resolved cells (remainder exactly 0, allowed by fallback_clip [0, 10]).
  rho_min = 0.0 says at least one such coarse cell exists. **How many fine cells have rho = 0 is not in the committed
  stats.**
- **What 4 counts.** `a0n/a0n_coverage.py` `coverage_row` (:42-54) counts **MC rows** of the pinned bank (of
  32849103) with r not finite or r ≤ 0. For A7_nuwro, r = `s5p_truths.hypothesis_weight(…, 1.0)` → `fine_weight`,
  which sets r = rho at the row's fine cell, or 1 off the grid (:245-259), and refuses negatives. So the 4 rows have
  **r = 0 exactly**, and each sits in a fine cell with rho = 0. (Rounding could also give r = 0 for 0 < rho ≤ 2^-54,
  as the second read noted; rho_min is recorded as 0.0.)
- **Consistent, not contradictory.** The units differ (grid cells against MC rows), and 5,853 is the count of all
  fallback cells, not of zero cells. A small number of rho = 0 cells holding 4 of 32.8 M rows fits both records.
  Neither record is wrong. My resume note's pairing of the two, as if they measured the same thing, was wrong.

## (c) The 4 rows, from committed records only

- Known: their 0-based indices in the pinned of_inputs row order (3507725, 9226331, 12393683, 18551873); r = 0 exactly
  (from (b)); each is required, i.e. pass_reco OR pass_truth; none is non-finite; each sits in a fine cell with
  rho = 0, which (from (b)) must be a fallback cell where MnvTune has content (D > 0) and NuWro's remainder is 0.
- **Not known:** which of pass_reco or pass_truth holds for each row, the fine-cell index, and that cell's coarse cell.
  Search: `git grep -F 3507725` @ 26cb807d finds only this run's coverage.jsonl, its out.tar and the run README.
- **The single read that would tell us (not requested).** Draft 1 overstated what one read gives; corrected here:
  - *Minimal:* the pinned of_inputs only, at the 4 indices: pass_reco and pass_truth. This alone tests the intersection
    reading of rev 2 :251.
  - *For the cell:* add the 5D gen point and the pinned `rho-nuwro_cv-F.npz` (c5e10bd0…). That gives the fine-cell flat
    index and rho there, and lets the job count all rho = 0 fine cells. The npz holds only `rho` (`s5p_truths.py`:339).
  - *For the coarse cell:* N_c and D_c per coarse cell are already committed (`null-nuwro_cv-F.json`
    numerator/denominator_cell_integrals, :228-717). The per-cell resolved share would also need the two gen5d npz
    files that the json names as numerator and denominator (:3-10).
  - Each is about one debug-minute on pscratch inputs, and each needs the full fence, an ack and a GO.

## (d) Options, and what each means for V_prior and the build-set text

1. **Exclude A7_nuwro under rev 2 §7 now** (a recorded partial loss).
   - V_prior: NuWro's row is carried by W1, W3 and closure_nuwro at 1/3 each, if the director rules that the reduced
     family still stands for that row (rev 2 :272). Otherwise the NuWro row is lost and the amendment stops (rev 2
     :268, every member lost in effect). A7_nuwro's seed block stays unused ((b1) §4 item 5).
   - Text: no amendment. But it **conflicts with** (b1) §3 :90-92 (all 11 before signing) and §4 items 1-3, and with
     R1:26-28 (a reduced set only after a successful partition). Taking it means a ruling that a pre-partition A0
     failure counts as attrition, which no bound text says.
2. **A conditional amendment to (b1) naming A7_nuwro**: A7_nuwro is excluded before signing **if its production
   vector** has a non-positive multiplier on union rows; the production A0-N pass then tests it.
   - V_prior: if the condition holds, the same as option 1. NuWro becomes {W1, W3, closure_nuwro}, and rev 2 §7's
     ruling on whether it stands is still required. If it does not hold, all 11 go to §3 as bound.
   - Text: amends (b1) §3 :90-94 and §4 item 1 :117 ("all 11 truths"). If the condition holds, completeness runs over
     10 truths and the passing partition becomes {nominal, A7_mnvtune} plus eight singletons. It needs a draft, reads
     under the read cap and a binding. Every other "11" in rev 2 §9, A2 and the price scales by rev 2 :275. The trigger
     is a feasibility failure measured on the production vector, not a choice, so R1:22-23's concern about chosen
     exclusions does not apply. The legacy run predicts that failure but does not measure it.
   - Risk (second read): a truth-specific amendment now is piecemeal. closure_nuwro on 139.57 is also open (R1:29-30),
     and another truth could fail at production A0-N.
3. **Stop** Amendment A.
   - V_prior: no reduced family is built. FDBIAS's bias block is not converted to an uncertainty by this amendment, and
     the v1 treatment stands.
   - Text: none. This is (b1) §4 item 2 read to the letter, if the production vector fails.
4. **Defer any (b1) amendment until the production vectors exist** and production A0-N / §3 have run (added at the
   second read).
   - V_prior: nothing changes now. The legacy FAIL is recorded, and production A0-N, A1 and later steps assume no
     11-truth set. If the production vector fails, the choice among 2, 3 and 5 is made then, on measured evidence.
   - Text: none now. The cost is that the 139.57 pass would arrive with no bound rule for this case, so a ruling and
     possibly an amendment would sit on the critical path after EAVAIL139.
5. **A general structural amendment to (b1) §3-§4** (added at the second read). Any truth whose production vector fails
   A0's ratio coverage before the partition exits under rev 2 §7, and the partition and completeness run over the
   retained truths. No truth is named and no count is hard-coded; losing both pair members still stops.
   - V_prior: as option 2 for A7_nuwro if it fails, and the same rule covers any other pre-partition A0 failure
     (closure_nuwro included). Rev 2 §7's per-family ruling applies to each reduced family.
   - Text: amends (b1) §3 :90-94 and §4 items 1-3 :117-120, with one draft, its reads and a binding, before production
     A0-N.
6. *Not recommended:* redefine A0's criterion to allow r = 0 where the generator predicts nothing (amendment 6's
   reading, `s5p_truths.py`:253-254). It would be a criterion change made after the result. (b1) §3 also stops on a
   non-positive multiplier, so it would need a second amendment, and zero-weight rows reach LL5D's toy denominators.

## Recommendation

**Option 5** (draft 1 recommended option 2; changed after the second read). The bound texts already say what happens
now: a pre-partition failure stops, and the only way round is a new amendment to (b1) (`RETAINED-SET-MEMO`:57-60). If
an amendment is made, the general form beats a truth-specific one. It keeps (b1)'s exact same-law check, R1's "no
reduced set by choice" and rev 2 §7's per-family ruling. It triggers only on a failure measured on the production
vector, which the legacy run predicts but does not measure. It also covers closure_nuwro or any other truth that fails
at production A0-N, so no second amendment is needed. Binding it before the 139.57 pass keeps a ruling off the
critical path. If the director does not want to amend before production evidence exists, option 4 (defer) is sound,
with option 3 (stop) as the letter of (b1) §4 if the production vector fails and no amendment is made. Option 1 needs a
reading that no bound text supports. None of (c)'s reads is needed to choose: every option treats the 4 rows as a FAIL
under the union domain, and only the minimal read would bear on the intersection reading of rev 2 :251.

*Observation, not a finding:* A7_genie_cv PASSes with required_r_min 1.73e-11. By the producer in (b), a fallback cell
whose remainder is a floating-point residue would give a tiny positive rho. This is a hypothesis from the code, not
checked.
