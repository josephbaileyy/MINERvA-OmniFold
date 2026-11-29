# IBUCOV-F-BINDING-1: the pilot package (purge, stage, pilot, fetch-pilot)

This is the director's binding for the pilot stage of `IBUCOV-F-DECLARATION.md` in this folder, written by
tier3-design. It covers four connects, and each needs its own GO. The bulk run is not covered: its drivers and cap come
in a later package, after the pilot's reprice.

## What is bound

**M** = `199c524a8930237d6c0e1b49460f779a35e9fb2c`, the merge of #1486 (lane head
`29f0216ed1c47f688221aaa09df50bd530383c24`). Every connect runs from a clean, detached checkout of M. The director
computed each sha256 with `git show 199c524a:… | shasum -a 256`:
- `IBUCOV-F-DECLARATION.md` `64f5e3448516397dd5d3013e9913122ecd78eeda854de4922d809c238958dfc8`, including §15
  amendments 3 (the lane-share rate for reprice rule 1, the director's ruling of 2026-11-28) and 4 (the laterals'
  copier, the namespace `ibucov-f-run1`, a flat `out/` with `SHA256SUMS-<job>`, confirmed 2026-11-29);
- `ibucov_f_connect.sh` `2fbd339427f7d63e289521e8ea113abb7af0a849ef6fb8831a7b7969f3afa74e`;
- `ibucov_f_remote.py` `38eb409945a03f1d807d3e6502ea4e39caf1605ed065b68d9dd30e1675e8e729`;
- `ibucov_f_decide.py` `b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34`;
- `ibucov_f_jobs.py` `0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327`;
- `ibucov_f_readout.py` `eaadc323098b18f8a93b450186e3ed1daf56a1c8a3ffe40b8737bb36c08acb6c`;
- `ibucov_f_unit.py` `1da3097d402f106ee860d04d5f8ea5ebe70c9e668aae75af87e79ce9e1d022d4`;
- `config.json` `aabae6a4e94cceb227a2c85853955079de3f63f6920f10dfa3f136d3bf141c1d`.

The receipts are in `receipts/binding-20261129/`:
- binding tests: 53 OK, and 75/75 mutants killed on the final bytes;
- core tests: 60 OK, and 98/98 mutants killed on the guarded runner `af6f5fe7` (it exits 7 unless its class list
  equals the test file's TestCase classes);
- two Grok reads, with no BLOCKER or MAJOR after the fixes (`POSTREAD-CHANGES.md`);
- the frozen OmniFold grade-R record, `of_grade_r.json.txt`, `195143e6…`.

## Review

The director read `ibucov_f_connect.sh` in full at both heads:
- **Local gates:** the helpers and config by sha; HEAD = M, clean, on origin/main; a regular, non-symlink submission
  log; the namespace regex; a cert check with pipefail (fixed after the review) needing more than 1800 s; and OUT_DIR
  claimed with mkdir.
- **The fence:** sacct without -s, plus squeue, on every mode.
- **Exit codes:** distinct, with no trap or kill.
- **The pilot:** a noclobber job-script write, then `sbatch --parsable`, then logging the job id or exiting 7.
- **The fetch:** the pilot's state is compared as a string, and the products are checked by digest.

**Thread environment.** The pilot verdict compares by digest and booleans, plus elementwise node-to-node ratios. It does
no linear algebra, and test_pilot_verdict_is_thread_env_independent shows byte-identical output with and without thread
variables. The grading steps (freeze and readout) keep amendment 2's refusal of thread variables, and they belong to the
later package. The node job sets OMP 64 and MKL, OpenBLAS and NumExpr 1, as IBUB's committed units did.

## What each GO covers

From the clean, detached checkout of M, with `IBUCOVF_LOG` set:
1. `bash …/ibucov_f_connect.sh purge <OUT> 199c524a8930237d6c0e1b49460f779a35e9fb2c`: stat only, 0 node-h. It runs
   before cov2d's ack, and its stat.tsv feeds stage.
2. `… stage <OUT> <M>` with `IBUCOVF_STAT`: the quota check (≤ 90 %), the deploy clone at M, and the O_NOATIME and DTN
   copies. 0 node-h.
3. `… pilot <OUT> <M>`: one job, `ibucovf_pilot`, 00:30:00, holding 0.5 node-h.
4. `… fetch-pilot <OUT> <M>`: sacct shows COMPLETED, the 19-file O_NOATIME tar is fetched, then the pilot verdict and the
   reprice. 0 node-h.

**Preconditions, before any of these:**
- cov2d's condition-(b) guard (`cov2d_condb_guard.sh`) must list `ibucovf_` in FAMILIES, with its sha sent to the
  director and merged.
- Every lane's fence must know `ibucovf_`. The director announces it.
- For each connect: a cert with more than 30 minutes left; cov2d's fresh ack (except purge, as the declaration says);
  and the director's GO.
- For the pilot GO: the director re-reads m3246's balance and subtracts what 11-29's sessions actually charged (PTMC, B3
  run 6, A3R16, geanttw).
- No (F) connect on 2026-11-29. The first is expected on the next cert.

**Stops (amendment 3, §5).** Any one of these stops the study:
- a kind's lane-share rate is above 1.25 × upper;
- bulk held plus the pilot's charge is above 56.4 node-h;
- a pilot control fails (C-FETCH, C-COMPLETE, C-MAP, C-SEED45, C-X01, C-NULLU).

On a stop, nothing is rerun. A diagnostic proposal goes to the director.

**Not covered:** the bulk; any second pilot; any write outside the namespace; CFS; HPSS.

## Budget

- The pilot holds 0.5 node-h, charged at elapsed × max(1, billing/256).
- The study's cap is 56.4 node-h (23.2 % of the 242.9 read at 14:14Z on 11-28), under half the balance, so the
  director's delegation covers it.

## Disclosure rule

cov2d's condition 3 applies. No IBU grade, count, label or "APPROXIMATE…" outcome word appears in shared text outside
the ibu-coverage folders, and none reaches tune-generator, whose read ban covers fd/ibu-coverage-f-*/.
