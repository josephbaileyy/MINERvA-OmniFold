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

## After Grok read 1 (`reads/grok-1/`)

The pre-flight was rewritten to run the scorer's own checks. The mutants were replaced for the new code.

**Mutation run 2** (`mutation-b3-run2.*`; **the receipt**):
- runner sha256 `1818187f…`, from a clean detached worktree at `dcac0e1b`, with the director's GO;
- the control passed (354 s);
- **7/7 killed:** `B3_MARKER_REVERT`, `B3_PF_SKIP_CHECKBYTES`, `B3_PF_SKIP_MANIFEST`, `B3_PF_MARKER_BIND`,
  `B3_PF_ABSENT_STRICT`, `B3_PF_EXC_PASS`, `B3_PF_RC`;
- the worktree was clean afterwards, and was removed.

Run 1 (`mutation-b3-run1-superseded.*`, 5/5 at `a221ef28`) is superseded, because its pre-flight mutants targeted
code that no longer exists.

**ci_local at `dcac0e1b`** (`ci-local-dcac0e1b.txt`): 45 steps, fail=2, rc 1.
- The two failures are the pip setup steps 29 (`pytest==8.3.4`) and 41 (`numpy==1.26.4 scipy==1.15.2
  scikit-learn==1.6.1`).
- Both fail with `OSError: [Errno 1] Operation not permitted` on an unrelated editable package under `~/Documents`,
  which macOS privacy now refuses this process.
- The pinned versions are already installed (confirmed by import).
- The other 43 steps, every test and check, passed.
- **The director accepted 43/45 as an environment failure** (2026-12-01). Hosted CI is the merge gate, and the local
  fix (tune-generator's `pg/tools/ci_steps.py` pattern) is for a later tidy-up.

**Tests:** `test_ptmc_real_pins.py`, 10/10, on the scorer's own fixture. The existing PTMC suites pass.
