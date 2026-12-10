# FIX-STUDY-DECLARATION.md rev 1.1, erratum 1: G4(c)'s worst-cell set

**By:** the limitation-resolver lane. **Ruled by** the compute-director on 2026-12-10, before any T0 or T1 product
exists, so the set cannot be chosen after the results. The declaration (sha256 `1ac71495…`, bound by
`DECISION-20261209f`) is not edited; this file amends it. It goes to Joseph in the compute-director's next milestone.

**The conflict.** §1.3's G4(c) and §4.3 bind R's repair to "KNOWN_ISSUES 75's worst cells J85–J107". Two different
sets are involved:
- In `KNOWN_ISSUES.md` 75, "J85–J107, t ≈ 14" is the earlier s5n status's set of joint cells carrying the residual
  background bias.
- The "> 80% in every worst cell" that G4(c) makes a bound is s5e's measurement, on s5e's committed worst-cell list:
  `docs/orchestration/state/s5e/diag/diag_receipt.json`, `refcap_effect_on_b0_worst_cells`. That list has 12
  functionals: `total_integrated`, EW33, EW40, J161, EW15, EW9, J80, EW21, EW22, J93, EW16, EW10.

**The ruling** (corrected the same day; see below). G4(c) binds on the **union** of the two sets, **22 functionals**:
- the 11 SUPPORTED cells of J85..J107: J85, J88, J89, J90, J91, J93, J94, J97, J98, J106, J107;
- s5e's 12 listed above;
- J93 is in both, so it is counted once.

The bound must hold in **every** one of the 22. For C1 that is |b_bkg(T1,R)| / |b_bkg(T1,B0)| ≤ 0.2, and for
C2/C3′/C4 the (T0,B0) denominator, as written. A functional where the denominator is 0 reads INVALID, as written. The
readout also reports each set separately.

**Why the union.** The declaration's text names J85–J107, and the 80% figure was measured on s5e's list. The union is
the only reading that honours both. It is also the strictest, so no reading can make G4(c) easier than written.

**Code consequence.** The set is a committed constant of the step (iv) readout. It is built from the 11 supported J85..J107 names
above, plus the 12 names read from `diag_receipt.json` at its committed sha256. A test checks it has 22 members and that
every one resolves in `estimator_stability_analyze.functionals`.

**Correction, 2026-12-10, still before any T0/T1 product exists.** The ruling first read "34": all 23 of J85..J107 plus
s5e's 12. fs4-readout found that 12 of J85..J107 are not supported cells, so they have no functional: J86, J87, J92,
J95, J96, J99–J105.
- The cause: `s5c_coverage.reported_functionals` names "J<c>" only for the supported cells (`s5c_coverage.py:57-59`).
- The bound analyzer's 153 names are the pinned σ receipt's `functional_names`
  (`docs/orchestration/state/s5e/cand/assess_receipt.json`, sha256 `84266e30…`), the same names as `diag_receipt.json`.
- The compute-director verified this and corrected the ruling to the 11 supported cells ∪ s5e's 12 = 22.
- The limitation-resolver re-checked it at `origin/main`: 11 supported, 12 absent, all 12 of s5e's names resolve,
  union 22.
- s5e's list is at `D7.refcap_effect_on_b0_worst_cells` in `diag_receipt.json` (sha256 `f0880725…`).
