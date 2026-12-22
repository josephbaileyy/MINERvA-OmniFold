# Period truths on MINERvA's published pT edges, at 139 MeV (fs4-readout, 2026-12-22)

**Run and built, 2026-12-22. PRELIMINARY (not released).** The login step ran once, 09:22:29Z to 09:25:29Z, under GO-PTRUTH-1222 (remote rc 0).
The four truths hold: the fine ones are reproduced exactly. Two completeness values are over the limit, `period_PB` and `bank`. The director
accepted both with conditions: `receipts/build-20261222/RULING-COMPLETENESS-1222.md`. Results, digests and the reasons:
`receipts/build-20261222/README.md`.

**Why.** The run-period term of every projected covariance divides each period's result by that period's own MC truth. The fine-grid
truths for PA, PB, PC and ALL exist (made 2026-12-13, `../../../../v2-20261130/eavail139/binding-u1/receipts/fetch-20261213-ub/`).
MINERvA's pT edges 0.075, 0.325 and 0.475 GeV/c cut three of our pT bins, so the 2D views on the published bins also need each
truth split at those edges. The sixteen cells and the views on our own edges don't need this.

**The same step measures the completeness** c = truth weight / truth denominator, cell by cell, for the projection draft's control 4: the four
period files and one input of each other class. The limit is |c − 1| ≤ 1e-3. A class above it goes to the director before use.

| file | what it is |
|---|---|
| `remote_ptruth.py` | the code that runs on the login node: checks each input's sha256, fills histograms, writes one tar to stdout |
| `pins.tsv` | its inputs, generated from the class tables and the December 13 check records |
| `truths.tsv` | the four fine-grid truth files, from the same December 13 fetch |
| `fetch_ptruth.sh`, `connect_ptruth.sh` | generated: the script sent to NERSC, and the launcher (copyhome-20261222's, with its gates unchanged) |
| `build_ptruth.py` | the local build and its controls |
| `mk_ptruth.py` | writes the generated files; `--check` fails if one differs |

## Inputs for the completeness check

| class | input | covers |
|---|---|---|
| run periods | PA, PB, PC and ALL | all four |
| detector universes (6 GEANT, 2 MinosEfficiency) | MinosEfficiency:0 | all eight: their truth weight and denominator files are byte-identical |
| 167 bank universes | Flux:0, the table's first | that universe only |
| lateral endpoints | BeamAngleX_0, the table's first | that endpoint only |
| C_resp species | `em_m1`, the table's first; ALL is the same file as `mp1_zero` | those two |

A pass for one member does not bound the others in its class. Control 4 asks for one member per class.

## To run

```
bash connect_ptruth.sh <launcher sha256> <token> ptruth --check-only
bash connect_ptruth.sh <launcher sha256> <token> ptruth
```

The output goes to `/Users/josephbailey/fs4-data/ptruth/ptruth-<UTC>/`. Commit it before reading it; the tar stays on disk and its sha256 is
committed. Then, with the four fine truths at home (`truth_PA.npz` and so on in one directory):

```
python3 -I -B build_ptruth.py <OUT>/s.out <directory of the fine truths> <new directory>
```

- **Exit 0:** four `truth_<P>.union.npz` and `report.json`, and every class is within the limit.
- **Exit 1:** the four truths are good, but a class is over the limit or its input failed on NERSC. The report names it.
- **Exit 3:** a control failed, or anything else went wrong (a missing file, a damaged npz). No output directory is left behind.

## Controls in the build, each a stop

1. Each fetched member was made from exactly the pinned files.
2. The two grids hold the same rows: the split histogram re-sums to the fine one, counts exactly and weights to 1e-12.
3. The committed fine truth comes back from the fetched histogram: row counts exactly, values to 1e-12.
4. The three periods' exposures sum to ALL's, to 1e-9.
5. The written side file, read back, re-sums to the fine truth to 1e-12 and carries that truth's identity.

**What these controls cannot see:** weight put in the wrong half of a cut cell, because the two halves still add up to the fine cell. The pinned
remote script covers that, with its tests against the ensemble's own `union_histogram`.

**Before use:** the reader must take `report.json` as a pinned input and stop if a period is over the completeness limit. The truth files
themselves do not say so.

**Side-file form:** `ensemble-union/1`, as the class members' side files: `union_edges_0` to `union_edges_4`, `union_xsec` (float64) and `meta` with
`definition` "139", `period` and `product_identity_sha256` over the fine truth's arrays (`meta_field="meta_json"`).

**Not in here:** the truth tool is not rerun, no projected value is formed, and nothing is written on NERSC. The build prints counts,
digests and relative differences only.

**Tests:** `python3 -B tests/test_ptruth.py` runs the remote script on synthetic inputs, compares the side files with the ensemble's own
`union_histogram`, and checks the launcher's gates. Receipt: `receipts/tests-local.txt`.
