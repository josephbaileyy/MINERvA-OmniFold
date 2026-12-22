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
| `x01` | pinned npz: `phi_cv` (14 values, one per fine pT bin) and `scale` (2 × 14) |
| `input_manifests` | list of pinned files, schema `ensemble-inputs/1`: the digests of the universe weight files and the lateral dumps |
| `weight_dirs` | `{"bank": …, "detector": …}`: the directory names of the two weight sources inside those manifests |
| `cmodel` | pinned npz, plus `key` and `abs_key`: the fractional and the absolute model covariance on this binning. Null is allowed in plumbing mode only |
| `classes` | object with `central`, `stat`, `seed`, `universe`, `lateral` |

Each class is `{"rosters": [pinned file, …], "manifests": [{"path", "sha256", "root", "report"}, …]}`:
- a **roster** is an `ensemble-roster/1` TSV: line 1 `# ensemble-roster/1`, line 2 the header `definition class writer stem
  task_argv_sha256`, then one tab-separated row per member. `definition` must be the inputs file's.
  `class` and `writer` are the roster's own words and are not compared with the names in this file: the frozen rosters
  say `C_stat set A`, `C_seed`, `universes` and `laterals`. `central` has an empty roster list;
- a **manifest** is an `ensemble-class-manifest/2` TSV. Its `product` and `side` paths are relative to `root`;
- a **report** is the class verifier's pinned `ensemble-class-verify/1` JSON for that manifest. `C-COMPLETE.pass` and
  `C-REPEAT.pass` must both be true, and `manifest.sha256` must be this manifest's. Null is allowed in plumbing mode only.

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
  - `edges`: an object naming one or more of the axes `pt`, `pz`, `eavail`, `q3`, `W`, each with a list of increasing
    edges. Every edge must be an edge of the union grid on that axis. An axis that is not named is summed over its full
    range;
  - `value`: `density` (D_c is the product of the output cell's widths on the named axes) or `integral` (D_c = 1);
  - `declaration`: a pinned file, the committed declaration that allows this projection.
  - Output cells are in C order over the named axes, in the axis order above. A union cell outside the named edges belongs
    to no output cell.

**No `grid` binning runs until its declaration is committed.** The assembler keeps a list of accepted declaration digests
and refuses any other; today that list is empty, so every `grid` binning is refused.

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
- the **product**: `xsec_flat` (65,856 values, cm²/nucleon per unit volume, fine grid) and `meta`;
- the **side file**: `union_edges_0` … `union_edges_4`, `union_xsec` (17 × 16 × 7 × 7 × 6, float64, same unit) and `meta`.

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
- Every member check of §3 runs, but a class's member set may be incomplete.
- It writes one JSON, schema `v2-s1-plumbing/1`: per class, the number of members checked and the largest C-UNION (a)
  deviation. **It writes no cross-section value and no uncertainty.**
