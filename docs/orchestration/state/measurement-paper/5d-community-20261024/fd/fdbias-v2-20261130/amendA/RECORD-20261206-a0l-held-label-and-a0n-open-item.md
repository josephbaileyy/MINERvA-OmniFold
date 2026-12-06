# RECORD 2026-12-06: A0-L's "HELD" is a fixed label whose 12-02 condition is met; FDBIAS's open item is A0-N

**Recorded** by limitation-resolver on the director's ruling of 2026-12-06 (message to limitation-resolver, on this
lane's proposal of the same day). Records only, 0 node-h. **It binds nothing and changes no code.**

## What the director ruled

1. **Memo items 1–2 are discharged** (`RETAINED-SET-MEMO-20261203.md` §3, items 1 and 2):
   - item 1, the adapters: DECISION-20261203-fdbias-adapters-bound (adapters (i) and (ii));
   - item 2, the closure_nuwro dispatch: DECISION-20261205-fdbias-package-v23-bound (adapter (iii)), and A0-L v2.3
     run-3 (record 6218bd06, merged by #1738), which classifies closure_nuwro as ADAPTER-III (pvl-ratio/1).
2. **A0-L's "HELD" is a fixed label.** `a0l/a0l.py:340` writes the verdict as a constant string. Its 12-02 condition,
   "HELD until the adapter package returns to the director" (`a0l/README.md:33-34`), is now met.
   - `a0l.py` is not edited: `adapters/fdbias_core.py` re-pins its bytes.
   - Retiring the label waits for the next package revision.
3. **FDBIAS's open item is A0-N**, not A0-L.
4. **The release waits for EAVAIL139's 139.57 products.** Legacy A0-N may proceed on its own. The bias-to-uncertainty
   conversion is therefore a v2 item until those products land.
5. **The A0-N package is to be drafted locally, at 0 node-h.**
   - For the bank's row identifiers, a committed row-id list or row-id hash is searched for first.
   - Failing that, the alignment read of the protected `bank_detector` goes only by cov2d's protected-path procedure,
     with cov2d's explicit design agreement before the read set is final.
   - Stat-only is not an option.

## The analysis the ruling rests on (the lane's proposal, verbatim below the line)

---

## 1. What binding a retained set means here

- The **retained set** is the set of build truths whose applied truth-weight vectors enter (b1) §3's all-11 same-law
  partition, and then the bulk that turns FDBIAS's bias block into an uncertainty.
- **It is already chosen, conditionally.**
  - DECISION-20261203-fdbias-retained-set-r1:18-24: "The retained set is R1: all 11 truths … as the conditional path
    through the bound amendment".
  - The same record, :25-30: feasibility is tested, not assumed. A0-N's agree-or-FAIL rule, (b1) §3's exact comparison
    and rev 2 §7's failure rule all still apply.
- **So "binding" now means recording the final set** after those tests. That is the memo's item 5
  (RETAINED-SET-MEMO-20261203.md:140-148): the signed all-11 partition, any exclusion record, the slot manifest, and
  the production A0-N replay. It is not a new choice.

## 2. What run-3 supports, by family

Source: `amendA/a0l/run-3/stdout.txt`, record 6218bd06, run at the bound bytes M = d96ebd6a.

| family | NATIVE | adapter route | count |
|---|---|---|---|
| GENIE | nominal, W2 | A7_mnvtune, A7_genie_mec, A7_genie_cv (II) | 5 |
| NuWro | W3 | W1 (I), A7_nuwro (II), closure_nuwro (III) | 4 |
| GiBUU | none: EMPTY-WITHOUT-ADAPTERS | stage0c_gibuu (I), A7_gibuu (II) | 2 |

- **All 11 have a bound route.**
  - Adapters (i) and (ii): DECISION-20261203-fdbias-adapters-bound.
  - Adapter (iii), with closure_nuwro's dispatch: DECISION-20261205-fdbias-package-v23-bound. Run-3 classifies
    closure_nuwro as ADAPTER-III (pvl-ratio/1).
- **Only R1 survives.** GiBUU exists only through adapters, so R4 (natives only) cannot complete, as the memo found.

## 3. What the 12-02 ruling said was missing, and whether run-3 supplies it

- **The ruling.** Option (b) was a message ruling; there is no DECISION file for it. It is recorded at
  `amendA/a0l/README.md:33-34` ("**A0-L binds no retained set.** Its verdict is HELD until the adapter package returns
  to the director") and at `amendA/a0l/a0l.py:21-22`.
  Search: option (b); option b; binds no retained set; HELD until the adapter package @ 7c947380
- **What was missing:** the adapter package. **That is now supplied.**
  - Adapters (i) and (ii) were bound on 12-03, and (iii) on 12-05 (v2.3).
  - Run-3 is the authorized A0-L re-run named in memo item 2 (RETAINED-SET-MEMO-20261203.md:130-131), and it gives closure_nuwro a
    supported schema route.
- **Why it still prints HELD.** `a0l.py:340` writes the verdict as a fixed string, not a computed one, so no run can
  print anything else.
  - The 12-02 condition is met, but the label cannot say so.
  - That is a wording defect, not missing evidence.
- **What run-3 does NOT supply: feasibility.** A0-L checks schema routes and opens no array. Whether each route yields
  a valid vector is A0-N's job (memo item 3), and then §3's.

## 4. The cheapest next step, local first

1. **A records-only note: 0 node-h, today.**
   - It records memo items 1–2 as discharged, citing the two bindings and run-3.
   - It records A0-L's HELD as a fixed label whose 12-02 condition is met, so that FDBIAS's open item reads "A0-N", not
     "A0-L HELD".
   - No change to `a0l.py`: fdbias_core re-pins its bytes, so an edit would ripple through the pins. The label can be
     retired at the next package revision, with that revision's receipts.
2. **Draft the A0-N package locally: 0 node-h to write.**
   - It covers Amendment A §7 (AMENDMENT-A-DRAFT-20261202.md:226-263): the truth-array-only key allow-list, the
     comparison rule, row alignment, ratio coverage, the no-draw path and the one paired draw.
   - Its read set: FD-F0's inventory (201 products) plus the four fine-ρ npz files (`amendA/adapters/README.md:181-190`).
     Each path is checked locally against the 36 protected paths and the atime files before anything else.
   - **Flag now:** row alignment needs "the bank's row identifiers". cov2d protects `s5p-20260926/bank_detector`, so if
     the bank is that path, it must be stat-only or come from a committed id list. That needs a ruling before the read
     set is final.
   - Its run is a NERSC read-only step under cov2d's ack and your GO. It is pre-release under rev 2 §7.
3. **Not on the local path:** the production references are 139.57 products (§7:262-263), which wait on EAVAIL139.
   EAVAIL139's P job 62727334 FAILED on 12-06 with four family STOPs. A0-N on legacy products can go ahead
   independently. The release, and so the bias-to-uncertainty conversion, cannot.

**Recommendation:** steps 1 and 2 now. Step 2's package comes to you by sha with the protected-path check done.
**Default:** step 1 only, with A0-N deferred until EAVAIL139's products exist.
