# DECISION 2026-12-10: App. A round 1 (Joseph): post-comparison changes listed without status labels; the deposit-notation subsection removed

Decided by Joseph in the note director's session on 2026-12-10, after the note director's draft and two independent
fidelity reads. Recorded by the note director (director-note), whose area under DECISION-20261209e is the note's text.
The C-PUBLISH manifest edit is under the laptop director's OK of the same day.

## Why

- Ben's two red "Overall" notes in the Overleaf text he imported on 2026-12-06 (Overleaf `9a7efa4`; removed again in
  his `ba326d1`) ask to avoid large tables that summarize results in text ("natural language ... for everything else")
  and say "less is more" for this first version. App. A's Table 5 (analysis choices made after results were seen) was
  the note's only text table.
- Joseph, asked whether the status labels are needed: "I mean from a scientific perspective is it really that
  necessary to call these things descriptive", then "yes maybe we should say the changes we made after comparison but
  I don't think it makes our claim descriptive", then on the short draft "let's try that".
- Joseph on the deposit-notation subsection after RC12 (#1949) renamed the deposit's arrays to the note's symbols:
  "I mean do we even need D3 anymore? that stuff feels pretty intuitive".

## The decision

1. **App. A's "Choices made after results were seen"** is a short paragraph list of the changes made after a
   comparison with data or with a published result: the LightGBM switch and the 2D rebuild (Ref. [7]); the
   run-period terms; the joint generator tests' design, the bounded extension of the pseudo-experiment cap, the common
   definitions and carbon-to-hydrocarbon conversion, and the checks run after the joint decisions. Every fact is a
   Table 5 fact at `fb3d46cc`; the joint-test wording is in plain words from `records_r07_statistics.tex` and the
   `JointTestRecovery2026` entry.
2. **No result is labeled descriptive or prespecified** in the note. The term occurred only in App. A.
3. **Simulation-only and development rows leave the note** (the coverage attribution, the purity-result and
   refined-estimator choices, the missed-event weights, the ratio-step cells, the unscaled prior term, the weight-key
   repair, the flux correction, the single fit, the 135 MeV definition check, the region-merging rule). The records
   keep each claim where it already lives.
4. **The deposit-notation subsection is removed.** Its V_EW usage warnings move into A.1's deposit-contents paragraph,
   with all its labels; one clause there says deposited arrays are named after the note's symbols (the laptop
   director asked that the naming stay findable). The seed sentence and the circular pointers (Sec. 3 <-> the
   subsection) go.
5. **Also in this round:** Sec. 5's high-available-energy ratio prints 1.31 (Fig. 7's [3,100) GeV, W < 1.1 GeV cell;
   the release log's 22.64-30.58% at W < 1.1 GeV); the replay is RC12 in both bibliographies.

6. **No pointers to internal records** (Joseph: "yes are there any other pointers to internal records or my github?"):
   A.3 drops its `JointTestRecovery2026` citation, and `ReleaseCandidate2026` and `AnaTuplePreservation2026` keep only
   their Zenodo-deposit locators (their repository-record URLs go). The code repository link in App. A's "Code"
   subsection stays (it is the analysis code). App. A also uses no semicolons, like the rest of the body.

7. **Round 2 (second Overleaf push, Joseph: "okay could we just do a double overleaf push?"):** A.3's joint-test
   paragraph is shortened (about 150 -> 90 words) and no longer says "reviewers": the residuals were computed by an
   independent AI review session (REVIEW-20260927-s5p-round2), after the statistics, family, rules and nulls were
   fixed (contract amendment 8), and the design was frozen after they were seen (amendment 7's admission).

8. **Round 3, a factual correction (not a Joseph decision).** This is the compute-director's ruling of 2026-12-10,
   recorded in `state/sentinel-trace-20261210/README.md`, carried out by director-note. Note wording needs no Joseph
   go since 2026-11-30c. A.1's sentence on the rows that enter no cell integral said they "lie outside the fine
   grid's $E_{\mathrm{avail}}$, $q_3$, or $W$ range". The sentinel trace (#1974) shows they have an UNDEFINED
   (non-finite) true $q_3$ (1,327 rows) or $W$ (1,474 rows), never both, and none on $E_{\mathrm{avail}}$. An older
   producer stored those values as −9999, below every hadronic fine edge. The sentence now reads "Of these,
   \num{2801} have an undefined true $q_3$ or $W$ and enter no cell integral." This was Joseph's sentence of
   2026-11-26, and the replaced wording is kept verbatim in `records_r16_appA_2801.tex`. check_sec4's EVW5D claim
   row now binds the new sentence to the trace's counts (`evw5d_undefined_truth`). The printed-value row's pattern
   follows the new sentence. The self-test plants nine altered trace or report readings and two rewordings. Second read: Grok grok-4.7
   (reads/n2801-grok-20261210T120627Z), all four sentence claims SUPPORTED; its one hole (the report matched by phrase
   only) is closed by binding the report's "2,801 rows are affected (1,327 NaN q3, 1,474 NaN W)" line to the trace's counts. C-PUBLISH is
   unchanged (239db3d7, 2504 sites).

## Consequences in the checks

- `check_sec4_receipts.py`: the App. A rows of B4-3, B4-17, B4-18 and B5-2 are retired (comments in place), with their
  meaning mutations and the B4-3 failed-truth plant; later index-based mutations and plants are renumbered. The
  gap 1 flux row now binds the records' own sentence (`records_r11_trim.tex`), whose pointer to App. A is dropped.
- C-PUBLISH: `items.tsv` drops the three App. A literal sites; `build_manifest.py` rebuilds `manifest.tsv` with exactly
  5 App. A sites fewer (fived16:with:eav#public, landed:record:re2partc, literal:23, literal:28, literal:37),
  2503 -> 2498, nothing added and no other column changed; `CPUB_SHA` and `CPUB_NSITES` re-pinned.
- Records copy (added after the first gate run, 2026-12-10): that gate failed `limitations_export.py --check` with four
  REVIEW rows (n08, n24, q29, q30) whose quotes lived only in the removed table. As in the Sec. 4 and Sec. 5 rounds, the
  replaced App. A wording (the earlier deposit-scope paragraph, the deposit-notation subsection, and the choices table
  with its introduction) is now kept verbatim from `f49573a2` in `records_r14_appA.tex`, appended at the end of
  `main_records.tex`; only label lines and a page break are dropped, except the table's own labels. All 89 limitation
  rows are located again (records 84). C-PUBLISH: `records_r14_appA` joins the builder's records list and literal sites
  23, 28 and 37 follow their sentences into it, so the five sites return as records sites, plus the earlier
  deposit-scope paragraph's own q-ncells print: 2498 -> 2504 (sha256 239db3d7...). The bullet above describes the note
  side only.
