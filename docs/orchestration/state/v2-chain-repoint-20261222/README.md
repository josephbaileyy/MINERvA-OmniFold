# The later-calculation chain with its upstream pins in a profile file

v2 step (STEPS67 section 4 item 1; director ruling V2-CHAIN-REPOINT-1222). Nothing here is a result.

## What it does

- `nd-unfolding/fd_chain_profile.py` runs `fd_cpl_addition.py chain`, `fd_vf_addition.py chain`,
  `fd_vf_addition.py block` and `fd_vf_p2.py p2` with their upstream paths and sha256 values read from a profile file.
- The tools are byte-unchanged. Their records carry their own `code_sha256`, and the V_F chain stops unless it rebuilds
  `vf_block.json` byte for byte, so an edit to `fd_vf_addition.py` would change v1's records.
- `nd-unfolding/profiles/v1.json` holds what the unchanged code holds: every module constant with a path or a digest in
  the 22 modules the chains and phase 2 import, the 14 input paths of `fd_cpl_addition.Paths`, and the 12 inputs its
  argv builders write inline, and the inputs six functions write in their own bodies.
- **Inputs written inside a function** (for example C_model's file in `prr_read.grade_matrices`) are set in the function's
  code object. A test reads every function of the 22 modules: each path or digest must be set by the profile, sit under a
  profile `FD` (`UNDER_FD`), be in a function no command runs (`NOT_RUN`, which stops if called), or be on a declared
  list with its reason.
- **Files opened for reading** follow two rules, whoever opens them. A v1 file the profile replaces stops the run. A file
  in this repository that the profile pairs with a digest must be those bytes.
- `nd-unfolding/fd_chain_compare.py` compares two runs of a chain byte for byte. It replaces only the run and deploy
  directories, and the digests of files already shown equal, and it lists each replacement.

## A v2 profile

1. `fd_chain_profile.py template --name v2 > nd-unfolding/profiles/v2.json`. Every value starts as `$todo`.
2. Give each value, or write `$carry` to keep v1's. A missing, unknown, `$todo` or differently shaped value stops the run.
3. Values that are one file or one digest in v1 must stay equal to each other. `split` names an exception and says why.
4. `machine` gives, for each command, the machine it runs on and the machine that made the readouts it reproduces
   (`fd_chain_profile.py machine` prints this one). The run stops unless both are the machine it is on. Reason: phase 2's
   `eav` control demands exact equality.
5. The chains also read some files at fixed places under a module's `FD`, so a new `FD` must hold them. The driver lists
   them in `UNDER_FD`. `check --files` looks for them and checks every committed (path, sha256) pair.

Order for v2: the V_F chain first reproduces the readouts without V_F and compares them with committed ones. So the 139
readouts, with and without C_PL5D (`cpl-chain`), must be committed first.

Not in a profile: label texts, output file names, and step time limits. They are the tools' own.

## Leaving steps out

tier3-design's correction to STEPS67, accepted by the director: v2 does not regrade `f0`, `f0b`, `f1`, `prr` or `rsn`, or
rerun `xk`. A profile says so in `omit`, one reason per step:

    "omit": {"f0": "...", "f0b": "...", "f1": "...", "figures": "...", "vatlas": "...", "prr": "...", "rsn": "...",
             "xk": "...", "eav": "...", "cr-verdict": "..."}

- `fd_chain_omit.py` edits the chain functions' text in memory. Each edit must find its text exactly once, or it stops.
  The tools' files do not change.
- `f0`, `f0b` and `f1` go together. `figures`, `vatlas`, `prr` and `rsn` go with them, because they read F0b's or F1's
  readout. For the figures, `fd_g_figures.py` needs an F0b readout made with the same matrix. A separate
  change will let the figures run without it.
- `cr-verdict` makes `cr`, with its 2D outcomes and their rule null. Every number stays.
- A v2 `p2` run stops unless it makes exactly the readouts that are not left out. `PROFILE.json` records `omit`,
  and the sha256 of the driver, of `fd_chain_omit.py` and of the base profile.
- **Phase 2 changes only the matrix in a committed record**, not its data or generator values. So a v2 `p2` run also stops
  if any record or matrix behind `gdefs`, `gch`, `gnat`, `gover`, `e2`, `e2sens` or `cr` is still v1's. The 139 records must
  be made first. This driver does not make them.
- **The director's rulings of 2026-12-22:** `e2` and `e2sens` stay dated 135 records, and v2 leaves out `gover` too. `omit`
  does not know these three yet, so until a later change adds them, a v2 `p2` run stops, as it should. `cr` keeps its
  numbers and gives no verdict.
- The pins of a left-out step still need a value: `$carry`. The chains still check those v1 files' bytes.
- With all four chain steps left out, the V_F chain has 36 steps, which took v1 58 s. The other ten took 581 s.

## What has been shown, and what has not

Fleet (x86_64, AMD family 25 model 17, python 3.12.16, numpy 1.26.4), base profile:

| part | through the driver |
|---|---|
| `vf_block.npz`, `vf_block.json` | v1's bytes |
| phase 2 vatlas, gover, cr | v1's bytes |
| phase 2 e2, e2sens, gdefs, gnat | the unchanged tool's bytes on this machine; both differ from v1's records in late digits |
| phase 2 eav, gch | the unchanged tool's stop on this machine, the same line |
| phase 2 prr, rsn, xk | not run: they need the 402 fetched files |
| the V_F chain, the C_PL5D chain | not run: they read inputs on /pscratch. Replayed instead, see Tests |

v1 ran phase 2 on macOS arm64 (`fd/receipts-vf/p2/P2-RECEIPT.md`). On the fleet the unchanged `fd_vf_p2.py` at
`06351d64` gives, against v1's records:

| readout | difference |
|---|---|
| eav | stop: `norm_sqrt_dCinvd` 0.42950522242110345, committed 0.4295052224211044 (control: exact equality) |
| gch | stop: chi2 relative 5.88e-11 (control: 1e-12) |
| e2 | largest relative difference 8.8e-8, outside `vf_patch` |
| gnat | 4.3e-9 |
| gdefs | 4.1e-9 |
| e2sens | differs; size not measured |

No control or tolerance was changed. These are recorded as they are.

## Tests

- `python3 -B nd-unfolding/tests/test_fd_chain_profile.py`: 52 tests.
- They include v1's own 214-file Phase 1 run rewritten as if it had run in another directory (equal), and the same with
  one chi2 changed by about 1e-13 (different, with every record that quotes the file).
- They replay both chains on the bytes v1's runs wrote. The steps that need /pscratch or NERSC's python are handed v1's
  output; every other step and every control of the chain runs, except the renderer's version check. With nothing left
  out, the steps are v1's. With the closure grades and the figures left out, the steps and the controls are v1's less the
  ones for those.
- `mutants_profile.py`: 54 mutants. The run was stopped after 41 because the machine was needed; all 41 were killed, each
  by a named test (`mutants-profile-1to41.txt`). A suite that reaches its time limit stops the run, so it can't count as a
  kill. Mutants 42 to 54 wait for a free slot (`--first 42`); their output goes in `mutants-profile-42to54.txt`.
- Both parts run on these bytes:

      087826a60440c1d411aa4d38a120e5c4182a6b75477c94cf0a39634cd26723fb  nd-unfolding/fd_chain_profile.py
      a51720899fc3ab026495e7fcec5838247dacc79fc521e94c6997bee3fa7cb295  nd-unfolding/fd_chain_omit.py
      f34cd1628d3b23e1c2ff3ea270676893188f805fe85437d25b7e530b22b10781  nd-unfolding/fd_chain_compare.py
      cd5991c08ee679b266ad1fa8224265dbfd65f7e41472162c3175d8c62ce7891f  nd-unfolding/tests/test_fd_chain_profile.py
