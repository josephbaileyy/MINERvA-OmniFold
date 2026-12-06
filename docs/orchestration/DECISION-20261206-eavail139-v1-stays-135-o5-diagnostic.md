# DECISION 2026-12-06: EAVAIL139-V1 keeps 135 MeV throughout v1; O5 supplies only the definition check's number

**Signed** by the director, 2026-12-06. Joseph may veto it at any time. He was told the same day, with this as the
recommendation and the default.

**Builds on:**
- DECISION-20261130c, which makes this the director's;
- EAVAIL139-V1-DECLARATION.md r4 (`state/v2-20261130/eavail139/v1-declaration/`): §5's mixed-evidence rule, its row for
  `eav-cellmax` (:394), C-SIZE (:271-312) and §6 (:430);
- the 12-04 rule: if CP2 misses, v1 keeps 135 MeV for the affected results, with no new ruling;
- DECISION-20261205-eavail139-binding3-p-bound (CP1 and CP2).

## What happened

- **P (binding 3) FAILED.** Job 62727334 STOPped on four families after 555 s (receipt aac5fd68, #1756). The causes:
  - re1: the 3D omnifile has no `MC_npip`, because it predates eb3442655;
  - b5 and mp1: a shared helper's `[INFO]` line on the patch tool's stdout broke the driver's one-JSON parse;
  - cv: the equivalence unit's sentinel mask was on the wrong column.
  No result was accepted. A fixed P comes back as a new revision and cannot meet CP2 (2026-12-08T18:00Z).
- So 2e (MP-1, which feeds C_resp, CRESP-REPORT.md:171), 2f and 2h (5B, which feed C_PL,5D), 2g, RE-1 3D/4D and
  possibly order 3 stay at 135 MeV for v1.
- U-A (2a, 2c, 2c′; job 62732369) is running and may meet CP2.

## Ruling

1. **No amendment of the declaration. v1 keeps the 135 MeV subtraction throughout**, which is r5's fallback, as printed
   now.
   - Switching only the central values would leave the reported covariance mixing 139.57 and 135 terms. §5's
     mixed-evidence rule forbids that without an amendment, and a term-by-term disclosure across every covariance use
     is the kind of multi-clause wording this release should avoid.
   - The full switch goes to v2 or the combined deposit update, when 2e, 2f, 2h, RE-1 and order 3 can be rebuilt
     together.
   - JE's CP2-miss draft of r5 A–F (sha256 6369e497…) is kept for that.
2. **The definition check may use O5.** If all four gates below hold, the sec2:60 and appD:134 check sentences
   replace the first-order `eav-cellmax` with O5's value. The text is JE's draft, sha256 f199fa64…, and its wording
   still comes to the director.
   - **Gate 1:** C-SIZE's unfolded part PASSES (declaration :305-308).
   - **Gate 2:** O5 (2c′) is fetched and committed before the freeze instant.
   - **Gate 3, the denominator, recorded here.** Under this ruling no reported 139.57 covariance exists. So the
     printed `\fvval{eav-cellmax}` uses the PRINTED REPORTED (135 MeV) covariance: the same matrix the current value
     uses (`make_values_fived16.py:1195-1198`, the arm's `dp`; `fd_data_product_vf.json` 1a37b082). For v1 this
     supersedes the clause at declaration :311 ("uses the reported 139.57 covariance").
     - It is `max_c |f139_c − f135_c| / sqrt(C_cc)` over the 16 cells, ceiled to two decimals. f139 is O5, and f135
       is the printed central value.
     - It states a size and no verdict. No judgment word is attached.
   - **Gate 4:** the wording comes to the director (11-30c), and Joseph may veto.
   - If any gate fails, the current first-order sentence stays.
   - **The companion edit is required:** the history use at `records_r02_method.tex:82` switches to
     `\fvval{eav-cellmax-hist-135}`, frozen at the first-order value, as manifest rows 97 and 155 provide.
3. **Order 3** (A9 generator grids, the separate login binding) is unbound. ibu-chi owns it. A scoping note is due by
   2026-12-07T06:00Z, for v2 planning.
4. **The U1 amendment** (U-A connect f1802032, template c1a77f03, PR #1760) was reviewed CLEAN by the director and
   re-fenced CLEAR by cov2d. It is for future concurrency only. U-A ran on the bound f0b45816. It is bound when #1760
   merges, by a note on the U1 record.

## Order

U-A's fetch, then the cv read (ruling (a): only while U-A is PENDING, otherwise after its end), then C-SIZE on O5,
then JE's reduced binding (b) batch with the O5 sentence, if the gates hold.

Binding authorizes nothing by itself.

## Disclosure rule

cov2d's condition 3 applies.
