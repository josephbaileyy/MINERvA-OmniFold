# order3 r7 cleanup: the three files the refused job submit left (DRAFT, not run)

The r7 job submit was refused with rc 5 at 2026-12-13T19:43:30Z (ORDER3-BINDING.md §15; KNOWN_ISSUES 120). Before
it refused, it had cloned `deploy` and written `eav139_order3.sbatch` and `inputs.json` at the job root. The job
connect's line 271 refuses any later submit while those exist. `o3r7-cleanup.sh` removes exactly those three
literal paths.

**Status: DRAFT.** The director rules (2026-12-13): a later GO on this literal-path command, no cleanup tonight,
and never inside an RS5 window. The script refuses without `CLEANUP_GO=DIR-GO-ORDER3CLEAN-YYYYMMDD`.

**Gates (dry and run):**
- The GO token.
- A cov2d ack OPEN in `~/.cov2d/window-ledger.tsv` for lane=limitation-resolver, with no other OPEN window for
  ens-build or naming `ensll5d_`.
- AC power.
- An squeue fence: no `eav139_` or `ensll5d_` job pending or running.

**Remote checks before any removal:**
- The job root, `staged/` and the three targets are present and none is a symlink.
- `STAGE-PASS.txt` is byte-equal to `STAGE PASS\n`.
- `deploy` HEAD is M `57db9a52…`.
- The sbatch and `inputs.json` match their r7 receipt sha256 values (`f69496db…`, `da9485ec…`).

**After removal:**
- The three targets are absent.
- The `staged/` fingerprint (type, size, mtime, path; stat only) equals the one taken before.
- `STAGE-PASS.txt` is unchanged.

**Modes:** `plan` prints the remote script without connecting (`plan.txt`). `dry OUT` runs every gate and check
and removes nothing. `run OUT` removes.

**Tests:**
- `tests-vm.txt`: the remote half on the VM against fake roots, from a sed copy with the root, M and the shas
  substituted. dry OK; run OK with the fingerprint unchanged; a symlinked deploy, a wrong sbatch sha, a missing
  marker, a missing staged/, a wrong HEAD and a bad mode each refuse rc 7 with nothing removed.
- `tests-local.txt`: the local gates on a copy with a fake ledger and `SSH=(false)`.

## Cleanup 2 (`o3r7-cleanup-2.sh`): after job 63352965 (DRAFT, not run)

The rev-11 submit needs the job root back to its stage state. That means removing the r7 submit's puts (`deploy`, the
sbatch, `inputs.json`, `binding-files.sha256`) and job 63352965's own files (`verify-before.json`, `code/`, `env/`,
`tmp/`, `cnull/`, `gen5d/`, `gen5d_fluxfix/`). DIR-RULING-ORDER3-R11-20261217 item 3 asks for one script with literal
paths only, under its own GO (`CLEANUP_GO=DIR-GO-ORDER3CLEAN-2-YYYYMMDD`) and a cov2d window. Its sha and dry listing go
to the director first, and the freed bytes go to ops for the pscratch projection.

- **The form** is 1b's: one ssh, the local gates (GO, ledger ack for lane=limitation-resolver with no RS5 window, a Linux
  fleet host listed once in fleet-hosts.txt at HEAD). Modes: `plan`, `dry OUT` (every check, the listing,
  `target-bytes`; removes nothing), `run OUT`.
- **The remote fence:** squeue shows no `eav139_` and no `ensll5d*` job. The RS5 match is the prefix `ensll5d`, in the
  ledger gate too. The r7 scripts' `ensll5d_` missed today's `ensll5ddbg_rerun`; a test case covers it.
- **Identity before removal:** each target exists and is not a symlink. Deploy HEAD = M `57fc46c0`. The sbatch,
  `inputs.json`, `binding-files.sha256`, `verify-before.json` and `cnull/cnull_p1.root` are at their digests, which come
  from the committed receipts (`../receipts/job-r7-20261217T092440Z/`, `../receipts/fetch-r7-20261217T093524Z/`;
  `cnull_p1.root` from the STOP line).
- **Kept:** `staged/`, `STAGE-PASS.txt`, `stage/` and every `job-<id>.out/.err`. The staged fingerprint must be equal
  before and after, and the marker byte-equal.
- **Tests** (`tests-2.txt`, driver `cleanup2_tests.py`, 41 cases): dry and run on a fake root. Run removes exactly the 11
  targets, does not follow a symlink inside `env/`, and reports freed = target bytes. Refusals with nothing removed:
  squeue eav139/ensll5ddbg, a wrong digest or a symlink on each file, each missing or linked dir, the wrong HEAD, the
  marker, no staged/, a bad mode. Local gate cases: the 1b GO, no GO, a bad ack, an ack not open, released or of
  another lane, an RS5 window (`ens-build`, `ensll5ddbg_`), and usage.

