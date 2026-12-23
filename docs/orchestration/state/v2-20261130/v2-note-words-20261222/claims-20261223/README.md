# The six claims of the abstract and introduction against version 2 (139.57 MeV), PRELIMINARY

- **Result:** claims 1, 2 and 5 fail their conditions. Claims 3, 4 and 6 may stay. `claims.txt` is the program's output, unedited, with the numbers.
- **The conditions** were fixed before any version 2 projected value: `../ANSWER.md`, Part 4, in the program since 6bd8f1bd6b676495980735008db6c082d81ea948.
- **What it means for the text:** nothing by itself. The words of the abstract and the introduction are Joseph's.

**Run on 2026-12-23** at cb39fdaf5c3352dd242fa544ef1a873a70e9275b, which contains main with #2738 (bece015cc6cd6e4be3614a2f5d8789f3af019029). From the repository root:

```
B=docs/orchestration/state/v2-5d-20261222
python3 -B docs/orchestration/state/v2-20261130/v2-note-words-20261222/claims-20261223/run_claims.py . \
  $B/fd/with-vf/data-product/fd_data_product_vf.json c1b18eeffdaa08d9383d93e746319b8ea507a474091148d6b50250d9223038f2 \
  $B/fd/with-vf/readout/vf-with-E/fd_g_readout.json 83d6fd609a611b4d856eafb9c67fb9a834f449938cdfac442d35b4427b733b74
```

- **Programs:** `run_claims.py` 86c727313a1c6d08685d9720f2ad62d7163c9dd418371e8f12dd9a5fed597ce3, `docs/analysis-note/make_values_projection.py` dbc9fe2fb3a7e1a203cd66aed7defce467cfcac7da63654090bba4f1e6441c6b.
- **Output:** sha256 170627c69698b27e5aa31c98d634f1ac0075a94ca15ce919dfe1653dd1c2d820, byte for byte that of the preview at 4bda5c6265c60d15b93a195ac926ac51dfafdc54.
