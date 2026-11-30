# DECISION 2026-11-30 (b) — Joseph: start every v2 item in the ~2-week window; use the GPU and Delta allocations freely

**Recorded by** the director.

**Context.** Ben will not finish a top-to-bottom read by 12-01. Joseph lists the title on his CV ("mature draft
available upon request") and aims for arXiv in about 2 weeks; relayed by rewrite-helper, 2026-11-30. The m3246 CPU
balance was 142.5 node-h (iris, 2026-11-30T05:33:09Z; receipt #1525), drained mostly by other project users. m3246_g had
23,390 left. Joseph has a Delta (NCSA) allocation that no lane has used yet.

The director asked which v2 items to start first: the 16-cell bias term, the 2D bias block (COVFIX), IBU-10 joint
coverage (IBUCOV-F) and E_avail at 139.57 MeV. Joseph's answer, verbatim:

> ideally everything if possible, note we have delta and gpu hours and you have permission to use as much as possible

## What is decided

1. **Every v2 item starts now, in parallel.** Each lane follows the usual path: declaration, code, read, mutants,
   binding, then a GO per connect. The list is the v2 list (`DECISION-20261130-joseph-eavail-139-for-v2.md`, the
   fdbias-v2 plan, COVFIX, IBUCOV-F and the PTMC replicas).
2. **Compute: m3246_g GPU hours, and Delta once access exists, may be used as needed.** This replaces the
   "campaign above half the balance goes to Joseph" rule for GPU and Delta spending under this decision. These rules
   still hold:
   - every move from CPU to GPU or Delta needs a reproduction test (the same bytes on both, or a tolerance stated in
     the binding) before bulk use, as in the 11-24 rule;
   - every binding names its account, QOS and cap;
   - the m3246 CPU balance is kept for small bound jobs.
3. **Delta needs access details from Joseph** (account, allocation, login and storage) before any lane plans work
   there.
4. **The v1 / v2 scope for the arXiv version is not decided here.** Any v2 result that lands before posting goes to
   Joseph for a v1-inclusion decision. That includes the deposit README's "do not yet include an unfolding-bias term"
   sentence. The deposit is not published until that decision is made.
