# The DEF 139 generator arrays, gathered (2026-12-22)

**PRELIMINARY, not released.** `refs.json` lists every array and its sha256. The arrays are on local disk only, under
`/home/agent/ibu-chi-data/gencmp139-refs/refs/`, and are not in this repository.

`nd-unfolding/fd_gencmp139.py refs` read the two verified copies from NERSC (carbon: `gencmp139-20261222T044554Z`; hydrogen:
`gencmpH139-20261222T065712Z`). It checked all 49 variants (33 carbon, 16 hydrogen) against the digests their own jobs recorded, and it
carried no caveat forward: the hydrogen job compared everything it had to compare at 135.

This step only gathers arrays. The comparisons themselves (`ch`, `defs`) wait for version 2's result and the director's go-ahead for the first number.
