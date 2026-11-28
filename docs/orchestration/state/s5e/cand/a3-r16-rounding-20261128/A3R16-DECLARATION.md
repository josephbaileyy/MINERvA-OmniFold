# DECLARATION A3R16: the A3 rounding probe on the 16 reported cells, on data, with signed shifts (2026-11-28)

**By** ibu-chi. **Authority:** Joseph's direct yes, on 2026-11-28 and relayed by the director, to building a data-level
16-cell rounding check before the pscratch purge of about 2026-12-03. The connect waits for its own GO.

**Process:**
- This declaration fixes every reading before any number is computed.
- The package's shas go to the director before anything runs, with one independent read (Grok).
- Then the director binds it.
- Then come cov2d's fresh ack, the sacct/squeue fence, a cert check, and the director's GO for one login session.

**MEASURES:** how far the two A3 rounding perturbations of the data inputs move each of R00–R15, signed, against the
reported total σ and against the cell's cross section; beside it, against the data-bootstrap σ.

**CANNOT AUTHORIZE:** any note wording, any change to an estimator or covariance, any coverage statement, or any
statement about rounding beyond these two perturbations.

## 1. What is fixed already (all at origin/main b2d46f6d; sha256 by `shasum -a 256`, blobs by `git rev-parse`)

**The perturbations are A3's own, unchanged.** s5e's candidate-R assessment wrote one data unfold and two edge-safe
float32-ulp jitters of the stored inputs, with fine-bin membership fixed:
- `/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/data_R_upcast.npz`;
- `…/data_R_jitteredge1.npz` and `…/data_R_jitteredge2.npz`;
- and the 100 data-bootstrap replicas `…/data/boot/boot_b1..b100.npz`.

The 103 files (12,293,996 bytes) are pinned by sha256, size and stat in
`../a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json` (sha256
`93f5f2e1c4dc8d52e30aca642e24fc1b714c1edf8a892f82a204708a2ed8f9dd`, blob `455ec80a55c17c3d2570a660392a40b0eac3e6a3`).

**They perturb the reported central value:**
- `data_upcast_equals_data_R: true` (`../assess_receipt.json`, sha256 `84266e30…`).
- S1-DECLARATION G2 (:181) proves `data_R.npz` = the S1 central = P5, all three `xsec_flat` bitwise equal.
- The note's 16-cell f is that central integrated over R00–R15.

**M16,** the 16 cells over the 65,856-cell fine grid:
- `s1_assemble.functional_matrix(s1_assemble.fine_map(h2_definition.json))`, S1's own integration rule (Σ_f x_f vol_f),
  as FD-STAB builds it (`estimator_stability_analyze.py:234-237`).
- `nd-unfolding/s1_assemble.py`: sha256 `b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7`.
- `nd-unfolding/s5p_stage1_inspect.py`: `26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71`.
- `nd-unfolding/pv-ladder/readouts/h2_definition.json`: `b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89`.
  `fine_map` checks it, and the expanded map's sha256 `930326a3…`.

**The reported covariance and central value:**
- `fd/with-vf/data-product/fd_data_product_vf.json`, sha256
  `1a37b0820017f9e515f6e46dbf4009d0a76ef8f542975654d0c61e0a015d84e8`.
- C_rep = `matrices["C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"]` (its `labels.covariance`: "C_rep, the reported
  covariance").
- f = `f`.
- σ_tot,c = sqrt(C_rep[c, c]).

**The producer's loader and A3's functionals:**
- `nd-unfolding/s5e_analyze_candidate.py`, sha256 `cc00829eb7baf2e64cbeb9165fd89a3ef232c54fdb7d354c3688542d6e73514a`.
  This is A3's producer, the same bytes as at 2f958652. Its `load_fn` is used unchanged.
- `nd-unfolding/s5c_coverage.py`, `e47f0d8f5677f53fe80f8d9d44b461788e0677992574877922b462d0e25ce37c`, unchanged since
  2f958652.
- The frozen contract `docs/orchestration/state/s5c/contract.json`, `d54fd7c9…`.
- `a3_rounding_shifts.csv`, `9ac8f7d8b74f090c28efc9023a21729ef5505090864ee1459fd998667e2c3987`.

## 2. The controls (all must pass, or no reading is computed or written)

- **C-PIN:** every file named in §1 is on its sha256.
- **C-INPUT:** each of the 103 fetched files equals its sha256 and size in `a3_rounding_shifts.json`. The remote
  manifest shows atime unchanged across each read.
- **C-A3:** from the fetched bytes, the producer's own lines (`s5e_analyze_candidate.py:147-151`, with `load_fn`, the
  153-row U and the 100 boots) reproduce the committed 153 values of `a3_rounding_shifts.csv`:
  - each to 1e-12 relative (the exact-equality count is printed);
  - the median and the max to 1e-12 relative;
  - the argmax name exactly (J145).
  - This ties the fetched bytes to the bytes behind the note's 2.6.
- **C-CENTRAL:** M16 · f_up reproduces the data product's f to 1e-12 relative in every cell. This ties the fetched
  central to the reported 16-cell values.
- **C-FINITE:** all inputs and readings are finite, and every σ_tot,c > 0 and f_c > 0.

## 3. The readings (fixed here; descriptive, with no bar and no pass/fail)

Per cell c ∈ R00–R15 and jitter j ∈ {1, 2}:
- **R1:** the signed shift Δ_jc = (M16 · f_jit,j)_c − (M16 · f_up)_c, in cm²/nucleon.
- **R2:** z_jc = Δ_jc / σ_tot,c, signed. Per cell, A3's convention: z_c = max_j |z_jc|. Printed: the median and max of
  z_c over the 16 cells, and the argmax cell.
- **R3:** p_jc = 100 Δ_jc / f_c, in % of the cell's cross section, signed. Per cell p_c = max_j |p_jc|, with the
  median, max and argmax.
- **R4 (beside the note's 2.6):**
  - σ_data,c = the SD (ddof 1) over the 100 boots of (M16 · f_boot)_c;
  - d_c = max_j |Δ_jc| / σ_data,c, A3's own statistic on the 16 cells;
  - the median, max and argmax.
- **The full tables:** Δ_jc, z_jc and p_jc for both j, σ_tot,c, σ_data,c and f_c.

**The pseudo-data reading,** committed beside it and labeled as such:
- FD-STAB's per-cell rounding SD for configuration (e), on a GiBUU-like pseudo-experiment with 51 jitters, over σ_tot
  (`fdstab_r16.py` and `fdstab_r16.json`).
- It is a different statistic: an SD over 52 realizations, not a max of two shifts. It is not data.

## 4. Caveats (they travel with every number)

- **Two perturbations only.** A max over two jitters is one draw of the rounding spread, not its size. FD-STAB's
  51-jitter SD (on pseudo-data) is the spread estimate.
- **The jitters perturb stored inputs** by up to half a float32 ulp, with fine-bin membership fixed (A3's
  construction). They are not every source of numerical noise.
- **σ_tot is not coverage-validated.** It is the reported total σ. The note's tests of the 16-cell intervals
  (`sec5_multidim.tex:119-122` at b2d46f6d) "document an interval shortfall without calibrating coverage", call the
  inflated-covariance check "a consistency check, not a coverage test", and state that an end-to-end test "would also
  need to draw the response and run-period variations". A small ratio says the shift is small against the quoted σ,
  not that the σ is right.
  <!-- absence-ok: restates the note's own sec5_multidim.tex:119-122 at b2d46f6d (quoted), not a new absence claim -->
- **σ_data comes from 100 refit-per-replica data bootstraps,** as A3's.

## 5. The run and the bytes

- **One read-only login-node session:**
  - each file is opened O_RDONLY|O_NOATIME|O_NOFOLLOW, with lstat before and after (size, mtime, inode and atime
    unchanged, or refuse);
  - it streams a tar on stdout;
  - it writes nothing on NERSC;
  - a fail-closed exit leaves no manifest.
- **On the laptop,** the verifier checks every member against the committed pins, then the analysis runs the controls,
  then the readings.
- **Preservation:**
  - the fetched files are kept outside the repo at `~/a3r16-data/<run>/`;
  - their `SHA256SUMS`, the remote `MANIFEST.tsv` and the record are committed.
  - Committing the three data files themselves (2.9 MB), or all 103 (12.3 MB), into the receipt is the director's
    call.
- **0 node-h.** No job is submitted.
