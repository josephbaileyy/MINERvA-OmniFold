# L06 login-gate replay kit (C6 testkit)

<!-- absence-ok: the paragraph describes the launcher incidents of 2026-12-11 (gates that were not run before a window), not a claim that a result does not exist -->
This is the director's pull-forward (1) of 2026-12-11, built after two NERSC windows were lost that day to login
gates that had never run locally: refree at 10:42Z and LL5D at 11:19Z. The kit is design and tooling only. It
changes no package file and touches nothing under `nd-unfolding/` (rule L04). It is Python only (C6 rule R1); the
shell stubs are generated at run time into a temporary directory.

| File | What |
|---|---|
| `replay_login.py` | The kit: runs a package's REAL login script locally, gate by gate (see its docstring) |
| `env-stub-nersc-login.json` | The NERSC login env and the stub answers, every value cited to a committed OUT (L05) |
| `specs/<pkg>.json` | Per package: the login and connect paths, the login's sha256 pin, the argv, the re-root counts, the live answers, a class for EVERY gate (C/S/L/N) and the cases with their expected verdicts |
| `test_replay_login.py` | 21 tests on a toy package: every verdict and every refusal path |
| `coverage_table.py` | The coverage table from `--all-cases --json <dir>` reports |
| `L05-ENV-SNAPSHOT.md` | What the login env is known to contain, the unknowns, and the one-block dump that would settle them |
| `COVERAGE.md` | The coverage table for the 4 live packages, with the VM receipt |
| `receipts/` | The VM run's full output |

## Run

You need bash >= 4 and GNU coreutils: the VM has both. The laptop's `/bin/bash` 3.2 is refused (exit 2). From the
repo root of a checkout whose `origin/*` refs are fetched:

```bash
K=docs/orchestration/state/post-v2-cleanup-20261211/l06-replay
python3 -I -B $K/test_replay_login.py                                       # the kit's own tests
python3 -I $K/replay_login.py --spec $K/specs/refree.json --sha <M> --all-cases --tmp "$TMPDIR" --json "$TMPDIR/rep"
python3 -I $K/replay_login.py --spec $K/specs/refree.json --sha <M> --case smoke --tmp "$TMPDIR"   # one case
python3 -I $K/replay_login.py --spec $K/specs/refree.json --sha <M> --list-gates                 # gate scan only
python3 -I $K/coverage_table.py "$TMPDIR/rep" --uncovered
```

On the VM, push first and use `bash ~/director-tools/hub/vm_campaign.sh run <pushed sha> <label> '<cmd>'`, then
`status <label>`. The laptop needs `--bash`, `--tool-path` with conda-forge `bash`, `coreutils` and `gawk`, and a
private `--tmp`.

## What a replay does

- **Inputs:** a `git archive` of the login and connect at `--sha`. A spec that does not match the login's sha256
  REFUSES.
- **K0:** the connect's `SL_SHA` equals that sha256.
- **The world:**
  - `/pscratch/` and `/global/` are re-rooted under a private temp directory, and every site is counted against the
    spec;
  - the run is `env -i` plus the stub env;
  - recording stubs come first on PATH;
  - the GitHub URL is served by a local bare repo whose heads mirror `origin/*` (objects through alternates);
  - Slurm is emulated from the sbatch argv, and hsi, htar, srun and salloc are terminal.
- **The run:** `bash -x -s <argv>`, with the login on stdin as the connect sends it. xtrace carries
  LINENO/FUNCNAME/BASH_LINENO on a private fd, which tells which gates ran and which one stopped.
- **Gate classes** (the spec must give one for every gate the scan finds, or the replay REFUSES):
  - **C**: depends on committed bytes and the GO's arguments only;
  - **S**: live state whose logic runs locally on a stub answer or a planted fixture;
  - **L**: live state answered wholesale, or terminal;
  - **N**: a false hit of the scan (stop's own body, a trap string), with its reason.
- **Verdicts** (`--expect` makes a planted case exit 0):
  - COMPLETE (SUBMITTED, rc 0);
  - STOPPED-LIVE (an L gate, or after an unanswered or terminal stub);
  - FAIL (a C gate refused, an S gate refused a stub answer, a watched env variable reached a forbidden call, an exit
    without STOP, a timeout).
- **Planted cases** (`plant-*`):
  - a bound blob changed by a new commit (M becomes that commit);
  - a queued job;
  - an existing PW;
  - a Slurm variable or `BASH_ENV` in the env;
  - a wrong GO sha;
  - a bad class or mode.

  Each expects the exact gate that must refuse.

## What it does not cover

These limits are stated in every report header and in COVERAGE.md:

- The live values themselves: the real queue, balance, quota, staged inputs and tape. The logic around them runs on
  answers copied from committed OUTs, which makes those gates S, not C.
- What the L gates check inside the call: the preflights and the tape fetches. `preflight-real` cases run them for
  real on an empty root, to show how far they get.
- Slurm's grant (the emulator only reflects the request) and NERSC's userland: gawk versus the VM's mawk, the PATH,
  modules (L05 U2 and U4).
- The env unknowns of L05, which are not in the stub.

## Adding a package

1. `--list-gates` at the package's M; classify every line in a new `specs/<pkg>.json` (the kit refuses a missing one).
2. Fill `rewrite_counts` from the refusal message, the `answers` for the L calls, `unroot` only for committed code
   that compares an argument textually with a `/pscratch` path, and the cases (a positive one per mode, and a plant
   per gate family).
3. A login change (new sha256) refuses the spec until the gate map is re-reviewed.
