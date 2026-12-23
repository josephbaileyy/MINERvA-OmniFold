# Section 2's simulation numbers at 139.57 MeV

PRELIMINARY. Made by note-exec on 2026-12-23. Joseph asked for the numbers, and the director read and approved the program before its one run.

- **Program:** `nd-unfolding/pv-ladder/h2_counts_139.py`, sha256 `7a23e4131122d37f4c938343e5f97ebf0db699bfdebab5f102619e1a1f57d6bd`, at commit `129e511c7010455d94701d0b15a72514602d91f9`.
- **Output:** `sec2_counts_139.json`, sha256 `47adc862e787425e9866d29561cb94f254179f59826302a5f9223f11fdfd5157`. `run.txt` is what the run printed. The output was committed before anyone read it.
- **Input:** the 139.57 MeV event file, sha256 `3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f`. Six arrays were opened, all simulated. The 135 MeV event file stayed closed.
- **What it counts:** support of the 32 boxes, and bin purity and own signal kept ("stability") in the sixteen committed cells, by the rules of `h2_definition.py`. No box was merged. So this doesn't say
  whether the merge rule would give the same sixteen cells at 139.57 MeV.
  A later run shows that it does: `../sec2-merge139-20261223/`.
- **The control and its limit:** the 135 MeV scans in the repository are repeated first. They hold no migration between boxes. For the ten cells made of several boxes, the control therefore only checks that
  bin purity and own signal kept fit each other and the boxes. The six cells made of one box are repeated in full.

## Result

Each number in the first table prints the same in Section 2 as before. The section also prints the number of merges, which was not recounted.

| | 135 MeV | 139.57 MeV |
|---|---|---|
| supported boxes, of 32 | 27 | 27 |
| boxes not supported | 2, 6, 10, 14, 17 | 2, 6, 10, 14, 17 |
| cells with bin purity below 0.1 | none | none |
| bin purity, all sixteen cells | 0.27 to 0.85 | 0.27 to 0.85 |
| the four cells that keep least of their own signal | R02, R06, R10, R15 | R02, R06, R10, R15 |
| own signal kept in those four | 0.16 to 0.25 | 0.16 to 0.25 |
| own signal kept in the other twelve | 0.26 to 0.81 | 0.26 to 0.81 |

| cell | bin purity, 135 | bin purity, 139.57 | own signal kept, 135 | own signal kept, 139.57 |
|---|---|---|---|---|
| R00 | 0.7142 | 0.7156 | 0.8002 | 0.7997 |
| R01 | 0.7154 | 0.7154 | 0.7751 | 0.7751 |
| R02 | 0.3921 | 0.3889 | 0.1848 | 0.1854 |
| R03 | 0.2741 | 0.2735 | 0.2889 | 0.2892 |
| R04 | 0.8456 | 0.8467 | 0.8144 | 0.8140 |
| R05 | 0.4458 | 0.4458 | 0.6317 | 0.6317 |
| R06 | 0.4545 | 0.4502 | 0.1623 | 0.1629 |
| R07 | 0.3065 | 0.3058 | 0.2830 | 0.2833 |
| R08 | 0.5097 | 0.5116 | 0.6096 | 0.6090 |
| R09 | 0.7189 | 0.7189 | 0.6748 | 0.6748 |
| R10 | 0.3826 | 0.3806 | 0.2166 | 0.2171 |
| R11 | 0.3187 | 0.3184 | 0.2605 | 0.2608 |
| R12 | 0.5839 | 0.5856 | 0.6986 | 0.6980 |
| R13 | 0.3122 | 0.3122 | 0.4721 | 0.4721 |
| R14 | 0.7795 | 0.7795 | 0.7865 | 0.7865 |
| R15 | 0.4759 | 0.4734 | 0.2510 | 0.2515 |

- **Largest changes:** 0.0043 in bin purity (R06) and 0.0007 in own signal kept (R02).
- **No change in R01, R05, R09, R13, R14:** these cells cover the whole range of available energy, and the pion mass moves events only in that variable.
- **Closest calls:** R15 keeps 0.2515 and R11 0.2608, so which four cells are weakest depends on a difference of 0.0092. Box 17 is not supported: its expected reconstructed signal is 553 and its true weight 875, both below 1000.
- **Checks inside the run:** the reconstructed signal of every box equals the 135 MeV one, and so does the true weight summed over available energy.
