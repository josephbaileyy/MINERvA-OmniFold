# Section 2's simulation numbers at 139.57 MeV

PRELIMINARY. Made by note-exec on 2026-12-23. Joseph asked for the numbers, and the director read and approved the program before its one run.

- **Program:** `nd-unfolding/pv-ladder/h2_counts_139.py`, sha256 `7a23e4131122d37f4c938343e5f97ebf0db699bfdebab5f102619e1a1f57d6bd`, at commit `129e511c7010455d94701d0b15a72514602d91f9`.
- **Output:** `sec2_counts_139.json`, sha256 `47adc862e787425e9866d29561cb94f254179f59826302a5f9223f11fdfd5157`. `run.txt` is what the run printed. The output was committed before anyone read it.
- **Input:** the 139.57 MeV event file, sha256 `3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f`. Six arrays were opened, all simulated. The 135 MeV event file stayed closed.
- **What it counts:** support of the 32 boxes, and bin purity and own signal kept ("stability") in the sixteen committed cells, by the rules of `h2_definition.py`. No box was merged. So this doesn't say
  whether the merge rule would give the same sixteen cells at 139.57 MeV.
- **The control and its limit:** the 135 MeV scans in the repository are repeated first. They hold no migration between boxes. For the ten cells made of several boxes, the control therefore only checks that
  bin purity and own signal kept fit each other and the boxes. The six cells made of one box are repeated in full.
