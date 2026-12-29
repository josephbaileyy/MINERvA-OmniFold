# AMENDMENT 4 to DECLARATION LL5D-139 (DRAFT 1): joint tests of E_avail with q3 and E_avail with W

**By** coverage-139, 28 December 2026, at the director's decision of the same day, for the director's binding. `review` reads it first.
**It must be bound before anybody opens a product of the 205-bin test's large step** (3,900 new statistical replicas, job 64076189, submitted on 28 December at 15:00Z).
**Adds to** reading D of LL5D-139, `ll5d-139-20261222/AMENDMENT-1.md`, sha256 `d103fa07299a5a8d5ca8e1370d4ccce472ed1b60d457fffb395e8871e840ad94`. That reading gave the two pairs no joint test, because 50 statistical replicas can't support one. The new replicas can. **No unfolding is made for this.** Reading D's counts, targets, limits and verdicts stay as they are.

**CANNOT AUTHORIZE:** a run, a fetch or contact with NERSC; opening a file of the new replicas; a sentence in the note; a change to a number or an error bar.

## 0. What was known when this was written

- **The joint result of both pairs at 135 MeV,** from 2,000 replicas. The note prints it.
- **Both gradings of reading D at 139.57 MeV, with 50 replicas:** the bias, spread and count of every bin of the five spectra, and the joint counts of E_avail, q3 and W. The director and coverage-139 have seen them, and also the result of the program that explains the sixteen cells.
- **Nobody knows a joint count of a pair at 139.57 MeV.** It needs the new replicas, and no product of theirs has been opened except by the checks of the trial job, which print no value.
- **What limits the harm:** nothing below is chosen anew. Each definition, condition and limit is that of the 135 MeV test, HADRONIC-COV-135 (`hadronic-cov135-20261224/DECLARATION.md`, sha256 `94b1cd51ac2e412de8064158b7b6336905587da4794f1dfb2d61fadbd06bdb46`), with its Amendment 1 (sha256 `6c6726e9761c56aece2b55bec5129e2442fc783bea62798fe1e2696172ad01c4`), or was bound for 139.57 MeV before any pseudo-experiment existed. Section 3 names the source of each.

## 1. What is used

- **Pseudo-experiments:** the 300 per tune of LL5D-139, reading `all`, as they are.
- **The covariance, rebuilt at each tune** as in reading D: the flux universes and band universes with the missed events' own weights (the set that the note prints), the lateral part carried from data, the normalization and C_model. The fluctuation term is left out.
- **2,000 statistical replicas per tune** in place of 50: numbers 1 to 50 of the main run, and 51 to 2,000 of the 205-bin test. If one of the eight repeated replicas doesn't come back bit for bit, the old and new ones aren't mixed and the result is "not evaluated" until that is repaired, as in DECLARATION JOINT205-139, section 1.
- **Bins:** those that reading D tested, 34 of E_avail with q3 and 42 of E_avail with W.

## 2. The joint test

HADRONIC-COV-135's sections 2 and 3 with its Amendment 1, word for word in what they define:
- **When it is made:** all three conditions must hold, at both tunes. The replicas exceed the bins by at least 32; the correlation matrix has full rank (eigenvalues above 10⁻¹² of the largest); its smallest eigenvalue is at least 10⁻¹⁰ of the largest. If one fails, the joint test of that spectrum is "not evaluated". No bin is merged or dropped, and no pseudo-inverse is used.
- **The count:** the number of the 300 whose χ² over the spectrum's tested bins lies inside the 68.27% region. χ² uses the plain inverse of the rebuilt matrix, in units of each bin's σ. The boundary is the 68.27% quantile of a χ² distribution with as many degrees of freedom as tested bins, without a correction for the number of replicas.
- **The target:** the probability that the additive model of the uncertainties gives, from 2,000,000 random vectors, lowered by three Monte Carlo standard errors.

## 3. The rule

| what | value | source |
|---|---|---|
| limit for a joint test of a pair | 0.025 / 5, so 183 or fewer of 300 is "low" at a target of 68.27% | HADRONIC-COV-135, section 4 |
| chance to find a true 60% / 58% / 55% | 66% / 87% / 98% | the same |
| one low tune | makes the pair "low"; the tunes aren't averaged | the same |
| seeds of the targets | G18 4,850,340 and 4,850,350; AR23 4,850,440 and 4,850,450 | reading D, section 4 |
| seeds of the noise numbers | G18 4,850,940 and 4,850,950; AR23 4,851,040 and 4,851,050 | LL5D-139's Amendment 2, section 4 |

- **The divisor is 5, although only two tests are added,** because the 135 MeV test used it. Reading D's three joint tests keep their own limit, 0.025 / 3. If every tested uncertainty were right, the two added tests would raise the chance of a false "low" by at most 2 × 2 × 0.5% = 2%.
- **The noise of the replicas:** for each pair and tune the program also prints the chance that a right uncertainty is called "low", with and without the noise of 2,000 replicas, as in the 135 MeV test. No rule uses them.

## 4. Printed beside

**E_avail, q3 and W again, with 2,000 replicas.** Their joint counts stand beside the bound ones with 50, each with its target, its largest "low" count (at reading D's limit, 0.025 / 3), and the seeds of reading D.
- **The verdict stays the bound one, from 50 replicas.** If a joint test would come out differently with 2,000 at a tune, the output names it as a difference, and the note says so.
- **The single bins** of all five spectra are in the committed table with both covariances. Those with 2,000 replicas have no verdict.

## 5. Which facts the note may print

tier3-design words the sentences. HADRONIC-COV-135's table in section 5 applies to the two pairs, with reading D's bound result for the single bins. Its row "no joint test" applies if a condition fails.
- **The result is printed whichever way it comes out.** It then replaces, in what RULE-place-r5.md asks for in points 1, 2 and 4 (sha256 `ccabaf09f4f35b1cf9105c32c276fbe693ca5ea2e40c859e2a90dd1b26c37609`), the statement that the 139.57 MeV version has no such test. A "low" then stands where that rule puts a "low" of either version. <!-- absence-ok: this names the statement that the new test replaces -->
- **Until then** the note says that the pairs weren't tested jointly at 139.57 MeV, and why.
- **135 and 139.57 MeV can now differ in these tests too.** The row for that case applies: both side by side, and neither overrides the other.
- **With every statement:** two GENIE tunes, 139.57 MeV, 2,000 statistical replicas, without the fluctuation term; for each tune the count of 300, the target and the largest count that would be "low".
- "Low" is a statement about the tested uncertainty only. No outcome changes a central value, an error bar or a factor, and none is a reason to repeat the test with other seeds, bins or limits.

## 6. Controls, each a stop with nothing written

1. Every file is at its sha256, and the class verdicts of the main run, the repeated variations and the new replicas are PASS.
2. All eight repeated replicas equal the main run's, and the new ones are numbers 51 to 2,000 of each tune, once each, with the seeds that LL5D's rule gives them.
3. For every member: the union histogram adds up to its fine histogram, and each pair summed over one observable gives the single spectrum of the other, relative 10⁻¹².
4. **With 50 replicas, the same functions give back the second grading of reading D:** the count and σ of each of the 96 tested bins, and the joint counts of E_avail, q3 and W, at both tunes.
5. On made-up numbers with known shortfalls, the rules name the planted ones and no others, at the limits of both families.

## 7. Limits

- Reading D's section 6 holds, except for the number of replicas. With 2,000, each statistical error is uncertain by about 1.6% instead of 10%.
- The pairs share all their events with the other spectra, the muon bins and the sixteen cells. These results aren't independent of each other.
- The rules were fixed after both gradings with 50 replicas. So a reader should take this as a test whose method was set in advance at the other mass, not as a blind one.

## 8. Order

1. `review` reads this text, and the director binds it by its sha256.
2. coverage-139 writes the program and tests it on made-up files. Someone else reads it before the class check of the new replicas.
3. The class check, then one run of the program, at home. The numbers go to the director first.
