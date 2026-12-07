# Dispositions of the agy second-family read (report-agy.txt, VERDICT: NO BLOCKER)

The reader read draft 2 (commit 2add5dd3c). Each finding was checked against the cited record before it was taken.
Row numbers refer to LIMITATIONS-TABLE.md as committed with this file.

| # | Severity | Finding | Disposition |
|---|---|---|---|
| 1 | MAJOR | KNOWN_ISSUES 104 (V_Z / V_EW unweighted flux) is a 5D exploratory product, not 2D | **Taken.** Removed from B22; new row B23 (5D exploratory), with a yes/no line. |
| 2 | MAJOR | B4 says both G18 and AR23 overlap GENIE+MEC | **Taken.** Checked at `FD-F1-DECLARATION.md:292-300`: only G18 carries Valencia 2p2h; AR23 is SuSAv2 2p2h and shares its CCQE model with G18. B4 corrected; its Joseph line now asks for one further tune. |
| 3 | MAJOR | A16 calls joint power INHERENT | **Taken.** A16 is FIXABLE (null, power, recoil); the power ensemble is in its Joseph line. |
| 4 | MAJOR | Section D says V3's cost is not on record | **Taken.** `AMENDMENT-A-DRAFT-20261202.md:403-404`: about 77 node-h. Fixed in A3 and D; V3 removed from the searches list. |
| 5 | MAJOR | Base campaign adds 61.0 CPU node-h on top of B0's 386.0 GPU node-h, double counting the 2N held-out replicas | **Taken.** B0's 386.0 already includes 57.1 for 2N. The base is now 386.0 GPU node-h; CPU figures are cross-checks only and never added to GPU. |
| 6 | MAJOR | Data-side count 1,242 misreads RELEASE-TOTALS | **Taken.** 11 C_resp and 34 C_PL,5D unfolds (`release-finegrid-20261207/README.md:105-106`); the 6 model-spread unfolds are fake-data (B0 :83). Count 1,231; 161.7 GB at float32 (161.75 by my arithmetic, 32,849,103 × 4 B × 1,231). |
| 7 | MAJOR | A8 (and A10) PARTLY although the plan adds nothing | **Taken.** A8: FIXABLE (algorithm term) + INHERENT (which method is closer). A10: FIXABLE (response draws, recoil band) + INHERENT (one detector simulation). |
| 8 | MAJOR | A15 Belongs both → 5D | **Taken.** 5D (with the legacy 3D/4D). |
| 9 | MAJOR | Q16, Q18, sec2_datasets:105 uncovered | **Taken, adjusted.** Q16 added to A4. Q18 added to A5, but the 0.73–2.56 range is only in register Q18's quote of the 11-02 note; it is **not** at records_r06_limitations:73 on main, so the row says so. sec2_datasets:105 added to A17. |
| 10 | MAJOR | Joseph lines not single yes/no (A3, A14, A15, B2, C4, C5) | **Taken.** Each rewritten as one question matching one fix. B2 now applies the Hartlap factor to C_stat only (BRIEF-oi137 :168-170) and asks for per-binning simulated nulls plus condition numbers. |
| 11 | MINOR | Line numbers and wording | **Taken:** S1-REPORT :137; sec4_closure:54; sec5_xsec:64; KI 103 includes the 3D marginals (B14); C1 line now names the C-DRIFT tolerances; C2 :208-209; C6 names B0 §7's CFS-then-HPSS route (:239-240) and the float64 size; D :22-27. **Not taken:** A9's "GiBUU-like": the row cites `CATALOG.md:519`, which states it. |
| 12 | MINOR | Completeness and placement items; nonstandard "PARTLY FIXABLE" | **Taken:** Q06, Q12/KI 77, Q14, Q40, KI J36 in new row B24; Q24 and sec4_closure:15, 19 in B22; KI 26 (the inherited 1.17 E_avail scale) is in A11. B3's status harmonised to FIXABLE + INHERENT. Scope qualifiers kept as written for A11, A12, B9, B21 where the row already states both parts. |
