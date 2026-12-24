# order3 r7 cleanup: the three files the refused job submit left (RUN; done 2026-12-16 and 2026-12-17)

**Retired 2026-12-23 (the director, STOP-FILE-1223): all three cleanup scripts refuse on line 2 and must not be started again.**
Hashes and test results below are those of the scripts that ran, without that line; `cleanup2_tests.py` needs those bytes.

**State (2026-12-20):** every cleanup here has run, under its own GO, and each ended RUN OK. The receipts are in
`receipts/` (index: `receipts/README.txt`):
- cleanup 1: `clean-dry-20261216T073322Z` and `clean-run-20261216T073332Z` (GO DIR-GO-ORDER3CLEAN-20261216);
- cleanup 1b: `clean1b-20261216T122854Z` (GO DIR-GO-ORDER3CLEAN-1B-20261216; D01 PASS);
- cleanup 2: `clean2-dry-20261217T132241Z` (GO DIR-GO-ORDER3CLEAN-2-20261217) and `clean2-run-20261217T132900Z`
  (GO DIR-GO-ORDER3CLEAN-2-RUN-20261217, script 1251bc26, inventory bb51772a; RUN OK, remote rc=0, commit 67caede8).

Every target was under `/pscratch/sd/j/josephrb/eav139-order3-20261215/` only. Order3 is closed (#2271). The
sections below describe the scripts as they were drafted and approved; nothing here is pending.

The r7 job submit was refused with rc 5 at 2026-12-13T19:43:30Z (ORDER3-BINDING.md §15; KNOWN_ISSUES 120). Before
it refused, it had cloned `deploy` and written `eav139_order3.sbatch` and `inputs.json` at the job root. The job
connect's line 271 refuses any later submit while those exist. `o3r7-cleanup.sh` removes exactly those three
literal paths.

**Status at drafting (2026-12-13): DRAFT.** The director ruled: a later GO on this literal-path command, no cleanup tonight,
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

## Cleanup 2 (`o3r7-cleanup-2.sh`): after job 63352965 (RUN OK 2026-12-17)

The rev-11 submit needs the job root back to its stage state. That means removing the r7 submit's puts (`deploy`, the
sbatch, `inputs.json`, `binding-files.sha256`) and job 63352965's own files (`verify-before.json`, `code/`, `env/`,
`tmp/`, `gen5d/`, `gen5d_fluxfix/`). `cnull/` is MOVED, not removed. DIR-RULING-ORDER3-R11-20261217 item 3 asks for one
script with literal paths only, under its own GO (`CLEANUP_GO=DIR-GO-ORDER3CLEAN-2-YYYYMMDD`) and a cov2d window. Its sha
and dry listing go to the director first, and the freed bytes go to ops for the pscratch projection.

- **The form** is 1b's: one ssh, the local gates (GO, ledger ack, a Linux fleet host listed once in fleet-hosts.txt at
  HEAD). Modes: `plan`, `dry OUT` (every check, the listing, the bytes, the inventory digest; removes nothing),
  `run OUT` (needs `CLEANUP_INVENTORY`).
- **The ledger gate** parses each OPEN row's fields as `key=value`. The ack's `lane` must be exactly
  `limitation-resolver`. Any other OPEN window whose `lane` is `ens-build`, or whose `families` list names a job starting
  `ensll5d`, refuses. A row that does not parse (a token with no `=`, a repeated key, no `lane` or `families`) refuses.
- **The remote fence:** squeue shows no `eav139_` and no `ensll5d*` job, checked first and again just before the move
  and the removals (read 1: one snapshot left a gap). The RS5 match is the prefix `ensll5d`; the r7 scripts'
  `ensll5d_` missed today's `ensll5ddbg_rerun`.
- **Identity before removal:** each target exists and is not a symlink. Deploy HEAD = M `57fc46c0`. The sbatch,
  `inputs.json`, `binding-files.sha256`, `verify-before.json` and `cnull/cnull_p1.root` are at their digests, which come
  from the committed receipts (`../receipts/job-r7-20261217T092440Z/`, `../receipts/fetch-r7-20261217T093524Z/`;
  `cnull_p1.root` from the STOP line).
- **The run removes only what the dry listed** (read 1): the dry prints `inventory-sha256`, a digest of
  `find -printf '%y %s %T@ %p'` over every target, deploy included. The run must be given it as `CLEANUP_INVENTORY` and
  refuses before any change if the digest differs. The dry also prints deploy's `git status --porcelain --ignored`
  (with `--no-optional-locks`, so the index is not rewritten), so untracked or ignored files are seen before the GO.
- **cnull is kept** (read 1: the r7 pair, a fresh 135 re-flatten from the job and its frozen reference, is the only
  real pair for the C1 compare). One `mv -T` moves `cnull/` to `/pscratch/sd/j/josephrb/eav139-order3-r7-cnull-20261217/`
  on the same file system, so no bytes are copied. The kept dir must not exist before. The kept `cnull_p1.root` is
  re-hashed after the move. Whether a C1 probe runs on that pair is the director's decision; the cleanup only keeps it.
- **Kept in place:** `staged/`, `stage-in/`, `STAGE-PASS.txt`, `stage/` and every `job-<id>.out/.err`. The staged fingerprint must
  be equal before and after, and the marker byte-equal.
- **Bytes:** `target-bytes-apparent` (du --apparent-size) and `target-bytes-allocated` (du -B1) for the ten removed
  targets, and `kept-cnull-bytes-apparent`. The run repeats them as `freed-bytes-*`. Ops' projection should use the
  allocated figure.
- **A failed run:** exit 6 or 9 after the line `REMOVING` in `remote.txt` can mean a partial removal, or cnull already
  moved. Do not rerun. The reconciliation is a read-only listing of the job root and the kept dir, under its own GO.
- **Tests** (`tests-2.txt`, driver `cleanup2_tests.py`, 60 cases): dry and run on a fake root. The run removes exactly
  the 10 targets, moves cnull whole, does not follow a symlink inside `env/`, and reports freed = target bytes.
  Refusals with nothing removed or moved: squeue eav139/ensll5ddbg at the first check and an ensll5d job at the second,
  the kept dir existing, a run with no inventory, a wrong one, or a file added or grown after the dry, a wrong digest or
  a symlink on each file, each missing or linked dir, the wrong HEAD, the marker, no staged/, a bad mode. The local gate
  cases are the 1b GO, no GO, a bad ack, an ack not open, released, of another lane or of `limitation-resolver-debug`, a
  repeated lane key, an unparsable row, an RS5 window (`ens-build` alone, `ensll5ddbg_`, a second family `ensll5d_b`),
  a run with no `CLEANUP_INVENTORY`, and usage. A family that only contains `ensll5d` passes.
