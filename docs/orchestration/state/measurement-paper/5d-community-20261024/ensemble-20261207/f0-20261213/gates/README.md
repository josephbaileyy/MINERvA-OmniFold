# F0 rows 1–4: the gates package (eav139, 2026-12-13; (1b), PR:head 13T23:00Z)

F0 rows 1–4 are 222 DEF 135 reproduction members (F0-SCOPE.md ruling (a): every member passes C-BIND against its
f0b reference). This package holds their member table, their gates and the CPU + GPU smoke pair. **It authorizes no
run.** Every NERSC step needs a director GO that cites the CPU and GPU balances read at that time, inside a cov2d
window. The stage package (`../stage/`, merged at `ed6396d5`) puts the inputs and the 222 references under
`ROOT=/pscratch/sd/j/josephrb/eav139-f0-stage-20261213`; this package reads them only there.

| file | what |
|---|---|
| `make_f0_tables.py` | builds `tables/f0-members.json` (222 members) and `tables/f0-reads.tsv` from committed records, by `git show`; `--check` regenerates and compares bytes |
| `f0_gates.py` | the gates (standard library only; runs under `python3 -I -B -S` on login): `member`, `credit`, `sbatch`, `scan`, `postfetch`, `smoke`, `packsmoke`, `production`, `preflight`, `job` |
| `sbatch_f0_member.sh` | the job: ONE member on ONE leg (`cpu` = the CPU-code leg, or `gpu`; both on a GPU node under m3246_g, DIR-RULING-F0-CPU-LEG-POOL-1217), arrays-a's environment hardening, then `f0_gates.py job` |
| `sbatch_f0_pack.sh` | the packed job: K ≤ 2 members of one producer group on ONE GPU node, the same hardening, `f0_gates.py packcheck` first (gpu only; 1..K distinct members, one class and one group, that group's producer commit), then each member's WHOLE `f0_gates.py job --in-step` inside its own `srun --exact -n1 -c 32 --mem 56G --gres=none` step, in parallel; each member writes `status/member-<pool>-<name>.rc` (`rc=<n> end=<UTC>`) the moment it exits, atomically (a temp file, then `mv`; a failed write is reported), and the pack's status is read from those files: a member counts as passed only if its file reads back exactly `rc=0 end=<UTC>` (no file, a failed read or a short record: failed or interrupted; read 4 finding 11); non-zero if any member fails |
| `resolve_producers.py` | the producer commit per producer GROUP (the class; f0r4 splits into f0r4-1, the 16 declared s3r F4 members, and f0r4-2, the other 64: DIR-RULING-F0R4-TWO-PRODUCERS-1217), from the references' own `code_sha256` (laptop, after the postfetch). The first-parent answer; only when no first-parent commit holds a group's whole record, the earliest ancestor of `--ref` that does, recorded `lineage: second-parent` with its merge (DIR-RULING-F0-RESOLVER-LINEAGE-1217; row 3: 06436fb3 via a84dde94, #316). Writes `tables/f0-producers.json` (`f0-producers/2`) |
| `tables/delete-receipt-1123db85.tsv` | ops' delete receipt, verbatim (sha256 `6cffc197…`; not on main, so the deploy carries this copy; a test compares it with `git show 1123db85:…` where that commit is present) |
| `nersc-policy-excerpt.txt` | NERSC's "Queues and Charges" page, quoted (fetched 2026-12-13): charge factor 1 on CPU and GPU, separate pools that "cannot be exchanged", the debug QOS rows |
| `binding-delta.txt` | the `verify_hash_bindings.py` inventory change this package makes (477 → 493, 16 ADDED, all OK; power test 23/23) |
| `test_f0_gates.py` | 120 tests (about 12 s; `git show` is cached per process) |
| `mutants_f0_gates.py` | 135 mutants (incl. `sbatch_f0_pack.sh`), one anchored line each, on a copy at the same depth (prot.txt copied, sources read through `F0_REPO`); run on the hub VM; receipts in `mutant-runs/` (92/92 at the PR head f2086f2e: `20261213-f2086f2e/`; before it 88/92 at 09aa791e and the 4 survivors at 0c1ff18e; KI-128's T1-T3, 3/3 at 7702f7af: `20261215-7702f7af-targeted/`) |

## The members and their argv (`make_f0_tables.py`)

The roster is the 222 retained references (D:218–221, 240–243): row 2 = `SHA256SUMS.f0b:1-20`, row 3 = `:21-22`,
row 1 = `:23-142`, row 4 = `:8466-8545`, as `../stage/tables/f0-references.tsv` maps them to `ROOT/f0b/`. A task
table supplies argv only. All sources are pinned by sha256 (the stage tables and prot.txt in `PINS`; every source's
digest is recorded in the table).

- **Rows 1, 2, 4.** The ONE task line whose `--out` is the reference's directory, whose product-name rule gives its
  name (rows 1–2 `<truth>_a<amplitude:g>_s<seed>.npz`; row 4 `<tag>_s<seed>.npz`) and whose seed range holds its
  seed. Two matching lines are refused, with one exception: row 4's NuWro seeds 970000–970003 are in both
  `s3r-f4b-tasks.tsv:6` and `s3v-f4-tasks.tsv:8`. `s3v-f4-tasks.tsv:1` says amendment 8 re-ran "NuWro all 16,
  970000-970015, after the fine_weight zero-weight repair", so s3v's line is kept. The s3r-f4b line also gives
  `--detector-dir`; the four members record the other line and `options_differ: ["--detector-dir"]`, and C-BIND
  decides.
- **One member per run** (D:236): the seed range is cut to `k:k`; `--out` becomes the job's fresh `{OUT}`.
- **Threads.** Rows 1–2 lines give no `--threads` (s5n_pseudo's default is `SLURM_CPUS_PER_TASK`, else 32). The table
  adds `--threads 32`: every committed row 1 meta records `"threads": 32` from job 58891652 (`w_truth_meta.json`,
  checked by the generator), and Stage 0c ran 32-CPU lanes (FD-PLAN.md:470). Row 4 lines carry `--threads 32` and
  must (refused otherwise).
- **Row 3** is `sbatch_pvl.sh:71-83`'s command for `pv-ladder/tasks.tsv:30-31` (J5): `config.json`'s L-5D-PV npz and
  bkg with their sha256, the prep ratio at its `prep-SHA256SUMS` digest, `--closure`, `--estimator-seed 42 --threads
  32 --iters 5`, `--out {OUT}/<task>.npz`.
- **The wrapper head** is reproduction mode: `run --definition 135 --producer-repo {PRODUCER} --class "closure and
  coverage (F0, 8,545)" --code-reference <the staged reference> -- <writer argv>` (`ens_capture.split_run_args`; its
  code guard checks the producer checkout against the reference meta's `code_sha256` before any unfold). Rows 1–2
  put `--candidate R --` first (`ens_s5n_pseudo.py:30`).

## Term 4: the read set is bound to ROOT, and the read-back fence

Every path in a writer argv is mapped, and nothing else is read:

| original | read from | kind |
|---|---|---|
| a protected input (`../stage/tables/f0-read-set.tsv`: of_inputs_5d, bkg_dump) | its staged copy under ROOT/inputs | `staged` |
| `bank_sweep_5d_bkgaware`, `s5p-20260926/bank_detector` (protected directories) | ROOT/bank (701), ROOT/bank_detector (24) | `staged-dir` |
| row 2's `--eavail-ratio /pscratch/…/5d-stage0-20261023/ratio/eavail-ratio-gibuu-over-genie-fluxfix.json` | the committed copy `5d-design-20261023/stage0/receipts-A/…-fluxfix.json` (sha256 `c001dce8`, 2647 B, also pinned by amendA a0l/a0n) | `repo` |
| an in-place pscratch path (`../stage/tables/f0-inplace.tsv`) | itself | `inplace` |
| a repo-relative path | the deploy at M, at its recorded sha256 | `repo` |
| any other absolute path | REFUSED | |

Row 2's flux-repaired ratio is in neither INPUTS.tsv nor the stage's 33 in-place paths, so step c does not lstat it.
s5n_pseudo's meta records `eavail_ratio_sha256`, not the path, so the committed copy gives the same product (ibu-chi
agrees: a committed file under W at a pin fits the census pattern better).

Every absolute path inside a repo JSON read is recorded as `indirect` with its field: **opened** for
`rho_npz.path` (the nullexp writer opens it, `ens_s5p_nullexp.py:22-25`; all four are in place), a **label**
otherwise (s5n_pseudo uses only `eavail_edges` and `shape_ratio`, `s5n_pseudo.py:67-80`).

**The fence** (read 1 item 10; cov2d's read-back plant runs on this package): every piece of every argv token
(split at `= , : ;`, whitespace and quotes) that is absolute must be one of the member's recorded reads, its staged
reference, or under `{OUT}`; none may be, or lie under, one of cov2d's 36 protected paths (prot.txt `9de02274`). The
generator applies it, and `f0_gates.py member` applies it again on the deploy (and `job` before running). Every
absolute path (argv piece, read record, the reference) must be normal (no `.`, `..` or empty component) and a piece
naming `{OUT}` must be `{OUT}` itself or a normal path under it (`{OUT}-x.json` and `{OUT}/../..` are refused), so no
prefix test can be stepped around; `job` runs the fence once more on the CONCRETE argv after `{OUT}` and `{PRODUCER}`
are filled, on PW and on the rerun JSON's path, BEFORE it writes anything. A JSON read that names a protected or
non-normal path is refused at generation, and every field a writer opens (`rho_npz.path`) must hold an absolute
normal path whatever its form (a relative value cannot hide from the fence and the census). Tests plant the forms `P`, `--x=P`, `a,P/sub`,
`d1=eavail_shape:1.0:P`, `'P'` and ` P`, the original bank in place of ROOT/bank, an unrecorded absolute path and a
protected read record.

**Credit** (cov2d's R1 condition a). A staged file is credited ONLY if its path is normal and under ROOT with no link
in any component under ROOT (realpath), lstat shows a regular file at mode 0444, the file opened (O_NOFOLLOW) for
hashing is that same 0444 inode (fstat: a swap after the lstat is refused), it hashes to its pin, and its provenance
is PASS: ROOT/bank files need step a's verdict line `ENS-STAGE-A
DONE files=701 bytes=71581937610 copied=<c> resume_skips=<s>` with c + s = 701 (`stage_bank_dtn.py:25`) as the LAST
line of the committed a.out (given to `preflight` and to `credit` by path and sha256, never unpinned); every other
group needs ROOT/RECEIPT.json (lstat regular, 0444), `tapestage-receipt/1`, verdict PASS, `dest_top` ROOT, listing the
file's dest at the same sha256. A 0600 final, a STOP receipt, a missing or open receipt, or an unlisted file is
never credited. Nor is a path with a `.tape` component, given or after realpath (a ROOT that resolves into a `.tape`
tree included), whatever its receipt lists (KI-128, 2026-12-15; `tape_free`, spelled without the literal so the
launcher's blinding scan of this bound file stays clean). `f0_gates.py credit` takes the read set (`--read-set`, pinned) and credits every file of the member's
staged directories as well, after checking each directory lists exactly the read set's names.

**Census.** `preflight` (login, before any charge) credits all 727 staged inputs and the 222 references, hashes the
in-place reads and the four OPENED indirect reads (the rho files row 4's ratio JSONs name; the generator records
their in-place digest), records each lstat (size, mtime, ctime, inode, mode) taken BEFORE the file is credited or
hashed and required unchanged after it, and requires ROOT/bank and
ROOT/bank_detector to list exactly the read set's names (the writers glob the bank). ctime is in the record because
no user call can set it back, so a rewrite that restores size and mtime still shows. `job` compares the member's
reads with the census before the run and again after the rerun-check, and the repo reads with their sha256 at the
deploy. A rerun JSON present before the run, or written during the wrapper's own run, refuses the job.
Limit: the census sees a change only through size, inode, mode or a timestamp at the filesystem's tick (Lustre on
pscratch: 1 s), so a same-size rewrite within the second of an lstat is not seen (the VM's ext4 showed the same within
its few-ms tick). The inputs are 0444, so such a write needs a chmod first, and a changed input still fails the
rerun-check unless it reproduces the reference bit for bit; re-hashing ~73 GB per member was judged too costly.

## Post-fetch: meta paths against the delete receipt, and the producer commits

`f0_gates.py postfetch` runs on login after the stage's tape step: each staged reference is credited, its `meta`
(the npz member `meta.npy`, a little-endian unicode scalar, read without numpy or pickle; anything else is refused)
is parsed, and every absolute path in it, plus every OPENED indirect path, must not lie in a deploy directory (a
component `deploy` or `deploy-*`) or under a DELETED or INCOMPLETE root of `1123db85`'s delete receipt (147 DELETED,
16 INCOMPLETE). Every string that starts with `/` counts (spaces included); a path that is not normal gets the
verdict `not-normal`, which blocks like a deleted root. Labels are checked and reported as `noted`, not blocking. A
reference passes only with a code record holding at least one 64-hex digest. The receipt is pinned to `1123db85`'s
sha256 in the code (`RECEIPT_SHA`); no flag can name another. One JSON line per reference, with its `code_sha256`;
exit 0 only if all 222 pass.

**Known before the fetch:** the table's own reads are all clear of the receipt (a test), except ONE label: row 2's
ratio JSON names its control's source at `/pscratch/…/5d-stage0-20261023/repo/docs/…/eavail-ratio-gibuu-over-genie.json`,
under the DELETED `5d-stage0-20261023/repo`. It is never opened, so it is noted, not a STOP.

**Producer commits.** No committed record names the commit each row was produced at. `resolve_producers.py` reads the
committed postfetch OUT (the committed `s.out` as it is, the `f0_gates.py` block between its one `table ` line and
its one `postfetch rc=0` line, or that block alone; its last line must be the PASS verdict counting every row, every
row must have passed, each member name appears once, and the rows per producer group are exactly `f0_gates.GROUP_N`,
120/20/2/16/64), requires one WHOLE code record per group, and nominates first-parent commits of main from per-file
intervals (`git log -z --no-renames`, so a rename ends an interval and no path is quoted). The groups are declared
ONCE, in `f0_gates.SPLITS` and `GROUP_N` (read 1 of 7aef9bc9, finding 1); the resolver, `make_f0_tables.py` and every
job gate (`pkey_of`, `roster`, production's per-group count) read that declaration, and a member in any other group is
refused. `f0_gates.py postfetch` checks the table is the whole 222-member roster before it reads a file. The ancestor
fallback lists candidates with `git log -m --full-history` (no history simplification), requires the merge that
brought the producer in to have exactly two parents with the producer behind the second only, and the producer to lie
on the second parent's first-parent line (a producer behind a nested merge STOPs: findings 3 and 4). The producer is the earliest nominee at which every file is
the only tracked file of its basename and hashes to its digest, checked at that commit; the reported interval is the
contiguous run of commits from it that pass the same check (checked at each later commit that touches a file with
one of the basenames, the only commits where the verdict can change).
Its output, committed as `tables/f0-producers.json`, fills `producer_commit` in the next generator run (a new M).
Until then `producer_commit` is null and `job` refuses. **Row 1 already resolves** from its committed metas
(`w_truth_meta.json`): `700797e3623f85611975fe2e8981915ff22ddbf0` (2026-09-25, "[s5e] Withheld multi-dimensional
deformations and the candidate wrapper"), a run of 156 first-parent commits that each verify whole (to 2fb6f035,
2026-10-05); a test hashes all eight files there.

## The sbatch rule: an explicit `-C` on every line

`f0_gates.py sbatch` reads options against a fixed list (`-A -C -q -t -N -J -o -e` with their values, short-attached
or `--long=`, plus `--parsable --exclusive --no-requeue --gpus-per-node=1..4`); any other option is refused, so no
unknown option can swallow or shift a token, and the job script must be present. It requires exactly one constraint,
literal `gpu`, with the account `m3246_g` (DIR-RULING-F0-CPU-LEG-POOL-1217: every F0 line runs on a GPU node, both smoke legs included; `-C cpu` and the CPU account are refused; NERSC: "Perlmutter GPU and CPU allocations are separate
pools that can be used only on the respective resource" and "cannot be exchanged"), one `-q` and one `-t`, all before
the job script. `scan` applies it to every line of a shell script that runs sbatch (including `$(sbatch …)`); flags
from an array (`"${SB[@]}"`, `"$@"`, an unquoted `$X`) are refused wherever they stand before or as the job script.
Backslash-newline continuations are joined first, as the shell does. Only whole-line comments are skipped: any other
occurrence of the word `sbatch` (quoted, escaped, split by quotes as in `s''batch`, `$'sbatch'`, after a `#`
mid-line) must be a plain readable call, and `eval` on such a line is refused. Scope: this is a check of the
package's own launch scripts, which the director also reads by sha256; it does not parse a command name held in a
variable. A test scans every `.sh` in this package (the job script: 0 calls) and a two-call control (2). The job script records, but does not gate on, the job's constraint field: no committed
receipt shows its form (verify-arrays-20261211 README:207-209); the pool is bound by the submit line and its
SubmitLine read-back.

## The smoke pair (the GPU route's deciding test, F0-SCOPE "GPU route")

`f0_gates.py smoke` prints the two submit lines for ONE member, row 4's `f4_genie_cv_half_s970000` (the writer of rows
5–6), each `-q debug -t 00:15:00 -N 1 --exclusive --no-requeue -A m3246_g -C gpu --gpus-per-node=4` (the `cpu` leg is the CPU-code
leg on a GPU node: DIR-RULING-F0-CPU-LEG-POOL-1217), running `sbatch_f0_member.sh <PW> <M> <producer> <member> <pool>`. The GPU job charges at most
1 node × 0.25 h = 0.25 GPU node-h. Each job runs the wrapper with the member's original argv and threads into a fresh
`out-<pool>-<member>`, then the wrapper's `rerun-check --remade <out> --saved <ROOT/f0b dir> --manifest <name, sha256>`;
PASS needs run rc 0, rerun-check rc 0 and an `ensemble-rerun/1` with `pass` true and `n_checked` the integer 1, written
by this run (a rerun JSON already there refuses the job). The producer checkout must be at the table's commit, clean,
by `git rev-parse` in `job` itself as well as in the job script. Rule (director,
2026-12-12): GPU fail + CPU pass → the GPU route is OUT; both fail → the director first; GPU bit-identical → rows
1–4 also run on GPU nodes.

## Order of work, and what is not here yet

1. The stage window (`../stage/`; behind RS5 and order3; AC, LIVE fence, ROOTPROBE ABSENT, director GO).
2. `postfetch` on login (a GO); its OUT committed unread, then read. Then `resolve_producers.py` → commit
   `tables/f0-producers.json` → regenerate → new M.
3. `preflight` (census) and the smoke, under a GO citing the pool's balance: the GPU leg first, the CPU leg (on a GPU
   node) only if it fails (the director, 2026-12-15); `packsmoke` measures a full pack on one debug node.
4. Rows 1–4 production: `f0_gates.py production --params <f0-step4-params/2> --expect-params-sha256 <sha>
   --smoke-verdict <f0-packsmoke-verdict/1> --smoke-fetch <the verdict's fetch>` prints every line, held (`--hold`), packed K per node per class (the
   director, 2026-12-15: packing (B) accepted, K=1 the one-flag fallback; GPU K=2 primary), with the exact node-h
   ceiling `node_h_exact` (job-seconds/3600). PARAMS pins the committed packed-smoke verdict by sha256; the verdict
   must PASS on PARAMS' pool with that pool's full pack by name and one positive finite measured wall per member, and
   the whole-minute time limit must be at least 1.5 × the largest wall. The walls are not taken on trust (read 4
   finding 1): `--smoke-fetch` is the verdict's committed fetch (`fetch_f0.sh`'s output; the login reads it as a blob
   of its commit), and the walls must be the ones it measures: each section exactly its stated bytes and printed once,
   a packsmoke PW, `rc=0` and no FETCH-ERROR, exactly one bound `eav139_f0k_<pool>` job, its sacct row COMPLETED 0:0,
   its stdout's one start line naming exactly the pack's members and a `pack rc=0` line, and each member's
   `status/member-<pool>-<m>.rc` exactly `rc=0 end=<UTC>`; wall = end − the job's start, in whole seconds, above 0.
   A table that names a member twice is refused.

The launch driver for steps 2–4 is `../launch/`. Rows 5–6 wait for the route or allocation (ruling (c)).

## The pre-verdict gate (`f0_preverdict.py`; D02, 2026-12-19)

The release class verifier's (B) path binds neither F0's definition nor its inputs and never opens the rerun result
(D02, red test `a65ed7de`). Before any F0 class verdict, `f0_preverdict.py` checks each rows 1–4 member from the
COMMITTED production receipts alone: the fetch (`fetch-run-20261218/`, `s.out` pinned by sha256) and the submit
(`submit-run-20261218/`, pinned), plus an ANCHOR: a second, separately pinned fetch of the same PW (the 20261218
legacy fetch) whose MANIFEST and the jobs' own end-of-job hash lines each bound digest must match. The members table
must be the one the submit's login printed (its `table` line digest). Git objects are read through each pinned commit's
own tree, with replace refs, inherited GIT_* variables and system or global config all off. No npz is opened and
nothing on NERSC is read.

    python3 -I -B f0_preverdict.py --fetch <fetch receipt dir> --expect-fetch-sha256 <sha> \
        --submit <submit receipt dir> --expect-submit-sha256 <sha> \
        --anchor-fetch <fetch receipt dir> --expect-anchor-sha256 <sha>

The criteria are in its docstring (rev 3, after the CRITICAL delta read of `2189f870`: 9 BLOCKER, 5 MAJOR, all
accepted; dispositions in `reads/preverdict-delta-2189f870-codex-school/DISPOSITIONS.txt`, residuals KNOWN_ISSUES row
163. Rev 2 followed CRITICAL read 1 of `34aa201e`: `reads/preverdict-read1-34aa201e-codex-school/DISPOSITIONS.txt`).
Run-level: R-FETCH, R-ROSTER (with job/plan.json rebuilt at M and matched to the submit's plan digest), R-DEPLOY,
R-RUNREC. Per member: R-ANCHOR, R-JOB, R-STATUS, R-LOG, R-INPUT, R-MANIFEST, R-RERUNFILE, C-BIND, R-RUN, R-ARGV, R-CODE, R-PRODUCT,
R-DONE. Then C-BIND-CLASS, one `BIND` line per member (grammar in the docstring), VERDICT and the
`GATE-RESULT code= fetch= submit= anchor= bind= verdict=` line a consumer binds to (code = the gate file's own sha256). rc 0 PASS, 1 FAIL, 2 refused
(also when M or a producer commit is not a commit object in the checkout, or the anchor is not a readable fetch of
the submit's PW).

C-BIND binds the rerun row, not bytes: saved = the roster reference = its `f0-references.tsv` row, and remade = the
product's MANIFEST digest. Every array and the members are equal, meta is equal minus PER_RUN, a3 is empty, and
path_content is exactly the writer's PATH_FIELDS, each present exactly when the member's writer argv names its option,
at that argv path and the digest of the member's read of it.

On the 20261218 receipts (anchor = the same fetch) these pass for 222/222 members: R-FETCH, R-ROSTER, R-DEPLOY,
R-ANCHOR, R-JOB, R-STATUS, R-LOG,
R-MANIFEST, R-RERUNFILE, C-BIND and C-BIND-CLASS. **R-RUNREC fails ("a legacy fetch"), and R-INPUT, R-RUN, R-ARGV,
R-CODE, R-PRODUCT and R-DONE fail for all 222, "run record not in the fetch".** That fetch predates fetch_f0.sh (B),
which prints each bound member's `RUN-*.done`, `RUN-*.SHA256SUMS` and `ensemble-union/RUN-*.json`, and the
`== RUN RECORDS v2` line. **On the (B) fetch (2026-12-20, `fetch-run-20261220/fetch-20261220T023345Z`, 666 run
records) the gate gives VERDICT PASS, 222/222 members at 13/13, rc 0, bind unchanged (`preverdict-run-20261220-b/`).**
That run checked R-RUN's module origins and producer_repo and the R-ARGV and R-CODE forms against real records, which
closes KNOWN_ISSUES row 163 (a). The legacy output above stays as the fixture for the class verifier.

Tests: `python3 -I -B -m unittest discover -s . -p test_f0_preverdict.py` (159).
- The real committed receipts: exactly the failures above.
- GOOD, the positive control: the real fetch plus, for every member, the three run-record files built from the
  PRODUCER's forms (the wrapper's record, the argv after the first `--`, code_guard's row holding the member's producer
  group's whole code record from `f0-producers.json`, code_digests' exact key set at M, ens_capture.complete's and
  origins_after's full records, finish_run's SHA256SUMS and done marker, and each job's stdout hash lines rewritten to
  match), and the v2 line in fetch_f0.sh's
  own words. It reaches VERDICT PASS 222/222.
- One STOP test per read-1 finding, each editing ONE thing in GOOD and asserting the member fails exactly that
  criterion: the last-`--` argv; an unbound guard (other reference, digest, producer, M); definition-139 digests in
  the done marker, SHA256SUMS, side npz or product; failed input checks; path_content off the argv; mistyped JSON;
  a missing or extra sacct step, a swapped pack, jobs.tsv and sbatch lines; status time and log form; the fetch and
  submit parsers; the FILE grammar, a linked ensemble-union, the counters and totals, a 64 KiB record; GATE-RESULT.
- One STOP test per delta-read finding (`DeltaRead`, 31 tests, and the split path cases in `RunRecordLine`), each
  the report's own input where it gave one: a substitute guard map and wrapper map; a duplicated staged-dir name; a
  coherent replacement against the anchor and against the job's own hashes; contradictory flags under a true pass; an
  indented result and mistyped or infinite numbers; a plan or sbatch line not the rebuilt plan's; jobids.txt off its
  MANIFEST row or reordered; the launcher's PW and bare tags; a replace ref, an inherited GIT_DIR, a symlink; a table
  name outside the grammar.
- Pins read from the sources: PATH_FIELDS, split_run_args, SIDE_DIR/SIDE_SUFFIX, finish_run's done keys and sums
  form, code_guard's row keys, the wrappers' record keys, fetch_f0.sh's v2 line and name grammar.

Mutants: `python3 -I mutants_f0_preverdict.py` (117, V1-V117; V45-V87 revert the rev-2 fixes and V88-V117 the rev-3
fixes one by one; `--anchors` counts each anchor). The full run at 614ea882 killed 114/117; V19 survived as a test gap,
and V48 and V66 behind rev-3 checks that fire first. FullCampaignSurvivors (three tests, the gate unchanged) reaches
each one (`mutant-runs/20261219-614ea882-full/`). Run in a copy with an ops slot; receipts under `mutant-runs/`.

## Tests

`F0_REPO=<checkout> python3 -I test_f0_gates.py` (120; `F0_REPO` defaults to this checkout): the generator
(byte-identical regeneration, `--check` on bytes (a CRLF copy fails), counts, fence and its plant forms, `.`/`..`
forms, the four opened rho reads and their digests, threads, NuWro precedence and its limit to `--detector-dir`, two
lines refused, row 2's committed ratio and its pin, an unlisted read, a protected or non-normal path in a JSON read, a pinned
source changed, row 3's command); the member gate (class, the plants, the original bank, an unrecorded path, the
wrapper head, the reference under ROOT/f0b, `.`/`..` in argv, reference and reads, the concrete-argv fence); sbatch
(accepted forms, seventeen refusals incl. `-N 1 -C gpu` and unknown options, the scan incl. quoted, escaped and
mid-line-comment forms, every package `.sh` with a positive control, the smoke pair, the policy excerpt); a fixture
ROOT for credit (mode, a leaf link, a linked RECEIPT.json, a directory link, `bank/../`, an inode swap after the lstat, digest, receipt not
PASS / open / missing / unlisted, the bank verdict, outside ROOT), the npz meta reader (object, doubled and
six-byte metas), path verdicts, postfetch (clear, deleted meta path, `.` and space forms under a deleted root,
incomplete opened path, a label noted, empty and missing code records, an uncredited reference), the receipt copy
and its fixed pin, preflight and census (an extra bank name, a changed file, a new name, an opened indirect read, a
rewrite with mtime restored), `job` (PASS, six FAIL modes incl. `n_checked: true`, a non-fresh out, a stale rerun
JSON, an input changed during the run and during the rerun-check, the pool, the producer binding, the checkout's HEAD
and cleanliness); the resolver (row 1, a verdict line that does not count its rows, a failed row, records that
differ outside the digests, and a toy history: a rename (incl. its nominee count), a gap, a duplicated basename).

The second reader (codex-school2, gpt-6.2-sol, high; packet = `git archive ae350dff`) found 8 blocking, 7 should-fix
and 1 nit; each has a fix and a test above, and a mutant in `mutants_f0_gates.py` (G11–G15, S6–S8, C9–C10, F8–F10,
P7–P10, J9–J14, R4–R9). Its G5 note (the mutant raised KeyError instead of keeping the read) is fixed in the mutant.
A re-read of 1712392c (same reader) found 10 of the 16 fixed and 6 partly fixed, plus four blockers (the fence after
the output mkdir, a relative opened path, an unpinned bank verdict in the `credit` CLI, a continued command name)
and four mutants whose tests did not reach the guard. All are fixed with tests (above) and mutants (S9–S12,
C11–C13, F11–F12, J15–J17, G16–G18, R10–R11); G11, F9, J14 and R9 now have tests that reach the guard, and P10 a direct
`npz_meta` test. C8 (credit's `normal()` check) is dropped from the mutants: the realpath check refuses the same
inputs, so the mutant is equivalent; both checks stay.
