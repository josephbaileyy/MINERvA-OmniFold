# STEP4-T1-INTERFACE-SPEC.md, erratum 7: how T1's tasks are placed on nodes, and a one-node pilot

**STATUS: ACCEPTED** by the director on 2026-12-22, with the changes and rulings written in below. It binds at its merge.
**By** tier3-design, 2026-12-22. The memory measurements are fs4-readout's, who writes the queue and the pilot script.
The spec and its earlier errata are not edited. Errata 5 and 6 are described in
`t1-code/README.md`; erratum 6's own file is on PR #2458. This file changes erratum 3's budget (section 5) and the layout in
`t1-code/README.md:30`.
It authorizes no NERSC step.

`E` = `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207`; `S4` = `E/fix-study-20261209/step4`;
`MEM` = `E/fs4-t1-fleet-20261220/receipts/memory-20261222` (PR #2614, 744eef47).

## 1. Why

- **T1's first run job failed:** the queue put 8 R stability tasks on each of four nodes, and they ran out of memory after about 7 minutes.
- **The configuration drives the memory more than the row type.** fs4-readout measured it (`MEM/README.md`): B0 tasks that are not stability
  tasks need 11.5 GiB, and R ones up to 29.2.
- **R stability tasks have finished before, at 43.4–43.6 GiB.** T1's spec (`S4/STEP4-T1-INTERFACE-SPEC.md` §4) says that step (iii)'s E1 base
  and jitters 1–20 **are** (T1, R) stability products on the same input. Step (iii) recorded 24 finished jitter tasks at that peak
  (`E/fix-study-20261209/step3/`, GNU time). They ran on a CPU node under step (iii)'s own wrapper.
- **That peak should hold on GPU nodes.** The E1 base task peaked at 27.6 GiB on both node types (`S4/e-witness`, 28,982,088 KiB on the GPU
  node). T0's stability tasks needed far less, but those are B0 tasks, a different configuration.
- It also fits the failure: eight such tasks come to 349 GiB on a 251 GiB node, and they were killed at 30 to 34 GiB each, below that peak.

## 2. The rule

Four classes, each with a declared peak:

| class | declared peak (GiB) | measured | main-chain rows |
|---|---|---|---|
| R stability | **44** | 43.6, step (iii), 24 tasks; at least 33.7 in T1, killed | 32 |
| R, all others | **29.3** | 29.20, T1, 32 tasks | 59 |
| B0 stability | **15.9** | 15.81, T0, 51 tasks | 52 |
| B0, all others | **11.6** | 11.52, T0, 50 tasks | 59 |

On every node: **1.25 × the sum of its rows' declared peaks is at most 240 GiB** (a sum of at most 192), with **at most 8 rows, in one wave.**

- **44, not 42.** A design peak must not be below a measured one. It costs nothing: the node count is 26 either way.
- **The main chain fits on 26 nodes,** as now. That still holds at 44 with every other peak 10% higher, and for R stability up to at least 54.
- **Among 26-node layouts, take the one whose heaviest node is lightest.** fs4-readout's solver gives this one, whose nodes carry about 180 at most:

| nodes | R stability | R other | B0 stability | B0 other |
|---|---|---|---|---|
| 13 | 2 | 1 | 1 | 4 |
| 6 | 1 | 3 | 3 | 0 |
| 7 | 0 | 4 | 3 | 1 |

  That is exactly the 202 rows. The six nodes in the second line carry 7 rows, the others 8.
- **The fallback** (20 R stability rows) takes 4 per node, so 5 nodes in place of 3. It stays under its own later GO.

## 3. The queue change (bytes it touches)

- **`nd-unfolding/fs4_t1_queue.py`:**
  - the four peaks, the limit and the layout above are constants that cite their sources, so the generator needs no solver;
  - it assigns rows to places in a fixed order, so the same input gives the same files;
  - it **refuses, and writes nothing,** if a node breaks the rule, a job has more than 64 rows, or a row is missing or repeated.
- **`nd-unfolding/fs4_t1_queue.sha256`:** the new files.
- **Node counts:** the run jobs stay at 8, 8, 8 and 2. Only the fallback changes, from 3 to 5 (`S4/t1-code/README.md:30` and the chain plan).
- **Tests:** each refusal above; the 26 nodes and the four class totals; the same rows as before (202 main, 20 fallback), compared as sets.
- **Mutants:** drop the rule; drop the factor 1.25; give R rows the B0 peaks; put 8 R rows on a node; drop a row.
- **The run jobs' time limit becomes a setting of the runner** with exactly two allowed values, 0:45 (the default) and 1:00 (the director). It goes
  through the derivation table, with its own tests and mutants, and any other value is refused. 1:00 is used only if section 4 calls for it.
  The per-node cap is then 0.85 node-hours instead of 0.6, which leaves the same 240 s before the first task (fs4-readout).
- **Unchanged:** the rows and their commands, 8 lanes, prep's and the readout's time limits, and the gate.

## 4. The pilot, before the full submit

**Why it is needed.** Memory is well supported. **Time is not.** A run job of 0:45 has 2,400 s for its work, not 2,700, because the runner
keeps 300 s in reserve. Start-up is allowed 77 s, the longest measured (T0's smoke, job 62955291, with its
truth control). T1's own first run job took at least 31 s. So a task has about 2,320 s.

| how R stability is estimated on a full GPU node | s |
|---|---|
| T1's slowest R task, times T0's ratio of slowest stability to slowest B task (1,318 / 1,295) | about 1,890 |
| T1's slowest R task, times step (iii)'s ratio of jitter to base tasks: 1.12 by the medians (874 / 779), and up to 1.46 within one run (962 / 660) | about 2,080 to 2,700 |
| T1's slowest R C3 task, times T0's median ratio of stability to C3 | about 4,100 |

The last one is probably too high: most of T0's C3 tasks ran after the first wave, on a less busy node. The second spans the limit.

**What it runs**
- One GPU node, `gpu_regular`, **1:15**, 8 lanes, the same entry script, commands, thread count and environment as the run jobs. The longer limit
  lets a slow task finish, so that its time is known. The script ends any task still running at 4,200 s, which leaves time for the records.
- **One node file of the new queue, unchanged:** the first with 1 R stability, 3 R other and 3 B0 stability rows. All its rows are
  long, so its lanes stay busy the longest. It has 7 rows, so a node with 8 could run slightly slower; the 10% margin below allows for that.
  The choice is fixed here, before any measurement.
- **Its own small script,** as the prep probe was. The bound runner refuses a run job without its own finished prep, and it must not be loosened.
- **The rows' commands** are the node file's, with two paths changed: `--root` names the stopped root, where the prep sets and `members.json` are,
  and `--out` names the pilot's own directory. Nothing else in them changes, and a test compares them. The pilot writes nothing in the stopped root.
- **Prep sets,** read only. Every file is checked against its committed sha256 before any task starts, and a missing or different one stops the job:
  - the sets that T1's prep built, in the stopped root, against its `log-prep/SHA256SUMS`;
  - set S, which every stability row uses. T1 reuses step (iii)'s, in `/pscratch/sd/j/josephrb/pfbs-20261210/edges`: `INDEX.json` and the four E1 role
    files, against step (iii)'s committed SHA256SUMS.

  The records show no sign that these files are gone, but nobody has listed them since the run. If one is missing, the pilot needs its own prep, a new
  price and a new decision.

**What it records:** GNU time's peak memory, elapsed time and exit status per task; the start and end times; and the node's available memory
every 10 s, which shows the real load when peaks don't coincide. Nothing else is fetched.

**What happens to its products:** they are numerically the same results as rows of the full run, so
- they go to the pilot's own directory, and the job deletes that directory at its end and records that it did;
- nobody opens, hashes, compares or credits them, and the task logs are deleted unread with them;
- **one exception:** if a task fails, its log stays on NERSC, unopened, until the director rules. Its products are deleted like the others;
- the full run repeats those rows.

**What follows** (fixed before the measurement)

**The time t** is the pilot's longest task plus the 77 s for start-up, **times 1.016**. The factor is there because the pilot has one R stability task and the main
chain has 32. In step (iii)'s 24 jitter tasks the slowest took 976.0 s and the median 873.7 s, a ratio of 1.117. The director allows 1.10 of that
inside the limits below, and 1.117 / 1.10, rounded up, is 1.016.

| t | next step |
|---|---|
| up to **2,160 s** (90% of 2,400) | run jobs stay at 0:45. The full submit may be asked for |
| above 2,160 and up to **2,970 s** (90% of 3,300) | run jobs of **1:00**, and the ceiling becomes 38 (section 5). The runner's setting for it is in section 3 |
| above 2,970 s, a task that does not finish, or any failure | STOP to the director |

**Memory:** if a class peaks above its declared value, that value is raised to the measured one, rounded up, and the layout is made again. If that
needs more than 26 nodes: STOP to the director.

## 5. The director's rulings (2026-12-22)

1. **The pilot is not the study's "one rerun"** (`FIX-STUDY-DECLARATION.md:100`). It gives no reading. The fresh root is still that rerun.
2. **T1's GPU ceiling goes from 30 to 32 GPU node-hours.** This replaces the 30 in erratum 3, and it now covers the pilot too. It becomes **38** only if
   section 4 sends the run jobs to 1:00.

   | GPU node-hours, at the time limits | runs at 0:45 | runs at 1:00 |
   |---|---|---|
   | the stopped root, measured | 5.10 | 5.10 |
   | the pilot, one node at 1:15 | 1.25 | 1.25 |
   | the fresh root: prep 4.0, runs on 26 nodes, readout 0.5 | 24.0 | 30.5 |
   | **total** | **30.35** of 32 | **36.85** of 38 |

   - The fresh root's STEP_LEFT is the ceiling less what the stopped root and the pilot were charged.
   - The fallback (5 nodes: 3.75, or 5.0 at 1:00) is not covered by either ceiling. If it is needed, it comes to the director.
3. **Deleting the pilot's products unread is enough** to keep the study blind, with the exception for a failed task's log in section 4.

## 6. Order

1. This erratum is bound at its merge.
2. fs4-readout writes the queue change and the pilot script, with tests. I review both. The layout is due 2026-12-28T18:00Z.
3. The pilot, under its own GO and window, after version 2's work.
4. Section 4's table, then the full submit under its own GO, in a fresh root.
