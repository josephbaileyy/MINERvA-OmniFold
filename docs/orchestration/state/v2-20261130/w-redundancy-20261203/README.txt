W-REDUNDANCY CHECK (the director, 2026-12-03; item 5 before posting). Lane: ibu-chi. LOCAL only, no NERSC contact.

Question: how much information beyond (pT, p||, q3) does truth W carry in our binning?
Hypothesis (rewrite-helper): at truth Enu = p|| + sqrt(q3^2 - pT^2), so W_true ~ f(pT, p||, q3; M).

INPUT
  of_inputs_5d_v2.npz, run1's A1 output (local fetched copy, ~/eavail139-draft/binding1/connects/fetch2-20261202/out/),
  sha256 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f, equal to receipts/fetch2-20261202/manifest.txt
  (#1658). The protected original of_inputs_5d.npz was not opened (the script refuses that basename).
  Columns from the file's own schema: axes.npy = ['eavail', 'q3', 'W'] (read from its pickle opcodes, never unpickled),
  and MCgen = column_stack([truth_pt, truth_pz, *truth_extras]) (nd-unfolding/eavail139_patch.py), so
  MCgen = [pt, pz, eavail, q3, W]; edges_0..4 equal s5p_stage1_inspect.FINE. Keys read: axes, nedges, edges_0..4,
  MCgen, pass_truth, w_truth.
  Truth definitions: W = CVUniverse::GetTrueExperimentersW (struck-nucleon M, Q2exp = 4 Enu Emu sin^2(theta/2));
  q3 = PlotUtils Getq3True = |k - k'| (generator neutrino direction; gen_to_xsec5d.py q3_true replica).

CODE   w_redundancy.py  sha256 adc626a454a22f68abee50f1cc615d15ab6a0144f9bb6870590e250fcbb06852
RUN    nice -n 10, OMP/OPENBLAS/VECLIB threads 1, python3 -I -B; 1,000,000 events drawn uniformly without replacement
       from the 32,846,302 pass_truth in-grid rows (of 32,849,103); w_truth-weighted. Seed 20261203 (primary,
       result-seed20261203.json.txt) and 20261204 (stability, result-seed20261204.json.txt). Both rc 0, stderr empty.
       M_bar = (1.5 M_n + M_p)/2.5 = 0.939048 GeV (CVUniverse.h M_nucleon).

S1  W_pred = sqrt(Mbar^2 + 2 Mbar (Enu - Emu) - 4 Enu Emu sin^2(theta/2)), Enu = p|| + sqrt(q3^2 - pT^2)
    (seed 20261203; seed 20261204 in brackets)
      defined for 99.84% of events (q3 < pT in 0.157%: the beam-axis vs generator-direction break)
      RMS dW 0.0059 GeV [0.0060], median |dW| 0.0015 GeV, 99th pct |dW| 0.025 GeV [0.025], mean dW -0.0001 GeV
      R^2 0.999968 [0.999968]
      same fine (5D) W bin: 99.51% [99.51%]; same side of the sixteen-cell W split (1.8 GeV): 99.95% [99.94%]
    The (Mbar + nu)^2 - q3^2 form gives RMS 0.0062 GeV, R^2 0.999966, 99.44% same fine W bin.

S2  W, conditioned on the (pT, p||, q3) CELL                          5D grid (14x16x7)   sixteen-cell (2x2x2)
      variance of W explained by the cell                              0.568 [0.568]        0.462 [0.463]
      W-bin entropy not fixed by the cell, H(Wbin|cell)/H(Wbin)        0.459 [0.460]        0.363 [0.363]
      weight in the cell's modal W bin                                 0.624                0.920
      median within-cell W 68% width / the W bin width                 0.95 [0.95]          0.17 [0.17]
      W boundaries inside a cell's central 98% (weighted mean)         2.05 [2.06]          0.85 [0.85]
        sixteen-cell: 85% of the weight sits in (pT, p||, q3) boxes whose central 98% straddles W = 1.8;
        the two pT < 0.7, q3 > 2 boxes have W < 1.8 fraction 0.000 (the four unreported H2 boxes [2],[6],[10],[14]
        are those pT < 0.7, q3 > 2, W < 1.8 boxes); per-box detail in result-*.json.txt "sixteen_cell_boxes".

S3  E_avail control, same cells                                       5D grid             sixteen-cell
      variance explained                                               0.374 [0.375]        0.250 [0.252]
      E_avail-bin entropy not fixed by the cell                        0.611 [0.609]        0.616 [0.613]
      boundaries inside central 98% (weighted mean)                    4.69 [4.70]          1.00 [1.00]

READING
  Pointwise, W_true is a function of (pT, p||, q3): with no new degree of freedom it reproduces W to 6 MeV RMS and puts
  99.5% of events in the same 5D W bin (99.95% on the same side of the sixteen-cell split). The residual 0.5% is the
  expected per-event-M / Q2exp / beam-axis breaks. What W adds in the binning is a finer partition of (pT, p||, q3)
  space WITHIN its cells: the cell leaves 46% (5D) / 36% (sixteen-cell) of the W-bin entropy unfixed, against 61% / 62%
  for E_avail, which is not a function of those three.

ONE SENTENCE (for rewrite-helper):
  Truth W carries essentially no information beyond (pT, p||, q3): recomputed from those three alone it matches to
  6 MeV RMS (R^2 = 0.99997) and lands in the same W bin for 99.5% of events (99.95% for the sixteen-cell split). In
  our binning the W axis therefore only re-slices the (pT, p||, q3) cells more finely (the cells alone leave 46% of
  the 5D W-bin entropy and 36% of the sixteen-cell split unfixed, versus about 61% for E_avail), rather than adding an
  independent variable.
