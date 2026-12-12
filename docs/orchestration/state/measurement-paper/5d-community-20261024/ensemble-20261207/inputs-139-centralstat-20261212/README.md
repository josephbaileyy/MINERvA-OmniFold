# inputs-139 central + stat addendum (the U-A lane 0, 1, 2, 3 and 5 background dumps)

The director's ruling (2026-12-12) on ibu-chi's central + stat 139 scope, option A: the 51 central/set-A members run
as 139 C-BIND reproductions of their U-A products, each on its own U-A lane's background dump (declaration D:162-164),
read at the path U-A recorded. C-INPUT matches by path suffix (`ensemble_common.match_input`), so a byte-identical
copy at another lane's path does not serve. `../inputs-139-20261211/inputs-139.json` names the dumps of lanes 4, 6 and
7 only. Lanes 0 and 1 hold new bytes. Lanes 2, 3 and 5 hold the bytes of pinned dumps (lane 2 = lane 4's d1ea28f5,
lanes 3 and 5 = lane 6's 18f3088b) at their own paths. The first draft had only lanes 0 and 1; ibu-chi's table build
found the other three (2026-12-12).

This directory adds the five as a NEW document, `inputs-139-centralstat.json` (`ensemble-inputs/1`, definition 139).
`inputs-139.json` is NOT edited, because the queued universes139 launch binds it (#2097), and a test checks it is
byte-identical to its version at the merge base with main.

| name (the C-INPUT path suffix) | sha256 | bytes | receipt |
|---|---|---|---|
| `eav139-u1a/lane0/out/bkg/bkg_dump.npz` | `6c7bebc50b0af24596a63233982c46a4886fbe9768094329208b917ea7b91d2d` | 16,017,222 | `binding-u1/receipts/fetch-ua-20261206/npz.manifest.txt:2` |
| `eav139-u1a/lane1/out/bkg/bkg_dump.npz` | `61f1da3502df073e28a179021bc354ec2ca10dac8b1b585142407a1cd0583ff6` | 16,017,222 | the same file, line 13 |
| `eav139-u1a/lane2/out/bkg/bkg_dump.npz` | `d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a` | 16,017,221 | line 24 |
| `eav139-u1a/lane3/out/bkg/bkg_dump.npz` | `18f3088bde7c18ecf8a15e62286ad44706571c55c4b3035666a4735ba2d42bef` | 16,017,221 | line 35 |
| `eav139-u1a/lane5/out/bkg/bkg_dump.npz` | `18f3088bde7c18ecf8a15e62286ad44706571c55c4b3035666a4735ba2d42bef` | 16,017,221 | line 53 |

The table is a view. The authority is the JSON, which `make_inputs_139_centralstat.py` builds from the receipt at a
revision: each sha256 is parsed from exactly one manifest line, never typed.

    python3 make_inputs_139_centralstat.py --rev HEAD --check     # PASS: the committed file equals the build
    python3 -m unittest test_inputs_139_centralstat.py            # 15 tests

## How it is consumed

ibu-chi's central-stat139 members pass `--reference` and `--read-pins`, never `--input-manifest` (the universes139
anchors' form), so the wrapper's one-manifest-per-member rule (`ensemble_data.py`) is not involved. The census reads
entries from BOTH documents. The test reads them together as the census does:
- the documents are disjoint by NAME (a sha256 may repeat: lanes 2, 3 and 5 are copies of pinned bytes);
- each of the eight U-A lanes' dumps matches exactly its own entry at its own lane's manifest sha256, in place and
  under a staged root;
- a dump path outside the eight lanes matches none.

The binding inventory row (binding_delta's tracked set) belongs to the CONSUMING package, ibu-chi's central-stat139 PR
(the director, 2026-12-12). This PR does not touch the inventory.

## Off-scratch copies

- **Off NERSC, now:** ibu-chi's U-A fetch on the laptop holds all eight lanes' dumps, at
  `~/eavail139-draft/u1a/connects/fetch-20261206/out/lane{0..7}/out/bkg/bkg_dump.npz`. Measured 2026-12-12T04:19Z with
  `shasum -a 256` and `stat`: each equals its lane's `npz.manifest.txt` line (sha256 and size), so every entry in both
  documents has an off-scratch copy off NERSC.
- **On NERSC:** a spec only, in `STAGE-SPEC-bkg-dumps.md`. One HPSS xfer job archives every dump path the two manifests
  name: the eight U-A lanes, five distinct byte objects, 128 MB. It extends `../inputs-139-20261211/STAGE-SPEC-d1ea28f5.md`,
  and it is built after this addendum lands, under the "139 inputs → HPSS by 2027-01-20" item (the director,
  2026-12-12). Nothing here has run.

## Checks

- Tests: 15 pass at this head.
- Mutants: 7 in-memory mutants of the builder, all killed (`mutants-inmemory-run1.txt`). They remove the base-overlap,
  one-line, hex and receipt-pin checks, drop lane 5, restore the first draft's sha-disjointness rule (which would
  refuse lanes 2, 3 and 5), or take the sha from the bytes column. On the first pass the
  hex mutant survived, because the receipt check refused it downstream; the test's mock now edits both views of the
  receipt and asserts the refusal message.
