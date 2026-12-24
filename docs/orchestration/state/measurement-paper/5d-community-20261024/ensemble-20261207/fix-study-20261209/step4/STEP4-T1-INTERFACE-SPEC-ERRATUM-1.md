# STEP4-T1-INTERFACE-SPEC.md, erratum 1 (§2, §5: E_sig's edge set)

**By:** the limitation-resolver lane, the spec's author. **Ruled** 2026-12-10, in answer to tier3-design's report
while building W-T1a/b. **Accepted** by the compute-director on 2026-12-10, before any T1 product existed. The spec
itself (sha256 `aba4f24a…`) is not edited; this file amends it. It is also recorded in `t1-go/README.md`.

**The gap.** E_sig is the signal-only closure (T0 W2): no background and no refinement, so its base construction has
n_tmpl = 0. Step (iii)'s placement rule cannot build the ref role, because `fb_pilot_s.place_s` raises Infeasible on
an empty reference population (`fb_pilot_s.py:89-90`). The bound gates would then read PREMISE FAILED with missing
role "ref". §2 assumed every member builds all four roles.

**§2 and §5 are amended:**
- E_sig's member set builds the three loop roles (clf1, clf2, reg) by the bound rule. Its ref role is recorded as
  "not fitted: signal-only, n_tmpl 0".
- The T1 gate wrapper accepts `missing_roles == ["ref"]` **exactly**, only on a row whose role is E_sig, and only when
  T0's signal-only witness held (builds 1, `pseudo_background_events` 0.0, `refinement.ran` False,
  `n_template_rows` 0).
- Every existing gate entry (G2, G3(a)–(c) and identity on clf1, clf2 and reg) must still pass. Every other row keeps
  the bound rule: all four roles present.
- Each part has a test, and a mutant the test kills: the exception widened to any row; a superset check in place of
  the exact list; the signal-only witness dropped.

**Rejected:**
- E_sig using the nominal closure's set: their observed rows differ, so it breaks the member rule.
- Dropping E_sig from T1: G4(c)'s b_bkg = X(E_bkg)/X(E_sig) − 1 needs E_sig in both T1 cells.

**Also accepted, with no erratum of its own (§3):** the T1 S rows j21–j51 fall outside PILOT-FB's E1 pair list
(base + 1–20). W-T1a widens only that pair check, to base + 1–51. It has a test, a "widened to any" mutant, and a test
that j21–j51 use the same jitter definition as 1–20. Every other RS1 rule stays bound.
