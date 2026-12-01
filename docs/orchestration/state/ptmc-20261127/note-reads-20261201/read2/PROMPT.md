# Meaning read 2: one revised passage in a physics analysis note, against its facts file

You are an independent meaning reviewer. This is read-only. Read only inside this directory and never open a path
outside it. The declaration names paths on other machines; do not try to open them. Write nothing: your answer goes to
standard output only. No network.

## Inputs (all in `in/`)

- `main_note.pdf`, the rebuilt note, and `main_note.txt`, its text (`pdftotext -layout`). The passage is on page 11, in
  the paragraph that begins "Ten-iteration binned IBU, as used by Ruterbories et al.".
- `sec3_twod.diff`: the whole source change against main. `sec3_twod.tex` is the source after the change.
- `facts/`, the only authority for what the passage may say:
  - `score.json.txt`: the scorer's output, committed before interpretation;
  - `rescore-receipt-README.md`: the run's receipt;
  - `PTMC-DECLARATION.md`: the pre-registered design. §4 gives the reading rule; §5 gives the statements, their scope,
    what each licenses and what it does not license; §0 and §2.1 define R and B;
  - `ref-c2c1-read2-C2-R1.json`: the earlier test (the paragraph's first sentence: 300 replicas, rank 75);
  - `DECISION-20261201-ptmc-note-sentence.md`: the authors' record of the change.
- `read1/`: the two first reads. codex-school's found one problem: "on the same replicas and modes" overstated what
  the two arms share, because each arm has its own retained modes. Grok's passed. The sentence was revised.

## The passage (as rebuilt)

> Counting as signal, as above, the selected events outside the truth phase space whose true muon is in the reported
> range, and with one shared refinement of both unfoldings, the paired test at ten iterations gives T = 128.5, against
> 74.9 at the 95th percentile and 130.7 at the maximum of 200 paired replicas in the 50 retained modes: above the 95th
> percentile but not above the maximum. The production convention, in the separate-refit protocol of the test above,
> gives T = 129.1 from the same bootstrap draws, with the same numbers of replicas and retained modes (the test above
> used 300 replicas and 75 modes), against 76.9 and 97.8, above the maximum. The two arms also differ in refinement
> protocol, so the change between these readings is not isolated to the counting convention.

The declaration's statement for this outcome (§5, row 2): "Under R (one shared refinement), the paired test reads
marginal, where under the production convention in REF-C2C1's separate-refit protocol, on the same draws, N and rank,
it reads differ. The two arms also differ in refinement protocol, so the change of reading is not isolated to the
convention." Its scope: "statistical detectability in the retained rank-50 modes, at K = 10".

## What to judge

1. Does the revision fix read 1's finding? Is "from the same bootstrap draws, with the same numbers of replicas and
   retained modes" true to §0 ("at the same seeds, N and rank") and §5 ("each arm has its own covariance, retained
   modes and bars")?
2. Check again: does each sentence say what the facts say, and no more? Check the numbers (1-decimal rounding of
   `score.json.txt`; `ref-c2c1-read2-C2-R1.json`), the §4 rule in prose (marginal is q95 < T ≤ max, differ is
   T > max), and the definitions of R and B.
3. Read in its paragraph, does it imply anything §5's "Does not license" list forbids? That list covers "all else held
   fixed"; the convention as a cause; the methods being equivalent; which method is right; anything from K = 5; any
   change to the adopted results.
4. Did the revision introduce a new misreading, or leave something required missing (the scope, the caveat, or each
   arm's T, q95 and max)?

## How to answer

A numbered list of findings. Label each ADDED, WEAKENED, WRONG, MISLEADING (with the misreading named) or MISSING. Quote
the passage's exact words and the fact's exact words for each. Do not flag style. Do not invent problems. End with one
line exactly: VERDICT: PASS or VERDICT: FAIL (n findings).
