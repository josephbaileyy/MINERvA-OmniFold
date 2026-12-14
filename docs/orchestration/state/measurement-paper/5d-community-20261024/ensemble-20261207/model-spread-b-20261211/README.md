# The MODEL SPREAD (B) package (limitation-resolver, 2026-12-11)

**What it is:** ENSEMBLE §7 item 1's array for the class `model spread`, 6 members.
- **Assignment:** the director, 2026-12-11. limitation-resolver owns the (B) class and its route, `pvl_unfold`.
- **Authorization:** it authorizes no run. The smoke and the submit each need their own director GO, naming
  `connect_ms.sh`'s sha256 and the merge commit M, inside a cov2d window.
- **Definition:** it runs `--definition 135`. The 135 reproduction is what this package and its tests are bound to.
  At 139, the class waits on order 3 and step 2k. 2k's PV prep makes new `pvl-ratio/1` JSONs, and its J1/J5 are
  these same six unfolds. A 139 table needs those ratio pins and the 139 inputs, and nothing in the route changes.

## The class

ENSEMBLE-DECLARATION.md's roster table: "model spread | 6 = the 2 closures (same digests as row 3) + 4 data-prior
unfolds | `SHA256SUMS.pvl_products:13-18`; `pv-ladder/tasks.tsv:26-31` | `pvl_unfold.main` | 0 / 1 | closures only".

| attempt | pv-ladder task (`tasks.tsv`) | mode, job | ratio | reference (`pvl_products.tar`) | wave |
|---|---|---|---|---|---|
| `ms_tune_v1` | `L-5D-PV_e_tune_v1` (:26) | data, J1 | `tune_v1.json` `13bb1eae…` | `dbe9a95e…`, 95,831 B | 2 |
| `ms_genie_mec` | `L-5D-PV_e_genie_mec` (:27) | data, J5 | `genie_mec.json` `8d0e0f42…` | `bdff9193…`, 95,841 B | 2 |
| `ms_nuwro` | `L-5D-PV_e_nuwro` (:28) | data, J5 | `nuwro.json` `38e47eb6…` | `caf6eee7…`, 95,849 B | 2 |
| `ms_gibuu` | `L-5D-PV_e_gibuu` (:29) | data, J5 | `gibuu.json` `52438000…` | `bdf33157…`, 95,807 B | 2 |
| `ms_closure_tune_v1` | `L-5D-PV_e_closure_tune_v1` (:30) | closure, J5 | `tune_v1.json` | `eb3e2188…`, 188,532 B | 3 |
| `ms_closure_nuwro` | `L-5D-PV_e_closure_nuwro` (:31) | closure, J5 | `nuwro.json` | `fff9030e…`, 188,455 B | 3 |

- **Templates:** the rows derive from final-members' `m7b` (closure, `L-5D-PV_e_closure_nuwro`) and `m7g`
  (data-prior, `L-5D-PV_e_genie_mec`). Both passed in production with class `model spread` (#2040: main, C-REPEAT
  and repeat all PASS).
- **What differs from the template:** only the task name, the vertex ratio (at its `prep-SHA256SUMS` digest), the
  product, stop and repeat names, and the reference. `make_ms.py` counts every changed token. `ms_genie_mec`'s argv
  equals m7g's, and `ms_closure_nuwro`'s equals m7b's.
- **Reference checks:**
  - every reference equals the frozen roster row (`RELEASE-MANIFEST.tsv` `c4b08f33…`, `model spread` ×
    `fine-grid unfold`) in sha256, bytes and location;
  - every reference also equals the referee archive's `SHA256SUMS.pvl_products:13-18`.
- **Shared values:**
  - producer `ee299e10`, m7b's and m7g's (the four data products carry one code record,
    `nd-unfolding/tests/fixtures/e2a1_real/committed_metas.json`);
  - inputs: the stage's `of_inputs_5d.npz` `07fccc1a…` and `bkg_dump.npz` `2addac8f…`;
  - `--estimator-seed 42 --threads 32 --iters 5`;
  - `--closure` on the closures only, as `sbatch_pvl.sh:76-83` builds the argv for every job.
- **Waves:** two, within `run_pilot.LANES` = 4.

## Files

| file | what |
|---|---|
| `make_ms.py` | the generator. It writes the class table, then calls final-members' `make_final_c.py`, imported and unchanged, with its module globals pointed here. `--check` exits 1 on any drift |
| `tables/model-spread.json` | the class table: 6 attempts, `ensemble-pilot-tables/1`, the classes all `model spread` |
| `tables/smoke-ms.json` | the smoke: `ms_tune_v1` and `ms_closure_tune_v1`, one wave. These are the two rows no earlier run of this route made |
| `tables/carrier-members.json` | final-members' carrier, made by the same function: pilot-c's table step and fence, no attempts |
| `login_ms.sh`, `fetch_ms.sh`, `connect_ms.sh` | final-members' login, fetch and launcher, made by the same functions. Modes `submit` and `smoke`; the period modes and their lines are removed |
| `check_input_roots_f.py` | final-members' five-root check, made by the same function |
| `check_presubmit_f.py`, `check_smoke_receipt_f.py` | final-members' files, byte for byte. The login runs the first from this directory, and the launcher pins the second |
| `test_ms.py`, `tests.txt` | 36 tests, and their output at the commit |
| `mutants_ms.py`, `mutants.txt` | the mutation check of `test_ms.py`: 39 planted defects over `make_ms.py`'s derivation and refusal lines; the whole suite's exit status decides each case (ops GO 2026-12-11, hub VM) |
| `binding-delta.txt` | the hash-binding inventory bump this package causes, +1: 383 -> 384 at its base, 463 -> 464 after #2084 (the table's `from` pin, final-members.json), with its power test. APPROVED by director-bailey 2026-12-11 (count taken from merged main) |

**On the node:** pilot-c's code runs UNCHANGED, as in final-members (`run_pilot_c.py`, `sbatch_c.sh`,
`pilot_refs.py`). The rows' writer is `ens_pvl_unfold.py`, the wrapper m7b and m7g passed with.

## Modes

| mode | roster | QOS, TL | PW under `/pscratch/sd/j/josephrb/` | job prefix | needs in `smoke-pass.txt` |
|---|---|---|---|---|---|
| `smoke` | `ms_tune_v1`, `ms_closure_tune_v1` (1 wave) | debug, 0:30 | `ensemble-ms-smoke-20261212` | `enspilotms` | — |
| `submit` | all 6 (2 waves) | regular, 1:00 | `ensemble-ms-20261212` | `enspilotm` | `smoke PASS M=<M> RECEIPT=… SHA256=…` |

**Rules carried from final-members:**
- **Same M:** a submit needs its smoke at the same M, and `check_smoke_receipt_f.py` binds the smoke's committed
  fetch receipt to its two jobs at M.
- **Job names:** the prefixes start `enspilot`, so the login refuses while any pilot job is queued.
- **Work dirs:** each PW is refused once it exists. None of final-members' or pilot-c's PWs is reused (checked).

**Cost** (basis: m7b and m7g took about 730–800 s each on a 32-CPU, 56G lane):
- the smoke is 1 wave (about 15 min) in two debug jobs, main and repeat;
- the submit is 2 waves (about 30 min) plus the table step, in a main job and a repeat job;
- held at full time limits: 1.0 node-h (smoke) and 2.0 node-h (submit).

## What it does not do

- The class verifier hook (`ensemble-class-manifest/2` from the submit PW's records) is not part of this package.
  The class manifest of these 6 is built after the submit's fetch.
- **Mutants:** `mutants_ms.py` ran on the hub VM under ops' GO (2026-12-11), label `lr-ms-b-mut1`, at ad943ea5:
  **39/39 killed**, 0 survived, 0 invalid; baseline 36 tests; restored and `--check` OK (`mutants.txt`).
- It does not make the 139 table (see above).
