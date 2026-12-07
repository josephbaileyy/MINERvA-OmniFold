#!/usr/bin/env python3
"""Arithmetic for the ensemble declaration (EST: arithmetic on recorded inputs, not measurements).
Inputs: member sizes from f32-console.txt (weights.npz zip listing); rates from the cited records."""
ROWS = 32_849_103
F64, F32 = 8 * ROWS, 4 * ROWS                      # one weight column, bytes
KIN = 6 * 4 * ROWS + 4 * ROWS + ROWS + 8 * ROWS    # entry u4 + 5 truth f4 + fine_index i4 + reco_partner b1 + w_prior(CV) f8
GPU_RATE, CPU_RATE = 0.028559, 0.0228              # gpu-timing REPORT.md:22; S1-REPORT.md:134
FIXED = {"central": 1, "seeds": 80, "universes": 175, "laterals": 10, "C_resp": 11, "run periods (C_PL)": 34}
print(f"weight column: float64 {F64/1e9:.4f} GB, float32 {F32/1e9:.4f} GB; kinematics once {KIN/1e9:.4f} GB")
for N in (50, 500, 1000):
    cols = N + sum(FIXED.values())
    reruns = cols - 1                               # the central's weights exist (EVW5D attempt 2)
    print(f"N={N}: columns {cols}; float64 {(cols*F64+KIN)/1e9:.1f} GB, float32 {(cols*F32+KIN)/1e9:.1f} GB; "
          f"capture unfolds {reruns}: GPU {reruns*GPU_RATE:.1f} node-h EST (CPU {reruns*CPU_RATE:.1f})")
    print(f"      held-out tunes, N at each of G18, AR23: {2*N} unfolds, GPU {2*N*GPU_RATE:.1f} node-h EST at the data rate")
PE = {"F0 rows 1-6 (8,545)": 8545, "LL5D products (454 null roles + 1,200 toys + 8 extras)": 1662}
tot = sum(PE.values())
print(f"pseudo-experiment reruns {tot}: EST {tot*GPU_RATE:.1f} GPU node-h if the data rate held (NOT on record); "
      f"recorded CPU rates: A7 0.0250 (207.899/8323), LL5D 0.0305 (50.357/1649)")
print(f"  CPU EST at the recorded rates: {8545*0.0250 + 1662*0.0305:.1f} CPU node-h")
print(f"union-grid histogram, hadronic axes kept: 17 x 16 x 7 x 7 x 6 = {17*16*7*7*6} cells, {17*16*7*7*6*8/1e6:.2f} MB float64;"
      f" x2 (unfolded and truth) over {tot} PE products: {2*tot*17*16*7*7*6*8/1e9:.2f} GB")
