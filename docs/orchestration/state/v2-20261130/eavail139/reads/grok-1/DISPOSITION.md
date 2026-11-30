# EAVAIL139 code package: Grok's independent read 1 and its disposition (2026-11-30)

**The read.**
- **Reader:** Grok 1.0.92 (`grok-version.txt`), model `grok-4.7`, reasoning effort high.
- **Settings:** `--sandbox read-only`, the write tools disallowed, web search off.
- **The probe first.** A trivial prompt returned "ready" with stderr empty.
- **This read.** It returned rc 0. `stderr.txt` holds only Grok's own auto-compaction notice, with no "sandbox could
  not be applied".
- **Inputs.** It ran from a fresh directory holding only copied inputs (`inputs-sha256.txt`, 33 files, re-hashed as
  unchanged afterwards; `inputs-provenance.txt`):
  - the git archive at code head `6dc456c8`;
  - the package diff against the merged main `62969d33`;
  - the design, and the declaration and README from main `796c1d6b`;
  - #622's assessment;
  - the producers the patch tool reproduces;
  - the signal collector at `07c18aee0^`.
- **The prompt** is `prompt.txt`, and the report is `grok-report.txt`, verbatim.

**Verdict:** `0 BLOCKER, 0 MAJOR, 2 MINOR, 4 NIT`. Every finding was accommodated, in commit `1f4f8920` (the director
agreed, 2026-11-30).

| # | finding | disposition |
|---|---|---|
| 1 | MINOR: C-READERS missed `s5p_input_dumps.py`, which reaches truth E_avail through the collectors without naming `MC_eavail` | **Fixed.** A file now counts if it names `MC_eavail`, calls `collect_signal_nd`/`collect_truth_denom_nd`, or uses `EXTRA_AXES[…]` with a `["truth"]` subscript. Measured before choosing: a bare `["truth"]` rule hit 81 files, mostly unrelated dict keys. Seven files newly classified: `nn_dump_inputs` routed; `s5p_input_dumps` patched-not-rerun (like `sweep_bank_5d`: a re-dump records no key, so D5 refuses it); 5 off-path. Mutant `S_READERS_NARROW` |
| 2 | MINOR: the legacy test's oracle lacked the pre-`07c18aee0` weight gate, and no stub row exercised it | **Fixed.** The stub writes `w_truth = 2e4` on one row and `w_reco = NaN` on another, and the oracle gates as the old collector did. Mutants `P_LEGACY_NO_WEIGHT_GATE` and `P_BANK_NO_WEIGHT_GATE` |
| 3 | NIT: stale `E-0.135` docstrings (`genie_to_xsec3d.py:9`, `nuwro_to_flat.C:9`) | **Fixed.** C-SITES now forbids the text. Mutant `S_DOCSTRING_REVERT` |
| 4 | NIT: an `OSError` from `os.link` after C-NULL could leave a partial output | **Fixed.** Every mode builds under `<out>.eavail139-partial` and renames when complete. An `OSError` refuses with rc 3. A test fakes a cross-device link failure: the output path stays absent, and a leftover partial blocks a rerun. Mutants `P_BANK_BUILDS_IN_PLACE` and `P_OSERROR_UNCAUGHT` |
| 5 | NIT: `TFile::Get` of the missing marker "prints a ROOT error" on every v1 run | **Not reproduced on ROOT 6.36** (the local PyROOT venv): `f.Get` on an unmarked stub omnifile returned null with stderr empty. **Not checked on NERSC's root_6_28.** No code change. Either way the D5 path fails closed: a null marker is "unmarked" (strict for v2 targets and the patch tool), a non-numeric or unlisted title refuses (`check_mass`), and any other exception from the lookup is uncaught and ends the run non-zero before any output is written |
| 6 | NIT: PET's comment says 4.57 MeV, but its float32 constant makes it 4.5700073 | **Fixed** in the comment (`np.float32(139.57)` = 139.57000732421875) |

**Mutation run 3** (runner `2785a5bf…` at `1f4f8920`) covers the six new mutants and the 43 earlier ones: 49 of 49
killed, with the tree clean afterwards (`../../receipts/code/mutation-3.json.txt`).
