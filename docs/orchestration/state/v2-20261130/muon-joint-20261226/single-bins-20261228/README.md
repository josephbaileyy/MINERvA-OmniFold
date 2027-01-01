# How many single muon bins fall short with the scaled uncertainty: the run of 28 December 2026 (PRELIMINARY, simulation only)

**Recalculated:** by fs4-readout on 30 December 2026, with a program of its own, written down before it had seen these numbers. The two agree within tolerances fixed before its run. Its output has sha256 `accfeb2e71363aa6fb3a4757d9eb15d1abcf0e01be3345222c7686f222ffd15c`.
**What the two calculations share:** the same input files, and the way the three added terms are formed; fs4-readout knew `v2_muon_joint.py`, which holds that arithmetic. A mistake in either would be in both.

**What ran:** V2-COVCMP's rule (b), word for word, with a larger covariance: the scaling, the detector response and the run periods are added. The rule is `RULE.md`, sha256 `299b5b4b70381187cc922ccbf60ad156a63c372f838ca10a5eb7eb10cbabffd6` (kept outside this repository), bound by the director before the count existed. It ran once, on 28 December 2026, 15:36:38Z to 15:39:26Z, exit code 0, with `nd-unfolding/v2_muon_single.py` (`c584a263db4d4664f4e173241c25755fd48777f67c078b89f39325589ba0eb8a`) at commit `b6956bcf0bdde5e26b04728e426a4125bf09c76e`.
**What went in:** 300 pseudo-experiments for each of two GENIE tunes (G18, AR23), made and unfolded earlier with the 135 MeV version of the analysis. No measured cross section is in these files, and nothing was unfolded for this test.
**CANNOT AUTHORIZE:** a change to an uncertainty, a factor or a rule, a sentence in the note, a release.

## Result

| | bins that fall short, of 198 judged | which (p_T row, p∥ column, counted from 0) |
|---|---|---|
| with the scaling, the response and the run periods | **0** | none |
| without these three terms | 2 | cell 56 (3, 8) and cell 223 (13, 15) |

**The bin closest to the limit is cell 223, p_T row 13, p∥ column 15, at G18:**

| | |
|---|---|
| covered | 172 of 300 |
| target that the rule uses | 67.23% |
| chance of so few or fewer | 0.000214 |
| limit | 0.000126 (0.025 / 198) |
| low from | 170 of 300, so **two fewer covered pseudo-experiments would have made it low** |
| without the three terms | 165 of 300, chance 0.0000085: low |
| at AR23 | 184 of 300, chance 0.024 |

- **It depends on the target.** The rule uses the coverage that the additive model gives for this bin, 67.23%, and that was fixed beforehand. Measured against 68.27%, low would be 174 or fewer, and 172 would be low.
- The other bin that was low before, cell 56 at AR23, goes from 169 to 195 of 300 (chance 0.14).
- **Bins that the rule doesn't judge:** seven bins at low p_T are counted but not judged. Two of them would be below the limit with the three terms too: cell 29 (1, 13), with 170 at G18 and 165 at AR23, and cell 30 (1, 14), with 170 at AR23.

## What the test does not show
- **It is no independent test:** the scaling was derived from these same pseudo-experiments.
- Each error bar only gets wider, so no bin's covered count could fall. The count can't speak against the scaling.
- The pseudo-experiments vary neither the detector response nor the run periods, but the error bars hold both.
- Nothing about the bins together. The joint test has its own record, `../run-20261227/`.
- Nothing about the 139.57 MeV version. The response and run-period terms are version 2's fractions (139.57 MeV), because the 135 MeV version has none in these bins.
- Nothing about a truth that isn't one of the two GENIE tunes.

## Controls, all passed
The two planted bins on made-up numbers; the class verdicts; 4,969 members (9,938 files) at their sums; V2-COVCMP's printed bias, uncertainty and joint count; its covered count, target and verdict in every bin; the uncertainties that version 2 published (largest relative difference 2e-13); the shares.

## Files
| file | what it holds | sha256 |
|---|---|---|
| `readout.json` | the count | `dcdea0326dd4f6a360ee6a856dd53210c4d809e36d19be5660629b07248916f4` |
| `bins.tsv` | one row per bin, with and without the three terms | `f2ba1dfb1dbfb199e16904f92b251762fc5c706da0818873b4fcc5ca652016df` |
| `controls.json`, not here (mostly checksums) | the program's controls | `73a100a1a2b57d1f7b836d9d7ac5c0603614b9004754c795589c32cabaa110a0` |
| `stdout.txt` | what the program printed: counts of files and sums | `9cfe0cb750198b6b49aecf8ce9885a7a26e53248bcb7147304d7f0da63037954` |
| `run_once_single.sh` | the start script | `2018a5d769382d769cedecc69f092e014850c722f698c8dc43f97a1fc6d32837` |
