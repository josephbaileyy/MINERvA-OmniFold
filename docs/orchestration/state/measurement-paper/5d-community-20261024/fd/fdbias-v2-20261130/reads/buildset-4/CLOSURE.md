# Build-set draft 5: closure of codex-school's round-4 blockers and its three MINORs (2026-12-02; for the director's binding)

**By** limitation-resolver, on the director's rulings of 2026-12-02.
- The round-4 report is codex-school `a0f6df0c…`, which has five BLOCKERS and **three** MINORs.
- Draft 4 closed B1, B3, MINOR 1 and MINOR 2, per codex-school's delta check `62737b80…`.
- Draft 5 applies the director's approved texts for B2, B4, B5 and MINOR 3. MINOR 3 was missed in draft 4, because the
  first read of the report was cut off.

Line numbers are draft 5's (`AMENDMENT-A-BUILDSET-DRAFT-20261202.md`). The diffs are `d3-d4.diff` and `d4-d5.diff`.

| item | what codex-school asked | draft 5 lines | status |
|---|---|---|---|
| **B1** legacy sensitivity contract | bind the row set, estimator and weights per legacy entry point; whether A0 exclusions carry over; keep S-POIS | 57–70, 125–127 | **CLOSED** (delta check): the legacy F0b diagnostics (S-POIS, S-6, S-Q, S-P) are not slot-weighted; F0b rows; their own estimators; rev 1 weights; a committed legacy weight table; production A0 exclusions do not carry over |
| **B2** production proof after attrition | bind the inputs; commit the applied-vector hashes and both divisors; separate exclusions; the retained-set pass matches them; the release cites it; "first" timing | 81, 83–84, 94–100 | **draft 5:** the retained-set pass must also reproduce **each surviving pair member's recorded central divisor** exactly (line 99, the director's approved text) |
| **B3** exact pilot operands | independent native runs, the same RNG inputs, exact operands in both readings, a predeclared seed, outside the bulk, missing evidence stops | 102–113 | **CLOSED** (delta check) |
| **B4** an executable S-SPAN hold, sealed until commit | seal until the matching commit; pinned operands; the statistic; the HOLD conditions; 0.80 proceeds; resume/pending semantics | 213–225 | **draft 5:** unsealing requires A4's record **for this candidate**, carrying this amendment's sha, the slot manifest's sha and the C_rep, C_new and s_genie_mec operand shas. A stale or non-matching record leaves them sealed (lines 214–217). The ruling text (lines 200–211) is unchanged |
| **B5** the influence print tied to the current freeze | the record matches the amendment, manifest and inputs; executable guard order; per-field outcomes | 133–135, 141–149 | **draft 5:** guards in order: (1) inputs before normalisation or eigendecomposition; (2) C_rel's spectrum after its eigendecomposition and before inversion; (3) results before printing (lines 141–149) |
| **MINOR 1** §1's production statement | qualify it on §3 passing | 16–17 | **CLOSED** (delta check) |
| **MINOR 2** V3-CAL wording | critical values and power recomputed; widths checked against the fixed rules | 153–154 | **CLOSED** (delta check) |
| **MINOR 3** scope 2/5 and 2/15 in the rejected-option note | 2/5 for the intact five-member GENIE averages; 2/15 for the common mean; the pair share 2/3 (overlap aggregate), 2/7 (S-P), 1 (S-6 prior) | 235–237 | **draft 5:** done (§8's (c) line) |
