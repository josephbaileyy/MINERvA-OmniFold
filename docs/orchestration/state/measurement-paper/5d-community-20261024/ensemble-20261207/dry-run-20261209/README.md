# ENS_DRY_RUN for the four (B) wrappers (LR's spec (a), 2026-12-09)

**Status (2026-12-09):** coded, tested and mutant-tested. The branch `lane/ens-dry-run-20261209` is stacked on
#1905 (the normalization revision). It is not yet reviewed and not yet granted CI.

## What it is

`ENS_DRY_RUN=1` runs a (B) wrapper (`ens_s5n_pseudo`, `ens_s5p_nullexp`, `ens_pvl_unfold`, `ens_ll5d_b`) exactly as a
normal run up to the writer's **first estimator step**, then stops.

- **The switch.** `ENS_DRY_RUN` unset gives a normal run. Exactly `1` gives a dry run. Any other value is refused.
  The rule is `ens_capture.dry_run_switch`.
- **Where it is read.** Each wrapper's `main()` reads the switch before `RunMode`, `preflight` or `load_modules`, so a
  refused dry run imports no producer module:
  - `ens_s5p_nullexp.py:174`
  - `ens_pvl_unfold.py:162`
  - `ens_s5n_pseudo.py:225`
  - `ens_ll5d_b.py:286`
- **The debug PW.** A dry run's OUT must lie under a debug PW, and a normal run's OUT must not.
  - A debug PW is the nearest directory, walking up from `Path(out).resolve()`, whose name matches
    `^ensemble-debug-[A-Za-z0-9_.+-]+$`.
  - It must hold a regular file (lstat, not a link) `ENS-DEBUG-PW.json` that parses as strict JSON
    `{"schema": "ensemble-debug-pw/1"}`.
  - A directory with the name but without the marker does not end the walk.
- **The stop.** `ec.DryRunStop` is a `BaseException`, so a writer's own `except Exception` cannot swallow it. It is
  caught only in `ens_capture.call_writer`, and it counts only if it is the capture's FIRST stop. A writer that
  catches the first stop and reaches a second hook is a STOP, not a PASS.
- **The end** (`ens_capture.dry_run_end`):
  - **PASS:** exactly one stdout line starting `DRY-RUN`, namely
    `DRY-RUN PASS reached-estimator writer=<WRITER> role=<run record role> product=<first expected product> step=<S>`
    with S one of `measured_side`, `refine`, `unfold` or `omnifold_loop`. It is followed by a JSON line
    `{dry_run, step, argv_sha256, producer_head, code_sha256}` (which does not start with `DRY-RUN`). rc 0.
  - **FAIL:** a writer that returns without reaching a hook prints
    `DRY-RUN FAIL no-estimator-hook writer=<W> role=<record role>` and a JSON STOP line, with rc `RC_STOP`.
  - **STOP:** a writer's `SystemExit` or exception before any hook keeps its JSON STOP line and `RC_STOP`, with no
    `DRY-RUN` line.
  - **Nothing written:** no `complete()`, run record, side file or SHA256SUMS. No regular file is written under OUT
    (directories may be).
- **The role.** The line's role is the role the normal run records (`mode.role`, from `RunMode.record()`):
  - s5n: `role_of`, which is bootstrap, data or pseudo;
  - s5p: expectation or null;
  - pvl: closure or data;
  - ll5d_b: `--role`.

  The tests assert, case by case, that the line's role equals the role in the normal run's record.

## The hooks (LR's closed list)

In a dry run, `UnionCapture.installed()` replaces four entries, each resolved as a module attribute at call time,
with a function that records the step and raises `DryRunStop`. It never calls the real function:

| step | replaced attribute | reached first by |
|---|---|---|
| `measured_side` | `s5e_trace.measured_side` | s5p `unfold_one`; pvl arm e (`measured_negweight`); ll5d_b central, seed, block, stat, control (both `setA_b1` and the others) and clipmean |
| `refine` | `s5n_pseudo.refine` | s5n `unfold_negweight` with template rows; ll5d_b toy with template rows |
| `unfold` | the capture's unfold target (`s5c_unfold.unfold`, or `pvl_unfold.unfold`) | s5n without template rows; s5n `bkg_mode purity` (`s5n_pseudo.py:422`); pvl arm c; ll5d_b toy without template rows |
| `omnifold_loop` | `onc.omnifold_loop` | the second net: nothing in today's chains reaches it before the unfold |

The originals are restored when the capture exits, stop or no stop. Each wrapper's `load_modules` asserts that its
modules are the ones the producer chain resolves:
- all four: `s5e_trace.s5n_pseudo is s5n_pseudo`;
- s5p and ll5d_b also: `s5p_numerics.s5e_trace is s5e_trace`.

The "reached first by" column is not read off the code. `RealPaths` in `nd-unfolding/tests/test_ens_dry_run.py`
runs the real producer functions with every estimator entry a tripwire and asserts which hook fires:
- `s5p_numerics.unfold_one`;
- `s5n_pseudo.unfold_negweight`, with and without template rows, and the purity call;
- `pvl_unfold` arms e and c;
- `ll5d_b.run_item` for every role, with the experiment builders stubbed.

## What runs for real before the stop

A dry run is the normal run up to the hook, so these happen for real:
- s5p's `ModelCache` and source factors (bank reads);
- `compose` and `signed_sample`;
- `via_noatime`'s private temporary copy, outside OUT, removed on exit (`fd_1b_mc.py:89-97`);
- the producer's `mkdir` of OUT:
  - ll5d_b: `ll5d_b.py:306`;
  - s5n: `s5n_pseudo.py:463` and `:477`;
  - s5p: `s5p_nullexp.py:308`.

These are directories only:
- pvl has no pre-estimator write;
- ll5d_b's atime JSON (`ll5d_b.py:324-325`) is written after the item loop, so a dry run never reaches it.

The tests assert that no regular file is left under the debug PW apart from its marker.

## Tests

`nd-unfolding/tests/test_ens_dry_run.py` has 14 tests, all OK. They use the stand-in writers of the wrappers' own
tests, and the real producer chains for `RealPaths`.
- **`DryRun`**:
  - **every role:** every wrapper and role (15 cases) gives rc 0 and the one PASS line. No estimator stand-in, omnifold
    loop or product write is entered, and nothing is written but the marker.
  - **switch unset:** the same argv runs normally and records the line's role.
  - **the step named:** each of `measured_side`, `refine` and `omnifold_loop` reached first is named in the line.
  - **switch values:** `true`, `0`, empty, `yes`, `1 ` and `01` are refused. A dry run outside a PW and a normal run
    inside one are refused.
  - **PW negatives:**
    - no marker;
    - the marker under another name;
    - the wrong schema;
    - an empty token;
    - a marker that is not JSON;
    - a linked marker;
    - a named directory without a marker, which does not end the walk.
  - **refused before import:** the refusal comes before any producer import, in all four `main()`s.
  - **writer behaviour:**
    - an argparse `SystemExit` keeps its STOP;
    - a return without a hook is the FAIL line;
    - a writer's `except Exception` cannot swallow the stop;
    - a swallowed first stop followed by a second hook is refused.
  - **capture internals:** a dry run without `s5e_trace` is refused, and the hooks are restored after the stop.
- **`RealPaths`:** the hook that fires first, per call chain (the table above).

The eight existing ensemble suites still pass on this branch (235 tests).

## Mutants

`mutants/mutants.py` holds the mutants, and `mutants/run.py` runs them:
- the runner takes one frozen `git archive HEAD` snapshot of the tracked `nd-unfolding/` and `2d-unfolding/` `*.py`;
- each mutant gets a fresh copy of that snapshot, so the live tree is never mutated;
- it uses one job at nice 19.

The set is a BASELINE plus 24 mutants (the four D4 and the four D10 mutants count one per wrapper):
- **LR's seven:**
  - D1: the stop after the first write;
  - D2: a stop with ENS_DRY_RUN unset;
  - D3: the PW name accepted without the marker;
  - D4: the PASS path running `complete()`, in each wrapper;
  - D5: no refine hook;
  - D6: no measured_side hook;
  - D7: firing on the unfold only.
- **The rest:**
  - D8: no omnifold_loop hook;
  - D9: `DryRunStop` an `Exception`;
  - D10: the switch read after the imports, in each wrapper;
  - D11: `true` accepted;
  - D12: a normal run under a PW;
  - D13: a linked marker;
  - D14: s5n's line role not the record's;
  - D15: the hooks not restored;
  - D16: a later stop accepted;
  - D17: the FAIL path exiting 0.

Results:
- **`mutants/mutants-dry-run3.txt`, at `f1995530`:** baseline PASS (14 tests), and 24 of 24 killed, each by the test
  written for it (the file names them).
- **Runs 1 and 2 are VOID.** Their baseline failed in the copy:
  - run 1 (`mutants-dry-run1.txt`, committed) had no `LR_REPO`;
  - run 2 (stopped by PID, no output) had no `clip_probe2` module, which `fd_1b_c2` imports from `fd/receipts-cov2d/clip/`.

  The runner now sets `LR_REPO` to each copy, archives that module too, and aborts on a failed baseline.
