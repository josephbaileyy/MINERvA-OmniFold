# The run-period block's label texts for version 2, `nd-unfolding/v2_period_labels.py` (infra-247, 2026-12-22)

The C_PL chain writes five texts about the run-period block into the data product and the deposit. Version 1's quote its audit's numbers, and the chain's control L compares them with the audit. So version 2 needs new texts, and they can only be filled in once its audit exists. It ran on version 2's audit in the closed run of 2026-12-23 (`../v2-5d-20261222/`).

- **`nd-unfolding/v2_period_labels_text.json`**: the texts with 21 named blanks, and for each blank where it comes from and the number format: nineteen are from the audit, two are the reports' names. director-note wrote them; tier3-design checked them. The program holds the file's sha256.
- **`v2_period_labels.py`** fills the blanks from the audit's readout and puts the texts into a chain profile, as `modules.fd_cpl_addition.LABELS`. That is a profile setting since #2689. Nobody types a number.

```
python3 nd-unfolding/v2_period_labels.py --audit <version 2's audit>.json SHA256 --profile IN.json --out OUT.json
```

`OUT` is `IN` with these texts and no other change. `IN` must still have `$todo` there.

**It writes nothing unless the audit confirms what the texts say without a blank** (tier3-design's list):

| The text says | The program requires |
|---|---|
| "the condition did not fire" | `stop_condition.stop` is false and names no reason. If it fired, that goes to the director |
| "the same stop condition and thresholds" | version 1's four thresholds: 0.5, 2, 0.5, 0.5 |
| "Rank 2" | the audit's rank of the block is 2 |
| "13 degrees of freedom" | there is a best pair of two different modes, with two amplitudes in each of PA, PB and PC |
| the 2D result with purity-subtracted background | the audit read the pinned `playlist_term.npz` |

It also requires version 2's audit (definition 139, made by the very `v2_period_audit.py` that is here, by sha256), finite numbers, exactly the blanks it knows, and the same five labels as `fd_cpl_addition`. At the end it asks control L itself. It prints no number. The file is written whole or not at all, and never over another. The texts also name the two pion masses, 135 and 139.57 MeV: those define the analysis and aren't results of the audit, so they stand in the text.

**The two report names** in the texts are fixed: `V2-RUN-PERIOD-BLOCK-REPORT.md` (ens-build) and `V2-RUN-PERIOD-AUDIT-REPORT.md` (infra-247). The second is `../v2-run-period-audit-20261223/V2-RUN-PERIOD-AUDIT-REPORT.md`.

**Tests:** `python3 nd-unfolding/tests/test_v2_period_labels.py`, 12 tests. They use the readout of a whole made-up audit, as `v2_period_audit.py` writes it. `mutants_v2_period_labels.py`: 43 broken copies, all caught (`mutants-v2-period-labels.txt`). Codex reviewed the program; its nine findings and the answers are on #2694.
