# PTMC-BINDING-3 code: receipts (2026-12-01)

**The change** (code commit `a221ef28`):
- `ptmc_score.py`'s `CENTRAL_MARKER_SHA` is now the committed `c2_central.done`'s own sha256, `ec421654…`, computed
  from the file;
- `test_ptmc_real_pins.py` (CONST unpatched, plus the inverse check);
- `ptmc_preflight_inputs.py`, which prints PASS or FAIL per pin and computes no statistic;
- five `B3_` mutants in `ptmc_mutation.py`, whose control now also runs the new test.

This is an input-integrity constant, not a decision rule. No score output existed when it was changed
(`../score-20261201/`).

**Mutation** (`mutation-b3.json.txt`, `mutation-b3-log.txt`):
- runner sha256 `63651a29…`, from a clean detached worktree at `a221ef28`, with the director's GO;
- the control (all suites plus the three Docker harnesses, 433 s) passed;
- **5/5 killed:** `B3_MARKER_REVERT`, `B3_PF_PIN_SKIP`, `B3_PF_MANIFEST_SKIP`, `B3_PF_ABSENT_IGNORED`, `B3_PF_RC`;
- the worktree was clean afterwards, and it was then removed.

**CI** (`ci-local-135ddff8.txt`): 45 steps, fail=0, checkout clean at `135ddff8`, which is the code commit plus a main
merge and interaction-log rows T13 and T14. Its `2d-unfolding/ptmc` is identical to `a221ef28`.

**Tests:** `test_ptmc_real_pins.py` 7/7; `test_ptmc_score.py`, `test_ptmc.py` and `launch/test_launch.py`, 112 in
all.
