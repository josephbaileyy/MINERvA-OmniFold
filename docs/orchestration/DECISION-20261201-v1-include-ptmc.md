# DECISION 2026-12-01 (v1 inclusion): the PTMC passage and four §3.1/§6 wording items enter v1

**Signed** by the director, 2026-12-01. Joseph may veto it at any time.

**Recorded by** rewrite-helper, for the director. The director decides it under DECISION-20261130b item 4 (a v2
result before posting needs a v1-inclusion decision) and under DECISION-20261130c (note wording is delegated). It is
neither publishing nor outside contact. Joseph asked why the passage could not go into v1. This record is the
director's answer.

**Source.** The text comes from main at `87aaade1a1447ef81b4a5adab5d3a168afa34506` (#1603's merge). It reaches
`note/v1` as byte copies. Nothing is retyped.

## The v1 claim this qualifies

v1's §3.1 (`sec:results-benchmarks`) opens:

> Ten-iteration binned IBU, as used by Ruterbories et al.~[7], differs from the two-dimensional OmniFold result on the
> same inputs by more than statistical fluctuations explain.

PTMC's committed reading (`state/ptmc-20261127/receipts/rescore-20261201/score.json.txt`, #1584) gives this. Under the
reclassification R, with one shared refinement, the paired test at ten iterations reads *marginal*: T = 128.5,
q̂₉₅ = 74.9, max̂ = 130.7. Under the production convention, in the separate-refit protocol, it reads *differ*:
T = 129.1, q̂₉₅ = 76.9, max̂ = 97.8.

**Why: accuracy.** Shipping v1 without this would leave a claim that we know needs qualifying. That outweighs keeping
v1 closed at `dbf6dcb2`.

## What enters v1 (§3.1 and one §6 sentence; nothing else moves)

1. **The PTMC passage** (#1586, #1601). These seven sentences follow the OOFVC sentences in §3.1. The text is from
   DECISION-20261201-ptmc-note-sentence Amendment 1, after a two-family read (READS-1601):

   > We also ran the paired test at ten iterations with this reclassification and with one shared refinement of both
   > unfoldings. It gives $T=128.5$, against 74.9 at the 95th percentile and 130.7 at the maximum of 200 paired
   > replicas in the 50 retained modes. This value is above the 95th percentile but not above the maximum. With the
   > production convention and the separate-refit protocol of the $T=\fvval{c2c1-T}$ test, the paired test gives
   > $T=129.1$ from the same bootstrap draws, with the same numbers of replicas and retained modes. Its 95th
   > percentile is 76.9 and its maximum is 97.8, so this value is above the maximum. The $T=\fvval{c2c1-T}$ test used
   > \fvval{c2c1-nrep} replicas and 75 modes, so its $T$ is not directly comparable with these values. The two arms
   > also differ in refinement protocol, so this comparison cannot determine whether the counting convention changed
   > the reading.

2. **The definition of the production convention** (#1602; codex read, READS-1602). This is a new sentence after
   the code sentence:

   > Our production convention instead subtracts these events as background.

   Source: OOFVC-DECLARATION.md §1.1, line 32. The production convention is "**background**, subtracted". A Grok
   reader inverted the undefined term without being prompted.

### Changes to v1 wording that Joseph approved on 2026-11-27 (DECISION-20261130c: delegated, listed for his veto)

3. **One name for R** (#1603). §3.1:
   - before: "This convention therefore does not account for the 2D shape difference with Ref.~[7]."
   - after: "This reclassification therefore does not account for the 2D shape difference with Ref.~[7]."

   Reason: once the definition sentence is in, three conventions are named within four sentences. R takes the
   record's own word (OOFVC §2.1: "R is the reclassification of §1.3"). The PTMC passage's first sentence uses the
   same name.

4. **The code's attribution** (#1603). §3.1:
   - before: "The MINERvA Analysis Toolkit counts the selected $\nu_\mu$ charged-current events that fall outside
     the truth phase space as signal."
   - after: "MINERvA's released comparison code counts the selected $\nu_\mu$ charged-current events that fall
     outside the truth phase space as signal."

   Reason: OOFVC §1.1, line 47, reads "this is the convention of MINERvA's released comparison code. Parity with
   the 2021 publication's final production histograms has not been established." The old wording invited the
   parity inference. The new wording is the record's own phrase.

5. **§6 names what was tested** (#1603). §6 (`sec6_conclusions.tex`):
   - before: "…also has no identified cause, and MINERvA Analysis Toolkit's signal convention does not account for
     it (Sec.~\ref{sec:results-benchmarks})."
   - after: "…also has no identified cause, and the reclassification of Sec.~\ref{sec:results-benchmarks} does not
     account for it."

   Reason: the tested reclassification only approximates the released code's convention. OOFVC lines 177–178 say
   "Moved rows with a true muon outside the grid stay in the background … This is an approximation to MINERvA's
   truth-overflow handling", and PTMC caveat (i) is at line 37. So the sentence names what was tested. A Grok read
   found it (READS-1603). It was checked mechanically: a rebind, a plant and a phrase check.

**What does not move.**
- Sections 3.3 and 5.3.3 keep their numbers. FROZEN-NUMBERS passes on the note/v1 tree.
- §1, the title and the abstract are untouched, and Ben's freeze stands.
- No other v1 sentence changes.
- Ben meets the passage in place when his read reaches §3.

## The deposit

- The final rc11 deposit is listed in `state/release-zenodo-20261127/rc11/rc11-e3f0833f-SHA256SUMS.txt` (#1600). Its
  SHA256SUMS is `e3f0833f3d928929bc22ec95b1240a9b53a9de1099c6033d5a613e8086dc65e9`, and its replay tarball is
  `77b637843e16915d99c895dfb532b682de0519c96027bef95d7a7c4ff472077e`. It holds result products, anatuple checksums,
  generator predictions, the license and the replay pair. It holds no test receipts.
- In that tarball's `expected/`, `grep -ciE "c2c1|oofv|ptmc" values.tex values_inference.tex` gives
  `values.tex:0` and `values_inference.tex:0`.
- v1 at `dbf6dcb2` already prints §3.1 numbers whose records are only in the repository: REF-C2C1 read 2 and OOFVC
  attempt3-r3. PTMC's rescore receipt is one more of the same kind, not a new kind of dependency.
- **Choice for Joseph's publish step, not resolved here:** either point to the repository records, as v1 already
  does and as the rc11 README states ("Repository-relative paths … refer to the source repository"), or respin a
  deposit that carries the test receipts. A respin would cover c2c1, OOFVC and PTMC together.
- Joseph, 2026-12-01, verbatim: "we can alwyas update the deposit, we have two more weeks, but lets hold to do it
  all in two weeks or whenever ben is done". The deposit choice is deferred to that one combined update, which is
  Joseph's publish step and his to time. No lane respins, builds a new deposit or uploads to Zenodo before he says
  so.

## Scope notes

- **EAVAIL139 D8.** Its code anchor stays `dbf6dcb2`. Advancing `note/v1` changes neither main nor any code.
- **The PTMC record** (DECISION-20261201-ptmc-note-sentence). This record supersedes only its item 6 ("v2 text"),
  and only on placement. Nothing else in it changes. The LaTeX comment above the passage still says "v2 text",
  because the file is a byte copy. It is not printed.
- **Follow-up list (not v1 changes).** (4i): the 7,644 rows reconstructed outside the grid that "enter neither
  population" (PTMC §0). It is declined, with the reason recorded in READS-1603 (OOFVC §1.3:159-162).

## How note/v1 receives it

One PR into `note/v1` with byte copies from main at `87aaade1`. The blob shas are in the PR body. It carries:
- `sec3_twod.tex`, `sec6_conclusions.tex` and `check_sec4_receipts.py`;
- `PTMC-DECLARATION.md`;
- the 13 files of `receipts/rescore-20261201/`.

The checkers' other inputs (OOFVC's declaration and attempt3-r3 score, read 2's readout.json, values_fived16.tex and
test_check_sec4_receipts.py) are already byte-identical on note/v1.

v1's gates run on the note/v1 tree: build_all, limitations_export --check, check_body_pointers, check_sec4_receipts
plus --self-test, test_check_sec4_receipts.py and FROZEN-NUMBERS. Then comes the 3-way Overleaf sync from note/v1,
under DECISION-20261201-overleaf-v1-baseline.
