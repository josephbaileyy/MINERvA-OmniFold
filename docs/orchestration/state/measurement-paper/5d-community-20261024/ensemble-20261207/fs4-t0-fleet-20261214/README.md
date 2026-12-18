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
| `test_t0_fleet.py` | 74 tests. The Login and Fetch classes are Linux-only, so on the fleet nothing skips |
| `mutants_t0_fleet.py` | mutant runner (shared clone of a committed head; baseline + skip census; cleanup in a finally) |
| `reprice_t0_full.py` | the full run's repricing from the committed smoke fetch receipt: writes `full-go.txt` and `reprice-<job>.txt` only if the gate passes (see "Full run") |
| `test_reprice_t0_full.py` | its tests (fixture receipts in a private temp repo; the real queue regenerated at M) |
| `mutants-run*.txt` | mutant receipts |
| `FULL-GO-REQUEST-20261217.txt` | the pre-built full GO request (blanks until the smoke is fetched) |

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
9. full only: the repricing gate (8). `full-go.txt` is committed and clean and has exactly six lines: `M=`,
   `smoke_job=`, `receipt=<repo path of the committed smoke fetch OUT>`, `total_nodeh=`, `max_node_nodeh=`, and the
   fixed `gate=lanes_only_excludes_pre_t0_300s_and_readout_600s`. The gate needs 1.4 x total ≤ 5.5 and per node ≤ 0.5
   (DIR-RULING-T0-FULL-PRICING-20261216; ruling C's 4.0 before it). The tool's committed record `reprice-<job>.txt`
   must sit beside it, name `full-go.txt`'s git blob, and show the gate passed; the receipt may hold no STOP or FAILED
   at the top or in any `node-*/`. The receipt's `pass-check.txt` must have passed, with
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
  requires Features to match `^gpu(&a100)?$` (the `-C gpu` override took; Perlmutter prints `gpu&a100`, A2). A failed scancel after a mismatch says so instead of "cancelled". The full job is told `gpu_regular`, which the job script's QOS check matches exactly.
- **Lanes.** `LANES=8` in the login reaches the job as `T0_LANES` through `env -i`. A lane cap is a commit to that
  line, so it gets a new login sha and a new GO.
- **Window token.** The cov2d window token for smoke or full should reserve GPU node-hours. The launcher only reads
  the `reserve=` line; it does not check it.

- **Checks for the refill.** `test_t0_fleet.py`: 60 OK, 0 skips. Change-only mutants: run 5 at 52cfdb86,
  `mutants-run5.txt`, 16 of 16 killed. Full run (the director's order on #2228, before the smoke GO): run 6 at
  5d1a02cd, `mutants-run6.txt`, 96 of 96 killed. The outside read (codex-school gpt-6.2-sol high, excerpt packet: the whole
  package trips P01) is in `reads/read1-codex-school-refill-20261216/`. Its dispositions are in that folder's `run.txt`, which also
  notes the first packet the P01 filter refused. Nothing was sent for that packet.

## Full run (DIR-RULING-T0-FULL-PRICING-20261216)

The full run is its own GO after the smoke: `full <M>`, token family `FS4T0FULL`, families `fs4_t0_full` (a new job
family, named to cov2d by its GO), GPU m3246_g, `-N 8 -q regular --time=00:45:00`, readback `gpu_regular`, LANES=8.
Its queue at M is 101 one-unfold rows in 8 shards (13,13,13,13,12,12,12,13): control/stability 51, B0/closure 40 (the
C3 rows), control/closure 10.

Sequence: smoke fetch → commit the receipt → `reprice_t0_full.py --receipt <it> --write` → commit `full-go.txt` and
`reprice-<job>.txt` as their own commit → the full GO request → full → its status check → fetch full → commit.

- **Pricing** (`reprice_t0_full.py`, fs4-readout's capgate (b) method). Each smoke row's (.end − .start)/unfolds is a
  GPU per-lane rate. Each full shard is priced by the bound `estimator_stability_probe.project()` from a git archive
  of M, with the smoke's rows as measured rows. R1: B0/closure, which the smoke does not run, is priced at the slowest
  smoke rate of its row family (the smoke's `fs4_T0R_w_C3_*` rows), named in the record; with no same-family smoke
  row the tool exits 8 (never the CPU prior UNIT_S). R2: the gate total prices lanes only; the time to T0 (the job's
  300 s ceiling) and its 600 s readout reserve go in the reserve, and `full-go.txt` says so in its sixth line.
- **Gate.** 1.4 x total ≤ 5.5, every node ≤ 0.5 (the launcher's exit 8; the tool applies the same numbers). Ruling C's
  4.0 was raised before the smoke so that a GPU rate up to ~880 s/unfold does not send a passing smoke back for a new
  launcher and a second smoke. The per-node 0.5 and the TimeLimit's 6.0 (8 × 0:45) are unchanged and bind near
  900 s/unfold either way. `CAP_LEFT 4.0` in the login's full line is the job's own cap (0.5 per node), not this gate.
- **Ties.** The record names `full-go.txt`'s blob, and the launcher refuses a `full-go.txt` without its passing record.
  `reprice_t0_full.py --receipt <it> --check` re-derives both files and exits 1 on any difference; the full GO request
  carries its output. The tool reads READOUT and DONE as the launcher does (trailing newlines dropped, nothing else),
  takes stamps only from `node-0/` and `node-1/` (any other node directory refuses), and accepts only epoch-number
  stamps. A smoke row without a finished pair gives no measured rate: exit 8, nothing written.
- **Reserve** (GPU node-h, the window token): charge = 8 × min(2700, 300 + max W_k + 600)/3600 with W_k the node's
  priced lane wall; reserve = min(6.0, 1.4 × charge rounded up to 0.1). The readout has no timeout of its own, so a
  readout longer than 600 s can charge more than this figure; the TimeLimit still bounds the charge at 6.0, and the
  window's hold stays 6.0 GPU node-h (ops, 2026-12-16). Expected figure for the ledger: 101 × 0.028559 = 2.88 GPU
  node-h (DIR-RULING-T0-COSTING-20261216), until the smoke's measured rates supersede it.
- **E witness.** The full GO also needs tier3's E witness (fix-study-20261209/step4/e-witness) fetched and committed,
  its three rows (`E1_-`, `fs4_T0B0_C3_s800008`, `fs4_T0B0_B_closure_nuwro`) bit-identical to their CPU references, and
  the director's acceptance. The full GO cites that receipt and verdict.
- **Fetch.** `fetch full <job>`, family `FS4T0FETCHFULL`, WALL 1200 s; the cert gate needs WALL+900 s left.
- **Checks.** Reads: `reads/read2-codex-school-fullgo-20261216` (FAIL, fixed) and the scoped
  `reads/read3-codex-school-fullgo-fixes-20261216` (FAIL, fixed; one residual disclosed there: the launcher does not
  re-price, so `--check` at the repricing commit is the price check). Receipt run at 33e12851: test_reprice_t0_full 24
  OK, test_t0_fleet 61 OK, mutants run 7 11 of 11 killed (`mutants-run7.txt`).
- **Copies of the old 4.0 elsewhere** (the sweep): tier3's `t0-fix/README.md` (ruling C, step 4) and
  `t0-rerun/STEP-A-PLAN.md` §5 stated 4.0; tier3's #2252 (merged) marks both superseded by
  DIR-RULING-T0-FULL-PRICING-20261216. No other package (e-witness included) carries this gate.
- **The full GO request** is pre-built in `FULL-GO-REQUEST-20261217.txt`, with blanks for the smoke job, receipt,
  repricing commit, E witness and fence rev 1.4. It holds: the expected values over a range of smoke rates; the
  fence and guard coverage (rev 1.3 does not fence full or fetch-full, so rev 1.4 is needed); and window 10
  (DIR-RULING-T0-FULL-ORDER-20261217).

## A2: the readback fix and the pscratch quota gate (DIR-RULING-T0-A2-20261217)

The A1 smoke (job 63360014) STOPped at the readback. Perlmutter prints `Features=gpu&a100`, and the login required
`gpu`. The job was cancelled while PENDING, and nothing ran (`receipts/smoke-20261217T133037Z`). A2 makes two changes:
- It accepts `^gpu(&a100)?$`.
- It adds `quota_ok` before the smoke and full submits: showquota's one pscratch row, used + NEED <= 90% of quota in
  space and inodes, with one display unit counted against us on each side. NEED is smoke 0.1 GiB / 400 inodes and
  full 0.5 GiB / 1500 inodes.

Read 4 (codex-school, HIGH) found the first A2 UNSAFE. Its fixes: the quota parser is exact Python on showquota's
stdout only, with strict structure; the readback needs scontrol rc 0 and each field exactly once
(`reads/read4-codex-school-a2-20261217`, `DISPOSITIONS.txt` "Read 4"). Read 5 found the fix UNSAFE too. Now showquota
is read 2>&1 (the director) as one contiguous table, the readback is parsed by Python from scontrol's stdout, and
every status is taken in an if (`reads/read5-codex-school-a2-fix-20261217`, `DISPOSITIONS.txt` "Read 5"). Read 6, the
last read under the director's cap, made the final pair. showquota's streams are captured apart, with the table on
exactly one of them, and indented table lines count. The readback values reach bash only through the parser's file.
nocasematch is off. KI-146 and KI-147 hold the accepted items (`DISPOSITIONS.txt` "Read 6").
Its tests read the committed real readback and eav139's committed showquota, not hand-made forms. Deploy and queue
from A1 stand (`receipts/deploy-…`, `receipts/queue-…`); A2 touches neither payload. Shas and the diff extent are in
`STEP-A-REPIN-20261217-A2.txt`.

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
