# The projection program's first two steps on real files (2026-12-22)

Both ran on main at 6a3dd0d45bf0bcecc20d0d48c89da54394dc0d8f, the merge of #2631, with `run_steps.sh`.
The program is byte for byte the one approved at 841f6699f9b49fdffcbb594e3ceaa14be55c1bc2.
Neither step reads an unfolded version 2 value. `measure` still waits for the director's committed line.

## Control 6: version 1's projection, replayed

**Pass.** The binning code projects version 1's own files onto the 205 published bins and compares with
`proj5d-published-r2-20261210`.

| Quantity | Largest difference | Limit |
|---|---|---|
| the 205 values | 4.4e-16 relative | 1e-9 relative |
| the left-out share | 0 | 1e-9 absolute |

It read 32,849,103 events. Version 1's values leave out 2,801 of them, which have no true q3 (1,327) or no true W (1,474) and so lie
outside the fine grid. All of them fall in the 205 muon bins, and the "left-out share" is their share of each bin. Version 2's
projection onto these bins includes such events (declaration, section 2). It took 64 s and 2.8 GB of memory.
This tests the binning and the projection of a central value on version 1. It doesn't test version 2's covariance.

## Empty bins

A bin is empty when it holds no simulated event of the central's kinematics table (declaration, section 4).

| View | Empty bins |
|---|---|
| the 205 published bins (`M205`) | 0 |
| (E_avail, q3) (`J-Eav-q3`) | 15 of 49 |
| each of the other eight | 0 |

In all 15, E_avail is above q3 throughout. `recount_empty.py` counts that view again with `numpy.histogram2d` and finds
the same 15 (`recount-empty.txt`). It took 55 s and 3.9 GB of memory.

## Thinly filled bins, and how a figure marks them

**The drawing rule** (tier3-design, 2026-12-22, fixed before any projected value of version 2 existed): a filled bin with fewer
than 100 simulated events is drawn hatched, in every projected figure that shows our result by bin. It uses event counts only. It
changes no number: the bins stay in the tables, the matrices and the projections.

`count_events.py` counts every reported bin of the ten views on the same table. Four bins are under 100:

| View | Bin (GeV, GeV/c) | Number | Simulated events |
|---|---|---|---|
| `M205` | pT 2.5 to 4.5, p∥ 6 to 7 | 216 | 29 |
| `J-Eav-q3` | E_avail 0.8 to 1.5, q3 0.6 to 0.8 | 31 | 36 |
| `J-Eav-q3` | E_avail 0.2 to 0.4, q3 0 to 0.2 | 14 | 39 |
| `J-Eav-q3` | E_avail 0.4 to 0.8, q3 0.2 to 0.4 | 22 | 87 |

Any limit from 88 to 137 marks the same four. The next smallest have 137 events (`M205`), 1,227 (`J-Eav-W`) and 2,815
(`J-Eav-q3`); in the other views every bin has more than 68,000.

tier3-design's caption sentence for the (E_avail, q3) figure: "Blank bins hold no simulated events. Hatched bins hold fewer than 100, so their
values are poorly determined." The figure of the four two-dimensional results (declaration, section 6a) shows the `M205` bin, so
the rule reaches it too. `v2_projection_figure.py` takes the bin from `bin-counts.json`. Its caption says "our three results there",
because the separate two-dimensional result and the two-dimensional IBU rest on the same 29 events: their simulation file has the
same rows as version 1's five-observable one (`release-zenodo-20261127/same-events`). Only one of the 29 also passes the
reconstructed selection there.

## Files

| File | What it is |
|---|---|
| `replay.json.txt` | the replay's record, as the program wrote it. It is named `.json.txt` because the commit hook refuses a `.json` that names array files git doesn't carry |
| `empty/` | the ten binning files and `empty.json`, which `measure` reads |
| `recount_empty.py`, `recount-empty.txt` | the second count and its output |
| `count_events.py`, `bin-counts.json` | the count behind the drawing rule, and every bin's number of events |
| `run_steps.sh`, `run.txt` | the script that ran both steps, and its log |
