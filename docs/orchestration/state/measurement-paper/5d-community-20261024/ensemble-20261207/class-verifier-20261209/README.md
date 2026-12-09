# ENSEMBLE class verifier, §7 item 6 (ens-build, 2026-12-09)

`ensemble_class_verify.py` runs **C-COMPLETE** (ENSEMBLE-DECLARATION.md §5) for one class against its FROZEN
roster and its class manifest. It recomputes C-LINK for every side file and column. It is local code with tests;
nothing here runs on NERSC, and it reads only the files a manifest names.

    python3 -I -B ensemble_class_verify.py --class <roster ensemble> --manifest M.tsv --expect-manifest-sha256 <sha> \
        --root <dir the manifest's paths are under> --report OUT.json
    python3 -B test_ensemble_class_verify.py            # 29 tests
    python3 -B mutants_class_verify.py [--jobs 1]       # on mirrors, never the live tree

Exit 0: complete. 3: incomplete (a member missing or failing; never filled by substitution). 2: refused (a pin, the
manifest's form, an unknown class, or a member outside the roster). The report is written exclusively.

## The roster

`release-finegrid-20261207/RELEASE-MANIFEST.tsv` (`c4b08f33…`, the declaration §1): its `fine-grid unfold` rows,
by `ensemble`. A test pins the twelve classes and their counts at HEAD. The counts are central 1, set A 50, seeds 80,
universes 175, laterals 10, C_resp 11, C_PL,5D 34, F0 8,545, model spread 6, and LL5D 454 + 1,200 + 8.

**(A) or (B)**, fixed per class. §3.2 gives weight columns to the data classes only, and §4's (A) count of 2,310
captures is those seven classes: central, set A, seeds, universes, laterals, C_resp and C_PL,5D. Columns are
required for (A) and forbidden for (B).

## The class manifest (`ensemble-class-manifest/1`), a new format this package defines

    # ensemble-class-manifest/1
    member  reference_sha256  done  done_sha256  product  product_sha256  side  side_sha256  column  column_sha256

There is one tab-separated row per member, with LF line ends. The member and its reference sha256 are a roster row
of the class. The paths are relative to `--root`, with no `..`, no absolute path and no symlink at any level. For a
(B) row, `column` and `column_sha256` are `-`. The class's arrays package (§7 item 1) writes the manifest after its
runs, and its sha256 goes into that package's records.

## Per member

The layout is the one `ensemble_data.run_member` publishes:
- the done marker `ensemble_data.done` (`ensemble-data/1`) has verdict PASS;
- `SHA256SUMS` in its directory hashes to the marker's `sha256sums_sha256` and lists exactly the marker's `products`;
- those products include the product, the side file, the (A) column and `run.json`, each at the manifest's digest;
- `run.json` has verdict PASS, a named node, and the product's sha256, identity and stem;
- the side file is `ensemble-union/1` with `union_xsec`, and its `product_identity_sha256` is the product's,
  recomputed (C-LINK);
- for (A), the column is `ensemble-column/1` with `w` and meta only. It carries the same identity (C-LINK), `w` has
  the meta's dtype and `n_rows`, and its `definition`, `input_npz_sha256` and `table_sha256` are the side file's.

**Re-hashing against the run record** (the director's binding requirement, 2026-12-09). The wrappers' own
completeness checks never compare a side file's bytes with its recorded digest; only the writer records it
(`ens_capture.py:366`). So C-COMPLETE re-hashes every product, side file and column. Each must equal the manifest's
digest, which must equal the digest the member's run record (`ensemble_data.done`'s products, `SHA256SUMS`, and
`run.json`'s `product_sha256`) names. A file changed after its record FAILS. That holds whether or not the manifest
was re-made from the changed bytes (`test_files_altered_after_their_record_fail`).

**C-SAMECODE's evidence.** Every side file's meta records its wrapper's code digests (`code_sha256`). They must
be one set across the class, and the report carries it (`code_sha256`, `code_uniform`). With `--expect-code-sha256
CODE.json` (path -> sha256), the set must equal the given one exactly. The ll5d_b launch gate passes its deploy's
digests (agreed with limitation-resolver, 2026-12-09).

**(B) done markers** are `ensemble-capture/1`, in `ensemble_data.publish_verdict`'s shape. ens_capture.py will
write them in the reference-free revision. Each schema is accepted only for its own kind.

## Decisions this leaves, with defaults

- **The (B) done marker.** Until the reference-free revision lands, no (B) member has one, so a (B) class stays
  INCOMPLETE. The verifier does not guess another format.
- **Who writes the manifest.** Default: each class's arrays package, from its fetched records. A manifest builder can
  join this package once one class's run layout exists.

## Fixtures

The tests build each member's out dir with the data wrapper's own `publish_verdict` (`run.json`, `SHA256SUMS`, the
done marker) and `ensemble_common`'s writers (`write_npz_x`, `make_column`, `column_meta`,
`product_identity_sha256`). So the fixture format is the writer's, not a copy of it. Each failure test re-publishes a
self-consistent member with exactly one property wrong, and it asserts the reason as well as the exit code.

## Tests and mutants

`test_ensemble_class_verify.py`: 31 tests. `mutants_class_verify.py` defines 32 mutants, each removing or weakening
one check.
- **Run 1** at `80de797d` (`mutants-class-verify.txt`): 30 of 32 killed. V7 (SHA256SUMS not compared with the done
  marker) and V28 (the manifest's line endings not checked) survived.
- **Two tests added** at `ffa87360`: `test_sha256sums_listing_another_set_than_the_done_marker` and
  `test_a_manifest_without_its_final_newline`.
- **Run 2** at `ffa87360` (`mutants-class-verify-run2.txt`, one job, nice 19): 32 of 32 killed. V7 and V28 are now
  killed by those two tests.
