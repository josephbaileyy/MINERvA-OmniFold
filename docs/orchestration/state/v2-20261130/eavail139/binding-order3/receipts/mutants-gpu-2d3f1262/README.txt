GPU re-bind (ORDER3-BINDING.md §18; binding-2k E9) targeted mutants at 2d3f1262a8b24ffe9915e9ba809a9d0f7c02883c,
omni-fleet, ops FLEET slot 2, nice 19, OMP/OPENBLAS/MKL threads 1, one test process at a time. The director authorized
them 2026-12-15 ~21:3xZ, after accepting the draft.

r1 (ops GO self-gated on eav139's chain pid 95250; gate opened 21:47:17Z): baseline-only in each runner's clone (rc
0/0/0), then the four live suites with -v (rc 0), then the census STOPPED (END 22:01:00Z rc 4). No mutant ran. The
defect was the census's, not the package's: mutants_order3.py keys control results by METHOD NAME, and
test_connect_order3.py defines two names in two classes, both already present at M 616bca83 (TestStage/TestSubmit
test_usage_refusals_make_no_call and test_check_only_makes_no_call). So the clone's `tests` is 83 while its own tail
and the live run say Ran 85. Files: r1/ (log.txt, base-*.json|txt, live-*.txt, gate/run/inner/census scripts as .txt).

r2 (ops GO 02:2xZ; the census fix only, FC2-style inside the same authorization; FC3: no baseline-only or live re-run):
r2/census.py.txt compares the clone's tail Ran with the live Ran, and unique names with unique names, over r1's records.
On r1's records it gives all OK; a planted Ran=84 gives STOP. START 02:25:48Z, END 02:41:28Z rc 0:
  o3 connect 6/6 killed (QOS_ANY, ACCOUNT_ANY, GPU_HALF_OFF, GPU_ROW_CPU, GPU_BINDS_OFF, GPU_GATE_RC)
  o3 sbatch  3/3 killed (ACCOUNT_CPU, CONSTRAINT_CPU, NO_EXCLUSIVE)
  2k         6/6 killed (E9_CPU_ACCOUNT_IN_THE_DERIVATION, E9_CPU_ACCOUNT, E9_CPU_CONSTRAINT, E9_NO_EXCLUSIVE,
                         GATE_BINDS_OFF, GATE_SHORT_FORMS_OFF)
  15/15, every kill a named-test FAIL, no ERROR, no INVALID, clones clean after; the live tree's head and status were
  checked after each class.
ops noted three runs on the box from 02:36:22 to 02:36:51Z (an ops GO race). The director ruled that a timeout-only kill
in 02:36–02:42Z does not count. None can be timeout-only: neither the rig (test_connect_order3.py Rig.run) nor the
runner (mutants_order3.py) passes a subprocess timeout, and every kill is an assertion FAIL on the mutant's effect.
