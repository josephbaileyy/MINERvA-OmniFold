# Memory per T1 task, measured (22 December 2026)

From `../fetch-main-20261222T104714Z/`: 225 GNU time records, 28 of them empty because those tasks were killed before a record was written.

| class | finished | highest peak | rows in the main chain |
|---|---|---|---|
| R stability | 0 (4 killed with a record) | **above 33.7 GiB**, the highest value when a task was killed | 32 |
| R, all others | 32 | 29.2 GiB | 59 |
| B0 stability | 51, in T0 | 15.8 GiB | 52 |
| B0, all others | 50, in T0 | 11.5 GiB | 59 |

**What follows**
- The configuration matters more than the row type: an R task needs 2 to 3 times a B0 task's memory. The shape rule's guess of 10 to 14 GiB for
  "other" rows holds for B0 only.
- With 8 R rows on a node, no mix of stability and other rows meets the rule 1.25 x (sum of peaks) <= 240 GiB. Even 8 R rows with no stability
  among them come to 292.
- **With R and B0 rows mixed on every node, the 202 main rows fit on 26 nodes,** 8 or fewer per node, under the same rule. That holds for an
  R stability peak of up to at least 54 GiB; at 58 it takes 27 nodes. At 42 it still holds with every B0 peak 20% higher, but not 30%.

**Limits**
- No R stability task has finished, so its true peak is not known. Scaling R's C3 peak by T0's ratio of stability to C3 gives about 41 GiB.
  That is an estimate.
- The B0 peaks come from T0, which ran the same B0 configuration on the same inputs through T0's entry script. T1's own B0 rows had not started
  when the chain stopped.
- GNU time reports the largest single process of a task. Peaks on one node need not coincide, so the sum is an upper estimate of its load.
- How long an R stability task takes is not known either: the four were killed after 7 to 8 minutes. The longest R task that finished took 1,856 s
  of the 2,700 s limit.

`mem.py` makes `mem.tsv`; `pack4.py` counts the nodes; `output.txt` is what both printed. The packing is a feasibility count, not the queue.
