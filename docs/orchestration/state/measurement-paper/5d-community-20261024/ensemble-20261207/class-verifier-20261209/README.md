# ENSEMBLE class verifier, §7 item 6 (ens-build, 2026-12-09)

`ensemble_class_verify.py` runs **C-COMPLETE** (ENSEMBLE-DECLARATION.md §5) for one class against its FROZEN
roster and its class manifest. It recomputes C-LINK for every side file and column. It is local code with tests;
nothing here runs on NERSC, and it reads only the files a manifest names.

    python3 -I -B ensemble_class_verify.py --class <roster ensemble> --manifest M.tsv --expect-manifest-sha256 <sha> \
        --root <dir the manifest's paths are under> --report OUT.json
    python3 -B test_ensemble_class_verify.py
    python3 -B mutants_class_verify.py [--jobs 1]       # on mirrors, never the live tree

Exit 0: complete. 3: incomplete (a member missing or failing; never filled by substitution). 2: refused (a pin, the
manifest's form, an unknown class, or a member outside the roster). The report is written exclusively.

## The roster

`release-finegrid-20261207/RELEASE-MANIFEST.tsv` (`c4b08f33…`, the declaration §1): its `fine-grid unfold` rows,
by `ensemble`. No option replaces it: `--roster` and `--expect-roster-sha256` are gone (read 1, B3). The roster's
header, LF line ends and cell count are checked. A file name is listed once per class; one product may belong to two
classes (`L-5D-PV_e_closure_nuwro`, `L-5D-PV_e_genie_mec`: closure and model spread). A test pins the twelve classes and their counts at HEAD. The counts are central 1, set A 50, seeds 80,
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

Each kind's layout is its wrapper's own:
- (A) `ensemble_data.publish_verdict`: `ensemble_data.done` (`ensemble-data/1`), `SHA256SUMS`, `run.json`;
- (B) `ens_capture.finish_run` (#1900): `<stem>.done` (`ensemble-capture/1`), whose `sha256sums` is
  `<stem>.SHA256SUMS` and whose `run_record` is `ensemble-union/<stem>.json`. One (B) marker may hold several
  members of one invocation.

Then, per row:
- the row's product file is named the member, so one run cannot stand for another member's row (read 1, B1);
- the done marker has verdict PASS and no repeated JSON key;
- the SUMS hash to the marker's `sha256sums_sha256` and list exactly the marker's `products`;
- those products include the product, the side file, the (A) column and the run record, each at the manifest's
  digest; EVERY listed file is opened and hashed;
- the run record has verdict PASS and a named node. Its product record has the product's sha256, identity and stem:
  for (A) the record itself; for (B) the ONE `side_files` entry of this product, which also names this side file at
  its digest, with a passing `complete`;
- the product holds no 0-d array but its meta (`product_identity_sha256` hashes `np.ascontiguousarray`, which turns
  0-d into length one);
- every file is read with `O_NOFOLLOW` at each component, after the path check;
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

**(B) done markers** are `ensemble-capture/1`, written by `ens_capture.finish_run` in the reference-free revision
(#1900). Each schema is accepted only for its own kind. The (B) fixture uses `finish_run` when it is on the path,
else `finish_run_like`, a copy of it at #1900's read-1 fix. `test_the_b_fixture_is_finish_runs_layout` compares the
two byte for byte. It skips, saying why, until the first head that holds both #1899 and #1900.

## Decisions this leaves, with defaults

- **Who writes the manifest.** Default: each class's arrays package, from its fetched records. A manifest builder can
  join this package once one class's run layout exists.

## Fixtures

The tests build each member's out dir with the data wrapper's own `publish_verdict` (`run.json`, `SHA256SUMS`, the
done marker) and `ensemble_common`'s writers (`write_npz_x`, `make_column`, `column_meta`,
`product_identity_sha256`). So the fixture format is the writer's, not a copy of it. Each failure test re-publishes a
self-consistent member with exactly one property wrong, and it asserts the reason as well as the exit code.

## Tests and mutants

`test_ensemble_class_verify.py`: 47 tests (1 skipped until #1900 is on main; 31 at runs 1-2). `mutants_class_verify.py`
defines 48 mutants (32 at runs 1-2), each removing or weakening one check; `--only V19 ...` runs a subset.
- **Run 1** at `80de797d` (`mutants-class-verify.txt`): 30 of 32 killed. V7 (SHA256SUMS not compared with the done
  marker) and V28 (the manifest's line endings not checked) survived.
- **Two tests added** at `ffa87360`: `test_sha256sums_listing_another_set_than_the_done_marker` and
  `test_a_manifest_without_its_final_newline`.
- **Run 2** at `ffa87360` (`mutants-class-verify-run2.txt`, one job, nice 19): 32 of 32 killed. V7 and V28 are now
  killed by those two tests.

**Read 1** (codex-school, at `49b14367`, `read-codex-school-1/`): NOT READY, 3 BLOCKERs, 4 MAJORs. Each finding and
its fix:
- **B1, one run satisfying two rows**: a row's product is named its member.
  Test: `test_one_run_cannot_satisfy_two_rows`, the reader's own reproduction.
- **B2, the (B) layout**: the verifier reads finish_run's names and the product's `side_files` entry. An (A) bundle
  relabelled `ensemble-capture/1` FAILS.
  Tests: `test_a_complete_class_passes` (B), `test_a_b_invocation_of_several_members_verifies_each`,
  `test_an_a_shaped_bundle_relabelled_capture_fails`,
  `test_a_b_record_naming_its_member_twice_or_another_side_fails`, `test_a_b_record_whose_complete_failed_fails`,
  `test_a_b_record_without_the_members_entry_fails`.
- **B3, `--roster` replacing the frozen roster**: the options are removed; the tests run `main` through a shim that
  sets ROSTER.
  Test: `test_the_cli_takes_no_roster`.
- **M4, a 0-d array and C-LINK**: refused in the product. `product_identity_sha256` is unchanged, since changing it
  would change every identity already written.
  Test: `test_a_0d_product_array_fails`.
- **M5, unchecked listed files and repeated keys**: every listed file is hashed; markers and records are parsed
  with repeated keys refused.
  Tests: `test_every_listed_file_is_opened`, `test_a_marker_repeating_a_key_fails`.
- **M6, crashes without a verdict**: a non-object marker, a non-npz product, `TypeError` and `AttributeError` fail
  the member. A report that cannot be written is a refusal (exit 2).
  Tests: `test_malformed_inputs_fail_without_a_crash`, `test_a_report_that_cannot_be_written_is_a_refusal`.
- **M7, check-then-read**: reads use `O_NOFOLLOW` per component.
  Test: `test_reads_never_follow_a_symlink`.

Containment under a member's own output directory is not asserted, since the run layout above the marker is the
arrays package's. A row is bound to its run by the product name, the run record's stem and digests, and the marker's
listing.

`mutants_class_verify.py` gains V33–V48, one per new check; the anchors of V7, V8, V9, V15 and V26 follow the code.
- **Run 3** at `3506a851` (`mutants-class-verify-run3.txt`, one job, nice 19): 46 of 48 killed. V19 (the report
  may be overwritten) survived because `open(..., "x")` also refuses, with a message that also says "exists"; V35
  (the (A) marker name not checked) survived the 46 tests as they stood: none renamed the (A) marker.
  <!-- absence-ok: a statement about this package's own test file at 3506a851, evidenced by the run-3 line itself -->
- **Tests strengthened** at `916d90f2`: `test_the_report_is_exclusive` requires the verifier's own refusal
  before any read; `test_an_a_marker_under_another_name_fails`.
- **Survivors re-run** at `916d90f2` (`mutants-class-verify-run3-survivors.txt`): V19 and V35 killed.
