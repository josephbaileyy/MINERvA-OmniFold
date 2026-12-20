# ENSEMBLE §6: the reference-free pilot leg (package, 2026-12-10)

This is the small package that ENSEMBLE-DECLARATION.md §6 names "the reference-free pilot leg" (§0.1, §7 item 5). It
is the reference-free mode's first run, after the mode was bound on main (`ef599627`). The director assigned it to
fs4-readout on 2026-12-10, outranking the fix study (Joseph agreed). ens-build reads this package for wrapper parity.

Status: **the submit PASSED (2026-12-11, at M ea6d4e4c; the director's ruling).** The reading is
`receipts/submit-verdict-20261211.txt`. The §6 measurement readout is `../refree-readout-20261211/`.

**The first smoke (2026-12-11, GO DIR-GO-REFREE-SMOKE-20261211 at M 44a6adc4) STOPped at the login's preflight,
before any sbatch: nothing was charged.** cov2d's OUT is `receipts/smoke-20261211T104056Z/` on branch
`receipts/refree-smoke-20261211` (commit 29ded244, committed unread). Its STOP, verbatim: "the environment's
PYTHONPATH entry /opt/nersc/pymon resolves to /opt/nersc/pymon, outside the declared roots [...]". NERSC's login
environment puts its pymon usage monitor on PYTHONPATH (see also `fd/rpd-reco/pymon-fetch-20261107/README.txt`,
which found it there after `setup_salloc_env.sh` too). The local tests never ran in that environment.
The director's ruling (2026-12-11): KEEP the gate and CLEAR the variable. Do not allowlist `/opt/nersc/pymon`,
because nothing in the job needs it, and a work dir the first smoke's login created is not reused:
- the login unsets PYTHONPATH before its first python. The job script unsets it before it sources its environment,
  whose conda activation is a python (read 19), and again after, before its first python. Each prints the value it
  removed, literally, into the receipt (`PYTHONPATH removed at the login: [...]`, `... before the environment: ...`,
  `... after the environment: ...`, or `none`);
- the smoke's work dir is now `ensemble-refree-smoke2-20261211`. The first one stays in place, and the generator
  refuses its name (`USED_PW`).

**Smoke 2 (2026-12-11, GO DIR-GO-REFREE-SMOKE2-20261211 at M ea6d4e4c) PASSED.** Main 63013925 ran 887 s and repeat
63013928 ran 823 s, both COMPLETED 0:0. Every control passed, C-REPEAT passed, and check_packing.py printed PACKING PASS.
The login removed `/opt/nersc/pymon`; both job logs say `none` before and after the environment. cov2d's OUTs are
`receipts/smoke-20261211T115719Z/` (e228296e) and `receipts/fetch-smoke2-20261211T124119Z/` (47204646), both
committed unread. The reading is `receipts/smoke2-verdict-20261211.txt`, with the submit's projection from this
smoke's sacct. `smoke-pass.txt` names M ea6d4e4c.

**The submit (2026-12-11, GOs DIR-GO-REFREE-SUBMIT-20261211 and DIR-GO-REFREE-SUBMITFETCH-20261211, at M ea6d4e4c)
PASSED (the director's ruling).** r1-r4 ran in one wave of 4 at regular QOS. Main 63016699 ran 873 s and repeat
63016700 ran 833 s, both COMPLETED 0:0 (TL 2700 s), using 0.474 GPU node-h of the 1.5 reserve. All 8 RUN records have
verdict PASS with every control true. C-REPEAT passed for r1-r4 (bit-identical across nodes), and check_packing.py
printed PACKING PASS. cov2d's OUTs are `receipts/submit-20261211T133825Z/` (62eeb343) and
`receipts/fetch-submit-20261211T182158Z/` (1dae6c71), both committed unread. The reading is
`receipts/submit-verdict-20261211.txt`.

## Members (D1, accepted by the director 2026-12-10)

All four use writer `s5p_numerics` at producer `abdc88c5` through `nd-unfolding/ensemble/ensemble_data.py`. The
anchor roster's class is `central (CV) result` for r1 and `C_stat set A` for r2. r3 and r4 are `C_stat set A`
replicas validated against pilot-c's set-A m1:

| id | definition | mode | product | inputs | anchor |
|----|-----------|------|---------|--------|--------|
| r1 | 139 | reproduction (C-BIND) | `data_b-_j-` | 139 npz, U-A lane4 dump | U-A lane4 `o5/data_b-_j-.npz` |
| r2 | 139 | reproduction (C-BIND) | `data_b1_j101` | 139 npz, U-A lane0 dump | U-A lane0 `rep0/data_b1_j101.npz` |
| r3 | 139 | reference-free | `data_b51_j151` | 139 npz, U-A lane4 dump (decl §0.1) | none: C-REPEAT + controls |
| r4 | 135 | reference-free | `data_b51_j151` | the 135 stage inputs | none: C-NOREF, C-REPEAT + controls |

- Every sha256 and path is a constant in `make_refree_leg.py` that cites its receipt. `test_refree_leg.py` (class
  Pins) re-reads each pin from that receipt.
- r1 and r2 run U-A's own task argv, cut to their pair, with their own lane's dump (class UA).
- C-ANCHOR is a GATE, not a declared difference. U-A ran `s5p_numerics` 9d7c1232 from deploy-abdc88c5, the set-A
  code set.
- C-SAMECODE for r3 and r4 validates against pilot-c's submit main m1-float32 (done marker `93d219d9…`, run.json
  `a99f457b…`, SHA256SUMS `cd35237d…`, data_classes `["C_stat set A"]`). Its records are rebuilt from the committed
  fetch `../pilot-c-run-20261209/submit-fetch-20261210T093229Z/s.out`. The real `done_chain` and `validation_code`
  accept them at this wrapper (class Validation).
- C-NOREF: `data_b51_j151` is absent from the 135 RELEASE-MANIFEST (`c4b08f33`), as the real `no_saved_reference`
  checks.

## Inputs read in place (D2) and the resolved-path check

- The 139 inputs are read in place as `--input-root`, with no staging job:
  - `/pscratch/sd/j/josephrb/eav139-b1-run2/out`
  - `/pscratch/sd/j/josephrb/eav139-u1a/lane0/out`
  - `/pscratch/sd/j/josephrb/eav139-u1a/lane4/out`
- The validation directory is `/pscratch/sd/j/josephrb/ensemble-pilot-c-20261209/main/m1-float32`.
- The s5p_numerics meta at `abdc88c5` records input digests, never paths, and its RELOCATION is `()`.
- **cov2d's answer (2026-12-10):** "the 4 in-place roots overlap NONE of the 36 cov2d protected paths. Answer per
  root: 1 NO, 2 NO, 3 NO, 4 NO." (prot.txt, sha `9de02274`).
  - Its limit: "this is a path-list answer with no NERSC look. If your reader follows symlinks, have it refuse any
    link that resolves outside --input-root".
- **The director's ruling (2026-12-10):** "every input path, with symlinks RESOLVED (realpath), must lie inside the
  declared roots and outside the protected list. Refuse on any escape, and record the resolved paths in the
  receipt."
- Before any file is read, `authorize_launch` checks the launch itself.
  - The wrapper, the producers directory, the refs and the pass roots must lie inside the scratch tree
    `/pscratch/sd/j/josephrb`. Each is written in normal form and must resolve to its own place under the scratch
    tree's target. A link ABOVE the scratch tree is followed; a link below it is refused (`inside_scratch`).
  - Every `--tables` file must resolve inside the wrapper. Nothing is listed yet (read 8).
  - The job script refuses, before its first read, if `<PW>`, the deploy, the wrapper, the wrapper's `.git`,
    `bound.sha256`, `repeat.jobid` or `logs` is a link (that list holds no glob, which bash would expand before the
    check), or if `<PW>/<pass>` already exists, so its end-of-job receipt hashes only what this job's runner
    created. Before git runs in the wrapper, its `.git` must name no common directory, no object alternates and
    no `config.worktree`, and its config no include, worktree or fsmonitor. Before git runs in a producer directory, the directory must be no
    link, and its `.git` a regular file whose `gitdir:` (resolved from the producer, as git resolves it) lies in the
    wrapper's `.git/worktrees/`, with a `commondir` that names the wrapper's `.git` and no `config.worktree`. That
    is what the login's `git worktree add` writes, and the shell twin of the wrapper's later `check_git_dirs`
    (reads 6-9, D1). Every git call in the job script runs as the wrapper's `bounded_git()` does
    (`ensemble_data.py:374-393`): no inherited `GIT_*` variable, no system or global config, an empty `HOME`, so
    no account `~/.gitconfig` can include another file or run a hook before the runner (read 11). The wrapper's
    `.git/config` may hold only the keys a fresh `git clone` and `git worktree add` write (an allowlist of
    `core.*` format keys, `remote.origin.url/fetch`, `branch.*.remote/merge`), so it names no outside file, such as
    a `core.excludesFile` (read 12). The ROOT probe before the runner runs as `python3 -I`, reading no PYTHONPATH.
    The login runs its git the same way (read 13). Its clone takes no template (`--template=`), and every git
    call after the clone goes through the same `bgit()`. The clone itself keeps only the system config, the
    installed git, which may carry the site's https settings.
  - The job script's own git and hash steps (pilot-c's order) still come before the runner's fence check. The login
    runs the same `check_launch_fence` in its preflight on the same `--wrapper`, `--producers` and `--refs`, after
    reserving `<PW>` by an exclusive mkdir and cloning the deploy fresh into it, and before it submits either job.
    So a job starts on the layout the login checked: `<PW>` and everything in it are off the fence. A protected
    entry retargeted onto `<PW>` between that check and the job is a check/use race, in the class the director
    accepted (reads 9 and 10).
- Then the runner reads the `--tables` files and the pinned fence. The fence file must itself be a regular file
  inside the wrapper, not a link (`check_inside`, read 7). Right after it, `check_launch_fence` refuses a wrapper,
  producers directory, refs, root, main root or launch directory `<PW>` (the producers directory's parent, which
  holds `bound.sha256`, `repeat.jobid`, the logs and the job script) that lies on or contains a protected path (the
  fence's entries also resolved; read 10). Every file the job reads from these trees, and every attempt directory C-REPEAT compares, lies inside
  one of them, so none is a protected path (read 5, D1).
- Only then does `walk_launch` list any tree (reads 7 and 8, D1). Each producer clone must be a directory, not a
  link, directly inside the producers directory. Every link in the deploy and in each producer clone (nothing
  skipped, `.git` included) must resolve inside it, since the preflight hashes producer code and the members
  run it. Each link is printed with its target (the inventory, `resolved the deploy: link …`), and so is the count.
  So the receipt fixes every deploy file's resolved name, the wrapper's implicit reads (the H2 grid, the 135 release
  roster) included: `<wrapper target>/<its path>`, or through a listed link. The wrapper hashes those reads at use
  (`pinned_bytes`).
  - So a deploy that is a link elsewhere cannot approve itself. The wrapper's own files are the clean checkout at M
    that the job script verifies (`git status`, `bound.sha256`), and none of the commit's 244 tracked links leaves the
    tree.
- Implemented as `check_resolved` in `run_refree.py`. The preflight calls it for every attempt before any member
  runs and before any of the attempt's reads is stat'ed (pilot-c's as-written fence check still comes first):
  - every option the checks parse (`--argv-json`, `--input-root`, `--validation`, `--definition`) is two tokens,
    never `--opt=VALUE`, and no value token holds an `=`. A row's `definition` must equal its cmd's `--definition`;
  - every declared root (each `--input-root`, and the `--validation` directory) must lie inside the scratch tree,
    with no link below it (`inside_scratch`), and may neither lie on nor contain a protected path (the wrapper
    refuses such a root too);
  - every read path and every sha-pinned read is resolved with `realpath`;
  - each must equal or lie under a resolved root OF ITS ROLE. A record in a `--validation` directory must lie in
    that directory; every other read must lie under an `--input-root`. Each root's resolved target is printed;
  - neither the path as written nor the resolved path may lie on the fence. The fence is pilot-c's pinned fence,
    `production-config.ready.json` `f92d034d`: 36 protected paths, with the fence's own entries also resolved;
  - each line `resolved <attempt>: <path> -> <real>` goes into the job's OUT, which the fetch records;
  - every file option in the attempt's `--argv-json`, in either spelling (`--opt V` or `--opt=V`), must be among the
    checked reads, or the attempt is refused. These are the producer's own reads, and the options are the wrapper's
    `FILE_OPTIONS`. On definition 139, each must also be a sha-pinned read;
  - no read may name a `.tape` path, as written or resolved;
  - every cmd token under the deploy (`{W}`), a producer checkout (`{PROD}`) or the refs (`{REF}`) must resolve
    inside it, hold no `..`, and lie off the fence. Only an `--option=VALUE` token is split at its `=`, since a file
    name may hold one. The deploy roots and each such path are printed with their targets;
  - each sha-pinned read (the 139 npz, the dumps, the U-A references, the validation records) is then hashed at its
    resolved target, against its pin. The hash reads through one open file, whose fstat (device, inode, size, mtime,
    ctime) is the cache key. So a file replaced after its hash, or rewritten in place with its mtime restored, is
    hashed again. The login re-hashes the same set before the submit (the director: "refuses on any mismatch").
  - every path resolved in a pass keeps its target (`RESOLVED`). If the same path resolves elsewhere later in the
    pass (another attempt, a table step), the pass refuses at once.
  - The 135 stage inputs (r4) are receipted reads, checked by size and mtime_ns as in pilot-c. Since that compare
    uses lstat, each must be a regular file, not a link. The producer itself also refuses them on its argv's
    `--expect-npz-sha256` / `--expect-bkg-sha256`.
- Each table step declares its reads too (exactly its argv's `--npz` and `--bkg`, copied from that member's row).
  `check_step_reads` gives them the same checks on every pass, before either table is built. In the smoke, no member
  reads the 135 inputs that the 135 table step reads.
- Files under the deploy (`{W}`: the wrapper clone at M, its rosters, manifests, argv and fence) and the producer
  worktrees (`{PROD}`) are not input reads. The login builds them fresh under PW and checks them by sha256 (the
  bound blobs, `inputs_sha256`, `code_sha256`). Their paths are resolved and recorded, as above.
- The repeat refuses a main record that is not a PASS (`pass_all` and `resolved_after`), or that is a link or lies
  outside `MAIN_ROOT`. It resolves each main-pass table inside `MAIN_ROOT/table`, which must not itself be a link,
  off the fence and off `.tape`, before it hashes the table. The members then read that resolved path, the one that
  was hashed; the record gives both the path and its target. C-REPEAT first checks each attempt directory, in both
  passes (`check_attempt_dir`): it must be a directory that resolves to its own place in its pass's root, off `.tape`,
  so a redirected `main/<attempt>` cannot become its own comparison base (read 5, A4). Every link below it must
  resolve inside it, `.git` included, checked before any glob in it (reads 6 and 7, A4). It then compares only regular files, not links, that
  lie inside their attempt directory, in both the products and the bitwise branch. `c-repeat.json` records each
  attempt's resolved directories and files (`resolved`).
- At each pass's end, `recheck_resolved` resolves every path again, and the repeat re-hashes its tables. If any target
  or table changed, the pass FAILS, and `pilot-run.json` records `resolved_after` with what changed and with every
  path the pass resolved and its target (`resolved`; the main record and the tables among them, read 6, D9). The
  login's preflight ends with the same recheck.
- **Residual, accepted (the director, 2026-12-11):** a check/use race on this single-user scratch launch. That covers
  a file or link swapped between two syscalls of one job, or retargeted and restored within one pass. The members
  run with the declared spellings, because the wrapper's C-INPUT matches them. The defence the acceptance rests on is
  that the bytes are bound AT USE by sha256:
  - `nd-unfolding/ensemble/ensemble_data.py:1043` (`verify_pins(pins)`, reference-free) and `:928` (reproduction)
    hash every pinned read before the writer runs. `:1143` hashes them again, with the code, the records, the table
    and the product, after it ran. `hash_pin` is at `:104`;
  - the producer `nd-unfolding/s5p_numerics.py:159-162` at `abdc88c5` hashes its `--npz` and `--bkg` against
    `--expect-npz-sha256` / `--expect-bkg-sha256` before it loads them;
  - the table is re-derived and checked against its definition and input sha (`ensemble_data.py:658-663`).
- **Residual, accepted (the director, 2026-12-11): the toolchain class.** It covers reads of the INSTALLED
  environment by bash, python and git: the interpreter, its stdlib, site-packages and their `.pth` files, the
  modulefiles that the bound `setup_salloc_env.sh` activates, and the system git config the login's clone keeps.
  It also covers `BASH_ENV` at the job's own bash startup, which the login checks before it submits. **Extended
  (the director, 2026-12-11 07:28Z):** it also covers the account's own session-shell startup on the login node.
  That is sshd's login shell and what it reads, an inherited `BASH_ENV` included, before connect_refree.sh's
  first byte. The mitigation, in `check_launch_fence`, runs at the login's pre-submit preflight and in each pass
  before any member starts:
  - `BASH_ENV`, `ENV`, `PYTHONHOME`, `PYTHONUSERBASE`, each PYTHONPATH entry and every `sys.path` entry are
    resolved. Any that lies on a protected path is refused, and each is recorded in the receipt (`resolved
    environment:`; read 12).
  - `BASH_ENV` and `ENV` must be literal absolute paths, because bash expands them and opens a relative one from
    its own directory (read 13).
  - PYTHONPATH entries are taken as CPython builds them. An empty value adds none, and each component is made
    absolute and normalized with `os.path.abspath` (an empty one is the working directory; read 17).
  - Each entry must lie inside a declared root: the wrapper, or the interpreter's `sys.prefix` or
    `sys.base_prefix` (read 16). The launch clears PYTHONPATH before any python starts (above), so on the real
    launch the gate sees no entry. `setup_salloc_env.sh` leaves NERSC's `/opt/nersc/pymon` on it, which the
    first smoke's preflight refused.
  - No entry may contain a protected path. Every link below an entry, through linked directories too (each walked
    once), must resolve inside a declared root and neither onto nor above a protected path. Each link is
    recorded in the receipt with its target (reads 13-15).
  - Every "contains" check treats `/` as above every path (`holds()`; read 16).
- Tests: class Resolved and class Runner.
  - Resolved covers: a link escaping the roots; a link onto the fence or onto `.tape`; a root outside the scratch
    tree or linked within it; a pinned read off its pin; a file replaced after its hash, or rewritten with its mtime
    restored; a receipted read that is a link; one path at two targets; the `--opt=VALUE` spellings and a
    definition mismatch; and the resolved lines printed.
  - Runner covers: a table step's escaping, fenced or changed read; a root containing a protected path; a member's
    escaping receipted read, refused before its stat; an argv read not declared, or unpinned on 139; the launch
    directories, and links in the deploy, refused before any table is loaded; a link retargeted mid-pass; the
    preflight's recheck; and in the repeat: a failed main, the record as a link, a product as a link, a table on
    `.tape` or changed mid-pass, the table directory and the handoff (through a link inside `main/table`), a
    redirected attempt directory, a link out of an attempt directory, a product as a link, a main root holding a
    protected path, a link out of a producer clone, and the resolved map in the receipt. Class Shell runs the job
    script on a real clone and producer worktree, through every check to the main pass's repeat-id check, and
    with each guarded path linked, a pre-existing `<PW>/main`, a producer gitfile pointing to another checkout, and
    a linked producer. It also checks that the guard's list holds no glob and that nothing before it opens a file.
  - Mutants RA–RC, RE–RG, SA–SM, SR–SU, SW–SZ, TA–TL, TN–TZ, UA–UX and VA–VT. Each anchor must match its file
    exactly once (a test), and the campaign fails on one that does not. Read 5 dropped RD and SQ: their guards
    can no longer be reached, because earlier checks (the root and fence checks, the `--opt=` refusal) refuse first.

## Two kinematics tables (D3)

The job builds the 135 table (`{TABLE}`) and the 139 table (`{TABLE139}`, `make_table --definition 139`) in its main
pass. The repeat re-hashes both against the main pass's digests and does not rebuild them. The tables doc is
`ensemble-refree-tables/1` with one `tables` entry per definition. Tests: class Runner. Mutants RH–RL.

## Derived from pilot-c by allowlist

- `run_refree.py`, `sbatch_refree.sh`, `check_roots_refree.py`, `login_refree.sh`, `fetch_refree.sh` and
  `connect_refree.sh` are generated by `make_refree_leg.py` from pilot-c's files (`../pilot-c-20261209/`).
- Each substitution's count is asserted. `test_refree_leg.py` (class Generator) undoes the substitutions in reverse,
  and each derived file must come back as exactly its pilot-c source.
- pilot-c's `check_packing.py` is reused unchanged.
- **One more change, not a substitution (#2237, merged `f8bf37cc544e25fbbc46a828280db86be23b542f`, 2026-12-16).**
  `reword_stage5()` rewrites the stage-5 blinding comment that `connect_refree.sh` and `run_refree.py` inherit, so
  it says "protected" instead of naming two protected input categories. It matches by shape and refuses unless the
  comment occurs exactly once. pilot-c's files are FROZEN and keep their bytes. The refree submit had already
  PASSED (2026-12-11, M `ea6d4e4c`), so no run binds the new bytes.

## Outside reads (P01)

- **The director's lift (D02), 2026-12-16, effective at the #2237 merge `f8bf37cc`:** `connect_refree.sh` may go
  WHOLE into an outside-read packet; it passes the P01 filter (`hub/outside_packet_filter.py`, sha256 `935b50e9…`).
- `run_refree.py` and `login_refree.sh` stay **excerpt-only**. Their remaining filter hits are guard code, which
  cannot change without changing behaviour: the fence's protected-path JSON key, and the check for unended jobs
  of the protected lane's job family.
- Every outside read still goes only through `hub/outside_read.sh`, with its packet built by `git archive`, and
  `p01-filter.txt` and `packet-manifest.txt` committed beside the read report.

## Smoke, submit and the cap gate (D4)

- **Smoke:** debug QOS, TL 0:30, roster r1 and r3 (one member per mode) and both table steps. Main job plus repeat
  job on another node. THIS = 1.0 GPU node-h (2 jobs × 0.5 h).
- **Submit:** regular QOS, TL 0:45, roster r1–r4 in one wave of 4 lanes, main plus repeat. THIS = 1.5 GPU node-h
  (2 jobs × 0.75 h).
- **Cap gate:** `capgate.py` → `capgate.json` (PASS). It projects each pass from pilot-c's MEASURED submit
  (`../pilot-c-run-20261209/submit-verdict-20261210.txt`, parsed, not typed):
  - overhead 38 s = main ElapsedRaw 1618 s − table 18 s − the two waves' slowest steps (770 s, 792 s);
  - the slowest m1-float32 step is 796 s;
  - ASSUMPTION: the preflight's hashing takes ≤ 110 s (1.6 GB at 20 MB/s, plus 30 s). The smoke measures it;
  - ASSUMPTION: each member takes ≤ 1.5 × 796 s.
  - ASSUMPTION: the repeat's table hashes take ≤ 182.3 s, added to the repeat (reads 5, 6). pilot-c's measured repeat
    hashed one table at its start; this repeat hashes two at its start and both again at its end. That is three more
    table hashes, each of at most 1.2154 GB (ENSEMBLE-DECLARATION.md:406, the central's table) at 20 MB/s. The
    smoke's sacct gives these with the rest of the overhead (job elapsed minus the steps), not one by one;
  - ASSUMPTION: the main pass's second table is hashed twice more than pilot-c's one table (by the runner after its
    step, and by the job script's receipt at its end): ≤ 121.5 s at the same bound and rate, added to the main pass
    (read 7);
  - the repeat's overhead is its own pass's: 39 s = repeat 1634 s − its two waves' slowest steps (796 s, 799 s);
  - Bounded projection: main 1499.5 s, repeat 1525.3 s. That gives margin 1.77 on the submit's 2700 s and 1.18 on
    the smoke's 1800 s. The central projection (1.0 × 796 s) is 1101.5 s main and 1127.3 s repeat.
  - The login's THIS must equal 2 × TL for each mode (class CapGate; mutants CA–CC).
  - The gate reads only the pinned verdict (sha256 `59a2479f`). Its parse also fails closed. It refuses a repeated,
    partial or unparseable wave line, a wave other than 1 or 2, conflicting preflight counts, a pass whose waves time
    a different number of members than the preflight's attempts, a wave with different members in the two passes,
    an invalid clock field, and clock times that disagree with a pass's elapsed seconds. Any line that starts with a wave
    word, at any indentation, must parse (mutants SN, CD–CM).
- The login's own balance gate (THIS ≤ half the balance) is pilot-c's, unchanged.
- If the smoke's members need more than 30 min, it ends in TIMEOUT. That shows the debug window is too short, not that
  the code is wrong: report it, and do not resubmit without the director.
- The submit GO re-checks the projection against the smoke's sacct (step ElapsedRaw and MaxRSS, printed by the fetch).

## Work directories

`ensemble-refree-smoke2-20261211` (smoke) and `ensemble-refree-leg-20261211` (submit), both under
`/pscratch/sd/j/josephrb/`. The generator refuses a name that pilot-c already used, and the first smoke's
`ensemble-refree-smoke-20261211`.

## Commands

    python3 -I -B make_refree_leg.py [--check]          # regenerate / check that every generated file is current
    python3 -I -B capgate.py [--check]
    python3 -B test_refree_leg.py
    python3 -B mutants_refree_leg.py <mirror worktree, clean, detached> <out> [--only PREFIX,...]
    python3 -I -B check_roots_refree.py tables/refree-members.json      # also tables/smoke-members.json
    connect_refree.sh <its sha256> <cov2d token> smoke|submit <M> [--check-only]
    connect_refree.sh <its sha256> <cov2d token> fetch smoke|submit [--check-only]

## Gates before each run

1. This package is merged, with hosted record-checks SUCCESS at its head.
2. The director's GO names M, the connect script's sha256 and the mode. A cov2d window token is open.
3. Smoke first. The submit comes only after the smoke's fetch shows every control PASS and pilot-c's
   `check_packing.py` prints PACKING PASS on it (`check_packing.py <fetch s.out> tables/smoke-members.json`). That
   verdict goes into `smoke-pass.txt` (written after smoke 2: `receipts/smoke2-verdict-20261211.txt`).
4. A status check is scheduled for each job's start plus 10 minutes (decl §6).

## Evidence

- `test_refree_leg.py`: the suite (102 tests). Its result is recorded in `tests-at-head.txt`.
- `mutants-refree-leg.txt`: every mutant in `mutants_refree_leg.py` up to VM, run on a clean mirror. Then the
  change-only run of VN–VT (the PYTHONPATH unsets and the new smoke work dir) with its baseline, on a clean mirror
  at the fix's commit. The director set change-only for this fix.
- Both receipts name, in their first line, the commit they ran at. Commits after it change only this README,
  the `read-*/` records and the receipts themselves (`git diff --stat <that commit> HEAD -- .`).
- `capgate.json`: the cap gate's record.
- `read-1/`: the first second read and its dispositions. codex-school stopped at its credit limit with no report.
  Grok was at its free limit. Copilot CLI read the resolved-path check (the critical function).
- `read-2/`: the full-packet read (codex-school2 gpt-6.2-sol) at f16f6958, and its dispositions.
- `read-3/`: the closure read of read 2's fixes (codex-school gpt-6.2-sol, medium) at 885ef2d6, and its
  dispositions.
- `read-4/`: the read of read 3's answer (codex-school gpt-6.2-sol, high) at 9826c135, and its dispositions,
  including the residual race class the director accepted.
- `read-5/`: the read of read 4's fixes (codex-school gpt-6.2-sol, high) at 01d5e0a1, and its dispositions.
- `read-6/`: the read of read 5's fixes (codex-school gpt-6.2-sol, high) at f9532aa4, and its dispositions.
- `read-7/`: the read of read 6's fixes (codex-school gpt-6.2-sol, high) at fa72f532, and its dispositions. Its first
  attempt was stopped by the provider's content filter with no report. The retry, with the prompt reframed as a
  data-provenance review, completed.
- `read-8/`: the read of read 7's fixes (codex-school gpt-6.2-sol, high) at 1a7f080a, and its dispositions.
- `read-9/`: the read of read 8's fixes (codex-school gpt-6.2-sol, high) at 28185833, and its dispositions.
- `read-10/`: the closure read of read 9's fixes (codex-school gpt-6.2-sol, medium, per ops-director's 12-11 effort
  rule) at b1ef9e33, and its dispositions.
- `read-11/`: the read of read 10's fixes (codex-school2 gpt-6.2-sol, high, after codex-school ran out of credits)
  at e8ce37a6, and its dispositions.
- `read-12/`: the read of read 11's fixes (codex-school2 gpt-6.2-sol, high) at ee325c62, and its dispositions.
- `read-13/`: the gap-closure read of read 12's fixes (codex-school2 gpt-6.2-sol, medium, the director's floor) at
  22a8dcf2, and its dispositions.
- `read-14/`: the gap-closure read of read 13's fixes (codex-school2 gpt-6.2-sol, medium) at f261a859. The
  provider's content filter stopped it with no report; its last probe lines and the dispositions are kept.
- `read-15/`: the retry of read 14 (codex-school2 gpt-6.2-sol, medium) at 728175db, and its dispositions.
- `read-16/`: the gap-closure read of read 15's fixes (codex-school2 gpt-6.2-sol, medium) at 7cb6b171, and its
  dispositions.
- `read-17/`: the gap-closure read of read 16's fixes (codex-school2 gpt-6.2-sol, medium) at c57ae340, and its
  dispositions.
- `read-18/`: the gap-closure read of read 17's fixes (codex-school2 gpt-6.2-sol, medium) at bce29a1b: no new
  blocker; one item put to the director (the login's ssh-shell `BASH_ENV`); its dispositions.
- `read-19/`: the MEDIUM read of the PYTHONPATH fix after the first smoke's STOP (codex-school gpt-6.2-sol,
  medium) at 87582bd7: NO BLOCKER; the clear before the environment's activation, printf, and the empty-value
  test (mutants VP, VT) came from it; its dispositions.
- `l06-local-preflight/`: register row L06 (the director, 2026-12-11), run before the second smoke's fence.
  `local_preflight.sh` runs the committed login and its real preflight locally, then the committed job script
  on the deploy the login made. Both run with PYTHONPATH=/opt/nersc/pymon planted, plus a BASH_ENV that sets it
  again. `local-preflight-at-ea6d4e4c.txt` is its output at M ea6d4e4c (sha256 28ddf899).
  - Every gate that needs only committed files passes.
  - The login stops at the first /pscratch root, and the job script at its version check: the inputs and
    NERSC's conda are not on the laptop.
- `receipts/`: cov2d's smoke 2 connect and fetch OUTs (committed unread), and `smoke2-verdict-20261211.txt`, the
  reading of the fetch OUT that `smoke-pass.txt` cites. Also cov2d's submit connect and fetch OUTs (committed
  unread), and `submit-verdict-20261211.txt`, the reading of the submit's fetch OUT.
