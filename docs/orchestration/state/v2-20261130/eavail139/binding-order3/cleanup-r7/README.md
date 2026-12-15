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
