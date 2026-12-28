# Binned IBU on the same simulated experiments

science's comparison, 24 December 2026; this folder was put together by tier3-design. **PRELIMINARY.** Both methods unfold simulated data, made with the 135 MeV version. One input comes from the real result: `sigma`, version 2's reported relative uncertainty in each bin, which serves as the unit for the errors. **Closed to the COVFIX and tune-generator lanes,** like the folder above.

- `RULES.md`: written before any calculation. `RESULT.md`: the result, with what was looked at only afterwards.
- `ibu-2d.json.txt`: the errors of both methods in every bin, for the four generators that decide the reading. The note's sentences in Sec. 5.2 and the paragraph in the records document are checked against it. `extract.py` makes it from the full output `read2-1.json`.
- A second program, written by the `review` lane, repeated the IBU on one simulated experiment for each generator and agrees with the first to 1.7e-12.

The full output, the programs and the inputs are on the lanes' machine, not here. Their sha256:

| file | sha256 |
|---|---|
| `read2-1.json` | `0f1f8543784ac7099fe765eadabcca8c94d1c5f51e643062188db1a70ab587a8` |
| `side-by-side.tsv` | `2b88ddd90a556210cfdc0ea7b4bf06a8141dc966c09971d4a4d144364fe3047d` |
| `ibu2-1.npz` | `7b9ec35b46c5120ab207db3ace7514f5752e62e08cd03ca7bfe2ced89a72b2a6` |
| `weights-1.npz` | `9721267250889deb9525ad9b866837b8101b88da94ea82386565a5fd5d078d88` |
| `common2.py` | `dd405582a0bd9002d7a509d0266e42edb0e69d02e9710f64c8c74cfc9e11f05c` |
| `weights2.py` | `9e8425dcf94cedde27b879368122a82dc4acfa816727838e0dcc6e03ac08753d` |
| `ibu2.py` | `19e8d1cfd2446c92407f36b7930d0ba21e7c81271e0e2a8b090d73d1280e59f1` |
| `read2.py` | `21991abb8593d070158ae96b6c735102b51205abd6c18e26bee2eec54f6be753` |
| `test2.py` | `5a6e7e4d9f7488fac05aafbb2c2c1b8d5754feedc4a0517ddc565315b63b005b` |
