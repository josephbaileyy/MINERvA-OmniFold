# ENSEMBLE pilot: the pre-registered readout, and the post-fetch C-RERUN for members 5–7 (ibu-chi-squared-issue, 2026-12-09)

**Written and committed before any pilot result was read.** The pilot (`../pilot-20261208/`, run at M `ac0f44df`,
jobs 62899491 main and 62899492 repeat) was still in the GPU queue when this was written. The readout reads the
committed fetch OUT, so it runs as soon as that OUT lands.

It applies the bounds of ENSEMBLE-DECLARATION.md rev 4.4. It changes no bound and no verdict rule, and it adds none:
everything it reads is §5 and §6.

## Which run binds (the director, 2026-12-09)

This pilot is NOT the binding validation. Neither is limitation-resolver's m5–m7 re-pilot. Both are early real-data
signals.
- The reference-free mode needs changes to `ensemble_data.py` and `ens_capture.py`: ens-build drafts them and LR
  co-signs.
- After those merge, a FINAL same-code validation pilot reruns every class whose code changed (members 1–4 included),
  plus the reference-free leg (§6).
- That final pilot is production's C-SAMECODE reference (§0.1).

A PASS here therefore binds no production array. A FAIL here is still a finding, reported unrepaired, and it goes to
the code that the final pilot will run.

## Verdicts

The declaration (§6) says "PASS only if every control passes".

<!-- absence-ok: pre-registered verdict rules and declared gaps for a run whose result is not yet read; they state what the readout will check, not that a result does not exist -->
| group | rule |
|---|---|
| members 1–4: `m1-float32`, `m1-float64`, `m2-float32`, `m3-float32`, `m4-float32` | PASS if every gate of each attempt is PASS. FAIL if any gate is FAIL. They are judged on this run (the director, 2026-12-09). |
| members 5–7: `m5`, `m6`, `m7` | FAIL if any gate is FAIL. Otherwise INCOMPLETE, never PASS, because C-UNION (b) is not run (see the gaps below). They pass only on limitation-resolver's re-pilot (`repilot-lr-20261209/`), which has C-UNION (b) in the run path. |
| the pilot | FAIL if either group fails. Otherwise INCOMPLETE until members 5–7 pass. |
| Joseph's precision rule (§6) | If `m1-float32`'s C-F 16-cell max rel exceeds 1e-9, the campaign stores float64. Otherwise float32 stays. The readout prints both passes' values. |

Exit codes: 0 PASS, 3 FAIL, 4 INCOMPLETE, 2 a refused receipt. A FILE block whose printed bytes do not hash to the
digest printed with them is refused.

## What "reproduces its saved result" means, per member

<!-- absence-ok: pre-registered verdict rules and declared gaps for a run whose result is not yet read; they state what the readout will check, not that a result does not exist -->
| member | writer | saved result | the reading |
|---|---|---|---|
| 1 (`m1-float32`, `m1-float64`) | `s5p_numerics` | committed `s1_assembly/data_b1_j101.npz` `95a9f09c…` | C-BIND, in the job (`run.json` `controls["C-BIND"]`). (1) The same members, every non-meta array bit for bit (dtype and shape), `meta_equal_minus_per_run` **true** (`check_rerun` lets an absent meta through as `None`; the readout does not) and no per-run key on one side only. (2) The captured `xs` equals the remade `xsec_flat` bit for bit, with its shape. (3) No lateral pin change. |
| 2 (`m2-float32`) | `s5p_universe` | committed `S1_2p2h_0.npz` `6f2d72b5…` | as 1, after the declared relocation of `bank` / `flux_universe_file` (§5 (i)) |
| 3 (`m3-float32`) | `s5p_universe` | committed `S1_Flux_0.npz` `17e87273…` | as 2 |
| 4 (`m4-float32`) | `s5p_universe` | committed `S1_MinosEfficiency_0.npz` `cddecf18…` | as 2 |
| 5 (`m5`) | `s5p_nullexp` | HPSS f0b `cal_GENIE_2_12_10_CV_s1220000.npz` `152616be…` | C-RERUN, post-fetch (`pilot_rerun.sh`). The wrapper's own `rerun-check` (`ens_capture.rerun_check`) does `check_rerun` as for 1, then the §5 (ii) path fields `hypothesis.path` and `alternative.path`: excluded only where both metas carry the same `sha256`. The saved file's sha256 must be the table's `reference_tape` digest. |
| 6 (`m6`) | `s5n_pseudo` via `s5e_candidate` | HPSS f0b `nominal_a0_s800000.npz` `f4f236b7…` | as 5, with no path fields |
| 7 (`m7`) | `pvl_unfold` | HPSS f0b `L-5D-PV_e_closure_nuwro.npz` `fff9030e…` | as 5, with the path field `ratio_file` beside `ratio_sha256` |

## The other gates, with their bounds

Each gate is read in both passes. Every bound is §5's, and each record's own `rtol` must equal it.

<!-- absence-ok: pre-registered verdict rules and declared gaps for a run whose result is not yet read; they state what the readout will check, not that a result does not exist -->
| control | members 1–4 (float32 / float64) | members 5–7 |
|---|---|---|
| record | `verdict` PASS, no `validation_error`, the attempt's dtype | `refused` null, `writer_rc` 0, last stdout line `{"ens_<w>": "PASS"}`, `module_origins_after.pass`, definition `135`; exactly one RUN record |
| C-FRESH | pass, `omnifold_loops` 1, `unfolds` 1 | one side file, for the attempt's product; `complete` 1 of 1 |
| C-F | fine ≤ 1e-6 / 1e-12; 16 cells ≤ 1e-9 / 1e-14; zero cells exact | — |
| C-SELF | ≤ 1e-9 / 1e-14; float64 also `xsec_bit_for_bit` | — |
| C-FLOW | unfolded and prior ≤ 1e-12; rows = pass_truth; index in range | — |
| C-KEY | row set equal; ordered weights equal; fine sums ≤ 1e-6 / 1e-12 | — |
| C-UNION (a) | ≤ 1e-12, every sliver pair ≤ 1e-12, zero cells exact | result and (where present) truth: ≤ 1e-12, zero cells exact |
| C-UNION (b) | ≤ 1e-12 | **NOT-RUN** (declared gap) |
| C-IDX | pass, `n_inside` > 0 | result and truth pass |
| C-READBACK | pass, with the side file's sha256 | `link` pass, with the side file's sha256 |
| C-ENTRY, C-FILE, C-ROW, C-GRID, C-LINK, C-PINS | pass | — |
| C-COMPLETE | `ensemble_data.done` PASS; `SHA256SUMS` has exactly the product, column, side file and `run.json`, each equal to the fetch MANIFEST's digest; the done marker names that `SHA256SUMS` | the MANIFEST's product and side digests equal the record's |
| C-DRIFT | C-BIND and C-F PASS; the step argv starts `srun --exact -n1 -c 32 --mem 56G`; the job's sacct AllocTRES holds `gres/gpu=4`; the record's node is the job's NodeList | the same, on C-RERUN (main pass); NOT-RUN while C-RERUN is |
| C-REPEAT | `c-repeat.json` pass. Each attempt: both steps `[0, PASS]`, `jobs` = [62899491, 62899492], two named and distinct nodes, ≥ 1 product (pass, `meta_equal_minus_per_run` true), ≥ 1 bitwise file, each pair equal **and** equal to the two passes' MANIFEST digests | as members 1–4 |

The whole receipt must also hold:
- ssh rc 0 and `end=… rc=0`;
- the fetch's job ids equal the submit's `SUBMITTED` line;
- both jobs on `m3246_g` (the submit's `scontrol` lines);
- both jobs `COMPLETED 0:0`;
- both `pilot-run.json` with `pass_all` true.

A record that is missing where a job should have written one is a FAIL, never NOT-RUN.

## Declared gaps, recorded before the result (the director's rulings, 2026-12-09)

<!-- absence-ok: pre-registered verdict rules and declared gaps for a run whose result is not yet read; they state what the readout will check, not that a result does not exist -->
- **m5–m7 C-RERUN.** The pilot jobs do not run it: the wrappers' `run` mode passes the reference only to the code
  guard (`ens_capture.guard_or_refuse`). It runs after the fetch, by `pilot_rerun.sh` (ruling (a)). Until then it reads
  NOT-RUN.
- **m5–m7 C-UNION (b).** `ens_capture` has no published-grid check, and it cannot run after the fact: it needs the
  captured rows, which exist only inside the writer process (ruling (b), updated after limitation-resolver confirmed
  it). It is NOT-RUN in this pilot.
- The production fix for both is limitation-resolver's: C-RERUN and C-UNION (b) go in the run path, then the m5–m7
  re-pilot runs.

## Measures (not gates)

- per attempt and pass: the step wall, `seconds_producer`, `seconds_unfold`, `seconds_write_column`,
  `seconds_write_union` and `peak_rss_kib`;
- per wave: whether its steps overlapped. This is read 1's GPU GRES serialization risk;
- sacct per job and step;
- queue wait:
  - from the fetch alone, `queue_wait_fallback_s`, which is NOT a bound: main's Start minus the login's `end=`
    understates its wait, because `end=` comes after the main job's release; the repeat's is its Start minus main's
    End. Use `queue_wait_s` when it is present;
  - with the rerun OUT, measured: Start minus Eligible, from its `sacct … Submit,Eligible`.

## The post-fetch C-RERUN connect (ruling (a))

`connect_rerun.sh` is `connect_pilot.sh` at `ac0f44df` with these changes only:
- one mode, `rerun`;
- its script pin;
- the walls: 900 s locally and `timeout 600` remotely.

The gates, the snapshot and the step are unchanged. It sends `pilot_rerun.sh` as `bash -s rerun`, which does this,
in order:
1. `squeue --me --start` and `sacct -X -j <main>,<repeat> -P -o JobID,JobName,Submit,Eligible,Start,End,State,ExitCode`,
   for Joseph's queue estimate (the director);
2. checks the wrapper clone: clean at M, with the five files it imports at their M digests;
3. creates `PW/rerun/` exclusively;
4. per member, runs `ens_<w>.py rerun-check` on `PW/main/<att>/<product>` against `PW/refs/<member path>`, with a
   manifest of the table's reference digest.

It reads pscratch only: never CFS, never HPSS, never `.tape`. Its only write is `PW/rerun/`.

Delta read 1 (codex-school, `read-1/`) found it NOT READY: three blockers (containment, a git index refresh, cached
bytecode) and four non-blocking items. All are answered in `read-1/DISPOSITIONS.txt`:
- every path is resolved and must stay under PW's resolution, with no `.tape` and no CFS;
- git runs with `--no-optional-locks`;
- python runs with `-X pycache_prefix` at a path that is never created, and prints the files it loaded;
- each member prints its remade and saved sha256 (`rerun-input …`). The readout requires these to be the fetch
  MANIFEST's digest and the pinned reference, and requires the helpers to have loaded from the deploy's wrapper
  clone.

    connect_rerun.sh <its sha256> <cov2d token> rerun [--check-only]

## Commands

    python3 -I readout_pilot.py --fetch <fetch OUT> --submit ../pilot-run-20261208/submit-20261209T004757Z \
        --tables ../pilot-20261208/tables [--rerun <rerun OUT>] --out <readout.json>
    python3 -B test_readout.py        # 36 tests, on synthetic receipts; one runs the REAL pilot_fetch.sh
    python3 -B test_rerun.py          # 17 tests; the real wrapper files at M on synthetic products. The 2 Launcher tests
                                      # run on macOS only (connect_rerun.sh is a macOS laptop launcher); skipped elsewhere
    python3 -B mutants_readout.py     # writes mutants-readout.txt (on a mirror); macOS only, refuses elsewhere (D02 2026-12-19)

## Files

| file | what |
|---|---|
| `readout_pilot.py` | the readout |
| `test_readout.py` | its tests |
| `pilot_rerun.sh` | the login step of the post-fetch C-RERUN |
| `connect_rerun.sh` | its laptop launcher |
| `test_rerun.py` | the tests of both, and their pins |
| `mutants_readout.py`, `mutants-readout.txt` | the mutants and their record: baseline OK, every mutant killed |
| `mutants-readout-ki160-*.txt` | KNOWN_ISSUES row 160 (2026-12-19): `--out` is published whole or not at all (a temp file beside it, closed, then `os.link`, which refuses an existing file as `open(..., "x")` did; the temp file is removed in every case; an `OSError` is `REFUSED`, exit 2, with no verdict lines). Mutants R27-R30, killed by hand on a mirror with `test_readout.py` only, because `test_rerun.py`'s baseline is red on a Linux VM (its `/` gate and BSD `stat`), so the full runner cannot run there |
| `read-1/` | the delta read of the rerun connect: prompt, command, packet digests, report, dispositions |
