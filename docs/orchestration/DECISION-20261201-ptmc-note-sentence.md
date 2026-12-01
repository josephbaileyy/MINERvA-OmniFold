# DECISION 2026-12-01 — PTMC's statement row 2 enters the note as v2 text, in the 2D benchmarks paragraph

**Recorded by** ibu-chi, for the director. Under DECISION-20261130c, this is a changed claim. The director decides it,
it is recorded here, and Joseph may veto it at any time. It is neither publishing nor outside contact, so it is not one
of his reserved acts.

**Context.**
- PTMC asks whether binned IBU and 2D OmniFold stay distinguishable by REF-C2C1's paired test once the MC counting
  convention is OOFVC's R (`state/ptmc-20261127/PTMC-DECLARATION.md` §0).
- The re-score under PTMC-BINDING-3 (#1582, merge `c89809f6`) returned rc 0. Its receipt is
  `state/ptmc-20261127/receipts/rescore-20261201/` (#1584), with `score.json.txt` sha256 `d8d2c166…`. It records:
  - disposition formed;
  - PTMC-R1 = marginal and PTMC-B = differ;
  - the declaration's §5 row 2.
- The director verified the receipt and its reading on 2026-12-01.

## What is decided

1. **Placement.** One new passage in `docs/analysis-note/sec3_twod.tex`, `\label{sec:results-benchmarks}`, right
   after the OOFVC sentences ("This convention therefore does not account for the 2D shape difference …"). No
   existing sentence changes.
   - The paragraph's first sentence is the production reading (REF-C2C1 read 2, N = 300, rank 75, differ). PTMC's B
     reproduces differ, so that sentence stands.
   - No other note text states the 2D IBU-vs-OmniFold paired test. The abstract and §1 do not, so Ben's
     §1/title/abstract freeze is untouched.
2. **The text,** verbatim from the source:

   > Counting as signal, as above, the selected events outside the truth phase space whose true muon is in the reported range, and with one shared refinement of both unfoldings, the paired test at ten iterations gives $T=128.5$, against 74.9 at the 95th percentile and 130.7 at the maximum of 200 paired replicas in the 50 retained modes: above the 95th percentile but not above the maximum. The production convention, in the separate-refit protocol of the test above, gives $T=129.1$ from the same bootstrap draws, with the same numbers of replicas and retained modes (the test above used \fvval{c2c1-nrep} replicas and 75 modes), against 76.9 and 97.8, above the maximum. The two arms also differ in refinement protocol, so the change between these readings is not isolated to the counting convention.

3. **How it maps to the declaration.**
   - §5 row 2 (marginal or agree / formed, differ), with its scope, "statistical detectability in the retained
     rank-50 modes, at K = 10", given as "at ten iterations … in the 50 retained modes".
   - §4's rule in prose: marginal is q̂₉₅ < T ≤ max̂, and differ is T > max̂.
   - B is named as "the production convention, in REF-C2C1's separate-refit protocol". "Of the test above" refers to
     that protocol (§2.1: "B's products were made the separate way").
   - §5's licence: T, q̂₉₅ and max̂ for each arm.
   - The caveat is kept.
   - "From the same bootstrap draws, with the same numbers of replicas and retained modes" follows §0 ("at the same
     seeds, N and rank") and §5 ("each arm has its own covariance, retained modes and bars"). Read 1 (codex-school)
     found that the first draft's "on the same replicas and modes" overstated what the arms share.
   - The parenthesis, "the test above used 300 replicas and 75 modes", was the director's request. It stops a
     comparison of B's 129.1 with read 2's 382.8, which is a different N and rank.
4. **What it does not say** (§5's "does not license"):
   - "all else held fixed";
   - that the convention causes the difference;
   - that the methods are equivalent, or which is right;
   - anything from K = 5;
   - any change to E_R, Q_R or the adopted results.
5. **Binding.** `check_sec4_receipts.py` `PTMC_CLAIMS` binds each sentence to the records:
   - `score.json.txt`: every control, the disposition, K = 10, each arm's 1-dp T/q95/max, 200 replicas, rank 50, the
     reading and the rule, row 2's text and scope;
   - the declaration's §0, §2.1, §4 and §5 rows;
   - read 2's `readout.json`: rank 75, with `n_replicas` equal to the printed `c2c1-nrep`.
   - The self-test rejects 45 PTMC perturbations.
6. **Calendar: v2 text.** v1 is closed: its last commit is `dbf6dcb2` (DECISION-20261130b, #1571's D8 anchor), and rc11
   is the deposit. Per the declaration's line 484, this is v2 text on main. Nothing touches the v1 tag or rc11.
   DECISION-20261130b item 4 (a v2 result before posting goes to a v1-inclusion decision) is not settled here.
7. **cov2d's condition 3.** The text carries no IBU-coverage grade, count, label or "APPROXIMATE" word. It is a
   paired-test reading.

## Gates before merge

- the note checks: `build_all.sh`, `limitations_export.py --check`, `check_body_pointers.py`,
  `check_sec4_receipts.py` (plus `--self-test`), and `test_check_sec4_receipts.py`;
- a two-family meaning read of the built PDF (Grok plus codex-school). Its facts file is the receipt, the
  declaration and this record. The reads and their dispositions are committed;
- the director's merge.

## Amendment 1 (2026-12-01): the passage in seven sentences

**Recorded by** journal-editor, for the director, at rewrite-helper's request (the director's v2 PR request). This is v2
text on main only. note/v1 (`dbf6dcb2`) is the Overleaf baseline and does not get it.

**The text,** verbatim, replaces item 2's passage:

> We also ran the paired test at ten iterations with this counting convention and with one shared refinement of both unfoldings. It gives $T=128.5$, against 74.9 at the 95th percentile and 130.7 at the maximum of 200 paired replicas in the 50 retained modes. This value is above the 95th percentile but not above the maximum. With the production convention and the separate-refit protocol of the test above, the paired test gives $T=129.1$ from the same bootstrap draws, with the same numbers of replicas and retained modes. Its 95th percentile is 76.9 and its maximum is 97.8, so this value is above the maximum. The test above used \fvval{c2c1-nrep} replicas and 75 modes, so its $T$ is not directly comparable with these values. The two arms also differ in refinement protocol, so the change between these readings is not isolated to the counting convention.

**What changes.**
- Item 2's three sentences become seven. The numbers, the two readings, the rule, the scope and the caveat are
  unchanged. Item 3's mapping still holds sentence by sentence.
- "Counting as signal, as above, the selected events outside the truth phase space whose true muon is in the reported
  range" becomes "with this counting convention". Its antecedent is the sentence before, "If we count as signal those
  of these events whose true muon is in the reported … range, …. This convention therefore does not account …".
- The parenthesis "(the test above used 300 replicas and 75 modes)" becomes its own sentence, and it gains the clause
  "so its $T$ is not directly comparable with these values". That clause states item 3's reason for the parenthesis,
  that it stops a comparison of B's 129.1 with read 2's 382.8 at a different N and rank. **That clause is approved by the
  director, 2026-12-01.** It states why the sentence exists and claims nothing about the methods. It stays in, with
  `PTMC_CLAIMS` row 6 and its two plants.
- Item 4's "does not say" list is unchanged.

**Binding (item 5).** `PTMC_CLAIMS` has one row per sentence, seven rows in place of three. The old rows' record facts
are split across rows 1–5 unchanged, and the caveat row is unchanged. Row 6 binds the new clause: read 2's rank is 75,
its `n_replicas` is the printed `c2c1-nrep` (300), and neither arm is at (300, 75). The self-test gains two sentence
plants (the moved 95th percentile and the "directly comparable" reversal) and one record plant (an arm at the test
above's N and rank). The convention plant moves to "with this counting convention".


### Amendment 1, revision after the two-family read (2026-12-01)

The read is in `state/ptmc-20261127/reads-1601/READS-1601.md`, and the director's rulings are its dispositions. Two
sentences change, and the rest of the seven-sentence passage is unchanged.

**(a) "The test above" names the test.** Both readers found it ambiguous. Grok: "the T = 382.8 test". Codex: "the
original benchmark (T = 382.8)".
- Before (sentence 4): "With the production convention and the separate-refit protocol of the test above, the paired
  test gives $T=129.1$ …"
- After: "With the production convention and the separate-refit protocol of the $T=\fvval{c2c1-T}$ test, the paired
  test gives $T=129.1$ …"
- Before (sentence 6): "The test above used \fvval{c2c1-nrep} replicas and 75 modes, so its $T$ is not directly
  comparable with these values."
- After: "The $T=\fvval{c2c1-T}$ test used \fvval{c2c1-nrep} replicas and 75 modes, so its $T$ is not directly
  comparable with these values."

**(b) The caveat.**
- Before: "The two arms also differ in refinement protocol, so the change between these readings is not isolated to
  the counting convention."
- After: "The two arms also differ in refinement protocol, so this comparison cannot determine whether the counting
  convention changed the reading."
- Both readers found that "not isolated to" presupposes that the convention contributed. Codex proposed the adopted
  wording. Grok's "cannot be attributed to" is rejected, because it reads as asserting no effect.
- The new caveat is **deliberately weaker** than the declaration's sec. 5 row 2 wording, "so the change of reading is
  not isolated to the convention". It serves item 4's "does not say" entry, "that the convention causes the
  difference", and the declaration's own "Does not license" lines: '"all else held fixed", or attributing a change of
  reading to the convention alone' and 'that the convention is the cause of the IBU-OmniFold difference'.

**Rejected: (d) "the Toolkit's counting convention" for B.** It is backwards. The declaration says R "follows the
counting of MINERvA's released 2021 comparison code", so "the production convention" stays.

**Binding.**
- `PTMC_CLAIMS` rows 4 and 6 bind the new sentences and add read 2's T at 1 dp equal to the printed `c2c1-T` (382.8).
- Row 7 binds the new caveat. It keeps the declaration's sec. 5 row 2 caveat fact and adds the two does-not-license
  lines.
- The self-test adds a sentence plant for each changed sentence:
  - the 382.8 test named as the 128.5 test (sentences 4 and 6),
  - "cannot determine whether" becomes "shows that" (sentence 7).
- The shared-refinement plant moves to the new sentence 4.
- Record plants: `c2c1-T` printed 382.9, read 2's T 383.0, and each of the two does-not-license lines removed.
