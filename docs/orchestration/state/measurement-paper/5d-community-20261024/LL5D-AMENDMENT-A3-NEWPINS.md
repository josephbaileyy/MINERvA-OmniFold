# AMENDMENT A3: LL5D reruns read staged copies under new pins (DRAFT rev 2, 2026-12-08)

**By** the five-observable lane (tier3-design), at the director's ruling of 2026-12-07 (about 23:25Z), recorded in
`ensemble-20261207/ENSEMBLE-DECLARATION.md` §1 and §10 at `60eb6d82`: LL5D's input route is (i), new pins on staged
copies, bound as a tier3-design amendment. For the director's binding. **DRAFT: nothing has run and nothing is
staged.** Every line cited is at main `96071ad3`. Rev 1 (06999ecd) was read by codex-school (gpt-6.2-sol): REVISE,
with 2 BLOCKER, 6 MAJOR and 1 MINOR findings. Rev 2 makes every fix (§11).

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

**It supersedes A2 §2's argument rule where A3 is bound** (A2 rev 4.1 states the same in its §2 and §4):
- the reference argv for A2's new ids is the same tune's id-1 stat argv **as rerun under A3**, taken only after that
  rerun passes A2 §4's reproduction;
- A2's wrapper then replaces only `--items` and `--out`. `--manifest` and its digest are A3's, so A2's "digest
  unchanged" clause, and its restatement in A2 §2's list of what it needs from ENSEMBLE, no longer apply;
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

**The other staged inputs** are eight payload files: the input npz, the background dump, the flux table, the flux
constraint, the two bridged truth ratios and the two clip-prep products.

**What checks each input.**

| input | checked by the writer at read | checked outside the writer |
|---|---|---|
| the 668 pinned bank `.npy` and the 32 detector files | sha256 of the bytes decoded, against the pins (`ll5d.py:281-291`, `read_pinned_npy` `:246-252`) | sha256 and size at staging |
| `cv.npz` (bank) | **none on its content**: size and mtime by `check_pins`, and row alignment (`fd_1b_mc.py:391`, `:398`) | sha256 at staging, AND by the wrapper before each call (§5) |
| the six GEANT `tdw` files (bank) | sha256 against the manifest; the reference's must be `ll5d.TDW_REF_SHA256` (`ll5d.py:263-272`) | sha256 at staging |
| the other 26 listed bank files | not read | sha256 at staging |
| `--npz`, `--bkg` | the writer's constants (`fd_1b_mc.py:380-382`) | sha256 at staging |
| `--flux-table` | `--expect-flux-table-sha256` (`fd_1b_mc.py:393-395`) | sha256 at staging |
| `--flux-constraint` | `s1_assemble.CONSTRAINT_SHA256` (`s1_assemble.py:46`, `:135`), reached from the toys' draw (`ll5d_b.py:263`, `fd_1b_toys.py:202-204`, through `fd_1b_mc.via_noatime` `:88-97`) | sha256 at staging |
| the truth ratios under `--prep` | the committed F1 prep sums (`ll5d.py:558-565` → `fd_1b_mc.py:279-294` → `fd_1b_toys.py:167-178`) | sha256 at staging |
| `--clip-prep` | `--expect-clip-prep-sha256` (`ll5d_b.py:182-188`) | sha256 at staging |
| the new pins and manifest | `--expect-pins-sha256` (`fd_1b_mc.py:383-384`), `--expect-manifest-sha256` (`ll5d.py:259-260`) | committed before any run (§4) |
| `f1-prep-SHA256SUMS`, in the deploy checkout | **read plainly, at a path relative to the checkout** (`fd_1b_toys.py:75`), not under `--prep` | its full sha256 equals the committed file's, at deploy (§5) |

So `cv.npz` is the one staged input whose content no writer check covers, and the F1 sums file is a checkout file the
deploy must carry unchanged.

## 4. The staging receipt, the new pins and the new manifest

**The staging receipt has two parts**, both measured on the staged copies by the fenced staging step:
- **the directory walk:** one row per file found by walking each staged directory (`path, size, mtime_ns, sha256`).
  It is the generator's `--staged` input;
- **the inputs table:** one row per other staged input, with its sha256 checked by the staging step against the
  digest the writer will check (§3's table).

The walk is made by listing the directories, not from a list of intended files. The staging step refuses a symbolic
link, a file outside the two roots, and a sha256 that differs from its record.

**The generator** is limitation-resolver's `make_new_pins.py` in the `ll5d_b` package, bound by sha256 in that package
with its tests. Its inputs: the committed old pins and old manifest, each checked against its bound sha256
(`5adcd576…`, `3a50f502…`), and the walk. **It refuses unless every rule holds:**
1. **Exact sets.** The staged bank holds exactly the 701 files the old manifest lists under the old bank path,
   re-keyed. The staged detector dump holds exactly the 32 pinned detector files, re-keyed. The counts 669, 32, 32
   and 701 are asserted independently of the inputs. A duplicate, malformed or colliding row is refused.
2. **Equal contents.** Each staged file's sha256 equals its record: the old pin's for a pinned file (its size too),
   the old manifest's for a listed-but-unpinned bank file.
3. **Safe roots.** The two staged roots are canonical absolute paths. Each is disjoint from the other and from every
   one of the 36 protected paths (not equal to one, under one, or above one), checked against the bound inventory.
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
- Its real-record tests run at a fixed commit and are mandatory, not skipped: the real walk (the manifest's 701 bank
  files plus the 32 detector pins) passes; a walk of only the 669 + 32 pinned files is refused.

**Committed before any run:** the receipt's two parts, the new pins, the new manifest and `relocation.json`. The
binding names their sha256s. The new pins' and manifest's sha256s become `--expect-pins-sha256` and
`--expect-manifest-sha256` for every call. The package's launch tables print those values, not the old ones.

**One pins file for the class.** Every rerun and every A2 id uses the same new pins, so every product records the same
`pins_sha256`. If a pinned file's size or mtime changes, `check_pins` refuses the next computed item. A re-stage makes a
new pins file. It is reported to the director and added by erratum, with its own receipt, before any call uses it.

## 5. The deploy and the first fenced step (read-only, before any unfold)

**The deploy checkout** is at the commit the package binds. Before any call:
- every module the unfold path imports has the sha256 the binding names. This covers the whole import chain, not only
  the files in `code_digests` (`ll5d_b.py:333-340`), which omits, for example, `s5e_candidate` and `s5p_numerics`;
- `f1-prep-SHA256SUMS` at the checkout path `fd_1b_toys.py:75` names has the committed file's full sha256.

**The first fenced step** extends ENSEMBLE §1's step (existence, size and `mtime_ns` of every pinned file, and the pins
file's sha256). A3 adds:
- the sha256 of the staged `cv.npz` against its pin;
- the six GEANT `tdw` files' sha256 against the new manifest;
- one call of the bound `ll5d.load_world` on the staged argv, which writes nothing. **It checks world construction
  only:** the input, background, flux-table and pins digests, `check_pins` at the staged paths, the manifest digest
  and the six `tdw` lookups, and `interaction_groups` on the staged bank. It does not reach the truth ratios, the
  clip-prep products, the toys' flux constraint or the per-universe weights. Those are checked by the writer in each
  call (§3).

**Before each call,** the wrapper re-hashes the staged `cv.npz` against its pin. That costs one read of one file.

**The staged inputs stay fixed through the last run.** Nothing writes to the staged roots after staging. They are read
only through the runs.

**Access times.** The writer opens its inputs through `O_NOATIME` (`fd_1b_inv.py:96-105`), which needs the job's user to
own the staged files. So the staging step leaves them owned by that user. The writer compares each opened file's
access time at first open and at the end (`fd_1b_inv.py:107-111`) and returns `ll5d.ATIME_RC` = 8 on a move, with good
products. That exit is read as A2 §4 reads it: the products are checked, not the exit code alone. No other process
reads the staged files during the runs, since a plain read would move an access time (as the shared manifest read did
in LL5D's bulk run).

## 6. C-RERUN under A3

- **One meta field may differ:** `pins_sha256`, which the meta records from `--expect-pins-sha256` (`ll5d_b.py:318`).
  The meta holds no manifest digest and no staged path (`ll5d_b.py:315-321`). This is a source-level reading.
  Bitwise reproduction is still to be shown by the pilot.
- **The comparator** (the package's rerun check) binds the exception and is tested for it:
  - each reference is authenticated against the release manifest's sha256 before comparison;
  - the rerun comes from a fresh execution into a new directory, with equal member sets;
  - each array is compared by dtype, shape and bytes;
  - the meta is parsed and compared strictly after removing exactly `slurm_job`, `seconds_unfold`, `peak_rss_kib` and
    `refinement.seconds` (A2 §4's list);
  - `pins_sha256` may differ only as the exact pair old `5adcd576…` → the bound new sha256, and only after the
    relocation check passes against the bound old pins, new pins, manifests and receipt: the new pins list exactly the
    old pinned files re-keyed (701 = 669 + 32), each with the old sha256 and size, and `receipt_sha256` unchanged.
- The entry belongs in ENSEMBLE §5 (i)'s relocation table (ibu-chi).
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
2. ENSEMBLE §5 (i)'s relocation entry for `pins_sha256` (ibu-chi).
3. A2 bound, or bound together with A3.

## 10. Left to the director, with defaults

| question | default |
|---|---|
| stage the bank's 701 manifest files, or only the 675 the unfold path reads | the 701 (§3); the 675 would select the same universes but change the directory listing |
| re-hash every staged file again before the runs, or only `cv.npz` | only `cv.npz`, before each call; every other input is digest-checked by the writer at each read |

## 11. Revisions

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
