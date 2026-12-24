# ENSEMBLE class verifier, §7 item 6 (ens-build, 2026-12-09)

`ensemble_class_verify.py` runs **C-COMPLETE** (ENSEMBLE-DECLARATION.md §5) for one class against its FROZEN
roster and its class manifest. It recomputes C-LINK for every side file and column. It is local code with tests;
nothing here runs on NERSC, and it reads only the files a manifest names.

    python3 -I -B ensemble_class_verify.py --class <roster ensemble> --manifest M.tsv --expect-manifest-sha256 <sha> \
        --root <dir the manifest's paths are under> [--repeats R.tsv --expect-repeats-sha256 <sha>] --report OUT.json
    python3 -B test_ensemble_class_verify.py
    python3 -B mutants_class_verify.py [--jobs 1]       # on mirrors, never the live tree

Exit 0: C-COMPLETE and C-REPEAT pass. 3: either does not (a member missing or failing, never filled by substitution;
or a witness failing or missing). 2: refused (a pin, the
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

## The class manifest (`ensemble-class-manifest/2`)

Version 2 is the member receipt of the V2-F2D pin-manifest schema rev 3, (1) (`PIN-MANIFEST-SCHEMA-DRAFT.md`,
`755d423c…`, bound by `DECISION-20261209c`). Version 1, which #1899 shipped, is no longer read.

    # ensemble-class-manifest/2
    member  reference_sha256  done  done_sha256  product  product_sha256  side  side_sha256  column  column_sha256
    attempt  rejected_attempts  rerun_sha256

There is one tab-separated row per member, with LF line ends. The member and its reference sha256 are a roster row
of the class. The paths are relative to `--root`, with no `..`, no absolute path and no symlink at any level. For a
(B) row, `column` and `column_sha256` are `-`. The class's arrays package (§7 item 1) writes the manifest after its
runs, and its sha256 goes into that package's records.

The three version-2 columns:
- **`attempt`:** the accepted attempt id. An attempt is one `--out` directory, and its id is the done marker's
  directory relative to `--root`, so it must equal the directory of `done`, as text. Several rows may name one
  attempt, since one invocation can write several members.
- **`rejected_attempts`:** comma-separated attempt ids, or `-`.
  - Each is checked on disk: a directory, reached with `O_NOFOLLOW` at every component, holding a regular-file
    `STOP.json` or a done marker of the class's kind whose verdict is not PASS.
  - It must hold no PASS marker.
  - An id named twice, the row's own attempt, or another row's accepted attempt is refused as conflicting evidence
    (`v2_f2d_admit.classify`).
- **`rerun_sha256`:** 64 hex for a (B) member whose run record is in the reproduction mode (its control 9 is the
  separate `ensemble-rerun/1` result). It is `-` for every other member: (A)'s control 9 is in its run record's
  `controls`, and a reference-free member has none. The verifier has no path to the rerun result and does not open
  it; the grader authenticates it by this digest (schema (3)).

## The report's version-2 additions (schema rev 3, (2))

The report stays `ensemble-class-verify/1`. Per verified member it adds:
- `attempt`;
- `run_record_sha256`: the done marker's listed digest of the run record, re-hashed;
- the run record's `writer` and `mode`, and `reference_free`. The mode is `reproduction` or `reference-free`;
  anything else fails the member;
- `rejected_attempts` and `rejected`, the evidence found for each rejected attempt;
- `rerun_sha256`.

**C-REPEAT** (ENSEMBLE §0.1) comes from a pinned `--repeats R.tsv`:

    # ensemble-class-repeats/1
    member  attempt  done  done_sha256  product_sha256  side_sha256  column_sha256

- **Each row is one witness.** It is a separate attempt of a manifest member: never a row's accepted or rejected
  attempt, and named once per member.
- **The witness is verified exactly as a member is.** Its product, side file and column are found in its marker's
  listing by the row's digests. Then:
  - it ran on another node than the member's;
  - it has the same writer and mode;
  - its product equals the member's under `ensemble_common.check_rerun`;
  - its side file and column are the member's bit for bit. The side file carries the code set and the identity.
- **The report** carries `repeats [{member, node, witness_node, attempt}]` and
  `C-REPEAT {pass, witnesses, failed, missing_nodes, missing_writers, n_reference_free}`.
- **C-REPEAT passes** when every witness passes and every node and every writer of an accepted reference-free
  member has a passing witness of a reference-free member.
- **Order.** It runs after the one-run check, so a member that check fails cannot be witnessed.
- **With no reference-free member** and no `--repeats`, C-REPEAT passes with nothing to cover.
- **Measured:** `np.savez` writes every zip entry at 1980-01-01 (numpy 1.26.4), so a remade side file is
  byte-identical. Bit equality is the declaration's rule, not a tolerance.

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

- **Who writes the manifest and the repeats table.** Default: each class's arrays package, from its fetched records.
  A manifest builder can join this package once one class's run layout exists.
- **Shared (B) out directories: REFUSED** (the director's ruling, 2026-12-09). `finish_run` names its files after
  the record, so two invocations may share one `--out` (pvl_unfold, a single-product s5n_pseudo). An attempt id is a
  directory, so a retry in the same directory would make the accepted and the rejected attempt one id. Every
  accepted, rejected and witness attempt directory must hold exactly one done marker, its own; otherwise the class
  is refused (exit 2). Each arrays package must give every invocation its own `--out`.
- **Reference-free rosters.** Every row of the frozen release roster has a saved reference.
  - On 135, `ensemble_data`'s C-NOREF runs an (A) member with a saved reference in the reproduction mode, and the
    verifier requires its record to carry the roster's reference.
  - The b51-b2000 replicas take their keys from the NEW frozen roster that ENSEMBLE §1:229 requires before their
    array. `class_verify_roster139.py` reads it: see "Reference-free rosters (`class_verify_roster139.py`)" below.
  - In `ensemble_class_verify.py` itself, only (B) members of the release roster can be reference-free.
- **Period truths' `meta_json`.** The C-LINK identity and `check_rerun` read `meta`. A period-truth product
  (`meta_field` `meta_json`, schema (5)) waits for #1907.

## Fixtures

The tests build each member's out dir with the data wrapper's own `publish_verdict` (`run.json`, `SHA256SUMS`, the
done marker) and `ensemble_common`'s writers (`write_npz_x`, `make_column`, `column_meta`,
`product_identity_sha256`). So the fixture format is the writer's, not a copy of it. Each failure test re-publishes a
self-consistent member with exactly one property wrong, and it asserts the reason as well as the exit code.

## Tests and mutants

`test_ensemble_class_verify.py`: 54 tests (1 skipped until #1900 is on main; 46 at run 3, 31 at runs 1-2).
`mutants_class_verify.py` defines 58 mutants (48 at run 3, 32 at runs 1-2), each removing or weakening one check;
`--only V19 ...` runs a subset.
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

## After codex-school read 2 (the delta read, `read-codex-school-2/`, at `37e5265e`: NOT READY)

The cap rule (the director, 2026-12-09): each BLOCKER is fixed with the reader's own reproduction as a test that
must STOP, plus a killed mutant, with no third read. Fixes at `65f600af`.

**BLOCKER 1, one run counting for two members.** A copy of member A's run, regenerated under member B's names,
could count for B. Two checks close it:
- **One run, one member.** No two members of a manifest may count the same product, side file or column digest,
  or the same product identity. Every member sharing one fails, because the verifier cannot tell which one is the
  copy. The identity check catches a re-run of A's product, whose bytes differ only in per-run fields.
- **(A) binding.** An (A) run record's `reference_sha256`, the saved reference its C-BIND compared, must be the
  member's roster reference.

Tests:
- `test_delta_b1_a_copied_run_regenerated_for_another_member_fails_both` (the reader's case);
- `test_delta_b1_a_rerun_of_another_member_under_this_name_fails_both` (identity only: no digest shared);
- `test_delta_b1_an_a_run_of_another_members_reference_fails`;
- the three earlier tests whose row names member 0's artifact now also expect member 0 to fail.

Mutants: V49–V51, V57, V58.

**BLOCKER 2, the run record read twice.** The listing loop hashed the record, and a second open supplied the JSON
for the verdict; in a shared (B) invocation the digest cache could skip the hash. The record is now parsed from the
bytes it was hashed in. Test: `test_delta_b2_the_run_record_is_parsed_from_the_bytes_it_was_hashed_in`, where every
open after the first sees other bytes. Mutant: V52.

**MAJORs fixed:**
- **Q2:** `--root` is opened once as a directory descriptor and never resolved through a symlink. Every read walks
  down from it with `O_NOFOLLOW`, and a `--root` that is a symlink is refused (V56; V44's anchor follows the code).
- **Q3:** a (B) product and side file must be where `finish_run` lists them, beside the marker:
  `test_delta_q3_a_b_product_listed_in_another_directory_fails` (V53).
- **Q4:** a malformed ZIP fails its member (exit 3, no traceback), and a report write that fails after the
  exclusive open removes the file: `test_delta_q4_a_malformed_zip_and_a_failed_report_write` (V54, V55).

**Residuals, recorded and not fixed:**
- **A forged bundle.** A bundle whose every file, digest and record is fabricated to agree is outside what the
  verifier can detect. The run association rests on the manifest, whose digest the caller passes; the release
  record pins that digest, and the verifier reports it. The verifier does prove that each member's evidence is
  internally consistent, in the producer's layout, roster-bound, one run per member and, for (A), bound to the
  member's roster reference.
- **Q1/M4, 0-d versus length-one arrays.** A product whose original held a 0-d array, replaced by a length-one
  vector, keeps its C-LINK identity: `product_identity_sha256` takes each array through `np.ascontiguousarray`,
  which makes a 0-d array shape `(1,)` before its shape is hashed (measured: the two identities are equal). The 0-d
  guard sees only the presented product. Changing `ensemble_common`'s identity would re-identify every product already recorded.
  The verifier refuses a 0-d non-meta array in any presented product; whether a writer's saved original ever
  held one is not checked here.
- **Q3, (A) compatibility.** The (A) fixture publishes through the real `publish_verdict` with a record it
  constructs. The production record's fields are checked by name, and the first pilot's real outputs remain the
  byte-level test.
- **Q5.** Several earlier kills are diagnostic; the reader names V33, V40, V34, V8, V14, V15, V26, V38 and V39.
  Each still fails a test, and the new STOP tests above assert the reasons. The zero-matching-entries case of
  `side_files` is checked by the same `len(entries) != 1` line as the duplicate case.

**Mutants:**
- **Run 4** at `65f600af` (`mutants-class-verify-run4.txt`, one job, nice 19): 57 of 58 killed. V50 (the product
  identity left out of the one-run check) survived, because every test that shared an identity also shared the
  product digest.
- **Test added** at `14f8fb24`: `test_delta_b1_a_rerun_of_another_member_under_this_name_fails_both`.
- **Survivor re-run** at `14f8fb24` (`mutants-class-verify-run4-survivor.txt`): V50 killed. All 58 are killed.

## manifest/2 and C-REPEAT (the V2-F2D pin-manifest schema rev 3, (1) and (2))

`test_ensemble_class_verify.py` has 78 tests (54 before). The 24 new tests are in `Manifest2` and `Repeat`, each
asserting its reason:
- `Manifest2` covers the (A) report additions, the version-2 header, the attempt rule, `rerun_sha256`'s form and
  kind, an unknown mode, rejected attempts (passing and failing, symlinked directories and files included),
  conflicts, and an (A) witness.
- `Repeat` covers a reference-free (B) class: no witness, coverage by node and by writer, a witness on the member's
  own node or by another writer, `check_rerun`'s per-run presence rule, another product, other digests, a failed
  member, a saved-reference witness covering nothing, the one-run check's order, and the repeats table's form and
  pin.

`mutants_class_verify.py` adds V59–V92, one per new check, and extends V28's anchor to the manifest's own schema line.
- **Run 5** at `2dfe59fc` (`mutants-class-verify-run5.txt`, one job, nice 19): baseline PASS (78 tests), and
  92 of 92 killed.
- **One invocation per `--out`** (the director's ruling, 2026-12-09): `test_an_attempt_shared_by_two_invocations_is_refused`
  (79 tests). Mutants V93–V95, at `94c7a9e4` (`mutants-class-verify-run6-one-invocation.txt`, `--only V93 V94 V95`):
  baseline PASS (79 tests), 3 of 3 killed. V1–V92 are unchanged by this commit's checks, which only add refusals.

## Reference-free rosters (`class_verify_roster139.py`, fs4-readout, 2026-12-12)

ens-build's spec (2026-12-12; the director moved it to fs4-readout). C-COMPLETE for an (A) class's 139 members that
have no saved reference, against the frozen `ensemble-roster/1` roster (`refree-leg-20261210/rosters/refree.tsv` is
the leg's, `79d3eb2c…`).

    python3 -I -B class_verify_roster139.py --class "C_stat set A" --manifest M.tsv --expect-manifest-sha256 <sha> \
        --root <dir> --roster-139 <tracked roster.tsv> --expect-roster-sha256 <sha> --definition 139 \
        --expect-input-manifest-sha256 <the class's inputs-139 sha> [--expect-code-sha256 CODE.json] \
        [--repeats R.tsv --expect-repeats-sha256 <sha>] --report OUT.json
    python3 -B test_class_verify_roster139.py

**A separate module, so this mode never edits the release default.** This module left `ensemble_class_verify.py`
byte-identical (sha `f30f857f…`, the blob DECISION-20261210 (ll5d a3/a2) records at its 2026-12-10 binding); the
director accepted the layout on 2026-12-12. The release verifier itself changed later, in place, under
DIR-RULING-RELEASE-B-GAP-1218 (2026-12-18; "The release (B) bindings" below), which re-pinned the ACTIVE
`copy-20261209` and `verify-arrays-20261211` logins in the same PR. Its CLI still takes no roster option
(`test_the_cli_takes_no_roster` is unchanged). `test_the_release_verifier_is_unchanged` checks three things:
- it refuses `--roster-139`;
- importing this module rebinds none of its names;
- its bytes are the blob both logins pin, as committed.

The new module imports the release verifier and reuses `check_member`, `check_witness`, `c_repeat`, the manifest and
repeats form checks, the rejected-attempt check and the one-invocation rule. Its `verify()` repeats the release
verifier's orchestration (rejected attempts, one run one member, C-SAMECODE, the report, the exit codes), because that
`verify()` reads the release roster.

**Options.** `--roster-139`, `--expect-roster-sha256`, `--definition` and `--expect-input-manifest-sha256` are all
required. Refused (exit 2):
- a definition other than 139: a 135 member's roster is the release roster;
- a (B) class, unless `--kind B` is given (see "The (B) path" below);
- pins that are not 64 hex;
- a roster that is not at its pin, or is not tracked in this checkout at the blob of the bytes read (C-PINS). The
  roster is read ONCE, walked down from the checkout's directory descriptor with O_NOFOLLOW at every component, and
  it must be a regular file (`ensemble_class_verify.read_inside`). Those bytes are compared with the pin and with the
  ONE stage-0 index entry of exactly that path (`git ls-files -s`). That is `ensemble_common.check_tracked`'s rule,
  which re-opens the file (read 1, BLOCKER 1; read 2);
- a row of the roster, of any definition or class, whose `<stem>.npz` the release roster (`c4b08f33…`, read at its
  pin, its form checked) lists, unless rule R1 allows it: it is a (139, `--class`) row, and the release roster lists
  that name in `--class` itself. One release name at two digests is refused.

**R1 and the 135 file names (ROSTER139-R1-A-1222, 2026-12-22, eav139).** Until this date the (A) mode refused every
row that shared a release file name. The 139 members keep their 135 members' file names, so on the committed rosters
it refused all of laterals139 (10 rows), seeds139 (80), universes139 (175) and periods139 (33), and it would have
refused setA139's b1-b50. No verify of these classes had run. The earlier tests used names the release does not list,
so they did not show it. R1, which the (B) path had from 2026-12-18, now holds for both kinds.
What keeps a 135 product out of a 139 class is mostly each member's run record: definition 139, the roster and
input-manifest pins, the roster row and the argv digest. Two checks on each member's and each witness's product add
to it. Its sha256 must be no digest of the release roster, under its own name or any other; that catches the exact
135 file only. Its meta's `definition`, if it states one, must be 139; the (A) writers (`s5p_numerics.py`,
`s5p_universe.py`) state none, so for them this says nothing. `RealRosters` runs the roster check on the committed
rosters of the five classes and of setA139's b51-b2000 against the real release roster. Reads: limitation-resolver
(GO; its finding 1 is the any-digest rule) and fs4-readout (ACCEPT), both at 3baba5d9.

**The roster.** The roster's rows of (`--definition`, `--class`) are the class's members, each named `<stem>.npz`.
`ensemble_common.roster_row` reads each selected row. So the form is the wrapper's own: the `# ensemble-roster/1` line,
the header, LF line ends, five cells, no repeated line, a sha256 argv digest, and one row per (definition, writer, stem).
A stem that is empty, holds `/` or starts with `.` is refused, and so is a stem listed twice in the class.

**The manifest** is `ensemble-class-manifest/2`, unchanged. Every row's `reference_sha256` is `-`; a 64-hex value is
refused. The release verifier's `manifest_rows` then reads the rows, with each `-` standing in as `NO_REFERENCE` (a
named sha256 constant) for its 64-hex form check, and every row then carries `reference_sha256` None. ibu-chi's hook
row form: member `<stem>.npz`, `reference_sha256` `-`, the attempt's `ensemble_data.done` listing for
done/product/side/column, attempt `main/task-<k>/<stem>`, `rejected_attempts` `-`, `rerun_sha256` `-`.
`test_the_real_manifest_row_reads` reads ens-build's example row, whose digests are the real main/r3 marker's.

**Per member**, after `check_member`, the 139 checks run on the run record, parsed from bytes that hash to the digest
`check_member` verified (`test_the_139_checks_read_the_run_record_at_its_verified_digest`). The record must have:
- mode `reference-free`;
- no `reference_sha256` key, not even a null one. The release (A) binding compares the record's `reference_sha256`
  with the row's None, so that check passes only when the record carries none;
- `definition`, `roster_sha256`, `roster_row` (the whole row: class, definition, stem, task_argv_sha256, writer),
  `task_argv_sha256`, `writer` and `input_manifest_sha256` equal to the roster row's and the caller's pins;
- `data_classes`, a list holding the class.
The record's `stem` is the member's through `check_member`'s own record check, since the member is the row's stem +
`.npz`. The side file's and the column's meta, read at the manifest's digests, carry `definition` 139 and the input
pin. ensemble_data writes both into each meta (`ensemble_data.py:785-787` and `:873`, at `cbf4d99c`, the real records'
`wrapper_code_sha256`).

`task_argv_sha256` is not recomputed. It is the digest of the argv FILE's bytes (`producer_args`), whose encoding is the
arrays package's own: the leg's is json indent 1 + LF, and that is asserted on the real record. The writer checks it
against the frozen row, and the verifier binds the record's value to the same row.

**C-COMPLETE.** Every roster row of (definition, class) has exactly one manifest row, and the manifest has no other
row. A missing member is INCOMPLETE (exit 3), never filled by substitution; a member outside the roster is REFUSED
(exit 2).

**C-REPEAT** is the release verifier's `c_repeat`, with the same `ensemble-class-repeats/1` table and one witness per
main task (attempt `repeat/task-<k>/<first stem>`). Each passing witness's run record must then pass the same 139 checks
as its member's. A witness that fails them is failed, leaves `repeats`, and covers no node or writer.

**Out of scope:** C-ANCHOR, the 7 U-A universes. It is a C-BIND gate against U-A references, which ibu-chi runs from
its own package.

**Evidence: the real records.** The refree leg's main/r3 and repeat/r3 `run.json` (`5181a749…`, 10,431 B), done markers
and SHA256SUMS are cut out of `refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out` (read with
`git show HEAD:`) at the digests the transcript records. `refree.tsv` is the records' `roster_sha256`, and
`inputs/inputs-139.json` is their `input_manifest_sha256` (`b8b930dc…`). The production class's own inputs-139 pin
(`inputs-139-20261211/inputs-139.json` is `527d9cd2…`) is whatever its package passes.
- Both real records pass `check_free` unmodified, and each field changed or dropped alone fails it.
- `data_b51_j151` has no row in the release roster.
- End to end, a fixture member publishes synthetic product, side file and column through
  `ensemble_data.publish_verdict` with the REAL record. Only the product digests, identity, node, hostname, job and
  `peak_rss_kib` differ, and the test asserts exactly that set. That fixture, with the real roster and a witness on the
  real repeat node, passes (exit 0).

**Tests:** `test_class_verify_roster139.py` has 53 tests, in RealRecords, Complete139, Member139, Repeat139,
Refusals139 and Cli139. Each failure test changes one property and asserts its reason.
`test_the_release_default_behaves_the_same_with_this_module_loaded` runs the release CLI with and without this module
imported, and compares the exit code, stdout, stderr and report bytes. `test_the_release_default_on_its_own_roster_behaves_the_same`
does the same with the release CLI's own pinned roster (no shim).

**Mutants:** `mutants_class_verify.py` now runs both test files per mutant and adds R1–R63, one per check of the new
module (R52 and R53 retired at read 2). Mutant runs set `CLASSVER_MUTANT=1`, and the baseline never does, even when
the flag is inherited. So the source-pin assertion cannot credit a V mutant (reads 1 and 2).

**Read 1** (codex-school2, gpt-6.2-sol, high, at `40fdac1f`; `read-roster139-1/`): NOT-READY, 2 BLOCKERs, 4 MAJORs and
2 MINORs. `DISPOSITIONS.txt` answers each finding. Fixed: the roster read once for its pin and its blob; the artifacts'
definition and input pin; the saved-reference refusal over the whole roster; the runner's pin credit; seven isolating
tests. Not defects under the spec: per-task witnesses (item 6, "REPEATS UNCHANGED"), the attempt form (item 3's own
example is `main/r3`), and an argv recompute (the file encoding is the arrays package's).

**Read 2** (codex-school2, gpt-6.2-sol, high, at `9d3b90a5`; `read-roster139-2/`) was the scoped HIGH read and the LAST
read (E06). It returned NOT-READY. Fixed, each with a test and a killed mutant:
- the index entry must be exactly this path at stage 0;
- the roster is walked from the checkout's descriptor, so a parent swapped to a symlink is refused;
- the baseline never inherits `CLASSVER_MUTANT`;
- the witness run record is read at its digest;
- the product-digest one-run mutant;
- the default comparison on the built-in roster;
- the fixture's `--out`.

Read 2 disagreed with two spec readings: one witness per main task, and the attempt form with `rejected_attempts` "-".
Both went to ens-build and ibu-chi on 2026-12-12. The default is the release C-REPEAT and manifest form, until an owner
asks for the stricter rule.

**Run 7** (the hub VM, `vm_campaign.sh run c3db721a… r139-mut-3`, `mutants_class_verify.py --jobs 4`, at `c3db721a`;
`mutants-class-verify-run7.txt`): baseline PASS (79 + 53 tests; the one skip is the release-roster test, which skips in
the mutant mirror both at baseline and per mutant), and 159 of 159 killed (V1–V95, and R1–R66 without the retired R52
and R53). Runs r139-mut-1 and r139-mut-2 were stopped as superseded by read 2's fixes.

## The (B) path (`--kind B`, fs4-readout, 2026-12-18)

DIR-GO-MS139-CLASSVERIFY-B-1218, on fs4-readout's D02 proposal (2026-12-18); DIR-RULING-MS139-NO-RENAME-1218. The
model spread class at 139 (MS139, limitation-resolver's roster) is a (B) class, and its 6 stems are the 135 release file
names. Its products are written by `ens_pvl_unfold` in `ens_capture`'s reference-free mode (`RunMode.record()`), so
the (A) mode above refused it twice: as a (B) class, and as roster stems the release roster lists. The RELEASE
verifier would not do instead: its (B) path reads no definition, input manifest or roster binding, so it passes a
135-definition (B) product under the MS rows (`T3TheReleaseVerifierGap`). That gap is now closed in the release
verifier itself ("The release (B) bindings" below), and T3 asserts it: a 139-definition record or side file under the
MS rows fails there too.

    python3 -I -B class_verify_roster139.py --kind B --class "model spread" --manifest M.tsv \
        --expect-manifest-sha256 <sha> --root <dir> --roster-139 <tracked roster.tsv> --expect-roster-sha256 <sha> \
        --definition 139 --input-manifest INPUTS.json --expect-input-manifest-sha256 <sha> \
        --expect-validation-sha256 <the 135 validation done sha> --expect-code-sha256 CODE.json \
        [--repeats R.tsv --expect-repeats-sha256 <sha>] --report OUT.json

Without `--kind`, the CLI is the (A) mode, and still refuses a (B) class. The rules:
- **R0.** `--kind` must equal the declaration's kind of `--class`. `--input-manifest`, `--expect-validation-sha256`
  and `--expect-code-sha256` are required with `--kind B`; the first two are refused with an (A) class. verify()
  works on a copy of the caller's namespace, and the (A) mode never imports `ens_capture`.
- **R1, the saved-reference rule narrowed** (for (A) classes too since 2026-12-22, above). A 139 roster row whose `<stem>.npz` the release roster lists is allowed
  only if it is a (139, `--class`) row and the release roster lists that name in `--class` itself. Another class's row,
  another definition's row, or a release row of another class only is refused as before. One release name at two
  digests is refused, here and in `ens_capture.release_products` (the ruling's case: a 135 and a 139 MS row under one
  name; `test_one_release_name_at_a_135_and_a_139_digest_is_refused`,
  `test_the_wrappers_release_products_refuses_one_name_at_two_digests`).
- **R2.** C-COMPLETE as in the (A) mode; each (B) row's column is `-`, and the one-run check skips `-` (the release
  verifier's rule).
- **R3.** Per member, after the release verifier's (B) `check_member`: the run record the done marker names, read at the
  marker's digest, has mode `reference-free`; no `reference_sha256` at any depth of the record or the side meta;
  ONE `side_files` entry, of this member; definition 139; the class; the roster row's writer; the roster and
  input-manifest pins; `roster_rows` exactly `[the row]`; `ens_capture.argv_sha256(writer_argv)`, recomputed, equal
  to the row's `task_argv_sha256`; and the ONE `--out` value's basename is the member's (that digest replaces
  `--out`). The side meta carries definition 139 and the input pin.
- **R4, not a 135 product.** The product, and each witness's, is not the release roster's digest of that name, and
  its meta's `definition`, if any, is 139. Each recorded input path is its ONE pinned 139 manifest entry
  (`ensemble_common.match_input`, the wrapper's rule) at that entry's digest. Every argv value naming a manifest entry
  (`--opt VALUE` or `--opt=VALUE`, the `--out` value excepted) is a recorded input: an absolute value as a key, a
  relative one as a key's component-wise suffix (the wrapper resolved it in its own cwd). `inputs_after` passed.
- **R5, C-SAMECODE.** `code_guard.pass` is true, and the record's `validation` is code_guard's, at
  `--expect-validation-sha256`. C-BIND-CLASS gates that validation (DIR-RULING-MS135-CBIND-SCOPE-1218). Each passing
  witness's record passes R3-R5 too, or it covers nothing.
- **R6.** The report adds `kind`, `input_manifest`, `validation_sha256` and each member's `definition`.

**Fixtures.** `FixtureB` lays out each member with `ens_capture.finish_run`, its record from the real
`ens_capture.RunMode.record()` (fields set on an instance), and `task_argv_sha256` from `ens_capture.argv_sha256` of
a pvl_unfold argv. The stems are release names, and one of them is also listed under a second release class.

**Tests:** 44 more (T1-T8, `B_RecordIsReadAtItsDigests`, `B_InputsBindTheArgv`, `B_NamespaceDefaults`), 97 in all, with the six real model spread names. Red
first: against `aae5e029`'s module, 25 of the first 28 failed or errored. The 3 that passed there test unchanged
behavior on purpose: the release verifier's gap (T3), `ens_capture.release_products`, and the no-`--kind` refusal.
The 53 (A) tests and the release verifier's 79 pass unchanged.

**Mutants:** B1-B62, one per (B) check (B39-B54 added for read 1, B55-B62 for read 2). R13, R16, R19, R23, R27, R29, R31, R54, R57,
R58 and R63 are re-targeted to the (A) lines they always meant, because the (B) checks repeat their text. All 221
apply exactly once and parse.

**Read 1** (codex-school, gpt-6.2-sol, high, at `34cfd9f3`; `read-roster139b-1/`): NOT-READY. `DISPOSITIONS.txt`
answers each finding. Fixed: one `side_files` entry per invocation; the `--out` basename; per-member input binding
(path to entry to digest, argv inputs recorded); `reference_sha256` at any depth; the code pin required; the witness
product's 135 checks; the (A) mode's refusal text, namespace and imports unchanged; six members; sharper witness
tests; sixteen more mutants (B39-B54). Not defects under the spec: authenticating run evidence beyond the wrapper's own records
(every class verifier, (A) included, verifies the packaged records under the caller's pins), and the roster pin
being the caller's (the launch package pins LR's roster, as the (A) mode's does).

**Read 2** (codex-school, gpt-6.2-sol, high, the scoped delta read of read 1's fixes at `dea16d26`;
`read-roster139b-2/`) was the LAST read on this PR. It returned NOT-READY: 2 false refusals of genuine records, and
MINORs. Fixed, each with a STOP test (red at `dea16d26`) and mutants:
- relative and `--opt=VALUE` argv inputs, and the `--out` value never taken for an input (B55-B60);
- the caller's namespace copied with `copy.copy`, so class attributes are kept (B61, B62).
The witness product is read at the path the release `check_witness` binds. It confirmed the other fixes closed.

**Run 8** (the hub VM, `vm_campaign_fleet.sh run ce221379… r139b-mut-10`, `mutants_class_verify.py --jobs 4 --only`
the 126 R and B mutants, runner `714a588d`, at `ce221379`; `mutants-class-verify-run8.txt`; DIR-OK-CLASSVERIFY-B-MUTRUNNER-3):
baseline PASS (79 + 97 tests; the one skip as in run 7), 125 of 126 killed, 0 unapplied. **B56 SURVIVED** ("R4: a dotted
relative argv input accepted"). It is not equivalent: `ensemble_common.match_input` normalizes, so a recorded absolute
key that keeps a `..` component passes it. Without the `..` clause, a relative `../` argv value then matches that key's
suffix. STOP test: `B_InputsBindTheArgv.test_a_dotted_relative_argv_input_fails_even_against_a_dotted_recorded_key`.
Checked in memory at `ce221379`'s module with B56 applied, it fails (1 failure), and without B56 it passes. B56 is re-run
at the new head (run 9).

**Run 9** (the hub VM, `vm_campaign_fleet.sh run 447fa786… r139b-mut-11`, `--jobs 1 --only B56`, runner `714a588d`, at
`447fa786`; `mutants-class-verify-run9.txt`): baseline PASS (79 + 98 tests, the one skip as before), and B56 killed by
the new STOP test. With run 8, all 126 R and B mutants are killed.

**Caller obligations** (the director, DIR-OK-CLASSVERIFY-B-MUTRUNNER-2: by design, with owners):
- **The roster pin.** `--expect-roster-sha256` must be limitation-resolver's frozen MS139 roster, `eb57f824…`, in
  the MS139 class-verdict launch package. A digest of whatever roster is staged proves nothing (read 1, item 1.2).
  Owner: limitation-resolver.
- **The real record.** A RealRecords-style test on a captured MS139 member and witness record, as the (A) mode has,
  once the MS139 fetch lands (~2026-12-19). Owner: fs4-readout.
- **The records are the wrapper's.** The verifier checks the packaged records under the caller's pins (manifest,
  roster, input manifest, validation, code map); it cannot authenticate a record regenerated with every digest
  recomputed (read 1, items 1.1, 1.4, 3, 4.2). That holds for every class verifier, the (A) mode included.

## The release (B) bindings (DIR-RULING-RELEASE-B-GAP-1218, fs4-readout, 2026-12-18)

eav139's planted test (`eav139-notes/d02-f0-class-verify/test_f0_release_verifier_gap.py`, `a65ed7de`) showed that
`ensemble_class_verify.py`'s (B) branch passed F0 members whose side files said definition 139 and named another input
npz (exit 0, C-COMPLETE PASS); its control (an emptied code map) failed. The director ruled that this gates the FIRST
(B) class verdict anywhere. The (B) branch now binds, per member, at the manifest's digests:

- **(a)** the run record the done marker names says `"definition": "135"` and `"class": <the class>`
  (`ens_capture.RunMode.record()`'s fields), and the side meta's `definition` is the record's;
- **(b)** the side meta's `input_npz_sha256` is the caller-pinned input table's row;
- **(c)** a reproduction member's rerun result, read at its manifest `rerun_sha256` through the table's `rerun` path,
  has a schema in `RERUN_SCHEMAS` and passes ONE product: `pass` true, `n_checked` 1, `member_set` empty, and exactly
  one row with `product` == the member, `pass` true, `saved_sha256` == its roster reference, and `remade_sha256` ==
  its product.

A witness binds (a)'s record half; its side file is already the member's, bit for bit (`check_witness`).

**Run-record modes.** A (B) record may be an LL5D writer's (ens-build, 2026-12-18, from the writers' code at main
`11feec92`):
- `ens_ll5d_fix.FixValidationMode.record()` sets `mode` to `fixval_core.MODE`, which is `"fix-validation"`;
- `ens_ll5d_cbind`'s record sets `"cbind-code-delta"`;
- `FixFreeMode` keeps `"reference-free"`.
Before this change, `check_member` took only `MODES` (`reproduction`, `reference-free`), so a genuine LL5D member
failed. (B) now takes `B_MODES`, and every mode in `B_RERUN_MODES` (`reproduction`, `fix-validation`,
`cbind-code-delta`) binds a rerun result, so (c) runs on it. (A) keeps `MODES`. No committed record body shows these
modes yet (the LL5D fetches do not print `RUN-*.json`); the real-record test belongs to the LL5D caller PR.

`RERUN_SCHEMAS` is `ensemble-rerun/1` (the wrapper's `rerun-check`), `ensemble-fixval/1` (tier3's
`ens_ll5d_fix.py --fix-validation`) and `ensemble-cbind/1` (`ens_ll5d_cbind.py`). ens-build showed that the real LL5D
set-rerun results are the last two: the committed fetch `ll5d-launch-run-20261217/fetch-20261217T182611Z/s.out` holds
5 of each and no `ensemble-rerun/1`. Each is n_checked 1, has an empty member set, and has one passing row with a plain
`.npz` product.

**The input table** (`--input-table T --expect-input-table-sha256 <sha>`; both are REQUIRED for every (B) class, and an
(A) class refuses them) is a UTF-8 TSV ending in a newline:

    # ensemble-class-inputs/1
    member<TAB>input_npz_sha256<TAB>rerun
    <the manifest member><TAB><64 lowercase hex><TAB><root-relative plain path of its rerun result, or ->

It lists exactly the manifest's members, each once. The report records it under `input_table` (path, sha256, rows).
The caller builds the table from its OWN pinned inputs, never from the products under test.

    python3 -I -B ensemble_class_verify.py --class "closure and coverage (F0, 8,545)" --manifest M.tsv \
        --expect-manifest-sha256 <sha> --root <dir> --input-table T.tsv --expect-input-table-sha256 <sha> \
        [--repeats R.tsv --expect-repeats-sha256 <sha>] --report OUT.json
    python3 -B test_ensemble_class_verify.py      # ReleaseBBindings: one plant per field
    python3 -B test_release_b_gap.py              # eav139's plant, flipped to exit 3; its control unchanged

**Callers** (each committed caller of `ensemble_class_verify`, as of this PR):

| caller | classes | state |
|---|---|---|
| `ll5d-class-verify-20261211/verify_ll5d_class.py` (in-process `v.main`), run by `verify_guard.py --mode ll5d-rerun` | LL5D toys, null roles, extras (B) | **REFUSES** (rc 2: no input table) until ens-build's caller PR |
| `verify-arrays-20261211/verify_guard.py` (exact verifier argv, `READER_FLAGS`) | any class it is handed | (A) unchanged; a (B) class needs `--input-table` in its argv and flags (ens-build's caller PR) |
| `arrays-a-20261210/class_manifest_arrays_a.py` | universes (A) | unaffected |
| `verify-arrays-20261211/class_manifest_latredump.py` | laterals (A) | unaffected |
| `copy-20261209/ensemble_copy_list.py` | reads a verifier report; never runs the verifier | unaffected (its test harness now passes the table for (B)) |
| `nd-unfolding/v2_f2d_adapter.py` | reads class receipts | unaffected |
| `class_verify_roster139.py --kind B` | model spread at 139 | unaffected: its own (B) path binds the input manifest (release `c_repeat` gains an optional hook it does not pass) |

**Verdicts now blocked, and what unblocks each** (director, 2026-12-18; fail-closed):
- **LL5D (B) classes** (toys, null roles, extras): blocked until ens-build's caller PR (D02, PR:head
  2026-12-19T18:00Z). That PR builds the table from the set's committed input manifest, adds the flags to
  `verify_guard.py`, and un-skips `test_verify_ll5d_class.B_GAP_BLOCKED` (28 tests) and
  `test_verify_guard_ll5d.RealCallee.test_the_real_callee_passes_under_the_guard`.
- **F0 (closure and coverage)**: blocked until eav139's caller supplies the table, before its first F0 class verdict.
- **Model spread at 135** (release): blocked until its caller supplies the table. No caller is committed.
- **MS139**: not blocked; `class_verify_roster139.py --kind B`.

**Tests and mutants.** The release suite has 16 more tests (`ReleaseBBindings`; 95 in all). `test_release_b_gap.py`
has 5. The roster139 suite's T3 is flipped. Red first: eav139's original `a65ed7de` passes against `ce221379`'s
verifier (rc 0, the gap); against this one its gap assertion fails with `3 != 0` and its control still passes.
Mutants V96-V138 are one per new check line (V127-V133 for read 1, V134-V138 for the LL5D modes). V92 is re-anchored
to the one-run block, which now ends in the witness bind; V66 and V103 are re-anchored to the mode lines. All 264 apply
exactly once and parse.

**Run 10** (the hub VM, `vm_campaign_fleet.sh run f904d4c4… bgap-mut-3`, `mutants_class_verify.py --jobs 4`, all
mutants, runner `c2c2bd51`, at `f904d4c4`; `mutants-class-verify-run10.txt`; DIR-OK-RELEASE-BGAP-MUTRUNNER-3): baseline
PASS (95 + 99 tests; the one roster139 skip), 264 of 264 killed, 0 survived or unapplied, 6678 s. The merge of main
after it changed neither the verifier nor the runner.

**Read 1** (codex-school, gpt-6.2-sol, high, at `b07ffa70`; `read-release-bgap-1/`), the one HIGH read: NOT-READY.
`DISPOSITIONS.txt` answers each finding. The BLOCKER is the director's fail-closed rollout (by design: no (B) verdict
until its caller pins a table). Fixed, each with a STOP test red at `b07ffa70`:
- the input table is refused if it holds a carriage return (a CRLF row had passed a reference-free member);
- `n_checked` must be an int and the row's `pass` must be `True` itself (True == 1 had passed);
- mutants for the rerun containers, the witness early return and the rerun digest (V130-V133).
The reader confirmed that (a), (b) and (c) close the gap, that the witness binding is enough, that the F0 and LL5D
paths resolve, and that (A) is unchanged.

`ReadOne.test_the_required_sets_are_the_drivers_and_the_wrappers` in `test_verify_ll5d_class.py` already failed at
`ce221379`, before this change. It is not this PR's.

## The DEF-135 FixFree (B) roster mode (`class_verify_fixfree.py`, fs4-readout, 2026-12-18)

LL5D set new (3,900 "LL5D null roles" members, definition 135, writer `ll5d_b`, reference-free through
`ens_ll5d_fix.FixFreeMode`, roster `ll5d-launch-20261209/tables/new-roster.tsv` at `892f754d…`) had no verifier able
to give it a (B) release verdict:
- the release roster (`c4b08f33…`) has 454 LL5D rows and none of the 3,900;
- `class_verify_roster139.py` takes definition 139 only;
- roster139's R5 binds an ens_capture validation (`code_guard.validation`), while a FixFree record's C-SAMECODE is a
  FIX validation (`fixval_core.fix_samecode_guard`).

The director asked for a DEF-135 FixFree mode. The design the director accepted (2026-12-18) is a NEW module. It imports
`class_verify_roster139.py` and `ensemble_class_verify.py` and leaves both files' bytes unchanged, so the roster139
argv pins and the #2304 and #2318 mutant receipts still hold. The module docstring is the specification (R0 to R6).
In short:
- **R0.** It needs `--kind B` (and the declaration's kind) and `--definition 135`. Every option but `--repeats` is
  required.
- **R1.** `--roster` must be tracked at its blob (C-PINS). The saved-reference rule is kept whole: a roster row of
  any definition or class whose stem the release roster lists is refused.
- **R2.** C-COMPLETE, with "-" in reference_sha256 and column on every manifest row.
- **R3/R4.** roster139's (B) record checks at 135. Instead of roster139's `--out` basename, the writer argv's
  `--out` directory must be the stem (the launcher's `root / name`), and its one `--truth`/`--role`/`--items` must
  write the stem. The record's role is the argv's.
- **R5.** The FIX C-SAMECODE:
  - `code_guard`: pass, kind `fix-validation`, its validation equal to the record's at
    `--expect-validation-sha256`, its rerun (check_fixval_doc's return) at `--expect-validation-rerun-sha256` with
    products, and one producer file set;
  - FixFreeMode.record()'s `validation_kind`, `fixval_code_sha256` (against `--expect-fixval-code-sha256`) and
    `completeness_forwarding`;
  - the class code set against `--expect-code-sha256`.
- **C-REPEAT and R6.** C-REPEAT is the release c_repeat, followed by R3 to R5 on each witness. Exit codes are 0, 2
  and 3, as in roster139. `--report` is created exclusively (`open(path, "x")`, so a report is never replaced) and
  written, flushed, fsynced and closed inside a handler that unlinks it on any failure, so no report is left after
  REFUSED (read 1, MAJOR 1). Read 1's first fix linked a closed temporary file into place. verify_guard refuses
  `os.link` (and the descriptor open of `os.fdopen`) outright, so every guarded set-new verdict would have exited 4
  (ens-build, 2026-12-18). The director ruled the exclusive-open form (option (2)), and
  `test_the_writer_passes_verify_guards_audit_hook` runs the writer under the guard's own hook, as committed at HEAD.

**Pin trap (ens-build, 2026-12-18; KNOWN_ISSUES 156).** `fixval_code_digests()` globs the DEPLOYED
`nd-unfolding/ensemble/fixval/*.py`. The ll5d sparse deploy at M `3a564cc6` negates `fixval/ens_data_fix.py`, so a
real record's `fixval_code_sha256` has 4 files: the validation's (RS5's) committed map. Run in a full checkout, the
same call gives 5 files, and every real member then fails. Take `--expect-fixval-code-sha256` from the deploy or from
RS5's committed record, never from a full tree. `test_the_fixval_pin_trap_a_full_tree_map_is_not_the_deployed_one`
shows that a map one file short fails all 4 members.

**Evidence.** No committed FixFree run record exists yet:
- 2ec2cc96 (the set-new smoke rerun) is a debug gate that wrote no product and no member record;
- the 12-17 rerun fetch holds fix-validation and cbind records only;
- `ll5d_fetch.sh` prints driver records, not member run.json (all confirmed by ens-build).
Search: git grep validation_kind under docs/ on origin/main and every origin ll5d/setnew/ens-build/fixval branch @ fa7b1b32ffdef970c6ca38fa5d301113dd0032b2

So `test_class_verify_fixfree.py` (58 tests) writes its records with the REAL code at this checkout:
`FixFreeMode.record()` (via `__new__`, with the attributes RunMode.record reads), ens_ll5d_b.run's key set,
fix_samecode_guard's return shape for `code_guard`, `ens_capture.finish_run` for the layout and
`ens_capture.argv_sha256` for the roster digests. The real inputs are the committed set-new roster: tracked at its
blob, 3,900 members, all `ll5d_b`, all role `stat`, 3,900 distinct argv digests, none a release product, read
through the module's own functions. A further test checks that the validation's own product, `ll5d_ar23_stat_1`, IS
a release product, so C-NOREF would refuse it. **Owed (D02, owner fs4-readout):** a RealRecords test on the first
set-new production fetch, due at that fetch's commit + 4 h (the director, 2026-12-18).

**Mutants.** `mutants_class_verify.py` gains F1 to F62, one per check line of the new module (F57 to F62 from
read 1 and the guard fix). An F mutant runs
`test_class_verify_fixfree.py` only, and the baseline runs all three suites. In the runner's mirror (this package alone) `RealInputs` skips, as roster139's real-roster tests do; the F mutants of R1 are killed by the synthetic roster tests.

**F51 is EQUIVALENT** (accepted with DIR-OK-FIXFREE-MUTRUNNER, 2026-12-18). F51 skips `check_product_b` on a witness's product. The release `check_witness` already runs `common.check_rerun(witness product, member product)`, which requires the two metas to be equal minus PER_RUN, and `definition` is not a PER_RUN field. So a witness product's meta definition is the member product's, which `check_product_b` has already checked at 135. The other branch, a product at the release digest, cannot be reached: R1 refuses any roster stem the release lists, so `_release_rows.get(member)` is None. The call stays as defense in depth, and the F51 test asserts the release witness rejection (read 1, MINOR 4). F46
is diagnostic only: its test tells the non-uniform diagnostic apart, and F47's expected-map comparison still blocks a
PASS. That holds only because every member's code_sha256 must already equal CODE.json (`--expect-code-sha256`), which
implies uniformity (DIR-OK-FIXFREE-MUTRUNNER-2's condition). In the code, members that record more than one code set
leave the class code set None, and None is never CODE.json's map. All 326 mutants apply exactly once and compile.

**Fleet run 11** (`mutants-class-verify-run11.txt`, fixfree-mut-3 on the hub VM, 2026-12-18, at 14acdda1, F1 to
F56): BASELINE PASS; 55 killed; F51 survived (equivalent, above).

**Fleet run 12** (`mutants-class-verify-run12.txt`, fixfree-mut-5, at 488daef2, F1 to F61, runner `a10f2a6c`):
BASELINE PASS; 60 killed; F51 survived. That head's writer used `os.link`, which verify_guard refuses. The guard fix
rewrites F57 to F59 and adds F62 (an `os.link` publish, killed by the guard test), so F1 to F62 run again at the
new head.

**Fleet run 13** (`mutants-class-verify-run13.txt`, fixfree-mut-7 on the hub VM, 2026-12-18, at 73bcaaee, F1 to
F62, runner `d6781a50`, DIR-OK-FIXFREE-MUTRUNNER-3; baseline-only D17 dry fixfree-mut-6 PASS first): BASELINE PASS
(95 + 99 + 58 tests); 61 killed; F51 survived (equivalent, above); 382 s. The merge of main after it changed neither
this package nor verify_guard.py.

**Second read.** `read-fixfree-1/` (codex-school, gpt-6.2-sol high, NOT-READY: one MAJOR, three MINOR, no
construction passing an invalid member). Each finding's disposition is in `read-fixfree-1/DISPOSITIONS.txt`.

## The report writer (KNOWN_ISSUES 159, fs4-readout, 2026-12-18)

FixFree's read 1 (MAJOR 1) found that the release verifier and roster139 could leave a complete report on disk after
printing REFUSED. Both cleaned up after a failed write or flush, but the close ran outside that handler, so an
OSError at close returned 2 with the report in place. `ensemble_class_verify.publish_report(path, text)` now writes
every release and roster139 report, and roster139 calls `v.publish_report`. It is the writer `class_verify_fixfree.py`
uses:
- `path` is created with open "x", so an existing report, or one that appears after main's check, is never replaced;
- the write, flush, fsync and close all run inside the handler, and any failure unlinks the report this call created
  and re-raises.

It uses neither `os.link` nor a descriptor open, both of which verify_guard's audit hook refuses. `guard_probe` in
`test_ensemble_class_verify.py` runs the writer under the guard's own hook, taking the guard as committed at HEAD.

Tests: release `ReportWriter` (close failure, fsync failure, a report appearing after the check, the guard probe);
roster139 close failure and appearing report, both through `v.publish_report`. Mutants: V55, R45 and R62
re-anchored to the new writer; V139 ("w" replaces), V140 (close outside the handler), V141 (an `os.link` publish).

The release blob is pinned by the copy and verify-arrays logins (`copy_login.sh`, `login_verify.sh`, generated
BOUND blocks), so its re-pin is in the same PR (`5b8c84cd`, after main `bd871069`: `fill_pins.py` and
`fill_verify_pins.py`, both `--check` clean; `check_login_pins.py --rev` and `gen_check.sh` OK). The D04 wait ended
on 2026-12-19: ibu-chi's laterals139 verdict is done, and periods139's production run deploys arrays-a at its own M
(`68273e62`), whose roster139 bytes are not main's.

Mutant run 14 (`mutants-class-verify-run14.txt`, hub VM campaign ki159-mut-1, `--jobs 4`, runner `9a009780`,
DIR-OK-KI159-MUTRUNNER, at `d4c63f02`): baseline PASS (100 + 101 + 58 tests), all 267 V, R and B mutants killed,
0 survived or unapplied, 7166 s. The F family was not re-run: `class_verify_fixfree.py` is unchanged since run 13.

## The F0 gate consumer (`class_verify_f0.py`, fs4-readout, 2026-12-19)

The F0 pre-verdict gate's critical read 1 (finding 16, MAJOR) asked that the F0 class verdict CONSUME the gate's
result, bound by its receipt's digest and per-member digests, not re-derive or ignore it (the director's ruling 2,
2026-12-19; owner fs4-readout with eav139). `class_verify_f0.py` imports `ensemble_class_verify.py` unchanged and runs
its (B) checks per member (check_member, bind_b, check_rejected), the one-run check, c_repeat and the code set, then
holds each member to the gate. Its docstring states G0 to G4; in short:

- **The receipt (G1).** eav139's `f0-20261213/gates/f0_preverdict.py` ends its stdout with one
  `BIND <m> product= side= record= done= sums= rerun= tsv=` line per member (sorted; `<m>` is the product's stem,
  which the gate enforces) and `GATE-RESULT code= fetch= submit= anchor= bind= verdict=` (anchor=, the gate's
  second pinned fetch receipt, is eav139's 2026-12-19 notice for their next revision). The consumer reads the
  committed receipt at `--expect-gate-sha256`. It refuses unless all of these hold: verdict=PASS; code= is the pinned
  gate revision (`--expect-gate-code-sha256`); fetch=, submit= and anchor= are the sha256 of the s.out files it
  reads; the BIND lines are one sorted block in that grammar; bind= recomputes; and the gate's own lines around the
  block are a PASS: `PASS C-BIND-CLASS run : n/n ...` just before it, then one `MEMBER <m> PASS (k/k criteria)` per
  BIND line in the same order, `FAILED criteria: none` and `VERDICT PASS (n/n members; ...)` before GATE-RESULT
  (run() at 58b31a9e; eav139's committed out.txt at a5e2cad5 has this layout, with FAIL). It never re-runs the gate.
- **The scope (G2, DIR-RULING-F0-VERDICT-SCOPE-1219).** The release class "closure and coverage (F0, 8,545)" has
  8,545 roster members, and the gate covers rows 1-4 (222). `--scope rows` checks the BIND set, each member a release
  roster member at its reference and listed once in the pinned `f0-members.json` (which gives the rows printed).
  `--scope full` checks the whole release class: it refuses `--gate` receipts whose BIND union is short of the class,
  and refuses overlapping receipts. `--gate`, its sha, its code pin, its fetch, submit and anchor repeat together, so a
  later rows 5-6 receipt joins with no code change, each under its own code pin.
- **C-GATE (G3).** The manifest's product is `out-gpu-<m>/<m>.npz` and the input table's rerun is
  `rerun-gpu-<m>.json` (the gate's own paths). The gate's product, side, record, done, sums and rerun digests must
  equal those of the bytes the release checks opened, and a "-" fails. tsv= is not consumed: it digests the gate's
  one-row rerun-check manifest, not this class manifest. The one-run check runs on every member the release checks
  passed, BEFORE C-GATE, so a member it removes is never counted as held. C-GATE passes only if every manifest member
  was held to it.
- **The verdict (G4; rulings (a) and (c)).** `--scope full` writes the release report (`ensemble-class-verify/1`,
  with the release roster pin, so `ensemble_copy_list.py` can take it). `--scope rows` writes
  `ensemble-class-verify-scoped/1` with `C-COMPLETE-SCOPED`, never `C-COMPLETE`, and prints
  `verdict=SCOPED_PASS mode=f0-gate-rows n_class=8545 n_scope=222 rows=1-4`. Exit 0 there means the scope passed,
  never the class. No verdict token or report key it writes is a bare PASS: the token is SCOPED_PASS, and a reader
  must match that whole token (a substring search for "PASS" also finds SCOPED_PASS, and report data such as a path
  can hold any text). Any note text or claim from it says "rows 1-4 (222 of 8,545)" (`claim()`, thousands comma),
  never "the F0 class".
- **Readers.** At this PR's head the committed `ensemble-class-verify/1` readers are `ensemble_copy_list.py` alone
  (the four verifier modules write the schema). `Readers.test_ensemble_copy_list_refuses_a_scoped_report` runs its
  `check_report` on a scoped report, renamed schema included. `test_the_census_of_readers` fails if a new reader
  appears. verify_guard.py mapped any exit 0 to "PASS". Its `--mode f0` (PR-2) records SCOPED_PASS in guard.json
  and its summary line (`test_verify_guard_f0`: `test_a_clean_run_is_a_scoped_pass_never_a_bare_pass`).

**Tests.** `test_class_verify_f0.py` (51): the F0 layout from the release suite's finish_run fixture, a receipt in
the gate's output form built from the bytes on disk, and one change per case (each G1 refusal, each scope rule, each
consumed digest moved or "-", the paths, the release bindings still running, the readers, the writer under
verify_guard's hook). `RealReceipt` reads eav139's committed gate stdout, rev 3
(`../f0-20261213/gates/preverdict-run-20261219/out.txt`, sha256 pinned, gate code= ed79fa34 pinned, PR #2344), with
the legacy fetch as its anchor. As committed it is refused at G1: verdict=FAIL, because the run records' bodies were
never fetched (R-RUNREC). The same bytes with only the gate's PASS/FAIL words set to PASS (C-BIND-CLASS, each MEMBER
k/k, FAILED none, VERDICT n/n, verdict=PASS; no BIND line changes) are read whole: 222 bindings, equal to
`f0-members.json`'s names. So the layout G1 checks is the one the gate prints (read 1's BLOCKER). Run 18 predates these
two tests; the module is unchanged since 8d7729db, and adding tests cannot let a killed mutant survive. A RealRecords
test lands at the second F0 fetch's commit + 4 h.

**Mutants.** G1 to G42 in `mutants_class_verify.py` (a G mutant runs the G suite; the baseline runs all four suites;
the mirror copies `copy-20261209` and makes it read-only for the reader test). The runner sha goes to the director
before any run. Run 15 (`mutants-class-verify-run15.txt`, f0g-mut-1, FLEET, 2026-12-19, runner f41f36c6 at cd23ffd9):
baseline PASS, 35/42 killed, 7 survived. G22 (the `--class` check reduced to the KIND check) survived because the
class test used `laterals`, an (A) class the KIND check refuses on its own; it now also passes `model spread`, a (B)
class, and asserts the full message. G27-G32 (one field dropped from CONSUMED) survived because the CGate tests looped
over the module's own `f.CONSUMED`; they now loop over a tuple written out in the test, and `test_the_consumed_fields`
pins it. Run 16 (`mutants-class-verify-run16.txt`, f0g-mut-2, FLEET, 2026-12-19, the same runner at e50649c6):
baseline PASS, 42/42 killed. G43-G60 (after read 1 and the anchor= notice) cover the checks added since. Run 17
(`mutants-class-verify-run17.txt`, f0g-mut-3, FLEET, 2026-12-19, runner 49bab0d1 under the extended
DIR-OK-F0-CONSUMER-MUTRUNNER, at 8d7729db): baseline PASS, 59/60 killed. G54 (a C-GATE failure skips the one-run
check) survived: the twin members of `test_a_c_gate_failure_still_enters_the_one_run_check` shared their product and
side bytes, so the manifest-digest scan paired them without the identity scan. The twin is now a rerun (another
slurm_job, another side file, the same product identity), and the test asserts that no file digest is shared.
Run 18 (`mutants-class-verify-run18.txt`, f0g-mut-4, FLEET, 2026-12-19, the same runner at 3beb839a): baseline
PASS, 60/60 killed.

**KNOWN_ISSUES 170 (FIXED in PR-2).** The release verifier let `zlib.error` (bad deflate data in a member's npz) and
`RecursionError` (a deeply nested done marker) escape as an exit-1 traceback instead of failing that member, and a
deeply nested code map escaped `main` instead of being REFUSED. MEMBER_ERRORS and main's REFUSED clause now catch
both, and the F0 consumer uses `v.MEMBER_ERRORS` (so G57 now tests the shared tuple). New tests:
`test_bad_deflate_data_fails_its_member`, `test_a_deeply_nested_done_marker_fails_its_member` and
`test_a_deeply_nested_code_map_is_refused`. New mutants: V142-V144, with V54 and G57 re-anchored (392 in all; runner
d9b37339, DIR-OK-F0-MUTRUNNER-KI170, the targeted set). Run 19 (`mutants-class-verify-run19-ki170.txt`,
ki170-mut-2, FLEET, 2026-12-19, at da828b71): baseline PASS, 5/5 killed. Its first attempt, ki170-mut-1, was a
BASELINE FAIL: `RealReceipt` read the committed receipt through `HERE.parent`, which is outside the mutant mirror.
It now reads committed bytes (`T.committed`) into a temp dir, at da828b71. The same defect is on main until PR-2
merges.

**Read 1 (outside, codex-school gpt-6.2-sol high, 2026-12-19; record `read-f0-1/`).** NOT-READY: BLOCKER, the
consumer required the BIND block directly before GATE-RESULT, but the gate prints MEMBER, FAILED and VERDICT lines
between them, so every real receipt would have been refused (found here independently in the same hour, against the
gate at 58b31a9e). Fixed as G1 above. MAJOR, members the one-run check removes were counted as held by C-GATE; fixed
by the order above. MINOR, zlib.error and RecursionError escaped as tracebacks (now member errors and refusals) and
the claim's count format and the bare-PASS wording (fixed above). The test file was withheld from the packet by the
P01 filter (the director's ruling C); the reader judged the tests from the run 16 receipt and descriptions, and its
test points are answered in the read record's DISPOSITIONS.txt.

**PR-2 (the launch path).** The F0 class-manifest and input-table builder for the `out-gpu-<m>` layout is
`../f0-class-verify-20261219/verify_f0_class.py`. verify_guard.py's `--mode f0` gives the scoped verdict, with
login, sbatch, connect and fetch f0 forms and a fill_verify_pins.py refill (`../verify-arrays-20261211/README.md`,
"The f0 mode"). The director OK'd the guard edit, and ibu-chi reviewed it (no defects; its four test gaps are
closed). The login sha and diff go to the director before any run.

**Rows 5-6 (D02, the director's question).** The release class's other 8,323 members are F0 rows 5-6 (A7
calibration 7,176 and power 1,147; `../f0-20261213/F0-SCOPE.md` row table). F0-SCOPE's ruling (c) (the director,
2026-12-12): rows 5-6 wait for the route or an allocation. The critical-path ledger gives `pkg:F0 rows 5-6` to eav139,
"undated:WAITING" (GPU-route debug smoke), then smoke (eav139), fence (cov2d), go (the director), submit and end
(eav139), verify (ibu-chi) and copy (ens-build), all open. No launch package for rows 5-6 exists, and no gate covers
them: the gate is rows 1-4 by construction (pool gpu, the 222-member table), and eav139 says whether rows 5-6 get a
gate receipt is not decided. Search: `git grep -c -i -E "f0r5|f0r6|rows? 5|A7 cal"` over `f0-20261213/launch` and
`f0-20261213/gates/tables` @ 8346118a: 0 matches; `f0-members.json` rows {1: 120, 2: 20, 3: 2, 4: 80}.

## C-SAMECODE per writer in the F0 consumer (`class_verify_f0.py` G5, ibu-chi, 2026-12-20)

**Why.** F0 R2 (job 63539428) returned SCOPED_INCOMPLETE. All 222 members verified and C-GATE passed; the only
failure was `code_error` "the members' side files record more than one code set (C-SAMECODE)". Rows 1-4 span three
writers (s5p_nullexp 140, s5n_pseudo 80, pvl_unfold 2), so one code set for the class can never hold. The declaration
specifies the rule per writer and role (ENSEMBLE-DECLARATION.md :153, :662). DIR-RULING-F0-SAMECODE-1220 (a).

**The rule** (`samecode()`, `class_verify_f0.py` only; `ensemble_class_verify.verify()` keeps its rule and gets its
own PR):
- every file name has one digest across ALL members: a shared module is one blob everywhere, and a writer's own module
  is one blob in all of that writer's members;
- each writer's members record one code set;
- `--expect-code-sha256` is a JSON object writer -> {file -> sha256}, each writer's PASSING 135 validation code set.
  Every writer in the scope needs an entry, and the code sets must be equal file for file. Without the option,
  C-SAMECODE cannot pass. DIR-RULING-F0-SAMECODE-REF-1220 (i) takes the validation's own records with no
  substitution: the final pilot recorded ens_capture fde4651f and F0 ran 5bd80211, so pilot members 5/6/7 are
  re-validated (`final-members-20261210` modes smoke-r and submit-r).
- the report's `code_sha256` is now the per-writer map, and `code_uniform` means per-writer uniform.

**C-REPEAT's print** (the director, tier3's finding): with no reference-free member and no `--repeats`, the line reads
`C-REPEAT N/A (0 reference-free members; reproduction members are witnessed by C-BIND)`. The printing moved into
`verdict()`, which keeps its exit codes.

**Tests and mutants.** test_class_verify_f0.py `SameCode` (12) and `RepeatNA` (5): 68 OK. Mutants G61-G73 killed
13/13 (`mutants-class-verify-run20-samecode.txt`). G61, the collapse back to one set, breaks the three-writer PASS
fixture.

## Release names in the (A) mode (`class_verify_roster139.py`, eav139, 2026-12-22)

**Why.** Every 139 member keeps its 135 file name, and the (A) mode refused any name the release roster lists. It would
have refused every member of laterals139, seeds139, universes139, periods139 and setA139's b1-b50. Found before any
verify of those classes had run.

**The rule** (ROSTER139-R1-A-1222). R1, the (B) path's rule since 2026-12-18, now holds for (A) classes: a 139 row may
share a release name only if the release lists that name in the same class. Added check: no product of a member or a
witness, (A) or (B), may be at any sha256 the release roster lists, under its own name or another.

**Mutants.**
- Run 22 (`mutants-class-verify-run22-r1a.txt`, at 3baba5d9): baseline PASS, 14 of 14 killed.
- Run 23 (`mutants-class-verify-run23-r1a.txt`, at 4d04e0ad, the final code): baseline PASS, 21 of 21 killed.

**No kill rests on a time limit** (the director's question, 2026-12-22):
- A suite over the runner's own limit (1800 s) stops the run with an exception, so it is never scored. The longest
  suite in run 23 took 141.7 s.
- A test that passes its inner limit (60 to 300 s) shows as an ERROR. Each of the 35 kills has at least one assertion
  FAIL, which a time limit cannot produce.
- Only B10 also has ERRORs: the same six entries, from two tests, in both runs; run 22 was on a much less loaded machine.

## The 139 central result's class report (`class_verify_central139.py`, eav139, 2026-12-22)

**Why.** The central result is the one member of its class. Its 139 run is the refree leg's r1, a reproduction run
(`../central139-20261222/README.md`). `class_verify_roster139.py` takes reference-free runs only,
`ensemble_class_verify.py` reads the frozen 135 roster, and no manifest hook reads that PW. This program writes the
manifest and runs `ensemble_class_verify.py`'s own checks, unchanged, on the committed 139 roster. The director accepted
the plan on 2026-12-22.

```
python3 -I -B class_verify_central139.py --root NEWDIR --out NEWDIR --src COLUMN --src SIDE --src REPEAT_PRODUCT
```

- **Run records and digests** come from two committed fetches and the roster, each pinned. The main run's product is in
  one of those fetches. The other data files are given with `--src` and recognised by sha256.
- **The repeat run is the witness.** Its side file and column have the main run's recorded sha256s, so the main run's
  copies are used for them. The report says so, and says whether the two runs had different nodes.
- **No empty comparison.** The verifier asks no witness of a reproduction run, so its C-REPEAT passes with 0 witnesses.
  This program stops there. With `--allow-no-witness` it goes on, and the verdict line says "0 witnesses, nothing
  compared".
- **Output:** `class-manifest.tsv`, `class-repeats.tsv` and `class-verify.json` (`ensemble-class-verify/1` with one
  more key, `central139`).

**Outside read (Codex, 2026-12-22, on b5799199).** 11 findings; the director ruled on each. No finding lets a wrong
central value in. The report is `~/director-tools/hub/school1-ro-tasks/central139-1/out/last-message.txt`, sha256
`619ff1c215ede8ca8a3bcfc1be06dbc95140bb05eb972da8c86a0baae9422e56`.
- **Changed.** D3: a witness that was compared and failed was printed as "0 witnesses, nothing compared". The verdict line
  now says it did not pass, and the report has `witness_given` and `witnesses_passed` in place of `witnesses_compared`.
  Tests added for D5 (only `run.json`'s verdict is FAIL), D6 (the recorded nodes and four file sha256s) and D8 (the
  verifier itself refuses, and the frozen roster is put back).
- **Not changed.** D1: the product fetch's headers have two fields, `== FILE 139 central139_r1.npz sha256=...`, as the
  parser expects. The file is pinned, so its headers can't differ. D2: a repeat on the main run's node is a failed check,
  exit 3, never a pass; the recorded nodes differ. D4: the early stop is stricter than the verifier, not weaker. D7, D9,
  D10 and D11: no wrong result can follow in a new folder with one user, an unchanged verifier and a non-zero exit.

**State.** The official report is made: PASS, `../central139-20261222/class-verify-20261222T111355Z/`. Tests: `test_class_verify_central139.py`. Mutants:
`mutants-class-verify-central139-run2.txt` (run 1 is the version the outside reader saw).

## Classes verified in parts (`--part` and `class_join_roster139.py`, eav139, 2026-12-22)

**Why.** Two 139 (A) classes are produced in several PWs, and one verify reads one PW: set A's 2,000 replicas in four
batches (SETA139-VERIFY-1222), and the run periods, whose 30 replicas are rerun at the KNOWN_ISSUES 113 fix while the
3 centrals keep their run. No single report is then the class's verdict. The join gives it, from committed files only.

**The verifier** (`class_verify_roster139.py`):
- Each (A) member's report row now has its validation's sha256, its producer commit and the digest of its producer code
  set, and the report lists each code set once. A witness must carry its member's three.
- `--part PART.json --expect-part-sha256 SHA` verifies exactly the members an `ensemble-class-part/1` file names, on
  the PW, validation, producer commit and code set it names. The report's schema is `ensemble-class-verify-part/1` and
  the verdict line says PART, so it cannot be read as the class's report.
- A set A batch has its own roster file and needs no part file. The run periods share one 33-row roster and do.

**The join** (`class_join_roster139.py --spec JOIN.json --expect-spec-sha256 SHA --out VERDICT.json`):
- The spec, reports, rosters and part files are each read at their sha256 and must be tracked at those bytes.
- What the class must hold is in the code (`RULES`), not in the spec: set A is exactly `data_b<b>_j<b+100>` for b1 to
  b2000 on one producer and one wrapper code set; the run periods are the 33 rows of the committed roster, and their
  parts may differ in code.
- It needs passing parts, no member and no product in two parts, one input manifest and one release roster.
- The verdict names each part's validation sha256, producer commit and code digests. Exit 0 PASS, 3 INCOMPLETE,
  2 REFUSED.

**In the job.** The guard and the login pass `--part` for the run periods and refuse them without it
(`../verify-arrays-20261211/README.md`, PERIODS-PARTS-1222). The login admits set A's batches b2 to b4 (#2609).

**Still to come.** A join spec follows when a class's last part is verified. Reports are committed
as `.json.txt` (CLASS-REPORT-TXT-1222), and the spec names each by path and sha256.

**Set A's batch 1 was verified a second time for the join** (2026-12-22, job 63690554, PASS 50/50, 4 witnesses). Its
accepted report, `../arrays-a-run-20261211/class-reports-139-20261222/setA139-b1/`, is from the verifier before this change
and has none of the producer fields the join compares, so the join would call set A INCOMPLETE. That report stands. The
join names the second one, `setA139-b1-second/`, sha256 `6deefcfa42b1eca222b1e4967cebc99ca7434a63a1f81613f9a84fde6199690b`: the
same 50 products, with those fields. Batches 2 to 4 share what the join compares: #2611's tables name batch 1's producer
commit, validations and input manifest, and the 7 wrapper files batch 1 recorded are the same bytes at #2611.

**The mutant runner** scores any time limit NO RESULT, never killed (the director, 2026-12-22). An R mutant now runs
its own suite only. P1 to P28 cover the binding and `--part`; J1 to J51 cover the join.
`mutants-class-verify-run24-join.txt`: R23 and all of P and J, 80 of 80 killed at `6217181c`.

## The 139 model spread's class report (`class_verify_ms139.py`, fs4-readout, 2026-12-24)

The class has 6 members (job 63525711) and a repeat of each on another node (job 63525712). `class_verify_ms139.py` puts their
60 files into one folder, writes the manifest and the table of the repeats, and calls `class_verify_roster139.py --kind B`:

```
python3 -I -B class_verify_ms139.py --copy <home copy>/unpacked/ensemble-ms139-20261218 --root NEWDIR --out NEWDIR
```

- **Files.** 36 come from the home copy, the 12 run records from the run's committed fetch, the 6 main products from
  `../cmodel139-20261222`'s committed fetch, and 6 are the repeats' side files, which the run's fetch lists at the main runs' sha256.
  Every file must have the sha256 and size in the run's fetch.
- **Two validations.** `class_verify_roster139.py` takes one `--expect-validation-sha256`. This class has two by design: the
  135 run's `ms_genie_mec` for the four data members and its `ms_closure_nuwro` for the two closure members
  (`../model-spread-139-20261218/README.md`). Each record is checked against the pin of its own row in the table the job ran.
  Nothing else in the verifier's checks is changed.
- **Exit codes.** 0 PASS, 2 refused (no report), 3 a check failed (the report is written).

**State.** Not yet run on the real products and side files: someone else reads the program first. The tests' `RealFiles` have
checked the 12 real run records. Tests: `test_class_verify_ms139.py` (25). Mutants: `mutants-class-verify-ms139-run1.txt`, 34 of 34 killed.
If a check fails on the real files, the report is committed as it is, and the director and ibu-chi are told the same hour.
