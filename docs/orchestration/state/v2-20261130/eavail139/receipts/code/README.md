# EAVAIL139 code package: receipts (2026-11-30)

The package follows `../../EAVAIL139-CODE-DESIGN.md` (d1, reviewed by the director) under `../../EAVAIL139-DECLARATION.md`.
Nothing here ran on NERSC.

## Mutation campaign (`nd-unfolding/eavail139_mutation.py`)

Each run used a fresh, clean, detached worktree at the head named below. Settings: serial, `nice -n 19`, BLAS/OMP
threads 1, the control run first, a sha256-verified restore after every mutant. Each run had the director's GO.

| run | runner sha256 | head | mutants | result | status |
|---|---|---|---:|---|---|
| 1 | `4f7d14af…3144fd5` | `0a63ee66` | 43 | 42 killed. `P_ACCEPTS_V2_LOOP` survived: its test passed the v2 dump, so the dump-mass refusal fired first and masked `open_source`'s check. Fixed in `6dc456c8` | superseded (`mutation-1-superseded.*`) |
| 2 | `4f7d14af…3144fd5` | `6dc456c8` | 43 | 43 killed, tree clean | superseded by run 3 (`mutation-2-superseded.*`) |
| 3 | `2785a5bf…fd94ae90b` | `1f4f8920` | 49 | **49 killed, tree clean** (20:04:43Z to 20:16:57Z) | **the receipt** (`mutation-3.*`) |

Run 3 adds six mutants for Grok read 1's fixes (`../../reads/grok-1/DISPOSITION.md`).

The runner's docstring declares three non-mutations, each with its reason:
- MP-2's marker guard, which runs only on NERSC's pinned files;
- the float32 rounding helper, whose mutant would be equivalent to numpy's cast;
- `_eavail_index`'s pair check, whose mutant would be equivalent behind `shift_eavail_gev`.

## The independent read

Grok read 1: `../../reads/grok-1/`. The verdict was 0 BLOCKER, 0 MAJOR, 2 MINOR and 4 NIT, and every finding was
accommodated.

## Tests

`tests.txt` is the eavail, rdx and P4 suites at the final head, run with the local PyROOT venv (ROOT 6.36). The ROOT
tests probe ROOT in a fresh process, so another test's stand-in ROOT module cannot make them skip silently. The result was 131
passed and 1 skipped (`test_rdx.py:881`, which skips on main too).

The patched-v1-equals-native-v2 tests run the real producers on stub omnifiles written twice from the same final
states, once as a 135 MeV loop and once as a 139.57 MeV loop:
- the producers are `nn_dump_inputs`, `s5c_dump_bkg`, `s5p_input_dumps` detector, `sweep_bank_5d --dump` and
  `unfold_nd`;
- every array is bitwise equal except the E_avail truth column, which may differ by at most 1 float32 ulp (D6), and
  the truth histograms, which must agree to rtol 1e-12.
