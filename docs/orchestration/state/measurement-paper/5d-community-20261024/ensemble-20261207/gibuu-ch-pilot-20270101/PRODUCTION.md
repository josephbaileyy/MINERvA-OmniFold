# Production proposal for a separate decision

ORDER-20 and addition 1 • 1 January 2027 • No production code or submission

Use only the first passing pair selected by the pilot. Neither pair passing ends the proposal. Bring all T6 shares above 1% and any visible jump at 20 GeV to the director before proceeding. Obtain fresh readings, a window and a signature. The separate carbon energy study affects the prediction note only.

| Target | New task numbers | Ensembles per task | Tasks in parallel | Expected per wave | Limit per wave |
|---|---|---:|---:|---:|---:|
| Carbon-12 | 4001–4080 | 4,000 | 16 × 16 logical CPUs | 7 min | 15 min |
| Hydrogen | 4101–4180 | 48,000 | 80 × 1 logical CPU | 2 min | 5 min |

One whole CPU node for at most 90 minutes (1.5 node-hours) in a queue allowing this time. Five sequential carbon waves and one hydrogen wave use at most 80 minutes. Reserve 10 minutes for preflight, copies, checks and shutdown, expected within 5. Expected total 42 minutes. These estimates use the draft's timing anchors and assume 256 usable logical CPUs. Check the pilot's timing, memory and per-task disk use before requesting production. If twice the expected time or the peak space for a wave will no longer fit, return for a decision. No second job or automatic retry.

Keep the frozen transport, target settings and 0–100 GeV cut. Use one Run per task and seed 7919 × task + 12345. Retain cards, checksums, logs and event files, clearing only disposable task scratch between waves. Verify all 160 exits and event files, single runs, energies, muons, target channels, H spectators and diagnostic counts. A missing or failed control stops reporting.

For a fine pilot winner use GiBUU's own event weights. **For a coarse winner only**, verify both grids once with `tables = hc_flux.checked(folder)` in the package directory. Multiply each event's muon weight once by `hc_flux.production_weight(enu_GeV, tables)`, the fine density divided by the coarse density at the written neutrino energy. Square the corrected weight for sumw2. Cells include their lower edge and the last includes 100 GeV. Both integrals agree, so no extra global factor applies.

Average the 80 independent runs per target, dividing sums by 80 and sums of squares by 80². Combine with fractions 12/13 C and 1/13 H. Before reporting require the H statistical contribution in each reported cell to be at most one third of the carbon contribution, using those fractions and square roots of the respective normalized sums of squares. This check belongs to production alone.
