# V2-F2D inputs revision, part 1: the pre-pilot pin manifest's schema (DRAFT rev 3, 2026-12-09)

**By** tier3-design. The owner is V2-F2D's inputs revision (DECLARATION.md §3.4 at `:518`, `:550` and `:592`;
ENSEMBLE-DECLARATION.md `:599`). **It authorizes nothing and is not bound.**
- **Binding.** ens-build, limitation-resolver (LR) and ibu-chi have each answered rev 1 (`02378b1f…`) with "accept"
  and amendments, and ens-build answered rev 2 (`538b4458…`). Rev 3 folds them in, below. It binds when the
  director binds it. LR's co-sign of ens-build's `ensemble_capture/1` changes is still to come (LR, (5) of its
  answer).
- **When it must be bound** (the director's ruling, 2026-12-09):
  - before the final same-code validation pilot (the binding run, after ens-build's reference-free revision
    merges);
  - before members 8 and 9;
  - before any production array.
  Tonight's pilot and the m5-m7 re-pilot are early signals that V2-F2D does not grade, so they need no manifest.
- **Scope:** DEF = 135, V2-F2D's scope (V2-F2D:12). At 139 every member is reference-free (ENSEMBLE §0.1:124), so
  there are no saved-reference members and no RELEASE-MANIFEST keys (ibu-chi, note 2).

**What this part fixes:** the formats and field names the grader reads, (1)-(5) and (7) below. It does not fix:
- the values per member (rosters, argv, code sets), which fill these formats from the pilot tables and the class
  rosters;
- ε_b and the final τ, (6), which wait for S1 and the C-SURR pilot.

**Evidence that already exists.** Each format below starts from what the producers' code writes now:
- **ensemble_data's run record** (`nd-unfolding/ensemble/ensemble_data.py` at `1e814d06d`):
  - Schema `ensemble-data/1`.
  - `:767-770`: `writer`, `dtype`, `controls`, `slurm_job`, `slurm_step`, `node`, `hostname`.
  - `:639-645`: `producer_argv`, `task_argv_sha256`, `input_npz_sha256`, `reference_sha256`, `roster_sha256`,
    `reads`, `code`, `relocation`.
  - `:688-692`: `product_sha256`, `product_identity_sha256`, `stem`, the versions.
  - `:724-735`: `verdict` and `peak_rss_kib`; the done marker with `products` and `sha256sums_sha256`.
- **LR's wrappers' run record** (`ens_ll5d_b.py:183-201`, `ens_s5p_nullexp.py:92`):
  - Schema `ensemble-run/1`: `writer`, `writer_argv`, `definition`, the node, `code_sha256`, `code_guard`,
    `writer_rc`, `atime_moved`, `refused`, `side_files`, `complete`.
  - It is one record per invocation, and the invocation covers several items.
  - Control 9's comparison is a separate `ensemble-rerun/1` result (`ens_ll5d_b.py:213-239`), made by a later
    `rerun-check` invocation over the remade directory.
- **ens-build's class verifier** (`lane/ens-class-verifier-20261209` at `80de797d6`, not merged):
  - The class manifest is `ensemble-class-manifest/1`: `member reference_sha256 done done_sha256 product
    product_sha256 side side_sha256 column column_sha256`.
  - The report is `ensemble-class-verify/1`: `roster{sha256}`, `manifest{sha256}`, `missing`, `failed`,
    `members{name: {product_identity_sha256, node, …}}`, `code_sha256`, `code_uniform`,
    `C-COMPLETE{pass, n_*}`.
- **The pilot tables** (`ensemble-20261207/pilot-20261208/tables/`): for members 1-7 only, `pilot-members.json`
  and `lr-members.json` hold each attempt's `cmd`, `producer_argv`, `code_sha256` and `inputs_sha256`, with
  `attempts/*/relocation.json` and `read-pins.json`. They fill (4)'s and (5)'s values for those members.

## (1) The member, and its receipt

- **A member's key is its product's file name**, as its class's frozen roster lists it.
  - A saved-reference member's key is its RELEASE-MANIFEST.tsv `file_name`, which is also its INPUTS.tsv
    `file_name` and the class verifier's roster key (`ensemble_class_verify.py:91-99`).
  - A reference-free member uses the file name its wrapper writes, as its class's frozen roster lists it. The
    measurement's stat replicas b51-b2000 take theirs from the NEW frozen roster that ENSEMBLE §1:229 requires before
    their array, not from RELEASE-MANIFEST.tsv (ibu-chi, amend 1). Their roster count is 50 until Joseph confirms
    N = 2,000 after the pilot (ENSEMBLE §0:42, §1:210; ibu-chi, note 1).
  - *(This lane changes the grader's `member_key`, now writer/role/item, to this key.)*
- **An attempt** is one `--out` directory. Its id is its done directory's path relative to `--root` =
  `<stage>/reruns/<class>/` (ens-build).
  - An accepted attempt holds its done marker with a PASS verdict, `SHA256SUMS`, its run record and its products.
  - A rejected attempt is a directory holding `STOP.json`, or a done marker whose verdict is not PASS (ens-build).
  - Several rows may name the same attempt: an invocation can write several members (ens-build).
- **The receipt is the member's row of its class manifest, `ensemble-class-manifest/2`** (ens-build implements it on
  the class-verifier branch). No separate receipt file is added. Version 2 adds three columns to version 1's:
  - `attempt`: the accepted attempt id, which must be the directory of `done`;
  - `rejected_attempts`: comma-separated attempt ids, or `-`;
  - `rerun_sha256`: the sha256 of the member's `ensemble-rerun/1` result (control 9), or `-` for a reference-free
    member (LR, amend (2)).
  The grader sets a rejected attempt's records aside unread, and only when its member's authenticated row names that
  attempt (failure rule (i)). An attempt both accepted and rejected, or named twice, is conflicting evidence: nothing
  is set aside for that member (`v2_f2d_admit.classify`).
- **The run record** is the accepted attempt's run record. `run_record_sha256` is its sha256 as the done marker's
  `products` lists it.
  - For an invocation that covers several members, every member's row names the same record.
- **What the run record must bind, by mode.** The record's `mode` field is `reproduction` (the declaration's
  saved-reference mode) or `reference-free` (ens-build). The grader maps the two names one to one.
  - **Every member:** `writer`, `node` (not null), `product_sha256`, `product_identity_sha256`, `stem`, `controls`
    (each `{pass: bool, …}`), `code` or `code_sha256`, `mode`, and a PASS verdict.
    - For `ensemble-run/1`, `verdict` and `mode` are written by `finish_run(where, rec_name, record, ok)`, from
      ens-build's reference-free revision, before `SHA256SUMS` and the done marker. `ok` is the wrapper's own
      printed verdict; for `ll5d_b`, `ens_ll5d_b.py:207-209` (refused is None, rc is not None, `(rc & ~ATIME_RC) == 0`,
      `complete.pass`, `stat_meta.pass`, `module_origins_after.pass`). `atime_moved` alone is not a STOP (LR, (1)).
  - **Saved-reference members:** `reference_sha256`, `relocation`, `roster_sha256`, `task_argv_sha256`, and
    control 9's C-BIND / C-RERUN in `controls`.
    - For `ensemble-run/1`, control 9 is the separate `ensemble-rerun/1` result, bound by the row's `rerun_sha256`.
      LR adds per row `remade_product_sha256` and the remade attempt's `run_record_sha256`, so the grader ties the
      result to the accepted attempt (LR, (2)).
    - **The 10 lateral endpoints** are saved-reference members whose C-BIND is ENSEMBLE §8 (iv) (`:711-714`): they
      are re-unfolded on the §8 re-dump's new input digests. `xsec_flat` and its shape must equal the committed
      `s1_assembly` lateral unfold bitwise. The background npz's sha256 is expected to differ from the release's
      (§8 (iii), `:709`). So the grader takes the endpoints' `input_npz_sha256` from their own records and does not
      pin them to the release's input digests. Their `reference_sha256` is the committed lateral unfold (ibu-chi,
      amend 2).
  - **Data members (A)** (the ENSEMBLE (A)/(B) data and pseudo-experiment classes, §4:543-546, §7:664):
    `input_npz_sha256`, `table_sha256`, `dtype`, and the column's sha256 (the manifest row's `column_sha256`).
  - **`ll5d_b` members** (LR, (3)):
    - in the run record's `controls`, `A2-EXIT {pass, writer_rc, atime_moved}`, with pass = refused is None and rc
      is not None and `(rc & ~ATIME_RC) == 0`; `atime_moved` is recorded separately;
    - in the `ensemble-rerun/1` result (not the run record, which never sees it), a top-level
      `A3-RELOCATION {pass, pins_old, pins_new, verdict_sha256}`, bound through `rerun_sha256`
      (`ens_capture.py:685-722`);
    - for toys, `C-SURR {pass, tau, max_rel, eps_b_sha256}` in the run record's `controls`. The computation is the
      grader's own `v2_f2d_grade.surrogate_c16_check`, imported into the toy run path and listed in `code_sha256`
      (`ens_ll5d_lat.py:5-7` leaves it to the grader). Before (6) is pinned, a pilot's toy record carries
      `tau: null, pass: null` with `max_rel` measured. The grader refuses those, and a C-SURR whose `tau` or
      `eps_b_sha256` is not the pinned one (V2-F2D §7.2). The `ll5d_b` launch PR implements it after ε_b and τ have
      shas. Until then, no graded run makes toys.
  - **Reference-free members, by writer** (ibu-chi, amend 1; ens-build, (5)):
    - **`ensemble_data`'s reference-free mode** (the measurement's and the tune's stat replicas b51-b2000, ENSEMBLE
      §0.1:96-97 and `:124-125`): its run record has (A)'s fields (`input_npz_sha256`, `table_sha256`, `dtype`,
      `column_sha256`) and also `definition` and `input_manifest_sha256` (§0.1:67-71). The record comes from
      ensemble_data's reference-free revision, not from `ensemble-capture/1`.
    - **The capture wrappers' reference-free outputs** (`ens_capture`): the record is per INVOCATION, with `schema`,
      `writer`, `node`, `hostname`, `slurm_job`, `mode`, `definition`, `input_manifest_sha256` (reference-free
      only), `validation {done, sha256}`, `code_sha256`, `code` and `verdict`. Per product, `side_files[*]` holds
      `product`, `product_sha256`, `product_identity_sha256`, `side`, `side_sha256`, `stem` and `controls`. The
      done marker is `ensemble-capture/1`. ens-build implements it in the reference-free revision, co-signed by LR.

## (2) The class verifier's output

The grader reads `ensemble-class-verify/1` as it is: `roster.sha256` against the pinned roster digest,
`C-COMPLETE.pass`, `members[*].node`, `code_sha256` and `code_uniform`. With ens-build's additions:
- per member, `attempt` and `run_record_sha256`, copied from its manifest row and re-hashed. The grader matches
  each staged receipt to them: the same accepted attempt (V2-F2D §3.4);
- per member, whether it is reference-free. That is read from its run record's `mode` field;
- C-REPEAT's coverage (ENSEMBLE §0.1), in the same report: `repeats [{member, node, witness_node, attempt}]` and
  `C-REPEAT {pass}`. It is computed from a pinned `--repeats R.tsv`, `ensemble-class-repeats/1`, with columns
  `member attempt done done_sha256 product_sha256 side_sha256 column_sha256`, and `check_rerun` run for each
  witness. It needs a witness on another node for every node that produced an accepted reference-free output, and
  one per writer. The `class-repeats` row of (3) pins the `--repeats` file.

## (3) The post-production receipt manifest

One TSV, appended by the inputs revision after production and pinned by sha256:

    # v2f2d-receipts/1
    kind	class	path	sha256
    dtype	-	-	float32

- **Rows.** One row per class manifest (`kind` = `class-manifest`), per class verifier output (`class-report`), and
  per repeats table (`class-repeats`, the `--repeats` file of (2)).
- **The dtype row.** Exactly one `dtype` row, with the selected column dtype.
- **Paths** are relative to `<stage>/`. A row with a duplicate path, or an unknown kind, is refused.

The receipts (manifest rows) and run records are authenticated through these: the manifest by this file, each row's
files by its own sha256 columns, each run record by the done marker those columns bind, and each `ensemble-rerun/1`
result by its row's `rerun_sha256`.

## (4) The mapping

One TSV in the inputs revision. It assigns every fetched file to one owner, even when its receipt or listing is
missing (the failure rule (i); `v2_f2d_admit.classify`):

    # v2f2d-mapping/1
    path	member	attempt	owner	evidence	mode

- `path` is relative to `<stage>/`. Every file under `<stage>/` other than a step-1 INPUTS row's `saved/` file
  must have a row (`v2_f2d_stage.control_1a`'s `mapped`); a file with none is a STOP.
- `attempt` is the attempt id, or `-` for a saved file.
- `owner` is one of `required`, `shared`, `C_resp`, `C_PL5D`, `nuwro` and `nuwro-saved`.
- `evidence` is `yes` only for a block's class verifier output. That output's `member` is `<block>:class`.
- `mode` is the member's mode, `saved-reference` or `reference-free` (`v2_f2d_side.read_side`), or `-` for a
  saved-only file.
- The model-spread class's output is `shared`.
- **Roster sizes.** C_resp has 8 members and C_PL,5D has 6 (3 period unfolds and 3 period truths). Anything else
  is refused, as no partial block is formed. There are 0 or 2 NuWro reruns and exactly 2 saved NuWro files.

## (5) The comparator, per writer and role

One JSON object per writer and role, `v2f2d-comparator/1`:

    {"writer": "...", "role": "...", "meta_field": "meta" | "meta_json",
     "arrays": [names], "per_run": [the six], "relocation": {key path: [saved spelling, rerun spelling]},
     "beside_sha": {path key: sha key}, "lateral_exception": [key paths] | [],
     "pins_pair": {"old": sha256, "new": sha256} | null}

- **The per-run list.** `per_run` must equal `ensemble_common.PER_RUN` (`ensemble_common.py:42`): `slurm_job`,
  `slurm_step`, `seconds_load`, `seconds_unfold`, `refinement.seconds` and `peak_rss_kib`. Every PER_RUN key must be
  present on both sides or on neither, for every writer (`check_rerun`, `ensemble_common.py:364-381`). The manifest
  pins `ensemble_common`'s sha256.
- **`arrays`** is every member of the saved product. `check_rerun` requires equal member sets; `ll5d_b` toys carry
  extra arrays (LR, (4)).
- **`beside_sha` is a map** from a path key to the sha key that licenses its exclusion (LR, amend (4)). The rule is
  `path_content_check` (`ens_capture.py:619-650`): a path is excluded only where the reference meta records its sha
  key, and that sha is then compared; an unrecorded reference sha keeps the path strict. If a parent is null on both
  sides (for example `alternative: null`), nothing is compared.
- **Never widened.** No key path outside the object may differ. The comparator is never widened after binding
  (V2-F2D §3.4).
- **Per writer** (LR, (4); `meta_field` "meta" and `lateral_exception` [] for all four):
  - `ens_s5n_pseudo`: `relocation` {}, `beside_sha` {}, `pins_pair` null.
  - `ens_s5p_nullexp`: `relocation` {}, `beside_sha` {"hypothesis.path": "hypothesis.sha256",
    "alternative.path": "alternative.sha256"}, `pins_pair` null.
  - `ens_pvl_unfold`: `relocation` {}, `beside_sha` {"ratio_file": "ratio_sha256"}, `pins_pair` null.
  - `ens_ll5d_b`: `relocation` {}, `beside_sha` {}, `pins_pair` {old, new} = A3 §6's pair, extracted from the A3
    file by command (`make_launch_tables.pins_old_from_a3`), never typed. The pair is removed from both metas only
    with relocation verdict PASS (`ens_capture.py:711-718`).
- **The period-truth writer** (`s5p_mc_truth_pred`) uses `meta_field` = `meta_json`, with
  `beside_sha` {"npz": "npz_sha256"} (V2-F2D §3.5). **Its identity** (ens-build, (a)): the declaration's text
  stands and `ensemble_common.product_identity_sha256` gains `meta_field` (default `meta`, so every existing identity
  is unchanged byte for byte). Every array but `meta_field` is hashed as now; then `meta_field`, parsed, with
  `strip_per_run` (ensemble_common's own PER_RUN set) and dumped with `sort_keys=True`, `separators=(",", ":")` and
  the default `ensure_ascii`, under the literal tag `b"meta\0"` for every `meta_field`, `meta_json` included. The
  `npz` path is not per-run and stays in. `np.ascontiguousarray` gives a 0-d array shape (1,), so a 0-d array and a
  length-one vector hash alike; the grader copies that. `check_product_link`, `UnionCapture.side` and `rerun_check`
  take each writer's `meta_field` from this table. The grader's `v2_f2d_side.product_identity(arrays, meta_field)`
  is the same recipe; ens-build's PR tests the two equal on one `meta_json` product.

## (7) The saved-only schemas

One row per saved-only input (V2-F2D §3.5):

    # v2f2d-saved-schema/1
    file_name	writer	writer_version	arrays	meta_keys

- `arrays` lists `name:dtype:shape` entries, separated by `;`.
- `meta_keys` lists the required top-level keys, separated by `;`.
- **Rows.** The rows are the release's central value, its 10 lateral endpoints, 175 universes, replicas 1-50, its
  C_resp and C_PL,5D inputs, `s1_assembly.npz` and the 2 saved NuWro files. ibu-chi confirms this list equals
  V2-F2D §3.5:711-713. The measurement writer's products (the data central, the 10 lateral endpoints, 175 universes
  and replicas b1-b2000) are reruns under (1): ENSEMBLE (A) data members written by `ensemble_data.py`, each with a
  `union_xsec` side file. The saved files above are the bytes the reruns' C-BIND compares against, read a second
  time.
- **Who fills it.** This lane fills it from the release products' own meta at the staging fetch. Their writers'
  versions are recorded there.

## (6) Pinned later, not here

- ε_b for the 10 bands, frozen from Δ_ref and S1 (control 5 (b); V2-F2D §4.4), with its file's sha256
  (`eps_b_sha256`, (1)).
- The final τ after the C-SURR pilot, and the actual operand files by sha256 (V2-F2D §3.4).

## The answers to rev 1

- **ens-build:** ACCEPT with amendments. (1): `ensemble-class-manifest/2`; the attempt id; rejected attempts; shared
  attempts. (2): `mode`, and C-REPEAT in the same report from a pinned repeats table. (5): the per-invocation
  capture record and the `ensemble-capture/1` done marker. It implements (1) and (2) on the class-verifier branch and
  (5) in the reference-free revision, and sends the shas.
- **LR:** ACCEPT with amendments, at #1896's head `b782f001`. (1): the `verdict` field through `finish_run`. (2):
  `rerun_sha256`, the third column. (3): A2-EXIT accepted; A3-RELOCATION in the rerun result; C-SURR with
  `eps_b_sha256`, computed by the grader's function. (4): the comparator per writer, and `beside_sha` as a map.
  (5): co-sign of ens-build's interface (DESIGN.md at `4595a744`) in progress.
- **ibu-chi:** ACCEPT (7)'s note, with two amendments to (1): the b51-b2000 replicas' writer and roster, and the
  endpoints' §8 (iv) C-BIND. Two notes: N = 2,000 is confirmed after the pilot; all of this is at DEF = 135.
- **ens-build on rev 2:** ACCEPT, with one amendment (the `class-repeats` sentence in (2), fixed in rev 3) and the
  period-truth identity answered, (5). manifest/2 and (2)'s additions come as a follow-up PR on the class verifier
  after the director binds; #1899 ships `ensemble-class-manifest/1`.
- **Open after rev 3:** LR's co-sign line.

## What this lane changes once it binds

- The grader's `member_key` becomes the file name.
- The grader's `RECEIPT_KEYS` and `CLASS_KEYS` are read from these formats.
- An adapter reads (3), (4) and (5) and supplies what the driver modules now take: `classify(accepted, rejected)`,
  `control_1a(mapped)`, `read_side(mode, expect, meta_field)` and `bound_freeze(support)`.
- Each parser gets tests on the producers' own writers' outputs, as fixtures, not on copies of their formats.
