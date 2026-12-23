# STEP4-T1-INTERFACE-SPEC.md, erratum 8: two memory classes, 38 nodes, and a second one-node pilot

**STATUS: ACCEPTED** by the director on 2026-12-23. It binds at its merge.
**By** tier3-design, 2026-12-23, on the director's rulings of the same day. The measurements are fs4-readout's.
It changes erratum 7 (`STEP4-T1-INTERFACE-SPEC-ERRATUM-7.md`, sha256 `bf2932c2e63e61ea613acc81c0bf8bc0f98bbb9e250039089278c053d1d9fe51`)
where the two differ. The spec and its earlier errata are not edited. It authorizes no NERSC step.

`E`, `S4` and `MEM` as in erratum 7. `PILOT` = `E/fs4-t1-fleet-20261220/receipts/fetch-pilot-20261223T052137Z` (commit 491899ab6741dd836e30a717f0cede903f098816).

## 1. Why

**The pilot ran out of memory** (job 63735228, `PILOT/root/records/tasks.tsv`). Six tasks finished, one was killed:

| task | class | time (s) | peak (GiB) | declared in erratum 7 |
|---|---|---|---|---|
| `fs4_T1R_stability_j46` | R stability | 1000 | 43.32 | 44 |
| `fs4_T1B0_stability_j13` | B0 stability | 979 | 43.40 | 15.9 |
| `fs4_T1B0_stability_j14` | B0 stability | 932 | 43.42 | 15.9 |
| `fs4_T1B0_stability_j15` | B0 stability | killed after 282 | 42.97 when killed | 15.9 |
| `fs4_T1R_B_P1g`, `P2r`, `P3r` | R other | 916 to 994 | 28.93 to 28.98 | 29.3 |

The seven peaks add up to 260 GiB. The node had 231.5 GiB available at the start, and the lowest reading was 10.6, at the time of the kill.

**Erratum 7 was wrong about the cause.** It said that the configuration, R or B0, drives the memory. But its B0 peaks came from T0 and its R peaks from T1
and step (iii). So it compared two programs, not two configurations. fs4-readout's memory receipt drew that conclusion first (`MEM/README.md`), and
tier3-design took it over in erratum 7 without checking it.

**What the code says** (read by tier3-design at the commit above):
- T1 runs every row, B0 and R alike, inside step (iii)'s layer (`fs4_t1_entry.py`, `Layer.runner`). T0 has no such layer.
- That layer keeps extra copies of the training tables. At the first fit of each classifier it also writes LightGBM's bin table as text and reads it
  back (`fb_pilot_gates.g3a`, `parse_dump`).
- The largest of these tables has about 32.8 million rows: twice the 16.42 million simulated events of one half. On made-up tables of 1 and 2.5 million
  rows, `parse_dump` needed about 420 bytes per row. That is about 13 GiB for 32.8 million, for a short time.
- None of this looks at the configuration. R and B0 differ only in the background refinement: 400 trees with 31 leaves for R, the defaults for B0
  (`s5e_candidate.CANDIDATES`). `g3a` uses neither number.
- Jittered stability rows need more than the others because they hold the coordinates in double precision, and build the experiment more than once.

**Measured and inferred:**
- **Measured in T1:** R stability, B0 stability and R other. The two stability configurations agree within 0.1 GiB.
- **Inferred:** that B0 other needs as much as R other. The code and the agreement in stability support it. No T1 task has measured it.
- **Not measured:** which step causes the peak. The bin-table check is the likely one, from the code.

## 2. The classes and the rule

| class | declared peak (GiB) | highest measured | main-chain rows |
|---|---|---|---|
| stability, R and B0 | **44** | 43.62, step (iii), R; in T1 43.32 for R and 43.42 for B0 | 32 + 52 = 84 |
| all others, R and B0 | **29.3** | 29.20, T1, R; **B0: none in T1** | 59 + 59 = 118 |

**The rule stays:** on every node, 1.25 × the sum of the declared peaks is at most 240 GiB, with at most 8 rows, in one wave.

**The main chain needs 38 nodes,** the fewest that the rule allows:

| nodes | stability | others | 1.25 × sum (GiB) |
|---|---|---|---|
| 23 | 3 | 2 | 238.3 |
| 12 | 1 | 5 | 238.1 |
| 3 | 1 | 4 | 201.5 |

- That is exactly the 202 rows. tier3-design placed the real row list this way: no row is left over, and no node breaks the rule.
- 38 nodes are still enough with 44.4 for stability, or with 29.6 for the others. Above that it takes 39 or more.
- **Four run jobs** of 10, 10, 10 and 8 nodes, with 50, 50, 57 and 45 rows. Each stays under the limit of 64.
- **The fallback** stays at 5 nodes with 4 stability rows each, outside the ceiling and under its own later GO.

## 3. The second pilot

**What it is for:** it measures B0 other, the one class that is still inferred, on a node like most of the main chain's.

- **One GPU node,** `gpu_regular`, limit 1:15, 8 lanes. Entry script, thread count, environment and the end of tasks at 4,200 s are as in erratum 7.
- **Five rows, fixed here before any measurement:**
  - stability: `fs4_T1R_stability_j47`, `fs4_T1B0_stability_j16`, `fs4_T1B0_stability_j17`
  - B0 other: `fs4_T1B0_B_P3g`, `fs4_T1B0_B_W3`
- **Why these two:** closure rows peak highest among the others (R in T1: closures 28.8 to 29.2, E_sig 27.4, C3 27.0 to 27.3). Of the B0 closures, these two had
  the highest peaks in T0.
- **The commands** are those rows' lines in the new `run.tsv`, with the two paths changed as in erratum 7. A test compares them.
- **Unchanged from erratum 7, section 4:** the checks of the prep sets, what is recorded, and what happens to the products and logs. The full run repeats these rows.
- **Like the first pilot, it is not the study's "one rerun",** and it gives no reading.

## 4. What follows from it

**Memory:** no class enters the main run without a peak measured in a T1 run. If any task peaks above its declared value, or fails, or doesn't finish:
**STOP to the director.** This replaces erratum 7's rule that raises the value and makes the layout again.

**Time:** t = (the longest finished task of both pilots + 77 s) × 1.016, as in erratum 7. The first pilot alone gives (999.84 + 77) × 1.016 = 1,094 s.

| t | next step |
|---|---|
| up to 2,160 s | run jobs of 0:45. The full submit may be asked for |
| above 2,160 s | **STOP to the director** |

- **Why the second line changed:** erratum 7 sent such a t to jobs of 1:00 with a ceiling of 38. On 38 nodes that comes to 49.14 node-hours, more than any
  ceiling set so far.
- **It is not expected.** T1's slowest finished task so far took 1,856 s, on a node with eight R rows. That would give t = 1,964 s.

## 5. Cost

**The ceiling is 40 GPU node-hours, with run jobs of 0:45.** It replaces 32, and erratum 7's 38 for 1:00.

| GPU node-hours, at the time limits | |
|---|---|
| the stopped root, measured | 5.10 |
| the first pilot, measured | 0.29 |
| the second pilot, one node at 1:15 | 1.25 |
| the fresh root: prep 4.0, runs on 38 nodes 28.5, readout 0.5 | 33.0 |
| **total** | **39.64** of 40 |

The fresh root's STEP_LEFT is 40 less what the stopped root and the two pilots were charged.

## 6. What changes in the code

- **`fs4_t1_queue.py`:** the two classes with their peaks, the layout of section 2, and at most 10 nodes in a run job. Its refusals stay.
- **`fs4_t1_queue.sha256`:** the new files.
- **The pilot's program and script:** the five rows, the two classes, the time from both pilots, and the two STOPs of section 4.
- **The runner:** nothing in its rules. Where a comment or a check names 8 nodes for a run job, it becomes 10.
- **`login_t1.sh`:** it has the run jobs' sizes and caps written in. They become 10, 10, 10 and 8 nodes, with caps of 6.0, 6.0, 6.0 and 4.8 node-hours
  (0.6 per node, as now).
- **`connect_fs4_t1.sh`:** it accepts a ceiling of 40 with run jobs of 0:45, and nothing else. Before the full submit it requires the second pilot's receipt.
- **New folders at NERSC** for the second pilot and for the new deploy, because the first ones still exist. The old deploy's 3,695 files count towards the
  file quota until its clean-up has a GO of its own. Nothing is deleted under this erratum.
- **Before any submit:** cov2d's check of the changed scripts, and a new GO form.
- **Tests:** each refusal; the 38 nodes and both class totals; the same rows as before (202 main, 20 fallback), compared as sets; the pilot's five rows and their
  commands; a peak above its declared value; t just below and just above 2,160 s;
  the login script's sizes and caps against the queue's jobs; the launcher's refusal of 32, 38 and 1:00.
- **Mutants:** erratum 7's, with B0 rows back at their T0 peaks in place of "give R rows the B0 peaks".

**Unchanged:** the rows, commands, inputs and seeds, the 8 lanes, the limits of prep and readout, the gate, and the readout.

## 7. Order

1. The first pilot's records (491899ab) are merged. fs4-readout reads this text; the director's word; it binds at its merge.
2. The code change with its tests, read by tier3-design.
3. The second pilot, under its own GO and window.
4. Section 4, then the full submit under its own GO, in a fresh root.
