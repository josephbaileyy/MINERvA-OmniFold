# V2-COVCMP, the projection half: file list

Written by tier3-design on 2026-12-22 from committed fetch records. No result file was opened. It is the list that section 8, step 2 of
the declaration asks for (sha256 18dce403153c277ae6c4a68be0b5dd8fd7c22cef8d8e75e817fcf950fd15acef, bound at
234dada48aa3877101eb299355a8eee53beff4f0). The 2D half has its own list: `half2d/FILE-LIST.md` at afab4008045c5f17e0197747ea557478313b3c22,
sha256 7f0efdb763b78c16c4ba33e085b969458aab62672e345159ab09b6bb289587af, under the director's ruling COVCMP-2D-VERDICT-1222.

**CANNOT AUTHORIZE:** a fetch, a run, opening a result, or any contact with NERSC.

## The three tables

| table | rows | sha256 |
|---|---|---|
| `COVCMP-FILES.tsv`: member, sha256, bytes, path, source | 4,969 | `575d892db3987e0c2803a279d3f56a9c1875c33c3b952ff1aa0d8fa2b2a47f47` |
| `COVCMP-PRODUCTS.tsv`: the same columns | 4,969 | `c5e04fd7d6337c4ab0178422d2624903ef916e47c47b9a075b648a0b46547aa0` |
| `COVCMP-ORIGINALS.tsv`: sha256, archive, name | 1,054 | `c76ca94811081a2d35a6581fe6ca08424317c6e75db11719d910948541b6fcb5` |

- Checked at main 7bbaf911d8593371b9a1f4b1a0c47843f722b312: every row of the first two tables has its path and sha256 on one
  line of the fetch named below, and every row of the third is in LL5D's tape manifests. limitation-resolver checked the first and third
  tables with a separate script.
- **`COVCMP-FILES.tsv` lists the union histograms, `COVCMP-PRODUCTS.tsv` the product file beside each one.** The products are needed for
  control 3 (the fine histogram) and for spread and coverage (each pseudo-experiment's recorded lateral signs and normalization draw).
  limitation-resolver found that they were missing and made that table (`make_products_table.py`,
  `225eb80a83cf31100cb9c62b875aa3ea23103ccd64a83f8540ea24979e3c79ad`). tier3-design checked that each product pairs with its union file by
  member folder and source, and that its size is the recorded one.
- **Per tune (G18 and AR23):** the central, the seed check, 175 universes (100 flux, 75 interaction and detector), replicas 1-2,000 and
  300 pseudo-experiments in the reading `all`: 2,477. Twice that, plus 15 shared files, is 4,969. No `minus2` file is listed.

## Classes and their verdicts

`E` = `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207`;
`L` = `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ll5d`.

The rows and verdicts below hold for the union histograms and for the products beside them.

| source in the table | rows | fetch holding path and sha256 | verdict record |
|---|---|---|---|
| `rerun` | 1,043 | `E/ll5d-launch-run-20261215/fetch-20261216T034144Z/s.out`, `eab1bbf0...` | `E/ll5d-launch-run-20261217/class-verdict.json`, PASS; `end-acceptance.txt` beside it |
| `rerun-supp` | 8 | `E/ll5d-launch-run-20261217/fetch-20261217T182611Z/s.out`, `a6a5d9a9...` | the same |
| `validation` (AR23 central, replica 1, pseudo-experiment `ll5d_ar23_toy_all_4761060`) | 3 | `E/ll5d-launch-run-20261213/fetch-20261213T203715Z/s.out`, `74acedc3...` | `E/ll5d-launch-run-20261213/class-verdict.json`, PASS |
| `new` (replicas 51-2,000) | 3,888 | `E/ll5d-launch-run-20261218/fetch-20261219T012157Z/s.out`, `85288f91...` | `E/ll5d-launch-run-20261220/end-acceptance.txt`, PASS |
| `new-supp` | 12 | `E/ll5d-launch-run-20261220/fetch-20261220T035122Z/s.out`, `2e166dbe...` | the same |
| `datacentral135` | 1 | `E/ll5d-datacentral-mprime-run-20261215/fetch-20261215T162557Z/s.out`, `d86c70e4...` | `VERDICT.txt` beside it, rc 0 |
| `laterals135` | 10 | `E/lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out`, `daa66887...` | the same file: line 162 `main: PASS`, 295 `C-REPEAT PASS`, 296 `repeat: PASS`; accepted in that folder's README, "Run 3 passed" |
| `cmodel135` | 4 | `E/model-spread-b-20261211/receipts/fetch-20261219T233328Z/s.out`, `0953bcc2...` | the same file: line 35 `pilot main: PASS`, 94 `C-REPEAT PASS`, 95 `pilot repeat: PASS`, 1621 `"verdict": "PASS"` |

The three `validation` members were not run again in the rerun set, so its 1,657 members do not include them.
<!-- absence-ok: a statement of which members the class verdict covers; the verdict file gives the count of 1,657 -->

## LL5D's original files (control 2 only)

The 1,054 originals are 600 pseudo-experiments (`toys.tar`) and 454 null-role unfolds (`null_roles.tar`). They have no single class
verdict. The director's ruling COVCMP-LL5D-ORIGINALS-1222 (2026-12-22) lets four records stand in for it, **for control 2 only**:

1. **Hashes:** every file matches LL5D's committed tape manifest (`L/hpss-u/run/cluster/manifests/SHA256SUMS.toys` and
   `SHA256SUMS.null_roles`), checked again after the tape read.
2. **LL5D's gates before production:** walls PASS, controls PASS, clipcheck PROCEED (`L/bulk/node/logs/connect-bulk.log.txt`, lines 9-11).
3. **The failed job codes:** the two rulings in the bulk receipt (`L/bulk/README.md`). The 65 calls with rc 8 are the declared access-time
   deviation, and their products may be graded. For the one call that crashed (rc 129), the 20 original products stand. Its rerun is only
   the evidence for them: it was equal on all 20.
4. **The link to the readouts:** the bulk receipt records that the committed readouts graded these files. Nobody has matched them file by
   file; control 2 tests that link.

LL5D's coverage grade is a result and is not used. **If control 2 does not reproduce the committed counts exactly, that is a STOP and goes
to the director,** before anyone looks for an explanation.

## Control 2's other inputs

| input | where | sha256 |
|---|---|---|
| `s1_assembly.npz`, 119,273 bytes | not in the repository; already home: `/home/agent/ibu-chi-data/copyhome/run5a-20261222T095516Z/unpacked/s1-20261024/s1_assembly.npz` | `db000707780d4d6da65389be9adedfd9a3ba6552a255f6ce81ccbdd0b8eb72a4` |
| LL5D's C_model fractions | `C_model_frac` in `s1_assembly.npz`, checked against `nd-unfolding/pv-ladder/readouts/cmodel_5d.json` | `3cfdc6a5b8c6cea5f99b4678e27f6ca5f7973ee57a79b9d139798f0751cfcd60` |
| flux weights | `docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt` | `e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2` |
| MINOS factors | `docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz` | `8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d` |
| 16-cell map | `nd-unfolding/pv-ladder/readouts/h2_definition.json` | `b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89` |
| the ten saved lateral endpoints | in the repository, named in V2-F2D's `INPUTS.tsv`, rows 228-237 | in the same rows |

limitation-resolver named the first five. tier3-design hashed all five: four at main 7bbaf911d8593371b9a1f4b1a0c47843f722b312, and
`s1_assembly.npz` from the copy at home.

## What must be copied

- **From scratch:** the 4,969 union histograms (about 3.8 GB) and the 4,969 products (656 MB): 9,938 files, about 4.5 GB. Two union
  files are already home from the closure copy of 2026-12-22, `ll5d_g18_central_T` and `ll5d_ar23_central_T`. Copying them again keeps the
  set in one place.
- **From tape:** the 1,054 originals, in HPSS under `/home/j/josephrb/mnv-ll5d-unfolds-r2-20261116/`. This part needs its
  own GO, after version 2's own runs and copies.
- **Nothing else is needed:** control 2's other inputs are at home or in the repository.
- 18 rows of `COVCMP-FILES.tsv` have no size, because their records gave none: the 15 shared files and the 3 validation members. They are
  checked by sha256 alone.
