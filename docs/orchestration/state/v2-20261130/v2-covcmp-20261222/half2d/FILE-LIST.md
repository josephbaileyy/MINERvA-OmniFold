# V2-COVCMP, the 2D half: file list

Written by cov2d on 2026-12-22, before any error, truth or covariance array was opened for this test. It is the list that
section 8, step 2 of `../DECLARATION.md` asks for (sha256 18dce403153c277ae6c4a68be0b5dd8fd7c22cef8d8e75e817fcf950fd15acef,
bound at 234dada48aa3877101eb299355a8eee53beff4f0), for the separate 2D result only.

**CANNOT AUTHORIZE:** a comparison, a covered count, a sentence in the paper, or any contact with NERSC.

## Class verdict

The director's ruling COVCMP-2D-VERDICT-1222 accepts this reading, in tier3-design's words. It lifts the STOP of section 8,
step 2 for this class only.

> For the separate 2D pseudo-experiments, control 1's class verdict is PASS if, at each tune, the null record's verdict is
> PASS; the grade's record shows no failed control and no stop; the capture record has status OK and an equal regraded
> score; the records name each other's file hashes, are committed, are for the refined estimator, and cover all 300
> pseudo-experiments. The grade itself is a result and is not used. Anything else is a STOP.

The standard error of the bias is sd[(X - T) - b T] / (sqrt(n) mean(T)), n = 300, with the n - 1 standard deviation and X
before the two scoring steps. tier3-design and the director confirmed it on 2026-12-22.

## Files

Paths are under `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/`. "Commit" is the last one on main
that changed the file.

### G18

| file | used for | sha256 | commit |
|---|---|---|---|
| `receipts-cov2d/readout/G18/null_G18.json` | verdict record | `6bd5259d61b062af7b3a8b09af78fc544e3eba48e35a062a28fdcd923b90f6e0` | `479367d6856ffbed38b9154854457c5c88d06419` |
| `receipts-cov2d/readout/G18/score_G18.json` | verdict record | `849766942b3ecd9e6e72fd5db9d1a59815796b3f917875f8d0122b0c639088ec` | `aee649b13519e07dec2563190c8a5cc267da149c` |
| `tier2-20261110/t2a/G18/capture_G18.json` | verdict record | `3e954247c48115c953c6aa62bb33f47cbaca2193bf75ca3169e022fc40bc1da4` | `9140d8a4e3ca27d87f5a3251a2b0df9a0306c564` |
| `tier2-20261110/t2a/G18/E_G18.npz` | errors after the two steps | `846b9d852218b531d605bd955ca9a9037d187e74723077bdfff4557efafc3ba6` | `9140d8a4e3ca27d87f5a3251a2b0df9a0306c564` |
| `receipts-cov2d/readout/G18/blocks_G18.npz` | lateral endpoints, reported bins | `7eb657b82ae953bdf0584eda27264c52a64bcb48baea52dfc194f5efe440ea3d` | `21e9f6a379945edf063271715ecc335ada71d8fb` |
| `receipts-cov2d/pseudo/G18/pseudo_a.json` | recorded draws | `163cf1aaac8b60b6c028c2e6f5fdbb97533f8f6af8d917f2cc0043ded630f416` | `f914688c04215e2d8dcb7770d9a5a445ef4305d0` |
| `truth_G18.npz`, not in the repository | truths | `8bf3f0c868bfbe7ec5b9330f7bcd5472bac11450ad9ef361a1cb92bd26ba2cd7` | named by `null_G18.json`, `inventory.truth_xsec_npz.sha256` |

### AR23

| file | used for | sha256 | commit |
|---|---|---|---|
| `receipts-cov2d/readout/AR23/null_AR23.json` | verdict record | `80274e52c23365e5c6f84fad977576e54507bf186e1d04a8da8d596a75b0ac76` | `36225b2019100e4a4cffe086459d6807880c0530` |
| `receipts-cov2d/readout/AR23/score_AR23.json` | verdict record | `fe5263e904f65892ce26b75fb279441230713c38675c2a3615c59d561c4f5ce1` | `6d111c7762d337a6d8df5dff16574d0e335287c4` |
| `tier2-20261110/t2a/AR23/capture_AR23.json` | verdict record | `e30f6b9301a3a7db94953e1a8e2a5b767483e80b4f8cca637caf5c3381e0600c` | `9140d8a4e3ca27d87f5a3251a2b0df9a0306c564` |
| `tier2-20261110/t2a/AR23/E_AR23.npz` | errors after the two steps | `ccda9c50c6bb1cbbdd2206c8954652f4f77c6cf2b4451e8488601e9896b0a85e` | `9140d8a4e3ca27d87f5a3251a2b0df9a0306c564` |
| `receipts-cov2d/readout/AR23/blocks_AR23.npz` | lateral endpoints, reported bins | `abaebaeae6c9cb075dcb974a420dbf148809d01b2cabc8deda31f318bf6715ee` | `36225b2019100e4a4cffe086459d6807880c0530` |
| `receipts-cov2d/pseudo/AR23/pseudo_a.json` | recorded draws | `bdb7a57d900ab62ee15cfeb6183a5529e04c3b6cfc6e3836c699cafd76595994` | `d827ad2e2fe237428c615bf2cdf33b0c1055650d` |
| `truth_AR23.npz`, not in the repository | truths | `b3895fbb4a0d5f2f4d4c6a4b385379f35089c1dd9fc47d146317558bb454dca1` | named by `null_AR23.json`, `inventory.truth_xsec_npz.sha256` |

The truth files were copied from NERSC to this machine on 2026-12-22 (GO-COV2D-TRUTHS-1222). They stay off the public
repository.

## Which line says it is the refined estimator

| step | committed field or line |
|---|---|
| 1. every product's recorded command line equalled its row of the runs table | `score_G18.json` line 5171 and `score_AR23.json` line 5202: `section_9_9` = 300 products, no problems. The check is `section_9_9` in `2d-unfolding/cov2d/cov2d_readout.py` |
| 2. those tables are pinned | `RUNS_SHA`, line 70 of the same file: G18 `bacf9631...`, AR23 `839ff2d6...`, and `5ef2aca1...` for five G18 rows that were rerun, one of them pseudo-experiment 5720000 |
| 3. the rows ask for the refined estimator | `REFINE`, line 36 of `2d-unfolding/cov2d/jobs/cov2d_jobs.py`: `--bkg-mode negweight-refined --refine-n-estimators 400 --refine-num-leaves 31` |

The tables themselves are not committed. `check_estimator.py` rebuilds all three from the committed code, and each has its
pinned sha256. All 300 pseudo-experiment rows at each tune carry the refined settings (`check_estimator.out.txt`).

## Code

| file | sha256 |
|---|---|
| `covcmp_2d.py` | `91bd72637532248785de539a9d5878dd492db6b18561e6fe5d091b0a6d366dd9` |
| `covcmp_stats.py` | `481aea0ebefa6e17894eb6d9423146ab10a897f8bc814090d5417696cf36a71d` |
| `test_covcmp_2d.py` | `54f80e180d804bcf860d597de167f8ec65dc15adbdc3bbb89b6071d857419223` |
| `check_estimator.py` | `c1469da926b37fabaeb06627a8fb9fd65cca81a2cb3a29a208b166e8362551fd` |
| `2d-unfolding/cov2d/cov2d.py` (the committed scorer) | `76cbceba395bc6bbf8fc5cce9cf44fc0f21354dff8591cbdee578e0fddcaf8ed` |
| `2d-unfolding/cov2d/cov2d_score.py` (the committed scorer) | `6616e14ef32699ac38297382372cb697185212449963b96aed4f40be0b21fe8c` |

limitation-resolver read `covcmp_2d.py`, `covcmp_stats.py` and the tests, and approved them at these hashes on 2026-12-22.
`check_estimator.py` was written after that read, and only prints the check above.

## The run

One run, `covcmp_2d.py --repo <the files above> --truth-dir <the two truth files> --out <new folder>`. Its two tables hold
the bias, its standard error and the spread per bin. They go to the director only, and stay closed until the projection
half's code is approved and frozen. `record.json` holds hashes and counts, no result.
