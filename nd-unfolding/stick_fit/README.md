# The measuring stick: bias and noise of a binned fit without a pull toward the simulation

**State:** written and tested on made-up events, not run (bias-plan, 2026-12-24). It authorizes nothing and decides nothing. Simulated data only.
**The rules** are in `DECLARATION-stick.md`, draft 5, `b8ed9cba5102756244a65dd518b666b909f70855b6cc8501f04e38b6073f9980`, bound by the director on 24 December 2026.

| File | What it is |
|---|---|
| `stick.py` | `fit`: the first round, without noise. `read`: its tables and its rule. `noise`: the noisy fits, only for a grid that passes |
| `make_pins.py` | writes the two configs and `code-pins.json`; `--check` compares |
| `test_stick.py` | 31 tests on FD-PRR's made-up events, about 15 seconds |

**Settled here, because the declaration leaves it open:**
- **At its end:** some cells may have no finite width, because the counts leave part of them free. The test then uses the width of the part that is constrained, which is smaller, so it is stricter. A tenth of a width can still be 2 to 3% on T2, close to the first round's limit of about 3%. So `read` also prints the largest move and the pooled bias at 50,000 and 100,000 iterations beside the outcome.
- **Noisy fits** are copies of the experiment with the same events on both sides, because the rule adds their mean shift to that version's bias.
- **Known issue 113:** in a noisy copy, the efficiency correction uses the simulation's weights without noise, as our loop's own noise does today.
- **The second round's comparison with our loop's total uncertainty** isn't written yet. It comes with that round's own form, by the declaration's rule. That form also has to settle whether our loop's statistical part is made the same way: these noisy fits use half of the simulation at double weight, so they carry more simulation noise than a fit with all of it.
