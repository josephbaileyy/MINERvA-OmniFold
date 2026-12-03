# DECISION 2026-12-03: FDBIAS Amendment A's adapters (i) and (ii) are bound (R1 item 1)

**Signed** by the director, 2026-12-03. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- DECISION-20261203-fdbias-a0l-package-v22-bound: the core `fdbias_core.py` `d8d32027…` is bound. Its
  `KNOWN_ADAPTERS` table pins both adapters.
- DECISION-20261203-fdbias-retained-set-r1, item 1.

## What is bound

The director re-hashed these files at `origin/main` `790358d965c19fccf299af97866ddcf0caf4f018` (sha256), under
`docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/adapters/`:
- `adapter_i.py`, `7b6aa3756ace8d7e1fb56ef0f4e47bff64930caf571122daa8a178a50dc91ad3`:
  - truths W1 and stage0c_gibuu;
  - schema `s5n-eavail-ratio/1`;
  - installs nothing.
- `adapter_ii.py`, `02eeff6af29259854b625df2b4e6a598cfca26c4d1fdec4d26391a48dbfc1f15`:
  - the five A7 truths;
  - schemas `s5p-coarse-ratio/1` and `s5p-fine-ratio/1`, through `s5p_truths.install`;
  - pins `nd-unfolding/s5p_truths.py` `40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913`, which is
    also its sha at that main. The core refuses unless that module is the one loaded.

Both shas equal the core's `KNOWN_ADAPTERS` pins (`fdbias_core.py` :96-106 at that main). Neither adapter has changed
since v2.

**Evidence:** the v2.2 closure receipts at `51545481`. The adapters harness ran 96 OK (9 skipped by design), and
92 of 92 mutants were killed.

## Scope

- closure_nuwro is not covered by either adapter. Its dispatch is R1 item 2.
- The fine-ρ npz reads and the real-ρ positive cases are A0-N items.
- **This record authorizes no run.**
