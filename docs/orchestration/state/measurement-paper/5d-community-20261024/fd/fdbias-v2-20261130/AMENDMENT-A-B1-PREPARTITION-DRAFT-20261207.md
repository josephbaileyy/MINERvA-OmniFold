# FDBIAS Amendment A, (b1) amendment 1: truths that fail production A0 before the partition (draft 1, 2026-12-07; for the director's binding)

**By** limitation-resolver, on the director's ruling B of 2026-12-07 (option 5 of the A7_nuwro memo, with four
conditions). **It binds nothing until the director binds it by sha.** One second-family read comes first (§9).

**Written after the result it is about.** This text was written AFTER the legacy-path coverage result of job 62792852
was known: A7_nuwro FAILs A0's ratio coverage, with 4 required rows at r = 0 of 32,849,103 (`amendA/a0n/cov-run-2/
fetch/OUT-fetch/out/coverage.jsonl`, sha256 f9aeb677…, line 5; PR #1806). That result predicts that A7_nuwro's
production vector will fail the same check. **The trigger in §2 is nevertheless only a failure MEASURED on the
production vector.** The legacy result triggers nothing, and no truth is named or excluded here.

Paths are relative to `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/` unless
they start with `docs/`. The bound texts it cites, hashed by command at main 6347ec40:
- rev 2, `AMENDMENT-A-DRAFT-20261202.md`, sha256 105d826a…;
- (b1) draft 5, `AMENDMENT-A-BUILDSET-DRAFT-20261202.md`, sha256 00e934e5…;
- A-P1 draft 2, `AMENDMENT-A-P1-PRICING-DRAFT-20261202.md`, sha256 af5fdc41…;
- the retained-set memo draft 2, `amendA/RETAINED-SET-MEMO-20261203.md`, sha256 4bfc6703…, and its decision
  `docs/orchestration/DECISION-20261203-fdbias-retained-set-r1.md` ("R1"), sha256 cfb897a7…;
- `FDBIAS-DECLARATION.md` rev 1, sha256 1c59e3ca…; `../../FD-PLAN.md` (FD-PLAN).

## 1. Why, and what it amends

As bound, a truth that fails A0 before the partition stops Amendment A. (b1) §3 must cover "all 11 build truths"
and stops on "a non-positive multiplier" (:88-92). §4 item 2 says that if §3 "cannot be completed, stop" (:118). Rev 2
§7's attrition opens only after §3 passes (§4 item 3, :119-120; R1:26-28). The retained-set memo names the only way
round: "a new amendment to (b1)" (:57-60). The director's ruling A (2026-12-07) confirms this reading. This is that
amendment, in the general form: no truth is named and no count is hard-coded.

It amends:
- (b1) §3, the completeness and partition bullets (:90-96), and §3's release list (:99-100);
- (b1) §4 items 1-3 (:117-120);
- (b1) §6's first bullet (:158-159) and booking note (:160-162);
- rev 2 §7's failure rule (:266-275), by one addition only: the standard for its per-family ruling (§4 below). The
  rule itself is unchanged.

## 2. The trigger (binds)

A build truth T **exits before the partition** if, and only if, all of these hold:
1. The bound production A0-N run on the 139.57 inputs (rev 2 §7 and §10, :261-264 and :445) records the verdict FAIL
   for T.
2. That FAIL is a measurement of T's production vector or of T's production products, under one of rev 2 §7's A0-N
   criteria:
   - ratio coverage (:251), on the union of reco-passing and truth-passing rows, as the director ruled on 2026-12-07
     (ruling A(2)) and as (b1) §3 states (:86);
   - the comparison rule against T's 139.57 references (:239-244, :261-262);
   - row alignment (:245-247);
   - the no-draw path (:252);
   - the paired draw (:253-257).
3. The run's output was committed before it was read, and its record is cited by sha.

**What is NOT a trigger:**
- the legacy run (job 62792852) or any other legacy-input result;
- any A0-L verdict;
- a choice, for any reason;
- a run that ends in ERROR, is incomplete, or fails on infrastructure; those follow the run's own rules (rerun under
  its GO, or stop);
- a FAIL by absence: no same-convention 139.57 reference and no bound mapping (:263-264), or a missing production
  vector. Neither is a measurement of the vector, so both stay §3 stops ("a missing or invalid vector … stops",
  (b1) :91-92).

**The exit record.** Before §3 runs, the exits are committed by sha in one exit record. For each exiting truth it holds
the criterion, the measured values copied verbatim from the run's record, the job id, and the run record's sha. If
there are no exits, the record says so. The partition record (§3) cites it.

## 3. (b1) §3 and §4 on the retained set (binds; replaces (b1) :90-96 and :117-120)

**The retained set R** is the 11 build truths of rev 2 §2 (:58-61) minus the truths that exit under §2. Rev 2 §2's
build set itself is unchanged.

**Stops, checked in this order, before §3 runs:**
1. If both nominal-law pair members (nominal and A7_mnvtune) exit, the amendment stops ((b1) §4 item 4, applied to
   pre-partition exits).
2. If a family loses every member, the amendment stops (rev 2 :268).

**The same-law check** ((b1) §3) runs on R, and is otherwise unchanged:
- **Completeness:** the check covers every truth in R. A missing or invalid vector for any truth in R stops. An exited
  truth is not an operand.
- **The only passing partition:**
  - if both pair members are in R: {nominal, A7_mnvtune} plus one singleton for each other truth in R;
  - if exactly one pair member is in R: one singleton for each truth in R. The survivor is a single-member slot, and its
    pre-release evidence must stand without the lost member ((b1) :112-113).

  Anything else stops for a ruling: another match (in any family), a split pair (both pair members in R, unequal), or
  any stop in (b1) §3.
- **The partition record** holds everything (b1) §3 lists (:94-96), plus the exit record's sha.

**(b1) §4 items 1-3 become:**
1. The exit record is committed, then §3's check runs on R.
2. If it cannot be completed, stop. No slot rule applies to an unverified pair.
3. If it passes, each family that lost members before the partition goes to the director's ruling under rev 2 §7, with
   the standard of §4 below. Later A0 feasibility failures (after the partition) follow §2's general rule and the same
   ruling, including whether a surviving A7_mnvtune (if nominal fails) carries the GENIE row.

Items 4-6 are unchanged. A pre-partition exit's seed block is left unused (item 5), and rev 2 §9's k still indexes
§2's order (:420), so no seed moves.

**The release** ((b1) :99-100) also cites the exit record.

## 4. The standard for rev 2 §7's per-family ruling (binds once bound; the director still rules per family)

Rev 2 says the director rules "on whether the reduced family still stands for its V_prior row", and that "surviving
reweights do not stand in for a generator-prior row automatically" (:272-273). It does not say what a reduced family
must keep. This section proposes that standard, bound before any production vector exists.

**Proposed standard (criterion V).** A reduced family stands for its V_prior row only if it keeps at least one member
whose truth reads that row's own generator prediction: the prediction the C_model,5D vertex uses (FD-PLAN :196-198).
- GENIE (row s_genie_mec): A7_genie_mec, which reads the GENIE+MEC vertex prediction `c179855d…`.
- NuWro (row s_nuwro): A7_nuwro, which reads the NuWro vertex prediction `475a2871…`, or closure_nuwro, which uses
  "the vertex's own r" (FD-PLAN :144, :196).
- GiBUU (row s_gibuu): A7_gibuu, which reads the GiBUU vertex prediction `48917692…`.

The other members do not meet it:
- "W1 and W3 share the family only" (3D-study samples); "W2 shares the family only" (FD-PLAN :196-197);
- Stage 0c uses "the unrebuilt `b183fcca…`, projected onto E_avail" (FD-PLAN :198);
- nominal and A7_mnvtune are the prior law, and A7_genie_cv is the vertices' reference, not a vertex (FD-PLAN :199,
  :201).

**Why this standard.**
- **It matches what replacement needs.** C_new = C_rep − V_prior + C_bias replaces each row s_j by its family's M_f
  (`FDBIAS-DECLARATION.md:183-184`). That works because each b_k carries σ_k, "the pseudo-data counterpart of s_j"
  (:158-165). A member whose truth reads row j's own prediction carries that counterpart by construction. A member that
  shares only the generator's name, through an older sample or a projection, carries the shift of a different object.
  This is the reading the standard gives to rev 2 :273.
- **It is fixed now.** It reads only committed provenance (FD-PLAN). It needs no residual, toy or A0 number, so it
  cannot be tuned to a result.
- **It is one clause, per family, with no count.**

**Alternatives considered:**
- *At least one member that is not an adapter reweight* (the director's example). Not proposed. The native/adapter
  split is a dispatch property: which loader reads the ratio file (A0-L run-2, memo :16-30). Under it, GiBUU has no
  native member even when intact ("EMPTY-WITHOUT-ADAPTERS", memo :30), so GiBUU would fail with no loss at all. It also
  ranks W2 (native) above A7_genie_mec (adapter II) for s_genie_mec, which is the reverse of FD-PLAN :197.
- *Any surviving member.* Not proposed. It contradicts rev 2 :273.
- *A share or trace threshold* (for example the survivors' share of the intact family's raw trace). Not proposed. It
  needs build residuals, which exist only after the release. A standard computed from them would be set after seeing
  them.
- *At least two members.* Not proposed. V_prior's row is one vector (rank 1), so one member that reads its prediction
  is the closest stand-in. A count says nothing about what the members are.

**Necessary, and proposed as sufficient.**
- A family that fails criterion V does not stand. Rev 2's formula removes the whole prior, and restoring one row needs
  its own binding ((b1) §7 (iii), :189-192). So a family that does not stand stops the amendment, as if it had lost
  every member.
- I propose that a family that meets criterion V stands, with the director's ruling recording the check. A ruling that
  departs from the standard needs a fresh amendment.
- The other choice is *necessary only*: meeting V would allow, but not decide, "stands". That leaves the ruling open
  after A0-N's numbers exist. I recommend the sufficient form for that reason. The choice is the director's, at
  binding.

**Each family under each single loss.** The slot coefficients a_k = 1/(S·m) are (b1) §2's (:28-41). One loss leaves 10
truths. The price lines below scale by rev 2 :275 (computed by command from rev 2 §8's rate, 0.031298 node-h per item):
6,040 items and 189.04 node-h at N = 300, or 2,040 and 63.85 at N = 100; prepass 11.97 (6.46); pilot 30 items,
0.94 node-h.

| family | lost truth | survivors (a_k) | slots S | criterion V met by | outcome under the proposed standard |
|---|---|---|---|---|---|
| GENIE | nominal | A7_mnvtune 1/4 (lone pair survivor), W2, A7_genie_mec, A7_genie_cv 1/4 each | 4 | A7_genie_mec | stands; the survivor's pre-release evidence must stand alone ((b1) :112-113) |
| GENIE | A7_mnvtune | nominal 1/4 (lone pair survivor), W2, A7_genie_mec, A7_genie_cv 1/4 each | 4 | A7_genie_mec | stands; as above |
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

## 5. What does NOT change

- (b1) §3's exact same-law check on the retained truths: the inputs bound before the comparison, the operands, exact
  array equality, every stop condition, and the downstream parity before and after the release (:83-113).
- The pair rule: losing both pair members stops, before or after the partition. A split pair stops for a ruling.
- R1's "no reduced set by choice" (R1:26-28; memo :103-109). An exit comes only from a measured production FAIL (§2).
- A failing truth is reported, never approximated (rev 2 :267). Nothing here repairs or re-dispatches a truth. A
  per-truth adapter is a separately priced package (:274).
- If a family loses every member, the amendment stops (:268).
- The inventory and price scale to the truths retained (:275).
- A0's criteria and tolerances (rev 2 §7), including ratio coverage's "strictly positive". The director refused
  option 6 on 2026-12-07.
- (b1) §2's slot rule and coefficients; §5's freeze, print and gates; §7's s_genie_mec ruling and its hold.
- The legacy F0b diagnostics: their row set is fixed, and "Production A0 exclusions do NOT carry over" ((b1) :63-64).
  This holds for pre-partition exits too.
- Rev 2 §9's seeds, A2's case rule ("among the A0 passes", :300), and C-BLIND's bound set, which gains this text's sha
  beside rev 2's and (b1)'s.

**Every "11" and "nine singletons" in the bound texts, and what becomes of it:**

| text | line | words | under this amendment |
|---|---|---|---|
| (b1) | :90 | "covers **all 11 build truths**" | every truth in R (§3) |
| (b1) | :93 | "{nominal, A7_mnvtune} plus nine singletons" | §3's two cases |
| (b1) | :117 | "§3's check runs first, on all 11 truths" | on R, after the exit record |
| (b1) | :158 | "the build set (11 truths, intact)" | the build set of 11 is unchanged; R is conditional |
| (b1) | :161 | "the booking falls by 11 items (0.344 node-h …)" | by \|R\| items (0.031298 × \|R\| node-h) |
| (b1) | :230 | §8 option (a): it "would rebind §9 and every "11"" | unchanged: the reason a rejected option was rejected |
| rev 2 | :58 | "The 11 members" | unchanged: the build set |
| rev 2 | :168 | "a shift o common to all 11 build residuals" | descriptive; reads "all retained build residuals" |
| rev 2 | :332 | "13.17 for 11 truths", "(7.11)" | scales with \|R\| (:275) |
| rev 2 | :347 | "11 truths × N natures" | \|R\| truths |
| rev 2 | :382-385 | "11 truths", 6,644 items, 207.94; 2,244 items, 70.23 | scale with \|R\| |
| rev 2 | :387-388 | prepass 13.17 (7.11); pilot 33 items, 1.03 node-h | scale with \|R\| |
| rev 2 | :394 | "LL5D's large-sample gate at 11 truths, 117.48 node-h" | unchanged: omitted by design, not run |
| rev 2 | :420 | "truth k (k = 1…11, §2's order)" | unchanged; an exited truth's block is unused |
| A-P1 | :70, :74 | "604 per truth × 11", 6,644, 207.94; "204 per truth × 11", 2,244, 70.23 | scale with \|R\| |
| A-P1 | :80 | "pilot (3 items × 11)", 33, 1.03 | scales with \|R\| |
| A-P1 | :85 | "so 11 items (0.344278 ≈ 0.34 node-h)" | \|R\| items |
| DECISION-20261203-fdbias-ap1-pricing-bound | :42 | "central-unfold overlap (11 × r)" | \|R\| × r |
| retained-set memo | :46, :50, :57, :79, :113 | R1 "all 11"; "plus nine singletons" | R1 is the set attempted at production A0-N; R is conditional |
| R1 decision | :1, :18 | "R1 (all 11 truths)" | as the memo line above |
| DECISION-20261202-fdbias-buildset-amendment-bound | :18 | "without rebinding §9, A2 or any "11"" | (b1)'s "11"s above become conditional; §9 and A2 are not rebound |

Not changed, because each records a past result: the §7 v3 draft :21 and its decision :13 ("10 of 11 truths
failed"); the §7 v3 decision :1 and :46 ("201/201 products PASS across all 11 truths", the legacy pass).
Search: `git show 6347ec40:<file> | grep -n -E '(^|[^0-9.,/x×-])11([^0-9.,:]|$)|eleven|singletons'` over rev 2,
(b1), A-P1, the §7 v3 draft, the retained-set memo and the eight `DECISION-*fdbias*` records @ 6347ec40. The other
hits are labels and dates: rev 2 :41 (cell R11), the card-read decision's `crd-v11*` folders and limit L11, the package
v2.3 decision :9 ("cardread-v11"), and the §7 v3 decision :51 ("the 11-11 retention archive").

**Code that names 11 build truths** (not bound text; listed so nothing assumes 11 retained): `amendA/a0l/a0l.py:3`,
`amendA/manifest/make_ratio_manifest.py:1` and `amendA/adapters/fdbias_truths.py:3` describe the build set, which is
unchanged. `amendA/a0n/harness_a0n.py:80` expects 11 truth records from the legacy job, which ran all 11. A1 takes the
truth list as a parameter (ruling B).

## 6. The fallback (binds)

If this amendment is not bound before the director's GO for the production A0-N run on 139.57 products, that run
proceeds under (b1) as bound. A measured FAIL of any truth before the partition then makes §3 incomplete, and Amendment
A stops: option 3, the letter of (b1) §4 item 2 (:118). No amendment for that case is made after that result.

## 7. Open items

- **A7_genie_cv's legacy r_min.** It PASSed with required_r_min 1.7333245949657794e-11 (`coverage.jsonl` line 1).
  From the producer, a fallback cell whose coarse remainder is a floating-point residue would give a tiny positive ρ.
  That is a hypothesis from the code, not checked (memo, observation). The director has not ruled on it. Production
  A0-N measures it. This amendment adds no floor or tolerance: a positive r passes ratio coverage as bound.
- **closure_nuwro's production vector** depends on ADAPTER-III (bound in package v2.3) and on a same-convention 139.57
  reference or a bound mapping (rev 2 :261-264). A FAIL by absence is not a trigger (§2). If that case arises, R1:29-30
  still applies (stop, or a new amendment).
- **Until this text is bound** (ruling B): no production A0-N, no partition, and nothing assumes 11 retained truths.
  A1's design and receipts continue, with the truth count as a parameter.

## 8. Binding

- **What is hashed:** this text. Its sha joins C-BLIND's bound set with rev 2's and (b1)'s.
- **When:** before the GO for production A0-N on 139.57 products (§6).
- **What the release then cites** (rev 2 §10, (b1) :99-100): the production A0-N pass, the exit record, the partition
  record, the exclusion record and the slot manifest, each by sha.

## 9. The read (before binding)

One second-family read, of this text and the bound texts it cites, with these verdicts:
- **BLOCKER:** any of these:
  - a sentence that lets a truth leave the build set without a measured production FAIL;
  - a sentence that changes an A0 criterion or tolerance, (b1) §3's exact check or its stops, or rev 2 §7's rule;
  - a sentence that lets the pair be lost, or a family be emptied, without a stop;
  - the standard of §4 needing a number that exists only after the release;
  - a quotation or line citation that does not match the bound text at main 6347ec40;
  - a bound "11" or "nine singletons" that §5's table misses.
- **MAJOR:** a gap or ambiguity that two careful readers could resolve differently, with no BLOCKER outcome.
- **MINOR:** wording, order or clarity.

Findings are disposed one by one before the text goes to the director.
