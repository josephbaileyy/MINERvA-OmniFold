# F0 rows 1–2 at DEF 139: the re-mapped truth ratios (package, synthetic stage)

**Owner:** the limitation-resolver lane. **Scope:** `../scoping-f0-ratios/F0-RATIO139-SCOPE.md`. The director ruled on
that scope on 2026-12-12: D1 default, owner LR, real-input 135 controls, hazards (a) and (b) in the package. The hazard (a)
placement is ruling (D) of 2026-12-13, which supersedes (A). (A) was ruled on a truncated pin census; LR corrected it.
**State:** code, tests and mutants run on synthetic inputs. C-135 waits on the real 135 npz (stage0fetch run 3, fs4,
due 12-17). The 139 build waits on order 3's job and fetch (re-dated to 14T22:00Z) and on the 139 npz fetch. Nothing
here has run on a real input. Nothing here authorizes a 139 ratio.

## Files

| file | what |
|---|---|
| `f0_ratio139.py` | `build`: the four ratios (W1, W2, W3, Stage 0c GiBUU) from two 5D predictions; `control`: C-135, which builds the row at 135 from the recorded inputs itself and compares that with the committed 135 ratio; `cdiff`: C-DIFF, the per-cell 139/135 ratio of one row's two builds |
| `ratio_guard139.py` | the one reader of a DEF 139 ratio: checks the definition, then translates `/2` into the `/1`-shaped dict the consumers take; `install` wraps `s5n_pseudo.truth_weight` |
| `s5e_candidate139.py` | the F0-139 entry: `s5e_candidate.install`, then `ratio_guard139.install(s5n_pseudo, "139")`, then `s5n_pseudo.main` |
| `test_f0_ratio139.py` | 59 tests (synthetic 5D predictions, the real committed ratios and records, the real unmodified loaders) |
| `mutants_f0_ratio139.py` | 69 mutants (guard 25, builder 42, entry 2); VM only |
| `receipts/mutants-vm.json`, `receipts/mutants-vm-run.txt` | the VM mutant campaign: the head it ran at, every mutant's verdict, the tree clean after |
| `receipts/trial-merge.txt` | the trial merge of the code head named in its first line with main: `check_login_pins --rev` OK (10 active packages), `generate_manifest --check` OK |
| `receipts/read-1-school2.txt` | the HIGH read at a7450005 (FAIL) and the disposition of each finding |
| `receipts/read-2-school2.txt` | the one delta read (HIGH, the director's cap) at 49ed7bed (FAIL) and the disposition of each finding |
| `receipts/glob-sweep.txt` | the pin-glob census below |

## The construction

- **1D (W1, GiBUU):** frac[k] is the E_avail marginal (xsec × cell volume summed over pT, p‖, q3 and W), normalized, and
  shape_ratio = frac_num / frac_den. A non-positive bin STOPs (as in `stage0c_ratio.py` and `s5n_eavail_ratio.py`).
- **nD (W2: E_avail, W; W3: pT, p‖, E_avail):** `s5e_deform.ratio_from_contents` on the marginal densities. That gives
  ratio 1 where either side is non-positive, then the [0.25, 4] clip, with the counts recorded.
- **Every kind** records `shape_ratio_rel_err_stat`: the ratio's statistical relative error from both inputs'
  `sumw2_flat`. It is first order, with the normalization held fixed (its covariance neglected), computed without
  squaring a marginal, and null where a cell carries no shape information or was clipped. A non-finite marginal, variance or 1D ratio STOPs, and no output is written with a NaN or infinity.
- **The predictions and the receipt are parsed from the bytes that are hashed**, so the recorded digest is the digest
  of what was used. The grid (the analysis-inputs npz, possibly large; only its edges are read, lazily, as
  `s5e_deform.build` does) is hashed before and after the read, and a change STOPs. A receipt's products must lie
  under one NEW root, in `gen5d/` or `gen5d_fluxfix/`, with no two under the same name.
  `nd-unfolding/s5p_alt_ratios.py` already builds `s5e-shape-ratio/1` files from 5D marginals; this builder generalizes
  `stage0c_ratio.py` and writes the schemas the F0 consumers take.
- **Inputs (D1 default):** W1–W3 use the unrepaired `gen5d/{nuwro_cv, genie_mec, genie_cv}`. GiBUU uses Stage 0c's pair,
  `gen5d/gibuu_cv` over `gen5d_fluxfix/genie_cv_xsec5d_full`.
- **C-DEF:** each input's own `meta_json` `definitions.eavail` label must name exactly one pion mass, and it must be the
  declared definition's (0.135 or 0.13957 GeV).
  - At 135 the input's sha256 must be the recorded one. `in135()` reads `state/s5p/gen5d/gen5d-build.json` and the s5p
    archive SHA256SUMS; no sha is typed. A test cross-checks these against the A9 HPSS listing.
  - At 139 the input must be a product of order 3's receipt (`eav139-order3-receipt/2`), with the same directory and
    file name.

## Hazard (a), ruling (D)

A DEF 139 ratio is written as `s5n-eavail-ratio/2` or `s5e-shape-ratio/2`, with its values under `shape_ratio_def139`.
No pinned file is edited: `s5e_deform.py`, `s5e_candidate.py` and `s5n_pseudo.py` stay byte-identical to this
branch's merge-base with origin/main (`test_no_pinned_module_is_edited`; the trial merge's `check_login_pins --rev`
covers a later main).

| the director's condition | test(s) |
|---|---|
| 1. the real, unmodified loaders refuse a `/2` file, with no weights produced | `test_legacy_dispatch_refuses_a_def139_file` (ValueError); `test_legacy_eavail_ratio_weight_refuses_a_def139_file` (KeyError, directly and through the dispatch's eavail_shape fall-through) |
| 1. a `/1` legacy file is byte-identical through both | `test_legacy_v1_file_is_byte_identical_through_both` (also through the guard at 135, which returns the file's dict itself, unchanged) |
| 2. at 139: a `/1` file, a label not 0.13957 (padded, a second or malformed charged-pion clause), one label missing, no `order3_receipt` or a digest that is not a 64-hex string, an unknown definition | `test_139_refuses_a_v1_file`, `test_139_refuses_a_wrong_or_partial_file`, `test_an_unknown_definition_is_refused`; the builder uses the same parser (`test_the_builder_and_the_guard_share_one_label_parser`) |
| 2. at 135: a `/2` file, a `/1` file carrying `shape_ratio_def139`, any schema but the two `/1`, a 139 declaration | `test_135_refuses_a_def139_file` |
| the guard installs only after the nD dispatch, and stays outermost; one definition per process | `test_the_guard_refuses_to_install_before_the_dispatch`, `test_a_dispatch_reinstalled_after_the_guard_leaves_it_outermost`, `test_install_is_idempotent_and_refuses_a_second_definition` |
| 2. a translation fed back (None, 135 or 139) is refused | `test_a_translation_fed_back_is_refused_under_every_definition` |
| the guard feeds the consumers the translated values | `test_the_guard_at_139_feeds_the_consumers_the_translated_values` |
| 5. the 139 entry refuses a legacy file | `test_the_139_entry_refuses_a_legacy_file_and_takes_a_def139_file` |

**Known state, not a gap (condition 3).** The ensemble's `nd-unfolding/ensemble/ens_s5n_pseudo.py` does not install the
guard yet. Until F0-139 is wired (a one-line change that re-pins ll5d-launch), a 139 ratio under the ensemble is REFUSED
by the legacy loaders. That is the intended fail-closed state.

**The remaining gap (condition 4).** A 139 run that skips `s5e_candidate139` and passes a legacy 135 file would not be
caught here (nor would a legacy entry run on 139 inputs with a 135 ratio). It closes when the F0 producer binding pins the four new ratio digests and the `s5e_candidate139.py` sha256.
Within this package, `test_the_139_entry_refuses_a_legacy_file_and_takes_a_def139_file` proves that the 139 entry
refuses a legacy file. The test proving the producer refuses a 135-digest input belongs to the F0 producer binding, the next
package (`ENSEMBLE-DECLARATION.md:173`: "ratios WAIT on a separate binding"); that binding names it.

**Why not under nd-unfolding/.** These pin tools enumerate the top-level `nd-unfolding/*.py`, so a new file there would
change their sets:
- `run_ll5d_launch.py:769` `check_producer` refuses a producer whose set differs from its table;
- `nd-unfolding/boundary_readership.py:38`;
- `nd-unfolding/ensemble/ens_capture.py:763`;
- `docs/orchestration/measure_m1_m6.py:91`.

The sweep at origin/main 37d5681e found 40 `glob("*.py")`/`rglob` sites (the full list with the count is in
`receipts/glob-sweep.txt`). None of them covers this directory. At the trial merge, nothing outside it references
`binding-f0-ratios` (count 0) except the 12 generated MANIFEST.tsv rows, one per tracked file of the directory.

## D02: deferred, with owner

| item | why not here | owner | closes in | date |
|---|---|---|---|---|
| pin order 3's receipt sha256 for a 139 run | the guard checks the digest's form only (a 64-hex string): order 3's receipt is written by its fetch, after this PR, and the pin waits for it | LR | the F0 rows 1–2 producer PR, test `test_the_139_run_pins_order3_receipt_and_ratio_digests` (pins the receipt sha256, the four ratio digests and `s5e_candidate139.py`) | that PR's PR:head |

## C-135 gates, declared before any run (`CONTROLS`)

| row | gate |
|---|---|
| GiBUU | max \|r/r₁₃₅ − 1\| ≤ 1e-12: the same construction on the same two files as `stage0c_ratio.py` |
| W2 | ≤ 1e-12, plus equal no-information and clip counts. The 5D marginals equal the committed eavailW files to ≤ 1.4e-15 (`gen5d-build.json` validation; MEC after N_nonMEC/N_cc, which a shape ratio cancels). The director: W2 must be exact |
| W1 | ≤ 0.02 per bin: the 135 denominator is the other GENIE sample (Stage 0c's precedent) |
| W3 | REPORT only: GENIE CV 3D is the named exception (χ² 1785.5 / 1274). The report carries the scope's χ²-type agreement (`chi2_stat`, from the built ratio's `sumw2` error; the reference carries none) and the no-information and clip counts |

`control` takes the inputs, not a built file: it builds the row at 135 itself (the inputs must be the recorded 135
files, `in135`) and reports that build beside the comparison, so no file can stand in for the rebuild
(`test_control_builds_from_the_recorded_135_inputs_only`). The W3 χ² is null, with the reason, when no cell carries
an error or it is not finite. C-DIFF (`cdiff`) reads each build through the
guard at its own definition and reports the per-cell 139/135 ratio, with no gate.

## D01: other readers of these ratio schemas

| reader | verdict |
|---|---|
| `s5n_pseudo.eavail_ratio_weight` / `truth_weight` | legacy: refuses `/2` (KeyError); unchanged |
| `s5e_deform` `install_ratio_truth` dispatch, `ratio_weight` | legacy: refuses `/2` for ratio_nd (ValueError); unchanged |
| `s5e_candidate.py`, `nd-unfolding/ensemble/ens_s5n_pseudo.py`, `ibu1/ibu1.py`, `s5p_converge.py`, `fd_1b_mc.py`, `fd_1b_toys.py` | go through the legacy dispatch, so they refuse `/2`; 135 behaviour unchanged |
| `estimator_stability_probe.py` (`SCHEMA_TRUTH` maps `/1` only) | a `/2` file has no truth mapping, so it is not routed |
| FDBIAS amendA adapters (`adapter_i`, `fdbias_core`, `fdbias_truths`), `a0l.py` | `/1` schemas only; unchanged files |
| `fd_f0_regrade.py` | unaffected per cov2d 13T14:3xZ (read-banned for LR): ratios enter only as sha-pinned committed products |

## Not yet done

- (Reads are done: the director's cap was one delta read, `receipts/read-2-school2.txt`. Later findings get fixes with tests and mutants.)
- C-135 on the real 135 npz after stage0fetch run 3. The 139 build after order 3's fetch and the 139 npz fetch.
