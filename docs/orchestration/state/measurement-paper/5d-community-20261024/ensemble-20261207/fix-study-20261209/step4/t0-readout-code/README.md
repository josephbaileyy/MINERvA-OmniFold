# Step (iv) T0, W4 + W5: the pairing manifest and the readout, receipts at d50ca39e

**What:** two of the five modules of `../STEP4-T0-INTERFACE-SPEC.md` (§3), with their tests and mutation check:
- **W4** `nd-unfolding/fs4_manifest.py`: the pairing manifest and §4.2's reuse checks;
- **W5** `nd-unfolding/fs4_readout.py`: the smoke readout (§5) and the T0 readout (G3(b), `b_bkg`, the repair
  contrast, `s_control`).

W1–W3 (the wrapper, the queue generator and the runner) are the tier3-design lane's, in their own PR.

**Status:** delivered for the limitation-resolver's read. It authorizes no compute and reads no gate at T1.

**By:** the fs4-readout lane, 2026-12-10.

**No bound file changes.** Both modules import the bound analyzer (`estimator_stability_analyze.py`) and call it;
neither edits it. No test here runs an unfold: the products are stand-ins written with the three bound writers' meta
layouts.

## The files

| file | sha256 at d50ca39e | what |
|---|---|---|
| `nd-unfolding/fs4_manifest.py` | `35600569f9d3987525ec35c4d6a4bec9c6702398dc432ee7868ffabbbda42322` | W4 |
| `nd-unfolding/fs4_readout.py` | `47fc3be45bb1455d535a91244f20c8fe4dc394391dbd735bd46fe20726b7ca5e` | W5 |
| `nd-unfolding/tests/test_fs4_readout.py` | `e6017faf116b433a7cad6fd01433505c6a2ed4a7c2037021e5d149bd67fab0f1` | 113 tests |
| `nd-unfolding/tests/fs4_readout_mutation.py` | `3b776cf8917d7df523bfedbf0416a14efce7102856a11777c2f44f1985353f4f` | 240 mutants |

## The two calls

The runner (W3) calls them as its last step, from the deploy root. There is no other flag.

```
# smoke
python3 nd-unfolding/fs4_manifest.py build --root "$OUT" --products "$OUT/products.tsv" --mode smoke \
    --queue "$OUT/smoke.tsv" --repo . --out "$OUT/read/fs4-manifest-smoke.json" \
  && python3 nd-unfolding/fs4_readout.py smoke --manifest "$OUT/read/fs4-manifest-smoke.json" --repo . \
    --out "$OUT/read/fs4-readout-smoke.json"
# full
python3 nd-unfolding/fs4_manifest.py build --root "$OUT" --products "$OUT/products.tsv" --mode full \
    --repo . --out "$OUT/read/fs4-manifest-full.json" \
  && python3 nd-unfolding/fs4_readout.py t0 --manifest "$OUT/read/fs4-manifest-full.json" --repo . \
    --out "$OUT/read/fs4-readout-full.json"
```

| exit | manifest | smoke readout | T0 readout |
|---|---|---|---|
| 0 | `BUILT` | `PASS` | `T0-READ` |
| 3 | `INCOMPLETE` (a listed product is missing) | `INCOMPLETE` | `INCOMPLETE` |
| 4 | `STOP` (a refusal) | `STOP` | `STOP`, `FALLBACK-REQUIRED`, `UNINFORMATIVE`, `INVALID` |

Neither overwrites its `--out` (exit 4). `--queue` is required in smoke mode and refused in full mode.

## What W4 does

- **The rows.** One row per product of each cell: the 110 reused (T0,R) products at their committed paths, and the
  lines of W3's `products.tsv`. Every field is read from the product's own `meta`.
- **The B factor** is `meta["code_sha256"]["candidate"]` and nothing else. `meta["config"]` is `"R"` on every
  product, B0's included; a test holds that trap.
- **The row identity (Q3)** is the sha256 of the canonical JSON of the experiment info, `split_key`, `pseudo_seed`,
  `jitter_seed`, the truth digests and the two input digests. It holds no cell factor and no run field. Inside a cell
  it is unique, except on FD-STAB §3.2's determinism pair (`nominal`, `A7_mnvtune`), where it must be equal.
- **The pairing.** A (T0,B0) row pairs with the (T0,R) row of the same family and name. They must agree in the
  identity, the inputs, the truth, the split, both seeds, the writer schema and every setting of that writer. Code
  digests and the refinement record are recorded and not compared: they are the cell's factor, or the code's date.
- **The reuse credit (§4.2).** A reused family is credited only if every product's sha256 is its committed pin,
  every row pairs, the family has a witness rerun, and every witness is equal. The pins are FD-STAB's
  `full/SHA256SUMS` for S and B. For C3 a pin exists only where `stage0/INVENTORY.sha256` and the HPSS manifest
  `SHA256SUMS.f0b` agree (P5). A family that is not credited reads `fallback_required`.
- **The witness compare (Q2).** Every array is compared by dtype, shape and bytes. Meta is compared key by key,
  except this closed list: `slurm_job`, `slurm_step`, `seconds_load`, `seconds_unfold`, `refinement.seconds`,
  `code_sha256`, `stability_probe.code_sha256`, and the wrapper's `fs4` block. `code_sha256.candidate` and
  `code_sha256.candidate_refine_override` are cell factors stored among the digests, and they ARE compared. The two
  sides' code digests are recorded side by side.
- **The reads.** Every product is read through one `O_RDONLY|O_NOFOLLOW|O_NOATIME` open, with no retry without the
  flag. On a platform with no `O_NOATIME`, nothing under `/pscratch/` or `/global/` is opened.
- **The fallback.** If `products.tsv` lists (T0,R) rows of a reused family that are not witnesses, those rows are
  the cell's members and the reused products of that family are not read.

## What W5 does

- **The smoke** passes when: each witness is equal, and equal to a file at its committed pin; each reused family
  has a witness; the two `E_sig` are equal array for array; each `E_sig` has its four signal-only fields; every new
  product is finite and a (T0,B0) S product is among them; every refinement fit of every new product has its cell's
  parameters (B0 100/8, R 400/31); and every file a closure opened is a `relocation.json` entry with a pinned
  digest. Anything else is `STOP`.
- **G3(b)** is read on the control cell (T0,R) by the bound analyzer's own reader and criteria:
  `stability_products`, `stability_stats` and `g0_informative`, with the bound bars. The bound reader's
  `numpy.load` is rebound for the call, so that it reads through the same `O_NOATIME` open and only the manifest's
  files at the manifest's digests. A control that passes the bars reads `UNINFORMATIVE`. (T0,B0)'s statistic is
  printed and decides nothing.
- **`b_bkg`** is `X(E_bkg) / X(E_sig) - 1` on all 153 functionals, for both cells (Q7). `E_bkg` of (T0,B0) is its B
  `nominal` row. `E_bkg` of (T0,R) is the B witness rerun, where the list flags one.
- **The repair contrast** is `|b_bkg(T0,R)| / |b_bkg(T0,B0)|` per functional, with no criterion. It is shown on all
  153 and on erratum 1's set as corrected: the 11 supported `J85..J107` and s5e's 12 worst, 22 in all (`J93` is in
  both). The 12 cells of that range with no functional are named. The set is built from the bound analyzer's
  functional names and s5e's committed `diag_receipt.json`, and every count is checked at run time.
- **`s_control`** is FD-STAB §5.2's `cell_sd` of the (T0,R) stability products on the 16 reporting cells.
- **Validity.** A non-finite product, a refinement with another cell's parameters (reused products included), an
  opened file outside the pinned map, or a determinism pair that is not bitwise equal reads `INVALID`.

## Choices the read should check

1. **The opened-file check does not hash the staged files.** It checks that each recorded path is a
   `relocation.json` `files` value with a sha256 in `pins.json`. The stage's own receipt is what ties those digests to
   the bytes.
2. **The closure residuals for T1 are computed here**, from arrays read through the `O_NOATIME` open. The bound
   `closure_products` is not called: it imports `fd_f0_regrade` and reads plainly.
3. **The committed FD-STAB control statistic is compared and not required.** `g3b.committed_fd_stab_control` prints
   the committed values and the largest difference. No verdict reads it.
4. **The smoke holds a witness to the pin.** A rerun that equals a reused file whose sha256 is not the committed pin
   does not pass. The spec's smoke text asks for equality only; this is stricter.
5. **A pinned file is read by its sha256.** `relocation.json`, `pins.json`, s5e's `diag_receipt.json`, FD-STAB's
   committed readout and the sigma receipt are refused if their bytes changed.
6. **No path of an original.** Neither module, and neither test file, names an input original, the original bank or
   detector root, or their directories. A test builds the forbidden strings from FD-STAB's committed queue and
   `relocation.json`. The two reused-product roots that W4 does name are the ones cov2d cleared (spec §5, P6).

## The receipts

`receipts.sh <head> <source> <out dir>` made them in a clean clone at `d50ca39e3e8c04c6d593c123bfd8032366c56456`.

| file | environment | result |
|---|---|---|
| `tests_laptop.txt` | Python 3.12.2, numpy 1.26.4 (the laptop python; no LightGBM) | 113 tests OK, none skipped |
| `coverage.txt` | the same, coverage 7.15.4 | lines and branches of the two modules; `fs4_manifest.py`: 370 statements, 1 not run (line 565), 144 branches, 1 partial; `fs4_readout.py`: 283 statements, 2 not run (line 57, 452), 86 branches, 2 partial |
| `mutation.txt` | the same, nice 19, one worker, BLAS threads 1 | 240 of 240 killed by their named tests; the unmutated suite first, 113 tests, none skipped |
| `syntax.txt` | the same | the four files compile, and parse as Python 3.9; the clone's status is 0 lines |

The mutation check runs only the named test for each mutant. A mutant whose anchor does not occur exactly once, whose
file does not compile, or whose named test did not run is counted as a failure of the check, not as a kill.

There is no run under a LightGBM environment: no test here fits a model, and none is skipped without LightGBM.

## What this does not show

- No real product has been read. The smoke's 8 unfolds are the first real inputs to both modules.
- The cluster's Python is not on record. The four files parse as Python 3.9; W3's `env.log` records the version.
