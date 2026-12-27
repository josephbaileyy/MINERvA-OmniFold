# The joint muon test at 135 MeV: the run of 27 December 2026 (PRELIMINARY, simulation only)

**What ran:** the test planned in `PLAN.md`, sha256 `cea8f5ebdb85a5886ad15f7b448fd1a4df18d7b4aa20dfc59cd64c43abb1be56` (kept outside this repository, bound by the director before the run). It ran once, on 27 December 2026, with the program `nd-unfolding/v2_muon_joint_run.py` at commit `cb6dbec5af21381c07b686e1c6a8c48ae8c2022f`.
**What went in:** 300 pseudo-experiments for each of two GENIE tunes, made and unfolded earlier with the 135 MeV version of the analysis. No measured cross section is in these files, and nothing was unfolded for this test.
**CANNOT AUTHORIZE:** a change to an uncertainty, a factor or a rule, a sentence in the note, a release.

| File | What it holds | sha256 |
|---|---|---|
| `readout.json` | the readout of the plan's parts A, B and C | `e91d3356ea96fbfbd6d11a6c630cf48fe4b1479f918a34ced7b660d41d3302b1` |
| `bins.tsv` | one row per tune and bin | `e3f5758082fc77271c9df2b5d726f12d7dbd66e3ea0c8916be794a9c899746f4` |
| `directions.tsv` | one row per tune and direction | `c29410ae9917e1ded5e7e2c8c87e9b1e38429ef3ce648d11c8d16853e57c4dc1` |
| `stdout.txt` | what the program printed | `068a636be40196ca35c963abfd0a2d4561157f5413c777fd4773dec732cdd21b` |
| `controls.json`, not here (1,849,906 bytes, mostly checksums) | the program's controls | `565b50dabc299393c9977282a04471248123fc725a2c7f3973878d30fa092b70` |

The first four are the program's own files, byte for byte.

## What the test does not show
- What causes a shift.
- How the method would do for a truth that is not one of the two GENIE tunes.
- Anything about the 139.57 MeV version. For part B, the detector-response and run-period terms are version 2's (139.57 MeV), because the 135 MeV version has none in these bins.
- In part B, a passing count is weak evidence: the pseudo-experiments don't vary the response or the run periods, and the scaling was measured on these same pseudo-experiments.
- In part C, only how the scaling is shared inside a cell is tested. In the sixteen cells, the scatter and the scaled uncertainty agree by construction.
