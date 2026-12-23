# Fix study: the G7 declaration, the validation package before any production with a fix

**Owner and status:** limitation-resolver. Draft of 2026-12-21, for tier3's read and the director's approval. It
supplies the declaration that FSD §8's G7 row and Amendment 2 §7 call for ("priced in its own declaration";
"**M7-C1**, C1's G7 package, and **a G7 declaration**: owner LR"). It is off the choice path
(FIXSTUDY-CHOICE-GATE-1221).

**Governs:** ENSEMBLE §0.1's estimator-fix bullet, §7 item 7, and FSD §1.5. It adds no release criterion and removes
none (FSD §1.5).

**Paths and line numbers:**
- `ENS` = `ensemble-20261207/ENSEMBLE-DECLARATION.md` at origin/main.
- `FSD` = `fix-study-20261209/FIX-STUDY-DECLARATION.md`.
- Every line number is at origin/main `1e5a4e05`. The FSD cites ENS line numbers from `00eda69e` (FSD:28, :174, :567),
  and they have drifted. This declaration cites the current ones and corrects them in §9.

## 1. What G7 is, as bound
- **The package (ENS:142-145):**
  - "An estimator fix is a new code version … It has no saved reference on either definition."
  - "It gets its own validation package (§7): C-REPEAT on every writer, every internal control, and a DECLARED
    comparison with the unfixed result, which is a measurement, not a gate."
- **The fence (ENS:738):** "7. An estimator fix's validation (§0.1), if Joseph's Friday decision adopts one." It sits
  under "Later fenced packages, each with its own GO" (ENS:713).
- **The gate (FSD:117):**
  - **COMPLETE** for every class in §0's map and both definitions: the director may GO the fix's production.
  - **Anything less** (a class, a definition or a control missing or failing): no production with the fix at all.
- **All or none:** FSD §1.5, together with "Eligible scope" (FSD:190-191). A fix adopted for some classes and not
  others is not offered.
- **When:** G7 runs only for a candidate that has read G5 PASS and that Joseph has chosen. It runs before any of
  that candidate's production. It needs its own director GO, and the GO pins this declaration's sha.
- **Precedence:** if a later declaration (the proton-multiplicity G3, under G3-PREREG) collides with this one on a
  shared input or slot, G7 wins.

## 2. Scope: classes × definitions
- **Classes:** the six writers of FSD §0's map (FSD:53-60), each with all of its classes:
  - `s5p_numerics.main`: central, stat set A, seeds, laterals, C_resp, and the run-period child;
  - `s5p_universe.main`;
  - `s5e_candidate.main` (F0 rows 1–2);
  - `s5p_nullexp.main` (F0 rows 4–6);
  - `pvl_unfold.main` (F0 row 3, model spread);
  - `ll5d_b.main` (LL5D).
- **Definitions:** 135 and 139.57, for every class (FSD §1.5, from DECISION-20261207c:15-18).
  - The base's validation runs on 135 only (ENS:96), because it is an exact reproduction of saved 135 products.
  - The fix has no saved reference on either definition (ENS:143), so G7 runs on both.

## 3. Mode: reference-free validation for the fixed code version
- **The mode:** the fixed version runs ENS §0.1's reference-free mode (ENS:132-141): C-SAMECODE, C-INPUT, C-REPEAT and
  the unchanged controls. It runs on a frozen roster and is bound with its own tests before its first production
  (ENS:140).
- **C-SAMECODE (ENS:153):** "With an estimator fix, the reference is the fix's own validation package instead."
  - G7's PASSING run therefore *defines* each class's reference code set: the member code set, the wrapper and the
    `ensemble_common` sha256s.
  - Every later production member of the fixed version must equal it.
- **C-INPUT (ENS:154):** every input equals its pin in the definition's manifest. On 139.57, each pin cites its EAVAIL139
  binding receipt.
- **Controls that need a saved reference:**
  - **C-BIND / C-RERUN (ENS:595) do not apply to the fixed estimator.** ENS:146-147 says the 135 C-BIND evidence
    "does not bind the fixed estimator". C-SAMECODE's own-package reference replaces them (ENS:153), and C-REPEAT
    on every production node (§4) carries the bitwise re-make.
  - **C-ANCHOR (ENS:156) reduces to a declared difference**, which §6's comparison subsumes. It is not a gate.
  - The wrapper and the capture stay bound by the 135 C-BIND evidence (ENS:146-147). G7 does not re-run that
    evidence, but C-SAMECODE checks that the wrapper sha is the bound one.
- **C-DRIFT (ENS:596), restated for the fixed version:** C-F on the production node class (§4) at the production
  packing, on the weights in the stored dtype. Its C-BIND / C-RERUN half is carried by C-REPEAT on every production
  node (§4). ENS:596's "the GPU account's nodes" reads as "the production node class", which for C2/C3′/C4 and any
  m5425 route is CPU.
- **Every other internal control runs as written**, per member and per class, at its ENS row (§5 table,
  ENS:594-608):
  - the unchanged set, ENS:157: C-FRESH, C-F, C-FILE, C-SELF, C-FLOW, C-KEY, C-ROW, C-UNION (a) and (b), C-COMPLETE.
    C-SELF's "reference" 16 cells are the member's own product (ENS:157).
  - the pilot's per-member set, ENS:643-644: C-IDX, C-READBACK, C-REPEAT;
  - also C-LINK, C-LAT, C-SURR, and C-PINS / C-GRID / C-ENTRY (ENS:600-602, :608).
  - **Member sets:** the column controls (C-F, C-FILE, C-SELF, C-FLOW, C-KEY, C-ROW) run on the data members only,
    with member 1 in both dtypes, as the pilot's do (ENS:644). Every other member runs at the stored dtype its
    manifest pins.
  - **C-SURR:** its inputs are now bound by C-SAMECODE + C-INPUT + C-LINK. Its ε_b stays the sign frozen from the
    BASE S1 (ENS:489), unchanged by the fix. Neither C-SURR nor C-LAT (ENS:500) tests that sign, and this declaration
    claims nothing about it.
- tier3 confirmed this split against ENS:594-608 (TIER3-READ-G7-DECL, c54a6fa4). That closes O-G7-2.

## 4. C-REPEAT for the fix
- **As written (ENS:155):**
  - A declared subset is rerun at the same seed and argv, in a separate job, on ANOTHER node.
  - The subset is one member of every array task, plus one member per writer.
  - **Bit for bit:** the product's non-meta arrays; its meta minus exactly the six per-run fields (ENS:595, :612:
    `slurm_job`, `slurm_step`, `seconds_load`, `seconds_unfold`, `refinement.seconds`, `peak_rss_kib`); the column;
    and the side file.
  - A rerun may change a per-run value, never add or drop its key (ENS:617-618).
  - **The comparator is `ensemble_common.check_rerun`** as the pre-pilot pin manifest binds it (ENS:610-619), with
    the **lateral exception OFF**. A repeat runs on the same inputs, so `input_npz_sha256` and `bkg_dump_sha256` must
    be equal.
    - Path treatment (ii) (a path field excluded only where its sha is recorded and equal) stays.
    - Treatment (i) (relocation) is not needed and stays off. A repeat runs from the same deploy, and its fresh
      `--out` (C-FRESH) is not an input path.
    - If a writer's meta records its own output path, that field is listed in the M7-C1 roster as a named per-writer
      treatment (ii) field before G7. It is never added silently.
  - C-LINK recomputes `product_identity_sha256` from the product on disk.
- **Node classes:** C-REPEAT is measured on every node class that the fix's production runs on (FSD §6.3).
  - **C1 (LightGBM only, the T1 rows' class):** its production node class is not stated in the FSD or Amendment 2.
    This declaration fixes it as ENS:569's base layout: one GPU node per task, 4 lanes × 32 CPUs, charged to
    m3246_g first (ACCOUNT-ROUTING-1221).
    - The m5425 CPU nodes are a second class. They are used only if the fix's GO names them, and then C-REPEAT runs
      on them too.
  - **C2, C3′ and C4 on CPU:** the node class is chosen once, before development (Amendment 2 §6).
    - Their crepeat_smooth pilot (Amendment 2 §3) must pass on that class before G3, and it is the premise.
    - G7's C-REPEAT is then the production-scale witness, on every node and writer as written.
- **A C-REPEAT failure** on any node class makes G7 incomplete. For C1, FSD:117 applies: no production with the fix.
  For the smooth arm, FSD §6.3 (FSD:564-571) applies: the candidate is NOT ADOPTABLE. No partial class is offered.

## 5. The fix's own inputs, built and pinned before G7 (C1)
- **The rule (FSD:364-367):** "laterals and any other member with different coordinates get their own set, the same
  way, before production (G7). Each is pinned in the code version's manifest."
- **For C1, G7 COMPLETE requires:**
  - a PILOT-FB-S edge set (the E1 policy of c1-config, built by `fs4_c1_data prep`'s rule) for every member whose
    coordinates differ from the central member's, on each definition;
  - every set's INDEX sha256 pinned in the fixed code version's manifest, and C-INPUT checking it.
- **The roster of such members** is M7-C1's first deliverable (§7). It is read from the frozen class rosters, not
  chosen here.
- **No rebuild:** a set is never rebuilt for a replica, jitter, permutation or seed probe (FSD:367-369).

## 6. The declared comparison with the unfixed result: a measurement, not a gate
- ENS:144-145 and FSD:172 name this comparison without defining it, and nothing on main defines it. This
  declaration defines it:
- **Products:** for every class, on each definition, the G7 roster's nominal member, and its counterpart from the
  base (unfixed) version's production of the same class, definition, seed and argv. On 139.57, U-A's products
  serve as counterparts where class, seed and argv match. Where no counterpart exists, the row reads "pending", and
  nothing is substituted.
- **"Same argv":** the base product's argv after removing the fix's own switches (its candidate / config tokens),
  compared token for token with the fixed product's argv after the same removal. Anything else reads "pending".
- **What is compared:**
  - the reported functionals, as `s5c_coverage.reported_functionals(s5c_contract)` returns them;
  - for each functional, (fixed − base) / base, and (fixed − base) / σ_base. σ_base is the base's K5 bootstrap σ
    where the class has one, else "σ n/a".
  - **Degenerate values:**
    - where base is 0 or non-finite, (f − b) / b reads "n/a (base 0/non-finite)";
    - where σ_base is ≤ 0 or non-finite, (f − b) / σ_base reads "n/a";
    - the row is kept either way. n/a values stay out of the median, max and argmax, but they are counted and
      listed by name.
  - for the data member on 135 only, the paired unjittered σ ratio (FSD §5.3 step (v)'s readout), if (v) has read.
- **What is reported:** the per-functional table, its median and maximum, and the argmax functional.
  - No threshold, PASS or FAIL. It never blocks G7 or production.
  - Like C-ANCHOR (ENS:156), "the comparison is reported as a declared difference, not a gate".
- **Frozen before reading:** this section is fixed when this declaration is approved, before any fixed-version
  product exists. Nothing in it changes after a fixed product is read.

## 7. M7-C1: C1's G7 package, owner LR
- **(a) The edge-set roster:** which members need their own E1 set (§5), from the frozen rosters, per definition,
  with the build commands.
- **(b) The G7 roster:** per class and definition, the frozen validation roster and its C-REPEAT subset under
  ENS:155's rule.
- **(c) The comparison readout of §6:** a read-only tool with tests, written by a Codex writer under its own brief
  and director OK.
- **(d) The class verifier run:** C-COMPLETE per class, under ENSEMBLE §7's class-verifier tooling.
- **Briefs:** (a)–(c) come to the director as hub files with shas, each before its writer task is posted.

## 8. Price, and open items
- **The price is a formula until the rosters are read:**
  - GPU node-h = Σ over classes and definitions of (roster members + C-REPEAT witnesses) × 0.037910 (the charged unit,
    T0 FULL job 63514793; Amendment 2 §6);
  - plus the edge-set builds of §5, at the prep cost FSD §3.4 states for one;
  - plus +15% for dumps and witnesses (FSD:606).
  - FSD §8 carried 8 lane-hours of people time for the package; this declaration does not change that.
- **Open items:**
  - **O-G7-1:** the frozen validation roster size of each class (ENS §6's pilot rosters), and so the price. Owner:
    ens-build, read-only, before M7-C1 (b).
  - **O-G7-2:** closed. tier3 confirmed the §3 split against ENS:594-608, with C-DRIFT restated (§3).
  - **O-G7-3:** whether the base production's counterparts for §6 exist on 139.57 (including U-A's) by the time G7
    runs. Rows without one read "pending", as §6 says.
  - **O-G7-4:** whether any writer's meta records its own output path (§4). Owner: ens-build, read-only, before
    M7-C1 (b).

## 9. Line-number corrections (FSD to current ENS)

| FSD cites (as of `00eda69e`) | now at origin/main |
|---|---|
| FSD:28, ENS `:133-138` | ENS:132-141 (reference-free mode) |
| FSD:28, ENS `:144` | ENS:142-147 (the estimator-fix bullet) |
| FSD:174, ENS `:126-148` | ENS:142-147, plus the reference-free table ENS:149-157 |
| FSD:567, ENS `:146` (C-REPEAT) | ENS:155 |
| ENS `:717` | ENS:738 (§7 item 7) |

These corrections change no text. They are for the next FSD erratum.
