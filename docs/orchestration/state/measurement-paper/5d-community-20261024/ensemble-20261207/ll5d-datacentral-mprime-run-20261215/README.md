# LL5D data-central M' run (fs4-readout, 2026-12-15)

The run and fetch OUTs of the data-central M' check (package `../ll5d-datacentral-mprime-20261213/`), each
committed byte for byte before it was read.

- `run-20261215T120012Z/`: `connect_dc.sh` 30579b8f at M 0d8b9e03, run mode, under DIR-GO-DC-MPRIME-20261214 and
  cov2d token ACK-COV2D-DCMPRIME-20261215T115933Z (fence_dc 82bc79f8 at 0d8b9e03, out b87df57f, CLEAR). Check-only
  rc 0 first; one connect 12:00:12–12:03:43Z, ssh_rc 0. It submitted main 63235168 (ensdcm_main) and repeat
  63235169 (ensdcm_repeat, afterany). Both ended COMPLETED 0:0 (cov2d's sacct at 16:24:24Z).
- `fetch-20261215T162557Z/`: the same launcher in fetch mode, under DIR-GO-DC-MPRIME-FETCH-20261215 and cov2d
  token ACK-COV2D-DCMPRIMEFETCH-20261215T162509Z (zero reserve; released 16:28:10Z). Check-only rc 0 at
  16:25:51Z; one connect 16:25:57–16:26:08Z, rc 0. It ran from the same clean run tree at M 0d8b9e03, while
  cov2d's fresh fence for this window ran at main 616bca83. `connect_dc.sh` is 30579b8f at both commits, and both
  fences are CLEAR (out b87df57f at 0d8b9e03, out 171b502d at 616bca83).
- `fetch-20261215T162557Z/VERDICT.txt`: `verdict_dc.py` (file sha256 e7aea6dc, from the run tree at M) on the
  committed fetch `s.out` (file sha256 d86c70e4): **DC-VERDICT PASS**, rc 0, on main and repeat.
