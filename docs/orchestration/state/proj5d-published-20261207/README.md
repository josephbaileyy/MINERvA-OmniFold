# PROJ5D-PUBLISHED: the five-observable central result on MINERvA's published (pT, p∥) grid (2026-12-07)

**PROVISIONAL SIDE PRODUCT. This is not a result of the note.** It was made by one lane (`ibu-chi-squared-issue`,
Claude Opus 5.5), with no second read. It covers central values only:
- there is no uncertainty of ours at this binning;
- there is no closure or coverage test at this binning;
- no statement of significance is made.

The pulls below use the published uncertainty alone. The note does not report such a projection (`sec5_xsec.tex`, the
paragraph after the quadrant sentence), and nothing here changes that.

The work ran on the laptop only: no NERSC contact, and no replica, universe or pseudo-experiment file was opened.

## What was computed

1. **`proj5d_published.py`**: the sixteen-cell (five-observable) central result projected onto the published
   (pT, p∥) bins and compared with MINERvA's published cross section (`console.txt`, `proj5d-out.json`).
2. **`proj5d_addon.py`**: two further comparisons (`addon-console.txt`, `proj5d-addon-out.json`).
   - (i) On our grid, the 5D result against the adopted 2D-only result E_R.
   - (ii) On the published grid, whether the per-bin pattern of 5D/MINERvA follows that of 2D-only/MINERvA. The 2D
     side here is E, the 2D unfolding on the published pT edges.

The exact commands are in `COMMAND.txt` (Python 3.12.2, numpy 1.26.4, uproot 5.6.2). Both scripts exit 0.

**A replaced sha.** The first run's `proj5d-out.json` had sha256 5b2fcd68…, the value in the messages first sent with
these numbers. That file was replaced by the committed one, f56248ca188c8486a977af7b3111dc745148f520cc709b50ec0abd975a99d31b.
- Why: the repo's receipt-artifact check refused the first JSONs. They named their inputs by bare filename, and the
  inputs are not committed.
- The fix: both scripts now also write each input's full path ("input_paths"), and both were rerun.
- The add-on's pin of the main JSON's sha moved with it.
- Both consoles are byte-identical (cmp) to the first runs, so no printed number changed.

## Inputs

They are not committed here. `INPUTS-MANIFEST.tsv` gives each one's sha256 and size. Each script checks the sha256 of
every input against its pin before it opens the file.

- **EVW5D central per-row weights.** `weights.npz`, `constants.npz` and `constants.json` from the EVW5D deposit
  copy, read once, read-only. Their SHA256SUMS (31075af6…8718) equals the committed pin
  (`measurement-paper/5d-community-20261024/fd/evw5d-20261125/EVW5D-BINDING-3.md:14`).
- **Published release.** `cov_ptpl_minerva_inclusive_6GeV.root`, 6c6dce72…, the release file named in
  `ibu-chi2-20261123/edges/README.md`. The repo copy is `precharge-20261125/inputs/replay/release.root`.
  - Values and total uncertainties come from `2d-unfolding/minerva_paper_anc/data_result_ptpl_2D_minerva_inclusive_6GeV.txt`
    (02153e7a…).
  - The ROOT values equal the text table to its printed precision; the script checks this.
- **The recorded quadrant comparison.** `quad4-pub-20261205/run-2/quad4.json` (a1288f09…), with its CR input
  `with-vf/p2/cr.vf.json` (f58bc912…).
- **The adopted 2D-only result E_R.** `partb/out/ER/xsec.root` (a5c13fc3…), adopted by
  DECISION-20261024-joseph-adopt-re2-2d-refined. No later decision replaces it.
  - Search: every DECISION-*.md naming E_R or a5c13fc3, plus CATALOG.md, for supersed*/replac* near either name, at
    main c5398758. The only hit is an unrelated E-R0 row.
- **E, the 2D-only unfolding on the published pT edges.** `ibu-chi2-20261123/tier1/units/e/er.root`, 5171c7b8…,
  committed in 1e0d2ee5d. It is Fig. 2's markers and the note's Sec. 5.1 "unfolding on those edges"
  (`2d-closeout/stageF/methods/note-fig2bars-20261129/README.md:49-50`; `check_sec4_receipts.py` `evw2d_refs`).

## Method

- **Per row r**, in fine cell f:
  `c_r = 1e4 · w_unfolded_r / (completeness_f · flux[pT bin of f] · n_nucleons · data_pot)`, in cm²/nucleon. This
  is the committed formula in `constants.json` multiplied by `volume_f`.
- **Rows that get zero.** c_r = 0 outside the saved good mask. None of the 32,849,103 rows falls there. The 2,801 rows
  outside the fine grid also get 0.
- **Our value per published bin.** The sum of c_r over rows whose truth (pT, p∥) fall in the bin, divided by
  ΔpT·Δp∥. The unit is cm²/(GeV/c)²/nucleon, as in the release. E_avail, q3 and W are summed over their whole range;
  the fine edges run from 0 to 100.
- **Phase space.** Every contributing row has θμ < 20° (`theta-check.txt`), pT in [0, 4.5) and p∥ in [1.5, 60), which
  is the release's signal definition. The 19 θ ≥ 20° corner bins are 0 on both sides and are left out, so 205 bins are
  compared.

**Caveat at the three shifted pT edges.** Our fine grid uses 0.07, 0.33 and 0.47, where the published edges are 0.075,
0.325 and 0.475. Fine cells therefore straddle those published edges. Each row lands in the correct published bin by
its own truth pT, but it carries the completeness and flux factor of its fine cell. The projection in the six pT bins
next to a shifted edge is therefore exact only if completeness is uniform within the straddling fine cell. This is not
tested here.
<!-- absence-ok: scoping statement about this side product's own method; it claims nothing about another result -->


## Controls

The script runs these before it prints any bin-level number; if one fails, it prints that line only and exits 3.

- **C0.** Every input equals its pin.
- **C1.** The same per-row machinery, histogrammed on our fine grid, reproduces `constants.npz` `xsec_flat` in all
  65,856 fine cells (max relative difference 2.83e-14, tolerance 1e-12). It also reproduces the 16 cell values
  `f_cm2_per_nucleon` (3.11e-15).
- **C2.** The four muon-quadrant sums reproduce the recorded comparison (+1.150 %, +0.122 %, −0.853 %, +2.428 %),
  each within 0.005 percentage points, by the record's own definition. That definition is `quad4_pub.py`'s: S16 is the
  quadrant's four cells plus its unreported boxes at P5, and Spub is the published density × area over the quadrant's
  bins. The rows-in-quadrant sum gives the same numbers.
- **Add-on.** The add-on re-checks its pins. It checks that E_R, E and MINERvA share the 205-bin mask, that E_R's 205
  cells are its reported ones, and that both 2D files' axes are the declared edges.

## Results (copied from `console.txt` and `addon-console.txt`)

**5D against MINERvA, 205 bins.**
- ours/published − 1: median +0.0038, median |·| 0.0259, max |·| 0.4167.
- In units of the published total uncertainty: median +0.042, median |·| 0.357, max |·| 2.971.
- Integral over the 205 bins: 1.0085.
- The five largest relative differences are all in pT 0–0.075.

**(i) 5D against E_R, on our grid, 205 cells.**
- 5D/E_R − 1: median −0.0024, median |·| 0.0205, max |·| 0.2566.
- Integral ratio: 0.9988.

**(ii) The pattern against MINERvA, on the published grid, 205 bins.**
- The two per-bin relative differences correlate: Pearson +0.843, Spearman +0.769, with the same sign in 157 of 205
  bins.
- Summed |Δσ|: 5D 8.80e-40, 2D-only 4.96e-40 cm²/nucleon.
- Per-row shares and row integrals are in `addon-console.txt`.

The director recomputed the 5D-against-MINERvA comparison independently from the same weights and the published text
table, and agrees to within the text table's three-digit rounding.
