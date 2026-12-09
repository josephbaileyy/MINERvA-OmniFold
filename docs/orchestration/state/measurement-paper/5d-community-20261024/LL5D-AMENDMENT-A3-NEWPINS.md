# AMENDMENT A3: LL5D reruns read staged copies under new pins (DRAFT rev 4.3, 2026-12-09)

**By** the five-observable lane (tier3-design), at the director's ruling of 2026-12-07 (about 23:25Z), recorded in
`ensemble-20261207/ENSEMBLE-DECLARATION.md` §1 and §10 (revision 4.1, `ebb37a1a`, PR #1842, whose §1 also asks for the
new sf1 manifest): LL5D's input route is (i), new pins on staged copies, bound as a tier3-design amendment. For the director's binding. **DRAFT: the staging step, the generator and the relocation check have run (§4.1); no
unfold has run.** Every line cited is at main `96071ad3`, and the cited code files are unchanged at `6ed069ba`. Rev 1 (06999ecd) was read by codex-school (gpt-6.2-sol): REVISE,
with 2 BLOCKER, 6 MAJOR and 1 MINOR findings. Rev 2 makes every fix (§11). Rev 2 (1f6c71b5) was read by agy
(gemini-4-hydrogen-high): REVISE, with 3 MAJOR and 3 MINOR findings. Rev 3 makes every fix (§11), with the director's
ruling of 2026-12-08 that one list of per-run fields is bound in the pin manifest. Rev 3 (96d30ff4) was read by agy
(gemini-4-hydrogen-high): REVISE, with 2 MAJOR and 3 MINOR findings. Rev 4 makes every fix, and takes
limitation-resolver's check of rev 3 against `make_new_pins.py` and the staging package (§11). Rev 4 (504a88ea) was read
by agy: ACCEPT WITH MINOR; rev 4.1 makes its two minor fixes on A3's side (§11). **Rev 4.2** (2026-12-09) binds the
records that now exist on main: the staging receipt, the generator's run and its three outputs, and a committed
relocation check with its PASS verdict on those records (§4.1). It also adds one rule, the source of C-RERUN's
relocation verdict (§6), and states §9's status. Its delta read (codex-school) gave REVISE, with 0 BLOCKER, 6 MAJOR
and 2 MINOR findings. **Rev 4.3** makes the one fix commit, and `a3-relocation-20261209/DISPOSITIONS-rev42-delta.md`
maps each finding (§11).

**Terms.**
- **LL5D:** the bound held-out coverage study of the 16-cell result (`LL5D-DECLARATION.md`). `ll5d_b.py` is its
  writer (BINDING 3). In the ENSEMBLE campaign its 1,662 saved products are rerun, and A2 adds stat ids 51-2,000.
- **The bank:** `bank_sweep_5d_bkgaware`, the directory of per-universe event-weight files. **The detector dump:**
  `s5p-20260926/bank_detector`, the detector-band weight files. Both are among cov2d's 36 protected paths.
- **The pins:** `fd/receipts-1b/stage2/pins.json` (sha256 `5adcd576…`), the record of every weight file's sha256, size
  and modification time (`mtime_ns`). **The sf1 manifest:** `2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt`
  (sha256 `3a50f502…`), a list of sha256s by absolute path.
- **Staged copy:** a byte copy of an input at a fresh path, made by a fenced step, never the protected original.
- **The deploy checkout:** the repository checkout the reruns import the writer from.
- **C-RERUN:** ENSEMBLE §5's rule that a rerun reproduces its saved product: arrays bitwise, meta equal apart from the
  per-run fields.
- **A2:** `LL5D-AMENDMENT-A2-STAT2000.md`, which lifts `ll5d_b`'s statistical-replica limit to 2,000 per held-out tune.
- **Protected paths:** the 36 paths cov2d's fence freezes against any write or plain read, so that a running blinded
  study's inputs and their access times stay as they were. The bound inventory lists them.
- **Access time and `O_NOATIME`:** a plain read updates a file's access time. Scratch purges use access times, and the
  writer treats a moved access time as a deviation (exit code 8). The writer opens its inputs with the `O_NOATIME` flag,
  which reads without updating it but needs the reader to own the file and the platform to support the flag
  (`fd_1b_inv.py:96-105`).
- **Lanes:** cov2d (the blinded coverage study whose fence protects the 36 paths), ibu-chi (the ENSEMBLE campaign's
  author) and limitation-resolver (the author of the staging package and the pins generator) are working lanes of
  this project.
- **G18, AR23:** the two held-out generator tunes, GENIE G18_10a_02_11b and AR23_20i_00_000 (`ll5d.py:74`).
- **Bridged truth ratios** (`--prep`): the generator-tune shape ratios that make the G18 and AR23 truths. **The F1
  prep:** the committed preparation of those ratios, whose files `f1-prep-SHA256SUMS` lists; `L-5D-PV` names its
  ratio set.
- **The s3r reference products:** two saved products of an earlier study (s3r) whose recorded `code_sha256` names the
  `s5p_nullexp.py` version the director's scope item 5 needs. They are staged only to be read back.
- **C-FRESH:** ENSEMBLE §5's check that the writer was observed to run, writing a product created after the run started at a fresh path.
- `wt`, `wr`, `bkgw`, `denom_nd`: file-name suffixes of the bank's per-universe weight arrays.
  **Clip-prep** (`--clip-prep`): the inputs of the clipped-mean role. **`tdw`:** the truth-denominator event weights.
- **Fenced step:** a NERSC action that needs cov2d's ack and the director's GO. **DTN:** a data-transfer node.
  **CFS set-3:** the community-file-system copy of the inputs.

## 1. What A3 changes, and what it does not

**It changes argument values only.** For every LL5D rerun and every A2 stat id:
- `--bank` and `--detector-dir` name the staged directories;
- `--npz`, `--bkg`, `--flux-table`, `--flux-constraint`, `--prep` and, for the clipmean role, `--clip-prep` name
  their staged copies;
- `--pins` with `--expect-pins-sha256`, and `--manifest` with `--expect-manifest-sha256`, take the new files' paths
  and sha256s (§4).
- `--expect-flux-table-sha256` and `--expect-clip-prep-sha256` are unchanged.

**It changes no code.** No byte of `ll5d_b.py` or of any module it imports changes, and `check_pins`
(`fd_1b_toys.py:157-164`) is unchanged. The content digests the writer checks are unchanged, and so is every other
argument (truth, role, threads 32, the items rule).

**It supersedes A2 §2's argument rule and A2 §4's reproduction rule where A3 is bound** (A2 rev 4.2 states the same
in its §2 and §4):
- the reference argv for A2's new ids is the same tune's id-1 stat argv **as rerun under A3**, taken only after that
  rerun passes A2 §4's reproduction;
- A2's wrapper then replaces only `--items` and `--out`. `--manifest` and its digest are A3's, so A2's "digest
  unchanged" clause no longer applies. A2 §2's list of what it needs from ENSEMBLE already reads "(three, or two
  under A3)", and still applies;
- A2 §4's reproduction of ids 1 to 50 also accepts `pins_sha256` changed, as §6 below allows, and nothing else.
- A2's scoped override, its fresh output directory per call, and its refusal of any other argument difference stay.

## 2. Why new pins, and why a new manifest

- **The pins bind literal paths and mtimes.** `check_pins` requires `pins["bank"] == str(--bank)` and
  `pins["detector_dir"] == str(--detector-dir)`, and each pinned file's `(st_size, st_mtime_ns)` to equal the record
  (`fd_1b_toys.py:159-164`). It runs when the world is loaded (`fd_1b_mc.py:383-387`, after the pins file's own digest
  check) and again before every item the call computes (`ll5d_b.py:308-312`; an existing product is skipped first).
- **The manifest binds literal paths.** `ll5d.load_tdw_ref` checks the manifest against `--expect-manifest-sha256`
  (`ll5d.py:259-260`), then looks up each of the six GEANT `tdw` files as `str(--bank / "<tag>_tdw.npy")`, refusing one
  that is not listed (`ll5d.py:263-267`).
- **Both originals are protected,** so the route is staged copies (the ruling).

## 3. What is staged, and what checks each input

**The two directories.** The bank and the detector dump are staged as the sets below (computed from the committed
pins and manifest, 2026-12-07):

| set | files | recorded in |
|---|---:|---|
| bank, pinned | 669: `cv.npz` and 668 `.npy` files of the 167 Flux and interaction universes | the pins and the sf1 manifest |
| bank, listed but not pinned | 32: `GEANT_{Neutron,Pion,Proton}_{0,1}` × `{bkgw,tdw,wr,wt}` (24) and `Rvp1pi_{0,1}` × the same four (8) | the sf1 manifest |
| detector dump, pinned | 32: the 8 universes of the GEANT bands and `MinosEfficiency`, × `{bkgw,denom_nd,wr,wt}` | the pins and the sf1 manifest |

- **The 701-file bank is the chosen preservation set:** the bank's whole manifest set, as it was when the references
  were made. The unfold path reads 675 of its files (the 669 pinned and the six GEANT `tdw` files, `ll5d.py:263-267`).
  The other 26 are not read, but `model_bands` lists the bank by a glob of `*_bkgw.npy` (`s5p_nullexp.py:73-76`), so
  the directory keeps what it held. (`model_bands` excludes the Flux and GEANT names, and `interaction_groups` drops
  `Rvp1pi`, so the 675-file set would select the same universes. The 701 set is kept so that no listing differs.)
- The GEANT bands' pinned files are in the detector dump, because `weight_files` places every detector band there
  (`fd_1b_toys.py:127-134`, `s1_assemble.py:57`).
- The detector dump's `detector-dump.json` is in the manifest too. It is the provenance of the old pins
  (`receipt_sha256`). The unfold path does not open it, and it is not staged.

**The other staged inputs** are 16 run-side files: `--npz` (the input npz), `--bkg` (the background dump),
`--flux-table`, `--flux-constraint`, the 10 files of the `--prep` directory (the bridged truth ratios, the L-5D-PV
ratios, the F1 configuration and the F1 sums file), and the two clip-prep products (limitation-resolver's staging
tables, message of 2026-12-08). Two more files are staged that **no run reads:** the two s3r reference products, staged
for read-back only (the director's scope item 5), so that their recorded `code_sha256` can be read. They have receipt
rows and are checked against their recorded digests like every staged file.

**What checks each input.**

| input | checked by the writer at read | checked outside the writer |
|---|---|---|
| the 668 pinned bank `.npy` and the 32 detector files | sha256 of the raw file bytes, read once and then decoded, against the pins (`ll5d.py:281-291`, `read_pinned_npy` `:246-252`) | sha256 and size at staging |
| `cv.npz` (bank) | **none on its content**: size and mtime by `check_pins`, and row alignment (`fd_1b_mc.py:391`, `:398`) | sha256 at staging, AND by the wrapper before each call (§5) |
| the six GEANT `tdw` files (bank) | sha256 against the manifest; the reference's must be `ll5d.TDW_REF_SHA256` (`ll5d.py:263-272`) | sha256 at staging |
| the other 26 listed bank files | not read | sha256 at staging; the generator checks every one of the 32 listed-but-unpinned bank files against the manifest's sha256 (§4 rule 2), so an altered file that no run opens (an `Rvp1pi` file, say) is still refused |
| `--npz`, `--bkg` | the writer's constants (`fd_1b_mc.py:380-382`) | sha256 at staging |
| `--flux-table` | `--expect-flux-table-sha256` (`fd_1b_mc.py:393-395`) | sha256 at staging |
| `--flux-constraint` | `s1_assemble.CONSTRAINT_SHA256` (`s1_assemble.py:46`, `:135`), reached from the toys' draw (`ll5d_b.py:263`, `fd_1b_toys.py:202-204`, through `fd_1b_mc.via_noatime` `:88-97`) | sha256 at staging |
| the truth ratios under `--prep` | the committed F1 prep sums (`ll5d.py:558-567` → `fd_1b_mc.py:279-294` → `fd_1b_toys.py:167-178`) | sha256 at staging |
| `--clip-prep` | `--expect-clip-prep-sha256` (`ll5d_b.py:182-188`) | sha256 at staging |
| the new pins and manifest | `--expect-pins-sha256` (`fd_1b_mc.py:383-384`), `--expect-manifest-sha256` (`ll5d.py:259-260`) | committed before any run (§4) |
| `f1-prep-SHA256SUMS`, in the deploy checkout | **read plainly, at a path relative to the checkout** (`fd_1b_toys.py:75`), not under `--prep` | its full sha256 equals the committed file's, at deploy (§5) |

So `cv.npz` is the one staged input whose content no writer check covers, and the F1 sums file is a checkout file the
deploy must carry unchanged.

## 4. The staging receipt, the new pins and the new manifest

**The staging receipt is one file,** made by the fenced staging step on the staged copies: one row per staged file,
`RECEIPT<TAB>path<TAB>size<TAB>mtime_ns<TAB>sha256` (limitation-resolver's staging package, message of 2026-12-08). Its
rows fall in two parts:
- **the directory part:** every file found by walking the two staged directories, `<stage root>/bank` and
  `<stage root>/bank_detector` (733 rows: 701 + 32). The walk is made by listing the directories, not from a list of
  intended files;
- **the inputs part:** every other staged file, under the same stage root: §3's 16 run-side files and the two s3r
  reference products staged for read-back (18 rows; 751 rows in all). The staging step checks each against its
  expected digest (§3's prose and table, and the package's staging tables) and checks an exact listing of each staged input directory. The package binds the
  exact row list.

**The protected relation is proved, then guarded.** Every destination and root is a constant of the package's
staging tables. At the package's commit, a test proves the exact relation over the stage root, both directory roots
and all 751 destinations against the bound inventory of 36 protected paths (its file and sha256 named in the
package): none is equal to, under or above a protected path. At run time the staging step refuses a symbolic link or
alias: it takes the real path of the stage root before its prefix test, requires the root's name pattern, and
requires each staged directory to be a real directory, owned by the job's user, whose real path is the stage root's
real path plus its fixed tail. The generator re-checks the stage root and both directory roots against the inventory
at generation (rule 3). After copying, the staging step refuses a symbolic link among the staged files, a walked file
outside the stage root, and a sha256 or size that differs from its record.

**The generator** is limitation-resolver's `make_new_pins.py` in the `ll5d_b` package, bound by sha256 in that package
with its tests. Its inputs: the committed old pins and old manifest, each checked against its bound sha256
(`5adcd576…`, `3a50f502…`), the bound protected-path inventory with its sha256, and the full receipt. It refuses any
receipt row outside the stage root or equal to it, and projects the receipt onto the directory part by the two staged
directory roots (`--new-bank`, `--new-detector-dir`). **It refuses unless every rule holds:**
1. **Exact sets.** The staged bank holds exactly the 701 files the old manifest lists under the old bank path,
   re-keyed. The staged detector dump holds exactly the 32 pinned detector files, re-keyed. Four counts are asserted
   independently of the inputs: 669 pinned bank files, 32 listed-but-unpinned bank files, 32 pinned detector files,
   and 701 bank files in all. A duplicate or malformed manifest line or receipt row, or a destination collision, is
   refused.
2. **Equal contents.** Each staged file's sha256 equals its record: the old pin's for a pinned file (its size too),
   the old manifest's for a listed-but-unpinned bank file. The manifest records no size, so a listed-but-unpinned
   file's size is checked by the staging step, against its staging table, not here.
3. **Safe roots.** The stage root and the two staged directory roots are canonical absolute paths. Each directory
   root lies strictly under the stage root, and the two directory roots are disjoint from each other (neither equal
   to, under or above the other). The stage root, and so every path under it, is disjoint from the old bank and
   detector roots and from every one of the 36 protected paths (not equal to one, under one, or above one), checked
   against the bound inventory.
4. **Cross-reference.** The old pins' `manifest_sha256` equals the old manifest's sha256 over its bytes.
5. **The new pins** are the old pins with:
   - every path re-keyed (old directory → staged directory) and `bank`, `detector_dir` set to the staged roots;
   - each file's `sha256` and `size` the OLD pin's, and its `mtime_ns` the staged copy's;
   - `manifest_sha256` the new manifest's; `receipt_sha256` unchanged; schema `fd-1b-pins/1`.
6. **The new manifest** is the old manifest's bytes with every path under the old bank re-prefixed to the staged bank.
   Every other byte is unchanged. The six GEANT `tdw` lines are present at their new paths with
   `ll5d.TDW_REF_SHA256`.
7. **`relocation.json`** records old → new for every pinned path, both roots, and the old and new sha256s of the pins
   and of the manifest (over bytes).
8. The three outputs are written together or not at all.
- Its real-record tests run at a fixed commit, through its command-line entry point, and are mandatory, not
  skipped: the full receipt (the directory part's 701 bank files plus the 32 detector pins, and the inputs part)
  passes; a receipt whose directory part holds only the 669 + 32 pinned files is refused; a row outside the stage
  root is refused.
- **The staging step's own tests:** an input whose digest differs, a staged input directory with an extra or a
  missing file, and a symbolic link are each refused; and the exact protected relation above holds over the stage
  root, both directory roots and all 751 destinations.

**Committed before any run:** the receipt's two parts, the new pins, the new manifest and `relocation.json`. The
binding names their sha256s. The new pins' and manifest's sha256s become `--expect-pins-sha256` and
`--expect-manifest-sha256` for every call. The package's launch scripts and README carry those values, not the old
ones.

**One pins file for the class.** Every rerun and every A2 id uses the same new pins, so every product records the same
`pins_sha256`. If a pinned file's size or mtime changes, `check_pins` refuses the next computed item. A re-stage makes a
new pins file. It is reported to the director and added by erratum, with its own receipt, before any call uses it.
That erratum also rebinds a new relocation verdict, from a new run of the relocation check, with the new pins pair
in place of §4.1's.

### 4.1 The committed records (rev 4.2)

All are on main at `6ed069ba66f9cc38341a490faf4c588f012bf850` or added by rev 4.2's own commits. Every sha256 below was
computed from the committed file, not typed.

| record | path (repo-relative) | sha256 | commit |
|---|---|---|---|
| old pins | `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-1b/stage2/pins.json` | `5adcd576eb46f443fe4133b05044cd315c0eeb0f281e21acee5f2318b4bab248` | unchanged |
| old sf1 manifest | `docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt` | `3a50f502b5a425bc4d116245c36f79bbc279cbd876b87aa72bd0298b001b5031` | unchanged |
| staging receipt (751 RECEIPT rows: 733 directory + 18 inputs) | `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/run-20261208T094415Z/c.out` | `c77784f85ce809a2d6cde012cbd69c243ade5ef2b03c92fc1ca95fc63f6ee326` | `a769d60b5` (PR #1857) |
| staging launcher, as run | `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/connect_ensemble_stage.sh` | `f491032b1f079ce1cd288f0036accc5d49ba039efb08506521d364f8dc810332` (equals the run's `launcher-sha256.txt`) | `d25aea7b4` |
| generator | `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-package/make_new_pins.py` | `fd7602a9cc5353f89b03ca7ad6de97956aada6df5d5a2b0d4de865b082236b82` (blob `f5c236b6`) | `4d300b12a` |
| generator tests, mutants | `…/ll5d-package/test_make_new_pins.py`, `…/mutants-make-new-pins.txt` | `7ddac3b7fce09e4b229a3c30c7e32c89000f6188011b9fd17d6c98637d733cad`, `75d2002b06eaf2da7c263cc84e1ae8d9031eac0e809f85d3bd440a6dbf3c5bef` | `4d300b12a` |
| generator run record | `…/ll5d-package/newpins-20261208/RUN.txt` (rc 0, `new_pins: PASS`) | `ff303a9030fe9ccaa3f24140d4202c4712e9cf99523bc7b0ef78b16237cf874a` | `e0d8beac0` |
| **new pins** | `…/ll5d-package/newpins-20261208/pins.json` | `0eff51c02a8c9aa62b512d28483b859b2f47c114d562c166f33803746cbf499a` | `e0d8beac0` |
| **new sf1 manifest** | `…/ll5d-package/newpins-20261208/inputs-sha256.txt` | `a9d08d4445218038d459299103109a77532bd4de2766480749e1f41c631e8de3` | `e0d8beac0` |
| `relocation.json` | `…/ll5d-package/newpins-20261208/relocation.json` | `b66bc9c208d0be22cb4b8b96067d83ffad450ad4fecd31659b56f19aab23435e` | `e0d8beac0` |
| relocation check (§6), tests | `docs/orchestration/state/measurement-paper/5d-community-20261024/a3-relocation-20261209/a3_relocation_check.py`, `test_a3_relocation_check.py` | `88821d3e9573ef5b990920b9041dd7229c68562f71389b504380289f7a95dd46`, `86f6672b34c8a1121f80145675a0996c619557de95bc7ec09452ad66b2e4b668` | rev 4.3 |
| relocation verdict | `docs/orchestration/state/measurement-paper/5d-community-20261024/a3-relocation-20261209/run-20261209T031916Z/verdict.json` (`RUN.txt` beside it: rc 0, PASS, no problems) | `97b65506a28897b9ba911278b1ae8c8be50e57c5ec2c7c5e6768af94981566e2` | rev 4.3 |
| protected-path inventory | not committed: cov2d's `prot.txt`, fence-pg-r19, named by the generator's run record and `relocation.json` | `9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847` | — |
| staging step's tests, output, mutants | `…/staging-20261208/test_ensemble_stage.py`, `test-ensemble-stage.out.txt`, `mutants-ensemble-stage.txt` | `f24ce0505c10013764abbb8f0cba86bb37d8b600e0198f7e20a94c64e8c9358d`, `aa2824de7f17a463d597bf67749e943391c445dffd603ada9585f1a7719d6f09`, `51c3182a1ccc8a3baf612fd300d00104f7ec30439bc3a614a01c09a0e762a789` | `d25aea7b4` |
| the comparator's tests | `nd-unfolding/tests/test_ens_ll5d_b.py` | `3af4622a3e6c80c177783e769313a6380ef14715c17f5402540b334e1f3a92e2` | `af09d830a` |
| the comparator | `nd-unfolding/ensemble/ens_ll5d_b.py` (`rerun_check_dir`, `--relocation-verdict`), `nd-unfolding/ensemble/ens_capture.py` (`pins_pair`) | `ef8da27061d648343826f5b3efba17a09c928158273d2694f9dd6131f02d365b`, `2cc1f3b94a2c9432da1df495ed679a1c5636af3d6cd285e205c5435f1e20483f` | `af09d830a` |

- **The new pins' and manifest's sha256s** above are `--expect-pins-sha256` and `--expect-manifest-sha256` for every
  call. The package's launch scripts carry them in full (the README's placeholders at `ll5d-package/README.md:48,53`
  are filled there).
- **The relocation check is tier3-design's,** written independently of `make_new_pins.py` (it imports nothing from
  the package).
  - Its tests (15) cover a synthetic relocation with each of §6's harms refused under its own diagnostic, including
    every reproduction from the rev 4.2 delta read.
  - The real committed records are tested too, and those tests are mandatory, not skipped. The records PASS through
    the command line. They are refused under another binding. They are refused with a receipt of the pinned files
    only, even when that receipt is re-bound.
  - 49 of 49 mutants are killed.
  - On the records above it gives PASS, with counts of 669 + 32 pinned, 32 listed-but-unpinned, 783 manifest lines and
    751 receipt rows, and the tdw sha256 equal to `ll5d.TDW_REF_SHA256`.
- **What it does not re-prove.** It takes no protected-path inventory as input, because that inventory is not
  committed. The protected relation is proved by the staging step's test and by the generator at generation (§4,
  rule 3), which recorded the inventory's sha256. The relocation check verifies only that `relocation.json` names the
  same inventory.

## 5. The deploy and the first fenced step (read-only, before any unfold)

**The deploy checkout** is at the commit the package binds. Before any call:
- every module the unfold path imports has the sha256 the binding names. This covers the whole import chain, not only
  the files in `code_digests` (`ll5d_b.py:333-340`), which omits, for example, `s5e_candidate` and `s5p_numerics`;
- `f1-prep-SHA256SUMS`, at the checkout path that `fd_1b_toys.py:75` names, has the committed file's full sha256.

**The first fenced step** extends ENSEMBLE §1's step (existence, size and `mtime_ns` of every pinned file, and the pins
file's sha256). A3 adds:
- the sha256 of the staged `cv.npz` against its pin;
- the six GEANT `tdw` files' sha256 against the new manifest;
- one call of the bound `ll5d.load_world` on the staged argv, which writes nothing. **It checks world construction
  only:** the input, background, flux-table and pins digests, `check_pins` at the staged paths, the manifest digest
  and the six `tdw` lookups, and `interaction_groups` on the staged bank. It does not reach the truth ratios, the
  clip-prep products, the toys' flux constraint or the per-universe weights. Those are checked by the writer in each
  call (§3).

**Before each call,** the wrapper re-hashes the staged `cv.npz` against its pin, reading it through `O_NOATIME`
(`fd_1b_inv.open_noatime`), never plainly: another lane's running writer may hold `cv.npz` open, and a plain read
would move its access time and end that call with exit 8. That costs one read of one file.

**The staged inputs stay fixed through the last run.** Nothing writes to the staged roots after staging. They are read
only through the runs.

**Access times.** The writer opens its inputs through `O_NOATIME` (`fd_1b_inv.py:96-105`), which refuses where the
platform lacks the flag (`:100-101`) and needs the job's user to own each file. These rules cover every staged file
and also the new `--pins` and `--manifest`, which the writer opens the same way (`fd_1b_mc.py:383-386`;
`ll5d.py:259-261`). The staging step leaves every staged file owned by the job's user; the new `--pins` and
`--manifest` are written by the generator, reach the cluster through the deploy, and the deploy leaves them owned by
the job's user. No process reads any of them plainly during the runs, since a plain read would move an access time (as the shared manifest read did in LL5D's bulk run).
Every preflight or validation read in the run window uses `O_NOATIME`. The writer compares each opened file's access
time at first open and at the end (`fd_1b_inv.py:107-111`) and returns `ll5d.ATIME_RC` = 8 on a move, with good
products. That exit is read as A2 §4 reads it: the products are checked, not the exit code alone, and the
`atime-*.json` file the writer leaves is kept and reported to the director.

## 6. C-RERUN under A3

- **One meta field may differ:** `pins_sha256`, which the meta records from `--expect-pins-sha256` (`ll5d_b.py:318`).
  The meta holds no manifest digest and no staged path (`ll5d_b.py:315-321`). This is a source-level reading.
  Bitwise reproduction is still to be shown by the pilot.
- **The comparator** (the package's rerun check) binds the exception and is tested for it:
  - each reference is authenticated against the release manifest's sha256 before comparison;
  - the rerun comes from a fresh execution into a new directory, shown by C-FRESH's evidence in the wrapper's run
    record; each product has the reference's zip member set, and each output directory holds exactly the roster's
    `.npz` products, with no product missing or extra (the writer's `atime-*.json` file, `ll5d_b.py:325`, and side
    files are not products);
  - each array is compared by dtype, shape and bytes;
  - the meta is parsed and compared strictly apart from the per-run fields of the one list that the inputs revision's
    pre-pilot pin manifest binds (the director's ruling of 2026-12-08: ENSEMBLE §5's six, a superset of LL5D's four),
    and the single `pins_sha256` pair below. A listed key present on either side must be present on both, so a
    rerun cannot add a per-run key its reference lacks. LL5D's rerun comparator required the same symmetric presence
    over its four allowed keys (`compare_rerun.py:106-108`);
  - `pins_sha256` may differ only as the exact pair old
    `5adcd576eb46f443fe4133b05044cd315c0eeb0f281e21acee5f2318b4bab248` →
    `0eff51c02a8c9aa62b512d28483b859b2f47c114d562c166f33803746cbf499a` (§4.1), and
    only after the relocation check passes. **The relocation check** (`a3_relocation_check.py`, §4.1) first authenticates its inputs: the old pins
    (`5adcd576…`) and old manifest (`3a50f502…`), and the new pins, new manifest, receipt and `relocation.json`
    against the sha256s the binding names (§4). Then:
    - **the pins:** the new pins have schema `fd-1b-pins/1`, `bank` and `detector_dir` equal to the staged roots, and
      exactly the old pinned files re-keyed (701 = 669 bank + 32 detector), each with the old sha256 and size;
      `receipt_sha256` is unchanged; and `manifest_sha256` equals the new manifest's sha256 over its bytes;
    - **the manifest:** the new manifest's bytes equal the old manifest's with only the old bank prefix replaced by the
      staged bank's, and the six GEANT `tdw` lines carry `ll5d.TDW_REF_SHA256`;
    - **the receipt:** for each of the 701 pinned files, the old and new pins' sha256 and size equal the receipt row's,
      and the new pins' `mtime_ns` equals the receipt row's; for each of the 32 listed-but-unpinned bank files, the
      manifest line's sha256 equals the receipt row's;
    - **`relocation.json`** (§4 rule 7; ENSEMBLE §1): its old → new map equals the re-keying, its roots are the staged
      roots, and its four sha256s equal those of the old and new pins and manifests.
- **Where the verdict comes from** (a rule rev 4.2 adds; it narrows what C-RERUN accepts).
  - `ens_ll5d_b.py --relocation-verdict` is given `PASS` only as the output of
    `a3_relocation_check.py verify-verdict --verdict <§4.1's verdict.json> --verdict-sha256 <§4.1's>
    --old-pins-sha256 5adcd576… --new-pins-sha256 0eff51c0…` (all four written in full).
  - That command exits 0 and prints PASS only if the file has that sha256, the verdict PASS, no problems and that
    pins pair. Otherwise it prints STOP and exits 3, and the launch script STOPs.
  - The comparator itself tests only the string (`ens_capture.py:576-577`), so the rule is enforced in the package's
    launch scripts, which must call `verify-verdict` and pass on its output. Those scripts are limitation-resolver's,
    and they are part of what binding names (§9 item 1).
  - A verdict typed by hand, or from another run, is a STOP.
- The entry belongs in ENSEMBLE §5 (i)'s relocation table (ibu-chi). ENSEMBLE revision 4.4 §5 carries it: the
  pre-pilot pin manifest binds, for `ll5d_b`, A3's `pins_sha256` pair.
- **Any other difference** fails C-RERUN and STOPs the class.
- **A2's new ids have no saved product.** Their `pins_sha256` must equal the new pins' sha256 and the id-1 rerun's.
- ENSEMBLE §6's pilot, and every retained member, must pass.

## 7. Premises and their evidence

| premise | evidence | if it fails |
|---|---|---|
| P1. Each staged file's content equals its record | the receipt's two parts, on the staged copies; the writer's per-read digests (§3); `cv.npz` re-hashed before each call | STOP before any unfold |
| P2. The unchanged writer accepts the staged argv | synthetic: the generator's real-record test. Real: the first step's `load_world`, then ENSEMBLE §6's pilot passing C-RERUN with only `pins_sha256` changed | STOP; the class does not start |
| P3. The staged files do not change between pinning and the last call | `check_pins` before each computed item (size, mtime); the per-call `cv.npz` hash; nothing writes to the roots | fail closed: that call refuses; re-stage by erratum (§4) |
| P4. No other meta field depends on an input's path | C-RERUN's strict comparison | fail closed: STOP |
| P5. `O_NOATIME` opens succeed on the staged copies | the first step's `load_world` opens them the same way | STOP before any unfold |

## 8. Fences and STOP rules

- Staging is a fenced step (cov2d's ack, the director's GO). It reads the CFS set-3 copy on a data-transfer node, or
  retrieves from tape, and writes only to the fresh staged roots. No login node reads CFS. Nothing is written to CFS or
  to a protected path.
- A file whose staged digest differs is not replaced from another source without a new receipt and the director's
  word.
- Every refusal in §4, §5 or §6 is a STOP, reported unrepaired.

## 9. Before binding

1. The generator, the comparator and the staging step, with their tests (§4, §6), committed in the `ll5d_b` package
   and bound by sha256.
   - **Met, rev 4.3:** the generator, the staging step and the relocation check, each with its tests. §4.1 names
     every sha256. The staging step ran once (`run-20261208T094415Z`, PR #1857), with its launcher sha256 recorded
     there.
   - **Open:**
     - **The comparator's member set.** §6 requires each output directory to hold exactly the roster's products.
       `rerun_check_dir` compares only the remade products that the manifest also names (`ens_ll5d_b.py:228-235`),
       so a non-empty subset passes that function. A run's own `complete` check fixes the expected names for that
       run's items (`:199-200`). The class-level exact set is C-COMPLETE's class verifier (ENSEMBLE §7 item 6), which
       is not yet committed. Item 1 is met for C-RERUN only once `rerun_check_dir` requires the manifest's exact set,
       or once the class verifier is committed and bound. Sent to the package's author.
     - **The launch scripts' `verify-verdict` call** (§6).
2. ENSEMBLE §5 (i)'s relocation entry for `pins_sha256` (ibu-chi). **Met** by ENSEMBLE revision 4.4 §5
   (`ENSEMBLE-DECLARATION.md:597-601`): the pre-pilot pin manifest binds, for `ll5d_b`, "A3's `pins_sha256` pair".
3. A2 bound, or bound together with A3. **Rev 4.2: open.** `LL5D-AMENDMENT-A2-STAT2000.md` is DRAFT rev 4.2, for the
   director's binding. The default is that A2 and A3 are bound in one record.

## 10. Left to the director, with defaults

| question | default |
|---|---|
| stage the bank's 701 manifest files, or only the 675 the unfold path reads | the 701 (§3); the 675 would select the same universes but change the directory listing, and choosing it would need §4 rule 1's counts, the relocation check's counts and the mandatory tests revised |
| re-hash every staged file again before the runs, or only `cv.npz` | only `cv.npz`, before each call; every other input is digest-checked by the writer at each read |

## 11. Revisions

**In rev 4.3** (2026-12-09). This is the one fix commit after rev 4.2's delta read: codex-school, gpt-6.2-sol, high,
REVISE, with 0 BLOCKER, 6 MAJOR and 2 MINOR findings. The report and prompt are in `a3-relocation-20261209/reads/rev42-delta/`, and
`a3-relocation-20261209/DISPOSITIONS-rev42-delta.md` maps each finding. In short:
- The relocation check now refuses each malformed record the reader built: a non-map pin record, a missing or
  non-sha256 `receipt_sha256`, any top-level key beyond fd-1b-pins/1's six, a relative or `..` root, a receipt row
  outside or at the stage root, an empty path or a non-hex digest, a missing inputs part, a manifest line changed
  outside the old bank prefix, a relative manifest path, an absent tdw digest, and another protected inventory.
- The two weak tests assert their own diagnostics.
- `verify-verdict` enforces §6's new rule, which is now stated as a rule.
- §9 item 1 is split into met and open parts, with the comparator's member-set gap.
- The header's status is updated, and a re-stage rebinds the verdict.

**In rev 4.2** (2026-12-09). It adds one rule (§6, where the verdict comes from); rev 4.2 said "No rule changes",
which the delta read corrected. Every record that §4 says is "committed before any run" now exists on
main, so §4.1 binds each one by sha256: the receipt, the launcher, the generator with its tests and its run, the new
pins, the new manifest and `relocation.json`. Rev 4.1 said the relocation check would be bound with the package. It
is now a committed tool of this lane, independent of the generator, with tests, mutants and a PASS verdict on the
real records (§4.1). §6 says where C-RERUN's `--relocation-verdict` comes from. §9 gives each item's status. For one
delta read.

**In rev 4.1.** Rev 4 (504a88ea) was read by agy (gemini-4-hydrogen-high, 2026-12-08): ACCEPT WITH MINOR, with 3
MINOR findings; all five rev 3 findings FIXED; no file on the unfold path missed; every code citation correct.
1. The relocation check authenticates `relocation.json` too, and an output directory's member set is its `.npz`
   products (§6).
2. Terms define the lanes, G18 and AR23, the F1 prep, the s3r products, C-FRESH and the weight suffixes; §4 cites
   §3's prose and the staging tables for the 18 rows; §3's table says the writer hashes the raw bytes it decodes.
3. The package README's stale digests, counts and rules are limitation-resolver's to update before binding (§9
   item 1); sent to that lane.

**In rev 4.** Rev 3 (96d30ff4) was read by agy (gemini-4-hydrogen-high, 2026-12-08). Report kept outside the
repository with its prompt. VERDICT REVISE, with 2 MAJOR and 3 MINOR findings. It again found no file on the unfold
path missed. Of rev 2's six findings it marked 3 FIXED and 3 PARTLY. limitation-resolver checked rev 3 against
`make_new_pins.py` and the staging package and found four differences, three of them on A3's side (D1, D2, D4). Each
change:
1. MAJOR, safe roots. The directory roots lie strictly under the stage root and are disjoint from each other; the
   stage root is disjoint from the old roots and the 36 protected paths (§4 rule 3). The staging step's check is
   restated as limitation-resolver's design (D2): proved over every destination at the package's commit, links and
   aliases refused at run time, re-checked by the generator.
2. MAJOR, the relocation check's receipt line. The 701 pinned files compare sha256, size and `mtime_ns`; the 32
   unpinned compare the manifest's sha256 only, since the manifest records no size; their size is the staging step's
   (§4 rule 2, §6; D4).
3. MINOR, the projection. The generator projects the receipt by the two directory roots, refusing rows outside the
   stage root (§4).
4. MINOR, per-run keys. Presence is symmetric, as `compare_rerun.py:106-108` required (§6).
5. MINOR. Ownership of `--pins` and `--manifest` is the deploy's (§5). The relocation check authenticates its inputs
   and checks the pins' schema and roots (§6). §1 names both A2 rules it supersedes.
6. limitation-resolver's D1. The run-side inputs are 16 files, named by argument; the two s3r reference products are
   staged for read-back only, and no run reads them (§3, §4).
7. ibu-chi's ENSEMBLE read 5 asked that the 32 listed-but-unpinned bank files, which the writer never hashes, have a
   content check in A3. Rule 2 already checks each against the manifest; §3's table now says so.

**In rev 3.** Rev 2 (1f6c71b5) was read by agy (gemini-4-hydrogen-high, 2026-12-08T04:03:37Z to 04:08:54Z). Report
kept outside the repository with its prompt. VERDICT REVISE, with 3 MAJOR and 3 MINOR findings. It found no file on the
unfold path missed, and confirmed that the re-prefixed sf1 manifest satisfies `ll5d.load_tdw_ref`'s literal-path
lookup. Of rev 1's nine findings it marked 4 FIXED and 5 PARTLY. Each rev 2 finding and its fix:
1. MAJOR, access times. The per-call `cv.npz` hash reads through `O_NOATIME`. The ownership, `O_NOATIME` and no-plain-read
   rules cover `--pins` and `--manifest` too, with the flag's platform support and A2 §4's `atime-*.json` rule (§5).
2. MAJOR, protected paths. The staging step checks the stage root, both directory roots and every payload destination
   against the 36-path inventory before any copy, with real paths and no links or aliases. The generator takes the
   inventory and its sha256 (§4).
3. MAJOR, the relocation check. It is spelled out against the pins, the manifest, the receipt and `relocation.json`,
   with the full old digest. Member sets and fresh execution are defined. The per-run fields are the pin manifest's
   one list, by the director's ruling (§6).
4. MINOR, the receipt. One receipt in two parts, as limitation-resolver's staging package prints it, projected by the
   generator through its entry point. The staging step's own tests are required. "Row" is split into manifest lines
   and receipt rows (§4).
5. MINOR, cross-references. ENSEMBLE revision 4; A2 §2's item 1 still applies; launch scripts and README; §10's 675
   option names what it would change; `ll5d.py:558-567`.
6. MINOR, readability. A2, the protected paths, access times, the bridged ratios, clip-prep, `tdw` and the fenced
   step are defined; the four counts are labelled.

**In rev 2.** Rev 1 (06999ecd) was read by codex-school (gpt-6.2-sol, 2026-12-08T00:02:32Z to 00:05:07Z). Report kept
outside the repository with its prompt. VERDICT REVISE. Each finding and its fix:
1. BLOCKER, the receipt. It now has two parts: the directory walk, which is the generator's input, and the inputs
   table, which the staging step checks. The walk is made by listing (§4).
2. BLOCKER, protected paths. Rule 3: canonical absolute roots, disjoint from each other and from all 36 protected
   paths, against the bound inventory; no links (§4).
3. MAJOR, the F1 sums file. The truth ratios are checked against a checkout-relative file (`fd_1b_toys.py:75`). The
   deploy checks its full sha256 (§5). The reader chain is cited correctly.
4. MAJOR, digest coverage. The writer does check the flux constraint (`s1_assemble.py:135`). The weight reader is
   `ll5d.py:281-291`. `load_world`'s reach is stated exactly. The inputs stay fixed through the last run, and the
   wrapper re-hashes `cv.npz` before each call (§3, §5).
5. MAJOR, the generator. Its rules now include the bound source digests, the cross-reference, independent counts,
   duplicate and collision refusals, byte-preserving manifest edits, all-or-nothing outputs, and mandatory real-record
   tests (§4). limitation-resolver has the findings.
6. MAJOR, C-RERUN. The comparator binds the exact old → new pair after the relocation check, authenticates each
   reference, and compares strictly apart from A2 §4's four fields (§6).
7. MAJOR, A2. Both A2 places are named (its §2 rule and restatement, and its §4 reproduction). A2 rev 4.1 states the
   supersession too. The package's launch tables print the new digests (§1, §4).
8. MAJOR, deploy and access times. The whole import chain is hashed at deploy. `O_NOATIME` needs ownership; rc 8 is
   read as A2 §4 reads it; no concurrent reads; pins are checked only for computed items (§2, §5, P5).
9. MINOR. The argument list is stated in full. The 701-file bank is described as the chosen preservation set, with the
   675 files the path reads. The detector set is the 32 pinned files; `detector-dump.json` is provenance and is not
   staged (§3, §10).
