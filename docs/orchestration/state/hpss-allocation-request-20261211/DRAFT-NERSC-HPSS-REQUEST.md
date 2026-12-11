<!-- DRAFT for the director's review. Joseph sends it (outside contact is his). Every number is traced in SOURCES.md. -->

**To:** NERSC Accounts and Allocations
**Subject:** HPSS allocation increase for user [NERSC username], project m3246

Hello,

I'm asking for my HPSS allocation in project m3246 to go from **512 GiB to 1,280 GiB (1.25 TiB)**.

**1. Current use.** On 11 December 2026, `hpssquota` showed 479.92 GiB of 512.00 GiB (93.7%). An archive of
24.03 GiB written that day was not yet in the accounting, so the real use is about **503.95 GiB (98.4%)**. The
history from our saved `hpssquota` prints:

| date (2026) | 25 Sep | 14 Oct | 2 Nov | 11 Nov | 25 Nov | 6 Dec | 11 Dec | 11 Dec, with that day's archive |
|---|---|---|---|---|---|---|---|---|
| GiB used of 512 | 300.20 | 350.90 | 449.25 | 460.23 | 461.27 | 464.00 | 479.92 | ≈ 503.95 |

**2. Why we are not deleting instead.** We reviewed the six largest archives (together about 507 GB of the
541 GB in use) one by one: what each preserves, what reads it, and whether another copy exists. All six are still
needed:
- They hold the products quoted in our publication, or the inputs our current analysis code reads.
- Three have no other recorded copy, and two more have their only other copy on purgeable scratch.
- One is the planned second copy of a data set that also lives on CFS.

The review found no deletion candidate among them. (In August 2026 we were over the allocation; use was back to
about 300 GiB by 21 August.)

**3. What the next three months need.** We are archiving the outputs of a planned set of re-analyses (per-event
weights and histograms for each unfolding). Each class of unfoldings is run twice: a **reproduction**, at the
definition of our published result, which must match the stored results exactly; and a **production**, at the
updated definition. Each class goes scratch → CFS → HPSS, and the first class's reproduction (24 GiB) is the
archive above. The sizes below come from that archive's measured file sizes and from our run records:

| item | reproduction (GiB) | production (GiB) |
|---|---|---|
| universe variations, 175 | archived (above) | 22.7 |
| central result, 1 unfolding | 1.3 | 1.3 |
| statistical replicas, 50 | 7.3 | 7.3 |
| seed variations, 80 | 11.0 | 11.0 |
| lateral variations, 10 | 12.6 | 12.6 |
| response variations, 11 | 13.8 | 13.8 |
| run-period splits, 34 | 8.7 | 8.7 |
| statistical replicas, 1,950 more (a decided addition; the largest item) | | 240.0 |
| re-runs of existing products, 10,211 (histograms and products) | 8.1 | |
| held-out tune histograms | 2.4 | |
| **sum** | | **≈ 382** |

Three items have no size on record yet: an added family of coverage toys, the number of reproducibility repeats per
class (the first class had 11 for 175), and the products of 4 model-spread unfolds.

**4. Request.** 503.95 GiB now + 382 GiB planned ≈ **886 GiB**. A 25% margin, for the three items above and the
accounting lag, gives ≈ 1,108 GiB. So I'm asking for **1,280 GiB (1.25 TiB)**.

Thank you,
[name]
