D01 FLEET-POWER CENSUS (infra-247, 2026-12-14; ruling DIR-RULING-MIRROR-FLEETPOWER-20261214)

Question: which mutant runners copy a partial mirror of the repo that lacks docs/orchestration/fleet-power/
(added by 19b51cd5d, 2026-12-13), and does each runner's baseline pass?

Scope
- Repo head: 8dddd1e057835d1b092cffc4fa487af0c3576c09 (a detached temporary worktree, removed afterwards).
- Runners: `git ls-files 'docs/orchestration/state/**/mutants*.py'` = 156. Dropped by name: 21 protected
  paths (cov2d / ibu-coverage / t2a / g2r / regrade) and 3 covfix paths. 132 rows are in census.tsv.
- census.tsv has one row per runner: owner (the PR branch that added the file; INFERRED, not a lane
  register), whether the runner's package has files that load render_power, mirror method, whether the
  mirror holds fleet-power/, the baseline result, a D01 flag, and the runner's own baseline or error line.

Method
- Mirror method is STATIC (regex over each runner and over the kit it imports): clone / worktree = the full
  tree, which holds fleet-power/; copytree / filelist / archive with path lists = a partial copy. Every
  partial copy in a render_power package was checked by hand: none copies all of docs/ or docs/orchestration/.
  "unknown" = static reading could not tell.
- Baselines: no runner has a baseline-only flag (`--only` takes real mutant names). Each of the 56 runners
  with a __main__ and a baseline line ran from its own directory and was KILLED (recorded process group) at
  its first baseline line, after that line's verdict was captured. Serial, nice 19, BLAS threads 1, a private
  TMPDIR per runner, 180 s cap each. Inside a network namespace with no outside network (ssh and https
  tested to fail inside). Drivers: d01_baselines.py sha256 851a28e8215f80ab0a50131b8a314a46752b24d5d28ac52aafa3f2399d44878f
  (runners 1-36), d01_baselines_resume.py sha256 812c69fac89004dfc7813ce7de9aa68d59fb47ebe2b625bd62a5e7a1ab1e51b0
  (runners 37-56; planted test PASS before use); table builder sha256
  e7eae6da8c936fd6c63e1c40f74515ee646c4192e0c9355cfc1a257330c89cd9. Drivers are not committed (scratch tools).
- Paused at runner 37/56 for cov2d's RESTORE campaign (ops), resumed 10:33Z on ops' GO-COND, ended 10:42Z.
  Runner 37 (v3e/card-read/mutants-crd.py) was interrupted and re-run from scratch on resume.

Result (132 rows)
- Baselines run: 56. PASS 31, FAIL 18, exit before a baseline line 6, NO-BASELINE-LINE 1 (not run).
- Not run: 46 "not a runner (no __main__)" (mutant tables or kit modules); 30 "no baseline-only mode"
  (no baseline line in the runner's own source; their gate is a full first-mutant run; the owner column
  names who would run it).
- Mirror: 15 full tree, 50 partial copy, 7 no repo copy, 60 unknown. No runner copies fleet-power/ by name.
- D01 flags (14, all in render_power packages):
  * 12 "partial mirror lacks fleet-power/": arrays-a mutants_arrays_a, copy mutants_ensemble_copy, f0/stage
    mutants_f0_stage, stage0fetch and tapestage mutants_tapestage, and 7 verify-arrays runners (static only;
    those 7 have no baseline-only mode).
  * 2 "baseline did not pass" with a full-tree mirror: ll5d-datacentral-mprime mutants_dc (needs --clone and
    --head) and refree-leg mutants_refree_leg (IndexError: it expects arguments). These are invocation
    failures in the census, not evidence about fleet-power.
  Per ops' GO-COND these are FAILs to report, not fixed inside the census.

Incidents (recorded by director and ops)
- Three runners ran their mutants to completion: fdbias-v2 d1/mutants_fdbias_d1.py, o4/mutants_fdbias_dcheck.py,
  step0/mutants_fdbias_step0.py. They print "baseline  passes" in lowercase without flush, so the line stayed
  buffered until they exited. Only their last lines were kept (in census.tsv): MUTANTS 16/16, 20/20 and 30/30
  killed, survived none. These are census runs, NOT receipts for any lane. The resume driver adds
  PYTHONUNBUFFERED, a case-insensitive baseline match, and a kill on any mutant line seen before a baseline line.
- mutants_imd.py, killed at its baseline line, left a registered git worktree under the census TMPDIR. It
  was clean, with no branch and no process, and was removed with `git worktree remove`. Runners that make
  worktrees can leave them when killed early.
- The first static pass read three covfix runner files as regex input only (aggregate counts, nothing shown).
  Those files are excluded from the table.
