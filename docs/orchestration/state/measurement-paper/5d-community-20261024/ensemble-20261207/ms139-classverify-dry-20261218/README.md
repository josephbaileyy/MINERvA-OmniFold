# MS139 class verify: the dry pass before the fetch (fs4-readout, 2026-12-18)

This is the pre-fetch class-verify read of limitation-resolver's MS139 package (#2317, merged `d58cd990`), on main
`eac9298c` with `class-verifier-20261209/class_verify_roster139.py --kind B` (#2304). No MS139 product exists yet,
so it is a dry pass, not a class verdict. The director asked for it to be committed as evidence of the pre-fetch
state (2026-12-18).

Files:
- `ms139_verify_b.py` (sha256 `47b33a1a…`): the read-only checks. Each prints one line (PASS, FAIL or INFO).
- `dry-pass-20261218.txt`: its output. SUMMARY `{'INFO': 1, 'PASS': 21}`.

Command, from the repository root of a clean checkout at `eac9298c`, with `<scr>` a private scratch dir holding a
placeholder `nomanifest.tsv`. The script writes `<scr>/code.json`, a dummy code pin.

    python3 -B ms139_verify_b.py /pscratch/sd/j/josephrb/ <scr>

The first argument is the path prefix of the 139 inputs in the rebuilt argvs. Nothing at NERSC is read.

What it checks:
- **Pins.** The roster (`eb57f824…`) and `ms139-inputs.json` (`1d832477…`) match the pins limitation-resolver gave.
- **The real CLI.** It runs `--class 'model spread' --kind B --definition 139 --input-manifest ms139-inputs.json`,
  with a dummy validation pin, a dummy code pin and a placeholder manifest at a wrong pin. The result is rc 2,
  refused at the manifest pin. Every check before that read passed: R0 (the kind matches the declaration's B), the
  (B) options, the definition, the R4 input manifest, the release roster and `roster_139`. No report is written.
  The first run of this script had no placeholder file, so it stopped at the missing file (FileNotFoundError, also
  at the manifest read). The script expected the pin-refusal text and marked that line FAIL. With the placeholder in
  place it reaches the pin and passes. Only the scratch inputs differed between the two runs, not the script.
- **The roster.** `read_tracked` finds one stage-0 entry whose blob equals the bytes. `roster_rows_139` gives 6
  members, and `roster_139(…, "B")` passes end to end. INFO: all 6 stems are 135 release stems, which
  DIR-RULING-MS139-NO-RENAME-1218 requires.
- **The inputs.** `input_manifest(raw, "139")` gives 6 entries and `check_receipts` passes. An independent check
  confirms each of the 6 receipts is tracked and contains its sha256.
- **The argvs.** Each `task_argv_sha256` is rebuilt from the 135 table
  (`model-spread-b-20261211/tables/model-spread.json`), with the 139 `--npz`, `--bkg` and `--ratio` values and pins
  swapped in. All 6 equal the roster. The roster stems equal the 135 table's products (6 and 6).

Still open: the class verdict at the MS139 fetch (the real manifest, validation and code pins), and a RealRecords
test on a captured MS139 record (the caller obligation in `class-verifier-20261209/README.md`). Owner: fs4-readout.
