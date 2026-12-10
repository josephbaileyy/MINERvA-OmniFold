# fig_arrays-20261209: the fig2/fig3 subset of the release fig_arrays.npz (cov2d, 2026-12-09T21:55:30Z)

File: fig_arrays_fig2fig3.npz
  sha256 1c5072b3f2f55303fce72fa7bf8f5a45d77cd22d8fee849f4ecc0a30f9eae98e
  size   4168 bytes
Parent: fig_arrays.npz sha256 72394a2b4eff9f14b01903ff97525bcb690c2adee58ccaf573a8d95139b415b8 (639694 bytes; ~/cov2d-work/bprime-run/a/in/; manifest publication/release/figs/_data/fig_arrays.npz.manifest.json)
Keys (exactly 8; dtype shape):
  W_edges float64 (7,)
  eavail_edges float64 (8,)
  gen_GENIE+MEC float64 (7, 6)
  gen_GENIE-CV float64 (7, 6)
  gen_GiBUU float64 (7, 6)
  gen_NuWro float64 (7, 6)
  hData2D float64 (7, 6)
  hGenCV2D float64 (7, 6)

Scope (the director's GO, 2026-12-09): make_figs.fig2 (the note's Fig. 7, figures/paper_fig2_joint.pdf) and fig3 read only these keys.
fig1 and every cov_* array stay out: cov_total/cov_stat are the paper covariance, whose manifest source paper_cov
(/pscratch/.../2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV.root) is EQUAL to one of cov2d's 36 protected paths.
The 8 arrays' sources (xsec_5d, excess_eavail_W, the s5p genfig roots) relate to none of the 36.

Made by: /Users/josephbailey/miniconda3/bin/python3 -I -B make_subset.py <parent> fig_arrays_fig2fig3.npz   (numpy 1.26.4; checks the parent sha first)
Check:   python3 -I check_subset.py fig_arrays_fig2fig3.npz 1c5072b3f2f55303fce72fa7bf8f5a45d77cd22d8fee849f4ecc0a30f9eae98e [--parent <parent>]
  key set == exactly the 8, numeric dtypes, allow_pickle=False, sha256; with --parent: each array byte-equal to the parent's.
  Result here with --parent: SUBSET CHECK: OK. Negative tests (extra cov_total, a missing key, a changed value, a wrong sha): each exit 1.

Sums:
  1c5072b3f2f55303fce72fa7bf8f5a45d77cd22d8fee849f4ecc0a30f9eae98e  fig_arrays_fig2fig3.npz
  f9e494fb0459e361ea9c2b9578245cab83208ce92471f34c2353f0e400beac6b  make_subset.py
  f104f969849acf04e8c13c8c742625bdde0f0da9baee426c1a729881ed46265b  check_subset.py
