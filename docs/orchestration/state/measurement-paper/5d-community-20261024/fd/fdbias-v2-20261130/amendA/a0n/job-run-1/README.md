# A0-N paired recompute, job run 1: RESULT ok (11/11 truths, 201/201 products)

This record holds the run's results. The DECISION that binds §7 v3 and this result is the director's.

## What ran

- **Code:** `connect-a0n-job.sh` (04d0d8bd), `a0n_job.py` (2e3c3e75), `a0n_job.sbatch.template` (e2cad89d),
  `readset-job.tsv` (1e593747), `recompute.py` (b1ec73b4) and `replay.json` (41f0095e). All are at M 803348bb (#1773),
  under the design `../A0N-JOB-DESIGN-20261206.md` and §7 v3 (`../../../AMENDMENT-A-S7-PAIRED-DRAFT-20261206.md`).
- **Submit** (`submit/`), committed unread at 6aa7947c:
  - authority: DIRECTOR-GO-20261206-FDB-A0N-04d0d8bd and cov2d ack ACK-COV2D-FDBA0NJOB-20261206T121330Z;
  - `--check-only` returned rc 0 first (`submit/check-only.txt`);
  - the connect returned rc 0 at 12:14:35Z–12:17:35Z, on AC power;
  - job 62751622.
- **Job:** `fdb_a0n`, debug QOS, 1 node. sacct: `62751622|fdb_a0n|COMPLETED|0:0|143|…|debug|m3246|`. It ran 12:17:36Z–12:19:59Z
  (cov2d's sacct probe, receipt 49bbe1ad), on nid005511.
- **Fetch** (`fetch/`), committed unread at a9cdc5fd:
  - authority: DIRECTOR-GO-20261206-FDB-A0N-FETCH-04d0d8bd and cov2d ack ACK-COV2D-FDBA0NFETCH-20261206T130215Z;
  - the connect returned rc 0 at 13:03:14Z–13:03:58Z, on AC power;
  - it printed `RESULT EVIDENCE OK (4 verified)`.

## Result

From `fetch/OUT-fetch/out/a0n-recompute.jsonl` (sha256 827a3b09…), against the job's own `RESULT ok products=201 seconds=131.5`:

| Truth | Products | PASS |
|---|---|---|
| nominal | 40 | 40 |
| W1, W2, W3 | 20 each | 20 each |
| stage0c_gibuu | 20 | 20 |
| A7_mnvtune, A7_genie_cv, A7_genie_mec, A7_nuwro, A7_gibuu | 16 each | 16 each |
| closure_nuwro | 1 | 1 |

- **Canary:** the 11 canary rows all passed, so the full phase ran (190 rows).
- **Agreement:** the same values hold across all 201 products:
  - bins out of tolerance: 0;
  - mask mismatches: 0;
  - worst ratio to tolerance: 0.0, so |a − ref| = 0 in every bin;
  - |Σa − Σref| / Σref: 0;
  - integrals out of tolerance: 0;
  - X_T finite and positive for every product.
- **Code:** each product's recorded code digests (8, 9 or 11) are known, non-refused versions with the required files
  present.

## The run's own checks

- **STOP lines:** `fetch/OUT-fetch/STOP-LINES.txt` is 0 bytes, `job.err` is 0 bytes and `out/fence-trips.log` is
  0 bytes.
- **atime** (`out/atime.json`):
  - closure_nuwro's atime is unchanged (strict-A);
  - `moved_undeclared` is `[]`;
  - exactly the four declared fine-ρ npz moved (`rho-{genie_cv,genie_mec,gibuu_cv,nuwro_cv}-F.npz`), which resets their
    purge clock.
- **Runtime** (`out/preflight.json`):
  - python 3.11.14, numpy 1.26.4;
  - start method `fork`, all five thread variables 1;
  - inputs: the staged `of_inputs_5d.npz` at its pin, read with O_NOATIME, 32,849,103 rows, axes
    `[pt, pz, eavail, q3, W]`, with `axes` the only object-dtype member.
- **Purge age at submit** (`submit/OUT-submit/purge-age.txt`): 206 inputs, 0 within 7 days. The staged
  `of_inputs_5d.npz` atime is 2026-11-09 23:12Z, and this job did not refresh it.

## Preservation (the director, 2026-12-06: no action now)

- **The original of_inputs_5d.npz** (`07fccc1a…`, 1,548,438,020 B) has HPSS copies:
  - it is listed in `fd/xcov/run/hpss/files.sha256:113`;
  - it is listed in `fd/gencmp-e2/run1/hpss/files.sha256:1` and `fd/gencmp-e2/rerun1/hpss/files.sha256:2`;
  - so a purge of the staged FD-PRR copy (atime 2026-11-09 23:12Z) loses no data.
  - Search: `git grep 07fccc1a… -- '*files.sha256'` @ a9cdc5fd23b6277bea5250f5fd1144ec61603c88.
- **The products and fine-ρ files:**
  - every one of the 205 product and fine-ρ paths in `../readset-job.tsv` is in the embedded file list (8,847 paths)
    of the 11-11 HPSS retention archive (`fd/retention-20261110/hpss-20261111/`, `ARCHIVE PASS`: hash-verified and
    retrieval-checked);
  - the list holds paths only, so the match is by path, not by the readset's digests;
  - Search: each readset path tested against `connect/hpss_atrisk.sh`'s list after `__LIST__` (as a file or under a
    listed directory), 0 missing @ a9cdc5fd23b6277bea5250f5fd1144ec61603c88.
