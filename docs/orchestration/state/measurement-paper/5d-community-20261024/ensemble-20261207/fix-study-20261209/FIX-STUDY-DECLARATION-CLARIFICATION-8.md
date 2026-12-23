# FIX-STUDY-DECLARATION, clarification 8: B0 in every development queue, and C4's development runs

**By:** the tier3-design lane, the declaration's author, 2026-12-23, asked by the estimators lane. **For:** the development runs of C3′ and C4.
It applies to `FIX-STUDY-DECLARATION-AMENDMENT-2.md` (sha256 `8c0ae1f50813bc739de84d8c50422a762cf4e3c7838aa34c60cb9e2ba21bfd0a`), sections 1, 2 and 6, and to clarification 7.
**Written before** any development run of C2, C3′ or C4. It changes no estimator, grid, seed, criterion or tie rule. It permits no run: each NERSC job needs its own GO from the director.

## 1. B0 runs again in each candidate's queue

- Amendment 2, section 6 prices B0's 20 K1 runs once. They are now part of each candidate's own K1: C2's, C3′'s and C4's. So each queue is complete in itself, and B0 runs on the same software as its candidate.
- **Added cost:** 0.76 GPU node-hours for each of C3′ and C4, and at most 1.52 more for each, if B0 also has to run on the K2 and K3 seeds (M2B-B0REF-1223). It is named in each GO form.
- **Each candidate is compared with one reference only:** B0's committed numbers if its own queue reproduces them, and otherwise its own queue's B0. The sets of B0 runs are never pooled, and no candidate's reference is chosen after a look at another's.
- **Reported, with no rule:** whether B0's 20 products hold the same numbers, bit for bit, in all queues.

## 2. C4's loss per epoch is recorded, as declared

- Amendment 2, section 1 asks for each architecture's training loss per epoch. `mlp_refine.py` doesn't return it and stays as it is (sha256 `12b0a529adf87232ad26d226b84c205ddc28dcd8c229bb7ea5ae14ae9ba32e3a`).
- **The way is the director's ruling C4-INSTALL-1222:** C4's development runner wraps `mlp_refine._minibatch_loss`. The wrapper returns the same tensor object. An epoch's value is the row-weighted mean of its minibatch losses. A test shows that the fit is the same bit for bit with and without the wrapper.
- The values go into a file of their own beside the product, never into the product. **Nobody reads them before all of C4's K1 is complete.** They decide nothing.

## 3. When a C4 setting is ineligible

As the director fixed in M2B-B0REF-1223 (c): a recorded refusal of the fit itself, "Non-finite minibatch loss encountered during training." or "Non-finite evaluation logits encountered." The setting is then ineligible, as a C2 or C3′ setting is that stops at max_iter. Any other missing result stops the readout.

## 4. The timing fit comes first

Amendment 2, section 2 asks for one timing fit of C4 (3 × 128, 20 epochs) before any development run. It reports seconds only, and the wrapper of section 2 is off. The smoke doesn't replace it, because its rows are development runs.

## 5. Clarification 7 holds for C4 too

- **Lanes, memory, smoke, reading rules and the code freeze** are clarification 7's.
- **Smoke rows of C4:** 3 × 128, 2 × 128, 3 × 32 and B0. In the price check, an architecture without a smoke row takes the time of the smallest smoke row that has at least as many layers and at least the same width: 2 × 32 that of 3 × 32, 2 × 64 that of 2 × 128, and 3 × 64 that of 3 × 128.
- **Smoke rows of C3′:** its three settings and B0.
- **Limits of the price check for K1 with B0,** 1.5 × rows × 0.037910: 4.5 GPU node-hours for C3′ (80 rows) and 8.0 for C4 (140 rows). If C4's timing fit leads to an amendment on epochs or batch size, that amendment sets C4's limit.
