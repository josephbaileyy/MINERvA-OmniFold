# GO forms: the F0 re-validation, smoke-r then submit-r (eav139, 2026-12-22)

These are requests. Nothing here has run. Each step needs the director's GO line and cov2d's window token.

**Why.** F0's R2 verify was SCOPED_INCOMPLETE on C-SAMECODE alone (222 of 222 members verified). Its reference must be
each (writer, role)'s PASSING 135 validation at the code F0 ran (DIR-RULING-F0-SAMECODE-REF-1220 (i),
DIR-RULING-F0-ROLE-1220). These two runs are that validation. The old GO-F0-REVAL-SMOKER-1220 is void.

## Common to all four steps

| item | value |
|---|---|
| M | `06351d6468a9a807c2cc5871e5312e0dae76f269` (origin/main) |
| package | `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210` at M |
| connect_f.sh | `c892357f18fb3838aa6a0d7fd9e6f6b72a336c84d1b54b1eec09d9fb45abd701` |
| login_f.sh | `2ea6d8e9a0c51dbf72d2e8ab831e263eec40b997a795ebc79f9caeb3f6eafb4c` |
| fetch_f.sh | `1e469e5a850ce663130bc417274b62cd1ef50957eddb6a5704c081c847878c70` |
| tables/reval-members.json | `6d61ca9b23b7859b4868da9434d16f20a7ff5c170cff2dbdadaa9e3f5f28c3f8` |
| check_smoke_receipt_f.py | `b3963fcdbed64a2e77a30fd68c48d333c6dd1cf9c2dbbad510bcbe6cac08ccf7` |
| pass rule: check_reval.py | `bf4104ecf17c7e5ef744131e3a40bd843314a012cefe266b5ad34373faff7449` |
| its tests: test_check_reval.py | `d1a280e559bd8efebee6f92f8d33e4b6eaad9e144322ff58f99175198d12f283` (14 OK; 12 hand mutants killed) |
| members | m5 s5p_nullexp/null; m6 s5n_pseudo/pseudo; m7 pvl_unfold/closure; m4e s5p_nullexp/expectation |
| diff | the package is unchanged since #2465 (read by the director at 6da4fcea). The eight code-set files are unchanged since F0's C 7ceea281. |
| account | m3246_g; one GPU node per job; two jobs per run (main, then repeat after it) |
| inodes | 22,797 per run, measured at M (`receipts/measure-06351d6468a9a807c2cc5871e5312e0dae76f269.txt`); the login STOPs above 38,000 |
| writes | on pscratch: only the run's own new PW (below). On the fleet: the OUT directory. The login refuses if the PW exists. |
| reads | `ensemble-stage-20261208` inputs, bank and bank_detector; two pv-ladder paths m7 names; HPSS `f0b.tar` (four references) |
| login STOPs itself on | a queued `enspilot*` job; an unended `cov2d*` job; the run above half the m3246_g balance; under 50 GiB of pscratch headroom |

**LIVE conditions, all measured by cov2d before the token:**
1. The fence for this mode at M is CLEAR, and cov2d confirms finalpr r1.1 matches the shas above.
2. Free inodes are at least 22,797 + 30,000 = 52,797, plus the measured need of any deploy that has a GO and has not yet landed.
3. No `enspilot*` job is queued, and no `cov2d*` job is unended.
4. The key has at least 2,700 s left for a run, or 2,100 s for a fetch (the launcher's own gate).
5. setA goes first. cov2d may place this beside it if condition 2 still holds with setA's need counted.
6. The token lists EAV139_EXEMPT_JOBS.

**Order within a step.** `--check-only`, then ONE connect, no retry. Then the OUT is committed and pushed unread, cov2d
counts it, and only after its CLEAR is it read.

## Step 1. smoke-r RUN

    bash connect_f.sh c892357f18fb3838aa6a0d7fd9e6f6b72a336c84d1b54b1eec09d9fb45abd701 <token> smoke-r 06351d6468a9a807c2cc5871e5312e0dae76f269 --check-only

then the same without `--check-only`.

- **PW:** `/pscratch/sd/j/josephrb/ensemble-final-smoke-reval-20261220`. **Jobs:** `enspilotfsr_main`, `enspilotfsr_repeat`.
- **Cost:** debug QOS, 0:30 each: at most 1.0 node-h. December's smoke, three members, used 1,136 s and 921 s, 0.57 node-h.
- **PASS rule:** `s-rc.txt` is `0`, and `s.out` has exactly one line `SUBMITTED mode=smoke-r main=<id> repeat=<id>` and no
  line starting `STOP`.
- **On anything else:** stop and report. A failed job's log is fetched and read before any other connect.

## Step 2. smoke-r FETCH (after both jobs have ended)

    bash connect_f.sh c892357f18fb3838aa6a0d7fd9e6f6b72a336c84d1b54b1eec09d9fb45abd701 <token> fetch smoke-r --check-only

then the same without `--check-only`. Read-only, 0 node-h. It also runs if a job failed: it is how the log is read.

- **PASS rule:** `python3 check_reval.py <s.out> smoke-r 06351d6468a9a807c2cc5871e5312e0dae76f269` exits 0. It needs:
  1. the package's own receipt rule: both jobs and all steps COMPLETED 0:0, wrapper clean at M, all four members PASS in both
     passes, C-REPEAT PASS;
  2. each member's run record PASS, with its (writer, role);
  3. each member's code set equal to F0's, file by file;
  4. the product identity equal for m6, m7 and m4e.
- **The named check, m4e == a1fa35bc.** It cannot be a file sha256: the npz stores slurm_job and seconds, so F0's own copy of this
  member is 09149eff, not a1fa35bc. The identity hash covers every array byte and the meta minus the per-run fields. The meta
  also stores the `--hypothesis` path, which here is under this PW, so the expected value is computed from the committed
  reference bytes at that path: `12b270a93d71366edcd931f5e85eb4a168633fb54eb9a3aca24bcaccebe709eb`. Control: the reference as
  saved gives 7500c166, the identity F0's member recorded.
- **Limit:** m5's reference bytes are not committed, so m5 has no identity check. It has the code guard, the wrapper's own
  controls and C-REPEAT.

## Step 3. submit-r RUN (draft, for early reading)

First, one commit adds the smoke-r receipt and this line to `smoke-pass.txt`; the launcher checks it against HEAD (exit 8):
`smoke-r PASS M=06351d6468a9a807c2cc5871e5312e0dae76f269 RECEIPT=<path> SHA256=<sha256>`.

    bash connect_f.sh c892357f18fb3838aa6a0d7fd9e6f6b72a336c84d1b54b1eec09d9fb45abd701 <token> submit-r 06351d6468a9a807c2cc5871e5312e0dae76f269 --check-only

then the same without `--check-only`.

- **PW:** `/pscratch/sd/j/josephrb/ensemble-final-reval-20261220`. **Jobs:** `enspilotfr_main`, `enspilotfr_repeat`.
- **Cost:** regular QOS, 1:00 each: at most 2.0 node-h. The same four members as smoke-r, so about 0.6 is expected.
- **Inodes:** 22,797 again. smoke-r's deploy is listed for cleanup right after its fetch PASS (INODE-ORDER-1222).
- **PASS rule:** as step 1, with `mode=submit-r`.

## Step 4. submit-r FETCH (draft)

    bash connect_f.sh c892357f18fb3838aa6a0d7fd9e6f6b72a336c84d1b54b1eec09d9fb45abd701 <token> fetch submit-r --check-only

- **PASS rule:** `python3 check_reval.py <s.out> submit-r 06351d6468a9a807c2cc5871e5312e0dae76f269` exits 0. m4e's expected identity at this PW is
  `de30970f94552d160e12e80d31b333fff636ed0299e4dd62326f9eb029cee6c2`.
- **Then:** the PR that fills SAMECODE_SHA from these run records, and the F0 re-verify under its own GO.
