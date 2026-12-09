# The normalization scalars in every side file and run record

The director (2026-12-09): before the final pilot, record `data_pot`, `n_nucleons` and the flux array's sha256 in
each product's side file and run record. limitation-resolver (LR) wrote the spec. This PR implements it, stacked on
#1900, in a separate PR by the director's agreement.

## The record

Every side file's meta, and every run record, in (A) and (B), carries the key `normalization`:

```
{"source": "--npz", "input_npz_sha256": <the --npz's sha256>, "data_pot": float, "n_nucleons": float,
 "flux_cv_sha256": sha256 of the --npz flux's little-endian C-order bytes, "flux_cv_dtype": "<f8" (etc.),
 "flux_cv_shape": [...],
 "extraction": {"source": "--npz" | "product-meta", "universes": [tags], "flux_universe": tag | null,
                "flux_table_sha256": sha256 | null, "pins_sha256": sha256 | null}}
```

**What it means** (the director's ruling and LR's settlement, 2026-12-09):
- `data_pot` and `n_nucleons` are the extraction's, in every case.
- `flux_cv_*` describe the `--npz`'s flux, which is the CV flux in every wrapper. The name keeps it from being read
  as the flux an extraction used.
- The extraction used the `--npz`'s CV flux and denominator if and only if `extraction.universes == []`. Otherwise
  its flux is `extraction.flux_universe`'s phi from the table `flux_table_sha256` (the CV flux if `flux_universe` is
  null), and its denominator is composed over `extraction.universes` (`fd_1b_mc.compose`).

- `ensemble_common.normalization_of(d, input_npz_sha256)` computes it from a mapping holding the three members.
  - The flux digest is over the array as stored: a float32 flux is hashed as float32, never widened.
  - A big-endian or Fortran-ordered array hashes as its little-endian C-order bytes.
  - A missing member, a non-numeric flux or a malformed digest is refused.
- **`extraction`** is derived from the product's OWN meta (`ens_capture.extraction_of`), never from the argv:
  - **s5p, s5n, pvl and (A):** the `--npz` form, with universes `[]`. s5p's own Flux draw reweights only the
    pseudo-data source; the unfolding MC and the template keep the CV (`s5p_nullexp.py:11-14`). s5n extracts with
    `inputs["flux"]` and `denom_nd` (`s5n_pseudo.py:180-184`); pvl goes through `s5c_unfold` (`:98-99`, `:141-144`).
  - **ll5d_b:** `"source": "product-meta"`. The universes depend on the role:
    - a toy's are its recorded `universes` (`ll5d_b.py:271`);
    - a block's, or a control's other than `setA_b1`, are `[item]` (`ll5d_b.py:228-246`);
    - central, seed, stat, clipmean and `setA_b1` have `[]`.
  - The Flux universe is the one tag whose prefix before its last `_` is `FLUX`, the producer's own rule
    (`ll5d_b.py:265`); more than one is refused. `FLUX` is a copy of `s1_assemble.FLUX`, because no producer module
    may be imported before the scan; a test pins the two equal. No real tag other than `Flux_<n>` starts with "Flux",
    so the test uses a synthetic `FluxFoo_1` to pin the rule.
  - The table and pins digests are copied from the product's meta when there are universes, and are null otherwise.
  - A missing or unknown role is refused, with no side file.
- **(A) `ensemble_data.py`** takes the three values from the writer's own `load_inputs` dict, the one the captured
  unfold read. It binds them to the pinned `--expect-npz-sha256` and writes them to `run.json` and the union side's
  meta. The side's read-back check compares the whole meta, `normalization` included.
- **(B) the four wrappers** read the three members of the writer's `--npz` once, before the writer runs and after
  C-INPUT pinned the file (`ens_capture.normalization`). `np.load` inflates only the members asked for.
  - Reference-free mode: the record is bound to the C-INPUT pin of that path. `recheck_inputs` re-hashes the file
    after the writer.
  - Reproduction mode: `UnionCapture.side` binds it to each product's recorded `input_npz_sha256`. A product that
    records none, or another digest than the pin, refuses with no side file.
  - `UnionCapture` refuses to start without a complete normalization.
  - `complete(writer=)` fails a row whose side carries none, a malformed one, one not bound to its product's digest,
    values other than the run's, a side naming another writer, or an `extraction` other than the one derived again
    from the product on disk. Each wrapper passes its `WRITER`.

## Read before use

- **ens_ll5d_b, both operands (LR's caveat).** For `ens_ll5d_b`, `flux_cv_*` describe the `--npz`. `data_pot`
  and `n_nucleons` are the extraction's for every nature. The extraction's flux is the `--npz`'s only for a nature
  without a Flux universe; otherwise it is that universe's phi (`ll5d_b.py:124-144`). The denominator is the
  nature's own (`ll5d_b.py:142`). Both are fixed by the product meta's item, universes, `flux_table_sha256`,
  `pins_sha256` and `code_sha256`, not by `input_npz_sha256`. `extraction` records which.
- **Reproduction-mode binding (LR's nit).** In reproduction mode the wrapper reads the `--npz` before the writer.
  `side()` binds the values to the digest the writer recorded, but nothing in the wrapper hashes the file it read.
  The writer's `--expect-npz-sha256` catches a wrong file, because the writer refuses and the run STOPs. It does not
  catch a swap between the wrapper's read and the writer's hash. The reference-free mode, the final pilot's mode,
  closes this: C-INPUT pins the file before the writer and `recheck_inputs` re-hashes it after.
- **Cost.** One `np.load` of three small members per invocation, besides C-INPUT's hash. The 5D arrays are not
  inflated.

## Tests

- `test_ens_capture.Normalization`, extraction tests (LR's settlement):
  - `extraction_of` over every role: a toy with `Flux_7`; block `MaRES_0` (universes `["MaRES_0"]`, no Flux
    universe, the table digest set); block `Flux_12`; control `GEANT_Pion_0`; control `setA_b1` and stat (`[]`);
    a `FluxFoo_1` tag that is not a Flux universe;
  - refusals: two Flux tags, no role, the role `capture`, a toy with no universes, a missing digest;
  - `FLUX` equals `s1_assemble.FLUX`;
  - a side whose extraction names another universe than its product's meta fails `complete()`, as does another
    wrapper's side;
  - the `ll5d_b` toy wrapper's sides carry the toy's extraction.
- `test_ens_capture.Normalization` (the first 4 tests):
  - distinct values, a big-endian float32 flux against an independently computed digest, and a Fortran-ordered copy;
  - every side bound to its product's digest;
  - a capture without a normalization, or a product with no or another digest, refuses;
  - a side without one fails `complete()`.
- `test_ens_capture_refree`:
  - the record and every side hold the pinned `--npz`'s values, computed in the test;
  - a changed flux is another digest and STOPs the reference-free run before the writer;
  - side files are bitwise equal on two nodes.
- `test_ensemble_data.test_the_normalization_is_recorded_in_the_run_and_the_side`: (A).
- Fixtures:
  - the refree suite's `--npz` is now a real npz with the three members;
  - the stand-in writers record `input_npz_sha256`, as every real writer does;
  - the capture-only suites (`s5n`, `s5p/pvl`, `ll5d_b`) stub the wrapper-level read, because their `--npz` is an
    argv string, not a file. The read is tested in the two suites above.

Counts, all OK:

| Suite | Tests |
|---|---|
| test_code_guard | 20 |
| test_ens_capture_refree | 52 |
| test_ens_capture | 63 |
| test_ens_ll5d_b | 17 |
| test_ens_s5n_pseudo | 15 |
| test_ens_s5p_nullexp_pvl | 14 |
| test_ens_ll5d_lat | 13 |
| ensemble/test_ensemble_data | 41 |

## Mutants

`mutants/`: run 2 at `fc9e10fe` (`mutants/mutants-norm-run2.txt`, `mutants-run2.py`, `head-run2.txt`; same `spot.sh` and `run.sh`, one job, nice 19): 3 baselines pass, 22 of 22 killed. Run 2 re-ran N1–N15 on the renamed fields (N7 and N14 re-anchored to the new code) and added X1–X7 for the extraction: the block branch dropped; `setA_b1` taken as a universe; the Flux universe matched by prefix instead of the producer's rule; two Flux universes accepted; an unknown role accepted; `complete()` ignoring the extraction; and the digests not required. This README was edited while run 2 ran; no test reads it.

Run 1 at `064b8ea1` (`mutants/mutants-norm-run1.txt`, one job, nice 19, each on a git-init copy): 3 baselines pass, 15 of 15 killed. They include LR's three: the side key dropped (N1), the flux hashed as float64 (N2), and data_pot read from another key (N3). One guard is not mutated: `ens_capture.normalization` refusing an unpinned --npz in the reference-free mode cannot be reached, because C-INPUT pins every --npz first, so a mutant of it would survive without measuring a test.
