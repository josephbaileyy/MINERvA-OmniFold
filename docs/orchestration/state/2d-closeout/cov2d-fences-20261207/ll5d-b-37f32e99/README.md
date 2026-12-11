# cov2d fence of limitation-resolver's LL5D (b) launch package at M 37f32e99, 2026-12-10

<!-- absence-ok: this README records a fence verdict and its plants, each with its output file -->

cov2d's independent fence (FENCE_OUT) of `ensemble-20261207/ll5d-launch-20261209/` (#1916) at M
`37f32e99bdd3b526472479a250dc31033de39362`. No window has been held for this package yet.

- `fence_ll5d_b.py` (e6794588…): the 2026-12-09 draft (76c0f3e4…, trial CLEAR at #1916's head 6be57787), extended
  here so its code-literal scan covers every BOUND row of `ll5d_login.sh`, including the 14 outside the package (the
  `nd-unfolding/ensemble/` wrapper modules, `evw5d.py`, `ess_e/ess_capture.py`, the pilot code, `setup_salloc_env.sh`).
  `ess_capture.SHARED`'s three ESS defaults (`of_inputs_5d.npz` and `bkg_dump.npz` at their protected originals, and
  `s5p-20260926/runs/s2/num/data/data_b-_j-.npz`, whose ancestor is ABOVE the protected `bank_detector`) are allowed as
  exact (file, literal) pairs, because no scanned file calls `ess.stage(`, `evw.run(` or `evw.main(` (gated).
- `fence-out-ll5d-b-37f32e99.txt` (f3ca7fc5…): `FENCE: CLEAR`. The launch table regenerated at the login's pinned
  COMMIT bd11b594 / PRODUCER a08982da equals `tables/SHA256SUMS` (d1bbefd9 / 04cd289e); table paths, built roots and
  code literals vs the 36: none; ancestors ABOVE a protected path below a user root: none; union = the 36; the table's
  fence pin matches; 39 package blobs, all 100644.
- `plants-ll5d-b-37f32e99.txt` (f542e2f7…): 4 new plants off M (a bound literal in `ens_capture.py`, an `evw.run`
  call in `ensemble_data.py`, a new `ess_capture.py` literal beside a protected file, a protected literal in
  `setup_salloc_env.sh`) and the 5 earlier plants off 6be57787, all NOT CLEAR; both baselines CLEAR. The plant commits
  are dangling objects in cov2d's local clone, never pushed.
