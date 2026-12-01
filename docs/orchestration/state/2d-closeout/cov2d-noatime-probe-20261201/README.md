# cov2d O_NOATIME probe (2026-12-01)

On 2026-12-01 an `O_RDONLY|O_NOATIME|O_NOFOLLOW` read from a saul login node moved the atime of a cov2d-protected CFS
file (`../cov2d-condb-guard-20261128/INCIDENT-20261201-CV-ATIME.md`). The director froze every read of the 36
protected paths and gave cov2d this diagnostic. Bindings that read protected paths cite this probe's table.

The probe never touches a protected path. Every file it reads is one it created minutes earlier, from the login node,
under three roots that must not exist beforehand:

- `/global/cfs/cdirs/m3246/josephrb/cov2d-noatime-probe-20261201`
- `/pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201`
- `/pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201`, the destination for `ibucov_f_remote.py`'s copies.
  Its `NS_PREFIX` is `/pscratch/sd/j/josephrb/ibucov-f-`.

None of the three is equal to, under or above any of the 36 `cov2d_protected_paths`.

## What it measures

The table covers node type (login, DTN, compute) × filesystem (CFS, pscratch) × code path. For each pair of node type
and filesystem there are four 4 MiB random files. Setup sets each file's atime back to 2026-10-01T00:00:00Z, which is
older than its mtime and more than 24 h old, so relatime cannot hide an update. Each file is read once, by one path:

| file | code path | interpreter (as in production) |
|---|---|---|
| `ctrl.bin` | plain `O_RDONLY`, the positive control: it must move the atime, or a pass on that pair proves nothing | `/usr/bin/python3` |
| `own.bin` | `noatime_probe.py read-own`: `O_RDONLY\|O_NOATIME\|O_NOFOLLOW` | `/usr/bin/python3` |
| `ibucovf.bin` | `ibucov_f_remote.py` (sha256 38eb4099…, IBUCOV-F M ac6d6257) `stage`, its own bytes on stdin, as `ibucov_f_connect.sh:116-118` runs it | `/usr/bin/python3` (3.6 on DTN) |
| `ibuchi.bin` | `eavail139_patch.read_noatime` (sha256 9a502665…, ibu-chi's commit eadd05eb), as ibu-chi's invocation of 2026-12-01 runs it | root_6_28's python (3.7+ and numpy) |
| `big.bin` (login × CFS only) | 2 GiB, atime = mtime = 2026-10-23T15:52:50.214610703Z (the real CV's size band and age), read by `ibucov_f_remote.py stage` | `/usr/bin/python3` |

Each row records:
- the lstat before the read and immediately after it;
- an lstat 30 s later;
- a final lstat from the login node after every node has run (the sweep, for cross-client visibility);
- the open's errno;
- the reader's uid against the file's owner;
- `findmnt -T` for each root.

## Verdicts (`table.tsv`)

- **SAFE**: no lstat moved at any observation, and the pair's positive control moved at every observation: immediately,
  30 s later on the reader, and in the login sweep (control **DETECTED-ALL**). The read itself was whole and correct:
  its bytes and sha256 match setup, and its before-atime matches the pre stat.
- **UNSAFE**: any lstat moved, or the helper reported a moved atime.
- **REFUSED**: the open failed (an errno, such as EPERM for a non-owner), or the helper refused for another reason.
  The production code refuses there too, so the pair can't be used, but nothing was read.
- **INCONCLUSIVE**: nothing moved, but the control didn't move at every observation (**PARTIAL** or
  **NOT-DETECTED**), so this pair can't show an update everywhere it is looked for.
- **NOT-RUN**: the interpreter isn't on that node.
- **INVALID**: a record is missing, duplicated or malformed; a step failed; the measured wait was under 25 s;
  findmnt failed; or a file's owner, link count, size or before-read atime isn't what setup made. A node-wide or
  pair-wide INVALID is one row with path `*`.

The table has size and age columns. A SAFE holds only for the band measured, and only for these observers in this
window: one node of each class, attribute caching as these clients saw it. It doesn't stand in for storage-operator
guarantees.

**The probe must reproduce the incident.** The incident's read was `ibucov_f_remote.py stage`, on a login node, of a
CFS file. If login × CFS × `ibucov_f_remote.stage` comes out SAFE, the probe is not faithful to that read. Every SAFE
in the table then stays unproven until the difference is found. The obvious candidates are size (the real CV is
2.1 GB) and age (its atime was 39 days old).

## Running it

`noatime-probe-connect.sh <new-out-dir> <code-dir>` does everything, one ssh session per step. `<code-dir>` holds
the six files at the pins inside the script. The steps are:

1. guard rev 5 from origin/main, which must print CLEAR;
2. deploy and re-hash remotely;
3. setup on the login node (every file on CFS and pscratch is created from the login node);
4. the login probe;
5. the DTN probe (dtn01);
6. `sbatch` the compute probe: job `cov2dprobe`, m3246 CPU, debug, 1 node, 5 min, cap 0.083 node-h. The job writes
   nothing to CFS;
7. wait for it to be terminal, using sacct in one session, at most 40 min;
8. fetch its stdout;
9. the login sweep;
10. the guard again;
11. cleanup from the login node, by exact name only. Anything unexpected is left in place and reported as LEFT.

The driver then classifies the results locally. It writes `table.tsv` only if the job is COMPLETED 0:0, both guards
are CLEAR, cleanup left nothing and the classify succeeded. Otherwise the table is renamed `table-NOT-BINDING.tsv`
and the driver exits 8. A refusal after setup, while no job is live, still runs cleanup. The probe reads no protected
path, so the compute job needs no guard family.

## Tests (no NERSC contact)

- `harness.sh` runs `harness-inner.sh` in throwaway containers with tmpfs at `/pscratch` and `/global`, and big.bin
  at 8 MiB. Receipt: `harness.txt`, 52 checks plus 16 under Python 3.6. The cases are:
  - real code giving SAFE on both filesystems, the big-file row included;
  - mutants that drop O_NOATIME from each of the three code paths, giving UNSAFE;
  - a non-owner reader: the node is INVALID, remote.py refuses with `PermissionError [Errno 1]`, and read_noatime
    exits rc 3;
  - nine doctored-receipt negatives;
  - setup refusing an existing root;
  - read refusing paths off the closed list, non-canonical spellings and a symlinked probe file;
  - cleanup following no symlink and reporting what it leaves.
- `e2e-stub.sh` runs the whole driver against one container, using stub `ssh`, `sbatch` and `sacct` (the job's exit
  code reaches sacct), and asserts that nothing is left. Receipt: `e2e-stub-run.txt`.
- `reads/codex-1-20261201/` holds an independent codex-school read of the first version and the dispositions of its
  14 findings.

## Run of 2026-12-01 and the director's ruling

The run is in `run-20261201/`, committed before it was read at fc721751, with `run-20261201-console.txt`.

- Job 62360949 cov2dprobe: COMPLETED 0:0, 35 s.
- Guards CLEAR before and after. Cleanup left nothing. Driver rc 0, gates 1.
- The probe did **not** reproduce the incident.

**CFS: every pair is INVALID.** On CFS (`/global/cfs gpfs rw,nosuid,nodev,relatime`), the atime that setup set on
the creation fd did not persist past the writer's close. Setup's own lstat showed 2026-10-01. Each reader, about 10 s
later, saw the atime at roughly the moment setup set it. big.bin kept its 2026-10-23 mtime, but its atime read
13:10:33Z. With atime newer than mtime and under 24 h old, relatime suppresses any update. Even the plain control did
not move, and the classifier refused the pairs.

**pscratch (Lustre): SAFE** for own-open, read_noatime and remote.py's stage on login, DTN and compute. The control
moved at every observer on every node. The one exception is remote.py on the DTN, which REFUSED: the DTN mounts
pscratch at `/global/pscratch`, so realpath of the `/pscratch/...` namespace differs from the path (remote.py :58-59).
That is a production defect, and tier3-design owns it.

**Interpreters.** login and compute use `/usr/bin/python3` 3.6.15. On the DTN `/usr/bin/python3` is 3.9.25.
read_noatime ran under root_6_28's python 3.11.14 on all three.

`carryover-18fc0dfb.txt` compares remote.py 38eb4099 (probed) with tier3-design's 18fc0dfb (commit 82bf138e). Their
`def flags()` is identical, and so are CHUNK and the source open, read and close. 18fc0dfb takes the source lstat
before it closes the destination fd.

The director's ruling (2026-12-01), quoted:

> 1. **pscratch: the SAFE rows bind**, for own-open, ibucov_f_remote.stage and read_noatime on login, DTN and
>    compute, with these limits:
>    - Each pair carries its own positive control that moved at every observer. The reproduction rule was written
>      for a SAFE on login × CFS, and an INVALID doesn't trigger it.
>    - The SAFE holds for the 4 MiB, fresh-inode band only, until rev 3 extends it. In rev 3, add **one 2 GiB
>      pscratch file** with atime and mtime both 39 days back, read by read_noatime and by remote.py on compute and
>      login. EAVAIL139's pscratch inputs are up to 170 GB.
>    - The production tools keep their own in-run atime checks either way.
>    - Your suspension for **pscratch** protected reads lifts once rev 3's large-file rows are SAFE. The bindings
>      will cite this table.
> 2. **CFS: undecided.** The freeze and your suspension stand.
> 3. **GO to build rev 3** with (a), (b) and (c):
>    - (a) set the atime by path after close, with a 20 s wait and a fresh lstat from the reader node, otherwise
>      INVALID-FIXTURE;
>    - (b) one sacrificial, genuinely old, unprotected CFS file owned by josephrb, in none of the 213 atime files and
>      under no protected path. Pick it by command, send me the path, size, atime, mtime and the command that chose
>      it, before anything reads it;
>    - (c) the reproduction gate in code.
>
>    Script, harness and shas to me first, as before.
> 4. Your three findings for other lanes are right. tier3-design handles the DTN realpath (/global/pscratch) in its
>    re-stage revision, and the Python 3.9.25 on the DTN goes in the table header.
> 5. Open the PR for the probe and this run's receipts now, with this ruling quoted in its README. It's evidence
>    either way.

## Rev 3 (the director's GO of 2026-12-01)

Rev 3 answers run 1's CFS failure and the ruling's additions.

**(a) Times set by path, after close.** Setup closes each file, sets its times by path, waits 20 s, and only then
prints its SETUP rows from a fresh lstat. A pair whose setup row or reader `pre` lstat doesn't show the set atime is
**INVALID-FIXTURE**: the fixture failed, and the reader isn't tested.

**Large, aged files.** Each of these is 2 GiB, with atime = mtime = 2026-10-23T15:52:50.214610703Z (the CV's
pre-incident atime):
- `bigr.bin` on CFS login and on pscratch login and compute, read by remote.py's stage;
- `bigi.bin` on pscratch login and compute, read by read_noatime.

**(b) The approved sacrificial CFS files.** The director approved both on 2026-12-01. `select-sac.sh` (sha256
159958e7…, login33 13:20:51Z, 177 candidates) chose them. They are archival P3F PET outputs, equal to, under and above
no protected path, and named in no atime file. The probe never writes or cleans them:

| | path (under `/global/cfs/cdirs/m3246/josephrb/mnv-p3f-pet-fullevent-final/`) | size | atime | mtime | read by |
|---|---|---|---|---|---|
| file 1 | `runEventLoopOmniFold_P3F_PET_FE_BeamAngleX_0_1B.root` | 2483649794 | 1787026142579282557 (2026-08-18T04:09:02Z) | 1787026095455614908 | remote.py's stage, placeholder digest: it reads to EOF, then refuses |
| file 2 | `runEventLoopOmniFold_P3F_PET_FE_BeamAngleX_1_1B.root` | 2483671697 | 1787026451400980566 (2026-08-18T04:14:11Z) | 1787026401860719056 | plain O_RDONLY: the same-run control, read immediately before file 1 |

**(c) The reproduction gate, in code.** classify writes `repro.txt`, and the driver writes `table.tsv` only when it
says `REPRO UNSAFE` or `REPRO SAFE`:
- **UNSAFE**: file 2 moved at every observation, and so did file 1. The incident is reproduced on login × CFS ×
  remote.py.
- **SAFE**: file 2 moved at every observation and file 1 didn't. login × CFS × remote.py is SAFE for the 2.3 GiB
  band, and the incident needs another explanation.
- **NOT-BINDING**: file 2 didn't move at every observation, so file 1 decides nothing.
- **INVALID-FIXTURE**: a SAC lstat isn't the approved one, or setup's times didn't hold.
- **INVALID**: remote.py didn't read file 1 to EOF.

**The CV at the incident, for comparison.** This is the 11:34Z IBUCOV-F purge `stat.tsv` (sha256 7e3f93a6…), taken
14 minutes before the stage:
- kind file, size 2144008221, ino 6874571285;
- mtime 1779094334000000000 (2026-05-18), atime 1792770770214610703 (2026-10-23).

Its atime was older than 24 h, so relatime would update it on a plain read, the same condition as both SAC files.
Not recorded anywhere: its owner uid, link count, mode, and the reader's euid at the open. remote.py's `stat` prints
only kind, size, mtime, atime and ino. Its owner is presumably josephrb, since no EPERM was raised, but that is
inferred, not recorded.

**Tests.**
- `harness.txt`: 64 checks plus 22 under py3.6, all PASS. They cover the SAC reads refused off their one path, the
  same-run control DETECTED-ALL, `REPRO SAFE` on tmpfs, and five repro-gate negatives: file 1 moved → UNSAFE; control
  unmoved → NOT-BINDING; SAC lstat changed → INVALID-FIXTURE; set atime not held → INVALID-FIXTURE; remote.py not
  read to EOF → INVALID. They also show cleanup leaving the SAC files alone.
- `e2e-stub-run.txt`: driver rc 0, `REPRO SAFE`, gates 1, both SAC stand-ins still present, nothing else left.

## Rev 3 run of 2026-12-01 (`run-20261201b/`) and the director's rulings

The run was committed before reading at 7b027124, with `run-20261201b-console.txt` and `carryover-697e3099.txt`.

- Job 62363884 cov2dprobe: COMPLETED 0:0, 49 s.
- Guards CLEAR before and after. Cleanup left nothing.
- The gate returned `REPRO INVALID-FIXTURE`, so the table is `table-NOT-BINDING.tsv` and the driver exit was 8.

The gate's result had two causes:
1. **A classifier defect.** pscratch (Lustre) stores timestamps to whole seconds, so the 2 GiB files' set atime
   1792770770214610703 reads back as 1792770770000000000. The exact-nanosecond fixture check rejected fixtures that
   had held.
2. **GPFS.** Setting atime by path after close also lands at the current time on `/global/cfs`, so no backdated
   CFS fixture can be built. The SAC rows were classified inside the failed cfs/login pair, which kept them from the
   gate.

The raw records, verbatim fields from `node-login.txt` and `sweep.txt`:
- **SAC file 2, plain read (the control).** atime 1787026451400980566 → 1796134246642340539 immediately, at post30
  (login22) and in the sweep (login02).
- **SAC file 1, remote.py 38eb4099's O_NOATIME stage on login22.** atime 1787026142579282557 → 1796134249145569236 at
  post30 and in the sweep. remote.py read it to EOF and refused on the placeholder digest (sha256 75aa3d2b…). Owner
  uid 112498 = the reader, nlink 1, no EPERM.
- **pscratch bigr.bin and bigi.bin on login and compute.** atime 1792770770000000000 unchanged at every observation,
  while each pair's control moved.

`carryover-697e3099.txt` covers tier3-design's newest helper. Its `def flags()` and its source block are byte-identical
to 18fc0dfb's, whose flags matched 38eb4099's.

**SAC files 1 and 2 are spent.** By design, both now carry 2026-12-01 atimes:
- file 1 (`…BeamAngleX_0_1B.root`): 1796134249145569236;
- file 2 (`…BeamAngleX_1_1B.root`): 1796134246642340539.

They must not be chosen again, and a rev 4 `select-sac.sh` excludes them.

The director's rulings (2026-12-01), quoted:

> The asymmetry I'll apply is that **evidence can tighten a rule immediately, but loosening goes only through a
> reviewed classifier.** Rulings:
>
> 1. **Now, from the raw lines:** **login × CFS is banned** for any protected read, by any code path. The SAC pair
>    reproduced the incident: file 2's plain read moved, and file 1 moved under remote.py's O_NOATIME, as owner with
>    nlink 1 and no EPERM. This only tightens, so it doesn't wait for the classifier fix.
> 2. **Classifier fix (i) and (ii): GO**, with code and shas to me first. Re-run on the committed receipts only, no
>    NERSC, with the new repro.txt and table committed beside the NOT-BINDING ones. **The pscratch suspension lifts
>    only when that re-classified table shows the 2 GiB pscratch rows SAFE.** I expect it will, from your raw lines,
>    but loosening goes through the gate.
>    - For (i): accept whole-second truncation only when the filesystem's own control file shows whole-second storage
>      in the same run, not as a blanket tolerance.
> 3. **DTN × CFS and compute × CFS:** still undecided, and they matter. The CV is the only protected CFS path, and
>    IBUCOV-F must read it from somewhere. The 11-28 PTMC DTN copy of the CV left a more-than-24-h atime unchanged,
>    which is suggestive, not measured. So, **after the classifier fix, rev 4:** two more sacrificial pairs from the
>    same select-sac.sh candidate list:
>    - one plain plus one remote.py pair, read **from dtn01**;
>    - one plain plus one read_noatime or remote.py pair, read **in the compute job**;
>    - all josephrb-owned, old, archival, unprotected and in no atime file.
>
>    Send me the four paths before the run, with the same gate logic per node.
> 4. Record in the README that SAC file 1 (BeamAngleX_0_1B) and file 2 now carry 12-01 atimes by design. They're spent
>    as sacrificial files, so select-sac.sh must exclude them in rev 4.

**The classifier fix (rev 3.1).**
- (i) A set atime matches its expected value truncated to whole seconds only when that pair's own `ctrl.bin` shows
  whole-second storage in the same run: its setup mtime and its plain read's new atime both have zero nanoseconds.
  The control row records which applies.
- (ii) The SAC rows are classified on their own records, so a failed created-file fixture no longer hides them.
- Harness: 67 checks plus 22 under py3.6. The new checks cover whole-second storage shown by the control (pass), big
  files truncated while the control shows nanoseconds (INVALID-FIXTURE), and a failed cfs/login fixture beside an
  intact SAC verdict.

## Re-classification (rev 3.1) and the lift

**(a) The gate.** `run-20261201b/reclassify-3.1/repro.txt` reads `REPRO UNSAFE`, and `classify-rc.txt` reads
`classify rc=0`. Both were committed before reading at f82440e27f8d09b49e001d948ff1e3508046c1f3. The classify was 9b6ade86, and the
inputs are byte copies of `run-20261201b/` (`reclassify-3.1/inputs.sha256`).

**(b) The rows that lift the suspension**, verbatim from `reclassify-3.1/table.tsv`, with tabs shown as ` | `:

```
login | pscratch | ibucov_f_remote.stage | /usr/bin/python3 3.6.15 | 2048MiB | atime = mtime = 2026-10-23T15:52:50Z | SAFE | rc 0; STAGED /pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201/login/bigr.bin /pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201/login/pscratch/bigr.bin 83e9417d69a73d70874aba926dd9e15b0309c37; atime pre 1792770770000000000 post30 1792770770000000000 sweep 1792770770000000000
login | pscratch | eavail139_patch.read_noatime | /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python 3.11.14 | 2048MiB | atime = mtime = 2026-10-23T15:52:50Z | SAFE | rc 0; atime_changed False; -; atime pre 1792770770000000000 post30 1792770770000000000 sweep 1792770770000000000
compute | pscratch | ibucov_f_remote.stage | /usr/bin/python3 3.6.15 | 2048MiB | atime = mtime = 2026-10-23T15:52:50Z | SAFE | rc 0; STAGED /pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201/compute/bigr.bin /pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201/compute/pscratch/bigr.bin 5c0f4227a292896254b7d853acf127b79a5; atime pre 1792770770000000000 post30 1792770770000000000 sweep 1792770770000000000
compute | pscratch | eavail139_patch.read_noatime | /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python 3.11.14 | 2048MiB | atime = mtime = 2026-10-23T15:52:50Z | SAFE | rc 0; atime_changed False; -; atime pre 1792770770000000000 post30 1792770770000000000 sweep 1792770770000000000
```

The DTN × pscratch remote.py row stays REFUSED, which is the `/global/pscratch` realpath defect in 38eb4099:

```
dtn | pscratch | ibucov_f_remote.stage | /usr/bin/python3 3.9.25 | 4MiB | atime 2026-10-01, mtime at setup | REFUSED | rc 9; REFUSED: namespace /pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201 is not a real path under /pscratch/sd/j/josephrb/ibucov-f-; atime pre 1790812800000000000 post30 1790812800000000000 sweep 1790812800000000000
```

**(c) The director's ruling of 2026-12-01**, in the director's words:

> The pscratch SUSPENSION is LIFTED: remote.py stage and read_noatime are SAFE on login and compute × pscratch at
> 4 MiB and 2 GiB/39-day, and read_noatime on the DTN at 4 MiB. Bindings cite the commit and row, and every connect
> still needs cov2d's ack. login × CFS stays BANNED for protected reads. DTN and compute × CFS go to rev 4.

## Rev 4: CFS from dtn01 and from a compute job (the director's GO of 2026-12-01)

Login × CFS is banned (rev 3), so rev 4 reads no sacrificial file on login.

**Two new SAC pairs.** They come from the same `select-sac.sh` candidate list. The script now excludes rev 3's spent
pair by path; the re-run was sha256 c86a0928…, on login27 at 14:45:22Z, with 175 candidates and 0 spent files
listed. The director approved these four, all under
`/global/cfs/cdirs/m3246/josephrb/mnv-p3f-pet-fullevent-final/runEventLoopOmniFold_P3F_PET_FE_`. Each is owned by
josephrb, has 1 link, and appears in no atime file at main a482e902:

| node | role | file | size | atime | mtime |
|---|---|---|---|---|---|
| dtn01 | remote.py stage | `BeamAngleY_0_1B.root` | 2483679629 | 1787026761650618766 | 1787026713378964632 |
| dtn01 | plain control | `BeamAngleY_1_1B.root` | 2483656348 | 1787027066793572189 | 1787027018955672650 |
| compute | remote.py stage | `Muon_Energy_MINERvA_0_1B.root` | 2483672293 | 1787027373591834936 | 1787027325308525121 |
| compute | plain control | `Muon_Energy_MINERvA_1_1B.root` | 2483669147 | 1787027682399579097 | 1787027635131052508 |

**remote.py is now tier3-design's 697e3099** (commit 877e85ac):
- It accepts the DTN's `/global/pscratch` spelling of the namespace, so the DTN × pscratch remote.py 4 MiB row is
  measurable now. The director asked for that row.
- Its source side is byte-identical to 38eb4099's (`carryover-697e3099.txt`).
- tier3-design's later d7b7c636 refuses every CFS source by design, so it isn't used here.

**The gate, per node.** `repro.txt` has one line for dtn and one for compute. `table.tsv` binds only if both say
UNSAFE or SAFE, which means both nodes' plain controls moved at every observation. A node's verdict binds as
measured: UNSAFE bans that node × CFS for protected reads, and SAFE allows it for the 2.3 GiB band through remote.py
697e3099.

Only the remote.py rows on dtn01 and compute can bind for CFS (the director, 2026-12-01). Each SAC row records its
node class, host and CFS mount (the findmnt TARGET, SOURCE, FSTYPE and OPTIONS). A compute × CFS SAFE covers the DVS
mount as that job read it; a dtn01 one covers native GPFS.

**Tests.**
- `harness.txt`: 71 checks plus 21 under py3.6, all PASS. The dtn case runs remote.py without O_NOATIME, so its SAC
  verdict is UNSAFE as it should be. The non-owner compute node gives MISSING. The checks also cover the
  SAC-doctoring negatives, the refusal of rev 3's spent file and of the remote SAC file off its path, and cleanup
  leaving all four SAC files alone.
- `e2e-stub-run.txt`: driver rc 0, `REPRO dtn SAFE`, `REPRO compute SAFE`, gates 1, all four SAC stand-ins kept.

## Rev 4 run (2026-12-01): REPRO dtn SAFE, REPRO compute SAFE

One connect, under the director's GO, after tune-generator's B3 run 9 END:
- Before launch: a fresh rev-5 guard on login25 at 20:41:52Z, CLEAR (guard sha 9989b902, main 87aaade1).
- Launched from 4fc00ab3, with the code-dir hashes matching the pins.
- Driver steps ran 20:42:06–20:48:09Z, driver rc 0, gates 1.
- Job 62376745 `cov2dprobe`: COMPLETED 0:0, 112 s, on nid005303.
- guard-pre (login06) and guard-post (login14): both CLEAR. Cleanup left=0.
- Receipts are in `run-20261201c/` and `run-20261201c-console.txt`, committed at bac9e099 before they were read.

**Verdicts.**
- CFS × remote.py 697e3099's stage (O_NOATIME): SAFE on dtn01 (native GPFS) and SAFE on a compute node (the DVS
  mount, attrcache_timeout=1). Each node read one 2.48 GB archival file to EOF. The same-run plain control on that
  node moved at every observation.
- The CFS created-file rows are INVALID-FIXTURE on all three nodes, as expected, because GPFS sets atime to now and
  can't be backdated. So read_noatime and own-open × CFS are not measured on any node.
<!-- absence-ok: states which rows of this run's own table bind, not a claim that a result does not exist -->
- The pscratch rows repeat SAFE on login, dtn01 and compute (4 MiB, and 2 GiB/39-day where present), consistent with
  f82440e2.
- Login read no SAC file. Login × CFS stays banned on rev 3's REPRO UNSAFE: the CFS result depends on the node class.

**The director's ruling (2026-12-01), in the director's words:**

> rev 4 RULING (2026-12-01). A narrow loosening, through the gate: repro.txt "REPRO dtn SAFE / REPRO compute SAFE"
> at bac9e099, gates 1. The committed table.tsv is the authority.
>
> LIFTED, scoped exactly to the measured rows:
> - ibucov_f_remote.py 697e3099 `stage` (O_NOATIME, read to EOF), reading CFS:
>   - on dtn01, node class dtn, CFS mount /global/cfs gpfs;
>   - inside a compute job, node class compute, CFS mount /global/cfs dvs.
> - The interpreters are those rows': /usr/bin/python3 3.9.25 on dtn, 3.6.15 on compute.
> - Every binding that relies on this cites bac9e099, the row, the node class and the mount.
>
> Conditions on every protected read under this lift (NOT optional):
> 1. The reader lstats the protected file's atime immediately before and after, as the helper already does, and
>    refuses (and the run stops) on any move. One sample per node class shows the mechanism works; it doesn't make
>    detection unnecessary.
> 2. A move is a condition-(b) incident: it is reported to you and me at once, and the lift is suspended until we
>    rule again.
>
> NOT lifted:
> - login × CFS: BANNED, per rev 3's REPRO UNSAFE.
> - CFS × eavail139_patch.read_noatime, CFS × own-open, and CFS × ROOT/TFile opens in place: unmeasured (GPFS can't
>   backdate a fixture).
> - The route for any consumer that needs those is: stage the CFS file to pscratch with remote.py 697e3099 on dtn
>   or compute, then read the pscratch copy with the already-SAFE code (f82440e2). I'll tell ibu-chi and
>   tier3-design.
<!-- absence-ok: the director's ruling, quoted, scoping the lift to this run's measured rows -->

**The director's addition (2026-12-01), in the director's words:** "LIFTED also: dtn01 × pscratch for remote.py
697e3099 stage, citing bac9e099's 4 MiB dtn pscratch row, with the same conditions." The director's reasons: the
fixture's atime was old (2026-10-01, beyond relatime), its same-run control moved, and the read path does not depend
on size. The dtn × CFS gpfs row is cited only for CFS sources.

**SAC files spent.** All four rev 4 SAC files are spent. These are the sweep's atimes (20:47:58Z):
- `…BeamAngleY_1_1B.root` (dtn control): 1796157904258290920.
- `…Muon_Energy_MINERvA_1_1B.root` (compute control): 1796157975095390017.
- `…BeamAngleY_0_1B.root` (dtn remote.py stage): unchanged at 1787026761650618766. It has been read, so it's spent anyway.
- `…Muon_Energy_MINERvA_0_1B.root` (compute remote.py stage): unchanged at 1787027373591834936. Spent for the same reason.

`select-sac.sh` (rev 5) excludes these four by path, along with rev 3's pair, and counts all six in
"spent files listed".
