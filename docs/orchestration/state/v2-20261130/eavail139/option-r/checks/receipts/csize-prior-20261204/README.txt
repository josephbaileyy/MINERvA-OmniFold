EAVAIL139-V1 Option R, C-SIZE prior level (declaration r4 section 4). One local run on the director's GO of
2026-12-04 (~01:52Z), which named csize_prior.py sha256 f76b57c0fe84557a0e4109ae04012145133653bb670219c7e848354eb3772266.
Ran 2026-12-04T01:54Z (lane ibu-chi), from worktree base main 82d73ccc.

Operands (each sha-checked by the checker before use):
  A1    binding 1 run2's of_inputs_5d_v2.npz 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f
        (local fetched copy, fetch-run2-20261203/manifest.txt); member denom_nd and edges_0..4 only
  P135  step0.json c284a6b3092610f297e0e511cdfd0dc1ba59b19183eea5ab26df959b6897895e, truth_denom.cells_135
  r0    the same file, truth_denom.cells_rel_change
  map   s1_assemble.fine_map(nd-unfolding/pv-ladder/readouts/h2_definition.json b6790761...), fine map 930326a3...
The protected original of_inputs_5d.npz was not opened (the checker refuses that basename).

Result (result.json.txt; written by the checker as result.json, renamed for the receipt convention): PASS, max |r_c - r0_c| = 0 over R00-R15 (tolerance 1e-12). The diagnostic relative
difference from step0's own cells_139p57 is 0 in every cell, so binding 1's float32 shift bins every event
exactly as step0's float64 shift did at the prior level.

Files: stdout.txt, stderr.txt (empty), rc.txt, result.json.txt, test-run.txt (11 unit tests).
