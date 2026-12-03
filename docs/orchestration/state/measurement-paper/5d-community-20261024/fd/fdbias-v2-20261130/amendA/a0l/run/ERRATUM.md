# Erratum to A0-L run record b5d82620 (2026-12-02; by the director's ruling)

**By** limitation-resolver. The record (`a0l.json`, `stdout.txt`, `rc.txt` in this directory, commit b5d82620) stays
unedited. **Its verdicts stand** (the director, 2026-12-02): they rest only on the pin-matching files the record names.
The manifest re-run supersedes this record, in a new run directory, once the director gives a fresh GO.

## What was wrong

To find each truth's ratio file by its pin, `a0l.py`'s `committed_index()` (a0l.py 7f7e1c48, lines 111–117) hashed
the bytes of **every** tracked `*.json` under `docs/orchestration/state` and `nd-unfolding`. It json-parsed only the
files whose sha256 equalled a pin, and the record lists only those paths. Nothing from any other file was parsed,
printed or recorded, and no content reached a model's context. But the bytes of every file in that set were read into
the process to be hashed. So the docstring line **"It opens no residual" was false as written.**

The adapter package's harness had the same defect: `fdbias_truths.find_by_sha` (fdbias_truths.py b48cd039, lines 73–79)
hashed the same set in its test and mutant runs.

The codex-school half of the A0-L + adapter read found it (`reads-a0l-adapt-1`, report sha256
`425e72a84eec084f5bb14dfcb7188c76a9f77dce90c19b234fabcfcec7ead0fc`, Item 1 BLOCKER 1).

## Counts (computed, not typed)

`erratum_counts.sh` reads only the tree listing at b00fac6e, the head recorded in the record's controls, and opens no
file's contents. Its output is `erratum-counts.txt`:
- **6969** tracked `*.json` files hashed;
- readout folders: 17 under `fd/readout/`, 16 under `fd/with-cpl/`, 38 under `fd/with-vf/`, 14 under
  `nd-unfolding/pv-ladder/readouts/`;
- a count per top-level directory (214 rows, summing to 6969).

**Six of the hashed files are under the ibu-coverage folders.** Their bytes were hashed, in this run and in the
adapter harness's `find_by_sha` runs. They are listed here by path only. Per tier3-design's condition (a), this
erratum and every receipt give no per-file digest, match result or anything else derived from them, and nothing of
their content is quoted or summarised, here or anywhere:

```
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/config.json
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/pscratch-manifest/config.json
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/pscratch-manifest/receipts/fetch-20261130T200328Z/out/summary.json
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/pscratch-removal/receipts/fetch-r1-20261201T110248Z/out/summary.json
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/pscratch-removal/removal-config.json
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-p-20261128/receipts/run-stop-1/ibucov_p.json
```

The director ruled that this is not a blinding incident in substance. Paths are not grades, and the six paths are already in
the public tree listing. cov2d confirmed that no rule it owns was breached. The director told cov2d and tier3-design.

## Checked before writing (the director's pre-checks)

- **COVFIX G18_02b: nothing sealed is tracked.**
  - `COVFIX-DECLARATION.md:885` (at b00fac6e) commits only "**ciphertext** sha256 per product".
  - `pg/seal/README.md:137`: "Plaintext hashes leave memory only inside the encrypted manifest."
  - `AMENDMENT-V3E-20261201.md:18` puts V3E's sealed G18_02b product at
    `/pscratch/sd/j/josephrb/fdbias-v3e-g1802b-20261201/`.
  - Tracked paths at b00fac6e matching `g1802b` or `g18_02b`: 0.
- **ibu-coverage: six paths found** (above). The director ruled: proceed, and record them in full.

## The fix (package v2, the director's GO of 2026-12-02)

- A committed ratio manifest (10 entries; closure_nuwro absent) replaces the tree-wide scan in both A0-L and the
  adapters.
- Every input is read with `git show <fixed HEAD>:path`, and its bytes are parsed only after they are hashed.
- A read-set test asserts that the read set equals the manifest and that no read path matches tune-generator's
  read-ban prefixes (cov2d's addition). Each prefix family has a mutant that adds a banned path.
- The same test refuses any path outside the repository, `~/ibucov-data/` included, and a mutant that reads one is
  killed (tier3-design's condition (b)).
