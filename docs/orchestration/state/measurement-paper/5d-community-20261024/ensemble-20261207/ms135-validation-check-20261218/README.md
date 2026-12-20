# The independent MS135 validation check (tier3-design, 2026-12-18)

**What it is:** a second, independent verdict on whether the 135 model-spread run can serve as model spread 139's
C-SAMECODE validation. The director asked for it on 2026-12-18. The rule is DIR-RULING-MS139-VALIDATION-1218 (1):
"the 135 MS rows become the C-SAMECODE validations if C-BIND PASS + rerun-check", else STOP.

- **When:** it runs at about 19:00Z on limitation-resolver's committed 135 submit fetch receipt.
- **Agreement:** its VERDICT and LR's `validation()` must agree (E08).
- **What it does not do:** it authorizes no run and touches nothing on NERSC. It opens no npz.

## Independence

**Read:** this was written from LR's spec, without reading LR's checker:
- on `lane/model-spread-139-20261218` @15f1b5ef:
  - `model-spread-139-20261218/README.md`;
  - the module docstring of `make_ms139.py`, which that README names as the specification (taken with
    `ast.get_docstring`);
  - both package commit messages.
- for the record formats:
  - the receipt producer: `../model-spread-b-20261211/fetch_ms.sh` (its RERUN-CHECK, `show` and MANIFEST parts);
  - the consumer on main: `ens_capture.samecode_guard`, `validation_rerun`, `finish_run`, `rerun_check`;
    `ens_pvl_unfold.rerun_check_dir`; `ensemble_common.done_chain` and `check_rerun`;
  - ENSEMBLE-DECLARATION.md §5 C-BIND.

**Not read:** `make_ms139.py`'s code (its `validation()` included) and `test_ms139.py`.

## Usage

    python3 -I -B check_ms135_validation.py --receipt <committed 135 submit fetch receipt dir> [--repo <checkout>]
    python3 -I -B test_check_ms135_validation.py

The receipt directory is the one `connect_ms.sh` writes (`s.out`, `s-rc.txt`).

**What it reads from the checkout:**
- the 135 class table `../model-spread-b-20261211/tables/model-spread.json`;
- the pinned 135 release manifest (`c4b08f33…`, `ens_capture.RELEASE_SHA`);
- the six wrapper files that `code_digests` records (the director's MS139 freeze list).

**Run it at the 139 launch's M.** Under the freeze, those six files are the 139 run's.

**Exit codes:** rc 0 VERDICT PASS, 1 VERDICT FAIL, 2 refused (an unreadable input, or a pin that does not hold).

## Criteria

One PASS or FAIL line per criterion is printed for each validation attempt: `ms_genie_mec` (data) and
`ms_closure_nuwro` (closure).

| criterion | what passes |
|---|---|
| R-FETCH | The rc file is 0, `s.out` ends `end=… rc=0`, there is no FETCH-ERROR line, and the file parses whole. |
| R-MANIFEST | Exactly one done marker, SHA256SUMS and run record (one stem), plus the product, `rerun/<UTC>/<a>.json` and `rerun/<UTC>/<a>.manifest`, where `<UTC>` is the stamp of the fetch's one `== RERUN-CHECK <UTC>` header. |
| R-RUNFILE | The run record's FILE bytes hash to its header digest, and that digest is its MANIFEST row. |
| R-RUN | `ensemble-run/1`, verdict PASS, reproduction, DEF 135, writer `pvl_unfold`, the role, class `model spread`, complete 1/1 for exactly the product, refused null, writer rc 0. The record's job equals the fetch's main job. |
| R-ARGV | The writer argv is the 135 table's, with `--out` = PW/main/<a>/<product>. |
| R-CODE | `code_sha256` is exactly the six files' digests at the checkout. The code guard passed with ONE producer file set, read from exactly the product. |
| R-PRODUCT | The one side row is the product, at its MANIFEST digest. |
| R-RERUNFILE | The rerun JSON and manifest FILE sections match their MANIFEST rows. The manifest is exactly `<product>\t<table reference>`. The fetch printed `rerun <a> rc=0` exactly once. |
| C-BIND | A PASS `ensemble-rerun/1` of exactly the product: member set empty; arrays, members and meta equal (meta minus PER_RUN); `ratio_file` path_content PASS at the table's ratio digest; a3 empty. remade = the product's digest. saved = the table reference = the release manifest's digest. The product is in class `model spread`. |
| C-BIND-CLASS (once) | **DIR-RULING-MS135-CBIND-SCOPE-1218 put this in the verdict.** Every row the committed 135 table lists has a PASS rerun of its product against its table reference. The expected count and the table line of each `"attempt"` are printed (6: lines 4, 80, 156, 232, 308 and 385 at this commit). A row the run did not produce FAILs it. |

`VERDICT PASS` needs both validations and C-BIND-CLASS.

## Tests

`test_check_ms135_validation.py` has 47 tests: OK at the commit. `tests.txt` holds their output.

**Planted receipts:**
- They are built in a temporary directory from this checkout's REAL table, release manifest and wrapper digests. Only
  the fetch output is synthetic.
- One PASS plant passes every criterion.
- 37 FAIL plants each change one thing and assert the criterion it must trip, `VERDICT FAIL`, and rc 1.

**Real format:** final-members' committed production fetch `fetch-20261211T094714Z`:
- It parses whole.
- All 18 FILE sections hash to their headers and to their MANIFEST rows. Both counts are measured independently of
  the parser.
- Its m7g and m7b ran ms_genie_mec's and ms_closure_nuwro's argv. They pass R-MANIFEST, R-RUNFILE, R-RUN, R-ARGV and
  R-PRODUCT, and FAIL only R-CODE on `ens_capture.py`. That old ens_capture digest is the finding behind the ruling.

**Hand mutant spot-checks:** dev-scale, in a scratch copy made with `git archive` and never in the live tree.
- 9 mutants: 7 killed at first.
- Two survivors were fixed:
  - the fetch's main-job comparison: a plant was added;
  - saved = the release digest: the real table and release always agree, so a direct `cbind` test was added.
- Both are now killed.
- One term (`== made` in C-BIND-CLASS) was removed as redundant: a row the run did not produce has no main-pass
  product, so it already fails the count.
- A full mutant campaign has not been run; it needs an ops slot. <!-- absence-ok: states a campaign is pending, not an absence claim about records -->

## Also here

`seeds135-read-checklist.md` is tier3's pre-written checklist for the seeds135 read (DIR-RULING-SEEDS135-RUN-1218),
taken from `../arrays-a-20261210/README.md:40-47`.

## Layout fix (2026-12-19, DIR-RULING-MS135-E08-LAYOUT-1219)

On the first real 135 receipt (`model-spread-b-20261211/receipts/fetch-20261219T233328Z`, commit 87d1e9aa), every
FAIL was this checker's layout assumption, not a missing binding. The checker expected `rerun/<a>.*`. Since
4449537dc, the producer (`fetch_ms.sh`) writes a NEW `rerun/<UTC>/` on every fetch, prints `== RERUN-CHECK <UTC>`
before it, prints `rerun <a> rc=<r>` per attempt, and writes the manifest line `<product>\t<sha256>` with the class
table's reference digest.

The checker now:
- reads only the directory the fetch's ONE stamped header names, never the latest one in the MANIFEST. A missing or
  unstamped header, or two headers, fails. Since 2026-12-20 (D02, ops #2406) a stamp must also be a real UTC time:
  `utc_stamp_ok` adds a strict datetime parse, so `20260230T190030Z`, hour 24 or second 60 fail;
- also requires `rerun <a> rc=0`;
- keeps C-BIND whole: the manifest is the table row's reference, `saved` is the table reference and the release
  digest, and `remade` is the product's MANIFEST digest.

New tests:
- the stamped layout PASS; the old flat layout FAIL;
- a stale earlier directory does not stand in for a missing row file; a later stray directory is not read;
- an rc 9 line; a missing rc line; a wrong reference sha;
- on the REAL receipt: PASS, plus three mutants that FAIL (wrong reference sha, wrong remade sha, missing row file).

The new tests fail 12 times against the previous checker. Verdict record: `e08-verdict-20261219.txt`.
