# fs4 T0 rerun: the gated fleet driver (power-predicate lane)

This package launches the fs4 T0 rerun from the omni-fleet host. It covers tier3-design's step-A plan (PR #2189,
`STEP-A-PLAN.md` and `receipts-c235a9d1/pins-at-M.txt`) and fs4-readout's fetch spec. Every digest in the scripts
is computed by `make_t0_fleet.py`. Re-measure digests from the files; do not copy them from here.

## Files

| file | role |
|---|---|
| `connect_fs4_t0.sh` | the launcher (P-form, rendered for the fleet). It runs every gate locally, then makes one ssh step |
| `login_t0.sh` | sent as the launcher's verified snapshot: `bash -s <mode> <M>` on a NERSC login node |
| `fetch_t0.sh` | sent as the launcher's verified snapshot: `bash -s smoke\|full <job id>`. It writes a tar to stdout and nothing else |
| `make_t0_fleet.py` | fills the login's SUMS block from the blobs at step-A's M (`STEP_A_M`), then SL_SHA/SF_SHA, then renders the power predicate + portability block. `--check` exits 1 on drift |
| `test_t0_fleet.py` | 59 tests. The Login and Fetch classes are Linux-only, so on the fleet nothing skips |
| `mutants_t0_fleet.py` | mutant runner (shared clone of a committed head; baseline + skip census; cleanup in a finally) |
| `mutants-run*.txt` | mutant receipts |

The package is listed ACTIVE in `docs/orchestration/login-pins.txt`, so `check_login_pins.py` checks its SUMS block
against the blobs at REV. `hub/gen_check.sh` must run `make_t0_fleet.py --check`. Adding it to GENS is requested
from ops/director, because the hub file is not in this repo.

## Modes: six, each its own GO and its own cov2d token family

| mode | argv after `<launcher sha> <token>` | token family | families= in the lock block | remote |
|---|---|---|---|---|
| deploy | `deploy <M>` | `ACK-COV2D-FS4T0DEPLOY-…` | `-` | clone into `$OUT-deploy`, check out M, M on origin/main, bound files at M |
| queue | `queue <M>` | `…FS4T0QUEUE-…` | `-` | `fs4_t0_queue.py` into `$OUT`, 15 queue files against the deploy's sums, 3 input pins |
| smoke | `smoke <M>` | `…FS4T0SMOKE-…` | names `fs4_t0_smoke` | GPU bind `SB` + `-N 2 -q debug --time=00:30:00`, CAP 0.60, F0b; readback Account=m3246_g, QOS=gpu_debug exactly, scancel on mismatch |
| full | `full <M>` | `…FS4T0FULL-…` | names `fs4_t0_full` | GPU bind `SB` + `-N 8 -q regular --time=00:45:00`, job told `gpu_regular`, CAP 4.0; readback QOS=gpu_regular exactly; needs a committed `full-go.txt` (below) |
| fetch smoke | `fetch smoke <job>` | `…FS4T0FETCHSMOKE-…` | `-` | sacct (one record, name, ended), then tar of the fixed list |
| fetch full | `fetch full <job>` | `…FS4T0FETCHFULL-…` | `-` | same, for the full run |

In every login mode (deploy, queue, smoke, full), before it writes anything, `login_t0.sh` refuses (`STOP: a cov2d
job is unended: …`, rc 3) while sacct shows one of our jobs from the last 14 days with a JobName starting `cov2d` in a
non-terminal state. The three lines are byte-identical to `login_arrays_a.sh`'s and `login_f0.sh`'s (sibling parity,
director 2026-12-15).

Every mode accepts `--check-only` as its last argument. That runs every gate, prints `check-only: no connect made`,
and exits 0. Tokens are single-use, which the guard's ledger enforces.

## Gates, in order (all before any contact)

1. usage, M or job id shape, GO sha shape, token family of this mode (exit 2)
2. the launcher's own sha256 equals the GO's (3)
3. snapshot of the login or fetch into a private 0700 dir under SNAPROOT, equal to SL_SHA/SF_SHA (3)
4. the fleet power predicate: machine-id listed once in the committed `fleet-hosts.txt`, no battery (3)
5. cov2d lock (rev 13): `window.lock` is a regular file, not a link. Exactly one blank-line-separated block has
   `token=<TOKEN>` as its first line, and that block has the 7 lines `token= lane= issued_utc= launch_by_utc=
   reserve= fence= families=`. launch_by_utc must be in the future. families is `-` for a mode that submits
   nothing; otherwise it names the job (3)
6. the NERSC cert, the Option A gate (DIR-RULING-CERT-GATE-ONE-FORM-20261214): unpiped `ssh-keygen -L` inside the
   launcher, the same code as the siblings (make_dc.py CERT_NEW). It needs one whole `Valid:` line and at least
   WALL+900 s left (4). By the same ruling, lanes do not run ssh-keygen -L by hand
   <!-- absence-ok: a rule from DIR-RULING-CERT-GATE-ONE-FORM-20261214, not a claim that a result does not exist -->
7. no `.tape` path in the snapshot (6)
8. not fetch: every bound row of the login snapshot is its blob at M in this checkout (7)
9. full only: the repricing gate (8). `full-go.txt` is committed and clean and has exactly five lines: `M=`,
   `smoke_job=`, `receipt=<repo path of the committed smoke fetch OUT>`, `total_nodeh=`, `max_node_nodeh=`. The gate
   needs 1.4 x total ≤ 4.0 and per node ≤ 0.5. The receipt's `pass-check.txt` must have passed, with
   `root/log-smoke/READOUT` = 0, DONE exactly 16 of 16 ended, rc 0, for that job, no STOP or FAILED, and the job's
   `.out` present. `full-go.txt` is written at repricing time, as its own commit after the smoke fetch is committed.

Then a single ssh step (the cert is checked again with wall+300) runs under `timeout -k 10` and `nice -n 19`. The
step's ssh rc is the exit code. A fetch then runs its pass check (exit 9, FETCH-FAIL): ssh rc 0; exactly one
`tar_rc=` line and it is `tar_rc=0`; the `== fetch N files` count equals the tar's member count; every member is on
the fixed list (no `..`) and is a regular file. Only then is root/ unpacked.

Receipt layout (OUT = `$OUTROOT/<mode>[-<kind>]-<UTC>`): `preflight.txt` (the gates line, verbatim),
`remote-commands.txt`, `script-sha256.txt`, `launcher-sha256.txt`, `window.txt`, `utc.txt`, `<step>.out.txt`,
`<step>.err.txt`, `<step>-rc.txt` (step `s` for deploy/queue/smoke/full, `fetch` for a fetch). A fetch also writes
`pass-check.txt`, `tar-list.txt`, `FETCH-SHA256.txt`, `root/`, `root-renames.txt`, and `fetch.out`, the tar, in
place of `fetch.out.txt`.

`.gitignore` drops `*.out`, `*.err` and `*.log`, so the launcher uses that mechanism for the one file that must stay
uncommitted. `fetch.out` is the only OUT file `.gitignore` matches. Every other OUT file has a name git carries: each
root/ member named `*.out`, `*.err` or `*.log` gets `.txt` appended, which includes the job log
`fs4_t0_<kind>_<job>.out.txt` that the full-go gate reads. The tests check this with `git check-ignore`
(`Launcher.ignored`).

The 12-10 T0 receipts used other names (fs4-readout's spec, 12-14). Old → new:
`command.txt` → `remote-commands.txt`; `rc.txt` → `fetch-rc.txt`; `fetch-stderr.txt` → `fetch.err.txt`;
`preflight.txt` → `preflight.txt` (now the launcher's gates line); a root/ `*.out|*.err|*.log` → the same name + `.txt`.

The login and fetch bodies are each one `{ ...; exit; }` group with `exec < /dev/null`. That way a child that reads
stdin cannot consume the rest of a `bash -s` script.

## Step-A inputs (tier3-design, #2189)

M = `c235a9d139955c2219603e7d44bb41c2f09b901a` (re-pinned 2026-12-16 after the GPU re-bind of sbatch_fs4_t0.sh, #2225;
was 012d9cc6; only sbatch_fs4_t0.sh moved). OUT = `/pscratch/sd/j/josephrb/fs4-20261210b`, D = `$OUT-deploy`;
both must be new. The bound list is tier3's 15 files in tier3's order, plus the T0 path's 19-module nd-unfolding
import closure: 34 files (`make_t0_fleet.py` TIER3 + CLOSURE; `test_t0_fleet.Bound` recomputes the closure). The
input pins (npz, bkg, F0b) are in the login's constants block. The generator reads every bound file at `STEP_A_M`
(never HEAD), so a later main commit cannot move a pin; `test_the_generator_reads_m_not_head` checks it. The ratio-relocation check stays with cov2d.

## Commands

```
# regenerate / check (any host)
python3 -B make_t0_fleet.py [--check]
# tests (fleet: an interpreter with numpy; bare python3 has none)
/Users/josephbailey/miniconda3/bin/python3 -B test_t0_fleet.py
# mutants at a committed head
/Users/josephbailey/miniconda3/bin/python3 -B mutants_t0_fleet.py --head <40-hex> [--baseline-only] [--only id,...]
# a launch (after the director's GO by launcher sha and cov2d's window with this mode's token)
bash connect_fs4_t0.sh <launcher sha256> <ACK-COV2D-FS4T0<FAMILY>-…> <mode> <M | kind job> [--check-only]
```

## GPU bind (DIR-ORDER-T0-GPU-REBIND-20261215, refill 2026-12-16)

- **Submit flags.** `SB=(-A m3246_g -C gpu --gpus-per-node=4 --exclusive --no-requeue)` is copied verbatim from
  `arrays-a-20261210/login_arrays_a.sh:279` (at c235a9d1), except `-N`, which each mode sets. On the sbatch command line these flags
  override the job script's `#SBATCH --account=m3246 --constraint=cpu --qos`.
- **Readback.** The readback requires `Account=m3246_g` and exactly `gpu_debug` (smoke) or `gpu_regular` (full), and
  requires `Features=gpu` (the `-C gpu` override took). A failed scancel after a mismatch says so instead of "cancelled". The full job is told `gpu_regular`, which the job script's QOS check matches exactly.
- **Lanes.** `LANES=8` in the login reaches the job as `T0_LANES` through `env -i`. A lane cap is a commit to that
  line, so it gets a new login sha and a new GO.
- **Window token.** The cov2d window token for smoke or full should reserve GPU node-hours. The launcher only reads
  the `reserve=` line; it does not check it.

- **Checks for the refill.** `test_t0_fleet.py`: 60 OK, 0 skips. Change-only mutants: run 5 at 52cfdb86,
  `mutants-run5.txt`, 16 of 16 killed. Full run (the director's order on #2228, before the smoke GO): run 6 at
  5d1a02cd, `mutants-run6.txt`, 96 of 96 killed. The outside read (codex-school gpt-6.2-sol high, excerpt packet: the whole
  package trips P01) is in `reads/read1-codex-school-refill-20261216/`. Its dispositions are in that folder's `run.txt`, which also
  notes the first packet the P01 filter refused. Nothing was sent for that packet.

## Open

- No fleet window opens before E08. cov2d has not yet installed `/home/agent/.cov2d/window.lock` on the fleet, so
  the first window's `--check-only` will be the first live exercise of the cert gate on the fleet.
- CLOSED 2026-12-15, sibling parity (director 2026-12-15, was due 12-20): login_t0.sh now carries the arrays-a/F0
  unended-cov2d check in every mode (above); tests `test_an_unended_cov2d_job_stops_every_mode_before_anything_is_written`,
  `test_sacct_is_asked_for_14_days_of_our_jobs`, `test_cov2d_states_names_and_a_failed_sacct`; mutants `cv*` (run 4 at
  125da2f2, `mutants-run4.txt`: 84 of 84 killed). In the
  same re-pin the header now says the SUMS block holds the bound files' blobs at M. This changed SL_SHA, so the
  launcher's sha changed and DIR-GO-FS4T0-20261215 (launcher b48cfed0) no longer applies: the new launcher needs a
  fresh GO (director 2026-12-15: T0 waits on the m3246 top-up; nobody runs T0 at either sha until then).
- Optional post-v2 KI (owner: power-predicate, 12-20): an explicit CERT/KEY/OUTROOT mapping. On the fleet,
  /Users/josephbailey is a bind mount of /home/agent, so no re-pin is needed now.
