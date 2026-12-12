# ORDER 3 binding: design notes (LR, 2026-12-11 ~22:05Z)

**Superseded (2026-12-12):** these are the r0 notes of 2026-12-11. The design that governs is ORDER3-BINDING.md r1 (staged inputs, C-ORIGINALS, the deploy clone, two connects). Kept as the dated record.

## What consumers need (re-measure at binding time)
- PV 2k prep: nd-unfolding/pv-ladder/config.json:49-65 reads s5p gen5d_fluxfix/{genie_cv,genie_mec,nuwro_cv}_xsec5d_full.npz and
  gibuu_cv_xsec5d_fluxfix.npz; Tune v1 = gen5d/mnvtune_v1_xsec5d.npz (bf7bd278). At 139, the 2k config points to the NEW dir.
- F1 needs the GENIE v3 conversion at 139 (gen5d_v3.py) -- check whether order 3 owns it (declaration §2 "F1 has left the core").

## Steps (one compute debug job, a DECLARED DEVIATION from "login, 0 node-h")
1. NuWro re-flatten p1..8 + supp at macro f4d79dac, with C-NULL: macro 01e89fb2 on p1 must be bitwise 385d5ba6 (and supp 2a4ad552).
2. gen_to_xsec5d.py --generator {genie_cv,genie_mec,nuwro,gibuu} --genie-dir G --out NEW/gen5d/<g>_xsec5d.npz
   (--nuwro-flat5d-glob NEW/gen5d/nuwro_flat5d/nuwro_flat5d_p*.root --nuwro-raw-glob G/work_nuwro_p*/nuwro_p*.root).
3. fluxfix: gen5d_flux_reweight.py reweight --generator {genie_cv,genie_mec,nuwro} with --out-dir NEW/gen5d_fluxfix
   --gen5d-dir NEW/gen5d --gen5d-tree <code export>; phi_t: COPY the recorded phi_t.npz (bbcbade3) + phi_t.json (145f5b2c)
   into NEW/gen5d_fluxfix, sha-checked; `phi-t` EXCLUDED (test that it is unreachable).
4. supplement: gen5d_flux_supplement.py HARD-CODES OUT=S5P/gen5d_fluxfix (no CLI override) -> running it as-is would
   OVERWRITE the 135 products. Needs a wrapper that sets gfs.OUT/SUPP/FLUX_SUPP/GRAPHS_*/SUPP_FILES (and gfr.S5P/DEFAULTS)
   before main(), with the supp raw inputs read from S5P/gen5d_fluxfix/supp/{genie_cv,genie_mec} (gst, unchanged)
   and the NuWro supp from the NEW re-flatten. A test asserts that nothing under S5P is opened for write.
   Commands: supplement --generator {genie_cv,genie_mec,nuwro}; gibuu; marginals?; receipt.
5. Tune v1: s5p_mc_truth_pred.py --npz A1 (eav139-b1-run2/out/of_inputs_5d_v2.npz 3fcf34c2) -> NEW/gen5d/mnvtune_v1_xsec5d.npz.
6. Envs: root_6_28 conda python for 2-5; setup_nuwro.sh 15007d6f (CVMFS nuwro v21_09_1 e20-debug) for 1.

## Fence / purge
- Read set: pscratch only; test against binding3/protected-list.txt (8573f1f7). No CFS.
- PURGE (12-06 atime): genie_mec, xsec_graphs, work_gibuu_arr 12-17; gen5d, fluxfix 12-18; genie_cv, flux 12-19.
  Run before 12-17, or stage from HPSS eav139-a9-raw-20261206d.tar (3352e242). The in-job PURGE-AGE gate is per U1.
- NEW dir: /pscratch/sd/j/josephrb/eav139-order3-<date>/ (refuse if it exists).

## Templates found (2026-12-11 ~22:10Z)
- measurement-paper/phase1/mp3b/mp3b_job.sh (a699b9b5, tracked) = the sbatch shape: QOS shared -c 8; one COPY of setup_nuwro.sh
  per task under $D/env/<task>; `root -l -b -q "$FLAT(\"in\",\"out\")"`; "no set -u" (it aborts UPS/conda); refuse
  if $D/gen or $D/out exists; then conda root_6_28 (Miniforge 24.10.0 hook), unset PYTHONPATH, TMPDIR=$D/tmp, python build.
- measurement-paper/phase1/mp3b/mp3b_build.py = the driver shape: imports gfr (gen5d_flux_reweight) + sup
  (gen5d_flux_supplement) and calls their FUNCTIONS (read_th1, flux_weights, r_of, build_weighted_nuwro, SigmaCC,
  g5.extract_nuwro) with its own --out, reading the frozen S5P files read-only -> avoids sup's hard-coded OUT.
  An order-3 driver could do the same per generator (main + supplement merge = the *_full.npz), or run cmd_* with the
  module globals redirected. Decide by diffing cmd_reweight/cmd_supplement/cmd_gibuu against what the 135 receipts did.
- MP-3b C1 parity (the same macro on frozen p1 + supp) is EXACTLY order 3's C-NULL: reuse it.

## Driver design (r0, ~22:15Z)
- Thin wrapper `eav139_order3_build.py` that imports gfr + sup UNCHANGED (code export at M) and, before any call, sets:
  gfr.DEFAULTS["gen5d_dir"]=NEW/gen5d, ["gen5d_tree"]=EXPORT, ["out_dir"]=NEW/gen5d_fluxfix; sup.OUT=NEW/gen5d_fluxfix;
  sup.SUPP_FILES["nuwro"]=NEW/gen5d/nuwro_flat5d/nuwro_supp_flat5d.root (the re-flatten); GENIE supp gst, FLUX_SUPP,
  GRAPHS_50/100 stay at the frozen S5P/gen5d_fluxfix/supp (READ-ONLY, sha-checked against the 135 receipts).
- Order: re-flatten (UPS env) -> gen_to_xsec5d x4 -> Tune v1 -> copy phi_t.{npz,json} (sha bbcbade3/145f5b2c) into
  NEW/gen5d_fluxfix -> gfr reweight x3 (genie_cv, genie_mec, nuwro) -> sup supplement x3 -> sup gibuu -> receipts.
  sup.cmd_supplement reads OUT/<key>_xsec5d.npz (the reweighted <50) and writes OUT/<key>_xsec5d_full.npz; cmd_gibuu
  reads G/work_gibuu_arr/task*/FinalEvents.dat + the gibuu_flux, and writes OUT/gibuu_cv_xsec5d_fluxfix.npz.
  sup line 299 reads gen5d_dir/mnvtune_v1_xsec5d.npz (diagnostic) -> Tune v1 BEFORE the supplements.
- Tune v1: s5p_mc_truth_pred.py --npz A1 --expect-npz-sha256 <A1 full sha from binding-u1 records> --out NEW/gen5d/mnvtune_v1_xsec5d.npz.
- WRITE FENCE: the wrapper patches builtins.open/np.savez/ROOT RECREATE? Simpler: run as-is but assert, before and after,
  that every frozen S5P product's sha is unchanged (snapshot list from gen5d-build.json + gen5d-fluxfix*.json), and
  that NEW is the only dir created. Plus a laptop test: monkeypatched sup/gfr writers record their paths; all are under NEW.
- C-NULL set: (a) macro 01e89fb2 on p1 + supp == 385d5ba6 / 2a4ad552 (MP-3b C1); (b) optional: the 135 rebuild of genie_cv
  with MASS 0.135 is NOT possible without a code change -> skip; instead (c) 139 vs 135 diff summary per product (descriptive).
