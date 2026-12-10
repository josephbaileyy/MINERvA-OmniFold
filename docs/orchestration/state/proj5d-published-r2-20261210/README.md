# PROJ5D-PUBLISHED r2: the 5D central result on Ref. [7]'s published (pT, p∥) grid, rerun at main and second-read (2026-12-10)

**By** the `ibu-chi` lane (Claude Opus 5.5), on the director's GO of 2026-12-10 (option 1 of the scoping sent that night):
make the 12-07 provisional side product citable at EVW5D. It is a NEW record beside
[`../proj5d-published-20261207/`](../proj5d-published-20261207/README.md). That record is not edited.

The work ran locally: no NERSC contact, and no replica, universe or pseudo-experiment file was opened.

## CITABLE FOR / NOT CITABLE FOR

**CITABLE FOR:** the central-value ratio, per bin, of the five-observable central result (EVW5D, v1 central) to the
published cross section of Ref. [7] (`MINERvA:2021owq`), after the 5D result is marginalized onto Ref. [7]'s 205
reported (pT, p∥) bins on the PUBLISHED edges. The number must be stated with caveats 1–6 below.

**NOT CITABLE FOR:**
- any uncertainty of ours at this binning;
- agreement "within uncertainties", a χ² or a significance;
- closure or coverage on the published grid (LIMITATIONS-TABLE A2: not declared);
- the v2 (DEF=139) result: v2 publishes on 139 (`ENSEMBLE-DECLARATION.md:78-79`), and these numbers must be restated
  there (caveat 6);
- exactness in the 96 bins next to a shifted pT edge (caveat 2).

## What was done

1. **Rerun at main `73b94ab7cf763a6009c937c7c7f2ef246c45e995`.** The 12-07 script
   `../proj5d-published-20261207/proj5d_published.py` (sha256 `0e63385a…`) ran unchanged, from a copy, on the same
   EVW5D weights and on the repo inputs taken from this main (`INPUTS-MANIFEST.tsv`, `COMMAND.txt`). rc 0.
   - `console.txt` is byte-identical (cmp) to the 12-07 record's (sha256 `9d89a7ff…`), so it is not committed again.
   - `proj5d-out.json` (committed here): `bins`, `lines`, `left_out` and `pins` equal the 12-07 file's. Only
     `input_paths` differ, because the inputs sit in a new directory.
2. **Second read**, codex-school2, `model: gpt-6.2-sol`, effort high (`read/codex-header.txt`).
   - The packet held excerpts and data only, no repo copy (`read/packet-manifest.txt`): weights.npz,
     constants.npz/json, the published text table, `excerpts.txt` (the signal definition, the 5D truth-row collectors,
     the edges record) and the lane's per-bin JSON, which the prompt said to open only after the reader's own derivation.
   - Prompt: `read/prompt.txt`. Verbatim final report: `read/report.txt`.
   - The first attempt hit the account's usage limit before reading anything (`read/attempt1-limit.txt`).
3. **The sentinel check** (`sentinel_check.py`, `sentinel-console.txt`, `sentinel-out.json`) quantifies, per published
   bin, the reader's TASK 2 finding (caveat 1).

## The second read's verdicts

- **TASK 1, independent derivation: CONFIRMED.**
  - The reader's own code matches the lane's values in all 205 bins: maximum relative difference 6.55e-14, 0 bins
    above 1e-9.
  - It reproduces the 10,694 nonzero fine-cell cross sections to 1.93e-14.
- **TASK 2, signal definition: PARTLY.**
  - Neither truth-row collector applies a hadronic threshold or topology cut. Both require FINITE truth E_avail, q3
    and W.
  - All saved rows satisfy θμ < 20°, 1.5 < p∥ < 60 and pT ≤ 4.5. The largest angle is 19.9999979°.
  - The fiducial volume cannot be checked from the arrays.
  - 2,801 rows carry a −9999 sentinel in q3 (1,327) or W (1,474), never both. These rows fall outside the 0–100 GeV
    hadronic fine grid and get 0 (caveat 1).
- **TASK 3, shifted edges: CONFIRMED.**
  - The fine pT intervals [0.07, 0.15), [0.25, 0.33) and [0.47, 0.55) straddle the published edges 0.075, 0.325 and
    0.475. They feed published pT bins (1, 2), (4, 5) and (6, 7), one-based: 96 reported bins.
  - Per-row placement is exact for the yield if each fine cell's completeness applies on both sides of the split.
  - Saved completeness lies in 0.999590–1.000367.

## Results

These are the lane's numbers (`console.txt` of either record). The published values come from `release.root`, at full
precision.
- 205 bins. ours/published − 1: median +0.0038, median |·| 0.0259, max |·| 0.4167 (pT 0–0.075, p∥ 40–60).
- Integral over the 205 bins: ours 3.0650e-38, published 3.0390e-38 cm²/nucleon, ratio 1.0085.
- Counted from the committed `proj5d-out.json`: |·| ≤ 2.5 % in 98, ≤ 5 % in 142, ≤ 10 % in 181 of 205 bins.

**Text table versus ROOT.** The reader used the published TEXT table, which is rounded to three significant digits.
Its values differ from the ROOT file's by up to 0.351 %. On those values the counts become 103, 142 and 180, the median
|·| 0.02485, and the integral ratio 1.00861.
- Counts at the 2.5 % threshold therefore move by 5 with the rounding. Quote the median and the integral, or quote the
  counts with the source named.

## Caveats (for any sentence that uses these numbers)

1. **A hadronic-side condition that the published definition does not have.** Rows whose truth q3 or W is the −9999
   sentinel have no fine cell, so they are not in the 5D result, either here or in its 16 cells (control C1 reproduces
   `xsec_flat`).
   - Overall they carry 0.00996 % of the unfolded weight. They are concentrated at low pT and high p∥: 7 of the 205 bins
     lose more than 1 % (`sentinel-console.txt`).
   - pT 0–0.075 × p∥ 20–40 loses 28.4 %, which matches that bin's −28.4 % difference. The bins at p∥ 15–20 and 40–60
     lose 24.3 % and 17.6 %.
   - Restoring the rows with the bin's own factor would bring those three bins to roughly 0.0 %, −11.1 % and −29.2 %.
     This is an ESTIMATE, not a cross section.
   - The reader could not see how many events were rejected upstream for nonfinite truth values.
2. **Shifted edges.** In the 96 bins next to 0.075, 0.325 and 0.475, the projection is exact only if completeness is
   uniform inside each straddling fine cell. This is untested. The sliver-level option is costed in
   `ENSEMBLE-DECLARATION.md:517-523` and is not done.
   <!-- absence-ok: scoping statement about this projection's own method assumption (as in ../proj5d-published-20261207/README.md); it claims nothing about another result -->

3. **Normalization.** The normalization is absolute, with OUR flux, as in the 2D comparison of `sec5_xsec.tex:9`.
   - Our flux integral is 1.2 % below Ref. [7]'s quoted value, an offset not yet explained.
   - With Ref. [7]'s flux the integral ratio would be about 0.996. This is arithmetic, not a computed record.
4. **The two results are not independent, and only central values are compared.** They share the same data, and no
   cross-covariance exists (LIMITATIONS-TABLE A13/B8). The pulls in `console.txt` use the published uncertainty alone.
5. **The pT 0–0.075 row** holds the largest differences, in both directions. It carries caveats 1 and 2 at once, and its
   bins are the smallest in area.
6. **Version.** EVW5D is the v1 central result. The published 5D is v2 (DEF=139), whose own projection is planned
   (`ENSEMBLE-DECLARATION.md` §7 item 2). Restate the numbers at v2.
