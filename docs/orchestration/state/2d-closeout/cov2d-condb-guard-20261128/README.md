# cov2d condition-(b) guard and parallel windows, rev 11.1 (cov2d, 2026-12-09)

Condition (b) applies to cov2d's own atime snapshots. Each one refuses while another lane's job that reads cov2d's
protected paths is queued or running, because a snapshot taken then would misattribute that job's reads. The
condition started with RDX (2026-11-12). The geanttw P0 binding (2026-11-26) carried it forward and states that it is
"enforced on cov2d's side".

Until now the condition lived as an inline `squeue` line in each connect script, and those lines named only rsn_,
e96data and rdx_. Later families were never added: geanttw_, oofvc_, ptmc_, precharge_c, ibuchi_, covfix_ and
center2d. The director asked on 2026-11-28 for all of them to go into code before any cov2d snapshot or fence connect.
That request came before the geanttw P2–P3 GO and before B3 run 6.

**Rev 2 (2026-11-29)** adds one family, `ibucovf` (IBUCOV-F, binding package #1486). The director asked for it
before any (F) connect. Nothing else in the guard changed. Rev 1 was guard sha256
b09d04cbcab3a64bd37e1143cf3de6916ab11f132a3f9dd58c287f85bafa03ef, merged at main 0dcef9a4 (#1465).

**Rev 3 (2026-11-30)** adds one pinned exemption, at the director's request. The exempt job is tier3-design's
`ibucovf_manifest`: one xfer-queue job, `--no-requeue`, up to 24 h. It sha-checks the two PET directories,
`nd-unfolding/active_universe_5d/standard/merged` and the stage-C CFS lateral copy, and writes only under
`ibucovf-manifest-20261130`.
- Before proposing this, cov2d checked that read set at main 9e4981a5. None of the 44 atime-pre/post lists on main
  names any of those roots, and none of the 36 `cov2d_protected_paths`
  (`rpd-reco/d2s0e1-20261127/production-config.ready.json`) is equal to, under or above any of them.
- A row is exempt only if its JobID equals `EXEMPT_JOBID` AND its JobName equals `EXEMPT_NAME` (`ibucovf_manifest`).
  Both are compared as strings and are case-sensitive, so `099999`, `99999_1` and `IBUCOVF_MANIFEST` do not match.
- The exempt row is still counted in `matching rows` and printed as `exempt: <row>`, with an `exempt rows: N` line.
  More than one exempt row refuses.
- Every other family row refuses as before. That includes any other `ibucovf_` job, and an `ibucovf_manifest` with a
  different JobID.
- An empty pin matches no row. The awk condition requires `xid != ""` (added at the director's review), and a row
  with an empty JobID is already refused as malformed. A non-empty pin that is not all digits refuses before sacct
  runs.
- **The pin is `EXEMPT_JOBID='62306686'`.** Rev 3 merged with an empty pin (guard sha256
  1272022cd3a3d995d8d172cdd8fc8e98ccaecc757b8dde9c782c1291023f222e, main faf82474, #1531). tier3-design then
  submitted once, under ACK-COV2D-IBUCOVFMANIFEST-20261130T164944Z, at the bound commit 5c4568d9 (#1537). It
  reported the id that `sbatch --parsable` printed, verbatim: `62306686`.
  - The guard changes on that one line.
  - The test now requires the committed pin to be exactly 62306686. It adds three cases on the committed guard:
    `62306686|ibucovf_manifest|RUNNING` clears with one exempt row; `62306686|ibucovf_pilot` refuses;
    `62306687|ibucovf_manifest` refuses.
  - The driver's "committed pin filled" mutant named the empty pin, so it is replaced by three mutants of the
    committed pin: changed to 62306687, emptied, and set to the test id 99999.
  - The pin covers that one job. A resubmit, or any other `ibucovf_` job, is never exempt, and needs a new ack and a new pin.
- A mutant that drops only `xid != "" &&` is equivalent, so it is not in the driver. Every row reaching that clause
  has passed `$1 !~ /^[0-9]+([_+].*)?$/`, so its JobID is never empty. The driver instead loosens that regex to
  `^[0-9]*…`, admitting an empty JobID, and the empty-JobID tests kill it.
- Between that submit (2026-11-30T16:50:42Z) and the pinned revision merging, the guard refuses on the live row, so
  cov2d gives no acks in that window. The director schedules the submit at a quiet point.

**Rev 4 (2026-11-30)** replaces the single pin with a fixed list of pairs, at the director's request (GO 2026-11-30),
so that the PTMC replicas (`ptmc_reps`, one 5-node job, about 29 h pending and 2.4 h running) can be exempt while
`62306686` is still live. Rev 3 with the pin was guard sha256
829152689153991d8bb1cbb4181465d796a955943a009a9d2e291230cceadff6, merged at main 79ef4a12 (#1547).
- **`EXEMPT_PAIRS`** holds space-separated `id:name` entries. It lands as `'62306686:ibucovf_manifest'`, the same
  exemption as before. PTMC's pair is a one-line add after its submit, going to the director like the rev 3 pin.
- **`EXEMPT_NAMES`** is a closed set: `ibucovf_manifest ptmc_reps`. A name outside it refuses.
- **Validation before sacct.** The list must be empty or match `^([0-9]+:[a-z_]+( [0-9]+:[a-z_]+)*)?$`, so ids are
  digits only and entries are separated by exactly one space. No id and no name may appear twice. Anything else
  refuses with `exemption pins malformed` before sacct runs.
- **Matching.** A row is exempt only if its JobID and JobName equal one pair's id and name as strings
  (case-sensitive). Rev 3's `xid != ""` layer is kept per pair.
- **Limits.** Each pair may match at most one row, and a second row on the same pair refuses (`more than one row for
  exempt pair id:name`). Two different pairs live at once clear, which is the director's case.
- **ptmc_reps' read set**, checked on 2026-11-30 against main 79ef4a12 and confirmed by ibu-chi from the bound
  `replicas.sbatch` (8978457a…). The job reads:
  - `$R=/pscratch/sd/j/josephrb/ptmc-20261128`: its stage copies, deploy tree, tool, units, logs and tmp;
  - `unbinned_unfolding/build/libRooUnfold.so`, pinned 0b34e1e3 and hashed and dlopened per unit, which updates its
    atime;
  - the root_6_28 conda env and the conda binary under /global/common.

  None of these is equal to, under or above any of the 36 `cov2d_protected_paths`. The 131 atime files on main have
  0 hits for `unbinned_unfolding`, `libRooUnfold`, `root_6_28` and `ptmc-20261128`.
  - `unbinned_unfolding/build` and root_6_28 are in production-config's `trace_instrument_directories` and
    `trace_environment_roots`. Those pin sha, dev, inode, size and mtime for cov2d's own process trace, and another
    job's read changes none of them.
  - The cov2d-protected CV was read once, at PTMC's 11-28 stage (a DTN O_NOATIME copy). PTMC's `^(cov2d|t2a)` fence
    dates from that.
- **The equivalent mutant.** A mutant that lets the list regex admit uppercase names is equivalent, because the
  closed-set check rejects every name outside `ibucovf_manifest ptmc_reps`. So it is not in the driver, and the
  `1:PTMC_REPS` case covers the behaviour. The `xid[k] != ""` drop is equivalent for rev 3's reason.
- **Until a new pair merges,** the guard refuses on that job's live row, so cov2d gives no acks in that window.
- **The PTMC pair, 2026-11-30.** Rev 4 merged with `62306686:ibucovf_manifest` (guard sha256
  0fb862c8fd77ed5ba6d7777f3780c15cafb2eef41cf1af8506548d30b3895147, main 3ed158d8, #1558). Its first live run, at
  20:01:46Z, showed that job COMPLETED. tier3-design fetched its output (exit 0), so the pair was spent.
  - ibu-chi then submitted the replicas once, under ACK-COV2D-PTMCREPS-20261130T200557Z, from the PTMC-BINDING-2 merge
    b216af90. The launcher printed, verbatim: `replicas job 62317100 2026-11-30T20:07:09Z`.
  - The list is now `EXEMPT_PAIRS='62317100:ptmc_reps'`, one guard line, which drops the spent pair at the director's
    request.
  - The test's exact-value check and its committed-guard cases move to the new pair. `62317100|ptmc_reps` clears
    while PENDING or RUNNING. These refuse: `62317100|ptmc_pilot`, `62317101|ptmc_reps`, `62317100|ibucovf_manifest`,
    and a live `62306686|ibucovf_manifest`. The four committed-list mutants name the new string.

**Rev 5 (2026-12-01)** adds two families, `c2dnoise` and `eav139`. Nothing else in the guard changes. Rev 4 with the
PTMC pair was guard sha256 6318606d6882fe8752756a0624f18286ae11ee48e98a9e3f2e7fb714b698bc28, merged at main 199fc8f8
(#1564).
- **`c2dnoise`**: CENTER2D-NOISE b1 (tier3-design's declaration, #1456), which the director released on 2026-11-30 for
  m3246_g. Its job family is `c2dnoise_`. It reads cov2d-protected inputs, including
  `2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root`, `2d-unfolding/baseline_flux` and the staged CV from the
  protected xr-input path.
- **`eav139`**: EAVAIL139 Part 2 (ibu-chi), whose patch job is `eav139_patch`. It reads the protected
  `nd-unfolding/of_inputs_5d.npz` and `nd-unfolding/bank_sweep_5d_bkgaware/`, under the terms ibu-chi accepted on
  2026-12-01: O_NOATIME, copies and no hard links, lstat controls, and writes outside every protected path.
- Neither family is exempt. While one of their jobs is queued or running, the guard refuses, so no cov2d ack goes out.
- The test's per-family cases use `c2dnoise_b1`, `c2dnoise_repro` and `eav139_patch`. No job of either family exists
  on main yet, so these stand in. Variant spellings (`C2DNoise_x`, `EAV139`) refuse. Names that only contain a family
  later in the name, and a near miss (`eav13_a`), do not match.

**Rev 6 (2026-12-03)** exempts one job, at the director's request: tier3-design's IBUCOV-F GPU reproduction,
`62555107:ibucovf_gpurepro`, submitted 2026-12-03 23:54Z on m3246_g (receipt e2ddb2f6, `gpurepro-20261203T235349Z`).
Its sbatch --test-only estimate put the start at 2026-12-07T10:03Z. Without the exemption, every cov2d ack would refuse
until then. Rev 5 was guard sha256 9989b902991548c5e6d06143656108fccbb2698e9942b8896f64920de57d67ab, merged at main
6fdb604c (#1577).
- **Basis.** cov2d's full fence of this exact job at M''' 523a7d18 (the sbatch cov2d fenced on 2026-12-03, with only M
  changed) found no protected relation in either direction and no CFS path. The job reads only its namespace's stage
  copies, its deploy, conda and home. It writes only `out-gpurepro` and its `slurm-<jid>.out`.
  - The stage files are byte copies with their own inodes: `ibucov_f_remote.py stage` opens each destination
    O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW and reads each source O_NOATIME. So no read by the job can move a protected
    inode's atime.
  - A requeue keeps the JobID and the script.
  - tier3's drivers refuse while any `ibucovf_` row is queued, so no IBUCOV-F redeploy or purge can change the
    namespace under it.
- `EXEMPT_NAMES` gains `ibucovf_gpurepro`. `EXEMPT_PAIRS` becomes `62555107:ibucovf_gpurepro`, which drops the spent
  pair `62317100:ptmc_reps` (COMPLETED).
- Test cases: the committed pair clears while PENDING or RUNNING. These refuse: the same id with another name, the name
  with another id, the upper-case name, and the spent PTMC and manifest pairs.
- Results: 262 checks ALL PASS, and 80 of 80 mutants killed. The new mutants are "closed set loses ibucovf_gpurepro"
  and "committed list keeps the spent pair". The window wrapper's only change is its pin: `cov2d-window-guard.sh`
  e95d1538 (was ea6e8d0a), whose harness gives 71 pass, 0 fail.
- First live run (smoke, 2026-12-04T00:21:46Z, login24): `sacct exempt: 62555107|ibucovf_gpurepro|COMPLETED`,
  `sacct matching rows: 80`, `sacct exempt rows: 1`, GUARD CLEAR. The job had already run on backfill, so the pair was
  spent on the night it went live.
- The pair leaves the list in the next revision. The fetch-repro step gets its own fence round.

**Rev 7 (2026-12-06)** exempts one job, at the director's ruling of 2026-12-06: tier3-design's IBUCOV-F GPU smoke at M6
6eff18d0, `62725464:ibucovf_gpu_smoke`, submitted 2026-12-06 ~02:00Z on m3246_g, gpu_regular, 1:05:00 (receipt
442f09b2, `smoke-20261206T015856Z`, submit-record "verified"). Its sbatch --test-only estimate put the start at
2026-12-08T21:11Z, because the premium probe was refused ("Invalid qos specification"). Without the exemption, every cov2d
ack would refuse until then. Rev 6 was guard sha256 1d12b1e24d8915822513253618a487f96bf11e49ee93ab56027bc08f62dffe20,
merged with fa981370.
- **Basis.** cov2d's full fence of this exact job at M6 (fence result a6c23baa; smoke.sbatch rendered at M6, 903b2a99)
  found no protected relation in either direction and no CFS path. The job reads only its namespace's stage copies
  (the 19 staged paths, checked in place by the connect's stat and realpath), its deploy, conda and home. The unit's
  readable set is the staging root alone. It writes only `out-smoke`, `jobs/` and its `slurm-<jid>.out`.
  - The stage files are byte copies with their own inodes, as for rev 6's job.
  - tier3's drivers refuse while any `ibucovf_` row is queued, so no IBUCOV-F redeploy or purge can change the
    namespace under it.
- `EXEMPT_NAMES` gains `ibucovf_gpu_smoke`. `EXEMPT_PAIRS` becomes `62725464:ibucovf_gpu_smoke`, which drops the spent
  pair `62555107:ibucovf_gpurepro` (COMPLETED).
- Test cases: the committed pair clears while PENDING or RUNNING. These refuse: the same id under another JobName (the
  director's case: `ibucovf_pilot`, the other exempt name `ibucovf_gpurepro`, a longer and a shorter name), the name
  with another id, the upper-case name, the spent gpurepro, PTMC and manifest pairs, and the committed pair alongside a
  live `eav139_b3p` row.
- Results: 268 checks ALL PASS, and 82 of 82 mutants killed. The new mutants are "closed set loses ibucovf_gpu_smoke"
  and "committed pair names another exempt name". The window wrapper's only change is its pin: `cov2d-window-guard.sh`
  b05f14c6 (was e95d1538), whose harness gives 71 pass, 0 fail.
- The exemption ends when sacct shows 62725464 ended; the pair leaves the list in the next revision. Planned order
  (the director, 2026-12-06): rev 7.1 adds `eav139_b3p` and P's printed pair for the U-A submit window only; rev 7.2
  drops P's pair after that window's release; rev 8 adds the IBUCOV-F bulk's pairs. Any atime_changed that is not []
  empties EXEMPT_PAIRS at the next revision (scoped to protected paths on 2026-12-06: see the scoped rule below rev 8b).

**Rev 7.1 (2026-12-06)** exempts ibu-chi's EAVAIL139 P job, `62727334:eav139_b3p` (binding 3, connect 073cb10e at M
95800673; submit receipt d72a81a9, jobid.txt), for two windows only: the IBUCOV-F fetch-smoke and the EAVAIL139 U-A
submit (the director, 2026-12-06). P's test-only estimate put its start at 2026-12-07T18:45Z. Rev 7 was guard sha256
4aa92b9b385cc1da1001b6db21b221c152e398bd67197d928d9bf33e1386215f (#1758).
- **Basis.** cov2d's P fence (590cabd3, re-confirmed at main 7433ebd7) found one protected relation: the baseline_flux MC
  `runEventLoopMC_MEFHC.root`, read only through `eavail139_patch.py` copy (O_RDONLY|O_NOATIME|O_NOFOLLOW, no fallback).
  The fetch-smoke's remote set is wholly under `ibucov-f-run2`; U-A's one protected read is
  `flux_integral_universes_MEFHC.root`, also by O_NOATIME copy. The sets are disjoint.
- `EXEMPT_NAMES` gains `eav139_b3p`. `EXEMPT_PAIRS` becomes `62727334:eav139_b3p`, which drops the spent smoke pair
  `62725464:ibucovf_gpu_smoke` (COMPLETED).
- **Logic change (one line).** The pins' name class widens from `[a-z_]` to `[a-z0-9_]`. Rev 7's class refused
  `eav139_b3p` as malformed (the first test run failed closed on every case). The closed set `EXEMPT_NAMES` still bounds
  every name; a new mutant reverts the class and is killed.
- Test cases: the committed pair clears while PENDING or RUNNING. These refuse: 62727334 under another JobName
  (`eav139_u1a`, the exempt `ibucovf_gpu_smoke`, a longer and a shorter name), the name with another id, the upper-case
  name, the spent smoke pair PENDING or RUNNING (the director's case), the spent gpurepro, PTMC and manifest pairs, and
  the committed pair alongside a live `eav139_u1a` row.
- Results: 271 checks ALL PASS, and 83 of 83 mutants killed. The new mutants are "names lose digits (rev 7 class)",
  "closed set loses eav139_b3p" and "committed list keeps the spent smoke pair".
- Rev 7.2 drops `62727334:eav139_b3p` right after the U-A window's release.

**Rev 8a (2026-12-06)** exempts ibu-chi's EAVAIL139 U-A job, `62732369:eav139_u1a` (binding U1, connect f0b45816 at M
1e30cb91; submit receipt 740d9b03, jobid.txt), for two windows: the EAVAIL139 cv read (only while U-A is PENDING, the
director's ruling) and the IBUCOV-F bulk submit. Rev 7.2 (an empty list) was built but never installed; its tests carry
into 8a. Rev 7.1 was guard sha256 c46552ba88df931833c8a1e250a349dab156237fc5c821e3b97ab992721291ef.
- **Basis.** U-A's one protected read is `flux_integral_universes_MEFHC.root`, through an O_NOATIME copy (read_noatime,
  no fallback). The cv read reads three unprotected npz files under O_NOATIME, and the bulk reads only the staging root.
  U-A's verify and rerun steps open its inputs without O_NOATIME but compare only (ino, dev, size, mtime_ns, ctime_ns).
- `EXEMPT_NAMES` gains `eav139_u1a`. `EXEMPT_PAIRS` becomes `62732369:eav139_u1a`, which drops the spent pair
  `62727334:eav139_b3p` (FAILED; its patch receipts showed non-empty atime_changed on non-protected omnifiles, so the
  standing atime rule clears the list).
- Test cases: the committed pair clears while PENDING or RUNNING. These refuse: 62732369 under another JobName
  (`eav139_b3p`, a longer and a shorter name), the name with another id, the upper-case name, the spent P, smoke,
  gpurepro, PTMC and manifest pairs while live, and the pair alongside another live eav139 row. A copy pinned
  `77777:eav139_b3p` clears its live row (the [a-z0-9_] class: reverting it survived rev 7.2's first mutant run, whose
  pin copies held no digit names).
- Results: 275 checks ALL PASS, and 83 of 83 mutants killed.
- Rev 8b adds the IBUCOV-F bulk's names and pairs after its submit.

**Rev 8b (2026-12-06)** exempts tier3-design's IBUCOV-F GPU bulk, the four jobs its connect printed (exempt-pairs.txt):
`62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4`.
Rev 8a was guard sha256 accdb8c6d4081a48b1543e2ed125411ca3b0ddacc6a3965d6f7b1bc7dcf537d7.
- **Basis.** cov2d's full fence at M6 6eff18d0 (launcher 27a7a8a8, driver 1eadc334) found no protected relation and no
  CFS path. All 1132 units (central, uni, lat, rep) read only the namespace's staging root under ref_c2c1.tfile_guard;
  `$UNI` is the staged copy, and the universe units pass the staged `$FLUXU`. The jobs write only out-bulk, jobs/ and
  their slurm .out.
- `EXEMPT_NAMES` gains `ibucovf_gpu_bulk_1` to `ibucovf_gpu_bulk_4`. `EXEMPT_PAIRS` becomes the four pairs, which drops
  the spent pair `62732369:eav139_u1a` (COMPLETED, per the rev 8a guard at 2026-12-06T08:50:58Z).
- Test cases: each pair clears while PENDING or RUNNING, and all four at once clear (with the spent U-A row COMPLETED
  too). These refuse: an id under another pair's name, a longer and a shorter name, the name with another id, the
  upper-case name, a second row for one pair, the spent U-A, P, smoke, gpurepro, PTMC and manifest pairs while live, and
  the pairs alongside another live ibucovf or eav139 row.
- Results: 302 checks ALL PASS, and 89 of 89 mutants killed. The pin-value mutants were rewritten for the new pins; new
  ones drop each bulk name from the closed set, drop pair 1 or pair 4, swap the names of pairs 1 and 2, and keep the
  spent U-A pair. Window wrapper re-pinned to guard 350b8afa (wrapper sha256 916f3cc0), harness 71 of 71 PASS.
- Installed 2026-12-06T09:36:22Z on the director's approval, with sha checks before and after. Its first live run
  (09:36:56Z) cleared with the four bulk jobs PENDING and exempt.

**The standing atime rule, scoped (the director, 2026-12-06).** The rule at rev 7 ("any atime_changed that is not []
empties EXEMPT_PAIRS at the next revision") now applies only to a protected path. An atime_changed entry (or a moved
atime in an lstat before/after pair) empties EXEMPT_PAIRS at the next revision only if the path, by its realpath, is
one of the 36 protected paths or under or above one, is an entry of the tracked-JSON `cov2d_protected_paths` union, or
is a path that cov2d's own atime evidence files track. An entry on an unprotected file is recorded in that connect's
ack or END record and changes nothing else. Examples are P's three omnifiles, a lane's own unprotected inputs, and its
staged copies. The reason: under the old wording a change on an unprotected file would have revoked the four bulk pairs
while their jobs sat queued (about 2.5 days) and blocked every window, with no gain in protection. Rev 8a's emptying
on P's omnifiles came before this ruling and stands as recorded.

Rev 2 was guard sha256 36ca0da9d5625424f8696a591caeaae566e0073b0201773fb1ebff5bedf60bf1, merged at main fab5e18c
(#1489).

## Files

| file | role |
|---|---|
| `cov2d_condb_guard.sh` | The guard. It reads sacct only and fails closed. `GUARD CLEAR` means exit 0; anything else is `GUARD REFUSED` with exit 3. |
| `test_cov2d_condb_guard.sh` | A stub test. sacct, date, id, hostname and squeue are shims, and squeue must never be called. It runs 504 checks (rev 11.1). The exemption cases run against copies made from the file under test, with lists `99999:ibucovf_manifest`, `99999:ibucovf_manifest 88888:ptmc_reps` (and reversed), and empty, plus 19 malformed lists. So a mutant's logic is what runs. |
| `mutate_cov2d_condb_guard.py` | The mutation driver. It makes 80 exact-string mutants of a temporary copy (44 for the families and parsing, 36 for the exemption list) and leaves the guard itself untouched. |
| `test_cov2d_condb_guard.out.txt`, `mutants.txt`, `mutants-r111.txt` | Rev 10.1's receipts (`mutants.txt`; the test output is now rev 11.1's; `mutants-r111.txt` is rev 11.1's 9 targeted mutants): one run each, with the file shas in the header. The test gives ALL PASS (exit 0), and 80 of 80 mutants are killed. |
| `guard-main.sh` | A symlink to `cov2d_condb_guard.sh`: the window wrapper pins the guard's sha under this name and runs it from beside itself. |
| `cov2d-window-guard.sh`, `cov2d-window-release.sh` | Rev 11's window wrapper and release (see the rev 11 section); rev 11.1 changed only the wrapper's `GUARD_SHA` pin. |
| `cov2d_ssh_gate.py`, `cov2d_overlap_set.py` | The fence's ssh-multiplexing gate and the overlap tool for the atime audit. |
| `wl-harness.sh`, `wl-harness-r11.sh`, `wl-r11-run.sh`, `tests/backup-44b70ea5.py` | The local window harness (full, rev 11 cases, fast runner) and the backup tool (sha cb420a8c, a test fixture) whose NerscGate it runs. `backup-44b70ea5.py` is a symlink to it, the name the harness reads; the copy sits under `tests/` because the guarded-run census counts `preexec_fn` in every non-test `*.py`. |
| `test_rev11_helpers.py`, `mutate_rev11_wrapper.py`, `run-mutants.sh` | The gate and overlap tests, and the rev 11 mutation driver and campaign runner. |
| `baseline-final.txt`, `mutants-*-final.txt`, `mutants-final-log.txt`, `mutants-guard-r4.txt` | The final campaign (2026-12-09) and guard-main's full mutant run. |
| `survivors-final.txt`, `baseline-post.txt`, `mutants-post-survivors.txt` | The post-campaign rerun of the survivors under the R14 cases. |
| `shas-at-campaign.txt`, `shas-post-campaign.txt` | The sha256 of every input at the campaign and at the rerun. |
| `DISPOSITIONS-rev11.md`, `reads/rev11-r4/` | Every r4 finding with its disposition and test; the read prompts and agy's report. |
| `status/` | The STATUS-ONLY launcher `cov2d_status.sh` with its test, fence and mutation driver and their receipts. |
| `receipts/` | The first status-only guard receipt (2026-12-09). |

## What it checks

- **Families.** These job-name prefixes are matched case-insensitively at the start of JobName:
  `rdx geanttw oofvc ptmc precharge ibuchi covfix center2d ibucovf c2dnoise eav139`.
  - They are written without the trailing `_` or `_c`, so a variant spelling refuses rather than slips through.
  - The test uses the job names the lanes' scripts on main actually submit: geanttw_p2_c2pre, geanttw_p3_slim,
    oofvc_units, oofvc_dump, ptmc_reps, ptmc_pilot, precharge_c, ibuchi_t1/rb/evl/ana and covfix_, plus rdx_s1_1A.
    No center2d Slurm job exists on main, so center2d_v2 stands in for one. For ibucovf the test uses the names in
    #1486's tests (head 60beb895): ibucovf_pilot, ibucovf_G18_1 and ibucovf_G18_2.
  - A new family is added on the single `FAMILIES=`
    line, as rev 2 added ibucovf. The test pins that line, so the test changes with it. The new sha goes to the director before the guard
    runs.
- **sacct rows.** The parsing is `cov2d_fence.sh` rev 3's (`../cov2d-fence-20261122/`, sha256
  7e81a721476da987a0e1262ab2054132bd8440cd49b0dc7a5c4f01d50a310738), with only the family match changed.
  - sacct must exit 0, and every line it writes must be a well-formed `JobID|JobName|State` row with a numeric
    JobID. Its stdout and stderr are merged, so an error it prints while exiting 0 refuses.
  - Every family row must be in a terminal state. The first word of State is checked against a closed set:
    BOOT_FAIL CANCELLED COMPLETED DEADLINE FAILED NODE_FAIL OUT_OF_MEMORY PREEMPTED TIMEOUT.
- **The window.** It is 14 days, which Perlmutter accepts and which covers the 48 h MaxWall.
- **The /dev/shm self-copy.** This rule is the same as the fence's.

## How cov2d uses it

- A cov2d atime-snapshot or fence connect runs the guard on the login node immediately before the snapshot and again
  immediately after it.
- The snapshot counts only if both runs print `GUARD CLEAR`. If either refuses, the snapshot is void, and the connect
  stops before reading anything it would attribute.
- The guard adds to the per-connect fences; it does not replace them. `cov2d_fence.sh` (run before other lanes'
  connects) is unchanged.

## Known gaps

- **O_NOATIME is not proven on every node type and filesystem.** On 2026-12-01 an O_NOATIME read from a login node
  moved a protected CV file's atime. `INCIDENT-20261201-CV-ATIME.md` attributes it. Until the O_NOATIME probe's table
  shows a node type and filesystem pair is SAFE, cov2d gives no ack for an O_NOATIME read of a protected path on it.
- **Held jobs.** sacct's default listing omits a pending job with no EligibleTime (`sbatch --hold`, `scontrol hold`,
  array tasks held by a `%limit`), and it can lag slurmdbd briefly.
  - Running the guard after the snapshot as well as before narrows this window.
  - The director's GO for each family names its window, and that covers the rest.
<!-- absence-ok: states which awk this lane's own receipts ran under, not a claim that a result does not exist -->
- **awk on Perlmutter is untested.** The receipts ran with macOS awk (version 20200816). Perlmutter's awk is gawk. The
  awk text is rev 3's, which has run on Perlmutter, plus one POSIX change: `tolower($2) ~ fam`, with `fam` passed by
  `-v`. Rev 4 adds POSIX `split` and loops over arrays.
  - The first live run prints `matching rows: N`. Check that line against sacct by hand before relying on a CLEAR.
  - It must also print `exempt: 62306686|ibucovf_manifest|…` while that job is live.

**Rev 9 (2026-12-06): the closed world** (the director's option (A)). Every unended row of the user's sacct listing
refuses unless it is an exact `EXEMPT_PAIRS` id:name, whatever its JobName. `FAMILIES` stays only as a label in the
header line. Rev 8b was guard sha256 350b8afa667f6b5e05d9e34e63b76dee6cef612f195580fd0a6cefa3e01a2bbf.
- **Why.** cov2d's survey of job names at main 803348bb (every `#SBATCH -J`, `--job-name`, `NAME=` and `JOBNAME=`)
  found live lanes no prefix covered: the precharge lane's job is `-J qpsign`, never matched by `precharge`; FDBIAS's
  `fdb_a0n` and `fdbias_n2*`; and `rpd_flux*`, `evw*`, `s2r_run`, `ibub_run`, `t3p_*`. A prefix list drifts; failing
  closed on an unknown name is the guard's purpose. The cost: any unpaired job blocks windows until it is paired or ends.
- **Logic change.** The awk row rule `tolower($2) ~ fam { ... }` becomes `{ ... }`, and `-v fam` is dropped. The
  refusal line now reads "a job is queued or running and is not an exempt pair". The window wrapper keys only on
  `GUARD CLEAR`, so it is unchanged apart from its pin.
- **Pins.** `EXEMPT_PAIRS` becomes empty: the four bulk pairs are dropped, and rev 9 installs only after sacct shows
  all four terminal. `EXEMPT_NAMES` is unchanged.
- **Other users.** As in rev 8b, sacct is asked for the user's own jobs only (`-u $(id -un)`, checked in the argv
  block); no other user's row is listed.
- Test cases: names never held by a prefix list (`qpsign`, `fdb_a0n`, `fdbias_n2c`, `rpd_flux2`, `evw5d`, `s2r_run`,
  `ibub_run`, `t3p_floor`, `cov2dprobe`, `zzq_9`, `x`) refuse RUNNING or PENDING and clear COMPLETED; a row with an
  empty JobName refuses live; names containing a family later, and other lanes' names, refuse (until rev 8b they
  were ignored). In a pinned copy, an exact pair clears and a name or id mismatch refuses, as does a pair beside an
  unknown live name. The spent bulk, U-A, P, smoke, gpurepro, PTMC and manifest pairs refuse while live.
- Results: 358 checks ALL PASS (test 37e0354c), and 87 of 87 mutants killed, among them "prefix fallback restored",
  "unended rows printed but not refused", "only RUNNING refuses" and "empty JobName skipped". Run against the rev 8b
  guard, the rev 9 test fails 41 checks, all closed-world cases, so they tell the two apart. Window wrapper re-pinned
  to guard b9e72cd3 (wrapper sha256 463f6465), harness 71 of 71 PASS. One-family delta read (codex-school2,
  gpt-6.2-sol, high) in reads/codex2-rev9-20261206/, committed before it was read.
- **The delta read** (codex-school2, VERDICT: BIND, no blocker). Its MAJOR finding was in the tests: three fail-open
  mutants would have survived (a live name with a space, a live heterogeneous id `124+0`, an unknown live row before
  an exempt row). The four cases (with a live array id) and four mutants were added. Stated limits, not code changes
  under the director's stop rule, both older than rev 9: the header's "numeric JobID" means digits with an optional
  `_...` or `+...` suffix, and blank lines are skipped; and the refusal summary line does not name the
  more-than-one-row-per-pair reason, which the line above it prints.
- **The state rule** (the director's closure review): the terminal set is exactly BOOT_FAIL CANCELLED COMPLETED
  DEADLINE FAILED NODE_FAIL OUT_OF_MEMORY PREEMPTED TIMEOUT, by State's first word and case-sensitive (so "CANCELLED
  by N" ends); everything else refuses. Two loops on an unknown name test all ten ending forms and seventeen
  live or ambiguous ones (PENDING RUNNING REQUEUED RESIZING SUSPENDED STOPPED SIGNALING COMPLETING CONFIGURING
  REQUEUE_HOLD REQUEUE_FED SPECIAL_EXIT REVOKED CANCELLED+ completed Completed NEWSTATE).
- **The scoped atime rule, narrowed** (the director, 2026-12-06, at the EAVAIL139 A9 HPSS fence). Its
  atime-named clause now covers only evidence that is still OPEN: a "before" record without its "after", or a
  lane that still plans a read of that file. A move on a file that only CLOSED evidence names (a completed
  before/after pair) is declared and recorded, and does not empty `EXEMPT_PAIRS`. The case that set it: the A9
  archive's content reads move the atimes of three files named in gencmp's closed 11-01 pairs
  (gen5d/mnvtune_v1_xsec5d.npz in c-atime-before/after.txt; gen5d_fluxfix/nuwro_cv_xsec5d_full.npz and
  gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz in a1-atime-before/after.txt). Those three already have HPSS copies
  (the gencmp-e/e2 archives), so archiving them again is redundant but harmless.

**Rev 10 (2026-12-08): one exact pair for eav139's U-C job** (the director's ruling, option (A)). eav139's EAVAIL139
U-C (2b) submit (binding U1, connect 8a0082d4 at M ab0b156b) queued job 62880831 (`eav139_u1c`) at 15:33-15:36Z.
Under rev 9 that unended row refuses every cov2d window until the job ends (test-only start 2026-12-09T21:59:05, at
most 12 h of run), which would block LR's ENSEMBLE flux addendum and the pilot. Rev 9 was guard sha256
b9e72cd3a7c3d88fc7b721633d75014b1fa790537e1aeeb340f1c6197e42d02b.
- **Pins.** `EXEMPT_NAMES` gains `eav139_u1c`; `EXEMPT_PAIRS='62880831:eav139_u1c'`, the exact pair only. The logic is
  unchanged.
- **Basis.** cov2d's U-C fence (CLEAR at ab0b156b, 25 of 25 plants) found one protected relation,
  `flux_integral_universes_MEFHC.root`, read only through the patch tool's O_NOATIME copy, as U-A's; every write is under
  `/pscratch/sd/j/josephrb/eav139-u1c`. A window is issued beside it only for a fenced set disjoint from U-C's.
- **Drop.** The pair is dropped (rev 10.1, `EXEMPT_PAIRS=''`) once sacct shows 62880831 terminal. cov2d checks at
  eav139's run-end message for that job, and the next guard run after it shows the row ended.
- Test cases (rev 10): the pair clears PENDING, RUNNING and COMPLETED and prints its exempt row; a different id with the
  same name refuses (62880832, 62880830, 628808310), as do the id's array task, the same id with another name, a
  longer or upper-case name, two rows of the pair, the pair beside an unknown live name, and the pair beside a second
  live `eav139_u1c` id. The pin checks now require exactly `62880831:eav139_u1c` and the closed set with `eav139_u1c`.
- Mutants added: the committed pair dropped, its id changed, its name changed, a second pair beside it, and the closed
  set losing `eav139_u1c`. "Exempt by name only (any JobID)", rev 4's, is the mutant for the different-id case.
- Results: 378 checks ALL PASS (test a3cb5edd), and 92 of 92 mutants killed (both receipts run at 16:07Z on 12-08).
  Run against the rev 9 guard, the rev 10 test fails 8 checks: three clearing U-C cases (five checks: pending, running,
  beside an ended row), the twice-row line and the two pin checks. Guard sha256 e83f49f2899652f929834509696bc959ebf3bd6e6504d6a9b4c30feab6101c5a. Window wrapper re-pinned
  to it (its only change; wrapper sha256 8e7d6aa8916b06149215eac225a128487e7cc8433992213fcd7f6a583bf31dc2), harness 71 of
  71 PASS. Staged, not installed: the director gets both shas before either runs.

**Rev 10.1 (2026-12-08): the U-C pair dropped.** sacct shows `62880831|eav139_u1c|COMPLETED` (eav139's defratio submit
connect, `sacct -X -n -P -u josephrb -S now-14days`, 2026-12-08T23:05Z, OUT-asc-1/sacct.txt). Rev 10 was guard sha256
e83f49f2899652f929834509696bc959ebf3bd6e6504d6a9b4c30feab6101c5a.
- **Pins.** `EXEMPT_PAIRS=''`; `EXEMPT_NAMES` is unchanged (it stays the closed vocabulary). The logic is unchanged: the
  closed world is rev 9's again, so any unended row refuses.
- Test cases (rev 10.1): the spent pair now refuses PENDING and RUNNING (printing `sacct unended:` and `sacct exempt
  rows: 0`) and clears COMPLETED. Rev 10's exact-pair cases run unchanged on a copy that pins `62880831:eav139_u1c`, so
  the pair logic stays covered. The pin check requires `EXEMPT_PAIRS` empty.
- Mutants: the four that replaced the committed pair (dropped, id changed, name changed, a second pair) no longer apply.
  Two are added: the committed list keeping the spent U-C pair, and keeping its name with another id. The other four
  list mutants now start from the empty list.
- Results: 385 checks ALL PASS, and 90 of 90 mutants killed (receipts below). Run against the rev 10 guard, the rev 10.1
  test fails 6 checks: the pin check, the two unended spent-pair cases (exit 0), their two printed lines, and the
  COMPLETED case's exempt-rows line. Guard sha256 a7a39e69fdc38e8fa8a75724e90ace0b5ad5659e7f681328659484e8f13e6621.
  Window wrapper re-pinned to it (its only change; wrapper sha256
  fce0a4306c78588a8fe09d7446c4b1a5a5dac66a9b437656ac0f68dbf679b87c), harness 71 of 71 PASS. Staged, not installed: the
  director gets both shas before either runs.

## Rev 11

**Rev 11 (2026-12-09): parallel windows.** The director decided on 2026-12-09, at Joseph's request, that NERSC connects
may run in parallel while keeping the blinding guarantee. This replaces his decision (a) from earlier that day ("no
guard change"). His three points:
1. More than one window may be held at once if each package's own fence is CLEAR, meaning its read set is disjoint
   from the 36 protected paths.
2. A job submitted under a CLEAR fence and a released window does not refuse other windows. Any other unended job
   still refuses (closed world).
3. The atime audit stays and covers every window that overlaps in time. Any protected atime move STOPs all of them.

cov2d added four conditions, and the director approved them:
- (A) Exemption comes from records.
- (B) The audit counts running jobs.
- (C) Attribution is the only loss.
- (D) Reservations are SUMMED across held windows rather than accepted. This is the director's choice, because the CPU
  allocation is tight.
He also approved a fence gate on ssh multiplexing.

What changed, file by file (final). All on 2026-12-09: the codex-school read of r1 returned REVISE; the probes of the r2
delta read found five more defects; the r3 delta read returned REVISE on read-error handling, OUTFILE races, TERM
after HELD and the ssh gate. Two reads of r4 followed. The codex-school read was cut off before its report, but its
probes found one BLOCKER: a registry replaced by a directory reads as empty to awk (rc 0), so the sum under-counted
and a window was HELD. The agy (gemini-4-hydrogen-high) read returned REVISE with MAJORs and MINORs, mostly in the ssh
gate. By the director's ruling r4 was the last read: every finding is fixed in this final or kept fail-closed with a
reason (DISPOSITIONS-rev11.md), and the BLOCKER's reproduction is harness case R13m, which must STOP, with a
killed mutant:
- **`cov2d_condb_guard.sh`** (guard-main, run over ssh):
  - A second positional argument, `REG`, carries the registry's pairs. It follows `EXEMPT_PAIRS`' grammar. No id may
    repeat across the two lists. Names may repeat in `REG`, because two windows' jobs can share a name, but never
    within `EXEMPT_PAIRS`. Registry names are not held to `EXEMPT_NAMES`, since the registry is their provenance.
    `EXEMPT_PAIRS` stays `''`.
  - Each `REG` pair must match exactly one sacct row. A registered job with no row in the 14-day range refuses.
  - After the sacct verdict, the guard reads the balances: `iris` (m3246, m3246_g; the smaller of the user and project
    remainders), `showquota` (pscratch free) and `cfsquota m3246` (free, quota). Each row is held to its exact field
    count. It prints one line, `resource cpu=… gpu=… pscratch_gib=… cfs_gib=… cfs_quota_gib=…`. Any failure or
    unparsable value refuses.
- **`cov2d-window-guard.sh TOKEN LANE OUTFILE CAP_UTC 'cpu=N gpu=N pscratch=N cfs=N' FENCE_OUT`** (the window wrapper,
  laptop side):
  - All six arguments are required. FENCE_OUT is the package's fence output: a regular file with exactly one `RESULT:`
    line, and that line is `RESULT: CLEAR`. The check and the sha256 read one private copy, and that sha goes into the
    block.
  - OUTFILE and FENCE_OUT are absolute paths of `[A-Za-z0-9._/@+-]` with no `.` or `..` component (a symlinked
    directory before `..` would mislead the state-dir check). OUTFILE must not exist (not even as a dangling symlink)
    and must not be inside `~/.cov2d`. OUTFILE is then named by its directory's physical path, so a symlinked parent
    swapped later cannot move it (final).
  - OUTFILE is created as a temp file in its directory, opened once, and hard-linked to its name, which fails if
    anything (a FIFO or symlink too) appeared there. Every write goes through that one open file. Before it is read
    back, the name must still be that file (same inode), or no ack. It is read back once, through a second descriptor
    opened on the same file, never by name (final). A signal between the link and the temp name's removal removes the
    temp name; the watchdog's sleep ends with the watchdog.
  - Tokens are single-use: a token that appears anywhere in the ledger refuses, even after its release. A ledger that
    cannot be read refuses; it is not taken as "token absent".
  - The ledger and the registry must each be absent or a regular file that is not a symlink: at the token check (exit
    2), before the guard runs and again at the sum (exit 3). awk reads a directory as empty with status 0, so a
    directory would otherwise under-count (the r4 BLOCKER, final). A TERMINAL row must be exactly
    `<utc> TERMINAL - <id>:<name>`; any other TERMINAL row refuses rather than marking a job terminal (final).
  - `~/.cov2d/window.lock` holds one 6-line block per window: `token=`, `lane=`, `issued_utc=`, `launch_by_utc=`,
    `reserve=`, `fence=`. Blocks are separated by a blank line.
  - Until the window is HELD, the block's first line is `token=PENDING-<TOKEN>-<pid>`. No launcher's
    `grep -qx "token=$TOKEN"` and no release can use it. `backup.py` defers on the file either way. A wrapper's
    cleanup removes only its own PENDING block.
  - The lock is rewritten whole (temp file, then rename) under the mutex directory `~/.cov2d/window.mutex`. The mutex
    holds an owner file with the owner's pid, and only that owner removes it. A held mutex is waited on for 30 s and is
    never broken. A KILLed wrapper can leave a stale mutex; every later ack then refuses until cov2d clears it by hand,
    after checking that the pid in the owner file is dead.
  - The lock is deleted only when its last block goes. A token already present (HELD or PENDING) refuses, and so does a
    malformed lock, including a rev 10 4-line block or an r1 5-line one.
  - The guard gets the registry pairs registered in the last 14 days and not yet TERMINAL in the ledger.
  - On CLEAR, under the mutex, the wrapper sums: every other block's reserve (PENDING ones included), plus one reserve
    per registering token while any of its jobs is not known terminal, plus this reserve. The registry and the ledger's
    TERMINAL rows are read afresh under the mutex, so a job registered while this wrapper's guard ran (not passed to it)
    still counts. A read error or a malformed row refuses: an unread registry would under-count. The window is HELD only
    if every remainder is at or above its floor, compared exactly (to 1e-6, for binary rounding only): cpu 20 node-h,
    gpu 0, pscratch 50 GiB, cfs 5% of quota.
  - A STATUS-ONLY window (reserve `cpu=0 gpu=0 pscratch=0 cfs=0`: a fenced launcher that runs only sacct/squeue, with
    no file reads and no submits) uses nothing, so the floors do not refuse it (final; director 2026-12-09, from Joseph,
    so that every submit can be checked at its expected start plus about 10 min). It still needs a CLEAR fence, and it
    is still refused beside any unended job that is not registered (closed world). Harness case R13v.
  - Every lock change (OPEN, HELD, DROPPED) and every registry job first seen terminal (TERMINAL, under the mutex) is
    appended to `~/.cov2d/window-ledger.tsv`. The TERMINAL check refuses on a ledger read error rather than appending a
    duplicate row (final). A failed OPEN or HELD append refuses, so no window is held that the
    ledger does not show.
  - From the HELD write to `exit 0`, INT, TERM and HUP are ignored, so no signal can leave a HELD block behind a non-0
    exit. Before that point a signal removes this wrapper's own PENDING block.
- **`cov2d-window-release.sh TOKEN [--register 'ID:NAME …' --fence FENCE_OUT --out COMMIT:PATH]`**:
  - Releases TOKEN's HELD block. A PENDING block is never released here.
  - With `--register`, the evidence checks run before the mutex. They refuse unless:
    - the fence output is a regular file with one `RESULT: CLEAR` line, and its sha256 is the block's `fence=`;
    - the commit is on a remote-tracking ref after a fetch, and PATH is `[A-Za-z0-9._/@+-]+`;
    - `COMMIT:PATH` is a blob with one line naming both the id and the name as whole words, for every pair;
    - no id is already registered or repeated (names may repeat); a registry that cannot be read, or that is not a
      regular file (a directory or a symlink, final), refuses, before the mutex and again under it.
  - Under the mutex, with signals ignored, in this order: ledger REGISTER rows, the registry rows
    (`~/.cov2d/fenced-jobs.tsv`, 0600, 8 fields: id, name, token, fence sha256, COMMIT:PATH, reserve, registered_utc,
    fence path), the lock rewrite, then ledger RELEASE. The registry comes before the lock (r4), so a job's reserve is
    never in neither. A failed registry append keeps the block (exit 2). If the lock rewrite fails after the registry
    rows are written, exit 5: release again without `--register`.
- **`cov2d_overlap_set.py LEDGER T0 T1`**: prints every window (OPEN to RELEASE/DROPPED) and fenced job alive between
  two audit listings. A job counts from its token's OPEN, since it may have been submitted any time in that window,
  until its TERMINAL. No end means still alive. The tool fails closed on a malformed or out-of-order ledger, a REGISTER
  outside its token's open window, or one id under two tokens. A retried release's repeated REGISTER line is kept once.
- **The audit (condition B):** `cov2d_protected_listing.py` rev 2 (stat-only, under its own GO), compared with the
  previous listing. On any protected atime move, cov2d STOPs every item the overlap tool prints, by hand: it messages
  each lane and the director and gives no new ack until the director rules. Cadence: one listing before the first
  concurrent pair, at least daily while concurrent work runs, and one at each quiet point.
- **`cov2d_ssh_gate.py FILE…`**: a fence gate, because `~/.ssh/config` multiplexes saul/perlmutter/login with
  ControlMaster auto. Every ssh, scp or rsync a launcher runs must use no control socket.
  - The check is per command segment. A tool's segment runs to the first unquoted `;`, `&`, `|` or backtick, or the `)`
    that closes the group it is in, at its own nesting depth: a `( )` or `$( )` after the tool is part of the segment
    (final: a cut at `$(` hid the options after it). Backslash escapes are skipped, and `>|` is a redirect, not a pipe.
    Words that do not split (unbalanced quotes) are unsafe; the r4 "close the quote" reading is gone (final).
  - For ssh it reads the options before the host and those between the host and the command: OpenSSH parses options
    after the destination too. Options after the host can make a connection unsafe but never safe. `--` ends the
    options, as in OpenSSH (final). Redirections (`<<<`, `>|`, `2>&1`, …) are skipped with their word. For scp it reads
    every word, and `-S` must name an ssh (final: it is the program scp runs).
  - rsync's remote shell is the value of its LAST `-e`/`--rsh`, read from its own words; `-ae` clusters are read, and a
    cluster where a value-taking option (`B f T M @`) comes before the `e` is unsafe (final).
  - A tool is found by any path (`/usr/bin/ssh`, `/bin/ssh`, `$HOME/bin/ssh`), as `\ssh`, and as a quoted command name
    (`"ssh" host`, `"/a b/ssh" host`), also after `exec`, `command`, `nohup`, `time`, `env` or `nice` (final).
  - An `-o` value must be `KEY=VALUE` or `KEY VALUE` (a key may hold digits, `PKCS11Provider`); anything else (`$'…'`)
    is unsafe.
  - Every ControlPath given must be `none` (ssh takes the first `-o` value but the last `-S`, so any mix is unsafe), or
    none is given and every `-F` is `/dev/null`. `-J`, `-o ProxyJump=` and `-o ProxyCommand=` other than `none` are
    unsafe: the jump connection is a second ssh that does not get these options.
  - Bindings are tracked: quoted ones (`SSH="ssh …"`), bindings to bindings (`SSH2="$SSH -o …"`), and only outside
    quoted text. Every use is checked as the binding's words followed by the words after the use, so
    `"$SSH" -S /tmp/x host` is unsafe even when `SSH` alone is safe. An array gives its full words only as
    `"${SSH[@]}"`; `$SSH`, `${SSH[0]}` and every other form give the tool alone. rsync `-e`/`--rsh` accepts a string
    binding plus its own further options, judged together. Final: `NAME= ssh host` runs ssh (an empty assignment for
    one command), so it is checked, not taken as a binding; `NAME=("ssh" …)` and a quoted path with spaces are
    bindings; `${SSH2}` and `${SSH_HOST}` are not uses of `SSH`; quotes inside a quoted `$( )` are tracked, so a `)` in
    `')'` does not end it.
  - Kept fail-closed on purpose (STOP; the fence reads these by hand): a remote command quoted over several lines, a
    bound variable used as a plain argument or inside the remote command, a later array element as the command, an ssh
    line in a heredoc body, a re-binding that keeps an earlier unsafe value, an escaped quote inside a quoted binding.
  - Stated limits: eval'd strings, sourced files and functions defined elsewhere are not seen, so the fence reads those
    by hand. A ProxyJump set in an ssh config file is not seen (the real `~/.ssh/config` sets one only for `nid*`
    hosts). The gate judges each connection; it does not count them, since "one connect per launcher" is the fence's
    own rule.

What rev 11 gives up (condition C): under the closed world, cov2d's own snapshots and fences never overlapped any
foreign job. Rev 11 relies on fence correctness plus after-the-fact atime detection. atime detects plain reads only. An
O_NOATIME read of a protected pscratch file is invisible, as it already was, so the loss is attribution in the failure
case, which is a STOP anyway.

Compatibility:
- tier3's committed IBUCOV-F run2 list and remove launchers (`ibucovf_run2_list.sh`, `ibucovf_run2_remove.sh`) require
  a single `launch_by_utc` in the lock. They refuse while any other window is held (fail closed), so they run alone.
- Every other committed launcher reads the lock only with `grep -qx "token=$TOKEN"`.

Concurrency limits of the per-connect resource gates (iris half-balance, lfs headroom, eav139's quota) remain in each
lane. The wrapper's sum is the cross-window check.

**Post-campaign cases (R14, 2026-12-09).** The final campaign ran 169 wrapper and release mutants and killed 159. It
declared 12, with reasons. guard-main's one r4 survivor ("uniqueness not shared across lists") is killed; its full run
is 122 of 123, and that 123rd is the same mutant. The 10 survivors are each killed by a case appended at the END of
`wl-harness-r11.sh` (R14a to R14j).
- R14a: the same token while its block is HELD and the ledger is missing.
- R14b/c: a 7-line block refuses, with a 6-line control. The survivor named "5-line block" in fact admitted 7 or more
  lines.
- R14d: text before the reserve grammar.
- R14e/f: a registry reserve off the grammar, and a duplicate registry id. Both must refuse BEFORE the guard runs:
  the sum re-checks the registry, so losing the first check shows only as the guard having run.
- R14g/h/i: release with an unpushed commit, with a tree as the OUT, and with a repeated `--register` id.
- R14j: two resource lines must refuse before the sum, so no TERMINAL row is written.

Every check before them is unchanged, so a mutant killed in the campaign stays killed. The survivors alone were rerun
through the same driver (`MUT_ONLY=survivors-final.txt`): 10 of 10 killed. The unmutated harness passes: fast 330 of
330, full 400 of 400 (`baseline-post.txt`).

**The STATUS-ONLY launcher (`status/cov2d_status.sh`).**
- **Usage:** `cov2d_status.sh TOKEN OUTDIR JOBIDS [--qos]`.
- **Window:** it runs only inside a HELD window whose block reserves `cpu=0 gpu=0 pscratch=0 cfs=0`. The wrapper
  holds such a window beside running registered jobs even when their reserves leave a balance below its floor
  (harness case R13v). It still refuses beside any unregistered job.
- **The connect:** one `/usr/bin/ssh -o ControlPath=none` connect runs a fixed remote script.
  - `sacct -X -P -j` on the given ids.
  - `squeue --me`, and `squeue --start --me`.
  - With `--qos`, `sacctmgr -P show qos`.
  - No file reads and no CFS. There is a local wall, and each rc is gated.
- **Results:**
  - test: ALL PASS (89).
  - `fence_status.py`: CLEAR, and 15 of 15 plants tripped.
  - mutants: 31 of 31 killed, 2 declared.
  - The test's orphan check follows the hang stub's own pid. It used to be a system-wide `pgrep`, which other lanes'
    `sleep 30` tripped.

## Rev 11.1

**Rev 11.1 (2026-12-09): registry ids are also listed by `sacct -j`.** The director ruled it after the pilot-c smoke
incident. The smoke window released at 2026-12-09T19:49:57Z with `62927881:enspilotcs_main 62927882:enspilotcs_repeat`
registered. The repeat job waits on `afterany` and has no EligibleTime, so the guard's window listing (`sacct -S -E`) has
no row for it. Rev 11 printed `no row for registry pair 62927882:enspilotcs_repeat` and refused every window, the
zero-reserve status window included (19:50:12Z and 20:04:14Z, login nodes).

- **The change (guard only, plus the wrapper's guard-sha pin):** when registry pairs are passed, the guard runs a second
  read-only query, `sacct -X -n -P -j <the registry ids> -o JobID,JobName,State`, with no `-S/-E` (Slurm's `-j`
  default range). Its rows are merged only for JobIDs that have no row in the window listing, traced as
  `sacct from -j: <row>`, and classified exactly as window rows: an exact pair is exempt, any other unended row
  refuses, a malformed row refuses. A failing `-j` query refuses. Without registry pairs no `-j` query runs.
- **Unchanged:** the closed world, and the wrapper's rule of exactly one `sacct exempt:` row per passed pair. A pair
  with no row in EITHER query still prints `no row for registry pair ...` and refuses; it is never read as non-terminal.
- **Tests.** `test_cov2d_condb_guard.sh` adds the `r111_` cases, with the incident's ids and rows: the window listing
  without the pending repeat and `-j` listing it PENDING CLEARs, with one exempt row per pair; a pair absent from
  both queries refuses; `-j` rows with another name, an unregistered live job, a malformed row and a failing `-j` all
  refuse; a JobID in both listings is counted once; no `-j` call without a registry. Run against rev 11's guard, the
  incident case refuses (exit 3) as it did at 19:50Z. `wl-harness-r11.sh` adds R15, which runs the REAL guard under
  scheduler shims inside the wrapper: the pending job listed only by `-j` acks and its 18000 gpu reserve is counted
  (a further 500 does not fit), and an id absent from both queries refuses.
- **Mutants.** Eight new mutants in `mutate_cov2d_condb_guard.py`, one per new behaviour, plus the existing
  "a pair with no sacct row passes": see `mutants-r111.txt`.
- **The delta read** (`reads/rev111/`): codex-school gpt-6.2-sol on commit 459f6657, verdict CHANGES NEEDED. The
  readers the director named were unavailable (Copilot: no premium model; codex-school2: weekly limit). Dispositions:
  - **Fixed (D1, A1, A2):** a JobID in both listings whose `-j` row differs from its window row was dropped unseen,
    so a window `COMPLETED` beside a `-j` `PENDING` cleared and released the job's reserve. Such a row now refuses
    (`sacct differs between the two queries: <window row> / <-j row>`); a retry settles a state change between the
    two queries. `r111_state_differs` exits 0 on 459f6657's guard and 3 now.
  - **Tests added (C1-C3):** `r111_state_differs`, `r111_name_differs`, `r111_j_malformed_pairs_present` and
    `r111_j_extra_name_pair_present` refuse for the named reason while the window already supplies every pair. A new
    mutant drops the disagreement refusal.
  - **Pre-existing, unchanged (A3, A4, D2):** a duplicate row refuses (fail-closed); an exempt row's state is not
    validated and the JobID pattern admits `8_`; a CRLF row keeps a reserve counted (fail-closed). Each behaves the
    same for window rows in rev 11; sacct emits neither duplicates without `-D` nor CRLF.
    <!-- absence-ok: describes the guard's code paths and sacct's output format, not a missing result -->
  - **Cosmetic, unchanged (A5):** the trace line `rows from the -j query only: 0` also prints without a registry.

## Rev 12 (2026-12-11): job-array task rows

**Why.** Rev 11.1 matched a registered pair `ID:NAME` only on an exact JobID. A Slurm job array reports one sacct
row per task (`62992538_0` .. `62992538_10`), so the status window at 03:43:25Z on 2026-12-11 was REFUSED for
the arrays-a jobs (incident reported to the director first; the director approved this design before it was built).

**Change** (`r12/guard-r12.diff`). A registry pair now also claims the rows `ID_<task>` and `ID_[<range>]`
(the id anchored at column 1, the suffix anchored to digits or a bracketed range) when the name matches. Such a
row is counted as a `member:` of its pair. Window exemptions (`k <= ne`) still match only the exact JobID. A
pair's END state is COMPLETED only when every member row is terminal and COMPLETED; any unended member keeps it live,
and any other terminal state is reported. A row appearing twice refuses, as before. The wrapper
(`r12/wrapper-r12.diff`) changes only its `GUARD_SHA` line.

| file | sha256 |
|---|---|
| `cov2d_condb_guard.sh` (= `guard-main.sh`, a link) | ff39c2675f7c0cb8b27b01839c46493cf056dcbba564a0a404085d4678c7ee4b |
| `cov2d-window-guard.sh` | 928ca0864d97102c9ec3d35184f67e16b52f31c0a151cadf9f207d492c9ee157 |
| `test_cov2d_condb_guard.sh` | 848a35f5a0de516c921dc3d625673c8164f441f6c695a2ff327725452ca5353a |
| `mutate_cov2d_condb_guard.py` | 31f5b3a41913510c2e61349216090443570076274c9122dfab096f9a430c78ec |
| `run_mutants_r12.py` (full set) | e8ab43f9c49726e582b89a19c5003ff593618b6f65df9de989484025adb20a49 |
| `run_mutants_r12_targeted.py` | d3891e2de39b4bba9636b4ebdf3bf700b0cedb4c6091ba3ca8536163fd8fad20 |
| `test_wrapper_parse_r12.sh` | d577422a81f1d38adddbf353f56a14c8d840c5e2caf2a3ce8fb4397c4353bf94 |

Installed on the laptop 2026-12-11T04:41:43Z (the installed file's mtime), after the director's approval. The first
window on it (ACK-COV2D-STATUS-20261211T044153Z) read the arrays-a pairs correctly.

**Evidence** (`r12/`):
- `test_cov2d_condb_guard-at-r12.txt`: 554 ok, ALL PASS, at this commit. The same suite gives 29 FAIL on the rev
  11.1 guard.
- `test_wrapper_parse_r12-at-r12.txt`: ALL PASS. The wrapper's own pair-count and ENDED lines, extracted verbatim,
  read the rev 12 output correctly.
- `mutants-r12-targeted.out.txt`: 32 of 32 KILLED, and 1 EQUIVALENT excluded with its reason printed.
- `mutants-r12-full.out.txt`: the full set, committed UNCHANGED: `total 145 killed 144`, `rc=1`. It ran
  06:57:39Z to before 08:13Z at nice 19, one process; the input shas still matched `shas-at-full-run.txt` at the end.
  10 mutants are SKIPPED as designed (3 dead at rev 11.1, 7 superseded by their `r12 retarget:` entries).
  - **The one SURVIVED line is the documented EQUIVALENT mutant** `r12: the id prefix unanchored`
    (`index(j, id "_") == 1` → `>= 1`). The targeted receipt prints the reason: "an ID_ match at p >= 2 leaves its
    '_' inside the anchored suffix, which then fails". The full runner lacks the targeted runner's exclusion. The
    real risk, a missing prefix check, is killed by the mutant `r12 REQUIRED: the id match unanchored (any row
    containing the id)` and by the test `r12_same_length_other_id` (row `62992539_5` against pair
    `62992538:ensarra_main_uni`).
  - The director ruled on 2026-12-11: commit this receipt unchanged, no re-run; add the exclusion to
    `run_mutants_r12.py` only at the guard's next revision.
