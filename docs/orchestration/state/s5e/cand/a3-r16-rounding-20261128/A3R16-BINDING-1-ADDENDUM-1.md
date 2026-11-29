# A3R16-BINDING-1, addendum 1: AMENDMENT-1 (V1, the rounding tolerances on R00–R15) is in force

This is the director's addendum to `A3R16-BINDING-1.md` in this folder. It names `A3R16-AMENDMENT-1.md`, which takes
effect only when such an addendum names its sha before the analysis prints R4.

**Joseph's decision.** On 2026-11-28 (US Pacific), through rewrite-helper, Joseph said "yes to the tolerance". This
was his answer to H07 in his handwritten notes, on how the rounding test should be priced and what it should test.
The relay counts as his approval (DECISION-20261127).

**What is bound.**
- **The file.** `A3R16-AMENDMENT-1.md`, sha256 `fe484f392e6157595bf243cbe2302138f565e04351b73834a05ef2f7e85ed1da`.
  The director hashed it in the draft and again at main.
- **The commit and merge.** It was committed unchanged in `ee1a6e7e5f3c80bdd45134b5adc11a47a040d4ff` at
  2026-11-29T07:59:19Z, and merged in #1479 at main `4ea3f125a0859e0eded784bc142a4b0fa2a0f2b3`.
- **Timing.** Both precede the A3R16 session. No A3R16 connect has been made and no reading exists.
- **Unchanged.** Everything A3R16-BINDING-1 binds stays as bound: M = `76c8e371b3362e6fadd56307b9342c3dadff3d4f`, every
  package sha, the controls, the fetch, the readings R1–R4 and the budget (0 node-h). The amendment changes no code
  byte.

**What the GO now also covers.**
- **Step 3, added after step 2 of the binding.** If every control passes, V1 is computed on the analysis record by the
  one-line `python3 -I` command in the amendment's §1.
- **The rule.** PASS iff R4's median is ≤ 0.3 and its max is ≤ 1.0, compared as unrounded floats, against s5e contract
  amendment 3's `criteria.rounding_median_max_sigma` and `criteria.rounding_max_sigma`.
- **The receipt.** V1's one output line goes into the receipt beside the record, and goes to the director first.
- **Where the command runs.** It runs on the laptop. Its text is taken from the amendment at main 4ea3f125. The fetch
  and the analysis still run from the clean, detached checkout of M.

**What V1 is not.**
- It does not include A3's seed and permutation sub-criterion.
- It is one draw: a maximum over two perturbations.
- It authorizes no note wording. The sec5:112 sentence ("The sixteen reported cells were not tested directly") changes
  only by Joseph's wording, after V1 exists.
<!-- absence-ok: quotes the note's own sec5:112 sentence and scopes this addendum; not a new absence claim -->
<!-- absence-ok: scoping statement of what V1 covers, not a claim that a result does not exist -->


**Preconditions.** They are unchanged from the binding: PTMC's post-pilot check first, the cert with at least 30 minutes
left, cov2d's fresh ack with its guard, then the director's GO. On 11-29, B3 run 6 goes before A3R16.
