# DECISION 2026-12-05: EAVAIL139 binding 3's P job (the patch package) is bound; M is named; CP1 and CP2 are restated

**Signed** by the director, 2026-12-05. Joseph may veto it at any time.

**Builds on:** DECISION-20261130c, which makes this the director's; EAVAIL139-V1 bindings 1 and 2; and the 12-03
Option R scope (core plus the cheap set, with the rest as OI-210).

## What is bound

The P job of `EAVAIL139-BINDING-3.md`, as merged by PR #1719. **M = `95800673abad21363da5f8bb0c6f3f417055bd49`**,
that PR's merge commit, on `origin/main`. The director re-hashed these files at M from git objects (sha256 prefixes),
all under `state/v2-20261130/eavail139/binding3/`:
- `EAVAIL139-BINDING-3.md` `fe6147ee`;
- the driver `eavail139_b3_job.py` `32885249`, and the equivalence tool `eavail139_equiv.py` `18a820cc`;
- the 2f glue `fd_ct_check_v2.py` `75668731`, which belongs to 2f's later U binding;
- `eavail139_b3p.sbatch.template` `faabdcc7`;
- `eavail139_b3p_connect.template.sh` `6723e5ec`, and the filled `eavail139_b3p_connect.sh` `073cb10e`;
- `fill_connect_b3.py` `85c30faa`, `make_config_b3.py` `ef3778a9`;
- the four P configs: `config-p-cv.json` `7b22448d`, `config-p-mp1.json` `cd2b17de`, `config-p-b5.json` `09a60e08`,
  `config-p-re1.json` `516fee11`;
- `protected-list.txt` `8573f1f7`.

The P set is 17 patches. b5_ALL is patched against its own merge, and its equality with MP-1 zero's patch is checked
by R4, not assumed. Before any patch is used, the four per-family fresh re-dump equivalence units run: E1 is truth
E_avail within 1 float32 ulp per row, with the count recorded; E2 is bitwise equality of the other arrays; E3
requires every denominator bin move to lie within 1 ulp of the crossed edge. The 5D CV unit alone uses the 2,801-row
sentinel alignment by value. A family whose unit fails STOPs alone.

## Evidence, and the director's ruling on it

- **Reads.** Four rounds by two model families: codex-school2, with Grok and then agy gemini-4-hydrogen-high.
  - In round 1, codex found 3 BLOCKERs, all fixed. The most important was that the equivalence tool never loaded
    the protected-path fence, so every unit would have failed at runtime. The new test runs the real source path.
  - Rounds 2 and 3 found no BLOCKER.
  - In round 4, agy read it as READY. codex found two rule-(a) items: a read identity that might not equal the
    verified one, and an rc a step doesn't allow. Both were fixed. The two MINORs are stated limits in §6b.
- **The director's closure review** of the final non-test diff, `8c611d32..590cabd3`, found it CLEAN once two
  fail-open edges were closed: a verified reader with no receipt now STOPs, and the equality of step names already
  implies equal lengths. Under the read cap and the stop rule, this review stands in for a fifth round.
- **Residuals the director accepted** (§5b/§6b) include: the fill-time-only NPZ size ratio (the job sha-verifies
  every input); a job queued between the second fence and sbatch; remote git-status, list and flag swaps; and the
  population-identity residual against CV, stated per family as a sha chain plus the recorded check, or "no such
  check is recorded".
- **CPU budget and gate.** The iris read of 12-05 05:52Z shows 86.4 m3246 CPU node-h left. The P job holds 4.00
  node-h. The connect runs `timeout 120 iris` in the submit's own session and refuses if held > (Allocated − Charged)
  − 20.
- **cov2d's fence** at 590cabd3: FENCE CLEAR.
  - The only protected relation is the baseline_flux MC, read by the patch tool's `copy` under O_NOATIME (route
    f82440e2), once per family, with a STOP on any atime change.
  - nn_dump_inputs' `--mcfile` default is defused, because step_redump requires the exact five flags and a run-owned
    copy.
- **A test-only fixture defect.** `.gitignore` kept two iris fixtures out of the commit, so `test_connect_b3p.py`
  fails on a fresh clone. The fix (rename to `.out.txt`, bytes unchanged) is test-only and changes no bound byte.
  The P submit waits for that fix to be green on main.

## Checkpoints (restated)

- **CP1 = the P job bound by 2026-12-06 18:00Z.** Met by this record.
- **The wave-1 U packages** (2a, 2c/2c′, 2e, 2f job A) are bound as one U-job binding by 2026-12-07 18:00Z, with
  order 3 as a separate login binding. The U submit follows P's fetch.
- **CP2 = wave 1 fetched by 2026-12-08 18:00Z.** If CP2 misses, v1 keeps 135 MeV for the affected results, with no
  new ruling (as decided 12-04). For 2f, the 12-04 trigger (iii) applied: the glue cleared its reads, so 2f stays
  in CP2.

## Order (the NERSC order cov2d proposed and the director adopted, 12-05)

IBUCOV-F's M5 redeploy, its smoke, and its bulk submit come first. Then cov2d's guard rev 7 pins the bulk's four
job ids, and the **P submit** follows. If P is ready first and IBUCOV-F is not, P may go first.

The P submit needs, in order:
1. the full 83-mutant run with 0 unkilled;
2. the fixture-fix PR green on main;
3. the director's GO;
4. a fresh cov2d ack, on AC, in an ON block with no OFF gap before P's fetch.

Binding authorizes nothing by itself.

## Disclosure rule

cov2d's condition 3 applies.
