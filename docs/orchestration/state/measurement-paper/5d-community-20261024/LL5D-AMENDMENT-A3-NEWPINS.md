# AMENDMENT A3: LL5D reruns read staged copies under new pins (DRAFT rev 1, 2026-12-07)

**By** the five-observable lane (tier3-design), at the director's ruling of 2026-12-07 (about 23:25Z), recorded in
`ensemble-20261207/ENSEMBLE-DECLARATION.md` §1 and §10 at `60eb6d82`: LL5D's input route is (i), new pins on staged
copies, bound as a tier3-design amendment. For the director's binding. **DRAFT: nothing has run and nothing is
staged.** Every line cited is at main `96071ad3`.

**Terms.**
- **LL5D:** the bound held-out coverage study of the 16-cell result (`LL5D-DECLARATION.md`). `ll5d_b.py` is its
  writer (BINDING 3). In the ENSEMBLE campaign its 1,662 saved products are rerun, and A2 adds stat ids 51-2,000.
- **The bank:** `bank_sweep_5d_bkgaware`, the directory of per-universe event-weight files. **The detector dump:**
  `s5p-20260926/bank_detector`, the detector-band weight files. Both are among cov2d's 36 protected paths.
- **The pins:** `fd/receipts-1b/stage2/pins.json` (sha256 `5adcd576…`), the record of every weight file's sha256, size
  and modification time (`mtime_ns`). **The sf1 manifest:** `2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt`
  (sha256 `3a50f502…`), a list of sha256s by absolute path.
- **Staged copy:** a byte copy of an input at a fresh path, made by a fenced step, never the protected original.
- **C-RERUN:** ENSEMBLE §5's rule that a rerun reproduces its saved product: arrays bitwise, meta equal apart from the
  per-run fields.

## 1. What A3 changes, and what it does not

**It changes argument values only.** For every LL5D rerun and every A2 stat id, the `WORLD` arguments name staged copies,
and four arguments take new values:
- `--bank` and `--detector-dir`: the staged directories;
- `--pins` with `--expect-pins-sha256`: the new pins file (§3);
- `--manifest` with `--expect-manifest-sha256`: the new sf1 manifest (§3);
- `--npz`, `--bkg`, `--flux-table`, `--flux-constraint`, `--prep` and, for the clipmean role, `--clip-prep`: their
  staged copies. `--expect-flux-table-sha256` and `--expect-clip-prep-sha256` are unchanged.

**It changes no code.** No byte of `ll5d_b.py`, `ll5d.py` or the modules in `code_digests` (`ll5d_b.py:333-340`) changes,
so every product's `code_sha256` stays comparable. `check_pins` (`fd_1b_toys.py:157-164`) is unchanged. So are the
content digests the writer checks, and every other argument (truth, role, threads 32, items rule).

**It supersedes one clause of A2.** A2 §2 takes the archived id-1 argv and replaces `--items`, `--out` and `--manifest`,
"with `--expect-manifest-sha256` unchanged". Under A3:
- the reference argv for A2's new ids is the same tune's id-1 stat argv **as rerun under A3**;
- A2's wrapper then replaces only `--items` and `--out`;
- its rule "refuse if any other argument would differ" holds unchanged against that reference.

## 2. Why new pins, and why a new manifest

- **The pins bind literal paths and mtimes.** `check_pins` requires `pins["bank"] == str(--bank)` and
  `pins["detector_dir"] == str(--detector-dir)`, and each pinned file's `(st_size, st_mtime_ns)` to equal the record
  (`fd_1b_toys.py:159-164`). It runs when the world is loaded (`fd_1b_mc.py:383-387`, after the pins file's own digest
  check) and again before every item (`ll5d_b.py:312`). The old pins cannot pass at another path.
- **The manifest binds literal paths.** `ll5d.load_tdw_ref` checks the manifest against `--expect-manifest-sha256`
  (`ll5d.py:259-260`). It then looks up each of the six GEANT `tdw` files as `str(--bank / "<tag>_tdw.npy")`, refusing
  one that is not listed (`ll5d.py:263-267`). The old manifest cannot pass with a new `--bank`.
- **Both originals are protected,** so the route is staged copies (the ruling).

## 3. What is staged, and what checks each file

**The file sets.** The bank and the detector dump are staged whole, as they were when the references were made:

| set | files | where they are recorded |
|---|---:|---|
| bank, pinned | 669 (668 `.npy` and `cv.npz`) | the pins and the sf1 manifest |
| bank, listed but not pinned | 32: `GEANT_{Neutron,Pion,Proton}_{0,1}` × `{bkgw,tdw,wr,wt}` (24) and `Rvp1pi_{0,1}` × the same four (8) | the sf1 manifest only |
| detector dump, pinned | 32: the GEANT bands and `MinosEfficiency_{0,1}`, × `{bkgw,denom_nd,wr,wt}` | the pins (digests from the dump's receipt) |

The bank's 701 manifest lines are exactly the first two rows (computed from the committed files, 2026-12-07). The pins'
701 files are the first and third rows. **So the staged bank holds the bank's 701 manifest files, not only its 669 pinned
ones.** Three reasons:
- the writer reads the six GEANT `tdw` files from the bank (`ll5d.py:263-267`), and none of them is pinned;
- the GEANT bands' pinned files are in the detector dump, because `weight_files` places every detector band there
  (`fd_1b_toys.py:127-134`, `s1_assemble.py:57`);
- `model_bands` lists the bank by a glob of `*_bkgw.npy` (`s5p_nullexp.py:73-76`), so the directory must hold what it
  held in production. The dropped `Rvp1pi` band is then removed by `interaction_groups`, as before.

**What checks each input.**

| input | checked by the writer at every read | checked at staging and before the runs |
|---|---|---|
| the 668 pinned bank `.npy` and the 32 detector files | sha256 of the bytes loaded against the pins (`ll5d.py:281-289`, `read_pinned_npy` `:246-252`; `fd_1b_mc.py:402-407`) | sha256 and size equal to the old pin's |
| `cv.npz` (bank) | **none**: loaded under `check_pins`' size and mtime only (`fd_1b_mc.py:391`) | sha256 equal to the old pin's, at staging AND in the first fenced step (§5) |
| the six GEANT `tdw` files (bank) | sha256 of the bytes loaded against the manifest, and the reference's equal to `ll5d.TDW_REF_SHA256` (`ll5d.py:263-272`) | sha256 equal to the manifest line |
| the other 26 listed-not-pinned bank files | not read | sha256 equal to the manifest line |
| `--npz`, `--bkg` | the writer's constants (`fd_1b_mc.py:380-382`) | the same digests |
| `--flux-table` | `--expect-flux-table-sha256` (`fd_1b_mc.py:393-395`) | the same digest |
| `--prep` truth ratios | the committed F1 prep digests (`fd_1b_toys.truth_ratio`) | the same digests |
| `--clip-prep` | `--expect-clip-prep-sha256` (`ll5d_b.py:182-188`) | the same digest |
| `--flux-constraint` | **none**; the toys' nature draw reads it (`ll5d_b.py:263`) | sha256 `e38ad7d2…` (`FD-F0-DECLARATION.md:75`), at staging AND in the first fenced step |
| the new pins and manifest | `--expect-pins-sha256`, `--expect-manifest-sha256` | they are committed before any run (§4) |

So two inputs, `cv.npz` and the flux-constraint text, have no content check inside the writer. Their content rests
on the staging receipt and on the first fenced step's re-hash.

## 4. The new pins and the new manifest

They are made by limitation-resolver's generator (`make_new_pins.py` in the `ll5d_b` package, bound by sha256 in that
package) from three inputs: the committed old pins, the committed old manifest, and the staging receipt.

**The staging receipt.**
- It is a WALK of each staged directory: one row per file present, `path, size, mtime_ns, sha256`, all measured on the
  staged copy. It is not a list of the files that were meant to be copied.
- It also has one row for each other staged input in §3's table.

**Rules the generator enforces, each a refusal:**
1. The staged detector dir holds exactly the 32 pinned detector files, re-keyed. The staged bank holds exactly the 701
   files of the old manifest under the old bank path, re-keyed. Nothing is missing and nothing is extra.
2. Each staged file's sha256 equals its record: the old pin's for a pinned file (its size too), the old manifest's for
   a listed-but-unpinned bank file.
3. Neither staged directory is an original, nor lies under one of the 36 protected paths.
4. **The new pins** are the old pins with:
   - every path re-keyed (old directory → staged directory) and `bank`, `detector_dir` set to the staged directories;
   - each file's `sha256` and `size` the OLD pin's, and its `mtime_ns` the staged copy's;
   - `manifest_sha256` the new manifest's; `receipt_sha256` unchanged; schema `fd-1b-pins/1`.
5. **The new manifest** is the old one with every path under the old bank re-prefixed to the staged bank. Every digest
   is unchanged, and every other line is byte-identical. The six GEANT `tdw` lines are present at their new paths with
   the digest `ll5d.TDW_REF_SHA256`.
6. `relocation.json` records old → new for every pinned path, both directories, and the old and new sha256 of the pins
   and of the manifest.

**What is committed before any run:** the staging receipt, the new pins, the new manifest and `relocation.json`. The
binding names their sha256s. The new pins' and manifest's sha256s become `--expect-pins-sha256` and
`--expect-manifest-sha256` for every call.

**One pins file for the class.** Every rerun and every A2 id uses the same new pins, so every product records the same
`pins_sha256`. If the staged copies are lost or touched, `check_pins` refuses (an mtime changes). A re-stage makes a new
pins file. That is reported to the director and added by erratum, with its own receipt, before any call uses it.

## 5. The first fenced step (read-only, before any unfold)

This extends ENSEMBLE §1's first step, which checks existence, size and `mtime_ns` of every pinned file and the pins
file's sha256. A3 adds three things:
- the sha256 of the staged `cv.npz` against its pin, and of the flux-constraint text against `e38ad7d2…`;
- the six GEANT `tdw` files' sha256 against the new manifest;
- a call of the bound `ll5d.load_world` on the staged argv of one central item, which writes nothing. It runs the
  writer's own checks once:
  - the input, background, flux-table and pins digests;
  - `check_pins` at the staged paths;
  - the manifest digest and the six `tdw` lookups;
  - `interaction_groups` on the staged bank.

Any failure STOPs the class, and nothing is repaired in place.

## 6. C-RERUN under A3

- **One meta field may differ:** `pins_sha256`, which the meta records from `--expect-pins-sha256` (`ll5d_b.py:318`).
  The saved value must be the old pins' `5adcd576…` and the rerun's the bound new pins'.
- **It is accepted only if the relocation check passes:**
  - the new pins list exactly the old pinned files, re-keyed (701 = 669 + 32);
  - each file's sha256 and size are equal to the old pin's;
  - `receipt_sha256` is unchanged.

  This is ENSEMBLE §1's condition, made concrete. The entry belongs in ENSEMBLE §5 (i)'s relocation table (ibu-chi).
- **Everything else in C-RERUN is unchanged.** Arrays are bitwise with dtype and shape. Every other meta key is strict
  apart from the per-run fields. `input_npz_sha256`, `bkg_dump_sha256`, `flux_table_sha256` and `tdw_ref_sha256` are
  content digests and must be equal. The manifest's sha256 is not in the meta.
- **Any other difference** fails C-RERUN and STOPs the class. That includes a path string, if any meta held one.
- **A2's new ids have no saved product.** Their `pins_sha256` must equal the new pins' sha256 and the id-1 rerun's.

## 7. Premises and their evidence

| premise | evidence | if it fails |
|---|---|---|
| P1. Each staged file's content equals its record | the staging receipt, measured on the staged copies; the writer's per-read digests for every `.npy`; the first step's re-hash of `cv.npz` and the flux constraint | STOP before any unfold |
| P2. The unchanged writer accepts the staged argv | on the real committed pins and manifest, the generator's test re-keys every pinned file with each sha unchanged (synthetic staging). On real staged copies, the first step's `load_world` (§5), then ENSEMBLE §6's pilot, which must pass C-RERUN with only `pins_sha256` changed | STOP; the class does not start |
| P3. The staged mtimes do not move between pinning and the last call | `check_pins` before every item (`ll5d_b.py:312`) | fail closed: that call refuses; re-stage by erratum (§4) |
| P4. No other meta field depends on the input's path | C-RERUN's strict comparison itself | fail closed: STOP |

**The test the generator needs** (rule 1): it must pass on a simulated receipt equal to the REAL directories (the
manifest's 701 bank files and the 32 detector pins), and refuse on a receipt holding only the 669 + 32 pinned files.

## 8. Fences and STOP rules

- Staging is a fenced step (cov2d's ack, the director's GO). It reads the CFS set-3 copy on a data-transfer node, or
  retrieves from tape, and writes only to a fresh scratch directory. No login node reads CFS, and nothing is written
  to CFS or to a protected path.
- A file whose staged digest differs is not replaced from another source without a new receipt and the director's
  word.
- Every refusal in §4, §5 or §6 is a STOP, reported unrepaired.

## 9. Before binding

1. The generator, its tests (including §7's), and the staging step's receipt format, committed in the `ll5d_b`
   package and bound by sha256.
2. ENSEMBLE §5 (i)'s relocation entry for `pins_sha256` (ibu-chi).
3. A2 bound, or bound together with A3.

## 10. Left to the director, with defaults

| question | default |
|---|---|
| stage the bank's 701 manifest files, or only the 669 pinned plus the six GEANT `tdw` files | the 701, as in production (§3) |
| re-hash all 733 staged files in the first step, or only `cv.npz` and the flux constraint | only those two; the writer re-hashes every `.npy` at each read |
