# V2-F2D inputs revision, part 1: the pre-pilot pin manifest's schema (DRAFT for the producers' agreement, 2026-12-09)

**By** tier3-design. The owner is V2-F2D's inputs revision (DECLARATION.md §3.4 at `:518`, `:550` and `:592`;
ENSEMBLE-DECLARATION.md `:599`). **It authorizes nothing and is not bound.**
- **Binding.** It binds when ens-build, limitation-resolver (LR) and ibu-chi have each answered "accept" or named
  their amendments, and the director binds it.
- **When it must be bound** (the director's ruling, 2026-12-09):
  - before the final same-code validation pilot (the binding run, after ens-build's reference-free revision
    merges);
  - before members 8 and 9;
  - before any production array.
  Tonight's pilot and the m5-m7 re-pilot are early signals that V2-F2D does not grade, so they need no manifest.

**What this part fixes:** the formats and field names the grader reads, (1)-(5) and (7) below. It does not fix:
- the values per member (rosters, argv, code sets), which fill these formats from the pilot tables and the class
  rosters;
- ε_b and the final τ, (6), which wait for S1 and the C-SURR pilot.

**Evidence that already exists.** Each format below starts from what the producers' code writes now. Each gap is
marked **AMEND**, with the owner who is asked.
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
  - Control 9's comparison is a separate `ensemble-rerun/1` result (`ens_ll5d_b.py:220-239`).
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

- **A member's key is its product's file name**, as its class's frozen roster lists it. For a saved-reference
  member, that is its RELEASE-MANIFEST.tsv `file_name`, which is also its INPUTS.tsv `file_name` and the class
  verifier's roster key (`ensemble_class_verify.py:91-99`). A reference-free member (the new replica ids) uses the
  file name its wrapper writes, as its class's frozen roster lists it. *(This lane changes the grader's
  `member_key`, now writer/role/item, to this key.)*
- **An attempt** is one `--out` directory. Its id is its path relative to `<stage>/reruns/<class>/`.
  - An accepted attempt holds its done marker, `SHA256SUMS`, its run record and its products.
  - A stopped attempt holds exactly `STOP.json`.
- **The receipt is the member's row of its class manifest, with two more columns.** No separate receipt file is
  added.
  - **AMEND (ens-build):** add `attempt` (the accepted attempt id, which must be the directory of `done`) and
    `rejected_attempts` (comma-separated attempt ids, or `-`) to `ensemble-class-manifest/1`.
  - The grader sets a rejected attempt's records aside unread, and only when its member's authenticated row names
    that attempt (failure rule (i)).
- **The run record** is the accepted attempt's run record. `run_record_sha256` is its sha256 as the done marker's
  `products` lists it.
  - For an `ensemble-run/1` invocation that covers several members, every member's row names the same record.
- **What the run record must bind, by mode.** Fields that exist now are in plain type. The rest are AMEND.
  - Every member: `writer`, `node` (not null), `product_sha256`, `product_identity_sha256`, `stem`, `controls`
    (each `{pass: bool, …}`), `code` or `code_sha256`, and a PASS verdict. For `ensemble-run/1`, a PASS is
    **AMEND (LR)**: the record carries no `verdict` field. Today the PASS is printed, from `refused`, `writer_rc` and
    `complete`.
  - Saved-reference members: `reference_sha256`, `relocation`, `roster_sha256`, `task_argv_sha256`, and control 9's
    C-BIND / C-RERUN in `controls`. For `ensemble-run/1`, the `ensemble-rerun/1` result must be bound in the record,
    or by its own sha256 in the receipt row: **AMEND (LR)**.
  - Data members (A): `input_npz_sha256`, `table_sha256`, `dtype`, and the column's sha256 (the manifest row's
    `column_sha256`).
  - `ll5d_b` members, **AMEND (LR)**, as three verdict entries in `controls`:
    - `A2-EXIT {pass, writer_rc, atime_moved}`;
    - `A3-RELOCATION {pass, pins_old, pins_new}`;
    - for toys, `C-SURR {pass, tau, max_rel}`.
    The grader refuses a C-SURR whose `tau` is not the pinned final τ (V2-F2D §7.2).
  - Reference-free members (B): the done marker is `ensemble-capture/1` (the reference-free revision). Its run record
    holds the fields above apart from the saved-reference ones, plus `input_manifest_sha256`: **AMEND (ens-build,
    co-signed by LR)**.

## (2) The class verifier's output

The grader reads `ensemble-class-verify/1` as it is: `roster.sha256` against the pinned roster digest,
`C-COMPLETE.pass`, `members[*].node`, `code_sha256` and `code_uniform`. Three additions are needed:
- **AMEND (ens-build):** per member, `attempt` and `run_record_sha256`, copied from its manifest row and re-hashed.
  The grader matches each staged receipt to them: the same accepted attempt (V2-F2D §3.4).
- **AMEND (ens-build):** C-REPEAT's coverage (ENSEMBLE §0.1).
  - `repeats: [{member, node, witness_node}]`, and `C-REPEAT {pass}`.
  - It needs a witness on another node for every node that produced an accepted reference-free output, and one per
    writer.
  - It may be a separate output, if that suits the class verifier better. Its sha256 then joins (3).
- **AMEND (ens-build):** per member, `reference_free` (true or false), so the coverage rule knows which nodes need a
  witness.

## (3) The post-production receipt manifest

One TSV, appended by the inputs revision after production and pinned by sha256:

    # v2f2d-receipts/1
    kind	class	path	sha256
    dtype	-	-	float32

- **Rows.** One row per class manifest (`kind` = `class-manifest`) and per class verifier output (`class-report`,
  plus `class-repeat` if (2)'s coverage is separate).
- **The dtype row.** Exactly one `dtype` row, with the selected column dtype.
- **Paths** are relative to `<stage>/`. A row with a duplicate path, or an unknown kind, is refused.

The receipts (manifest rows) and run records are authenticated through these: the manifest by this file, each row's
files by its own sha256 columns, and each run record by the done marker those columns bind.

## (4) The mapping

One TSV in the inputs revision. It assigns every fetched file to one owner, even when its receipt or listing is
missing (the failure rule (i); `v2_f2d_admit.classify`):

    # v2f2d-mapping/1
    path	member	attempt	owner	evidence

- `path` is relative to `<stage>/`.
- `attempt` is the attempt id, or `-` for a saved file.
- `owner` is one of `required`, `shared`, `C_resp`, `C_PL5D`, `nuwro` and `nuwro-saved`.
- `evidence` is `yes` only for a block's class verifier output. That output's `member` is `<block>:class`.
- The model-spread class's output is `shared`.
- **Roster sizes.** C_resp has 8 members and C_PL,5D has 6 (3 period unfolds and 3 period truths). Anything else
  is refused, as no partial block is formed. There are 2 NuWro reruns and 2 saved NuWro files.

## (5) The comparator, per writer and role

One JSON object per writer and role, `v2f2d-comparator/1`:

    {"writer": "...", "role": "...", "meta_field": "meta" | "meta_json",
     "arrays": [names], "per_run": [the six], "relocation": {key path: [saved spelling, rerun spelling]},
     "beside_sha": [key paths excluded beside a compared sha256], "lateral_exception": [key paths] | [],
     "pins_pair": {"old": sha256, "new": sha256} | null}

- **The per-run list.** `per_run` must equal `ensemble_common.PER_RUN`: `slurm_job`, `slurm_step`,
  `seconds_load`, `seconds_unfold`, `refinement.seconds` and `peak_rss_kib`. The manifest pins `ensemble_common`'s
  sha256.
- **Never widened.** No key path outside the object may differ. The comparator is never widened after binding
  (V2-F2D §3.4).
- **The period-truth writer** uses `meta_field` = `meta_json`, with `npz` under `beside_sha` (V2-F2D §3.5).
- **AMEND (LR):** the key paths of `relocation`, `beside_sha` and `lateral_exception` for each `ens_*` writer and
  role, from the wrappers' own treatments (`ens_capture.py:547-577`).

## (7) The saved-only schemas

One row per saved-only input (V2-F2D §3.5):

    # v2f2d-saved-schema/1
    file_name	writer	writer_version	arrays	meta_keys

- `arrays` lists `name:dtype:shape` entries, separated by `;`.
- `meta_keys` lists the required top-level keys, separated by `;`.
- **Rows.** The rows are the release's central value, its 10 lateral endpoints, 175 universes, replicas 1-50, its
  C_resp and C_PL,5D inputs, `s1_assembly.npz` and the 2 saved NuWro files.
- **Who fills it.** This lane fills it from the release products' own meta at the staging fetch. Their writers'
  versions are recorded there.
- **FYI (ibu-chi):** please confirm that the measurement writer's products are not saved-only. They are reruns
  under (1).

## (6) Pinned later, not here

- ε_b for the 10 bands, frozen from Δ_ref and S1 (control 5 (b); V2-F2D §4.4).
- The final τ after the C-SURR pilot, and the actual operand files by sha256 (V2-F2D §3.4).

## What each owner is asked

- **ens-build:** accept, or amend:
  - (1)'s two manifest columns;
  - (2)'s three additions;
  - the (B) run-record fields under `ensemble-capture/1`.
- **LR:**
  - accept, or amend, (1)'s `ll5d_b` verdict entries, the `ensemble-run/1` PASS field, and the binding of the
    `ensemble-rerun/1` result;
  - (5)'s key paths;
  - co-sign ens-build's `ensemble_data` and `ens_capture` changes.
- **ibu-chi:** FYI as the declaration's owner. Please confirm (7)'s note.

## What this lane changes once it binds

- The grader's `member_key` becomes the file name.
- The grader's `RECEIPT_KEYS` and `CLASS_KEYS` are read from these formats.
- `v2_f2d_admit` takes (4) through a parser.
- Each parser gets tests on the producers' own writers' outputs, as fixtures, not on copies of their formats.
