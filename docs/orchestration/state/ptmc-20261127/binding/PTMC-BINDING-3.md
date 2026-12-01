# PTMC-BINDING-3: the scorer's central-marker constant, re-pinned for the re-score (DRAFT for the director, 2026-12-01)

**Drafted by** ibu-chi, at the director's request. It takes effect when the director merges it. The re-score then
needs the director's GO. It is local and needs no NERSC connect.

**Why.**
- The score of 2026-12-01 STOPped on `C-D4: the committed central marker's sha256` (`../receipts/score-20261201/`).
  The scorer's `CONST["CENTRAL_MARKER_SHA"]` held `929d0e78…`, the sha of `c2_central.npz` that the marker records
  inside itself. It should have held the committed `c2_central.done`'s own sha, `ec421654…`.
- The wrong value came from the declaration's §1 cell, which is now corrected in place with an erratum.
- **This is an input-integrity constant, not a decision rule.** No score output existed when it was changed. The
  STOP produced no `score.json` and nothing was classified.

**The code: #1579**, merged at **M‴ = `436baaa0ee93cbe3e98960e43637591679c881d7`**. Receipts are in
`../receipts/binding3-code/`.
- the one constant, plus a comment;
- `test_ptmc_real_pins.py`: the committed-file pins against the real files, CONST unpatched, with the inverse check;
- `ptmc_preflight_inputs.py`: the scorer's own input checks, PASS/FAIL only, cross-checked against the scorer;
- mutation run 2: 7/7 killed;
- Grok read 1, with its disposition;
- ci_local 43/45, with two environment pip steps accepted by the director.

## What is bound

| file | sha256 | how |
|---|---|---|
| `2d-unfolding/ptmc/ptmc_score.py` at M‴ | `5d33323a0ee290deb6d528d62d5918d8ecadcf382a640f94bf36089e230e3003` | #1579 |
| `2d-unfolding/ptmc/ptmc_preflight_inputs.py` at M‴ | `63525ef2d75c7345d057cf3daf438f8214d5295973f42e5c33ad4b3448e9e21b` | #1579 |
| `launch/bound/PINS-B3.json` | `ce55ce6689536493b33286df02b2ab6751d3be9170064ae9679e276df3d25672` | `write_pins_json.py --repo <M‴ checkout> --merge M‴ --tree <S2's built tree> --make-tree-log <S2's make_tree.txt>` (`write_pins_json-B3-output.txt`) |

**PINS-B3.json against BINDING-2's `PINS.json` (`bf7a95af…`).**
- The key sets are identical, and **exactly one value differs**: `own["ptmc_score.py"]`, from `5c075cad…` to
  `5d33323a…`. Every other value was recomputed by the tool and agrees.
- `write_pins_json`'s own checks passed:
  - the tree equals make_tree's listing (8/8);
  - the driver is `PTMC_SHA` `b5c1c9f0`;
  - the config's staging root is `$R/stage`;
  - roounfold is `LIB_SHA` `0b34e1e3`;
  - rows equal CONST, `ptmc_run` and `ptmc_remote`;
  - the join pin agrees.

**Why a new file, not an edit of `PINS.json`.** BINDING-2 binds `launch/bound/PINS.json` at `bf7a95af…` by path and
sha. Writing BINDING-3's pins beside it keeps that binding true: the NERSC steps ran under it. The bound
`ptmc_remote.sh`, `ptmc_launch.sh` and `PINS.txt` are unchanged. They bind NERSC steps that are all complete, and none
of them pins the scorer.

**The self-check** (`selfcheck-B3-output.txt`): `selfcheck_pins.py` at M‴ with PINS-B3.json and the bound PINS.txt,
**now with the real fetched rows file**. BINDING-1 had used a labelled stand-in. 5 of 5 ok:
- `check_bytes` PASS;
- a flipped tree digest STOPs, and a flipped own digest STOPs;
- the rows pin equals CONST;
- PINS.txt's make_tree.sh equals the own value.

## The steps after the merge

1. **The pre-flight on the real fetched inputs:** `ptmc_preflight_inputs.py` at M‴ with `--pins PINS-B3.json`. It
   is run and committed before the re-score. It must print PASS on every line; any FAIL means no re-score.
2. **The re-score:** the same fetched tars, rows and built tree, the scorer at M‴, `--pins PINS-B3.json`, and a new
   empty output directory. Its command goes to the director first. Whichever rc comes is taken, with no retry and no
   edit. Everything is committed before it is interpreted.

**CANNOT AUTHORIZE:** any NERSC connect, any change to a decision rule, reading, statistic or classification, or a
re-score without the director's GO.
