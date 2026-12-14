# POT_Total discriminating read: launch package (eav139, 2026-12-14)

It runs nothing by itself. A submit needs all of the following:

- the director's GO for `connect_potread.sh`'s sha256 and mode;
- a cov2d window whose eav139 token lists `EAV139_EXEMPT_JOBS`;
- the new family `eav139_potread` at every fence.

## What it answers

Our data exposure is Σ POT_Used = 1.057394261158926e21 over the 12 ME FHC playlists. The paper we compare to prints
1.061e21. The question is whether the printed number is consistent with Σ **POT_Total** instead.

- Spec: `../records-20261214/POT-TOTAL-SPEC.txt` (sha256 d8182039…, approved; the rule is frozen).
- Route: **R2**, a direct ROOT open of each data anatuple on a compute node (DIR-RULING-POTREAD-ROUTE-20261214). No
  input is cov2d-protected, so the noatime staging of route R1 is not used.
- No event tree is read, and our normalization does not change: the result is descriptive.

## The verdict rule (as frozen in the spec)

1. **Self-check, which must pass first.** Each playlist's U equals `expected-u.json` (copied from potcheck.json) to
   ≤ 1e-12 relative, and every file opened with a Meta tree holding POT_Used.
   - Else **STOP** ("file set or reader differs from production"): no T anywhere.
   - In that case the TSV's POT_Total column is `-` and the summary carries no T key.
2. **UNDETERMINED** if any file's Meta lacks POT_Total. The count and the paths are reported.
3. **SUPPORTED** if |T − 1.061e21| ≤ 5e17, else **REFUTED**. Either way T, T/U and the per-playlist T/U are reported.

The 1e-12 tolerance is safe. The q2 triage read our 1A with this same loop (`triage/scripts/probe.py` lines 17-25)
and got 8.972756120489265e19, against production's 8.972756120489268e19: 3e-16 relative.

## Files

| file | role |
|---|---|
| `pot_meta_sum.py` | the reader (in the job): Meta sums per file in readset order, the rule above, `potread.tsv` and `potread-summary.json`. Exit 0 SUPPORTED or REFUTED, 3 UNDETERMINED, 4 STOP, 2 input error |
| `sbatch_potread.sh` | the job: clean clone at M plus the BOUND check again, environment hardening (sbatch_f0_member.sh's), PyROOT import check, 16 workers |
| `login_potread.sh` | login step (saul), `bash -s <M> submit <EXEMPT>` |
| `connect_potread.sh` | the fleet's launcher: `submit <M>` or `fetch <PW name>`, each `[--check-only]`. Rendered power and portability blocks |
| `fetch_potread.sh` | read-only fetch of the logs, the bound sums and the two outputs, plus a MANIFEST |
| `fill_potread_pins.py` | generates `readset-potread.tsv` (from `2d-unfolding/playlist_manifests/MEFHC_Data.txt`) and `expected-u.json` (from potcheck.json); fills the BOUND block and the launcher pins; `--check` fails on any drift |
| `fence-build.json` | job_fence_check at build (branch base origin/main 1a0b5963 plus this package): 0 hits over 1818 rows, 36 protected paths, 361 atime files |
| `tests/` | `test_pot_meta_sum.py` (18), `test_potread_login.py` (40), `test_potread_connect.py` (28), `mutants_potread.py` (61) |

Built from the F0 launch package (`lane/eav139-f0-launch-20261214`, PR #2196). Carried unchanged from there:

- the login's cancel, trap, fence, read-back and publish logic;
- the launcher's gates, snapshot, cert check, blinding scan and step;
- the fetch's walk, plain, same, show and MANIFEST.

## The login, in order (each step refuses with STOP)

1. **Arguments and environment.** ENS_DRY_RUN and the Slurm input variables are refused. PYTHONPATH and the other
   PYTHON* variables are cleared before any python runs; the NERSC login sets PYTHONPATH=/opt/nersc/pymon.
2. **Lock and fences.**
   - The submit lock `eav139-potread-submit.lock` is taken by an exclusive mkdir.
   - The queue fence: no eav139_potread job, and no job of ours that EXEMPT does not name.
   - No cov2d job is unended.
3. **PW.** `eav139-potread-<UTC>`, reserved by an exclusive mkdir.
4. **Deploy.** A fresh clone at M, clean, then the BOUND `sha256sum -c` over 10 files: the reader, the job script,
   the two generated files, their two sources, job_fence_check.py, make_readset.py, the protected-path config
   make_readset reads, and setup_salloc_env.sh.
5. **Budget.** iris: 0.5 node-h is at most half the m3246 balance. lfs: at least 1 GiB of headroom. The job script
   copy must match its bound digest.
6. **Just before sbatch:**
   - the queue fence again;
   - `job_fence_check.py --repo <clone> --readset <bound readset>`, which must give rc 0, 0 hits, 1818 rows, 36
     protected paths and no read-mode mismatch;
   - then sbatch `-A m3246 -C cpu -q debug -t 00:30:00 -N 1 --exclusive --no-requeue -J eav139_potread`;
   - then the read-back, which must find one record with that name, account, QOS, time limit and node count, and
     not an array;
   - then SUBMITTED.

The job fence check therefore runs twice: at build (`fence-build.json`, and a test that reruns it on this checkout)
and on the login just before sbatch.

## Deviations from the spec, and limits of the tests

- **Route R2, as ruled, so the TSV has no per-file staged sha256.** There is no staged copy, and hashing 0.9 TiB would
  mean reading every byte. Each row records size and mtime instead.
- **Run it on the fleet.** The real-fence tests and the launcher tests run against this checkout. On a host the power
  predicate does not list, the launcher tests skip by design, so the mutant runner's skip gate refuses there.
- **Two job-script guards have no local test.** The tests stop it before setup because its PW must match
  `/pscratch/sd/j/josephrb/eav139-potread-*`, so these two guards would only show up on a real run:
  - "PW/out exists";
  - the PyROOT import.
<!-- absence-ok: scoping statement about which job-script guards the local tests can reach -->

## Cost

- Budget: 1 CPU debug node, time limit 0:30, at most 0.5 node-h (the spec's figure, about 0.3 expected).
- The read touches only the Meta tree of 1818 files, with 16 workers.
- Lane effort is in the spec.
