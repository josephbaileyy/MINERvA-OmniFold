# REF-G1-139, amendment 1: the missed events' own weights (DRAFT rev 2, not bound)

By ibu-chi, 26 December 2026, for the director's binding and for `fs4-readout` to read. It amends `DECLARATION.md` (sha256 `bcad6b525b1d5d877555c9b72ac381419bca239bf8844277397f413b47f26e38`), whose bytes stay.

**CANNOT AUTHORIZE:** a run, a fetch, a NERSC contact, a note text.

**Known before writing.** No unit of REF-G1-139 exists, and no limit. I know no difference between the two methods at 139.57 MeV, and nothing of OmniFold's new runs, which haven't started. What we know from 135 MeV stands in the declaration. Nothing here was chosen to change the outcome.

## 1. What changes, and why

The declaration takes "version 2's 175 universes, the same names and weights". For 167 of them, version 2 is now making the unfoldings again: an event that wasn't reconstructed gets the variation's own weight, and no longer the central one (`RULES.md` of the new covariance, sha256 `1a5acd5ea50bacdb924e941736e8e30467afcd3288f61db4466110aeedefb204`). Binned IBU has to follow. Otherwise the paired differences would compare two kinds of weights, not two methods.

| Item | Declaration | Now |
|---|---|---|
| the 167 weight-only universes (100 flux, 3 2p2h, 64 model), binned IBU | version 2's weight files | the same files, but every missed event takes its own weight from the variation's list of true events |
| the same 167, OmniFold | version 2's products | the products of the new runs |
| the covariance of the paired differences (T, its limits), and each method's own uncertainty (reading R3) | from version 2's 175 universes on both sides | from the 167 new ones and version 2's other 8, on both sides |

**The rule for the weights is OmniFold's own:** `wt[missed] = tdw[truth_row[missed]]`, with the same map and the same function (`swap` in ens-build's `fv_batch.py`). The function runs on a copy in the node's memory. The original files stay as they are.

**So T and its limits change as well,** because T = Δᵀ C⁻¹ Δ and C contains the 167 paired differences. Every formula stays.

## 2. What stays

- **The units with nothing to change:** the central value, the 2,000 replicas, the 8 detector universes, the CV universe and the three generators. The first four use the central weights for missed events, which is right there. The generators multiply every simulated event by a ratio of its true quantities, missed or not. OmniFold's products for all of these stay version 2's.
- **The central difference Δ.** It uses no variation. The control G-cells keeps today's assembly file: it reads only the central values, and the new covariance takes them over bit for bit (RULES.md, section 1).
- 5 iterations as the primary, the truth grid, the background, the sixteen cells, the readings R1 to R3, the limits' rule, seed and number of draws, and the order: units, limits committed and pushed, then the central difference, once.
- All controls of the declaration, with their limits.
- **The replay of 26 December.** `ref_g1_139.py`, its reader and all pinned modules keep their bytes. A small new program starts them and changes the weights in between.

## 3. Added controls

1. **The map** is accepted only with the sha256 in `config.json`, which is the one in the report of the match.
2. **Every changed column** must have the sha256 that OmniFold's run lists for it (`own_wt_sha256` in `members.tsv`). If one differs, that unit isn't written, and it is a STOP to the director.
3. **The listing names the new products, and only these.** The tool that writes it takes exactly the 167 rows of class `own-weights`, by run and class and not by file name, because a control run writes a file of the same name with the old weights. The other 8 are version 2's detector products. In each of the 167, the product's own record must give the sum of the truth weights that `members.tsv` gives as `own_wt_sha256`.
4. **G-pair, unchanged,** compares the four weight sums of every universe with those in OmniFold's product. Together with point 3 it refuses every unit made with the old weights, also one made by starting the driver directly.
5. **OmniFold's new runs** must have passed their check (RULES.md, section 3) before the first unit. The verdict on version 2's 175 products covers only the 8, so the new runs get their own pinned record in `config.json`, as JSON with true or false.
6. **The new program checks its own pins before it starts the driver:** its own sha256, that of `fv_batch.py`, of this amendment, of the map and of the lists. They stand under `inputs`, so they are part of every unit's origin. They are not in the two lists of code that the replay fixes.
7. **Known answers, on made-up events,** because the replay says nothing about the change of weights:
   - a universe with changed weights equals, bit for bit, the unchanged driver on files whose weights were right from the start;
   - the central value, a replica, the CV universe, a generator and a detector universe equal the unchanged driver, bit for bit;
   - a map shifted by one event is refused.

**No unit is made with the old weights,** not for comparison either: this comparison is made only once.

## 4. Filled in later, without a change of any rule

These sums don't exist yet: the map (after the match), the two `members.tsv` with their check records, and the listing with the 167 new products. They go into `config.json` before the package is signed.

## 5. Order and dates

1. **The units** wait for the check of OmniFold's new runs at home. They read none of its products, and no value of them is opened.
2. **The limits step** forms binned IBU minus OmniFold for all 175 universes. So it waits until the new files are opened to all (RULES.md, section 7, step 8), which is after both covariance programs agree.
3. Then as declared: limits committed and pushed, and only then the central difference, once.

Planned: new runs checked by 1 January, units on 3 January, limits one day after the new files are opened. With the covariance recalculated by 4 January, that is about 5 January.
