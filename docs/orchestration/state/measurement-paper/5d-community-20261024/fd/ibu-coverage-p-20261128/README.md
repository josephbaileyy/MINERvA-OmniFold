# IBUCOV-P: binned IBU's held-out-tune errors graded against OmniFold's C_T′ (APPROXIMATE)

The declaration is [`IBUCOV-P-DECLARATION.md`](IBUCOV-P-DECLARATION.md) (#1458). This directory holds its code,
tests, mutants, the independent read and the data records. **No result is here yet.** The run record `ibucov_p.json`
goes to the director first, COVFIX-blind, and is committed only after the director's routing ruling.

## Files

| file | what |
|---|---|
| `ibucov_p.py` | the readings R1–R4, labels and controls of the declaration (§§2–5); local only |
| `test_ibucov_p.py` | 34 tests on a synthetic tune at the real scale (1e-39), with an ill-conditioned C_T, built with the real COV2D modules at their pins; reads no data |
| `mutants_ibucov_p.py` | 54 mutants, each in a temp-dir copy |
| `receipts/mutation.txt` | the receipt on the final sources: **54/54 killed**, sources unchanged, 19:56:58Z–20:54:08Z |
| `receipts/mutation-run1-superseded.txt`, `receipts/mutation-run2-superseded.txt` | run 1, stopped by SIGINT after the read (13 of 49), and run 2 (55/60), with every survivor dealt with in `POSTREAD-CHANGES.md` |
| `receipts/postread.diff`, `receipts/POSTREAD-CHANGES.md` | every change from the Grok-read sources to the final ones, one line each with its reason (the director's request) |
| `receipts/tests.txt` | the final suite's output |
| `reads/grok-20261128/` | the independent read, verbatim, with its README (including what it read outside its tree) |
| `data-records/` | the `blocks_g2r` copy log and the stray-copy removal records (below) |

**How to run** (local, after the sha checks inside):

    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
        python3 -I -B ibucov_p.py --repo <repo root> --blocks-dir /Users/josephbailey/ibucov-data/in --out ibucov_p.json

The script refuses (STOP) unless all four thread variables are 1. The tests run with
`python3 -I -B test_ibucov_p.py`, with the same thread variables.

## OmniFold's C_T′: the local copy, under cov2d's no-objection (2026-11-28, 18:48:35Z)

`blocks_g2r_<T>.npz` is not committed. cov2d's conditions, carried here as the director instructed:
1. **A plain cp from the source;** it was never moved or touched. Each copy and its source were checked against
   AR23 `c060cb40232e0112ec440951f94841e87fc98b542a165eed2c8242898508a70a` and G18
   `55ad7cc4faa4680b49391a9d68f52fcaa707150bd1300915063d66a16be9bfbe`, before and after the copy:
   [`data-records/copy-log.tsv`](data-records/copy-log.tsv) (18:53:55Z, both PASS). `ibucov_p.py` checks each copy
   again by sha256 before any use (`read_tune` → `pinned`), and `score_g2r_<T>.json`'s `blocks_npz_sha256` must name
   the same digest.
2. **The copies are never committed.** They are removed by literal path, manifest first, once this study's receipt
   merges and the director confirms.
3. **Results go to the director only.** Nothing reaches tune-generator or the COVFIX lane, including any `score()`
   grade, count or label on IBU estimates.
4. **Reads and agents run from a directory holding only the copied inputs.**

**One stray copy, disclosed and removed** (the director's ruling, 2026-11-28). A mistaken run of a since-removed copy
mode wrote `/Users/josephbailey/ibucov-data/in-AR23-src/blocks_g2r_AR23.npz` (the correct bytes, `c060cb40…`). It was
never read or used. It was removed by literal path after a one-row manifest
([`data-records/stray-removal-manifest.tsv`](data-records/stray-removal-manifest.tsv), MATCH), and the empty directory
was removed with it ([`data-records/stray-removal-log.txt`](data-records/stray-removal-log.txt), 18:54:49Z). The
source and the sanctioned copy were unchanged.

## The independent read and what changed after it

Grok's read of the code found no BLOCKER, 2 MAJOR and 4 MINOR. All were fixed. Mutation run 2 then left 5 survivors:
- two were equivalent (a redundant `finite()`, now removed);
- two were in a copy mode that was never used, now removed;
- one needed a test, now added.

The director checks `receipts/postread.diff` instead of a second full read, because the changes after the read are
removals and one added test.
