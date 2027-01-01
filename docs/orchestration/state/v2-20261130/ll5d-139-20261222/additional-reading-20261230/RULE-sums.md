# ADDITIONAL READING, second page: sums of bins and shares (draft 5)

**By** limitation-resolver, 30 December 2026, at the director's decision of 29 December 2026, 09:34Z, and with the 30 muon shares and the 30 muon cross sections that the director added on 30 December, for the director's binding. `review` reads it first; ops-director or science gives the second yes, whoever knows none of these results.
**It must be bound before anybody opens a product of the 205-bin test's new replicas.** The rule for the five spectra (below: the main rule) doesn't wait for it.

**Purpose.** Secs. 5.1 and 5.2 quote sums of bins and shares of the total. No bound test covers these sums and shares. This page counts how often three error bars cover the truth for these numbers, in the same 300 pseudo-experiments per tune. No new unfolding.

**No verdict:** no limit, no "low" and no "pass". It changes no bound verdict, no number, no error bar and no factor.

**The main rule holds here unchanged:** who knew what (section 0), the three readings (section 1), the five choices (section 2), the chances (section 3), the use of the numbers (section 4), the limits (section 6), and what happens after a stop (section 7). For the muon shares, one thing is worth repeating from its section 0: the author knows the results of the 135 MeV tests, those of the muon bins included, and no coverage result at 139.57 MeV. This page says only what is added or different. <!-- absence-ok: this says what the author knew, not that a result does not exist -->

**CANNOT AUTHORIZE:** a run, a fetch or contact with NERSC; opening a file; a sentence in the note.

## 1. The entries

86, by name and edges in `entries-86.json`, sha256 `003469ecc9f06253b451feafb0937becdabfa5981f1c68f6e4630650b6abf9c4`. Source: the cross sections B5 and B6 were named by director-note on 30 December, everything else by its `LIST.md`, sha256 `fd5bbf216d4026c9ddb307325c3577b85e9d655742430c3b937b92b3ecf95e12`. Energies in GeV, momenta and q3 in GeV/c.

| entries | what | kind |
|---|---|---|
| A1 | E_avail < 0.4 and q3 from 0.4 to 1.2 | share |
| A2 | E_avail >= 1.5 and W >= 1.8 | share |
| A3, A4, A5 | every bin of E_avail (7), q3 (7) and W (6) | 20 shares |
| B1 | the total in the 205 reported muon bins | sum |
| B2 | E_avail < 0.4 | sum |
| B3 | E_avail < 0.4, q3 from 0.4 to 0.6, p_par < 20 | sum |
| B4 | E_avail < 0.4, q3 from 0.6 to 1.2, p_par < 20 | sum |
| C1, C2 | every bin of p_T (14) and p_par (16) | 30 shares |
| B5, B6 | the same bins of p_T (14) and p_par (16), not divided | 30 sums |

- **Edges:** `entries-86.json` gives every limit as [from, to]. The lower edge is included, the upper one isn't. 100 is the last edge of the grid in E_avail, q3 and W and stands for no upper limit. An axis that isn't named has no limit.
- **All 20 bins of A3 to A5 are counted, so that nobody picks,** though the note names only four of them. **The same holds for all 30 of C1 and C2,** of which the note quotes three, and for all 30 of B5 and B6.
- **No entry is added, dropped or changed** after this page is bound.
- Every sum must be positive on data and at both tunes. If one isn't, the program stops.

## 2. How a share is treated

A share is R = S / N, with N the total of the same spectrum. For A1 to A5, N is the sum over the whole grid, all muon bins included. For C1 and C2, N is B1, the total in the 205 reported muon bins, because our muon spectra hold only those. **N varies too:**
- **Covariance:** S and N each count as one bin. Every term is formed for the two of them, with X / F taken for S and for N. Both ratios are printed. Then J C J^T, with J = (1/N, -S/N^2) at the tune's noise-free result.
- **Error of a pseudo-experiment:** the unfolded S / N less the true S / N. This is the real ratio, not the first order.
- **Expected counts:** the drawn errors of S and N times J, against the share's sigma.

**Limit:** the error bar and the expected counts are first order in the errors, and the counted errors aren't. The larger the errors of S and N, the more this can matter. The output doesn't separate it from other causes.

## 3. What is different in the output

- **No bound target exists for these entries.** So reading (1) uses the expected share from its own draws, less three standard errors for the low chance, like the other two.
- **No joint count.** Shares of one spectrum add up to 1, so their errors depend on each other.
- **The share inside the sixteen regions** is printed for S, and for a share also for N, because the scaling acts on both.
- **The lowest count** of the 20 bins of A3 to A5 is printed for each tune and reading, with every bin that has it. For C1, C2, B5 and B6, each set by itself, it is taken from the committed table in the same way: the lowest covered count and every bin that has it.
- **Seeds:** `seeds-sums.json`, sha256 `e4a6e95f5bf1cc4fffbd9615d56303e5a84bd4767cff0a7be2135ab197284f7d`, two for each tune, none used before and none of the main rule's.

## 4. Muon bins that aren't reported

19 of the 224 muon bins aren't reported.

- **B1, B5, B6, C1 and C2 leave them out,** in S and in N, as our muon spectra do. In a p_T or p_par bin that has unreported muon bins, S is the sum of the reported ones only.
- **A1 to A5 and B2 to B4 include them,** in S and in N, as the five hadronic spectra do.

For each tune the program records one yes or no for the unfolded results and one for the truths. **"Yes" (empty)** means that every grid cell in these 19 bins is exactly zero in all 300 pseudo-experiments. A "no" in either of the two counts as "no", **and a "no" at one tune holds for both.**

**What a "no" means, fixed now:**
- Every count stays as it is, and nothing is taken out or calculated again. The unfolded result and the truth are summed over the same cells, so they are compared like with like.
- Every statement about A1 to A5 and B2 to B4 then says: "The sum includes muon bins that aren't reported."
- The count isn't used for a sum that is restricted to the reported bins. For such a sum the note says that it wasn't tested.
- B1, B5, B6, C1 and C2 aren't affected.

## 5. How the numbers may be used, in addition

- **Wherever a result for A1, A2 or one of the four named bins appears** (E_avail 0.4 to 0.8, q3 0.8 to 1.2, W 1.4 to 1.8, W above 3): "These bins were chosen after our result on data was known."
- **A statement about A3 to A5 is about all 20 bins** and gives the bin with the lowest count at each tune and in each reading, with its expected count and all ties. A named bin may be quoted beside it, not in its place. **The same holds for each of the four muon sets by itself:** C1 (14 bins), C2 (16), B5 (14) and B6 (16).
- **Beside every result for C1 or C2:** "Three of these 30 shares were quoted after our result on data was known."
- **Bound verdicts on muon bins stand.** The bound muon tests count the 205 single bins. This reading stands beside them and takes nothing back.
- **From the main rule, here too:** each count is compared with its own printed expected count, with the same three meanings; counts can't fall as the error bars widen, so a rise alone says nothing; and the same sentence says who knew what.
- **Chances hold for one count at a time.** Each reading has 86 entries at two tunes. If everything were right, on average about 4 of these 172 counts would still have a chance of 2.5% or less of being this low. It can easily be more, because the entries share their events.
- **Events without a defined true q3 or W are missing from every entry,** in the result and in the truth alike, because they are in none of the histograms. In the total they are about 1 in 10,000.
- **In some muon bins they are many more.** The bound muon test at 135 MeV names seven of the 205 bins in which they carry more than 1%, up to 28%: p_T below 0.075 with p_par above 10, and p_T from 0.075 to 0.15 with p_par above 15. So every statement that names one of the two lowest p_T bins or one of the four p_par bins above 10, in C1, C2, B5 or B6, also says: "The test doesn't cover the events without a defined q3 or W, which this bin's cross section includes."
- **B3 and B4 use our definition of E_avail.** It differs slightly from the one in arXiv:2110.13372, so the count is about our sum only.
- **A count for a sum says nothing about its single bins,** and the reverse. It isn't carried over to another sum.

## 6. Controls, each a stop with nothing written

Controls 2 to 5 of the main rule. In addition:
- **The covariance in the second step is the one from the first,** and the program, the entries and the seeds are the same.
- **On made-up files, planted errors are found.** Among them: N held fixed; the wrong sign in J; X / F of S used for N; the first-order error in place of the real ratio.

There is no control 1: no bound reading of these sums exists to compare with.

## 7. Order

1. `review`, the second yes, and binding by sha256. The page goes to main unchanged.
2. The program is `sums139.py` (#3117), with the changes that review asked for (REVIEW-3115.md) and review's word on them, merged. **The merge commit and the program's sha256 stand in a line of the director before the result of the pairs is opened.** The reading is then run whatever that result is, and whatever the main reading shows. If it isn't run, that and the reason are committed. Repairs are listed as in the main rule.
3. `prepare`, then one `read`, as in the main rule. It may run before or after the main reading, because it uses none of its files.
4. The sha256 and size of the output are committed before anyone reads it. The director opens it first, and the output itself is committed after that.

**If this page isn't bound in time,** the main reading and the joint test of the pairs go ahead without it. A later rule for these sums then says what was known when it was written.
