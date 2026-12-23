# Director rulings, 2026-12-20: V_Z at 139 (route R vs F) and the v2 Fig. 8 band's C_resp

Two design rulings that were due 2026-12-20T18:00Z (ledger rows "V_Z139 R-vs-F ruling" and the v2 Fig. 8 option-B band
C_resp statement). Neither runs anything, asks for a GO or changes printed text. Inputs, all on `origin/main`
`84e664d7ce24fec6d3d911c1fbacb9d04baea828`:

- VZ = `docs/orchestration/state/v2-20261130/eavail139/vz139-pricing-20261213/VZ139-PRICING.md` (eav139's pricing note)
- CR = `docs/orchestration/state/cresp-axis-check-20261219/REPORT.md` (limitation-resolver's C_resp records check)
- F8 = `docs/orchestration/state/v2-20261130/fig8-band-20261211/FIG8-BAND-SCOPING.md` (the 12-11 Fig. 8 ruling)

## 1. V_Z at 139 for v2.1: route R

**SUPERSEDED 2026-12-22 (this section only).** The director stopped V_Z and V_EW at 139 (DIR-RULING-V2-PROJ-BIND-1222,
point 2): the (E_avail, W) result at 139 and its covariance come from the five-dimensional result, under the projection
declaration. #2540, the draft under this section, was closed unmerged. The text below is the 2026-12-20 ruling as made.

**Ruling: route R** (VZ §3). v2.1's V_Z at 139 takes its donors from v2's 139 ensemble classes, and it is declared as a
**new estimator**, not as a 139 reproduction of the 135 V_Z.

Why R and not F:
- Route F does not buy what it is priced to buy. Its only gain is "construction fidelity to the 135 donors" (VZ §3),
  but the 135 donor recipe's own member counts are NO RECORD [B] (VZ §3; PR-L135:16), and the 10.17 GPU node-h figure
  is a proxy built from v2's class counts, not from that recipe. As priced, F rebuilds donors to v2's shapes too, so
  it would also be a new estimator, at 10.2 GPU node-h more than R.
- R spends 0 incremental GPU node-h on unfolds (VZ §4), and its donors are classes with committed class verdicts
  and the v2 controls (C-SAMECODE, C-INPUT, C-REPEAT) behind them.

Conditions, all before any v2.1 V_Z number is computed:
1. **Declaration first.** A v2.1 V_Z estimator declaration names, for each donor role the 135 assembly reads
   (parent `G`, central, `CS`, `S`, `stat`, `ml`; VZ §3), the v2 139 class that fills it. It also defines the
   member-to-band rollup (VZ [S2]) as code with tests. It is committed and second-read by tier3-design before the
   rollup runs on real members. The comparison with the 135 V_Z is reported as a cross-check, never as a
   reproduction claim.
2. **A role v2 cannot fill gets F for that role only.** If the declaration finds a donor role with no matching v2
   class, that one role is rebuilt and priced separately in the declaration. The candidate is `CS`, the
   background-aware universe sweep, if v2's 175 universes are not background-aware in the same sense. The rest
   stays R.
3. **The C_resp class is a donor.** v2's 11-member C_resp class runs on the full five-observable grid (CR "Forward",
   `ENSEMBLE-DECLARATION.md:225`). The v2.1 V_Z therefore carries an energy-response term. That closes, for v2.1, the
   gap CR found in V_EW = P V_Z Pᵀ ("no energy-response term"). v2 itself still withholds V_EW, as ruled 12-13.
4. The pricing note's open items stay open and gate any GO: the 139 dump [S1] (producer, inputs, a measured first run),
   the rollup's cost [S2], a cov2d window, and a director GO citing the balances (VZ §5).

## 2. v2 Fig. 8 band (option B): the C_resp class IS read

**Ruling: the option-B band reads the C_resp class.** F8's ruling makes the v2 band a per-member sum to the 7 E_avail
bins, with the spread taken "with v2's covariance recipe". v2's recipe for the sixteen cells carries V_resp
(CR table, `package-README.md:36`), so a band built without it would understate that recipe and differ from the
result it is labelled as ("five-observable result, projected").

How:
- C_resp enters as the same response term the v2 recipe uses, computed from the 11 C_resp members by that recipe.
  It is not pooled into the universe spread as extra members.
- F8's prerequisite stands: the readout cites a C-COMPLETE and C-UNION class verdict for every class it reads, and
  refuses a class without one. **If the C_resp class verdict is not committed when the readout runs, the band is not
  drawn.** No band without C_resp is drawn or labelled as v2's.
- The caption names the terms the band carries, C_resp included. The caption wording is director-note's draft and
  Joseph's to publish. Nothing printed changes here.
- The same rule applies to any v2 (E_avail, W) covariance (CR "Proposed" 2): it reads the C_resp class or does not
  ship.

## Not changed

V^(5D), the v2 V_EW withholding, the red refined-3D points (central-only, M1–M4), option C (not queued), and CR's
proposed V_EW clause for the deposit and App. D (Joseph's wording, at the next deposit version).
