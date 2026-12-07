# FDBIAS Amendment A, (b1) amendment 1: truths that fail production A0 before the partition (draft 7, 2026-12-07; for the director's binding)

**By** limitation-resolver, on the director's ruling B of 2026-12-07 (option 5 of the A7_nuwro memo, with four
conditions). **It binds nothing until the director binds it by sha.**

**Draft 7.** Five reads. Four codex-school2 reads, all NOT READY, every finding taken:
- read 1, of draft 1 (`amendA/reads/b1amend-1/report-codex2.md`, sha256 b51582fa…): 7 BLOCKERs, 3 MAJORs;
- read 2, a delta closure of draft 2 (`amendA/reads/b1amend-2/report-codex2.md`): 1 BLOCKER, 3 findings still open,
  5 MAJORs, 1 MINOR;
- read 3, a delta closure of draft 3 (`amendA/reads/b1amend-3/report-codex2.md`): 2 BLOCKERs, 2 MAJORs, 2 MINORs;
- read 4, a delta closure of draft 4 (`amendA/reads/b1amend-4/report-codex2.txt`): 2 BLOCKERs, 2 MAJORs.

Then one read by a different family, the last (the director, 2026-12-07):
- read 5, agy gemini-4-hydrogen-high, of draft 6 (`amendA/reads/b1amend-5-agy/report-agy.txt`): NO BLOCKER;
  2 MAJORs and 2 MINORs, all four applied in draft 7 on the director's instruction.

Draft 6 was draft 5 with the director's choice of form S in §4 (2026-12-07): form N's sentence and table column were
removed, and two sentences gave the outcome of the predicted loss under each alternative considered. Draft 7 applies
read 5's four items, adds §4's "What V decides for the predicted loss", and adds one printed, non-gating diagnostic
(§4, "The conservative alternative, printed").

`DISPOSITIONS.md` in each read folder maps each finding to its change. Draft 3 narrowed the trigger to ratio coverage
(§2 gives the reason). Draft 4 made the measurement a recorded value on an identified row of a valid vector. Draft 5
requires rev 2's full alignment check, scopes each failure by what depends on it, and states the product ledger as a
requirement of this amendment.

**Written after the result it is about.** This text was written AFTER the legacy-path coverage result of job 62792852
was known: A7_nuwro FAILs A0's ratio coverage, with 4 required rows at r = 0 of 32,849,103 (`amendA/a0n/cov-run-2/
fetch/OUT-fetch/out/coverage.jsonl`, sha256 f9aeb677…, line 5; PR #1806). That result predicts that A7_nuwro's
production vector will fail the same check. **The trigger in §2 is nevertheless only a failure MEASURED on the
production vector.** The legacy result triggers nothing, and no truth is named or excluded here. The standard in §4 was
also chosen after that result. Binding it now fixes it before any production measurement. That does not show the
legacy result had no bearing on the choice. What that choice decides for the predicted loss is stated plainly in §4,
"What V decides for the predicted loss".

Paths are relative to `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/` unless
they start with `docs/`. The bound texts it cites, hashed by command at main 6347ec40:
- rev 2, `AMENDMENT-A-DRAFT-20261202.md`, sha256 105d826a…;
- (b1) draft 5, `AMENDMENT-A-BUILDSET-DRAFT-20261202.md`, sha256 00e934e5…;
- §7 v3, `AMENDMENT-A-S7-PAIRED-DRAFT-20261206.md`, sha256 38d655bc…, bound by
  `docs/orchestration/DECISION-20261206-fdbias-a0n-s7v3-bound-legacy-pass.md` ("the §7 v3 decision"),
  sha256 b4902c23…;
- A-P1 draft 2, `AMENDMENT-A-P1-PRICING-DRAFT-20261202.md`, sha256 af5fdc41…;
- the retained-set memo draft 2, `amendA/RETAINED-SET-MEMO-20261203.md`, sha256 4bfc6703…, and its decision
  `docs/orchestration/DECISION-20261203-fdbias-retained-set-r1.md` ("R1"), sha256 cfb897a7…;
- `FDBIAS-DECLARATION.md` rev 1, sha256 1c59e3ca…; `../../FD-PLAN.md` (FD-PLAN).

## 1. Why, and what it amends

As bound, a truth that fails A0 before the partition stops Amendment A. (b1) §3 must cover "all 11 build truths"
and stops on "a non-positive multiplier" (:88-92). §4 item 2 says that if §3 "cannot be completed, stop" (:118). Rev 2
§7's attrition opens only after §3 passes (§4 item 3, :119-120; R1:26-28). The retained-set memo names the only way
round: "a new amendment to (b1)" (:57-60). The director's ruling A(3) of 2026-12-07 confirms this reading. This is that
amendment, in the general form: no truth is named and no count is hard-coded.

It amends:
- (b1) §3, the completeness and partition bullets (:90-96);
- (b1) §4 items 1-3 (:117-120);
- (b1) §6's first bullet (:158-159) and booking note (:160-162);
- the order of the retained-set memo's §3 item 5 (:140-145), which R1:13-16 adopts "as written": its "complete and
  sign the all-11 partition" (:142) becomes §3 below;
- the timing in R1:26-28 and the retained-set memo :103-104 ("only from genuine A0 feasibility failures *after* a
  successful §3 partition"): for a §2 exit only, a reduced set may arise before the partition. For every later loss,
  the timing stays as written;
- rev 2 §7's failure rule (:266-275), by one addition only: the standard for its per-family ruling (§4 below). The
  rule itself is unchanged;
- (b1)'s list of what the written release cites (:99-100) and rev 2 §10's (:452-457), by one addition: the exit record
  (§8).

## 2. The trigger (binds)

A build truth T **exits before the partition** if, and only if, all of these hold:
1. **The run.** It is the first bound production A0-N run on the 139.57 inputs (rev 2 §7 and §10, :261-264 and :445,
   with §7 v3) that completed: its full set ran (including a full-set run that the director allows after a canary
   stop, §7 v3 :120-124), its record is complete (the product ledger below), and it recorded ratio coverage for every
   truth. A run that gives no exit under the run rules below and is rerun under its GO is not that run.
2. **The measurement.** That run records that T's production vector FAILs ratio coverage (rev 2 :251): on at least
   one identified required row, the vector holds a recorded value that is not finite or is ≤ 0. The required rows are
   the union of reco-passing and truth-passing rows, as the director ruled on 2026-12-07 (ruling A(2)) and as (b1) §3
   states (:86). This is computed on T's production vector itself: its applied truth-side multiplier on the aligned
   production bank. **The vector must be valid:**
   - it has a value for every row of the bank, and the vector itself has the bound dtype ((b1) :87);
   - it passes rev 2's row-alignment check in full (:245-247): the sha256 of the ordered row-identifier list equals the
     bank's pinned list, and the recomputed per-row truth-weight vector agrees with the adapter's to 1e-12 relative;
   - every input it is computed from is present and matches its pin: the production bank, its ordered row ids, masks,
     base weights, the cell map and the dispatch code ((b1) :83-84), and any other input the dispatch reads, at the pin
     its bound package gives it.

   A missing row, a shape or dtype mismatch, a failed or unverifiable alignment check, or a missing or mismatched input
   supplies no measurement. Such a vector is "missing or invalid", and (b1) §3's stop applies (:91-92): the truth does
   not exit and the amendment stops. A row-alignment FAIL is therefore never carried into an exit record.
3. **The record.** The run's output was committed before it was read, and its record is cited by sha.

**Why ratio coverage only.** It is the one A0-N criterion computed on the production vector itself, so the trigger is
exactly ruling B(1)'s "a failure MEASURED on the production vector". It is option 5 as the memo framed it and the
director accepted it ("fails A0's ratio coverage before the partition", memo :172-174). With the bound inputs and
dispatch fixed, it is a property of that vector, and a rerun recomputes the same values. (In the legacy result, the
4 failing rows have r = 0, each in a fine cell with ρ = 0, with the memo's rounding caveat, memo :116-120.) The other
A0-N criteria (§7 v3's product comparison, row alignment, the no-draw path, the paired draw) check a product, an
input, a path or a dispatch against a pin or an independent recompute. Their FAIL is reported, never approximated
(rev 2 :267). Alone, it is not an exit. The exit-or-stop rule below decides the outcome: a truth with such a FAIL and
no ratio-coverage FAIL on a valid vector stops Amendment A, as ruling A(3) reads the bound texts. Option 5 as accepted
gives an exit on coverage only.

**What is NOT a trigger:**
- the legacy run (job 62792852) or any other legacy-input result;
- any A0-L verdict;
- a choice, for any reason;
- a FAIL of T under any other A0-N criterion: §7 v3's product comparison (:106-117), row alignment (rev 2 :245-247),
  the no-draw path (:252) or the paired draw (:253-257);
- a refused or missing product (§7 v3 :116-117), and a FAIL by absence: no same-convention 139.57 product and no bound
  mapping (rev 2 :263-264, "otherwise that truth fails");
- a run that ends in ERROR, is incomplete, or fails on infrastructure, and a canary stop that the director does not
  release to a full set (§7 v3 :122-123). These follow the run's own rules: rerun under its GO, or stop.

**The scope of a failure is what depends on it.** The run's record names, for each missing, mismatched or failed input
or check, the truths whose vectors and the comparisons that depend on it.
- *An input every truth's vector depends on* (the production bank, its ordered row ids, masks, base weights, the cell
  map, the dtype, the dispatch code; (b1) :83-84, :87), missing or not matching its pin, or a row-identifier hash that
  differs from the pinned list (rev 2 :246): the run gives no exit for any truth, and it follows its own rules (rerun
  under its GO, or stop).
- *An input of some truths' vectors only*, missing or not matching its pin: each of those vectors is invalid (item 2),
  and (b1) §3's stop applies (:91-92).
- *A comparison input only* (a product, its 139.57 reference or bound mapping, or an input of the recompute), missing,
  refused or not matching its pin: a FAIL for every truth whose comparison depends on it (§7 v3 :115-117; rev 2
  :263-264), however many truths that is, all of them included. The vectors stay valid and coverage stays measured.
  The FAIL supplies no exit evidence of its own; the exit-or-stop rule decides the outcome.

**The product ledger (a requirement of this amendment).** The full-set record lists, for each truth, every product of
its readset with one status: compared, with the comparison's verdict; refused; missing; or not compared, because a
reference, mapping or input it needs is missing, refused or does not match its pin (naming which, and what). Each status
other than a passing comparison is a FAIL for that truth: §7 v3 :115-117 gives the verdicts for a failed, refused or
missing product and a missing or mismatched input, and rev 2 :263-264 for an absent reference or mapping. A product with
any status is accounted for. The record is complete when every expected product has a status and every truth has a
ratio-coverage result. An incomplete record gives no exit. A canary stop is unchanged (§7 v3 :120-124): only a full-set
run that the director allows can supply an exit.

**Exit or stop: every FAIL of that run, and only that run.** This rule applies to the verdicts of item 1's run: the
first bound production A0-N run that completed. It does not apply to legacy results or A0-L verdicts.
- A truth whose valid production vector FAILs ratio coverage exits. Any other FAIL that the same run records for that
  truth goes into the exit record with it (a row-alignment FAIL cannot: it makes the vector invalid, item 2). A
  refusal or absence on that truth's products supplies no exit evidence of its own, and vetoes nothing.
- A truth whose only FAILs are under other criteria, or are refusals or absences, does not exit. It is a pre-partition
  A0-N FAIL: the release has no valid production pass for it (rev 2 :457), and, as ruling A(3) reads the bound texts,
  Amendment A stops.
- A missing or invalid production vector (item 2 above) is never an exit. It stays (b1) §3's own stop: "A missing or
  invalid vector for any truth stops" (:91-92).

**The exit record.** Before §3 runs, the exits are committed by sha in one exit record. For each exiting truth it holds
the ratio-coverage values copied verbatim from the run's record (required rows, failing rows, r_min, the first failing
row indices), every other FAIL of that truth in the run, the job id, and the run record's sha. If there are no exits,
the record says so. No FAIL of that run can be recorded later as an exclusion.

## 3. (b1) §3 and §4 on the retained set (binds; replaces (b1) :90-96 and :117-120)

**The retained set R** is the 11 build truths of rev 2 §2 (:58-61) minus the truths that exit under §2. Rev 2 §2's
build set itself is unchanged. R is the set at the partition. **The final retained set** is R minus any later
exclusions ((b1) :97-98); the slot manifest holds it ((b1) §4 item 5).

**Stops, checked in this order, before §3 runs:**
1. If both nominal-law pair members (nominal and A7_mnvtune) exit, the amendment stops ((b1) §4 item 4, applied to
   pre-partition exits).
2. If a family loses every member, the amendment stops (rev 2 :268).

**The same-law check** ((b1) §3) runs on R, and is otherwise unchanged:
- **Completeness:** the check covers every truth in R. If closure_nuwro is in R, its artifact is resolved at A0-L and
  its production vector materialised by A0-N before the partition is signed ((b1) :90-91, kept). "A missing or invalid
  vector for any truth stops" ((b1) :91-92), for any truth in R. An exited truth is not an operand.
- **The only passing partition:**
  - if both pair members are in R: {nominal, A7_mnvtune} plus one singleton for each other truth in R;
  - if exactly one pair member is in R: one singleton for each truth in R.

  Anything else stops for a ruling: another match (in any family), a split pair (both pair members in R, unequal), or
  any stop in (b1) §3.
- **The partition record** is committed by sha. It holds the signed partition, each retained truth's applied-vector
  sha256 (canonical float64 little-endian bytes in row order), the shas of the bound inputs, and the exit record's sha
  ((b1) :94-96). Then, by case:
  - both pair members in R: the pair's two central divisors and the pre-release parity evidence, as (b1) :94-96 and
    :101-102 require;
  - one pair member in R: the survivor's own central divisor, and pre-release evidence that stands without the lost
    member. If it does not stand alone, stop ((b1) :112-113).
- **Later exclusions and the replay are unchanged** ((b1) :97-100): the exclusion record, then the production A0-N
  pass for the final retained set, which must reproduce the bound inputs, each retained truth's recorded
  applied-vector sha and each surviving pair member's recorded central divisor, exactly.

**(b1) §4 items 1-3 become:**
1. The exit record is committed, then §3's check runs on R.
2. If it cannot be completed, stop. No slot rule applies to an unverified pair.
3. If it passes, later A0 feasibility failures follow (b1) §2's general slot rule. Before the slot manifest is
   committed, and so before the written release, the director rules under rev 2 §7 on each family that lost members,
   with the standard of §4 below. The ruling covers all of the family's losses together: the exits and any later
   exclusions. It includes whether a surviving A7_mnvtune (if nominal fails) carries the GENIE row.

Items 4-6 are unchanged. A pre-partition exit's seed block is left unused (item 5), and rev 2 §9's k still indexes
§2's order (:420), so no seed moves.

## 4. The standard for rev 2 §7's per-family ruling (binds once bound; the director still rules per family)

Rev 2 says the director rules "on whether the reduced family still stands for its V_prior row", and that "surviving
reweights do not stand in for a generator-prior row automatically" (:272-273). It does not say what a reduced family
must keep. This section proposes that standard, bound before any production vector exists.

**Criterion V (an eligibility standard, from committed provenance).** A member qualifies for row j if its truth is
documented as using row j's own C_model,5D vertex prediction: either it reads the vertex's prediction, or it uses the
vertex's own ratio r (FD-PLAN :196-198). The A7 truths among them are hybrids: the generator's fine-grid shape and rate
on the 109 supported J cells and MnvTune v1 elsewhere (FD-PLAN :146, row 5; row 4's A7 truths are row 5's, :145).
closure_nuwro is `w_truth` × r_NuWro, "the same r as the NuWro vertex" (FD-PLAN :144). The qualifying members are bound
here:

| family (V_prior row) | qualifying members | provenance |
|---|---|---|
| GENIE (s_genie_mec) | A7_genie_mec | reads the GENIE+MEC vertex prediction `c179855d…` (FD-PLAN :197) |
| NuWro (s_nuwro) | A7_nuwro; closure_nuwro | A7_nuwro reads the NuWro vertex prediction `475a2871…`; the closure "uses **the vertex's own r**" (FD-PLAN :196; also :144, "the same r as the NuWro vertex") |
| GiBUU (s_gibuu) | A7_gibuu | reads the GiBUU vertex prediction `48917692…` (FD-PLAN :198) |

The other members do not qualify:
- "W1 and W3 share the family only (3D-study samples)"; "W2 shares the family only" (FD-PLAN :196-197);
- Stage 0c uses "the unrebuilt `b183fcca…`, projected onto E_avail" (FD-PLAN :198);
- nominal and A7_mnvtune are the prior law (FD-PLAN :201), and A7_genie_cv's prediction "is the vertices' reference
  … not a vertex" (FD-PLAN :199).

**Why this standard.**
- **What replacement claims.** Rev 2 §3 makes one accounting statement: "removing V_prior avoids adding the old prior
  term beside an end-to-end mean-error moment that already includes the mean prior shift" (:147-148). The mean prior
  contribution in b_k comes from truth k's own generator prior (:140-145). The reason for the rule: a member whose
  truth uses row j's own vertex prediction is the one whose mean prior shift is about the same object as row j. A
  member that shares only the generator's name, through an older sample or a projection, carries the mean prior shift
  of a different object. Rev 2 does not establish a correspondence between that term and the data-derived s_j
  (:150-151), so this is the rationale for an eligibility rule, not a proof. It is the reading the standard gives to
  rev 2 :273.
- **What it does not claim.** Rev 2 says replacement "does **not** guarantee that C_new covers span(s_j)" (:148-149).
  Criterion V is eligibility only. Adequacy is still judged by the bound gates: rev 1 §4.2's width rules, the 0.20
  clip gate ((b1) §5), (b1) §7's directional hold along s_genie_mec (:200-207, :213-225) and V3. S-SPAN itself is a
  printed, non-gating diagnostic (rev 2 :152-153); only the GENIE hold acts on it.
- **It is fixed now.** It reads only committed provenance (FD-PLAN). It needs no residual, toy or A0 number, so it
  cannot be tuned to a production result.
- **It is one clause, per family, with no count.**

**Alternatives considered:**
- *At least one member that is not an adapter reweight* (the director's example). Not proposed. The native/adapter
  split is a dispatch property: which loader reads the ratio file (A0-L run-2, retained-set memo :16-30). Under it,
  GiBUU has no native member even when intact ("EMPTY-WITHOUT-ADAPTERS", retained-set memo :30), so GiBUU would fail
  with no loss at all. It also ranks W2 (native) above A7_genie_mec (adapter II) for s_genie_mec, which is the reverse
  of FD-PLAN :197.
- *Any surviving member.* Not proposed. It contradicts rev 2 :273.
- *A share or trace threshold* (for example the survivors' share of the intact family's raw trace). Not proposed. It
  needs build residuals, which exist only after the release, so it could not be checked at the ruling's stage.
- *At least two members.* Not proposed. A count says nothing about what the members are. (A single member is also no
  proof of adequacy; that is the gates' job, above.)

**V and the predicted loss.** For the loss the legacy result predicts (A7_nuwro), the NuWro family stands under V
(closure_nuwro is kept), under the director's example (W3 is native, retained-set memo :23), under any surviving
member and under at least two members (three survive), and the share or trace threshold cannot be evaluated before the
release. V differs from these alternatives in both directions: losing A7_genie_mec stops under V but stands under the
director's example (nominal and W2 are native, retained-set memo :18-19) and under any surviving member, and losing
A7_gibuu stops under V but stands under any surviving member; losing W3 stands under V but stops under the director's
example (W3 is NuWro's only native member, :23-26), losing stage0c_gibuu stands under V but stops under at least two
members, and under the director's example GiBUU fails even with no loss (:30).

**What V decides for the predicted loss.**
- V's second clause ("or it uses the vertex's own ratio r") is what makes closure_nuwro qualify. So it is what makes
  NuWro stand if A7_nuwro is lost.
- Under the narrower reading "reads the vertex's prediction file only", that loss would NOT stand, and the amendment
  would stop. Under the other readings considered (the director's example, any surviving member, at least two members)
  it stands.
- Why both clauses are kept: FD-PLAN's own table distinguished three relations before any A0 result existed: "read
  **the vertex's prediction**", "uses **the vertex's own r**" and "share the family only" (FD-PLAN :196). V takes the
  first two and excludes the third. The "own r" sentence for the closure is in the plan's first commit, a619f0a47
  (2026-10-25 09:34 PDT): `git log --reverse --format='%h %ad' -S"The closure uses **the vertex's own r**" --
  docs/orchestration/state/measurement-paper/5d-community-20261024/FD-PLAN.md`. The three-way wording of :196 is from
  9da6e9c5c (2026-10-25 10:07 PDT), the same day: `git blame -L196,196` on that file. In a619f0a47 the NuWro row read
  "NuWro: the same prediction `475a2871…`" for every member, W1 and W3 included.
- Two caveats on closure_nuwro. Its "same r" rests on `docs/orchestration/state/measurement-scoping/pv-ladder/
  DECLARATION.md` §2.2 and §3.2 (sha256 baaf5fa3b8a62cf22663133ec4fd43c84efd62e8a90923dba07573a7e8b2ccf5); FD-PLAN
  names no prediction sha for the closure (:144, :196). And FD-PLAN :144 describes the noise-free, signal-only closure,
  while Amendment A's production member uses LL5D toys at that ratio (rev 2 :118-119).

**The conservative alternative, printed (a non-gating diagnostic; binds).** Whenever a family stands through the "own
r" clause alone (no surviving member reads the vertex's prediction), the release also prints the affected quantities
with that family's old V_prior row restored beside the new term: the trace and the 16 reporting widths of
C_new + s_j s_jᵀ, beside those of C_new, labelled "the conservative alternative". V_prior is SᵀS, one row s_j per
family (FDBIAS-DECLARATION :26), and C_new = C_rep − V_prior + C_bias (FDBIAS-DECLARATION :183), so this is arithmetic
on the frozen C_new and the pinned s_j that the build already makes, as R-add (C_rep + C_bias, FDBIAS-DECLARATION :194)
is. It feeds no gate, no G1/G2, no clip gate, no width rule and no V3-CAL, so it is not (b1) §7 (iii)'s restoration
(:189-192). It joins rev 2's prohibition list (:185): it substitutes for nothing and is not adopted after V3 is seen.

**The form: necessary and sufficient (form S, the director's choice, 2026-12-07).** A reduced family that keeps a
qualifying member stands, and one that keeps none does not. The director's per-family ruling applies the standard and
records the check. A ruling that departs from it needs a fresh amendment. The form leaves no open choice after the
production numbers exist.

A family that does not stand stops the amendment, as if it had lost every member. Rev 2's formula
removes the whole prior, and restoring one row needs its own binding ((b1) §7 (iii), :189-192).

**Each family under each single loss.** The slot coefficients a_k = 1/(S·m) are (b1) §2's (:28-41). Every outcome
is also subject to the other stops (the pair rule, every member lost, §3's exact check and its stops) and, later, to
the bound validation gates.

| family | lost truth | survivors (a_k) | slots S | qualifying member kept | outcome |
|---|---|---|---|---|---|
| GENIE | nominal | A7_mnvtune 1/4 (lone pair survivor), W2, A7_genie_mec, A7_genie_cv 1/4 each | 4 | A7_genie_mec | stands; the survivor's pre-release evidence must stand alone ((b1) :112-113) |
| GENIE | A7_mnvtune | nominal 1/4 (lone pair survivor), W2, A7_genie_mec, A7_genie_cv 1/4 each | 4 | A7_genie_mec | stands; the survivor's pre-release evidence must stand alone ((b1) :112-113) |
| GENIE | W2 | pair 1/6 each; A7_genie_mec, A7_genie_cv 1/3 each | 3 | A7_genie_mec | stands |
| GENIE | A7_genie_mec | pair 1/6 each; W2, A7_genie_cv 1/3 each | 3 | none | **does not stand: the amendment stops** |
| GENIE | A7_genie_cv | pair 1/6 each; W2, A7_genie_mec 1/3 each | 3 | A7_genie_mec | stands |
| NuWro | W1 | W3, A7_nuwro, closure_nuwro 1/3 each | 3 | A7_nuwro, closure_nuwro | stands |
| NuWro | W3 | W1, A7_nuwro, closure_nuwro 1/3 each | 3 | A7_nuwro, closure_nuwro | stands |
| NuWro | A7_nuwro | W1, W3, closure_nuwro 1/3 each | 3 | closure_nuwro | stands |
| NuWro | closure_nuwro | W1, W3, A7_nuwro 1/3 each | 3 | A7_nuwro | stands |
| GiBUU | stage0c_gibuu | A7_gibuu 1 | 1 | A7_gibuu | stands |
| GiBUU | A7_gibuu | stage0c_gibuu 1 | 1 | none | **does not stand: the amendment stops** |

For several losses, the same three rules apply together: criterion V for each family, every member lost stops, and
both pair members lost stops. For example, NuWro losing both A7_nuwro and closure_nuwro does not stand.

**The price, worked for one loss.** Downstream inventory and price scale to the final retained set (rev 2 :275), not
to R. If exactly one truth is lost in all (before or after the partition), the final set has 10 truths. Computed by
command from rev 2 §8's rate (0.031298 node-h per item) and A-P1's rules:
- A3 bulk: 6,040 items and 189.04 node-h at N = 300, or 2,040 items and 63.85 at N = 100;
- prepass: 11.97 node-h (6.46 at N = 100); pilot: 30 items, 0.94 node-h; central-unfold overlap: 10 items, 0.313
  node-h;
- A-P1's cap (expected × 1.25) and retry allowance (5% of items) follow from these. The CPU affordability comparisons
  are redone at A3's binding from the final count and the bound balance read (rev 2 :401-402).

The first production A0-N run attempts all 11 truths. Its inventory is A0-N's own, priced in its package (rev 2
:392).

## 5. What does NOT change

- (b1) §3's exact same-law check on the retained truths: the inputs bound before the comparison, the operands, exact
  array equality, every stop condition, and the downstream parity before and after the release (:83-113).
- The pair rule: losing both pair members stops, before or after the partition. A split pair stops for a ruling.
- No reduced set by choice (ruling B(3); the retained-set memo :109, "not a reduced set by choice"; R1:26-28). An exit
  comes only from a measured production FAIL (§2).
- A failing truth is reported, never approximated (rev 2 :267). Nothing here repairs or re-dispatches a truth. A
  per-truth adapter is a separately priced package (:274).
- If a family loses every member, the amendment stops (:268).
- The inventory and price scale to the truths retained (:275), that is, to the final retained set.
- A0's criteria and tolerances (rev 2 §7 with §7 v3), including ratio coverage's "finite, strictly positive". The
  director refused option 6 on 2026-12-07.
- (b1) §2's slot rule and coefficients; §5's freeze, print and gates; §7's s_genie_mec ruling and its hold.
- The legacy F0b diagnostics: their row set is fixed, and "Production A0 exclusions do NOT carry over" ((b1) :63-64).
  This holds for pre-partition exits too.
- Rev 2 §9's seeds, A2's case rule ("among the A0 passes", :300), and C-BLIND's bound set, which gains this text's sha
  beside rev 2's and (b1)'s.

**Every "11" and "nine singletons" in the bound texts, and what becomes of it.** "Prospective" rows still govern a
future step; the last column says whether this amendment changes them or keeps them. "Historical" rows record a past
result or an analysis already made, and stay as written.

| text | line | words | kind | under this amendment |
|---|---|---|---|---|
| (b1) | :90 | "covers **all 11 build truths**" | prospective | every truth in R (§3) |
| (b1) | :93 | "{nominal, A7_mnvtune} plus nine singletons" | prospective | §3's two cases |
| (b1) | :117 | "§3's check runs first, on all 11 truths" | prospective | on R, after the exit record |
| (b1) | :158 | "the build set (11 truths, intact)" | prospective | the build set of 11 is unchanged; R and the final retained set are conditional |
| (b1) | :161 | "the booking falls by 11 items (0.344 node-h at the CPU rate)" | prospective | by one item per truth of the final retained set (0.031298 node-h each) |
| (b1) | :230 | §8 option (a): it "would rebind §9 and every "11"" | historical | why a rejected option was rejected |
| rev 2 | :58 | "The 11 members" | prospective | unchanged: the build set |
| rev 2 | :168 | "a shift o common to all 11 build residuals" | prospective | reads "all retained build residuals" |
| rev 2 | :332 | "(13.17 for 11 truths), or 0.646 (7.11)" | prospective | scales with the final retained set (:275) |
| rev 2 | :347 | "11 truths × N natures" | prospective | the final retained set's truths |
| rev 2 | :382-385 | "11 truths", 6,644 items, 207.94; 2,244 items, 70.23 | prospective | scale with the final retained set |
| rev 2 | :387-388 | prepass 13.17 (7.11); pilot "33 items, 1.03 node-h" | prospective | scale with the final retained set |
| rev 2 | :394 | "LL5D's large-sample gate at 11 truths, 117.48 node-h" | prospective | unchanged: omitted by design, not run |
| rev 2 | :420 | "truth k (k = 1…11, §2's order)" | prospective | unchanged; an exited truth's block is unused |
| A-P1 | :70, :74 | "604 per truth × 11", 6,644, 207.94; "204 per truth × 11", 2,244, 70.23, with their caps and retries (:71-77) | prospective | scale with the final retained set |
| A-P1 | :80 | "pilot (3 items × 11)", 33, 1.03 | prospective | scales with the final retained set |
| A-P1 | :85-86 | "so 11 items (0.344278 ≈ 0.34 node-h)" | prospective | one item per truth of the final retained set |
| DECISION-20261203-fdbias-ap1-pricing-bound | :42 | "central-unfold overlap (11 × r)" | prospective | (final retained count) × r |
| retained-set memo | :46-50 | (b1) §3 "covers **all 11 build truths**"; "plus nine singletons" | prospective | quotes (b1) :90 and :93: as those rows |
| retained-set memo | :51 | "§3 runs first, on all 11" | prospective | on R, after the exit record |
| retained-set memo | :57 | "(b1) §3 needs an applied vector for all 11 truths" | prospective | for every truth in R; :57-60's "only way round" is this amendment |
| retained-set memo | :142 | "complete and sign the all-11 partition" | prospective | §3's partition on R, after the exit record |
| retained-set memo | :79 | the R1 row: label "R1, all 11"; retained "all 11"; §3 "can complete, if the closure dispatch is usable and the all-11 comparison passes" | label and retained: prospective; the §3 cell: historical | R1 is the set the first production A0-N run attempts, and R is conditional; the "all-11 comparison" premise is the 2026-12-03 option analysis, and the prospective check is §3 on R |
| retained-set memo | :113 | "R1, all 11 truths" | prospective | R1 is the set the first production A0-N run attempts; R is conditional |
| retained-set memo | :77 | "§3 (all-11 partition)" (the option table's header) | historical | the option analysis of 2026-12-03 (R2 and R3 stay refused as choices) |
| retained-set memo | :4 | "A0-L run-2's 11 classifications" | historical | a past count |
| R1 decision | :1, :18 | "R1 (all 11 truths)"; "The retained set is R1: all 11 truths" | prospective | as memo :79 and :113 |
| R1 decision | :8 | "11 truths classified" | historical | a past count |
| DECISION-20261202-fdbias-buildset-amendment-bound | :17-18 | "without rebinding §9, A2 or any "11"" | historical | true of (b1) as bound; this amendment makes (b1)'s "11"s conditional and rebinds neither §9 nor A2 |
| §7 v3 decision | :7 | "R1: all 11 truths, conditional" | historical | records what v3 built on; the conditional production partition is §3 here |
| §7 v3 draft | :21 | "10 of 11 truths failed" | historical | the part 1 run-1 result |
| §7 v3 decision | :13 | "10 of 11 truths FAIL the old rule" | historical | the same result |
| §7 v3 decision | :1 | "A0-N legacy PASSES for all 11 truths" | historical | the legacy pass |
| §7 v3 decision | :46 | "201/201 products PASS across all 11 truths" | historical | the legacy pass |
| package v2.3 decision | :40 | "gen 11" | historical | a mutant count, not a truth count |

Search: `git show 6347ec40:<file> | grep -n -E '(^|[^0-9.,])11([^0-9.,]|$)|(^|[^0-9.,])11[.,;:)]([^0-9]|$)|eleven|singleton'`
over rev 2, (b1), A-P1, the §7 v3 draft, the retained-set memo and the eight `DECISION-*fdbias*` records @ 6347ec40.
There is no "eleven". The other hits carry no retained-set count: cell R11 (rev 2 :41, :99), section 11 (rev 2
:464), read-finding labels (rev 2 :491-492), the card-read decision's `crd-v11*` folders and limit L11, "cardread-v11"
(package v2.3 decision :9), and a date (§7 v3 decision :51, "the 11-11 retention archive").

**Code that names 11 build truths** (not bound text; listed so nothing assumes 11 retained): `amendA/a0l/a0l.py:3`,
`amendA/manifest/make_ratio_manifest.py:1` and `amendA/adapters/fdbias_truths.py:3` describe the build set, which is
unchanged. `amendA/a0n/harness_a0n.py:80` expects 11 truth records from the legacy job, which ran all 11. A1 takes the
truth list as a parameter (ruling B; `a1_toys.ledger(n, truths)`, with a retained-subset test on lane
`lane/fdbias-a1-v3-20261207`).

## 6. The deadline and the fallback (binds)

- **Deadline:** this text is bound before any production vector exists (ruling B) and before the GO for the production
  A0-N run on 139.57 products. Until then there is no production A0-N (ruling B).
- **Fallback:** if it is not bound by then, any production A0-N run that is separately authorized runs under (b1) as
  bound. A FAIL of any truth before the partition then stops Amendment A: option 3, the letter of (b1) §4 item 2
  (:118), as ruling A(3) reads it. No amendment for that case is made after that result.

## 7. Open items

- **A7_genie_cv's legacy r_min.** It PASSed with required_r_min 1.7333245949657794e-11 (`coverage.jsonl` line 1).
  From the producer, a fallback cell whose coarse remainder is a floating-point residue would give a tiny positive ρ.
  That is a hypothesis from the code, not checked (memo, observation). The director has not ruled on it. Production
  A0-N measures it. This amendment adds no floor or tolerance: a finite, strictly positive ratio on a required row
  satisfies ratio coverage for that row, as bound, and every required row must satisfy it.
- **closure_nuwro.** Two different cases, kept apart:
  - its production vector depends on its dispatch, ADAPTER-III (bound in package v2.3). If that dispatch proves
    impossible, R1:29-30 still applies (stop, or a new amendment);
  - its A0-N comparison needs a same-convention 139.57 product or a bound mapping. Without one, the truth FAILs A0-N
    (rev 2 :263-264). §2's exit-or-stop rule decides the outcome: that FAIL alone is not a trigger, so Amendment A
    stops (ruling A(3)); if the same run also measures a ratio-coverage FAIL on closure_nuwro's valid production vector,
    closure_nuwro exits and the comparison FAIL goes into the exit record.
- **Until this text is bound** (ruling B): no production A0-N, no partition, and nothing assumes 11 retained truths.
  A1's design and receipts continue, with the truth count as a parameter.

## 8. Binding

- **What is hashed:** this text, with form S of §4. Its sha joins C-BLIND's bound set with rev 2's and (b1)'s.
- **When:** §6's deadline.
- **What the written release then cites.** Rev 2 §10's list is unchanged (:452-457): (a) the bound sha (now rev 2's,
  (b1)'s and this text's), (b) step 0's recorded GO, and (c) the production A0-N pass for the exact retained set.
  (b1)'s list is unchanged (:99-100): that pass, the partition record, the exclusion record and the slot manifest.
  This amendment adds the exit record: the written release cites it by sha, as it cites the others. Before the
  release, only §7's pre-release steps run (rev 2 :459).

## 9. The read (before binding)

Reads 1-4 (codex-school2) used these verdicts:
- **BLOCKER:** any of these:
  - a sentence that lets a truth leave the build set without a measured production FAIL;
  - a sentence that changes an A0 criterion or tolerance, (b1) §3's exact check or its stops, or rev 2 §7's rule;
  - a sentence that lets the pair be lost, or a family be emptied, without a stop;
  - the standard of §4 needing a number that exists only after the release;
  - a quotation or line citation that does not match the bound text at main 6347ec40;
  - a bound "11" or "nine singletons" that §5's table misses.
- **MAJOR:** a gap or ambiguity that two careful readers could resolve differently, with no BLOCKER outcome.
- **MINOR:** wording, order or clarity.

Read 5 (agy, gemini-4-hydrogen-high), the last, used the director's BLOCKER definition of 2026-12-07
(`amendA/reads/b1amend-5-agy/packet-director-decisions-draft5-20261207.txt`): a defect by which (i) a truth could exit
without a FAIL measured on an identified required row of a valid production vector; (ii) a refusal, an absence, an
alignment failure or a choice could count as an exit; (iii) the text contradicts a bound text it does not say it
amends (rev 2, (b1), R1, §7 v3), or alters the same-law check, the pair rule or the empty-family stop; (iv) the outcome
of some single loss is left undetermined; (v) the header misstates when it was written, or a truth or count is
hard-coded as the rule. Only a BLOCKER by that definition reopened, and there was no sixth round.

Findings are disposed one by one before the text goes to the director, in each read folder's `DISPOSITIONS.md`
(`amendA/reads/b1amend-1/` to `b1amend-4/`, and `b1amend-5-agy/`).
