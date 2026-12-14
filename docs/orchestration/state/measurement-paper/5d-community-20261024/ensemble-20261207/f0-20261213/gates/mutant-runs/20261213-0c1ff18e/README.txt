F0 gates mutant runs, a composite across heads: 88/92 at 09aa791e; the 4 survivors killed at 0c1ff18e; no product
file of this package changed since 09aa791e (diff below). The merge of main after 0c1ff18e brought other repo files,
so the full set was also run at the PR head (its own receipt directory).

All three ran on the hub VM through vm_campaign.sh, each after a dry PASS of the full suite at the same sha. Each file
is copied verbatim from /home/agent/campaigns/<label>/out.txt.

eav139-f0gates4-out.txt: the full set at 09aa791e01fdacbe64fbeafb09079da2c35a6e2f (dry: 99 tests, 24 s).
  2026-12-13T15:51:31Z-16:18:54Z (1643 s), rc 1, MUTANTS killed=88/92,
  survivors C5-bank-verdict-any-line, G15-json-nonnormal-ok, R4-renames-followed, C11-bank-total-free.
eav139-f0gates5-out.txt: --only G15,R4 at 39b0c2953be4b0153d6bdb26e61f92e596689537 (dry: 101 tests, 14 s), after
  a test plants a /./ label in a JSON read and a test checks a rename's nominee count.
  2026-12-13T16:19:11Z-16:19:50Z (39 s), rc 0, MUTANTS killed=2/2.
eav139-f0gates6-out.txt: --only C5,C11,C12,G15,R4 at 0c1ff18e (dry: 101 tests, 15 s), after the bank-verdict cases
  were made to differ from a valid verdict in one rule each.
  2026-12-13T19:22:08Z-19:23:52Z (104 s), rc 0, MUTANTS killed=5/5.

Why the 88 kills at 09aa791e still hold at 0c1ff18e: `git diff 09aa791e 0c1ff18e` touches only test_f0_gates.py and
README.md. The code under test, the mutant list and every other test are unchanged. The test diff adds tests and
replaces ONE case in test_credit_bank_needs_step_a_verdict (`bytes=1 copied=1 ... later line`). That case failed the
byte-total regex in the original and in every mutant alike, so it killed nothing; C12, the mutant nearest it, is
re-run in eav139-f0gates6 and killed.

Earlier runs, superseded (not committed): eav139-f0gates at ae350dff (46/46, before the second-reader fixes) and
eav139-f0gates2 at 1712392c (70/76; its survivors C2, G11, F9, R9, G15 and R4 each got a test that reaches the guard).
C8 was dropped from the set as equivalent to C9 (README, Tests).

$ git diff --stat 09aa791e 0c1ff18e
 .../ensemble-20261207/f0-20261213/gates/README.md  |  8 ++++----
 .../f0-20261213/gates/test_f0_gates.py             | 24 +++++++++++++++++++++-
 2 files changed, 27 insertions(+), 5 deletions(-)
