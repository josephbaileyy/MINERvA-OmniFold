# The wrappers' reference-free mode (ENSEMBLE-DECLARATION.md §0.1, §7 item 5): design note (DRAFT, 2026-12-09)

**By** ens-build. The director ruled on 2026-12-09 that this is ONE wrapper revision:
- `ensemble_data.py --reference-free`, covering C-SAMECODE, C-INPUT, `definition` and `input_manifest_sha256`;
- the matching `ens_capture.py` change for (B);
- helpers in `ensemble_common.py`.

The branch starts at #1896's head `9501a300`. limitation-resolver (LR) reviews and co-signs before PR:head. Then
come one read and CI. After it merges, ONE final same-code validation pilot covers every changed class. That pilot
must run at THIS revision's code: C-SAMECODE compares with it, below.

**It authorizes nothing.** No run uses it before its own tests, a read, CI and the director's GO.

## What changes, and what does not

- **Unchanged:** the reproduction mode (C-BIND against a saved reference), its CLI and its controls. The one
  exception is that its run record gains `mode`, `definition` and `wrapper_code_sha256`, so a reference-free run
  can name it as its validation.
  - `--definition` defaults to `135` there.
  - `139` is allowed only with an explicit `--roster`, for C-ANCHOR. The default roster is the 135 release manifest.
- **New:** the reference-free mode, for every member with no saved reference. That is every `139` member, and on
  `135` the stat replicas b51–b2000, the held-out-tune replicas and the coverage toys.

## The inputs a reference-free member takes, all pinned by sha256

| option | what | check |
|---|---|---|
| `--reference-free` | the mode | refuses `--reference`, `--expect-reference-sha256` and `--relocation` |
| `--definition {135,139}` | the truth definition | REQUIRED; written into every meta |
| `--input-manifest F --expect-input-manifest-sha256 H` | `ensemble-inputs/1` | C-INPUT, below; its sha256 is `input_manifest_sha256` |
| `--validation DONE --expect-validation-sha256 H` | the done marker of the class's PASSING `135` validation | C-SAMECODE, below |
| `--roster F --expect-roster-sha256 H` | `ensemble-roster/1`, frozen before the array | REQUIRED, with no default |

### `ensemble-inputs/1` (C-INPUT)

    {"schema": "ensemble-inputs/1", "definition": "139",
     "inputs": [{"name": "<path suffix>", "sha256": "<64 hex>", "receipt": "<repo path or null>"}, ...]}

- **The manifest's `definition` is the run's.** Names are unique.
- **Every file the member reads must match exactly ONE entry.** A file matches an entry when its path ends with the
  entry's `name`, compared component by component, and its sha256 equals the entry's. "Every file" means the signal
  and background dumps, the E_avail ratio, the bank CV, the universe weights and the flux file: the `reads` the
  reproduction mode pins from its reference.
  - A file that matches no entry is a STOP.
  - So is a file that matches two entries, or one whose digest differs.
- **On `139`, every matched entry needs a `receipt`.** The receipt must be a file tracked in the wrapper checkout
  (`git ls-files --error-unmatch`) whose bytes contain the entry's sha256. A missing or unsupported receipt holds
  the class (declaration, C-INPUT). On `135`, `receipt` may be null: the pins are §2's.
- **After the writer runs,** the product's own `input_npz_sha256` and `bkg_dump_sha256` must equal the two pins.

### `ensemble-roster/1` (the frozen roster of new members)

A TSV whose first line is `# ensemble-roster/1`, with the columns `definition class writer stem task_argv_sha256`.
- **The member is the ONE row that matches** this run's definition, writer, product stem and the sha256 of its
  `--argv-json` bytes. So the seed and every argument are frozen before the array, and C-REPEAT reruns the same
  argv.
- **The class must be one of the writer's data classes.**
- **On `135`, the stem must NOT be in the 135 release manifest** (C-NOREF). A member with a saved reference runs
  C-BIND, never this mode.

### C-SAMECODE

The validation is one PASSING `135` reproduction-mode member of the same class and writer. Before the writer is
imported, the wrapper:
1. hashes the validation's done marker against `--expect-validation-sha256`;
2. requires `ensemble-data/1` with verdict PASS;
3. requires `SHA256SUMS` to hash to the marker's digest and to list exactly its products;
4. hashes `run.json` against its listed digest.

The validation's `run.json` must then have:
- `verdict` PASS, `mode` `reproduction` and a passing `controls["C-BIND"]`;
- `definition` `135`, the same `writer`, and the member's class in its `data_classes`;
- `wrapper_code_sha256` equal to this wrapper's `wrapper_code_digests()`, which holds `ensemble_data.py` and
  `ensemble_common.py`.

**Any other sha is refused.** The producer code set is the validation's `code` record, by basename. Each of those
files is pinned in `--producer-repo` exactly as the reproduction mode pins a reference's set, and C-PINS checks the
module origins. After the writer runs, every `.py` entry of the product's own `code_sha256` must equal that set.

A validation written before this revision has no `wrapper_code_sha256`, so it is refused. That is intended: the
final same-code validation pilot runs at this revision.

### What replaces C-BIND

- **C-CAPTURE:** the captured unfold's `xs` equals the product's `xsec_flat` bit for bit, with the same shape. This
  is the capture half of `check_binding`; C-BIND compared it in the same record.
- C-SAMECODE (b) and C-INPUT (b), on the product's meta, as above.
- Every other control is unchanged: C-FRESH, C-F, C-FILE, C-SELF, C-FLOW, C-KEY, C-ROW, C-UNION (a) and (b), C-IDX,
  C-LINK, C-READBACK and C-PINS. C-REPEAT is a separate job, compared by the class verifier.

### Metas

- Every column and side file carries `definition`.
- In this mode they also carry `input_manifest_sha256` (declaration §0.1). The reproduction mode writes none.
- The kinematics table does not carry it: one table exists per input digest, and C-ROW binds it by
  `input_npz_sha256`, `table_sha256` and `definition`.
- `run.json` adds `mode`, `definition`, `input_manifest_sha256`, `validation` {`done`, `sha256`},
  `wrapper_code_sha256` and the roster row.

## (B): `ens_capture.py`

LR owns the four (B) wrappers. This revision changes `ens_capture.py` only. The wrappers' call sites are LR's,
or tier3-design's for `ll5d_b`. They are listed under "Asked of LR".

- **`split_run_args`** accepts `--reference-free` with `--input-manifest`, `--expect-input-manifest-sha256`,
  `--validation`, `--expect-validation-sha256`.
  - In that mode it refuses `--code-reference`.
  - Reproduction runs parse exactly as now.
- **`RunMode`**, built from those options, does three things:
  - `guard()`: in reproduction, `guard_or_refuse` as now; reference-free, `samecode_guard`;
  - `check_inputs({path: role})`: C-INPUT as in (A), with the same `ensemble-inputs/1` matcher from
    `ensemble_common`;
  - `side_meta_extra()`: `{"input_manifest_sha256": …}` in reference-free mode, else `{}`.
- **`code_guard` records each row's `files`** (key → sha256), so a validation's run record names the producer set
  that `samecode_guard` compares.
- **`samecode_guard(validation, deploy_root, code_sha256)`:**
  1. the validation's `ensemble-capture/1` done marker, `SHA256SUMS` and run record are hashed in a chain, as in
     (A);
  2. the validation's run record must have `verdict` PASS, `mode` `reproduction`, definition `135`, the same writer,
     and `code_sha256` equal to this run's `code_digests(extra)`;
  3. its `code_guard` must have passed, with ONE producer set across its rows;
  4. that set must equal this deploy's tracked files, through the same `_tracked_by_basename` lookup that
     `code_guard` uses.
- **`complete(…, written=…)` re-hashes against the run record** (the director's binding requirement). For every
  expected product, ONE `written` record must name it.
  - The product's bytes on disk must hash to that record's `product_sha256`.
  - The side file's bytes must hash to its `side_sha256`.
  - A side file or product altered after its record FAILS the row.
  - When `written` is not given, every row fails. It fails closed.
- **`finish_run(where, rec_name, record, ok)`** writes, in order:
  1. the run record with `verdict` and `mode`;
  2. `SHA256SUMS` over the products, their side files and the run record;
  3. the done marker `ensemble_capture.done`: `{"schema": "ensemble-capture/1", "verdict", "products",
     "sha256sums_sha256", "run_record": <relpath>}`.
  The wrappers then stop writing their record themselves.

### (B) after LR's review of `dbe51621` (2026-12-09)

LR's review returned 2 BLOCKERs, 1 MAJOR and 3 minors. The director ruled on the MAJOR. Changes in `ens_capture.py`,
`ens_ll5d_b.py` and `tests/test_ens_capture_refree.py`:

- **The roster binds the argv with `--out` as a token (LR's blocker 1).** C-REPEAT runs a member's argv a second
  time at a NEW `--out`, because every wrapper refuses an existing one. So `task_argv_sha256` hashes
  `roster_argv(writer argv)`: the ONE `--out` value (`--out V` or `--out=V`) becomes `<OUT>`.
  - No `--out`, or two, is a refusal.
  - The product name is bound by the row's `stem`. The real `--out` stays in the run record's `writer_argv`.
  - Any other changed token (a seed, an input path) still misses the row.
- **`--prep` is a directory input of `ll5d_b` (LR's blocker 2).** It is F1's prep directory (`fd_1b_toys.py:466`).
  - A failed read in `check_inputs` (an `OSError`) is now `Refused`, so the wrapper prints its STOP line instead of
    a traceback.
  - A file input that is not a regular file is refused before it is opened.
- **C-INPUT on a directory: the array's first-step census (the director's ruling on LR's MAJOR).** The old check
  re-hashed every file under every directory input in every member. For `ll5d_b`'s bank and bank_detector that is
  701 files and 71.6 GB per member, about 279 TB over the 3,900 new A2 members. Now:
  - **First step, once per array:** `ens_capture.py census --definition D --input-manifest F
    --expect-input-manifest-sha256 H --dir ROLE=PATH... --out F` (`dir_census`).
    - Every file under each directory is hashed in full against its ONE manifest entry.
    - The directory's file set must equal the manifest's entries for it. Those are the entries whose `name` begins
      with the directory's last k components (k ≥ 1) and continues below it.
    - Each file's lstat is taken before and after its hash and must not change.
    - It writes `ensemble-dir-census/1` exclusively: the definition, the `input_manifest_sha256`, the node and job,
      and per directory its path, role and per file `name`, `sha256`, `size`, `mtime_ns` and `ino`.
  - **Per member (`--dir-census F --expect-dir-census-sha256 H`, required when the writer reads a directory):**
    - the census must be the pinned bytes, PASS, of this definition and this input manifest, with ONE record of this
      path and role;
    - the directory's file set must equal the census's and the manifest's (no extra, no missing file);
    - each file's lstat (`size`, `mtime_ns`, `ino`) must equal the census's;
    - each census pin must equal the manifest's;
    - on `139`, the receipts are checked as for files.
    - Any difference STOPs before the writer runs. Nothing under the directory is opened.
  - **Driver note (LR, 2026-12-09):** the census matches each directory by its `os.path.abspath` string. A driver
    passes the SAME literal path to `census --dir` and to the member's writer argv, never `resolve()` or `realpath`
    on one side only. A different spelling of the same directory finds no census record, and the member STOPs.
  - The run record's `input_check` names the census by path and sha256. So do `dir_census` and `inputs`, which hold
    every pinned file, the directory files included.
- **Classes (LR's minor 1).** `B_CLASSES` lists each writer's data classes, as the release manifest names them (the
  class verifier's `KIND`):
  - `s5n_pseudo` and `s5p_nullexp`: `closure and coverage (F0, 8,545)`;
  - `pvl_unfold`: that class and `model spread`;
  - `ll5d_b`: `LL5D null roles`, `LL5D toys` and `LL5D extras`.
  - The roster's class (reference-free) and `--class` (reproduction) must be one of them.
- **`expect_recorded`** refuses a field whose path `check_inputs` did not pin (LR's minor 3). It is `Refused`, not
  `KeyError`.

## The re-hash requirement, everywhere (the director, 2026-12-09)

A file changed after the record that names it must FAIL:
- **(A)**, before the verdict: the column and side file are re-hashed after their rename into the published
  directories, and the product before. A mismatch is a FAIL.
- **(B)**: `complete()`, as above.
- **The class verifier** (`class-verifier-20261209`, 5bfb46e3) re-hashes the done marker, the product, the side file
  and the column against the manifest row, and the run record against the done marker. Its test
  `test_files_altered_after_their_record_fail` alters a side file after its record.

## After codex-school read 1 (`read-codex-school-1/`, at `90bbe365`: NOT READY)

One fix commit, drafted by ens-build for both owners (LR, 2026-12-09: one writer, one fix sha, LR co-signs the
whole delta). Each finding, its fix and its test:

- **B1 — C-NOREF took a caller's TSV.** `--saved-manifest` is gone. (B) reads the pinned 135 release manifest
  (`release-finegrid-20261207/RELEASE-MANIFEST.tsv`, sha `c4b08f33…`, content `fine-grid unfold`), the file (A)
  uses. Every expected product must be named `<stem>.npz`, so `foo` and `foo.npz` cannot share a row. Tests:
  `test_c_noref_on_135`, `test_products_must_be_named_stem_npz`.
- **B2a — a validation PASS never showed it reproduced a saved product.** (B) now also takes the validation's
  rerun-check, `--validation-rerun F --expect-validation-rerun-sha256 H`, in LR's format `ensemble-rerun/1`.
  `samecode_guard` requires:
  - the pinned bytes, `pass` true and `member_set` with no missing or extra member;
  - rows that are exactly the validation's products (its `side_files` and its `complete` rows), each passing;
  - each row's `remade_sha256` equal to the validation record's `product_sha256`;
  - each row's `saved_sha256` equal to the release manifest's digest for that product.

  `rerun_check` now records `remade_sha256`. `ens_ll5d_b.rerun_check_dir` gains `member_set`, as the other
  three have. Tests: `test_the_validations_rerun_check_binds_its_own_products` (11 refusals);
  `test_member_set_missing_extra_and_both` in `test_ens_ll5d_b.py`.
- **B2b — producer modules were imported before the guard, and an untracked shadow could pass.** Each wrapper's
  `main` runs `RunMode`, then `preflight` (which calls `mode.guard` with `run()`'s own arguments), then
  `load_modules(pinned=…)`, then `run`. `run()`'s own guard call returns the cached result; another invocation is
  refused. `check_module_origins` requires each loaded producer module to be a tracked file at its tracked blob
  (`git ls-files -s`). Where the guard pinned its basename, the file must also match that sha256. Tests:
  `test_the_main_runs_the_guard_before_the_modules_and_pins_them`, `test_an_untracked_or_changed_producer_module_stops`
  (an untracked same-name module in `pv-ladder`), `test_the_guard_runs_once_for_one_invocation`.
- **B3 — the census path was lexical, and the walk swallowed errors.**
  - A directory input whose spelling has a `.` or `..` component is refused, at the first step and per member.
  - The census records each directory's realpath. A member whose directory now resolves elsewhere STOPs, which
    catches a retargeted ancestor link.
  - The lstat key adds `dev`.
  - `os.walk` takes `onerror`, so a scan failure STOPs.
  - One manifest entry cannot pin files under two census directories.

  A realpath==abspath rule was tried and dropped: it refuses benign symlinked ancestors such as macOS `/var`, and
  possibly CFS paths. Tests: `test_census_a_dotdot_spelling_or_a_retargeted_link_stops`,
  `test_census_a_subtree_that_cannot_be_listed_stops`, `test_census_one_entry_under_two_directories_is_refused`.
- **B4 — the receipt pathspec, and a ratio read twice.**
  - `check_receipts` runs `git --literal-pathspecs ls-files -z --error-unmatch`, and requires the listed path to be
    the receipt itself.
  - A ratio is lstat-checked as a regular file (a FIFO is refused without blocking), then read ONCE. Those bytes are
    pin-checked and then parsed for their rho.

  Tests: `test_a_receipt_is_a_literal_path_never_a_glob`, `test_a_fifo_ratio_is_refused_before_it_is_read`,
  `test_a_ratio_is_pinned_then_parsed_from_one_read`.
- **M5 — (A)'s code set came from metadata.** The member's executed set, by basename, must equal the validation
  record's `code`, the set it ran. So a Flux member needs a Flux validation. Every code file must be the producer
  checkout's tracked blob (`ensemble_common.check_tracked`). `data_classes` must be a list containing the class,
  never a matching substring. Tests: `test_a_member_runs_the_code_set_the_validation_executed`,
  `test_check_tracked_refuses_an_untracked_or_changed_file`, plus a string-class case in the C-SAMECODE table.
- **M6 — an extra product beside a PASS.**
  - (B): `complete()` FAILs a run with a `written` record that the invocation does not expect
    (`unexpected_products`). An unreadable product or side file FAILs its row and never raises.
  - (A): the writer's directory must hold only its one product (else C-FRESH STOP). C-REHASH also FAILs on any file
    beside the published set (`extra`).

  Tests: `test_an_extra_written_product_or_an_unreadable_one_fails_complete`, `test_a_second_product_from_the_writer_stops`,
  `test_a_file_appearing_beside_the_published_outputs_fails_c_rehash`. The (A) tamper test now covers the column
  as well as the side file (Q5).
- **M7 — errors escaped the STOP line.** In each wrapper's `main`, `ens_capture.STOP_ERRORS` (`Refused`, `OSError`,
  `ValueError`, `TypeError`, `AttributeError`, `KeyError`; never `BaseException`) covers the whole run path,
  including `ll5d_b`'s `--stat-reference-argv` read. Each prints one STOP line, `"refused": "<Type>: <msg>"`, and
  returns `RC_STOP`. `RunMode.guard` and `check_inputs` turn the same errors into `Refused`. A validation code-guard
  without row objects is refused. Test: `test_each_wrapper_main_stops_on_a_failed_read_before_any_producer_import`.
- **Q1 and Q2 items.**
  - The census options are refused on a job that reads no directory.
  - In the reference-free mode, a writer argv must name its signal and background.
  - `roster_argv` refuses argparse abbreviations of `--out` (`--o`, `--ou`) and any `--out` before an `s5n_pseudo`
    candidate's `--`.

  Tests: `test_census_options_without_a_directory_input_are_refused`,
  `test_the_reference_free_mode_needs_the_signal_and_background_named`,
  `test_roster_argv_refuses_an_abbreviated_or_a_candidate_out`.
- **Q5.** `test_pvl_a_validation_of_the_writers_other_class_stops` uses two classes that are both valid for
  `pvl_unfold`, so it reaches the validation-class comparison itself.

**Residuals, accepted and recorded, not fixed:**
- The director's lstat design does not catch a same-size, same-inode in-place rewrite with a restored `mtime_ns`,
  or a change after a member's last lstat (Q3).
- (A)'s post-write product comparison checks the two dump digests the design names. The ratio and universe-weight
  reads are pinned before the run and re-hashed at C-PINS, not compared in product metadata (Q4).
- (A)'s `run.json` is hashed at publication, after the verdict (Q4).

**Mutants of the read-1 fixes** (`mutants-read1/`, run 2 at `e804cb12`): 3 BASELINE entries PASS, 34 of 36 killed,
2 survive:
- `B4-receipt-glob` (the receipt is no longer passed to git as a literal pathspec): the listed-path check
  (`listed[:1] == [receipt]`) refuses the same glob, so the receipt test still passes. With both removed
  (`B4-receipt-glob-both`) the mutant is killed. Two guards, each sufficient: kept as defence in depth.
- `B4-ratio-parse-before-pin` (the ratio parsed before its pin check, from the same single read): EQUIVALENT. The
  parse has no side effect, and a pin mismatch still refuses before any use.
- Not run: a FIFO mutant, which would hang the runner rather than fail it. The FIFO test covers the lstat S_ISREG
  check directly.
Run 1 (`mutants-refree-run1-invalid-A.txt`) is kept only as the record of why run 2 was made: its copy lacked
2d-unfolding, the docs inputs and a git repo, so its (A) kills were not valid.

## Asked of LR (co-sign)

1. The (B) interface above: `RunMode`, `complete(written=)`, `finish_run` and the run-record fields.
2. The wrappers' call sites, in LR's three wrappers (and `ll5d_b` via tier3-design):
   - pass `written=c.written` to `complete`;
   - call `mode.check_inputs` with the writer's input paths;
   - pass `mode.side_meta_extra()` to `UnionCapture`;
   - end with `finish_run`.
   That is about six lines per wrapper. Each wrapper's sha is in the m5–m7 side files' `code_digests`, so the
   final validation pilot covers it.
3. The inputs each (B) writer reads, for `check_inputs`.

## Tests (planned)

- **(A):**
  - a reference-free member PASSES on fixtures;
  - every refusal STOPs before the writer runs: a wrong definition, a bad manifest, a read with no entry, two
    entries for one read, a `139` entry with no receipt, a validation at another wrapper sha, another writer or
    class, a FAIL validation, a stem in the 135 release manifest, an argv not in the roster, a repeated roster row;
  - the metas carry `input_manifest_sha256` exactly in this mode;
  - a product whose `code_sha256` or input digests differ FAILS;
  - a side file altered after its record FAILS.
- **(B):**
  - `complete` re-hash (a side file altered after its record; a product altered after its record);
  - `samecode_guard`, through its refusals;
  - `finish_run`'s marker against the class verifier.
- A mutant run on a copy, `--jobs 1`, nice 19.

## After codex-school read 2, the delta read (`read-codex-school-2/`, at `aab946e7`: NOT READY)

The director's rule (2026-12-09): each BLOCKER is fixed with the reader's own reproduction as a test that must STOP,
plus a killed mutant, and the fix binds on that with no third read. Fixes at `ef599627`.

**BLOCKER 1, C-NOREF by spelling.** `--tag ./foo` on `s5p_nullexp` named `./foo_s1.npz`, which missed the release
entry `foo_s1.npz`. Every product must now be a plain `<stem>.npz` file name (`check_product_names`), in both modes,
before anything else in the guard. Test: `test_delta_b1_a_tag_spelled_with_a_directory_stops` (through
`ens_s5p_nullexp.preflight`, in both modes). Mutants: D-B1-names-off, D-B1-check-not-called.

**BLOCKER 2, B2a partial.** `validation_rerun` now requires:
- the marker's product map (what SHA256SUMS lists) to equal the run record's `side_files`, names and digests;
- `complete()` to have passed, every row;
- no product recorded twice, in `side_files` or in `complete.rows`;
- every digest a full sha256, so `None == None` is no match;
- each product to be a product of the validation's class in the release manifest;
- every rerun row to carry its comparator record (`a3`) with no `pins_pair`. A relocation is accepted on the
  caller's word in `ens_ll5d_b rerun-check` (MAJOR), and no relocation receipt binds it yet. So a validation that
  needed one cannot satisfy C-SAMECODE until such a receipt is bound.

`samecode_guard` also requires the validation's code-guard references to be exactly the products its rerun-check
compared. A validation's `--code-reference` files are therefore the saved products it reproduces.

Test: `test_delta_b2_the_validations_parts_must_agree`. It covers the reader's case (marker and SHA256SUMS at digest
A, run record and PASS rerun-check at B) and each part above. Mutants: D-B2-*.

**BLOCKER 3, B2b partial.** `producer_first` now scans the producer tree BEFORE any import (`producer_tree_scan`):
- the checkout is its own git top level;
- no producer directory is a symlink or resolves outside it;
- no subdirectory is a symlinked directory;
- every importable file at any depth (`.py`, `.pyc` outside `__pycache__`, extension modules) is a regular file,
  git-tracked at its blob.

Two further guards: a producer-named module already loaded from another file refuses, and `sys.pycache_prefix` is a
fresh private directory, so no bytecode is read from the checkout's `__pycache__`. After the writer, `origins_after`
runs the scan again. It also requires every producer-named or producer-located module (packages included) to come
from a producer directory, tracked and pinned, in THE producer checkout (never one found by walking up from the
file). Tests: `test_delta_b3_*` in `test_code_guard.py`, covering an untracked lazy shadow, a changed module, a
package's untracked submodule, a sourceless `.pyc`, a symlinked subdirectory, a symlinked or foreign producer dir and
a file added during the writer. Mutants: D-B3-*.

**BLOCKER 4, the unbound reproduction route (pre-existing).** This follows the director's ruling (2026-12-09).
Reproduction mode with no `--code-reference` refuses. Reproduction on 139 refuses even with references, because no
saved 139 product exists to bind it. Test: `test_delta_b4_a_reproduction_with_no_binding_stops_before_the_writer`.
It drives a real wrapper on 139 and on 135 with no reference, and on 139 with one; the writer never runs. Mutants:
D-B4-*.

**Kept, by the director's ruling (2026-12-09):** a 135 reproduction of a product with no saved reference still runs.
It is bound by C-SAMECODE (the code guard of the references given) and by the C-INPUT pins, so it is not B4's
unbound case. The named use is A2's `ll5d_b` stat replicas 51–2000.

**139 pvl members (ruled, LR's #1902):** the final pilot adds m7b (`closure_nuwro`, class `model spread`) and m7g
(`genie_mec` data, class `model spread`). One class per validation; `samecode_guard` is unchanged
(`final-members.json` in #1902).

**MAJORs fixed** (those touching C-SAMECODE, C-NOREF or C-INPUT may not stay residual: the director, 2026-12-09):
- `complete()` fails an npz the writer wrote itself, any new one beside its products that it does not expect. Each
  wrapper lists the out directory before the writer (`npz_listing`).
- A malformed product or side meta (not JSON, or not an object) fails its row and never raises.
- `RunMode.recheck_inputs` re-hashes every input C-INPUT pinned after the writer. A swap between the preflight and
  the writer's own open fails the run (`inputs_after` in each wrapper's verdict).
- `ll5d_b`'s stat checks never reopen a product `complete()` failed.
- `STOP_ERRORS` adds `ImportError`, `zipfile.BadZipFile` and `RecursionError`.

Cost (LR, 2026-12-09): `recheck_inputs` reads and sha256-hashes every input C-INPUT matched one more time after the writer, the 5D input npz included, and re-runs each census walk. So each run pays one extra full read of its inputs. That has not been measured at production sizes; the final pilot's run records will give the wall time. <!-- absence-ok: a statement about when this lane's own cost gets measured, not a claim that a result is absent -->

Tests: `test_delta_majors_direct_extra_npz_bad_meta_and_inputs_after_the_writer` and
`test_delta_an_input_swapped_while_the_writer_runs_fails_the_run`. Mutants: D-M6-*, D-M4-*.

**(A), the director's ruling on Codex A TASK-6.** The side and C-UNION (b) are built from the stored column read
back from disk, promoted to float64, never from the pre-cast weights. Test: `test_the_side_is_built_from_the_stored_column`.
It uses float32 weights the cast rounds within C-F's tolerances, and a spy requires the side's weights to be the
on-disk column bit for bit. Mutant: D-A-side-precast.

**Test suites.** The capture-only suites (`test_ens_s5n_pseudo`, `test_ens_s5p_nullexp_pvl`, `test_ens_ll5d_b`) run
reproduction mode with no reference. They now stub `guard_or_refuse` at module level. The binding itself is tested
in `test_code_guard.py` and `test_ens_capture_refree.py`. `test_code_guard.py`'s `split_run_args` expectation had
been failing since `e804cb12`, because that file was not in the earlier test list. It is fixed, and the list now
includes it.

**Residuals, accepted and recorded, not fixed (none touches C-SAMECODE, C-NOREF or C-INPUT):**
- An argparse `SystemExit(2)` from a missing writer option during preflight ends the process with rc 2 and argparse's
  usage line, not the one STOP line. No writer runs. `SystemExit` propagates by LR's M7 rule.
- A publication failure after the run record is written can leave a PASS run record with no done marker. Every
  consumer requires the marker (`done_chain`), so such an attempt is not done.
- Modules outside the producer tree (the environment's packages) are outside C-SAMECODE's scope, as before.
- (A)'s late extra at the attempt root, or a symlink to a directory in the writer's directory, escapes (A)'s final
  inventory (C-REHASH, not C-INPUT). (A)'s writer directory is fresh, and C-FRESH refuses a second product.

**Mutants of the delta fixes** (`mutants-delta/`, run at `ef599627`): run 1: 3 baselines pass, 25 of 27 killed (`mutants-delta-run1.txt`). The 2 survivors (D-B3-foreign-root-ok, D-B3-s5n-after-weak) got tests at `c2786226` (`test_delta_b3_a_module_from_a_nested_checkout_is_not_the_producers`, `test_delta_a_file_added_to_the_producer_while_the_writer_runs_fails_the_run`) and were killed there (`mutants-delta-survivors.txt`). All 27 killed.
