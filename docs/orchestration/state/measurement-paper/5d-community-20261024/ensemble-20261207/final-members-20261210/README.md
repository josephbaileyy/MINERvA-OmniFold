# The FINAL-MEMBERS job (limitation-resolver, 2026-12-10)

**What it is.** limitation-resolver's members of ENSEMBLE §6's final same-code pilot:
- m5, m6, m7, each with `--class closure and coverage (F0, 8,545)`;
- m7b and m7g, class `model spread`;
- the run-period member **P**, `5b_ALL_b-_j-`, class `C_PL,5D`.

**Assignment and rulings (the director, 2026-12-10):**
- R3 assigned the job.
- R2: P goes through the launcher→child route.
- P is separable; it can also run alone.
- The read is codex-school's.

**This job stands between F0, the model spread and the periods and their array GO.** pilot-c already covers
s5p_numerics and s5p_universe (R1).

## What runs, and what this package adds

**On the node:** pilot-c's code, unchanged:
- `../pilot-c-20261209/run_pilot_c.py`;
- `sbatch_c.sh`;
- the pilot's `pilot_refs.py`;
- the rows of `../repilot-lr-20261209/tables/final-members.json`, in place.

`make_final_c.py` writes the rest. Each file is derived from a pilot-c file by asserted substitutions, and
`test_final_c.py` holds every changed line to a per-file allowlist (`DerivedDiffs`).

| file | from | what differs |
|---|---|---|
| `tables/carrier-members.json` | pilot-c `tables/pilot-members.json` | no attempts; a fifth `--input-root`. `run_pilot` needs exactly one table entry and one fence per job, and final-members.json has neither. |
| `tables/smoke-final.json` | `final-members.json` | m5, m6 and m7g only, with m7g moved to wave 2, so the smoke is one wave |
| `tables/period-members.json`, `tables/attempts/mP/argv.json` | generated only from the committed `period-stage/receipt.txt` | P's attempt and its own table step (below). **Not written yet: the stage has not run.** <!-- absence-ok: the stage is GO'd but not yet run; the generator writes these files only from its committed receipt --> |
| `check_input_roots_f.py` | pilot-c `check_input_roots.py` | ROOTS gains `ensemble-stage-20261208/inputs-periods` |
| `login_f.sh` | pilot-c `login_c.sh` | the modes; the tables; the five-root check; producer clones also for each table entry's commit (a guard: m6 already runs at the carrier's producer); the bound heredoc |
| `fetch_f.sh` | pilot-c `fetch_c.sh` | the kinds' PWs |
| `connect_f.sh` | pilot-c `connect_c.sh` | the modes; the smoke-pass lines each submit needs; the blinding scan's table dirs |

## Modes

| mode | roster | tables | QOS, TL | PW under `/pscratch/sd/j/josephrb/` | needs in `smoke-pass.txt` |
|---|---|---|---|---|---|
| `smoke` | m5, m6, m7g (1 wave) | smoke-final + carrier | debug, 0:30 | `ensemble-final-smoke-20261211` | — |
| `submit` | m5, m6, m7, m7b, m7g | final-members + carrier | regular, 1:00 | `ensemble-final-20261211` | `smoke PASS M=<M>` |
| `smoke-p` | P | period | debug, 0:30 | `ensemble-final-smoke-p-20261211` | — |
| `p-only` | P | period | regular, 1:00 | `ensemble-final-ponly-20261211` | `smoke-p PASS M=<M>` |
| `submit-p` | m5–m7g and P | final-members + period | regular, 1:00 | `ensemble-final-p-20261211` | both lines |

- Job prefixes are `enspilotf*`, so pilot-c's squeue gate, which refuses any queued `enspilot*` job, covers them.
- The P modes STOP at login until the P stage receipt is committed and the package regenerated.
- Their tables are empty strings until then (`Separable.test_p_modes_stop_without_a_receipt`).

**Use `p-only` if `submit` has already passed** (the director), not `submit-p`, which reruns m5–m7g.

**Same-M rule (pilot-c's).** A submit needs its smoke at the SAME M. The P receipt's commit regenerates
`login_f.sh` and the launcher, which gives a new M. So:
- if `smoke` and `submit` run before the receipt lands, P then needs `smoke-p` and `p-only` at the new M;
- if the receipt lands first, `submit` needs a fresh `smoke` at that M.

## P, the run-period member (R2)

- **The route.** P runs `ensemble_data.py --writer s5p_numerics`.
  - Its class is not a flag. The frozen roster row gives it: `RELEASE-MANIFEST.tsv:334`, C_PL,5D, `573effcb…`,
    95,555 B.
  - Its producer argv is the child argv that `fd_ct_period_inputs.run_unfold` itself builds. `make_final_c.py`
    calls that function, parsing the step row `fd/receipts-ct/5b/5b-inputs-steps.tsv:6` with the launcher's own
    `build_args` and reading the committed `check_ALL.json`. Only the function's process and file effects are
    stubbed.
  - The launcher and `s5p_numerics.py` are byte-identical between the 5B deploy `2c960659` and main.
  - The argv then gets two changes: the receipt's two inputs are re-pointed to the staged copies, and `--out` becomes
    `$OUT/product`. The result equals, token for token, the B-roster's literal child line
    (`drafts/B-roster.txt:27`; `PeriodTables.test_p_argv_is_the_launchers_child`).
- **Its inputs and reference** are staged beside each other in a fresh `ensemble-stage-20261208/inputs-periods`
  (`PERIOD-STAGE-SPEC.md`, `44ac9a21…`; cov2d stages it under the director's GO DIR-GO-PERIODSTAGE-20261210).
  - The wrapper refuses reads outside its `--input-root`s, and `--reference` counts as a read. So the reference is
    staged there too, not fetched to `refs/`.
- **The generator's refusals.** It refuses P unless:
  - the receipt's three staged digests are the spec's;
  - the argv's input pins equal the reference META's (C-PINS);
  - every `*.py` code digest in META hashes so at `2c960659`.
- **Its table entry** is its own table step, made from P's argv at producer `2c960659`.
  - The kinematics table follows the input npz, and `lat_ALL.npz` is not m1's `of_inputs_5d.npz`.

## Cost (EST)

Measured basis, pilot-c's submit (job 62947820, sacct): m5 458 s, m6 367 s, m7 792 s, the table step 18 s.

- **`submit`:** wave 2 is {m5, m6, m7}, wave 3 is {m7b, m7g}. That is about 1,620 s a pass, assuming m7b and m7g take
  about m7's 792 s.
- **`submit-p`:** P joins wave 2 (4 lanes). Assumed about m1's 770 s, the same input size; this is an assumption,
  not a measurement.
- **Margin:** TL 1:00 is about 2.2× either.
- **Charge:** the reservation is 2 × 1 node × 1 h = 2.0 GPU node-h. The expected charge is about 0.95 GPU node-h.
- **Smokes:** each smoke is one wave of at most about 800 s under debug's TL 0:30, reserving 1.0 GPU node-h.
- **The cap gate:** pilot-c's, unchanged. The reservation must be at most half the m3246_g balance (iris).

## Gates

These are pilot-c's, unchanged, in the order its README gives. Additions:
- the five-root input check at login;
- a submit's smoke-pass lines;
- the P modes' STOP without a receipt.

The preflight `lstat`s every read of every attempt before any sbatch. That includes m7g's `genie_mec.json` and
m5's `rho-genie_cv-F.npz`, which §6 asks to be checked before the submit. The wrappers then check their sha256 at
run time.

## Evidence (this directory)

| file | what |
|---|---|
| `check.txt` | `make_final_c.py --check`: OK |
| `tests.txt` | 26 tests, OK |
| `mutants.txt` | baseline 26 of 26; **24 of 24** mutants killed, each by its named test; the package restored byte for byte, and `--check` OK after |
| `syntax.txt` | `bash -n` on the three scripts; Python 3.9 parses every `.py` |

These ran at the commit that added the package, on a clean tree (named in each file). The tests call git, so they run
in the checkout, not in an archive.

**Off-package change:** `docs/orchestration/verify_receipt_artifacts.py` pins one more bare-token exemption, the
same kind final-members.json and pilot-c's smoke table carry. It is the pair (`tables/smoke-final.json` at
`a179bbdf…`, `.union.npz`): the side-file glob's tail, a cluster product, not a deliverable. File sha256 `1e318d63…`.
**For the director's approval** with this package.

## Files (sha256)

| file | sha256 |
|---|---|
| `make_final_c.py` | `8a3f8708546776ed4ef50808b48b95755cbe063eb373084d7c44262ba561f222` |
| `test_final_c.py` | `30cf07ee3a020fbc191e954698a97968e2ef98f5e8376502b5859fec11a0e114` |
| `mutants_final_c.py` | `521a89880315bea573466962c29dd9addad45bebd96c6b196996d61a65d01fa5` |
| `check_input_roots_f.py` | `a5a78fd207b2629602591b300d217bde6217ed52cb90e456e10fc3a272280f21` |
| `login_f.sh` | `ec2530cdc7026e1512faf282a8e9f82a51a796f41654b0d98b9b4231de384dda` |
| `fetch_f.sh` | `16d7078d57f1f7774a17d0b6f79a92751eed3a5e642bf67af8fa5aa3d7f16f80` |
| `connect_f.sh` (the launcher the GO names) | `5f6ac6eb2bf68390a8575bee24c56eba9c568f2dc077ec07b65ac0f63db19211` |
| `tables/carrier-members.json` | `736dec9d45632bb533323670491d7dd8dec60456268781c69f2a077971cb423a` |
| `tables/smoke-final.json` | `a179bbdf124afddcb44a505f34a2d7abc834fe3a69183c77142b2ec5dcbe0dbf` |
| `PERIOD-STAGE-SPEC.md` | `44ac9a21b74fe01681287580e51918ef00cd0c9c10e6f49c39767957725f85a9` |

## Commands (laptop, from this directory, on the director's GO for the launcher's sha and the mode)

    ./connect_f.sh <sha256 of connect_f.sh> <cov2d window token> smoke <M> [--check-only]
    ./connect_f.sh <sha256 of connect_f.sh> <cov2d window token> fetch smoke
    # commit the fetch and smoke-pass.txt ("smoke PASS M=<M>"), then:
    ./connect_f.sh <sha256 of connect_f.sh> <cov2d window token> submit <M>

After the P stage receipt is committed as `period-stage/receipt.txt`: run `python3 -I -B make_final_c.py`, commit the
regenerated files, and re-run the tests and mutants. That gives a new M, and the smoke-p / p-only or submit-p route
starts there.

## Open

- The P stage (cov2d's window) and its receipt.
- The second read (codex-school, gpt-6.2-sol, high; the director's routing) and its triage.
- C-COMPLETE on this job's roster, and the class validation it feeds: the reference-free leg (§6) is not part of this
  package.
