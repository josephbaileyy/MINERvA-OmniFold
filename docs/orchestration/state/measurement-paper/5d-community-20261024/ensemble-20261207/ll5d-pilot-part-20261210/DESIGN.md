# The LL5D pilot part: design and rulings (ens-build, 2026-12-10)

This is the build spec for this package. It records every ruling it follows: SCOPING.md, the director's rulings on
2026-12-10, and LR's owner rules. It authorizes no run. Line numbers are at main `3f3f0ad8`.

## Roster: four attempts, one job, all four in `pass_all`

| attempt | writer | what | in the launch gate |
|---|---|---|---|
| member 8 | `ll5d_b` | the toy named at `ENSEMBLE-DECLARATION.md:631` | named |
| member 9 | `ll5d_b` | `ll5d_ar23_central_T` (`:632`) | named |
| data central | `ensemble_data` / `s5p_numerics` | the `135` `data_b-_j-`, C-BIND against its tape copy (`RELEASE-MANIFEST.tsv:52`; `:646`) | unnamed |
| clipmean extra | `ll5d_b` | ONE of the four clipmean extras. It reads the 535 MB clip-prep npz (`ll5d_b.py:275-278`; `:349`), a path members 8–9 never exercise. Its MaxRSS and wall are recorded. | unnamed |

**Rulings:**
- `pass_all` requires all four attempts (the director, 2026-12-10). A failing data central or extra fails the pilot
  part, even though `pilot_part_gate` (`ll5d-launch-20261209/run_ll5d_launch.py:233-252`) names only members 8 and 9.
- Each attempt also runs a second time in a separate repeat job on ANOTHER node (C-REPEAT), as in pilot-c.

## Inputs read in place (the director, ruling 1)

- §8 run 3's ten endpoint side files, `ensemble-latredump-20261210b/main/<endpoint>/product/ensemble-union/*.union.npz`.
  They are read IN PLACE, with no copy.
  - Each read re-hashes the file and refuses on a mismatch with the sha256 committed in
    `lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out` (lines 246, 249, …, 273).
  - The receipt records each path and sha256.
- The MINOS `x01_scale` rescale is applied when Δ_b^∪ is formed, in C-LAT/C-SURR, as declared (`:476-479`). It is
  never applied to a side file.

## The driver: a copy of run_pilot_c.py (the director, ruling 2; LR, rule a)

- `run_pilot_part.py` is a copy of the FROZEN `pilot-c-20261209/run_pilot_c.py`.
  - Its whole-file diff against the original is committed.
  - An ALLOWLIST diff test recomputes the diff and fails on any hunk outside the listed change classes.
  - A mutant plants one hunk outside those classes, and the test must kill it.
- The records keep the gate's exact schemas and fields:
  - `ensemble-pilot-run/1`: `pass == "main"`, `pass_all`, `attempts[name].{member, rc, verdict}`;
  - `ensemble-pilot-c-repeat/1`: `pass`, `attempts[name].pass`.
- A test feeds the package's own record to the REAL `pilot_part_gate()` (imported from `run_ll5d_launch.py`), never to
  a re-typed copy of its checks (LR, the "power fixtures share the real pipeline" rule).
- Inherited unchanged: the `--gres=none` step launcher with its launch() refusal, and `check_packing.py` on every
  fetch. A FAIL is a STOP.

## C-LAT and C-SURR in the job: option (A') (the director, 2026-12-10)

The premise check belongs to this package. `:500-505`: "The per-toy 1e-12 is a PREMISE that the pilot package
verifies … If the pilot measures more, the bound is re-declared before production, not widened at grading". It is
declared verified only when all four ingredients exist.

- **Where it runs:** C-LAT and C-SURR run in the job, after the members, by IMPORTING the bound code at pinned
  sha256s:
  - tier3-design's grader functions, `v2_f2d_grade` `lateral_signs` / `surrogate_union` / `surrogate_c16_check`, at
    a sha that tier3 names;
  - the C-LAT code, `nd-unfolding/ensemble/ens_ll5d_lat.py`. It is currently marked "DRAFT … binds nothing"; who
    binds it is for LR.
- **This package writes no grader logic,** only the call site and a test that the call matches `ll5d_b.py:613`'s.
- **What the receipt records:** only per-check PASS/FAIL, the max-rel deviation and N.
- **What is sealed:** the grading-relevant arrays (X̂_B, the per-band shifts) go to a SEALED path on NERSC that the
  fetch excludes, honouring `:648`, "sealed until the bind".
- **A max-rel above 1e-12** is NOT a job failure. It is a STOP to the director, and the bound is re-declared.

**Prerequisites (the director is asking for them):**
- tier3 names the grader sha and its entry points;
- LR says who binds `ens_ll5d_lat.py`.

## Sequencing

- The smoke GO waits on the director's `a3_binding` record. LR and the director confirmed on 2026-12-10 that it is
  the §1 input-route binding `:631` holds members 8–9 on.
- Plan fields: this package MEASURES the walls, MaxRSS and sizes. The marking in SCOPING.md §3 stands.
  `array_max_concurrent` is proposed, with its basis, when the plan is bound (the director, ruling 3).
- Cost: ≈ 0.8 GPU node-h plus a smoke of at most 0.5 h, reserve ≈ 2 GPU node-h. Approved for planning (ruling 4).

## Build steps (EST lane hours, in SCOPING.md's message to the director)

1. `make_pilot_part.py`: the tables for the four attempts, plus the endpoint manifest (path and sha256 from the
   committed fetch). It is derived as pilot-c's `make_pilot_c.py` is, by exact substitutions with asserted counts.
2. `run_pilot_part.py`, with its diff, the allowlist test, the in-place endpoint reads and the C-LAT/C-SURR call site.
3. The shell side, from pilot-c's: `sbatch`, login, connect and fetch, plus the `hsi` staging (`central.tar`, the LL5D
   references) and the fetch's exclusion of the sealed path.
4. Tests, then mutants on a copy (nice 19), then a Copilot read, then hosted CI, then PR:head. After that, LR's owner
   read.
