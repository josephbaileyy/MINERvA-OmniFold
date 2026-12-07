# DECISION 2026-12-07: FDBIAS (b1) amendment 1 is bound: a truth that fails production ratio coverage before the partition

**Signed** by the director, 2026-12-07. Joseph may veto it at any time. FDBIAS Amendment A is version-2 work; this
record changes no sentence of the v1 note.

**Builds on:**
- DECISION-20261207-fdbias-a7nuwro-coverage-fail: ruling 5 set the direction and its terms, ruling 6 the holds;
- Amendment A rev 2 (`AMENDMENT-A-DRAFT-20261202.md`, bound at `105d826a`) and the build-set amendment (b1)
  (`AMENDMENT-A-BUILDSET-DRAFT-20261202.md`, bound at `00e934e5`), both in
  `state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/`;
- DECISION-20261203-fdbias-retained-set-r1 (R1) and DECISION-20261206-fdbias-a0n-s7v3-bound-legacy-pass (§7 v3).

## What is bound

`state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/AMENDMENT-A-B1-PREPARTITION-DRAFT-20261207.md`,
draft 7, sha256 `f896693f8a71d157d1aeb20ea10922a0955d5e17597db901b553e1f170e3fd73`, as merged by #1814 at
**M = 2615951256651eb64858144c454b15652d717996**, with form S of its §4.

In short (the bound text governs, not this summary):
- **The trigger (§2).** A build truth exits before the partition if, and only if, the first bound production A0-N
  run that completed records a ratio-coverage FAIL for it: a recorded value that is not finite or is ≤ 0, on an
  identified required row (the union domain) of a valid production vector, in a record committed before it was read.
  A refusal, an absence, an alignment failure, a FAIL under another criterion, the legacy run, an A0-L verdict or a
  choice is not an exit, and alone it stops Amendment A.
- **The partition (§3).** (b1) §3's exact same-law check runs on the retained set, after the exit record is committed.
  The pair rule and the empty-family stop are kept and are checked first.
- **The standard for a reduced family (§4), form S.** A reduced family stands if, and only if, it keeps a member whose
  truth reads that family's own vertex prediction or uses the vertex's own ratio (criterion V). The director's
  per-family ruling applies the standard and records the check; a ruling that departs from it needs a fresh amendment.
  A family that does not stand stops the amendment.
- **A printed, non-gating diagnostic (§4).** Whenever a family stands through the "own ratio" clause alone, the
  release also prints the trace and the 16 widths with that family's old prior row restored, labelled "the
  conservative alternative". It feeds no gate and substitutes for nothing.
- **Unchanged (§5):** A0's criteria and tolerances, the exact same-law check, the seeds, "no reduced set by choice",
  and that a failing truth is reported and never approximated.

## The choice made after the result, stated plainly

The amendment was written after the legacy-path result of job 62792852, which predicts that A7_nuwro's production
vector fails the same check. Its header says so. Two further points belong on this record:

1. **Criterion V's second clause decides the predicted case.** If A7_nuwro is lost, the NuWro family stands under V
   only because closure_nuwro "uses the vertex's own r". Under the narrower reading, a member qualifies only if it
   reads the vertex's prediction file, that loss would not stand and Amendment A would stop. The director chose V with
   both clauses, knowing this.
2. **Why both clauses are kept.** The plan's own table separates the three relations: "read the vertex's prediction",
   "uses the vertex's own r" and "share the family only" (`FD-PLAN.md`:196). The "own r" sentence is in the plan's
   first commit (a619f0a47, 2026-10-25T09:34:52-07:00), the three-way wording in 9da6e9c5c
   (2026-10-25T10:07:53-07:00), and the first A0-N commit is e1c519efd (2026-12-05T20:20:34-08:00); each date is
   from `git log` or `git blame` on the file. This shows that the content of the standard predates the result. It
   does not show that the choice among readings was uninfluenced by it. For that reason the conservative alternative
   is printed whenever the second clause alone carries a family, and the amendment's §4 carries the two caveats on
   closure_nuwro (its ratio rests on the pv-ladder declaration, and the production member uses toys at that ratio).

**A correction of the director's own text.** In draft 6 two sentences written on the director's instruction said that
V is the stricter standard wherever it differs from the alternatives considered. Read 5 showed that this is wrong in
two rows and that the narrower reading above exists. Draft 7 replaces those sentences with the row-by-row statement
and the paragraph "What V decides for the predicted loss".

## How it was read

- Reads 1 to 4 (codex-school2, gpt-6.2-sol), of drafts 1 to 4: each NOT READY, every finding taken
  (`amendA/reads/b1amend-1/` to `b1amend-4/`, each with its `DISPOSITIONS.md`).
- Read 5 (agy, gemini-4-hydrogen-high), of draft 6, the last read, under a BLOCKER definition the director stated
  before it ran: `amendA/reads/b1amend-5-agy/report-agy.txt`, sha256 `ed7443a5ba31c0db1bff42f0140fca4c8fa5e9b85d26466425882f9a9c155253`,
  last line "VERDICT: NO BLOCKER". Its two MAJOR and two MINOR items are applied in draft 7.
- Draft 7's additions (the paragraph of point 1, the diagnostic) were read by the director only, as the stop rule
  for read 5 provided.
- The director read draft 7 whole at the PR head and checked by command: the three bound files it amends are
  byte-identical to `main`; its quotations of rev 2 (:147-153, :185, :245-253, :266-275), of (b1) (:83-100, :112-120,
  :187-193) and of `FDBIAS-DECLARATION.md` (:26, :183, :194); the plan's commit dates above; the pv-ladder
  declaration's sha256; and that the six lines of (b1) that the amendment's search pattern finds are the six (b1) rows
  of its §5 table.

## What follows

- Ruling 6 of DECISION-20261207-fdbias-a7nuwro-coverage-fail held production A0-N and the partition "until that
  binding". That hold ends here. This record is not a GO: the production A0-N run still needs its own bound package,
  its read-set fence and the director's GO, and the partition follows the amendment's §3.
- From here on, a text or a tool that assumes 11 retained truths is wrong: the retained set is conditional (§3). A1
  already takes the truth list as a parameter.
- C-BLIND's bound set gains this text's sha beside rev 2's and (b1)'s (§5, §8).
- The fallback of §6 (stop under (b1) as bound) is not used.

## Not ruled here

- The per-family ruling itself. It is made on the production measurement, by applying form S.
- A7_genie_cv, which passes the legacy check with a smallest required ratio of 1.73e-11. The amendment adds no floor
  (§7); production A0-N measures it.
- closure_nuwro's production dispatch and its A0-N comparison product (§7): R1's stop-or-amend still applies.
