# v2 assembly: what goes in, what comes out, and what each number is

Owner: ens-build, 2026-12-22, under DIR-RULING V2-ASSEMBLY-1222. This page is the specification for the version-2
(definition 139) assembly of the five-observable result's statistical and systematic covariance. It is written so that a
second author can build an independent checker from it without seeing the assembler. It holds no code and no result.

**Read with:** `../ENSEMBLE-DECLARATION.md` §3.1, §3.3, §5 (C-LINK, C-LAT, C-UNION (a)) and §7 item 2;
`../../S1-DECLARATION.md` §2 and §3.1; `nd-unfolding/pv-ladder/readouts/h2_definition.json`;
`../class-verifier-20261209/README.md` lines 28-56 (the class manifest).

**Where this page and S1-DECLARATION.md differ, this page holds for version 2.** S1-DECLARATION.md gives the recipe. Its
digests, its N = 50 and its file paths are the version-1 (definition 135) values. In version 2 the number of replicas, the
seeds, the binning and every digest come from the inputs file (§1). A checker must not contain any of them.

## 1. The inputs file

One JSON object, schema `v2-s1-inputs/1`. Its own sha256 is given on the command line, and a different file is refused.
Unknown or missing keys, repeated keys, and NaN or Infinity are refused. A relative path is relative to the directory of
the inputs file. "Pinned file" means an object `{"path": …, "sha256": …}`, whose bytes must hash to that value.

| key | value |
|---|---|
| `schema` | `v2-s1-inputs/1` |
| `definition` | the JSON string `"135"` or `"139"`, not a number; every side file's meta and every `ensemble-inputs/1` manifest carries the same string |
| `mode` | `assembly` or `plumbing` (§6) |
| `binning` | pinned file, schema `v2-binning/1` (§2) |
| `h2_definition` | pinned file, plus `fine_map_sha256`: the sha256 of the expanded fine map (§2) |
| `n_stat` | N, an integer of at least 2 |
| `seeds` | `{"stat_seed": s0, "others": [s1, s2, …], "replicas": n}`. Version 2: 42; 45, 48, 51, 54; 20 |
| `seed_tag`, `universe_tag` | the name prefixes in §3. Version 2: `S1seed`, `S1` |
| `input_npz_sha256`, `bkg_dump_sha256` | the two dumps that every central, replica, seed and universe product must record |
| `normalization_fraction` | 0.014 |
| `flux_constraint` | pinned file: the ν-e + IMD constraint weights, `Flux i w` lines. The real file has 1,000 of them, i = 0 … 999; only i < 100 is used (§4), and the rest are ignored |
| `x01` | pinned npz: `phi_cv` (14 values, one per fine pT bin) and `scale` (2 × 14). The real file holds three more arrays (`phi_minos`, `x_rescaled`, `x_adopted`), which are not used |
| `input_manifests` | list of pinned files, schema `ensemble-inputs/1`: the digests of the universe weight files and the lateral dumps |
| `weight_dirs` | `{"bank": …, "detector": …}`: the directory names of the two weight sources inside those manifests |
| `cmodel` | pinned npz, plus `key` and `abs_key`: the fractional and the absolute model covariance on this binning, K × K float64. The real file holds other arrays too (`S`, `x`, `cells`). Null is allowed in plumbing mode only |
| `classes` | object with `central`, `stat`, `seed`, `universe`, `lateral` |

Each class is `{"rosters": [pinned file, …], "manifests": [{"path", "sha256", "root", "report"}, …]}`:
- a **roster** is an `ensemble-roster/1` TSV: line 1 `# ensemble-roster/1`, line 2 the header `definition class writer stem
  task_argv_sha256`, then one tab-separated row per member. `definition` must be the inputs file's.
  `class` and `writer` are the roster's own words and are not compared with the names in this file: the frozen rosters
  say `C_stat set A`, `C_seed`, `universes` and `laterals`. `central` has an empty roster list;
- a **manifest** is an `ensemble-class-manifest/2` TSV: line 1 `# ensemble-class-manifest/2`, line 2 the header `member
  reference_sha256 done done_sha256 product product_sha256 side side_sha256 column column_sha256 attempt rejected_attempts
  rerun_sha256`, then one tab-separated row per member. An empty cell is written `-`.
  - **`member` is the product's file name, `<stem>.npz`**, for example `S1_Flux_0.npz`. The rosters and §3 give the stem
    without `.npz`. The last component of `product` is the same file name.
  - `product` and `side` are paths relative to `root`, for example `main/task-0/S1_Flux_0/product/S1_Flux_0.npz` and
    `main/task-0/S1_Flux_0/product/ensemble-union/S1_Flux_0.union.npz`.
  - `reference_sha256` is the sha256 of an older saved product of the same member, or `-` where there is none, as for a
    definition 139 member of a frozen roster. It is not the roster's `task_argv_sha256`, which is the digest of the member's
    command line, and the two are never compared. Only the class verifier uses either;
- a **report** is the class verifier's pinned `ensemble-class-verify/1` JSON for that manifest. `C-COMPLETE.pass` and
  `C-REPEAT.pass` must both be true, and `manifest.sha256` must be this manifest's. It has many other keys, and they differ
  between the verifier's modes. Null is allowed in plumbing mode only.

Also refused: `replicas` greater than `n_stat` in assembly mode; a seed named twice; an `ensemble-inputs/1` manifest of
another definition, or two of them that give one name different digests; an X01 factor that is not finite and positive; a
constraint file without exactly one finite, non-negative weight for each of Flux 0 … 99.

A class may have several rosters and several manifests, one per batch. Together they are one class: a member named twice is
refused.

**The released roster is `classes.stat.rosters`.** The covariance uses exactly the released replicas: the stems in those
rosters, the members of the stat manifests, and `b = 1 … n_stat` must be the same set. There is no other way to choose
replicas.

## 2. The grids and the binning

**The union grid** is ENSEMBLE §3.3's: axes pT, p∥, E_avail, q3, W; 17 × 16 × 7 × 7 × 6 = 79,968 cells, C order. Every side
file carries its five edge arrays. All members must carry the same edges.

**The fine grid** is the union grid without the pT edges 0.075, 0.325 and 0.475: 14 × 16 × 7 × 7 × 6 = 65,856 cells. Each
union cell lies in exactly one fine cell, its parent.

**A binning** assigns each union cell to at most one output cell, and gives each output cell a divisor. An output value is

    x_c = ( Σ over union cells u in c of union_xsec_u · V_u ) / D_c

with V_u the union cell's volume (the product of its five bin widths). The binning file has schema `v2-binning/1`, a `name`,
and a `kind`:

- **`h2-cells`:** the 16 reporting cells R00-R15, in order. D_c = 1, so x_c is an integral in cm²/nucleon. The map:
  - `h2_definition.json` maps each of the 32 H2 boxes to a reporting cell or to −1. A box index is C order over
    (pT, p∥, E_avail, q3, W), two bins per axis, split at pT 0.7, p∥ 4.5, E_avail 0.8, q3 2.0 and W 1.8;
  - each fine cell takes the box that contains its centre, then that box's reporting cell. This fine map, written as
    int32 little-endian in C order, must hash to `fine_map_sha256` and to the definition's own `fine_map_sha256_int32le`;
  - each union cell takes its parent's reporting cell.
- **`grid`:** also has
  - `edges`: an object naming any of the axes `pt`, `pz`, `eavail`, `q3`, `W`, each with a list of increasing
    edges. Every edge must be an edge of the union grid on that axis. An axis that is not named is summed over its full
    range. An empty object is one cell that holds the whole grid, and its `value` must be `integral`;
  - `value`: `density` (D_c is the product of the output cell's widths on the named axes) or `integral` (D_c = 1);
  - `declaration`: a pinned file, the committed declaration that allows this projection.
  - `keep`, optional: the numbers of the grid cells that are reported, as an increasing list. The others are in no array.
    Without it every grid cell is reported. The list is the declaration's, less the cells in `empty`. It never comes from
    the data;
  - `empty`, optional: the reported cells that hold no event of the central member's truth table, by the same numbers, as an
    increasing list. They are left out of `keep`;
  - `restrict`, optional: `{"edges": …, "keep": …}`, a second grid with the same rules (its `keep` is optional, and it names
    at least one axis). A union cell that is not in one of its kept cells belongs to no output cell. Examples: p∥ below
    20 GeV/c is `{"edges": {"pz": [1.5, 20.0]}}`, since the union grid starts at 1.5; a p_T projection of the 205 reported
    (p_T, p∥) bins restricts to their grid with those 205 kept.
  - The grid's cells are numbered from 0 in C order over the named axes, in the axis order above. Output cells are the kept
    ones in that order. A union cell outside the named edges belongs to no output cell.

**No `grid` binning runs until its declaration is committed.** The assembler keeps a table: each accepted declaration's
sha256, and the binnings it lists. It refuses any other declaration, any name that is not listed, and a listed name whose
`edges`, `value`, `restrict` or `keep` differ from the listed ones, apart from the `empty` cells. Today the table holds one
declaration, V2-PROJ (rev 2), sha256 `b73eef13fe91a705cc7223468fce8b555b72e6390974afe913ab1738634d89ae`.

The binnings of DECLARATION V2-PROJ (rev 2) in that table all have `value` `integral`. "The 205" are the reported
(pT, p∥) bins: on the grid of MINERvA's 14 pT bins and 16 p∥ bins, the first reported p∥ bin is 0 in pT bins 0–8, then 1,
2, 3, 5 and 8 in pT bins 9–13.

| name | edges | restrict | cells |
|---|---|---|---|
| `M205` | published pT, all p∥ | none; `keep` is the 205 | 205 |
| `P-pT`, `P-pz` | published pT; all p∥ | the 205 | 14, 16 |
| `TOT` | none | the 205 | 1 |
| `P-Eav`, `P-q3`, `P-W` | the axis's fine edges | none | 7, 7, 6 |
| `J-Eav-q3`, `J-Eav-W` | the two axes' fine edges | none | 49, 42 |
| `LR` | E_avail 0, 0.4; q3 0.4, 0.6, 1.2 | p∥ 1.5–20 | 2 |

## 3. The members and their names

| class | stems | count |
|---|---|---|
| `central` | `data_b-_j-` | 1 |
| `stat` | `data_b{b}_j{100+b}`, b = 1 … N | N |
| `seed` | `{seed_tag}{s}_b{b}_j{100+b}`, s in `others`, b = 1 … `replicas` | 80 in version 2 |
| `universe` | `{universe_tag}_{band}_{i}` | 175: Flux 100, 2p2h 3, and 36 bands of 2 |
| `lateral` | `lat_{band}_{i}_b-_j-`, i = 0, 1 | 10: BeamAngleX, BeamAngleY, MuonResolution, Muon_Energy_MINERvA, Muon_Energy_MINOS |

**The universe bands are exactly these 38, with the numbers of universes given (175 in all; i = 0 … n − 1):**

| kind | n | bands |
|---|---|---|
| flux | 100 | `Flux` |
| interaction | 3 | `2p2h` |
| interaction | 2 each (32 bands) | `AGKYxF1pi`, `AhtBY`, `BhtBY`, `CCQEPauliSupViaKF`, `CV1uBY`, `CV2uBY`, `EtaNCEL`, `FrAbs_N`, `FrAbs_pi`, `FrCEx_N`, `FrCEx_pi`, `FrElas_N`, `FrElas_pi`, `FrInel_N`, `FrPiProd_N`, `FrPiProd_pi`, `HighQ2`, `LowQ2`, `MFP_N`, `MFP_pi`, `MaCCQE`, `MaNCEL`, `MaRES`, `MvRES`, `NormDISCC`, `NormNCRES`, `RDecBR1gamma`, `Rvn1pi`, `Rvn2pi`, `Rvp2pi`, `Theta_Delta2Npi`, `VecFFCCQEshape` |
| detector | 2 each (4 bands) | `GEANT_Neutron`, `GEANT_Pion`, `GEANT_Proton`, `MinosEfficiency` |

A name outside this list, a missing one, or another number of universes is refused, **even when the roster and the manifest
agree with each other**. `Rvp1pi` is not a band of this construction and is refused.

Source of the list: `../../S1-DECLARATION.md` §0 declares the counts but not the names, so the names are those of the frozen
definition 139 roster, `../arrays-a-20261210/tables/rosters/universes-139.tsv` (sha256
`095dd81339edbb0572708c89bbae6fd0bddec87d0259e8d3fe348a69bdd19afe`). The 175 stems of the 135 release,
`../../release-finegrid-20261207/RELEASE-MANIFEST.tsv` (sha256
`c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b`), give the same bands and the same numbers, and so does
`EXPECT` in `nd-unfolding/s1_assemble.py`.

**The estimator-seed block needs b = 1 … `replicas` of the stat class.** Those are its members for `stat_seed`. If any one
of them is missing the assembly is refused. Nothing replaces it.

Each member has two files, from its manifest row:
- the **product**: `xsec_flat` (float64, 65,856 values, cm²/nucleon per unit volume, fine grid), `shape` (the fine grid's five
  lengths, int64) and `meta`, a JSON string;
- the **side file**: `union_edges_0` … `union_edges_4`, `union_xsec` (17 × 16 × 7 × 7 × 6, float64, same unit) and `meta`, a
  JSON string.

Both metas have more keys than the checks below name. The side meta's keys are `schema`, `definition`,
`product_identity_sha256`, `input_npz_sha256`, `table_sha256`, `fine_edges_sha256`, `union_edges_sha256`, `code_sha256` and
`normalization`, and `input_manifest_sha256` for a member made without a saved reference. `normalization` is an object with
`source`, `input_npz_sha256`, `data_pot`, `n_nucleons`, `flux_cv_sha256`, `flux_cv_dtype` (`<f8` in every real record read),
`flux_cv_shape` (`[14]`) and `extraction`.

**Checks on every member**, each a refusal:
1. both files hash to the manifest's digests, and are parsed from the bytes that were hashed;
2. the side meta has schema `ensemble-union/1` and the inputs file's `definition`;
3. C-LINK: the side meta's `product_identity_sha256` is the product's, recomputed (ENSEMBLE §5);
4. C-UNION (a): Σ union_xsec · V over the union cells of each fine cell equals xsec_flat · V_fine, to 1e-12 relative, and is
   exactly 0 where that is 0;
5. all values are finite and none is negative;
6. the product meta's `schema` is `s5p-universe/1` for a universe and `s5p-numerics/1` for the rest, and it names the
   declared estimator: `config` R, `capacity` null, `iters` 5, `estimator_seed` s; three
   `estimator_params` with `n_estimators` 100, `num_leaves` 8, `random_state` s; `refinement.classifier_params` with 400, 31
   and s + 3. Here s is the member's seed, and `stat_seed` for every class but `seed`;
7. for every class but `universe`: the product meta's `construction` is `data`; `bootstrap_seed` and `jitter_seed` are the
   stem's b and 100 + b, with `coords` `float64`; for the central and the laterals both are null, with `coords` `float32`;
8. the product meta's `input_npz_sha256` and `bkg_dump_sha256` are the inputs file's; for a lateral they are the
   `ensemble-inputs/1` entries whose file names are `lat_{band}_{i}_v2.npz` and `lat_{band}_{i}_bkg.npz`;
9. for a universe: `universe` is `{band}:{i}`; `alignment.sentinel_rows` is 2,801; `bank_weight_sha256` has the keys `wt`,
   `wr`, `bkgw`, and `tdw` (`denom_nd` for a detector band), each equal to the `ensemble-inputs/1` entry named
   `{dir}/{band}_{i}_{key}.npy`, with `dir` from `weight_dirs`; a Flux universe records its own `flux_universe_file` and
   `universe_info.flux_ratio_mean`;
10. no two members share a product sha256, a side sha256 or a `product_identity_sha256`.

## 4. The blocks

Write x(m) for member m's vector on the binning (§2), and f = x(central). All sums run over members in the order of §3.

| block | definition |
|---|---|
| `C_stat` | sample covariance of x(b), b = 1 … N, divided by N − 1 |
| `C_band_{band}` | mean-centred over the band's n universes, divided by n: (1/n) Σ (x_i − x̄)(x_i − x̄)ᵀ |
| `C_band_Flux` | weights w_i, the first 100 `Flux` entries of the constraint file (`Flux i w` lines) by index i. x̄ = Σ w_i x_i / Σ w_i, and the block is Σ w_i (x_i − x̄)(x_i − x̄)ᵀ / Σ w_i |
| `C_lat_{band}` | mean-centred over the two endpoints, divided by 2; equal to ¼ Δ Δᵀ with Δ = x_1 − x_0 |
| `C_lat_Muon_Energy_MINOS` | the same, after each endpoint i's `union_xsec` in each union cell is multiplied by `x01.scale[i, p]`, with p the cell's PARENT fine pT bin. The factor goes on before the projection |
| `C_normalization` | (0.014 f)(0.014 f)ᵀ, with the inputs file's fraction |
| `C_seed` | for each seed s in (`stat_seed`, then `others`), the mean of x over its b = 1 … `replicas`; then the sample covariance of those means, divided by (number of seeds − 1) |
| `C_e` | the sum of all the blocks above |
| `C_model_abs` | C_model,ij · f_i · f_j, with C_model the file's fractional matrix. It must equal the file's own absolute matrix to 1e-12 relative |
| `C_total` | `C_e` + `C_model_abs` |

**The X01 factors must belong to this flux.** `phi_cv`, written in the dtype that the side meta's
`normalization.flux_cv_dtype` names, must hash to `normalization.flux_cv_sha256` of the central and of both MINOS endpoints.
A `phi_cv` that changes when converted to that dtype is refused.

`C_model` must be symmetric with the binning's size. In assembly mode a null `cmodel` is refused for every binning, so a
projected result without its model term cannot look finished.

**Exact symmetry (2026-12-23).** Every block equals its transpose bit for bit: its lower triangle, as the formula gives it, is
written over the upper one. So `C_e` and `C_total` are exactly symmetric too, which the checker requires. Before this, a
weighted block could differ from its transpose in the last digit.

`C_e` and `C_total` must be symmetric and positive semidefinite: no eigenvalue below −1e-12 times the largest diagonal entry.

**Not included, as in version 1:** the inflation D, C_ML, the envelope h, `Rvp1pi`. The response block C_resp, the run-period
block and V_F are added by later steps, not here.

## 5. The outputs

An existing output is never overwritten. Two files with the same stem:

**`<out>.npz`**, for K output cells:

| array | dtype, shape | what |
|---|---|---|
| `f` | float64, K | the central value |
| `C_stat`, `C_band_*`, `C_lat_*`, `C_normalization`, `C_seed`, `C_e` | float64, K × K | §4 |
| `C_model_frac`, `C_model_abs`, `C_total` | float64, K × K | §4; `C_model_frac` is the file's matrix unchanged |
| `cell_of_union` | int32, 79,968 | each union cell's output cell, or −1 |
| `cell_divisor` | float64, K | D_c; for `density`, the widths multiplied from left to right in the axis order of §2 |
| `X_stat` | float64, N × K | x(b), row b − 1 |
| `X_seed_means` | float64, (number of seeds) × K | the seed means, `stat_seed` first |
| `meta` | JSON string | the keys below |

The keys of `meta`:

| key | value |
|---|---|
| `schema`, `status` | `v2-s1-assembly/1`, `PRELIMINARY` |
| `inputs_file_sha256` | the inputs file's sha256 |
| `definition`, `n_stat`, `seeds`, `normalization_fraction` | as in the inputs file |
| `binning` | the binning's `name` |
| `cells` | K labels; `R00` … `R15` for `h2-cells` |
| `blocks` | the sorted names of the blocks summed in `C_e`: `C_stat`, every `C_band_*`, every `C_lat_*`, `C_normalization`, `C_seed` |
| `not_included` | the names of the terms this step leaves out |
| `flux_weights` | `sum` and `n_eff` = (Σw)² / Σw² of the 100 weights |
| `members_sha256` | an object: stem → `{"product": sha256, "side": sha256}`, for every member of every class |
| `classes` | an object: class → `{"members": count, "union_max_rel": the largest C-UNION (a) deviation}` |
| `code_sha256` | an object: the assembler's own files → sha256 |

Units: `f` and `X_*` are cm²/nucleon for `h2-cells` and `integral`; for `density`, divided by the named axes' units (GeV/c or
GeV). Each covariance is in the square of that.

**`<out>.json`**, the readout: schema `v2-s1-readout/1`, `status` `PRELIMINARY`, the npz's sha256, the same meta, and per
output cell the relative uncertainty √C_cc / f_c of each component group. A cell with f_c = 0 has null.

**The checker's comparison.** Two independent assemblies agree when, for every block, every |ΔC_ij| ≤ 1e-13 · |f_i f_j|, and
every |Δf_i| ≤ 1e-13 · |f_i|. `X_stat` and `X_seed_means` agree to 1e-13 of each value. `cell_of_union` and `C_model_frac` are
equal exactly, and `cell_divisor` too. A covariance is a small difference of large numbers, so its rounding error scales with f
and not with C.

## 6. Plumbing mode

It proves the readers on classes that exist, before the set is complete. It is not a result.
- Any class may be absent, and a manifest's `report` may be null.
- Every member check of §3 runs, but a class's member set may be incomplete. A run with no member at all is refused.
- It writes one JSON, schema `v2-s1-plumbing/1`: per class, the number of members checked and the largest C-UNION (a)
  deviation. **It writes no cross-section value and no uncertainty.**

## 7. The real files this page was compared with

Each file type was compared with a real file in this repository, on 2026-12-22. "Printed in" means that the file's bytes, and
its sha256, are inside a committed job record.

| file type | real definition 139 file | sha256 |
|---|---|---|
| roster, stat | `../arrays-a-20261210/tables/rosters/setA-139.tsv` | `93f799d3446a15b248f7b79faefe50eecc17b7f92bbe407f0132728c7486572a` |
| roster, seed | the same folder, `seeds-139.tsv` | `ba62ffbb85c064297fca0bbe746ae6cb63cdcb5c117244b1d76ea6644ab4a22c` |
| roster, universe | the same folder, `universes-139.tsv` | `095dd81339edbb0572708c89bbae6fd0bddec87d0259e8d3fe348a69bdd19afe` |
| roster, lateral | the same folder, `laterals-139.tsv` | `33ecb0d889c53dda22386722d4bb1ea5cb635441b7bcf5897716abf4264ee3ec` |
| class manifest | cresp139's, printed in `../cresp-hook-20261222/out/cresp139-hook-20261222T070426Z/s.out.txt`. It is not one of the five classes here; the same program writes theirs | `be3aaa0703255a887863f12003b4b4f57389ce53909cf9881aac9685ca407b97` |
| `ensemble-inputs/1`, universes | `../inputs-139-20261211/inputs-139.json`. The two weight directories in it are `bank_v2` and `bank_detector_v2` | `527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77` |
| `ensemble-inputs/1`, laterals | `../inputs-139-rebind-20261216/inputs-139-rebind.json` | `13d9e60342559583683e141d5b49a0889965bd31a3f7c2d0fd1fa61d394f80ca` |
| product and its meta, central | `data_b-_j-.npz`, printed in `../cmodel139-20261222/receipts/fetch-20261222T044854Z/s.out.txt` | `91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365` |
| `normalization`, and the product identity | the central's `run.json`, printed in `../refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out`. The identity recomputed from the product above is the one recorded there | `30f564ee0c891ce68fb35cd3c82fd43b054f3154a2a7f86e65201516e1b0f8b9` |
| side file, central | `data_b-_j-.union.npz`, not committed; read from the fetched copy on this machine. A side file may hold more: the two model closures' also have `union_xtrue`, and the metas of the six model-spread side files also have `product` and `writer`. No check reads these | `72568b595bf1690927a43d725b6acce44bd3456c27e14df75015113bf68fad16` |
| `cmodel` | `../cmodel139-20261222/readout/cmodel_5d_139.npz`, keys `C_model` and `C_abs` | `c845c94026fb5d4b4a40abc56a70fc66dab4499b9a0fa33fd145bea56a7eb846` |
| flux constraint (one file for both definitions) | `docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt` | `e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2` |
| `h2_definition` (one file for both) | `nd-unfolding/pv-ladder/readouts/h2_definition.json` | `b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89` |
| binning, 16 cells | `binning-cells16.json` | `f91d54185bed8a4d8d91d9257d7dbd13d81cc6f0e8344f8c8c48f206a7cf833e` |

**When this page was written, no committed definition 139 example was found for these.** Since then, both programs have read the real
manifests, reports and products of the central, the seeds, the laterals, the universes and the first 50 replicas
(`../v2-plumbing-20261222/`). Any grid binning is still untested on a real file.
Search: `# ensemble-class-manifest/2`; `"schema": "ensemble-class-verify/1"` in ensemble-20261207/ (the hits are programs, tests, and records of other classes or of definition 135) @ 2ed40309a0de

| file type | compared with instead |
|---|---|
| class manifest and class report of stat, seed, universe and lateral | the 135 universes' manifest (sha256 `f05244e39a20eee3a852a666b795cd49e14cead5dbfeff1bccc3979fd46e807c`) and report (`4a26867b8279926ac43c3fdf4a1a87c8f7abbf8c0230f7ae127058af8e203398`), both printed in `../verify-arrays-run-20261211/fetch-20261211T074107Z/s.out`; for definition 139, the programs that write them: `class_manifest_arrays_a.py` (sha256 `0c74b9e7a3b6ff551795f9990dd6439c809982f20c63f38ab6250f17d5113817`) and `class_verify_roster139.py` (`078ab1671cf05a9be58314cab2a44ff05c450175555cef9ddb2781b99f508c62`) |
| class manifest and class report of the central | nothing. The central (`../central139-20261222/README.md`) has a run record but neither of these |
| product meta of stat, seed, universe and lateral | the 135 release's products in `../../s1/readout/s1_assembly/`: 20 stat, 80 seed, 175 universe and 10 lateral, each at its sha256 in that folder's `SHA256SUMS` |
| `x01` | nothing further was needed: the file is in this repository, `docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz` (sha256 `8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d`). An earlier version of this page said that it was not |
| any grid binning | nothing: none is declared yet |
