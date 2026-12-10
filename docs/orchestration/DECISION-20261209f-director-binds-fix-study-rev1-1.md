# DECISION 2026-12-09 (f): the estimator fix study, rev 1.1, is BOUND

Recorded by the compute-director, who decided it. Operational and design scope was delegated by Joseph on
2026-11-30 (c). Joseph's 2026-12-09 direction: "current estimator for now, but lets try and get the other results as
fast as possible ... lets try this and neural nets as a backup".

## The decision

1. **FIX-STUDY-DECLARATION.md rev 1.1 is bound** under the review cap. This binds
   `state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/FIX-STUDY-DECLARATION.md`:
   - sha256 `1ac714959105b9faca4d8d9f270648f3187bd1e5603ee3e9cd7cf175d754880f`;
   - as merged in PR #1928 (main 2b625755), head `000bbed484ebe742541b546bf346621be2395edf`, with hosted record-checks run
     48393603405 SUCCESS at that head.
2. **Review history.**
   - Read 1 (codex-school, gpt-6.2-sol high) found it NOT READY, with 7 BLOCKERS, 16 MAJORS and 3 MINORS. All 26
     were accepted and fixed in rev 1.
   - Delta read 2 found it NOT READY, with 6 BLOCKERS, 4 MAJORS and 2 MINORS. All were fixed in rev 1.1, and the
     dispositions are in `read-codex-school-2/DISPOSITIONS.txt`.
   - No third read, under the review cap.
3. **Residual rulings.**
   - **R1, G5's substituted operands: ACCEPTED, with a gate.**
     - G5 uses s5p's 183 committed per-functional data σ in place of s5e's 153. The receipt is
       `state/s5p/stage2/stage2_receipt.json`, sha256 `0daa7cd8…`.
     - The compute-director verified the counts (J 109, H2 32, EW 42) and the J median_absorption of 0.36941.
     - BEFORE any G5 trial, the lane commits a mapping table from each functional definition to its receipt key,
       with a test that it is one to one and complete over all 183.
     - If the table cannot be made, there is no G5 trial, and an amendment comes to the compute-director instead.
   - **R2, the price: ACCEPTED.**
     - The bound price covers the main path only: 9.99 CPU node-h (caps 13.4) and 14.42 GPU node-h at unit
       (17.66–18.37 at step elapsed).
     - The full production price is set at G7.
   - **R3, §1.4, §1.5, §3.4 and §3.5 were seen by no reader: ACCEPTED.**
     - The compute-director read the four sections at binding. Their failure modes read INVALID or PREMISE FAILED
       to the compute-director, which is the backstop.
     - One open item stays open, O3: the production LightGBM version must equal PILOT-FB's G3 test version, or G3's
       tests are re-run.
4. **Binding authorizes NO compute.** Each step, from (ii) on, needs its own GO from the compute-director, checked
   against the CPU and GPU node-hours actually left that day. The data edge-prep step (§3.4) needs its own GO.
5. **Production is unaffected.** Version 2's base estimator runs regardless (§1.6). A fix enters only as a later code
   version, under G7, on both definitions and every class, all or none.
