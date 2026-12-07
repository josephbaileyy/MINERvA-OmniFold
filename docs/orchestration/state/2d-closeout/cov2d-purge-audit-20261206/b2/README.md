# B″: the last 537 protected files to HPSS (cov2d purge audit, 2026-12-07)

The 537 non-deploy data files (3,264,058,775 bytes) of `cov2d-re2shapes-20261115`, `cov2d-cr-g2r-20261116` and
`cov2d-xk-g2r-20261116`, whose purge window opens 2027-01-11 (see `../README.md`, "Still to archive"). The method is
B′'s, unchanged: template `a1bbb365`, its tests (`../test_cov2d_protected_stream_hpss.py`) and mutants.

- `make_b2.py` builds `list-b2.json` (sha256 `1dd699f9…`) from the rev-2 listing (`listing.json` raw sha256 `c6fe78bc`)
  and `cov2d_protected_stream_hpss_b2.sh` (sha256 `c52df1f3…`); `make_b2.py --check` rebuilds both byte for byte.
- Against B′'s filled script (`da20d814`), exactly these lines differ: the header comment naming the listing (line 7),
  `LANE`, `H` and `R` (lines 25–27, 20261206 → 20261207; B′'s lane and HPSS names exist and the script refuses existing
  names), `LIST_SHA` (line 29) and the embedded list (line 85).
- Run as B′ was: one `ssh … 'nice -n 19 bash -s' < cov2d_protected_stream_hpss_b2.sh` on the director's GO for its
  sha, inside a held cov2d window; the OUT is committed unread.
