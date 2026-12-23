# Memory per T1 task, measured (22 December 2026)

> **Correction, 23 December 2026: the B0 figures below are wrong for T1, and so is the conclusion that R needs more than B0.** T1's pilot (job 63735228,
> `../fetch-pilot-20261223T052137Z/`) measured 43.0 to 43.4 GiB for three B0 stability rows, the same as for R stability on the same node, and ran out of
> memory. The table compares T1's and step (iii)'s R rows with T0's B0 rows, so it compares two programs, not two configurations. T1 runs every row, R or B0, inside
> step (iii)'s layer, which keeps extra tables and checks the binning; T0 has no such layer. fs4-readout, who wrote this file, missed that.
> **Use 44 GiB for every stability row and 29.3 for every other row** (the director, 2026-12-23). For B0 rows that are not stability rows the 29.3 is inferred until a
> second pilot measures it. The measured numbers below are right for the runs they name. The 26 nodes are not enough: it takes 38.

From `../fetch-main-20261222T104714Z/`: 225 GNU time records, 28 of them empty because those tasks were killed before a record was written.

| class | finished | highest peak | rows in the main chain |
|---|---|---|---|
| R stability | 0 in T1 (4 killed with a record); 20 jitters in step (iii) | **43.6 GiB** in step (iii); 33.7 GiB when T1's was killed | 32 |
| R, all others | 32 | 29.2 GiB | 59 |
| B0 stability | 51, in T0 | 15.8 GiB | 52 |
| B0, all others | 50, in T0 | 11.5 GiB | 59 |

**R stability, from step (iii).** T1 reuses 21 R stability rows that job 62950872 finished on a CPU node. Their GNU time records are committed in
`fix-study-20261209/step3/rerun/receipts/fetch-62950872/root/logs/tasks/`, and `step3.py` reads them. The 20 jitters peaked at 43.43 to 43.62 GiB and took
739 to 962 s; the base row peaked at 27.6 GiB. The first version of this file left them out and gave an estimate of 41 GiB instead.

**What follows**
- The configuration matters more than the row type: an R task needs 2 to 3 times a B0 task's memory. The shape rule's guess of 10 to 14 GiB for
  "other" rows holds for B0 only.
- With 8 R rows on a node, no mix of stability and other rows meets the rule 1.25 x (sum of peaks) <= 240 GiB. Even 8 R rows with no stability
  among them come to 292.
- **With R and B0 rows mixed on every node, the 202 main rows fit on 26 nodes,** 8 or fewer per node, under the same rule. At
  43.62 GiB for R stability that still holds with every peak 5% higher, or every B0 peak 20% higher. With every peak 10% higher it takes 27.

**Limits**
- Step (iii) ran R stability through its own entry script, not T1's, which adds capture and checks around the same unfold. T1's peak could differ
  a little. The two agree where they can be compared: 27.6 GiB for step (iii)'s R base row, 27.0 to 27.4 for T1's C3 and E_sig rows.
- The B0 peaks come from T0, which ran the same B0 configuration on the same inputs through T0's entry script. T1's own B0 rows had not started
  when the chain stopped.
- GNU time reports the largest single process of a task. Peaks on one node need not coincide, so the sum is an upper estimate of its load.
- **R stability's run time on a GPU node is an estimate, about 1,900 to 2,450 s** of the 2,700 s limit. On step (iii)'s CPU node a jitter took 1.7 times
  the A0 base row (median 874 s against 501 s; slowest 962 s). T0's B0 base row took 1,116 s on a GPU node, which gives 1,950 s, or 2,140 s for the slowest. R's cost over
  B0 may also be up to 14% higher on the GPU nodes (B rows: 1.51 there; base rows: 1.32 on the CPU node). The director's one-node pilot measures it.

`mem.py` makes `mem.tsv`; `pack4.py` counts the nodes; `step3.py` reads step (iii); `output.txt` is what they printed. The packing is a feasibility count, not the queue.
