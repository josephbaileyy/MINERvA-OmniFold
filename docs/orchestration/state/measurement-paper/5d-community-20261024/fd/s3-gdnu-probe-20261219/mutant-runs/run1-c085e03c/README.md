# Mutant run 1 of the S3 GDNu probe package, at c085e03c

- Ordered by the director (2026-12-19): a targeted run on an ops slot. It covers keydiff printing a value,
  criterion_ii returning PASS on an incomplete listing, and the launcher gates.
- ops gave a GATED GO for FLEET slot 1 at 15:45:55Z. I started only after eav139's slot-1 END row was in
  hub/mutant-slots.txt.
- Head: c085e03c8d4cf599bc0a4cc31d36b099a62ca2c5. It equalled ls-remote origin/lane/s3-gdnu-probe-20261219, with
  porcelain 0, re-measured at 15:48:19Z.
- Runner: mutants_gdnu_probe.py, sha256 b6c05be18d545dc6c6de40b9b0431004f55a9ae6c96ec25cbcc1a3c628e53533.
- Run: one process, nice 19, BLAS/OMP 1, a private TMPDIR, timeout 1200 s. It used one sparse `git clone --shared`
  and made no NERSC contact.
- 2026-12-19T15:48:26Z to 2026-12-19T15:54:36Z, rc=0.
- Baseline: rc=0. test_gdnu_probe.py ran 44 distinct test names (52 test runs; Criterion inherits Probe's), all ok.
- **66/66 killed**: probe 14, crit 9, connect 37, make 6. The clone was clean afterwards.
- Files: log.txt (the runner's stdout and stderr) and mutants.json (its record).
