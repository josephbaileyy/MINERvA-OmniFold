# f0-class-verify-20261219: the scoped F0 rows 1-4 class verdict (fs4-readout, 2026-12-19)

The callee that `verify_guard.py --mode f0` runs (`../verify-arrays-20261211/`; DIR-RULING-F0-VERDICT-SCOPE-1219).
Its scope is F0 rows 1-4, **222 of 8,545** release members. It never gives a verdict on the F0 class. It MEASURES the
packaged records under its pins; it CANNOT AUTHORIZE.

    python3 -I -B verify_f0_class.py --pw PW --gate-dir preverdict-run-<YYYYMMDD>[-<a-z>] --expect-gate-sha256 SHA --out DIR

The docstring of `verify_f0_class.py` is the specification. In short:

- **PW.** The held F0 production PW, `eav139-f0-submit-<UTC>` (`../f0-20261213/launch/login_f0.sh` step 4). It must
  not be a symlink.
- **The gate receipt.** eav139's committed `f0_preverdict.py` stdout, `../f0-20261213/gates/<gate-dir>/out.txt`, read
  from this clone at the GO's sha256. The tool derives every other pin from the clone:
  - code= is the sha256 of `gates/f0_preverdict.py`;
  - fetch=, submit= and anchor= are each the ONE committed `fetch-run-*/*/s.out` or `submit-run-*/*/s.out` at the
    receipt's digest, and the submit receipt must name `PW=<this PW>`;
  - `gates/tables/f0-members.json` is read at `F0_MEMBERS_SHA`.
- **Per BIND member `<m>`** (the receipt's BIND block is the scope):
  - `out-gpu-<m>/` holds exactly five files: `<m>.npz`, `<stem>.done` and `<stem>.SHA256SUMS`, plus
    `ensemble-union/<stem>.json` and one `*.union.npz`. The stem comes from the directory, because it differs by
    writer.
  - `rerun-gpu-<m>.json` sits at the PW's top.
  - The reference comes from `f0-members.json`.
  - The input npz digest is the one staged read at the writer argv's `--npz`, at its `--expect-npz-sha256`. eav139's
    rule was checked 222/222 on the committed table, with one digest for all.
- **Outputs**, written exclusively under DIR:
  - `class-manifest.tsv` (`ensemble-class-manifest/2`) and `class-inputs.tsv` (`ensemble-class-inputs/1`);
  - the consumer's `class-verify.json` (`../class-verifier-20261209/class_verify_f0.py`, `--scope rows`, run in this
    process);
  - `f0-class.json` (`ensemble-f0-class/1`), holding the verdict SCOPED_PASS or SCOPED_INCOMPLETE, the claim
    "rows 1-4 (222 of 8,545)", SCOPE_LIMIT, the gate pins and the sha256 of the three files.
- **Exit codes.** 0 is SCOPED_PASS, 3 is SCOPED_INCOMPLETE, and 2 means refused. None of the tokens is a bare PASS,
  so a reader must match the whole token.

The consumer's G0-G4, the readers and rows 5-6 (D02: no launch package and no gate covers them) are in
`../class-verifier-20261209/README.md`, "The F0 gate consumer".

## Launch

The job comes only from the verify-arrays package (the director's ruling: the same NERSC path and guard as the
arrays-a and LL5D verdicts):

    connect_verify.sh <launcher sha256> <ACK-COV2D-…> f0 <M'> eav139-f0-submit-<UTC> preverdict-run-<YYYYMMDD>[-<a-z>] <gate sha256> [--check-only]

The flow and its gates are in `../verify-arrays-20261211/README.md`, "The f0 mode". The verify connect GO comes after
the second F0 fetch AND eav139's final gate sha. The login's f0-mode sha and diff go to the director before any run.

## Tests

`test_verify_f0_class.py` (27 tests) builds the F0 layout on the consumer's fixture (`F0Fixture`, from
`test_class_verify_f0.py`) and makes one change per case. The guard's view of this tool is tested in
`../verify-arrays-20261211/tests/test_verify_guard_f0.py`: stub cases, plus one end-to-end case of the real chain
under the guard.

    /Users/josephbailey/miniconda3/bin/python3 -B test_verify_f0_class.py

## C-SAMECODE's reference (ibu-chi, 2026-12-20)

The tool passes `samecode-validation.json` to the consumer as `--expect-code-sha256`: writer -> {role -> {file ->
sha256}}, each F0 (writer, role)'s PASSING 135 validation code set (DIR-RULING-F0-SAMECODE-1220 (a), -REF-1220 (i),
DIR-RULING-F0-ROLE-1220). `make_samecode.py` writes
both the file and its pin `SAMECODE_SHA` from the re-validation's PASS run records (final-members-20261210 `submit-r`,
jobs 63988577 and 63988579; receipt `submit-r-run/fetch-20261227T085234Z/s.out.txt`). It runs that package's pass rule
`check_reval.py` on the receipt first, then takes writer, role and code set from each record; none is typed (the
director's C2 on #2452). The map holds exactly four entries: s5p_nullexp/null (m5), s5n_pseudo/pseudo (m6),
pvl_unfold/closure (m7), s5p_nullexp/expectation (m4e). `test_make_samecode.py` asserts that set.
`f0-class.json` gains `samecode_sha256` and `code_error`.

    python3 -B make_samecode.py --check
    python3 -B test_make_samecode.py

After any change here: `git add`, then `../sparse-deploy-20261220/make_deploy_needs.py`, `git add` the list, then
`../verify-arrays-20261211/fill_verify_pins.py`.
