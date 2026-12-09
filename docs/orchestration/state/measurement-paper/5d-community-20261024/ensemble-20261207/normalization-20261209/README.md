# The normalization scalars in every side file and run record

The director (2026-12-09): before the final pilot, record `data_pot`, `n_nucleons` and the flux array's sha256 in
each product's side file and run record. limitation-resolver (LR) wrote the spec. This PR implements it, stacked on
#1900, in a separate PR by the director's agreement.

## The record

Every side file's meta, and every run record, in (A) and (B), carries the key `normalization`:

```
{"source": "--npz", "input_npz_sha256": <the --npz's sha256>, "data_pot": float, "n_nucleons": float,
 "flux_sha256": sha256 of the flux's little-endian C-order bytes, "flux_dtype": "<f8" (etc.), "flux_shape": [...]}
```

- `ensemble_common.normalization_of(d, input_npz_sha256)` computes it from a mapping holding the three members.
  - The flux digest is over the array as stored: a float32 flux is hashed as float32, never widened.
  - A big-endian or Fortran-ordered array hashes as its little-endian C-order bytes.
  - A missing member, a non-numeric flux or a malformed digest is refused.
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
  - `complete()` fails a row whose side carries none, a malformed one, one not bound to its product's digest, or
    values other than the run's.

## Read before use

- **`ll5d_b` flux-universe toys.** `ll5d_b.py:144` extracts with `phis[0]`, the drawn flux, when a toy has one. Its
  `normalization.flux_sha256` is the `--npz`'s CV flux, which is what `"source": "--npz"` says. It is not the flux
  that toy's extraction used: the product's own meta records `flux_table_sha256` for that. LR is asked whether
  `ll5d_b` should also record the drawn flux's digest.
- **Reproduction-mode binding.** In reproduction mode the values were read from the file at the `--npz` path before
  the writer. They are bound to the digest the writer recorded, and nothing re-hashes the file after the writer. In
  the reference-free mode C-INPUT pins it before the writer and `recheck_inputs` re-hashes it after.
- **Cost.** One `np.load` of three small members per invocation, besides C-INPUT's hash. The 5D arrays are not
  inflated.

## Tests

- `test_ens_capture.Normalization` (4 tests):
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
| test_ens_capture | 60 |
| test_ens_ll5d_b | 17 |
| test_ens_s5n_pseudo | 15 |
| test_ens_s5p_nullexp_pvl | 14 |
| test_ens_ll5d_lat | 13 |
| ensemble/test_ensemble_data | 41 |

## Mutants

`mutants/`: run 1 at `064b8ea1` (`mutants/mutants-norm-run1.txt`, one job, nice 19, each on a git-init copy): 3 baselines pass, 15 of 15 killed. They include LR's three: the side key dropped (N1), the flux hashed as float64 (N2), and data_pot read from another key (N3). One guard is not mutated: `ens_capture.normalization` refusing an unpinned --npz in the reference-free mode cannot be reached, because C-INPUT pins every --npz first, so a mutant of it would survive without measuring a test.
