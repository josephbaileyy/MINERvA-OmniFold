# Meaning read: one new passage in a physics analysis note, against its facts file

You are an independent meaning reviewer. This is read-only. Read only inside this directory and never open a path
outside it. The declaration names paths on other machines; do not try to open them. Write nothing: your answer goes to
standard output only. No network.

## Inputs (all in `in/`)

- `main_note.pdf`, the built note, and `main_note.txt`, its text (`pdftotext -layout`). The passage is on page 11, in
  the paragraph that begins "Ten-iteration binned IBU, as used by Ruterbories et al.".
- `sec3_twod.diff`: the source change, which adds one passage and one LaTeX comment. `sec3_twod.tex` is the source
  after the change.
- `facts/`, the only authority for what the passage may say:
  - `score.json.txt`: the scorer's output, committed before interpretation;
  - `rescore-receipt-README.md`: the run's receipt;
  - `PTMC-DECLARATION.md`: the pre-registered design. §4 gives the reading rule; §5 gives the statements, their scope,
    what each licenses and what it does not license; §0 and §2.1 define R and B;
  - `ref-c2c1-read2-C2-R1.json`: the earlier test (the paragraph's first sentence: 300 replicas, rank 75);
  - `DECISION-20261201-ptmc-note-sentence.md`: the authors' record of the change and its mapping to the declaration.

## The passage (as built)

> Counting as signal, as above, the selected events outside the truth phase space whose true muon is in the reported
> range, and with one shared refinement of both unfoldings, the paired test at ten iterations gives T = 128.5, against
> 74.9 at the 95th percentile and 130.7 at the maximum of 200 paired replicas in the 50 retained modes: above the 95th
> percentile but not above the maximum. The production convention, in the separate-refit protocol of the test above,
> gives T = 129.1 on the same replicas and modes (the test above used 300 replicas and 75 modes), against 76.9 and
> 97.8, above the maximum. The two arms also differ in refinement protocol, so the change between these readings is
> not isolated to the counting convention.

The declaration's statement for this outcome (§5, row 2) is: "Under R (one shared refinement), the paired test reads
marginal, where under the production convention in REF-C2C1's separate-refit protocol, on the same draws, N and rank,
it reads differ. The two arms also differ in refinement protocol, so the change of reading is not isolated to the
convention." Its scope is "statistical detectability in the retained rank-50 modes, at K = 10".

## What to judge

1. Does each sentence say what the facts say, and no more? Check every number against `score.json.txt` (1-decimal
   rounding) and `ref-c2c1-read2-C2-R1.json`. Check each wording against the declaration's definitions: R, B, "one
   shared refinement", "separate-refit protocol", the counting of R, "retained modes", and K = 10 as "ten
   iterations".
2. Is the §4 rule stated correctly in prose? Marginal is q95 < T ≤ max; differ is T > max.
3. Does the passage, read in its paragraph, imply anything the declaration's §5 "Does not license" list forbids?
   That list covers "all else held fixed"; the convention as a cause; the methods being equivalent; which method is
   right; anything from K = 5; any change to the adopted results. Pay attention to how the passage reads next to the
   paragraph's first sentence ("differs ... by more than statistical fluctuations explain") and next to the OOFVC
   sentences before it.
4. Could a careful reader misread it? For example, comparing 129.1 with the earlier 382.8, taking "the test above" to
   mean something else, misattaching "as above" or "these readings", or reading the passage as a coverage grade.
5. Is anything required missing: the scope, the caveat, or the triples (T, q95, max) for each arm, which §5's licence
   asks for?

## How to answer

A numbered list of findings. Label each ADDED (a claim or number the facts do not support), WEAKENED (a limitation,
qualifier or caveat lost or softened, or the scope widened), WRONG (it contradicts a fact), MISLEADING (true, but
likely misread, with the misreading named), or MISSING (something the declaration requires). Quote the passage's exact
words and the fact's exact words for each. Do not flag style. Do not invent problems. End with one line exactly:
VERDICT: PASS or VERDICT: FAIL (n findings).
