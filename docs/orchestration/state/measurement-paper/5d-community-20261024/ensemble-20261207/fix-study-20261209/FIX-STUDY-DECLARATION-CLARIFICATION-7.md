# FIX-STUDY-DECLARATION, clarification 7: lanes, memory and smoke of the CPU-mode development runs

**By:** the tier3-design lane, the declaration's author, 2026-12-23, asked by the estimators lane. **For:** the development runs of C2 and C3′ on
GPU nodes in CPU mode. Written before any of them. It changes no estimator, setting, seed, criterion or price ceiling.
It permits no run: each NERSC job needs its own GO from the director.

## 1. Lanes and threads

- **The integration plan, section 2b, says:** "8 lanes × the thread count ≤ the node's cores." With the pinned 32 threads, that would be 256 on a
  node with 128 hardware threads. The same section, and amendment 2, section 6, take their price from T0's full run (job 63514793), which ran exactly that:
  8 lanes with 32 threads each.
- **The price's layout holds, not the sentence.** The default is 8 lanes with 32 threads each. Sharing hardware threads costs time. The number of
  threads in a fit is what the declaration pins, and it stays 32.
- **Every lane must be allowed to use at least 32 hardware threads.** OpenBLAS lowers its number of threads to the CPUs a process may use, although the environment
  still says 32, and the fit checks only the environment. So the node's step runs as T0's did: all of the node's CPUs, `--cpu-bind=none`. Each lane
  writes the number of CPUs it may use into its log before it starts. Fewer than 32 is a refusal.

## 2. Memory

- **The rule is erratum 7's:** 1.25 × the sum of the peaks on a node is at most 240 GiB, with at most 8 lanes.
- **The peak of each class is measured first,** by the smoke (section 3). Lanes take rows as they become free, so any rows can meet on a node.
  The number of lanes is therefore **the whole part of 192 GiB / the largest measured peak, at most 8:** 8 lanes up to 24 GiB, 6 up to 32 GiB, 4 up to 48 GiB.
  Above 48 GiB: STOP to the director.
- **C2 may well be near 24 GiB.** Measured on made-up events, a D = 256 fit adds 4.2 kB per event, about 13 GiB for 3.29 million events, on top of what the
  program already holds. D = 128 and 64 add about half and a quarter of that.
- **The full overlap test isn't covered** unless a smoke row takes it. If a later row runs out of memory, its product is missing, and a missing product stops the step.

## 3. The smoke

- **Its rows are rows of the first step (K1).** They run once, from the same `queue.tsv`, programs and commit as the others, and they count.
- **The code freeze starts with the smoke's first row:** from then on nothing merges into the candidate's programs until its last counted run.
- **Before all of K1 is complete, only this is read from the smoke:** exit code, peak memory, elapsed time, refusal record, and which overlap test was used.
  Nobody reads a cross section, a residual or a pull.
- **A row that stops at max_iter has its result:** the setting is ineligible, and the row doesn't run again.
- **A row cut off by the time or memory limit has no result.** It runs again unchanged, with the other rows.
- **If the smoke shows that a program must change,** none of its rows count. That goes to the director.
- **The other rows' price is checked before they are submitted.** From the smoke's times: the sum over all remaining rows of twice the time of their class, divided by
  the number of lanes. If that, with the smoke, is above 1.5 times amendment 2's price, it goes to the director first. For C2's K1 with B0 (200 rows) the
  limit is 1.5 × 200 × 0.037910 = 11.4 GPU node-hours. The jobs' time limits keep the charge below the same number.
