# study-helper: corrected GiBUU numbers, calculated independently (limitation-resolver for the results director, 1 January 2027; release work)

**What for.** GiBUU gives some events a negative weight, and our programs dropped them. A NERSC step prints what these events add. From that output you calculate the corrected prediction, the ratios and the bins. Somebody else has done the same with another program. Please don't ask for that program or look for it; your numbers are the check.

**Start only when ops-director says the step's output is here and cleared.** The files are simulation only.

## What you get
| file | what |
|---|---|
| `s.out` | the step's output; one JSON line between `BEGIN NEGATIVE-WEIGHTS` and `END NEGATIVE-WEIGHTS`. Use it only if its last line is `read rc=0` and `faults` is empty |
| `gibuu_C12_<variant>.npz`, nine files | today's prediction on carbon, pion mass 139.57 MeV |
| `genie_cv_gen.npz` | the GENIE prediction that the ratio is divided by |
| `bins.json` | all edges and cell lists |
| `ratio-cells.npz` | for the ratio only: per fine cell `start` (sum of the starting simulation's weights) and `used` (true or false) |

**In the JSON:**
- `negative.<variant>`: lists `cell`, `xsec`, `sumw2`, `events` for the negative events. Cells that aren't listed have none. `xsec` is negative; `sumw2` and `events` count as positive.
- `at_135.as_now` and `at_135.negative`: the same lists for the variant `gen` with a pion mass of 135 MeV, once for today's events and once for the negative ones. There is no file of today for it.
- `as_now.<variant>`: sha256 of the bytes of today's three arrays (float64, in the order xsec, sumw2, number).

**In the npz files:** `xsec_flat`, `sumw2_flat`, `nevt_flat`, 65,856 values each.

## Definitions
- **Fine cells:** five axes in the order pT, p_par, E_avail, q3, W with 14, 16, 7, 7 and 6 bins, flat in C order (W runs fastest).
- `xsec` is a density: cross section in cm² per nucleon divided by the cell's five widths. `sumw2` is the squared statistical error of that density.
- **Corrected** = today's events plus the negative ones, for `xsec`, `sumw2` and the number of events.
- **Cross section of a bin** = sum over its fine cells of density times cell volume. Its squared error is the sum of `sumw2` times volume squared. A fine cell belongs to the bin that holds its centre.
- **Sixteen regions:** two bins on each axis (`regions16.edges`) make 32 boxes, flat in C order. `box_to_region` gives the region of each box; −1 is not reported.
- **72 cells of the joint tests:** three bins on each axis (`joint.edges`) make 243 cells, flat in C order; `used_for_gibuu` lists the 72.
- **Ratio r of GiBUU to GENIE**, at 139.57 MeV, variant `gen`:
  1. g and e² are GiBUU's cross section and squared error in a fine cell, g₀ and e₀² GENIE's.
  2. Region: cells with `used` true, g > 0, g₀ > 0 and p_par below 10 GeV/c.
  3. s = sqrt(e²/g² + e₀²/g₀²). Where s ≤ 0.05, the cell has its own ratio q = g/g₀.
  4. The other cells of the region are pooled within each of the 243 joint cells: q = Σg/Σg₀ over these cells only, if the same s from the sums is ≤ 0.05.
  5. Everywhere else r = 1.
  6. In the cells of 3 and 4, r = k·q with one number k. It keeps the sum of `start` over these cells: Σ start·r = Σ start.

## Please calculate
1. **Controls first:** today's nine files have the sums in `as_now`. Your ratio from today's file has k and r as in the released file; ask ops-director to have it compared. If a control fails, stop and say so.
2. **Each of the nine variants, today and corrected, with the statistical error:** the total; the five spectra in one variable; the ten in two variables; (pT, p_par, E_avail); the 16 regions; the 72 cells.
3. **`gen` at 135 MeV, today and corrected:** the same list.
4. **The ratio**, today and corrected: r in all 65,856 cells, k, and how many cells have their own ratio, a pooled one, or 1.
5. **How much r moves:** for each bin of each spectrum in one and two variables and each of the 16 regions, D = sqrt(Σ start·(r corrected − r today)² / Σ start) over its fine cells with `used` true.
6. **Zero or below:** every fine cell in the region and every bin in 2 and 3 whose corrected cross section is zero or below although it has events, and the sum of these cells as a share of the region's total.

## Your answer
- One file `numbers.npz` with named arrays and one page that explains the names. Full precision, nothing rounded.
- One line in the page for each control, and for anything in this task that was unclear or that you decided yourself.
- No comparison with data, no chi2, no judgement whether a change is large.
- Tell only ops-director. The sizes go into no title and no other lane's message.

The two sets count as equal if each cross section, error and r agrees within 1e-9 of its value, and every count exactly. limitation-resolver compares them and reports every difference to the director.
