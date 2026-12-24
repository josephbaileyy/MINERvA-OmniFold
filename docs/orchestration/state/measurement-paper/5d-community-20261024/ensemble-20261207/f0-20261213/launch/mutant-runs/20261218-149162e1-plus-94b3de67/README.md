# F0 producers (#2282) mutant runs at 149162e1 and H2 94b3de67 (2026-12-18, fleet)

All 316 mutants are KILLED at their last run: gates 161/161, launch 96/96 and connect 59/59. `mutants.tsv` has
one row per mutant run (478 rows): mutant, component, head, run, result. A mutant that ran at both heads has a row for each.
`mk_tsv.py.txt` builds the table from the runner outputs here. It checks that every name comes from the
runner's `MUTANTS` list, that no name appears twice in one run, and that every listed mutant ran.

## Heads

- **H = 149162e1d22167abead86b1baa9f1ddcbe1d7b10**: the F0 two-producer change (DIR-RULING-F0R4-TWO-PRODUCERS-1217).
- **H2 = 94b3de677332fd0f6ff76d19faf8f39bb86ecd66**: H with main merged (236872c0), plus tests for the three
  survivors at H, plus KNOWN_ISSUES 150 FIXED. Between H and H2 no F0 code file changed; only tests and records did.
  Connect bytes are equal at H and H2.

## Runs

Every runner ran as `TMPDIR=/home/agent/.t-eav139 OMP/OPENBLAS/MKL_NUM_THREADS=1 timeout <stop> nice -n 19
~/miniconda3/bin/python3 -I <runner>`, on mirrors only. The tree was checked clean at the head before each runner and after.

| run | driver (sha256) | slot | window | result |
|---|---|---|---|---|
| gates full at H | `chain-149162e1.sh.txt` (c1ddfea3), DIR-OK-F0-PRODUCERS-MUTCHAIN-1491 | FLEET 1 | 01:51:40Z–02:30:11Z | BASELINE rc=0, 159/161; survivors C5-packsmoke-cpu, P7-count-free |
| launch full at H | same chain | FLEET 1 | 02:30:11Z–08:30:11Z, 6 h STOP (rc 124) | LIVE and BASELINE rc=0, skips 0; 79 of 96 reached: 78 KILLED, R7-cpu-leg-takes-cpu-qos SURVIVED; 17 unrun (`launch-remainder-149162e1.txt`) |
| connect full at H | `run-connect-149162e1.sh.txt` (46a7ab46) | FLEET 2 | 04:24:31Z–05:10:59Z | 59/59 |
| gates full at H2 | `chain-94b3de67.sh.txt` (70700ff3), DIR-OK-F0-H2-FOLLOWUP | FLEET 1 | 09:36:55Z–10:25:14Z | BASELINE rc=0, **161/161** |
| launch `--only` 18 at H2 | same chain | FLEET 1 | 10:25:14Z–12:10:31Z | LIVE and BASELINE rc=0, skips 0, **18/18** (the 17 unrun plus R7) |

The slot logs are `slot-log-*.txt`. The gates outputs are in `../../../gates/mutant-runs/20261218-149162e1-plus-94b3de67/`.
The H2 chain waited until cov2d's EW r2.1 python (2692307) was gone at 09:36:42Z, then started at 09:36:55Z
(ls-remote == H2, driver re-hashed to 70700ff3).

## Per-head accounting

- gates: full at H2, so 161/161 at H2 alone.
- launch: 78 KILLED at H, plus 18 KILLED at H2, makes 96/96. H2 adds tests only. A mutant killed at H stays killed at H2, because
  added tests can only fail more, so the 78 results at H carry over. The director rules on this accounting.
- connect: 59/59 at H. Connect bytes are equal at H and H2.

## Survivors at H and their dispositions (all test gaps; no code change; commit 94b3de67)

| mutant | why it survived | disposition | at H2 |
|---|---|---|---|
| P7-count-free (gates) | f0r4 without its whole f0r4-1 group: every present group matches GROUP_N, and only the per-class count catches it ("f0r4 has 64 members, not 80"). No test removed a whole declared group. | new `test_production_refuses_a_class_missing_a_whole_declared_group` | KILLED |
| C5-packsmoke-cpu (gates) | The cpu packsmoke refusal test also matched sbatch_parse's later "-C 'cpu' is not gpu (F0 runs on GPU nodes only)". | the test is anchored on POOL's own message | KILLED |
| R7-cpu-leg-takes-cpu-qos (launch) | No test gave a gpu QOS with a numbered suffix. | new `test_a_gpu_qos_with_a_numbered_suffix_stops` (gpu_debug_1 on both pools' smoke, gpu_regular_1 on submit: STOP before the release) | KILLED |

## Suites at H2 (`suites-94b3de67/`)

Plain `-I` runs, plus PYTHONHASHSEED-varied runs (a test that depended on hash order voided the run at d29d2c61):

- gates: 141 OK (plain), seed 7 OK, seed 31337 OK.
- connect: 41 OK (plain), seed 7 OK.
- launch: 93 OK (plain), seed 7 OK.

Each run had 0 skips.
