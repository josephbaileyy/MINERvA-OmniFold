# ENSEMBLE's DEF=139 input manifest (`inputs-139.json`)

The declaration's `inputs-139.sha256` (ENSEMBLE-DECLARATION.md §0.1, lines 66-67; C-INPUT, line 145). It is written
in the format the wrapper reads, an `ensemble-inputs/1` JSON (`nd-unfolding/ensemble/ensemble_common.py`,
`input_manifest`), as the refree leg's `refree-leg-20261210/inputs/inputs-139.json` is. Ordered by the director,
2026-12-11 (the 139 path, item 2(a)). ibu-chi's (A) package consumes it in its 139 mode.

- **Built, not typed.** `make_inputs_139.py --rev REV --write` derives every entry from committed receipts.
  `--check` rebuilds and compares. Built at `043152de3dd976dcc0a8f8f85d5cd07e94f5a586`: 706 inputs.
- **Tested against the real consumers.** `test_inputs_139.py` (13 tests) runs `ensemble_common.input_manifest`
  (139 parses, 135 refuses), `check_receipts` on all 706 entries, and `match_input` on every universes read in two
  layouts (below). It also plants a receipt without the pin, a null receipt, an unverified bank file and a bank file
  verified at two shas, and each is refused.

## What it covers

The four classes whose 139 inputs exist (declaration lines 169-170): central, stat, seeds and universes.

| entry | sha256 | receipt (an EAVAIL139 binding receipt holding the sha) |
|---|---|---|
| `eav139-b1-run2/out/of_inputs_5d_v2.npz` (A1) | `3fcf34c2…` | binding 1 run2 fetch `manifest.txt` |
| `eav139-u1a/lane4/out/bkg/bkg_dump.npz` (the designated dump, declaration line 163) | `d1ea28f5…` | U-A fetch `npz.manifest.txt` (line 46) |
| `bank_v2/cv.npz` (binding 1's patched CV) | `a91ada46…` | binding 1 `cv.npz.eavail139.json.txt` (`cv_sha256`) |
| `eav139-u1a/lane6/stage/flux_integral_universes_MEFHC.root` (unchanged by the definition) | `5eecae84…` | U-A lane 6 stage `….root.eavail139.json` |
| `bank_v2/<f>` × 668 | each file's verified sha | the U-A or U-C `steps.json` whose `verify` step matched it |
| `bank_detector_v2/<f>` × 32 | the same | the same |
| `eav139-u1a/lane6/out/bkg/bkg_dump.npz`, `eav139-u1a/lane7/out/bkg/bkg_dump.npz` (the C-ANCHOR dumps) | parsed from the receipt's line for each path | U-A fetch `npz.manifest.txt` |

The universes rows are every file the 175 universes read at 135 (the arrays-a table's `read_pins` and
`reads_receipted`, 704 paths), mapped `bank/` → `bank_v2/` and `bank_detector/` → `bank_detector_v2/`. Each bank file
was verified by a U-A or U-C step at exactly one sha. For 692 files that sha equals the 135 one: binding 1 copied them.
The 8 `*_denom_nd.npy` detector denominators differ: binding 1 recomputed them at 139, as its record lists under
`changed`. A test checks that exactly those 8 differ.

## Decisions here, for the readers to check

- **Names are path suffixes** as the inputs sit on eav139's pscratch work dirs. The three fixed entries carry the
  refree leg's in-place names, which its 139 members ran with. Every bank entry is `bank_v2/<f>` or
  `bank_detector_v2/<f>`. So the manifest serves both reading in place and a staged copy that keeps the same RELATIVE
  paths (from `/pscratch/sd/j/josephrb/`) under its own root. A test resolves all 704 reads in both layouts. Where
  the inputs sit at run time is not decided here; it belongs to the (A) package's 139 mode. (Bare file names are
  refused by the receipt-artifact gate, which reads them as citations of untracked files.)
- **One background dump for every production member,** the designated `d1ea28f5…` (declaration lines 162-165).
  **Plus the two C-ANCHOR dumps** (the director's D1, 2026-12-11): the 7 U-A universes also run as 139 reproductions
  of their U-A products, bit for bit, each on its own lane's dump (line 162). Lane 6 made S1_CV, Flux_0, Flux_99 and
  2p2h_0; lane 7 made MaCCQE_1, FrAbs_pi_0, MinosEfficiency_0 and GEANT_Neutron_1. Their shas are parsed from the U-A
  fetch manifest, not typed. The three dump names are lane-qualified, so each of lanes 4, 6 and 7 matches exactly its
  own entry, in place and staged. Any other lane's dump path matches no entry and is refused (tested).
- **Only the files the 135 run read.** C-INPUT pins files and needs no directory census for the data wrapper
  (`ensemble_data.read_pins_by`), so the bank's unread files are not listed.

## Not covered

Laterals, C_resp, run periods and model spread. Their 139 inputs wait on binding 2, on P's revision then U-B, and on
order 3 and step 2k (declaration lines 171-175). The off-scratch copy of the designated dump is specified separately in
`STAGE-SPEC-d1ea28f5.md`.
