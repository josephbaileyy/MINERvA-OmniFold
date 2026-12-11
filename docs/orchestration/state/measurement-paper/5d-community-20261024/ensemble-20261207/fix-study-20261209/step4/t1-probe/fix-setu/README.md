# T1 prep probe: the `set -u` fix after job 62964340

Job 62964340 (the T1 prep-cost probe, `sbatch_fs4_t1_prep_probe.sh`) ended at once, and its .out came back
0 bytes (cov2d's fetch 735285da on run/fs4-t1probe-receipts-20261210). The job runs under `set -u` and sources
`setup_salloc_env.sh` with its output discarded. Under the env -i submit, SCRATCH is unset, and the setup's line 23
(`export CODEX_HOME=$SCRATCH/codex-home`) reads it, so a non-interactive bash exits 1 at the unbound reference,
before the source's `|| fail` can report. This is reproduced locally on the real setup bytes (sha256 ea3c6998…):
test T5's control. The empty .out cannot confirm the cause on the cluster, so the job now writes the evidence.

## The change (two commits)
- 679818ae: `set +u` around the source only; `set -u` comes back right after it.
- 88fb6643: before the real source, the same source under `set -u` in a subshell (which changes nothing in the
  job), with its rc and stderr written to the .out as `[fs4p] set -u source check: …`. The real source keeps its
  stderr, and `[fs4p] setup sourced` marks that it got past. On the cluster, the re-submit's .out confirms the cause
  if it shows `rc=1` and `SCRATCH: unbound variable`, or names whatever else the setup reads.

## Tests (T5JobGetsPastTheSetup) and mutants
- The job's own prelude through `fail()`, then every line between the INDEX check and the `cd` into nd-unfolding,
  run under HOME and PATH only:
  - with a stub setup that reads an unset variable: it gets past, `set -u` is back on, the evidence lines are
    there, and the setup's stderr is kept. A setup that fails still refuses through `fail()` (rc 2);
  - with the repo's real `setup_salloc_env.sh` (sha-pinned ea3c6998): without the `set +u` it exits 1 (the
    control). With it, it gets past, and the check reports rc=1 and `SCRATCH: unbound variable`.
- Six new mutants, all killed: set +u removed; set +u made set -u; set -u not restored; the check not run; the
  setup's stderr discarded; a failed setup not refused. EXPECTED_TESTS is now 22, and the mutant tree copies
  `setup_salloc_env.sh`.
- A change to `setup_salloc_env.sh` fails the real-bytes test until it is re-run on the new bytes and re-pinned.

## Sweep (director's condition 2)
Every script under nd-unfolding/ that runs `set -u` and then sources `setup_salloc_env.sh` or the conda hook:
- Already wrap the source in `set +u`: fd_rpd_reco_flux_connect.sh, fd_rpd_reco_prologue_connect.sh,
  pet/direct_token_comparison/sbatch_source_characterization.sh, pet/sbatch_event_identity_audit.sh,
  pet/sbatch_event_identity_export.sh, run_cause7_M_lateral_counterfactual.sh, run_m1_guardset_control.sh,
  submit_z_pilot_a5.sh.
- sbatch_boot5d_gpu_interactive.sh sets `-u` only after the source (its line 30).
- Only sbatch_fs4_t1_prep_probe.sh was unguarded; this change fixes it.

## Receipts (clean clone at 88fb6643, ../receipts.sh)
| file | result |
|---|---|
| tests_lightgbm.txt | 22 tests OK (LightGBM 4.6.0 venv) |
| tests_laptop.txt | 22 tests OK (laptop python, no LightGBM) |
| mutation.txt | MUTATION CHECK :: PASS (31 mutations: 30 killed, 1 exempt as before) |
| tests_s1_inventory.txt | 237 OK (2 skipped) |
| tests_t0_paths.txt | 11 OK (STEP4-T0 test 3 over every step (iv) file) |
| syntax.txt | bash -n OK; 3 files parse at 3.9; clone status 0 lines |
| pycache.txt | 0 `__pycache__` dirs |
