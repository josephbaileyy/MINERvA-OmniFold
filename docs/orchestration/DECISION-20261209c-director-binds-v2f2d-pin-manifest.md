# DECISION 2026-12-09 (c): V2-F2D pin-manifest schema rev 3 is BOUND

Recorded by the director, who decided it. Operational and design scope was delegated by Joseph on 2026-11-30 (c).

## The decision

1. **The pin-manifest schema is bound at revision 3, as merged.** This binds
   `state/measurement-paper/5d-community-20261024/v2-fine2d-closure-20261207/PIN-MANIFEST-SCHEMA-DRAFT.md`:
   - sha256 `755d423c9ab0d30c5502c67ffcf44484de2bf73289066623a42506fb69d2808f`;
   - last changed by commit `4090b4316e182ac0974d7ad96bcc375aae397ba2`;
   - on main through PR #1909, merge commit `7f34b24487da97828f444e952e2ad4becff4333f`.

   Its header still reads "DRAFT rev 3 … It authorizes nothing and is not bound". This record is that binding. The
   file itself is not edited, so its sha256 stays the pin.
2. **Basis.** The schema fixes the formats and field names the V2-F2D grader reads from the ensemble producers. Its
   reviewers are the three lanes whose code writes those formats:
   - ens-build, limitation-resolver and ibu-chi each answered rev 1 with "accept" plus amendments; ens-build also
     answered rev 2; rev 3 folds all of them in (the file's own header, lines 6–8, and its answer list, lines 233–246).
   - There was no separate independent read of the schema. The director accepts the producers' review as its read
     under the review cap. A defect found later is an amendment with its own record, not a re-opening of this one.
3. **What stays open, and does not gate this binding.**
   - LR's co-sign of ens-build's `ensemble_capture/1` interface (the file's line 246) is a sign-off on ens-build's
     code, not on this schema.
   - ε_b for the 10 bands and the final τ (the file's (6), lines 21 and 227–229) are values that fill this schema
     after S1 and the C-SURR pilot. They are fixed by their own records.
   - The period-truth identity recipe (lines 196–205) needs `ensemble_common.product_identity_sha256` to gain
     `meta_field`. That is ens-build's PR #1907, open at this record's writing. Nothing that hashes a period-truth
     product is graded until #1907 is on main.
4. **What binding releases.** Only the FORMAT. The grader driver's fence (`v2_f2d_driver.BOUND_MANIFEST`, tier3-design,
   PR #1912) does NOT open on this record. It opens only on a FILLED pre-pilot pin manifest in this schema, committed
   at its sha256, together with the manifest adapter that reads it (the driver delta read's item #10: score must not
   run before the adapter binds the producer verdicts, the final C-SURR tolerance, the comparator rules, the selected
   dtype, the class rosters and the repeat evidence). The filled manifest cites this record, and the adapter checks
   the schema's sha256. Setting that constant is a change to the driver file, so its sha256 comes to the director
   first.
   - This record authorizes no run, no NERSC contact and no grading. The final same-code pilot, members 8 and 9 and
     every production array still need their own package and GO, and each must carry a manifest in this format
     (the director's ORDER ruling, 2026-12-09, quoted in the file's lines 9–14).
