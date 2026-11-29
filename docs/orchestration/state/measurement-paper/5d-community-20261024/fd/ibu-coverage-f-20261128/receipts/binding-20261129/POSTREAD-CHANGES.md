# The binding package: changes after the independent reads

Two Grok reads: `reads/grok-bind-20261129/` (the package) and `reads/grok-bind-delta-20261129/` (the fixes). The
second read found no BLOCKER and no MAJOR, and it confirmed every earlier finding fixed. Each row gives the change and
what kills it: a test in `test_ibucov_f_connect.py` (T) or `test_ibucov_f.py` (C), and a mutant in
`mutants_ibucov_f_connect.py` (m) or `mutants_ibucov_f.py` (M).

## First read

| finding | change | killed by |
|---|---|---|
| B1: the job runs a unit the config does not pin | an artifact of the review tree. In the branch the binding unit is the package's `ibucov_f_unit.py`, and `config.json` pins its digest. Added: pilot mode checks by ssh, before `sbatch`, that the deploy is at M and clean, with the bound unit and config digests | T `test_pilot_refuses_a_deploy_that_is_not_the_bound_one`; m `tp-deploy-check-off` |
| B2: decide's `parents[6]` | an artifact of the review tree. In the branch decide sits beside jobs and readout. The wrapper test lays the package out at depth 6 | T `Wrapper` (all) |
| M3: rule 1 inflates with idle lanes | amendment 3 (the director's ruling): `lane_share_node_h`, with §5's formula printed beside it | T `test_rule1_lane_share_passes_where_the_declared_formula_stops`, `test_rule1_lane_share_stops_where_the_declared_formula_passes`, `test_good_pilot_goes` (numbers); m `dc-rule1-declared`, `jb-lane-share-sum`, `jb-lane-share-lanes` |
| M4: the two universe MaxRSS samples collapse | keyed by step; the worst step decides | T `test_the_worst_step_decides_the_lanes`; m `dc-rss-by-kind` |
| M5: unchecked log append | `\|\| refuse 7` naming the submitted job; the log must be a writable regular file before any connect | T `test_pilot_log_append_failure_is_not_ok`, `test_a_log_that_is_not_a_writable_file_refuses`; m `tp-log-append-unchecked`, `tp-log-gate-off` |
| M6: an atime failure leaves the copy | unlink before refusing | T `test_stage_catches_a_moved_atime`; m `rm-stage-atime-keep` |
| M7: no node SHA256SUMS | the job writes `SHA256SUMS-<job>` (O_EXCL\|O_NOFOLLOW) once every lane has succeeded. The fetch reads it, and `extract` requires the products to be exactly its list at its digests | T `test_node_sums_must_match`, `test_fetch_pilot_reads_the_node_sums`, `test_node_sums_writer_refuses_an_existing_file_or_a_link`; m `dc-node-sums-off`, `tp-names-no-sums`, `jb-sbatch-sums-off`, `jb-sums-overwrite`, `jb-sums-follow` |
| remote writes | `set -eC` for the job file, `set -C` in the job script, `mkdir -m 700`; the unit refuses an `--out` outside the namespace | T `test_pilot_sbatch`, C `UnitOut`; m `jb-sbatch-noclobber-off`, M `un-out-ns-free`, `un-out-ns-prefix` |
| laterals by the copier, not `dd` | amendment 4 | — |
| `mapfile` and porcelain statuses | lists are written to files first, then read by a loop. `mapfile` is absent from macOS `/bin/bash` 3.2, so every list would have been empty; the tests now run under `/bin/bash`. A failed `git status` refuses | T `Wrapper` (under `/bin/bash`); m `tp-dirty-ok` |
| fetch dir and file change | the dir must be a real path under the prefix; inode, size and mtime are re-checked | T `test_fetch_outside_the_namespace_refuses`, `test_fetch_catches_a_file_that_changes_while_read`; m `rm-fetch-ns-off`, `rm-fetch-changed-off` |
| spaced showquota | accepted | T `test_quota`; m `dc-quota-no-space` |
| fence families a parameter | `IBUCOVF_EXTRA_FAMILIES` can only add families; a malformed name refuses; the families are recorded in `code.txt` | T `test_extra_families`; m `dc-families-extra-ignored`, `dc-families-bad-ok`, `dc-submit-families-dropped` |
| `jobid;cluster` | accepted, and the numeric id is logged | T `test_pilot_submits_and_logs_the_cluster_form`; m `tp-jid-plain` |
| namespace name | amendment 4 (`ibucov-f-run1`) | — |
| the charge (the director's ruling) | the gate and the pilot charge use max(1, billing/256); the fence's sacct requests AllocTRES | T `test_fence_and_submit`, `test_pilot_charge_is_billed`, C `test_attempts_and_submit`; m `jb-billing-off`, `jb-gate-unbilled`, `dc-charge-unbilled`, `tp-fence-no-tres`, M `jb-billing-floor-off`, `jb-billing-anchor-off`, `jb-attempts-nodes-dropped` |

**Found by the new wrapper tests (not by the read):**
- The fetch-pilot `awk '$1 == j'` compared job ids numerically, so step row `777.0` matched `777` and the state read
  "COMPLETED\nCOMPLETED". It failed closed, but it would have blocked the real pilot fetch. It now compares strings
  (m `tp-awk-numeric`).
- The inline `python3 -I -c` imports wrote `__pycache__` into the checkout; every inline call now has `-B`.

## Second read (the fix delta)

| finding | change | killed by |
|---|---|---|
| MINOR 1: the sums write ignores a short write | a buffered `fdopen` write: all of it, or it raises and `set -e` fails the job | T `test_the_job_scripts_sums_line_runs_under_bash`, `test_node_sums_writer_refuses_an_existing_file_or_a_link`; m `jb-sums-short-write` |
| MINOR 2: a blank step MaxRSS cannot tighten the lanes | refused | T `test_a_blank_step_maxrss_refuses`; m `dc-rss-blank-ok` |
| MINOR 3: a failed `git status` reads as clean (pre-submit check, job script) | `\|\| exit 1` / `\|\| exit 3` | T `test_pilot_submits_and_logs_the_cluster_form`, `test_pilot_sbatch`; m `tp-deploy-porcelain-unchecked`, `jb-job-porcelain-unchecked` |
| MINOR 4: a chmod failure leaves the copy | unlink, then refuse | T `test_stage_removes_the_copy_when_chmod_fails`; m `rm-chmod-keep` |
| MINOR 5: amendment 3's "idle half the job" | worded as the walls the test uses (lanes 3 and 4 run 400 s and 600 s of 900 s) | — |
| unchecked `cat` of the stage logs | `\|\| refuse 7` | — (a local `cat`; `staged` refuses unless the set matches) |
| gap: the sums line's quoting inside the job script | the generated tail runs under `/bin/bash`, twice (no overwrite) and with a missing product (fails) | T `test_the_job_scripts_sums_line_runs_under_bash` |
| gap: a pilot that did not complete | wrapper case: state FAILED refuses before any fetch | T `test_fetch_pilot_refuses_a_pilot_that_did_not_complete` |
| gap: `jb-gate-terminal-at-limit` anchored on a prefix | anchored on the whole statement | M |

**Found by the core mutation run (run 3, kept as `mutation-core-run3-superseded.txt`):**
- `un-out-ns-free` and `un-out-ns-prefix` survived. Their test sat in a new class, `UnitOut`, which the runner's
  class list does not include. The test moved into `Unit`; the code did not change.
- So that this cannot recur (the director's ruling), the runner fails closed. It collects every `TestCase` subclass in
  `test_ibucov_f.py` by `ast` (including classes that subclass one through another class, and a bare `TestCase`
  base) and exits 7 ("CLASS-LIST") unless that set equals its `CLASSES`. The suite runs `*CLASSES`, so one list
  serves both. `runner-class-guard-check.txt` is the check: a copy of the test file with an appended
  `UnitOut(unittest.TestCase)` makes the runner exit 7.
- The core run on the guarded runner is `mutation-core.txt`. A run started before the guard was stopped (SIGINT,
  sources verified) and discarded. The binding runner runs its test file whole, so it has no class list.

## The director's review of #1486

| item | change | killed by |
|---|---|---|
| the cert gate's pipeline has no pipefail (a valid line followed by a failing `ssh-keygen` would pass) | `set -o pipefail` inside the command substitution | T `test_a_failing_ssh_keygen_refuses_even_with_a_valid_line`; m `tp-cert-pipefail-off` |
| the wrapper's threads = 1 versus the grading's no-thread-variable environment | none needed: the verdict runs no BLAS or LAPACK and compares nothing against the frozen or T2A record (README, "Thread environment") | T `test_pilot_verdict_is_thread_env_independent` (byte-identical output, set to 1 versus unset) |

Not done, and why:
<!-- absence-ok: scoping of this package's own test coverage, not a claim that a result does not exist -->
- An inode-only change while fetching is untested. The size and mtime test covers the same check.
- A failed remote `git status` is untested. The fake ssh returns canned text, so the test asserts only the command's
  `|| exit 1`.
