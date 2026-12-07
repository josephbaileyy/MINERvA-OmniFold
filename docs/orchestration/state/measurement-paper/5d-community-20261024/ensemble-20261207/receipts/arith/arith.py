#!/usr/bin/env python3
"""Arithmetic for the ensemble declaration, revision 2. Everything here is EST: arithmetic on recorded inputs, not a
measurement. The inputs are the weights.npz member sizes (receipts/f32/f32-console.txt) and the rates and counts of the
cited records."""
ROWS = 32_849_103                                   # the central npz's pass_truth rows (appD; EVW5D)
F64, F32 = 8 * ROWS, 4 * ROWS                       # one weight column, bytes
KIN = 6 * 4 * ROWS + 4 * ROWS + ROWS + 8 * ROWS     # entry u4 + 5 truth f4 + fine_index i4 + reco_partner b1 + w_prior f8
GPU = 0.028559                                      # GPU node-h per data unfold, seconds_unfold proxy (gpu-timing REPORT.md:22)
GPU_STEP = (507 / 411.25, 528 / 411.25)             # step wall over seconds_unfold (REPORT.md, tier3-design)
# data classes (A) and the kinematics table each reads: one table per input digest (director's ruling 1)
A = {"central": (1, "central"), "seeds": (80, "central"), "universes": (175, "central"),
     "laterals": (10, "10 lateral dumps"), "C_resp": (11, "11 species dumps"), "run periods": (34, "4 period dumps")}
EXTRA_TABLES = 10 + 11 + 4                          # upper bound: each extra table <= the central's rows
print(f"column: float32 {F32/1e9:.4f} GB, float64 {F64/1e9:.4f} GB; one kinematics table <= {KIN/1e9:.4f} GB")
print(f"kinematics tables: 1 central + {EXTRA_TABLES} more (upper bound {EXTRA_TABLES*KIN/1e9:.1f} GB extra)")
for N in (2000,):
    cols = N + sum(n for n, _ in A.values())
    kin = (1 + EXTRA_TABLES) * KIN
    for name, b in (("float32", F32), ("float64", F64)):
        print(f"N={N}: {cols} columns, {name}: {cols*b/1e9:.1f} GB + kinematics <= {kin/1e9:.1f} GB = <= {(cols*b+kin)/1e9:.1f} GB")
    caps = cols - 1                                 # the central's weights exist (EVW5D attempt 2)
    lo, hi = caps * GPU * GPU_STEP[0], caps * GPU * GPU_STEP[1]
    print(f"  capture unfolds {caps}: {caps*GPU:.1f} GPU node-h at seconds_unfold, {lo:.1f}-{hi:.1f} at step wall (proxy)")
    print(f"  held-out tunes, {N} at each of G18 and AR23: {2*N} unfolds, {2*N*GPU:.1f} GPU node-h proxy at seconds_unfold,"
          f" {2*N*GPU*GPU_STEP[0]:.1f}-{2*N*GPU*GPU_STEP[1]:.1f} at step wall; union_xsec side files {2*N*79968*8/1e9:.2f} GB")
PE = {"F0 rows 1-6": 8545, "model spread beyond F0 row 3 (4 generator unfolds)": 4,
      "LL5D (454 null roles + 1,200 toys + 8 extras)": 1662}
tot = sum(PE.values())
print(f"pseudo-experiment and fake-data reruns {tot} (digest-deduplicated): {tot*GPU:.1f} GPU node-h IF the data proxy held"
      f" ({tot*GPU*GPU_STEP[0]:.1f}-{tot*GPU*GPU_STEP[1]:.1f} at step wall)"
      f" (NOT on record); recorded CPU: A7 0.0250 (207.899/8323), recovery B 0.0232 (6.435/277), LL5D 0.0305 (50.357/1649)")
UC = 17 * 16 * 7 * 7 * 6
with_truth = tot - 108                      # draft B: 108 members lack xtrue_flat (100 LL5D stat, 4 LL5D control, 4 PV data-prior)
print(f"union array: {UC} cells, {UC*8/1e6:.3f} MB float64; PE side files {tot} x union_xsec + {with_truth} x union_xtrue"
      f" (EST) = {(tot+with_truth)*UC*8/1e9:.2f} GB; data side files: {2000+311} x {UC*8/1e6:.3f} MB = {(2311)*UC*8/1e9:.2f} GB")
