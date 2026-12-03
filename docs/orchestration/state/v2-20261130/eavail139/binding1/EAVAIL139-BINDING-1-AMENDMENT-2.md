# EAVAIL139 BINDING 1, AMENDMENT 2 (DRAFT, 2026-12-02): a declared ROOT input's atime may move, recorded; run2

**By** ibu-chi, on the director's route (v) (2026-12-02), for his review and then cov2d's fence on the read list.
**It authorizes nothing.** The re-run needs the director's GO, a separate unpiped cert check and a fresh cov2d ack.

**It amends** `EAVAIL139-BINDING-1.md` (`7f62c8c885face428f0548a3f59c9e890593381717c94beeb40aa96cb7f741c3`) and AMENDMENT 1
(`54c55c1b8ab27c3c961bc978d881df02b48483370e44c4eb0be92a72eb4d7f6f`), bound at M `70b63bc6b0864a6f66fcde61ffcfa506032920e3`. Neither record is edited.

## 1. The reason

Job 62433042 (M 70b63bc6, namespace `eav139-b1-run1`) ended `FAILED 11:0` after 5 min 42 s. Its STOP, verbatim (the
bound fetch, receipts PR #1658):

> [STOP] A1: stdout's atime_changed is ['/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC.root'], not []

- **cov2d's verdict: NO EXPOSURE.** The file is neither among the 36 protected paths nor named by the 297 atime files.
  It had no pristine atime baseline. The two protected inputs the job read show atime before == after, through an
  O_NOATIME fd. The director closed the candidate incident.
- **The cause is a design gap, not a protected read.** The patch tool opens each omnifile with `ROOT.TFile.Open` by
  path, which has no O_NOATIME (`eavail139_patch.py:713`). It reports that read's atime without guarding it (`:100`,
  `:676`). But its `atime_changed` lists every read whose atime moved (`:950`, `:1405`, `:1412`), and the driver
  STOPped on any non-empty list.
- Binding 1 had already declared the three ROOT-opened omnifiles unprotected (`EAVAIL139-BINDING-1.md:66-68`). It never
  said the driver must not STOP on their atime. The harness's stub tool always reported `[]`.

## 2. The rule (the driver, `eavail139_b1_job.py`)

A read whose atime moved is EXEMPT only if ALL of these hold (`exempt_root_read`):
- `atime_changed` is exactly `true`;
- its path is EXACTLY one of the config's `root_unprotected_inputs`. These are binding 1's three declared omnifiles,
  `…/nd-unfolding/runEventLoopOmniFold_5D_MEFHC.root`, `…_universes_full.root` and `…_universes_full_bkgaware.root`,
  written by `make_config.py`. Matching is by exact string equality: no basename and no prefix;
- the path is neither a protected path nor under a protected directory: for every protected entry q, neither
  `p == q` nor `p.startswith(q.rstrip("/") + "/")` (cov2d, 12-02: tonight's FLUXU incident was a file protected only
  through an ancestor directory). `make_config.py` refuses a declared input by the same test (`protected_clash`);
- its `opener` is exactly the config's `root_opener`, which `make_config.py` parses from `eavail139_patch.py`'s
  `ROOT_OPENER` by AST;
- every GUARDED field (`mtime_ns`, `ctime_ns`, `size`, `ino`, `dev`) is present and equal before and after.

**An exempt move is RECORDED, never dropped.** The step's entry in `steps.json` carries `root_atime_moved` (path,
opener, atime before and after), and the driver prints `[b1] <step>: ROOT input atime moved (recorded; declared
unprotected): …`. The tool's own receipt keeps the read in `reads[]`, unchanged.

**Everything else still STOPs (exit 11):**
- any atime move on a protected path, an O_NOATIME read, or any undeclared path;
- a guarded-field change;
- a receipt whose `atime_changed` isn't exactly its exempt reads, in order;
- stdout whose list isn't the receipt's;
- a non-empty list on a step without a receipt;
- a config without the two new keys (schema `eavail139-b1/2`).

## 3. The namespace

`/pscratch/sd/j/josephrb/eav139-b1-run2` (in `make_config.py` and the connect template). `eav139-b1-run1` is left
untouched as evidence: no cleanup and no reuse.

## 4. The pin-table change, and nothing else

| file | at M | amended |
|---|---|---|
| `eavail139_b1_job.py` | `9a73b85ee6223ecfd1b00ba5cd9884057e4886bb45891811616d685b098fac68` | `a4a8d8ddac4de51900d158dbef3b63b3981e6c323a43c6ca2476690fe46b66c2` |
| `config.json` | `da7ed231b77061957f237e95f4439037108c1f83697bd3f55673d08b242013ea` | `dc7a0f3cf90f14fa7cd97887c6733fff9ccaa1dc4998c57719d61f7a66321747` |
| `make_config.py` | `3b973b4c08fd9f719878a9276b7d8a80076c74dfc91a5b03124f5d9eede97815` | `1700b60b3a17b33b3568790ae45075f81a233c782911dea32fe73d6009029fc4` |
| `eavail139_b1_connect.template.sh` | `c940a132f59aebec023242e45e9e3384010b9d673b57d1407b83ff7c8d27fbd3` | `61481d5d620206e8995dd0cafe75e5f6979d65481ce998ba3d6192a96009d0be` |
| `eavail139_b1_connect.sh` | `6d834f11e9f734c5d8f4376bb5d6c375096be97df8e1bab33b04f86c92257015` | `cdbda35e1a551b018d8024763179597e55509a9045e5fd20424aeae5ccb629ab` |
| `test_eavail139_b1_job.py` | `1872dfcead92803193a122400ea7e9172164724f5dc273ef72957bc1584141d5` | `9c8307a782bb99953ed4de95eea7dd4b011a0a69f7fa437d7f743cbb5945de5e` |
| `mutants_eavail139_b1.py` | `85871ae0741f4f371173ec8c60dcf3af07f549fcead82602ac80e615ed4d7f0f` | `c5f947ec84077474525c2714a61f3ced5cc74173495f637834d49ef9ace98554` |

**Unchanged and re-verified:** `protected-list.txt` `8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79`, `eavail139_b1.sbatch.template`
`7a5e9c04c6df0b4c9b33232d00ed812739427d7141acc3295f8bcaec325738ef`, `fill_connect.py` `89559149eb03a98ca41bd6254fa2543db77a5fc21eb9376294512bf0ba3b660a`, and `nd-unfolding/eavail139_patch.py`
`52a5eda1fe1e54e9f107a9f58736523e288a8082f06dbf548930de3718a5ab4f`. The tool, the steps, the protected reads, the walltime (-t 06:00:00) and the account are as bound. The only
config changes are the namespace, the schema and the two new keys (`receipts/amend2-20261202/make-config-stdout.txt`).

## 5. Evidence (`receipts/amend2-20261202/`)

- **Harness: 72 tests** (was 55). `TestRootAtime` has 13 cases, among them the director's: the ROOT path's atime
  moved, which passes and is recorded. A path under a protected directory STOPs, and a sibling directory stays
  exempt. `TestMakeConfigClash` has 4 cases: under a protected directory, exact, a sibling, and the three bound
  omnifiles against the bound 36.
- **Mutants: 68/68 killed** (61 on the driver, 12 of them new; 7 on the connect, the fill tool and make_config), with a clean control
  and the NameError probe detected. `root-mutant-killers.txt` lists each new mutant's failing tests:

  | mutant | killed by |
  |---|---|
  | `ROOT_EXEMPT_PROTECTED` | the protected-path and under-directory cases |
  | `ROOT_EXEMPT_UNDER_PROTECTED_DIR` | the under-directory case |
  | `ROOT_UNDER_DIR_NO_SLASH` | the sibling-directory case |
  | `MAKE_CONFIG_CLASH_EXACT_ONLY` | `TestMakeConfigClash`'s under-directory case |
  | `MAKE_CONFIG_CLASH_NO_SLASH` | `TestMakeConfigClash`'s sibling case |
  | `ROOT_EXEMPT_BY_BASENAME` | the basename case |
  | `ROOT_EXEMPT_BY_PREFIX` | the prefix case |
  | `ROOT_GUARDED_IGNORED` and `ROOT_GUARDED_DROPS_DEV` | the guarded-field case |
  | `ROOT_OPENER_IGNORED` | the opener case |
  | `ROOT_RECORD_DROPPED` and `ROOT_RECORD_NOT_PRINTED` | the record case |
  | `ROOT_CONFIG_KEYS_UNCHECKED` | the config case |
  | `STDOUT_RECEIPT_MISMATCH_OFF` | the stdout-vs-receipt case |

  Four older mutants were re-pointed to the new code with the same intent: `STDOUT_ATIME_OFF`,
  `RECEIPT_ATIME_LIST_OFF`, `READ_ATIME_TRUE_OK` and `READ_ATIME_NONE_OK`.
- `fill_connect.py check` passes on the refilled connect.

## 6. CANNOT AUTHORIZE

- any connect, or the re-run's window (the director's);
- a read list cov2d hasn't fenced;
- any change to `eav139-b1-run1`.
