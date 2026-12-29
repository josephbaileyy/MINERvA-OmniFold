# Does the five-variable result agree with the muon-only one?

**State:** the rule is bound (29 December 2026); the program is written and tested on made-up numbers only. It hasn't seen a real file, and this folder holds no result.

| File | What it is |
|---|---|
| `RULE.md` | the bound rule, sha256 `72ed213fcea54bd6c7d935152752b1a9e952adcefc4232275a52d07b6b8073c6` |
| `diff205.py` | the program: `prepare`, then `read` |
| `test_diff205.py` | the tests: `python3 -B test_diff205.py` |
| `toy_periods.py`, `toy_periods.json` | the simulation behind section 5 of the rule |

## Two steps
1. **`prepare`** makes V, the covariance of ln(A/B), from the paired variations of both results. It writes down the size expected by chance and the shift that the test would find. It doesn't compare the two central values. The checksum of its `prepared.json` is recorded before the second step.
2. **`read`** forms the difference once and gives one of the rule's four outcomes in the rule's words. It refuses other files, another V or a changed program.

On the screen, both print checksums and checks only. The results stay in the output folder, which belongs in a closed place.

## Inputs
One file for each result, made by ens-build's step; the program's first lines list the keys. V needs all 193 variations of version 2 (100 flux, 67 interaction, 8 detector weights, 10 muon shifts, 8 energy response) and the 4 starting simulations from both sides, and the replicas with the same seeds in the same order.

## How the rule was put into numbers
- **Run periods:** version 2's `p_block` takes ratios. It gets exp(δ) of each period, each result over its own simulated truth.
- **Energy response:** four sources with two runs each, as in version 2. Only the two runs of a pair are compared, never a run and the central value, because in the muon-only result these runs start from another event file.
- **"Expected by chance"** is the mean size over 10,000 draws from V.
- **Without a joint test** (fewer than 1,000 replicas) the total alone decides, with its own size.

## Known limits
- **Events without a true q3 or W:** the five-variable result's printed value counts these 2,801 simulated events. Most of its variations know them only through a factor for each bin. The 128 data events of this kind are missing in it. The readout gives the simulated events' share for each bin.
- **The scale factors** aren't in V. That can only make a difference easier to find.
