# PTMC-BINDING-3 code: Grok's read 1 and its disposition (2026-12-01)

**The read.**
- **Reader:** Grok 1.0.92, `grok-4.7`, reasoning high.
- **Settings:** `--sandbox read-only`, the write tools disallowed, web search off. A probe first returned "ready"
  with stderr empty; this read returned rc 0 with stderr empty.
- **Inputs:** 55 copied files (`inputs-sha256.txt`, unchanged afterwards):
  - PTMC's code at `d6f2c9fc`;
  - the diff against `01ce860d`;
  - the committed marker;
  - the score receipt (#1575);
  - the declaration.

**Verdict:** `0 BLOCKER, 2 MAJOR, 4 MINOR, 1 NIT`. **The diagnosis and the fix are confirmed:**
- the new constant is the marker's bytes, including its trailing newline, as the scorer's `sha256_file` reads them;
- C-D4 is not weakened, because the npz stays bound to the field inside the pinned file;
- the five mutants are not equivalent.

| # | finding | disposition |
|---|---|---|
| 1 | MAJOR: the pre-flight skipped the C-D4 bindings after the repaired line: each npz against its marker's `sha256` field, each Q_R root against `readout.json`'s staged map, and duplicate or malformed markers | **Fixed.** The pre-flight now calls `ref_markers` and runs the scorer's per-product binding loop line for line, with its `ref_ibu_ok` and `q_r_ok`. A test changes a marker's field: the pre-flight FAILs and the scorer STOPs. Mutant `B3_PF_MARKER_BIND` |
| 2 | MAJOR: the manifest half was not `d4_manifest`: no `ref_root` check, no exact directory set, no symlink refusal, no declared-product completeness. C-IN's rows check (file, `--rows-sha256`, `pins["rows"]`) was also missing | **Fixed.** The pre-flight calls `d4_manifest` and `check_bytes` (tree, own, rows, driver edges). Tests cover a symlinked product, an extra file, a wrong `ref_root` and a stale own pin, and each FAILs where the scorer STOPs. Mutants `B3_PF_SKIP_MANIFEST` and `B3_PF_SKIP_CHECKBYTES` |
| 3 | MINOR: the D4 line printed counts | **Fixed.** Each line is PASS or FAIL plus the label, and a FAIL carries the scorer's control text. The test asserts the exact output lines |
| 4 | MINOR: the declaration's §1 still gave `929d0e78…` as the marker's own sha | **Fixed in place, with an erratum.** That cell is where the scorer's value came from |
| 5 | MINOR: a clean absence failed the pre-flight, while the scorer accepts it as "unavailable" | **Fixed:** absences are handled as the scorer handles them. Test, and mutant `B3_PF_ABSENT_STRICT` |
| 6 | MINOR: PINS.json's `own["ptmc_score.py"]` is still the pre-change value | **By design: the binding PR re-pins it** with `write_pins_json.py` at this PR's merge, as BINDING-2 did. The pre-flight now checks the own pins (`check_bytes`), so it can only PASS after the re-pin, and it runs then |
| 7 | NIT: `unittest.main()` sat before the pre-flight class | **Fixed:** it is now at the end of the file |

Also added: an unexpected exception is a FAIL, never a PASS (a test that removes `readout.json`; mutant
`B3_PF_EXC_PASS`).
