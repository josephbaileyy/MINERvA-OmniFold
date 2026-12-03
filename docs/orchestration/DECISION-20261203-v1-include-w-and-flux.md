# DECISION 2026-12-03 (v1 inclusion): the W-redundancy sentences (N1) and the flux sentence (N2) enter v1

**Signed** by the director, 2026-12-03. Joseph may veto it at any time.

**Decided under:**
- DECISION-20261130b item 4: a v2 result before posting needs a v1-inclusion decision.
- DECISION-20261202-joseph-nothing-is-v2-only: a result that lands before posting is a v1 candidate, and enters by
  the PTMC route.
- DECISION-20261130c: note wording is delegated. This record is neither publishing nor outside contact.
- DECISION-20261202-note-stays-open-during-bens-read item 2: a new result needs its own v1-inclusion DECISION.

**Source.** The text comes from main through PR #1671 (head `af33a3dd094972cd0bfd4b20b647ba0267ff2433`). It reaches
`note/v1` as byte copies from #1671's merge commit `c2bf645017aedacfcc3a2c4cdbffd051e9ea734a`. Nothing is retyped.

## Why: accuracy

- **N1.** v1 presents $W$ as one of five observables. The W-redundancy check (#1667,
  `state/v2-20261130/w-redundancy-20261203/`) shows that at truth level $W$ is nearly a function of $p_T$,
  $p_\parallel$ and $q_3$:
  - recomputed from those three with $\bar M$, it matches to 6 MeV RMS;
  - it falls in the same fine $W$ bin for 99.5% of the simulated signal weight where it is defined;
  - it is undefined for 0.16% of the simulated events.

  A second seed agrees (README.txt:23–28). Shipping v1 without this would leave a known qualification unstated. That
  is the same reason PTMC entered v1.
- **N2.** v1's §3.1 says the integrals agree to about 1%, and does not say that our flux integral is 1.2% below
  Ref. [7]'s quoted value. The sentence uses only records already on `note/v1`. The 0.998 is derived as
  $1.00978\times 6.2433/6.32 = 0.99753$, and is stored nowhere. N2 would fit the standing record as an accuracy edit
  on its own. It is listed here so that one record covers #1671.

## What enters v1 (§2.2 and §3.1; nothing else moves)

1. **N1**, in §2.2 (`sec2_method.tex`), after "This $W^{\mathrm{true}}$ depends only on the lepton kinematics." It
   consists of the beam-axis identity, the 6 MeV RMS, the 99.5% of the simulated signal weight and the 0.16% of the
   simulated events, and "At truth level, $W$ is therefore not an independent variable."
2. **N2**, in §3.1 (`sec3_twod.tex`), after the uncertainties sentence: "Our flux integral is $1.2\%$ below … would
   give a ratio of about 0.998."

**Reads.**
- Two families, two rounds, reviewed N1 and N2: Grok and agy (Gemini), in
  `~/codex-reports/note-measurement/reads-20261202/w-read/` and `r2/`, with `FINAL.md` as the outcome.
- After the reads, the director named the two fractions' bases ("of the simulated signal weight" and "of the
  simulated events"). That is a meaning-preserving precision fix, and it needs no new read. The record supports it:
  `w_redundancy.py:203` is weighted and `:183` is unweighted.

**Bindings.** `check_sec4_receipts.py` binds both sentences to their committed records, and its self-test rejects 29
perturbations for N1 and N2. These include swapped bases, an unnamed base, an unweighted same-bin fraction, a
reversed flux direction, and changed values for 1.2%, 3.9% and 0.998.

**What does not move.**
- §1, the title and the abstract are untouched, and Ben's freeze stands. Ledger batch 2, row 2 (the abstract's
  "five-dimensional") is Ben's to take or leave.
- FROZEN-NUMBERS (3.3 and 5.3.3) holds.
- No other v1 sentence changes.

## How note/v1 receives it

One PR into `note/v1` with byte copies from #1671's merge commit. The blob shas are in the PR body. It carries:
- `sec2_method.tex`, `sec3_twod.tex` and `check_sec4_receipts.py`, which are byte-equal on main and `note/v1` before
  #1671;
- the W-redundancy records N1's binding opens, under `state/v2-20261130/w-redundancy-20261203/`: `README.txt`,
  `w_redundancy.py` and both `result-seed*.json.txt`.

N2's inputs (regenA READINGS.md and RECEIPT-agreement-windows.json, stageA/REPORT.md, c07prime/DETERMINATION.md and
appD_reproducibility.tex) are already byte-identical on `note/v1`.

v1's gates run on the `note/v1` tree: build_all, limitations_export --check, check_body_pointers,
check_sec4_receipts plus --self-test, test_check_sec4_receipts.py and FROZEN-NUMBERS. Then comes the Overleaf sync
under DECISION-20261202-note-stays-open-during-bens-read item 4. Before it, Joseph pushes from Overleaf or confirms
that Ben hasn't edited. If he isn't available, the sync waits.

## The deposit

This adds one more repository-only record of the kind v1 already cites, as with PTMC. The deposit choice stays
deferred to Joseph's one combined update.
