# DECISION 2026-12-07: FDBIAS A0 ratio coverage fails for A7_nuwro; what the bound texts say, and the direction

**Signed** by the director, 2026-12-07. Joseph may veto it at any time. FDBIAS Amendment A is version-2 work; nothing
here changes the v1 note.

**Builds on:**
- Amendment A rev 2 (`state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/AMENDMENT-A-DRAFT-20261202.md`,
  bound at `105d826a`): §7's A0 criterion (:251) and the failure rule (:266-275);
- the build-set amendment (b1) (`AMENDMENT-A-BUILDSET-DRAFT-20261202.md` in the same folder, bound at `00e934e5`): §3
  (:81-94) and §4 items 1 to 3 (:117-120);
- DECISION-20261203-fdbias-retained-set-r1 and the memo it adopts (`amendA/RETAINED-SET-MEMO-20261203.md`:57-60);
- DECISION-20261206-fdbias-a0n-s7v3-bound-legacy-pass;
- the lane's memo `amendA/MEMO-20261207-a7nuwro-coverage-fail.md` (draft 2, sha256 `0844e0a5`, #1807), read whole by
  the director, with its second-family read (agy, `amendA/reads/a7nuwro-memo-1/report-agy.txt`, REVISE, no BLOCKER,
  all seven MINOR findings taken in draft 2).

## The result

The A0 ratio-coverage job (62792852, Perlmutter debug queue, under a 0.25 node-hour limit, exit code 0, evidence
verified at fetch) checked all 11 build truths on the legacy path. Ten PASS. **A7_nuwro FAILS**: 4 of 32,849,103 required rows
have a ratio of exactly 0, where the criterion requires "finite, strictly positive ratios". None is non-finite. The
run's records are in draft PR #1806 and are not on `main` when this record is signed (ruling 7).

## Rulings

1. **The FAIL stands as measured.** Nothing is clipped, floored, repaired or rerun to change it.
2. **The domain is the union.** Rev 2 :251's "reco-passing **and** truth-passing row" is read as rows of both kinds
   (reco-passing or truth-passing), which is what the checker used and what (b1) §3 states outright (:85-87). No
   read of the four rows' flags is requested.
3. **Precedence.** (b1) amends rev 2, and R1 (:26-28) places rev 2 §7's attrition after a successful partition. The
   partition is not signed. So a truth whose vector is invalid before the partition **stops** §3 ((b1) :88-94, §4
   item 2), and a reduced set is not reachable under the texts as bound. The retained-set memo said this in advance
   (:57-60): "The only way round is a new amendment to (b1)".
4. **Refused:** treating the failure now as a recorded partial loss under rev 2 §7 (no bound text supports it), and
   redefining the criterion to allow a zero ratio (a criterion change made after the result).
5. **Direction: a general amendment to (b1) §3 and §4** (the memo's option 5), to be drafted by the lane, read by a
   second family, and bound by a later DECISION **before any production vector exists**. Its terms:
   - no truth is named and no count is hard-coded: any truth whose **production** vector fails A0's ratio coverage
     before the partition leaves under rev 2 §7, and the same-law check and its completeness run over the truths
     retained;
   - its header says plainly that it was written after this legacy-path result was known, that the result predicts
     A7_nuwro's production failure, and that the trigger is only a failure measured on the production vector;
   - it fixes in advance the standard by which the director rules whether a reduced family still stands for its
     V_prior row, with a table of each family under each single loss;
   - unchanged: (b1)'s exact same-law check, the pair rule (losing both pair members stops), R1's "no reduced set by
     choice", and that a failing truth is reported and never approximated.
   If no such amendment is bound before the pass on the 139.57 products, the letter of (b1) §4 item 2 applies: stop.
6. **Holds until that binding:** no production A0-N, no partition, and no later step assumes 11 truths. A1's design
   work continues with the truth count as a parameter.
7. **The run's own records.** They are committed with a named closure rule for coverage jobs in the lane's
   read-set fence: a submit-record row that the job cannot open by its pinned code closes on the job's pinned
   evidence, the rows the job does open close by before and after values as before, and a measured after-value is
   taken from the next submit's record at no extra connect. cov2d sees the rule before it merges.

## Not ruled here

- Whether the reduced NuWro family (W1, W3, closure_nuwro) stands for its V_prior row. That ruling is made under the
  standard of ruling 5, on the production measurement.
- A7_genie_cv, which passes with a smallest required ratio of 1.73e-11. Production A0-N measures it; the amendment
  lists it as an open item.

## Why an amendment before the production measurement, and not after

The legacy result is known, so the amendment is not blind to A7_nuwro. Binding a general rule now still fixes the
handling before the production measurement it governs, for every truth and not one, and keeps a ruling off the
critical path after the 139.57 products arrive. Deferring would have meant choosing the rule after seeing which
truths fail in production.
