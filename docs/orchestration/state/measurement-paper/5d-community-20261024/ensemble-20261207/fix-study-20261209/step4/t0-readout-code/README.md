# Step (iv) T0, W4 + W5: the pairing manifest and the readout, receipts at 5d208951

**What:** two of the five modules of `../STEP4-T0-INTERFACE-SPEC.md` (§3), with their tests and mutation check:
- **W4** `nd-unfolding/fs4_manifest.py`: the pairing manifest and §4.2's reuse checks;
- **W5** `nd-unfolding/fs4_readout.py`: the smoke readout (§5) and the T0 readout (G3(b), `b_bkg`, the repair
  contrast, `s_control`).

W1–W3 (the wrapper, the queue generator and the runner) are the tier3-design lane's, in their own PR.

**Status:** revised after the limitation-resolver's read of `a8ac2331` (changes requested), and delivered for its
delta read. It authorizes no compute and reads no gate at T1. The section "What the read of `a8ac2331` changed" lists
the delta.

**By:** the fs4-readout lane, 2026-12-10.

**No bound file changes.** Both modules import the bound analyzer (`estimator_stability_analyze.py`) and call it;
neither edits it. No test here runs an unfold: the products are stand-ins written with the three bound writers' meta
layouts.

## The files

| file | sha256 at 5d208951 | what |
|---|---|---|
| `nd-unfolding/fs4_manifest.py` | `6ed3cd5425553f40615705e8ebf3d98d1c728ccefdb0d5c1f73902cd84f4fda2` | W4 |
| `nd-unfolding/fs4_readout.py` | `992b3cdcb75d242e749c6ea314ac8b5f5e3ca0f2879722030df5923f241f35da` | W5 |
| `nd-unfolding/tests/test_fs4_readout.py` | `069ab20854d9b82eb0c9ff90f96fd88e20338eb3b37da8ef9c3508fb5cab906e` | 120 tests |
| `nd-unfolding/tests/fs4_readout_mutation.py` | `0e4fe14600be299c8803ddb366ee3392b174e92d7ac7e4b039b94cf802cd01fb` | 266 mutants |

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

The order of the verdicts:
- **The manifest** reads `STOP` if it has any refusal, and `INCOMPLETE` only when it has none and a product is
  missing. While a product is missing, two refusals are deferred, because the missing product may be their cause:
  a cell's row count, and a (T0,B0) row with no (T0,R) partner.
- **T0** reads `INVALID` if a validity check failed, before `UNINFORMATIVE` and before `T0-READ`. A reused family
  that is not credited reads `FALLBACK-REQUIRED`; with any other failed check beside it, `INVALID`. An unequal
  witness is the fallback's own cause and does not by itself turn it into `INVALID`.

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
- **Equal means equal in type.** The pairing, the witness's meta compare and the refinement-parameter check compare
  the JSON of each value, so `1`, `1.0` and `true` are three values.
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
- **The fallback.** In full mode, if `products.tsv` lists (T0,R) rows of a reused family that are not witnesses,
  those rows are the cell's members and the reused products of that family are not read. In smoke mode such a row
  refuses: it would exempt its family from the witness.
- **The wrapper's block.** A new product must carry `meta["fs4"]` of schema `fs4-t0-product/1`, with the cell's
  `install`, `install_calls` the integer 1, its family's `entry`, `signal_only` true exactly on `E_sig`, and
  `refine_fits`, `opened`, `opened_roots` and `code_sha256` of their types. A reused product must not carry it.
- **Finiteness** is measured on every numeric array of a product.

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
5. **A committed file is read by its sha256.** `relocation.json`, `pins.json`, s5e's `diag_receipt.json`, FD-STAB's
   committed readout, the sigma receipt, s5c's `contract.json` and the H2 definition are refused if their bytes
   changed. The output's `pins` lists each file the run read with the sha256 it was held to.
6. **No path of an original.** Neither module, and neither test file, names an input original, the original bank or
   detector root, or their directories. A test builds the forbidden strings from FD-STAB's committed queue and
   `relocation.json`. The two reused-product roots that W4 does name are the ones cov2d cleared (spec §5, P6).

The limitation-resolver accepted choices 1–6 as written in its read of `a8ac2331`.

## What the read of `a8ac2331` changed

Required by the read:
1. **A smoke-mode fail-open, closed.** One listed (T0,R) row of a reused family that was not a witness made that
   family a rerun. Its reused products and its missing witness then went unchecked, and the smoke could pass with no
   witness for S, B or C3. Such a row now refuses in smoke mode. `red_before_fix.txt` is the new test on the modules
   at `a8ac2331`: the smoke read `PASS` for each of the three families. `products.tsv` also refuses a task id listed
   twice.
2. **The verdicts' order**, as in the section above.
3. **The typed compare**, as in "What W4 does".

Tests added for mutants the read found alive:
- each committed file's read in the CLI, with the file's bytes changed and its JSON the same;
- the determinism pair in (T0,R), where before only (T0,B0)'s was changed;
- `INVALID` with an uninformative control;
- the wrapper block's schema and each key's type;
- (T0,R)'s own row count in full mode.

Optional items of the read, all taken: `install_calls` must be the integer 1; `entry` must be its family's;
finiteness covers every numeric array; `contract.json` and the H2 definition are held to a sha256.

## The receipts

`receipts.sh <head> <source> <out dir>` made them in a clean clone at `5d208951b677582f35d82389ae7067dda0dd22be`.

| file | environment | result |
|---|---|---|
| `tests_laptop.txt` | Python 3.12.2, numpy 1.26.4 (the laptop python; no LightGBM) | 120 tests OK, none skipped |
| `coverage.txt` | the same, coverage 7.15.4 | lines and branches of the two modules; `fs4_manifest.py`: 378 statements, 1 not run (line 576), 152 branches, 1 partial; `fs4_readout.py`: 295 statements, 2 not run (line 57, 465), 86 branches, 2 partial |
| `mutation.txt` | the same, nice 19, one worker, BLAS threads 1 | 266 of 266 killed by their named tests; the unmutated suite first, 120 tests, none skipped |
| `syntax.txt` | the same | the four files compile, and parse as Python 3.9; the clone's status is 0 lines |
| `red_before_fix.txt` | the same; the worktree at `a8ac2331` with only the new test added (the modules' sha256 are in its header) | the new smoke test FAILS: `PASS` where `STOP` is required, for S, B and C3 |

The mutation check runs only the named test for each mutant. A mutant whose anchor does not occur exactly once, whose
file does not compile, or whose named test did not run is counted as a failure of the check, not as a kill.

There is no run under a LightGBM environment: no test here fits a model, and none is skipped without LightGBM.

## What this does not show

- No real product has been read. The smoke's 8 unfolds are the first real inputs to both modules.
- The cluster's Python is not on record. The four files parse as Python 3.9; W3's `env.log` records the version.
