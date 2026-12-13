# LL5D data-central check at M' (fs4-readout lane)

This package re-runs the LL5D data central (RS4's `data-central` row, main + repeat) with the producer at M'
(`ens_ll5d_cbind.MPRIME`, the #2116 merge). It checks that the five producer modules changed since RS4 leave the
unfolded arrays unchanged. Every number below is computed by `make_dc.py` or recorded in `tables/code-delta.json`.
Re-measure them there; do not copy them from here.

## Why a new entrypoint

`ensemble_data.py`'s C-BIND mode pins each producer module to the REFERENCE's `meta.code_sha256`, which is the RS4
producer's code. At M', five modules differ (`tables/code-delta.json` `files`), so a plain C-BIND re-run stops at
C-PINS. The director ruled design (1):

- `ensemble_data.py` is NOT modified. `ens_data_delta.py` imports it and replaces three module globals:
  `code_pins` (the five re-pins), `check_binding` (normalization + verdict) and `publish_verdict` (record fields).
  All other C-BIND checks run unchanged. `make_dc.py` refuses to generate unless `ensemble_data.py` and
  `ensemble_common.py` are the bytes RS4 ran: the `wrapper_code_sha256` of RS4's own main and repeat records
  (exactly those two files, one block per pass), read from the committed RS4 fetch, which is itself pinned by
  sha256 (`RS4_SHA256`; read 2 finding 5, read 3 finding 5). `test_dc.Install` also checks `ensemble_data.py` against the
  pilot part's bound row.
- The five triples (path, old sha256, M' sha256) are COMPUTED by `make_dc.py` from `git show <commit>:<path>`.
  Each old sha256 is checked equal to the reference code RS4 recorded. The unchanged modules are listed with
  old == new.
- `ens_data_delta.py` refuses:
  - a table that does not declare exactly five changed files;
  - a table other than this package's committed `tables/code-delta.json` (by path), an
    `--expect-code-delta-sha256` other than the entrypoint's own `TABLE_SHA256` pin, or a table whose bytes are not
    that sha256 (read 2 finding 1; `make_dc.py` refuses when the pin is not the generated table's);
  - an `--expect-identity` that is not the table's recorded RS4 identity;
  - an `--expect-reference-sha256` or roster digest that is not the one RS4's own records hold (`rs4` in the table;
    read 3 finding 1). The launch uses ensemble_data's default release roster, which is RS4's;
  - a sixth differing digest, or a reference `.py` key set that is not the table's;
  - a reference pin that is off the table's old sha;
  - a deploy file whose sha256 is not the M' sha, a missing file, or a symlink;
  - an ensemble_data argv that is not C-BIND mode (`--make-table` or `--reference-free`);
  - a producer path that is not the login's deploy layout (`git worktree add --detach`): a worktree ROOT (`.git` a
    regular file, so a subdirectory is refused rather than resolved to its parent) whose git directory is
    `<repo>/../wrapper/.git/worktrees/<id>`, whose `commondir` is that wrapper's `.git`, and whose `gitdir`
    backlink is this `.git` (so a copy of the `.git` file in another directory is refused: read 3 finding 2);
  - a producer HEAD that is not `new_commit`. The HEAD is read from the worktree's detached `HEAD` file; NO git
    runs, so no git config, include or symlinked metadata is followed (read 3 finding 3). The producer path is the
    value ensemble_data's own parser (`parse_cli`) gives, so a second spelling cannot move it. Every path read
    (the producer, its `.git`, the wrapper's `.git`, the git directory, `commondir`, `gitdir`, `HEAD`) is checked
    against ensemble_data's cov2d fence (as written and resolved, as `ensemble_data.main` does) and must not be a
    symlink and have one link (lstat), before it is read; each link target is fence-checked before it is resolved. On any of these the entrypoint stops with rc 8 before installing anything or
    calling `ensemble_data.main`.

## Verdict (director's amended (e))

Per product (main and repeat), `check_binding` computes three lines before the original C-BIND runs:

- (i) the identity of the non-meta arrays, remade vs saved. They must be equal.
- (ii) the product identity after normalization. It must equal `--expect-identity`, which is RS4's `4c989589…`
  (`tables/code-delta.json` `rs4`, s.out lines 2098 main and 4196 repeat).
- (iii) the raw identity. It is recorded and expected to differ, because the meta carries the code digests.

C-DELTA-VERDICT = (i) AND (ii) AND the normalization passed. The normalizer (`fixval_core._meta_code_normalized`,
by import) changes only `meta.code_sha256`'s five delta keys. Each key must be at its M' sha and the reference at
the old sha, and the key sets must be equal. The normalizer replaces a key even when it is off, so (ii) alone cannot
see a wrong M' digest; the normalization's own pass is therefore part of the verdict (read 1 finding 1).

Two printed lines, at different times:

- `DELTA-PRODUCT PASS|FAIL …` at C-BIND, with all three digests. It is NOT the verdict: C-BIND, the capture and pin
  checks and the record still follow. The three lines also go into the C-BIND result, so a run that stops at
  C-BIND keeps them in `STOP.json` (read 1 finding 7).
- `DELTA-VERDICT PASS|FAIL record=<verdict> rc=<rc> normalized=<id> raw=<id>` after the original `publish_verdict`
  has written `run.json`. It says PASS only if the record's verdict is PASS, the publish returned 0, and
  C-DELTA-VERDICT passed.

The check PASSES only when main AND repeat each print `DELTA-VERDICT PASS` with `normalized=` equal to RS4's
identity, and pilot-c's C-REPEAT passes. `verdict_dc.py OUT` applies this to the committed fetch OUT from the
records themselves. For each pass it checks run.json's C-DELTA-VERDICT (all three lines, the normalization,
`code_delta` naming this table and M'; the normalization's own flags and each file's reference, remade and
declared digests against the table). It ties run.json, ensemble_data.done, SHA256SUMS (strictly parsed, no
duplicate row) and each published npz digest to the fetch-time MANIFEST and the job log's hash lines, and requires
the data central's directory to hold exactly those six files (so a STOP.json or an extra product fails). The job
ids must be numeric and agree across the fetch's job lines, the job logs' names and the records. pilot-c's
c-repeat.json must be its MANIFEST row, pass with both steps PASS, and carry bitwise pairs equal to the members'
published column and union digests; main's identities must equal repeat's. The fetch frames every tail by its byte
count, so nothing a member printed is read as framing, and the reader refuses a truncated or ill-framed OUT. It
reads only the table the entrypoint pins (`TABLE_SHA256`). Read 4 added: sacct's allocation row `COMPLETED 0:0` and
the job log's `run_pilot_c rc=0` for each job; run.json, ensemble_data.done, SHA256SUMS and c-repeat.json equal to
the hash lines the jobs printed at job time; C-BIND's own pass and capture flags and RS4's reference and roster
digests in each record; no framed record beyond the three per pass. It prints one row per check and `DC-VERDICT PASS|FAIL` (exit 0/1; 2 = refused). `publish_verdict` also records `controls["C-DELTA-VERDICT"]` and
`record["code_delta"]`, and fails when the raw identity does not equal the record's `product_identity_sha256`.

Per-run meta fields: the normalization adds no exception. ensemble_common's existing rules stay as they are:
`PER_RUN` (slurm_job, slurm_step, seconds_load, seconds_unfold, refinement.seconds, peak_rss_kib) is excluded from
the product identity, and C-BIND ignores those values when both sides have them. This is how RS4's own C-BIND
passed (read 1 finding 6). "Any other meta difference fails" means any field outside `PER_RUN` and the five keys.

RS4 chain: RS4's own C-BIND passed against this reference. Its main and repeat agree on the union and the w column
(s.out 69-70 == 125-126), and both report identity `4c989589…`. So (ii) ties the M' product to RS4's.

## Launch

- Driver: pilot-c's frozen `run_pilot_c.py` (S1–S6 and S8; S7 dropped: S2–S9 have no subject with one attempt).
  Run mode only.
- Jobs: 2 (main + repeat) × 1 GPU node × TL 00:45:00 = 1.5 GPU node-h. The values are on `login_dc.sh`'s `run)`
  line and its `SB=` line.
- Job prefix `ensdcm`; PW `/pscratch/sd/j/josephrb/ensemble-ll5d-datacentral-mprime-20261213`. The queue gate
  refuses a queued or running `ensdcm*` job and also an `enspilot*` job, the pilot part's gate (the same central
  reads the same staged inputs). A failing filter stops the login; it is not read as an empty queue (read 2
  finding 6), and the same holds for the inherited cov2d sacct filter (read 3 finding 6).
- Producer worktrees: the attempt's (M') AND the table step's (pilot-c's table entry, the old commit, so the
  kinematics table is RS4's). pilot-c's preflight resolves both (read 1 finding 9).
- `make_dc.py --check` (run by `connect_dc.sh` before the run connect, on M's clean tree) checks that every
  committed file is this generation. It then replays the login's committed-file gates in bash: L1 constants; L2 the
  table stanza, the producer listing and `RT` (exactly `--tables <table>:<its sha256>`, read 2 finding 4), and
  that the call sites use them: every line naming RT or TABLES is exactly the committed list (read 4 finding 3), the preflight is pilot-c's with `--producers
  "$DD"`, both sbatch lines pass `$TABLES` (read 3 finding 4); L3 the input roots; L4 the producers are in M's clone; L5 the job script's
  bound digest; L6 the roster; L7 the listed producers are exactly the set pilot-c's `load_tables` makes it resolve.
- `check_input_roots_dc.py` is `check_input_roots_p.py` plus one rule: the command
  `[ens_data_delta.py, opts…, "--", argv…]` is checked as `[ensemble_data.py, argv…]`. It refuses unless there is
  exactly one `--`.

## Reads

- Read 1: codex-school2, gpt-6.2-sol, effort high (`read1.txt`, packet at head b1747915).
- Read 2, a delta read of the read-1 fixes: codex-school2, gpt-6.2-sol, effort high (`read2.txt`, packet at head
  876dfc37).
- Read 3, a delta read of the read-2 fixes: codex-school2, gpt-6.2-sol, effort high (`read3.txt`, packet at head
  8cfb2493).
- Read 4, a delta read of the read-3 fixes, its prompt stating the threat model: codex-school2, gpt-6.2-sol, effort
  high (`read4.txt`, packet at head d6179f26).
- Dispositions of both: `DISPOSITIONS.md`. Mutant runs: `mutants-run1.txt` to `mutants-run9.txt`.

## Files

| file | role |
|---|---|
| `ens_data_delta.py` | the entrypoint (hand-written) |
| `make_dc.py` | generator: `--check`, `--write`, `--out DIR` |
| `tables/code-delta.json`, `tables/SHA256SUMS` | generated, committed |
| `tables/dc-members.json` | generated at the login (`make_dc.py --out`), NOT committed |
| `check_input_roots_dc.py`, `sbatch_dc.sh`, `login_dc.sh`, `fetch_dc.sh`, `connect_dc.sh` | generated from the pilot part's, committed |
| `verdict_dc.py` | the verdict, read from the committed fetch OUT (laptop; not bound into the login) |
| `test_dc.py` | tests: real `code_pins`/`verify_pins`/`check_binding`/`publish_verdict`, 1-byte and 1-ULP variants; the login gates; the verdict reader on synthetic OUTs and on RS4's real fetch |
| `mutants_dc.py` | mutant runner on a shared clone (VM only) |
| `read1.txt`, `read2.txt`, `DISPOSITIONS.md`, `mutants-run*.txt` | the reads, their dispositions, the VM mutant receipts |

Commands:

    python3 -I -B make_dc.py --check
    python3 -B -m unittest test_dc
    python3 -I -B mutants_dc.py --clone DIR --head SHA      # on the VM, via hub/vm_campaign.sh
    python3 -I -B verdict_dc.py <committed fetch OUT>

## Known limits

- `s5p_numerics.py` at M' imports `s5p_truths`. It has no `meta.code_sha256` key, so no pin binds it; only the clean
  deploy at M' does.
- Two of the five delta modules (`s5p_numerics.py`, `unfold_2d_omnifold_unbinned.py`) changed through commits other
  than KI-113 between the old commit and M'. The check covers all five together; it cannot attribute a difference to
  one of them.
- KNOWN_ISSUES 113's `s5c_unfold.completeness_forwarding()` is not entered. The data central's pair is `-:-`
  (`make_pilot_part.py`'s one argv substitution), so `s5p_numerics` builds no bootstrap replica: the
  `bootstrap_replica` call needs a bootstrap seed. Then `mark_replica` registers nothing, and the completeness
  refusal at M' cannot fire. A replica path run through this entrypoint would need the swap.
- (i) compares the remade arrays with the saved tape reference. RS4's identity enters only through (ii).
- pilot-c's `run_pilot_c.py` is frozen and is used as-is. Its C-REPEAT compares the main and repeat files with each
  other; it does not re-check them against each member's published digests. A file replaced in both roots after
  the members finished would pass C-REPEAT (read 1 finding 4). `verdict_dc.py` closes this for the fetch: each npz
  must equal its fetch-time MANIFEST row, the job log's hash line and `ensemble_data.done` (read 2 finding 8). A
  replacement that also rewrote every record and both job logs would still pass; the jobs run unattended under
  the lane's account on pscratch.
- pilot-c accepts a table whose data-central row is `deferred` (read 1 finding 5). The table here is regenerated at
  the login and must equal `tables/SHA256SUMS`, and `test_dc` checks its one row is scheduled.
- The bound file rows include `nd-unfolding/ensemble/*.py` and `fixval/*.py` at the bytes of the trial head. A main
  merge that moves either set needs `make_dc.py --write` and the tests to be rerun.
- An exception raised inside the original C-BIND (after the three lines are computed) leaves the digests out of
  `STOP.json`; they are still in the member's stdout (`DELTA-PRODUCT …`), which the fetch keeps (read 2 finding
  7). Changing that path would change ensemble_data's STOP handling.
- Two needless STOPs, never a false PASS (read 2 findings 12 and 13): `make_dc.py --check`'s L2 replay splits a
  laptop `TMPDIR` that contains a space, and L4 checks producers against M's local history, so a producer only on
  a remote branch the laptop has not fetched is refused. Today the laptop TMPDIR has no space and both producers
  are ancestors of M. L4 is advisory in the other direction too (read 3 finding 13): a stale local ref can PASS a
  producer the fresh deploy clone lacks; the login's `git worktree add` then stops before any submit.
- `s5p_truths.py` (above) and a dirty producer worktree: the login refuses a producer whose `git status
  --porcelain` is not empty, at its commit; a standalone run of the entrypoint outside the login has only the
  pins, which do not cover `s5p_truths.py` (read 3 finding 2).
- The fetch's framed tails drop NUL bytes (bash command substitution). The tails are the members' text logs; a NUL
  there loses that byte of a diagnostic only. Every record is a FILE block, framed and hashed by its bytes (read 4
  finding 6).

## Connect gates for cov2d's fence (2026-12-13, after #2151)

cov2d's first diff of this package (a derivative fence of the pilot part's) found two gates that every launcher since
2026-12-13 has tightened. `make_dc.py` now renders both into `connect_dc.sh`:

- Power: AC only ("REFUSED: not on AC power", exit 3). The pilot part accepted battery at 25% or more.
- `certleft`: the director's Option A form (2026-12-13), byte-identical from `local out` on to eav139's
  `connect_f0_stage.sh` at 6427c175 (its C10 tightening: the from-date has the exact date shape). ssh-keygen is not
  piped, so its own rc gates. "Valid:" must occur exactly once, on a whole line of that exact shape. Only the seconds left leave the function, and any failure prints -1 or nothing; both callers accept
  only an integer.

- The login's queue read is `squeue --all --me` (the director, 2026-12-13, on cov2d's fence; R4/R5): without
  `--all` a job in a hidden partition is not listed and the gate reads an empty queue.
- PYTHONPATH is NOT unset (the director, 2026-12-13: RS4 parity; the member steps inherit /opt/nersc/pymon through
  the sbatch export, as pilot-c, the pilot part and RS4 did). cov2d gates it as a named exception.

Tests: `ConnectGates` (4 tests, with a stand-in for BSD `date -j` so they run the same on the VM) and `QueueRead` (2:
the rendered queue lines STOP on a job a fake squeue lists only under `--all`). Mutants: `acpower`,
`certpipe`, `certonce`, `certfrom`; `sqall`; `mutants-run7.txt` (two survivors, a fixture flaw) and
`mutants-run8.txt` (108 of 108 killed, before `sqall`) and `mutants-run9.txt` (109 of 109).
