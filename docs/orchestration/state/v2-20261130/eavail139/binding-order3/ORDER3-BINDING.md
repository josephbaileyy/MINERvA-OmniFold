# EAVAIL139 order 3 binding (r5, 2026-12-12): the A9 generator grids at 139.57 MeV, from STAGED inputs

**Retired 2026-12-23 (the director, STOP-FILE-1223): both connects refuse on line 2 and must not be started again.**
`make_connect_order3.py` writes the line, `test_retired.py` checks it.

**By** the limitation-resolver lane (LR). The director moved order 3 and STEP 2k from ibu-chi to LR on 2026-12-11.
**It authorizes nothing.** Two connects, two GOs (the director, 2026-12-12, condition (3)): the STAGE connect, then the
JOB connect. Each needs the director's GO naming M and the connect's sha256, inside its own cov2d window.
MILESTONES (the director, 2026-12-11; they stand after the 12-12 staging ruling):
- order 3 binding PR:head 2026-12-13T08:00Z;
- order 3 job ENDED and fetched 2026-12-15T12:00Z (the purge clock, §6).

**r1 changes r0** (the director, 2026-12-12, "stage order 3's inputs from HPSS tar 3352e242", conditions (1)-(3)):
the job no longer reads the September originals. A stage connect fetches the A9 tar from HPSS, checks it, and
extracts it under a NEW job root; the job reads only those staged copies (plus A1 and the CVMFS GiBUU flux in place).
C-FROZEN (r0 §4) is replaced by C-ORIGINALS, a guard that refuses any open of an original order-3 path. The code runs
from a clean deploy clone at M, not a `git archive` export. The four read classes of §5 are the director's (all
APPROVED 2026-12-12).

**r2 changes r1** (read 1: codex-school2 NOT-READY 9 BLOCKER / 10 MAJOR / 2 MINOR; agy NOT-READY 1 / 6 / 7; every
finding and its disposition is in §10). The job sets HOME and verifies its conda env (r1 inherited `HOME=/tmp` from the
connect's `env -i`), checks M and the `inputs.json` digest before any read, and makes every job dir fresh under umask
077. The guard also refuses hard links and child processes whose argv names an original. `verify` requires `staged/`
to hold exactly the listed files (C-EXACT) and records the originals' stat-only atimes. The stage scrubs its
environment, requires GNU tar, and checks the staged tree exactly. Both connects check what they parse exactly (the
preflight's tagged lines, the PASS line and file, the refs, the SUBMITTED row, the verify rows against `inputs.json`,
the receipt) and re-hash every product on the remote. The eavail label in `gen_to_xsec5d.py` is now derived from
`g3d.MASS_PI_PM` (the director APPROVED 2026-12-12): r1's products would have carried "pi+- +E-0.135" over a 139.57
subtraction.

**r3 changes r2** (read 2: codex-school2 NOT-READY 4 BLOCKER / 8 MAJOR / 2 MINOR; every finding and its disposition is
in §11). The job connect's deploy check had a real fail-open: under `set -e`, `test ! -e X && test ! -L X` does not exit
when its first test fails, so an existing `NEW/env` passed. Every compound remote test now ends `|| exit 9`, and a test
runs the logged remote command in a real shell. The fetch checks each receipt path is plain before it reaches a
shell, then stats every product on the remote (a regular single-link file of the receipt's size) before the re-hash.
The PASS lines must be exact, and `STAGE PASS` is compared as bytes everywhere. The preflight and the stage run with
`BASH_ENV`/`ENV` unset, and the preflight's stderr is kept apart. The archive row must sit under its directory heading.
The generator enforces the pinned spans itself. Both C-EXACT walks check that the `staged/` top is a real directory,
stop on walk errors, and check type and links before hashing. The stage's reference copy records an lstat error and
tries the next source. The job refuses existing record files and checks the interpreter it runs.

**r4 changes r3** (read 3, a delta read: codex-school2 NOT-READY 2 BLOCKER / 5 MAJOR / 3 MINOR; §12). `verify` hashes a
staged input only if its own walk saw it as a regular file: a leaf behind a symlinked staged dir was hashed through the
link before the STOP. The archive row must itself be the first line under its directory heading. The squeue file must
be exactly the one row. The generator checks both connects before writing either. The driver runs with `-s`.

**r5 changes r4** (main moved binding 3's template: cov2d's P rev 3, `dfc7d45a6` and `411b4f6e2`). Both connects are
re-derived on the new template. Its ROOT anchor is now `-p3`, and every span pin was re-measured. The changed span
shas are exactly the template's changed lines: the header comment, the ROOT line, and the stage body that holds the new
block. Every other span only shifted by 1 or 14 lines with its sha unchanged. The job connect now keeps the template's
`reg_row` (a sacct row naming id and name, for guard rev 13) verbatim, in place of r2-r4's own squeue row. The read-2/3
fixes to that squeue row (§11 row 13, §12 row 8) are superseded by the reviewed template code. The stage connect is
byte-identical to r4.

**Governs:** `v1-declaration/EAVAIL139-V1-DECLARATION.md` §2, order 3 ("A9 generator grids, including NuWro
re-flattened and the GENCMP arms"). Also `binding3/EAVAIL139-BINDING-3.md` §8, row 3 ("login builds: `gen_to_xsec5d.py`
(GENIE CV/MEC, NuWro, GiBUU), fluxfix `reweight` / `supplement` / `marginals` with the RECORDED phi_t (sha-checked),
Tune v1 via `s5p_mc_truth_pred.py --npz A1`"). Its premises are closed in `../scoping-order3/ORDER3-PREMISES-20261211.md`
(P1-P4; P5, GENCMP, stays open and off this binding).

## 0. DECLARED DEVIATION: compute, not login

The declaration lists order 3 as "login | 0 node-h". This binding runs it as ONE compute job instead. The director
required that it be named here (2026-12-11).
- **Why:**
  - the NuWro re-flatten needs the NuWro UPS environment, and it has a measured compute run: MP-3b job 60022605 on
    nid004146 re-flattened p1 and the supplement, bitwise equal to the frozen files (premise P3);
  - the September re-flatten ran on login (`state/s5p/gen5d/README-gen5d-build.md:152-153`, "All work ran single-core
    on login nodes"; "The NuWro re-flatten took about 30-60 s per file in the NuWro UPS env"), but the most recent
    bitwise check of the environment is MP-3b's compute run of 2026-10-20;
  - one job keeps every step in one recorded environment, and gives one receipt.
- **Cost:** about 0.5 node-h at the cap (§7). The September builds took 15-140 s each, single-core.

## 1. What order 3 must produce, and for whom

STEP 2k (PV prep, J1, J5) reads these five grids. The paths are those of `nd-unfolding/pv-ladder/config.json:49-65`;
the Tune v1 path is from `state/s5p/contract-amendment-5-joint-test-design.json`. At 139 they are written under the
new job root `NEW` (§4), never over the 135 files.

| product (135 path under `/pscratch/sd/j/josephrb/s5p-20260926/`) | 135 sha256 (committed record) | made by |
|---|---|---|
| `gen5d_fluxfix/genie_cv_xsec5d_full.npz` | `cfa42210…` (s5p campaign-state, 2026-10-06 digests) | gen_to_xsec5d → reweight → supplement |
| `gen5d_fluxfix/genie_mec_xsec5d_full.npz` | `c179855d…` | the same |
| `gen5d_fluxfix/nuwro_cv_xsec5d_full.npz` | `475a2871…` | re-flatten → gen_to_xsec5d → reweight → supplement |
| `gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz` | `48917692…` | supplement `gibuu` (raw FinalEvents) |
| `gen5d/mnvtune_v1_xsec5d.npz` | `bf7bd278…` (s5p archive SHA256SUMS:99) | `s5p_mc_truth_pred.py --npz A1` |

The other consumers named by the declaration are F1 (GENIE v3 at 139.57), RE-1 2i and Stage G. They are listed in
§9, OPEN.

## 2. The code: the 135 to 139 change is the pion-mass constant only (measured at main 316dbc3c)

- **Byte-identical to the copies the 135 products ran with:** the fluxfix code. `gen5d_flux_reweight.py` is
  `89863318…` and `gen5d_flux_supplement.py` is `ff7a2d0e…`; these are the `code` records of
  `state/s5p/gen5d/gen5d-fluxfix{,-2}.json`. `run_gen5d_supplement.sh` is `9c208852…`, one of that receipt's two
  records.
- **`gen_to_xsec5d.py`:** the September build ran `1608acd5…` (`gen5d-build.json` `code.files`). r2 changed only the
  eavail label string, which is now formatted from `g3d.MASS_PI_PM` and `g3d.MASS_P` (the approved label fix, §10 C20).
  The file is now `64fe97b8…`. The arrays it writes are unchanged; read 2 (finding 14) asked for this correction.
- **Changed, and only in the constant:**
  - `genie_to_xsec3d.py` and `gibuu_to_xsec3d.py` (2953727f, then 1f4f8920 for genie_to_xsec3d):
    `MASS_PI = 0.13957`;
  - `nuwro_to_flat_5d.C` (2953727f): `MPI = 0.13957`, macro `f4d79dac…`. Its parent, `01e89fb2…`, is the 135 macro
    of `gen5d-build.json`.
  - `git diff` of each commit on these files shows only the constant line and its comment. GiBUU's E_avail in the
    supplement reads `gib3d.MASS_PI` (`gen5d_flux_supplement.py:465`).
## 3. The job root, and the two connects

`NEW = /pscratch/sd/j/josephrb/eav139-order3-20261214` (a label fixed in `make_connect_order3.py`, not a date promise).
Rev 6 moved it from `eav139-order3-20261213`: job 63062532 failed there (section 13), and its dirs refuse reuse.
That root is kept until the director gives a separate go to remove it.

**The STAGE connect** (`eav139_order3_stage_connect.sh stage OUT M`). It submits no job. It runs on a Perlmutter
LOGIN node through `saul.nersc.gov`, not on a DTN: the RSN kit's DTN probe (2026-11-12) found no `hsi` on dtn01, and
`htar` is user-blocked on login (`probe-htar-20261206`). The HPSS verb is `hsi -q "get <local> : <HPSS path>"`
(`/usr/bin/hsi`), run in the login environment, because hsi reads its token from `~/.netrc` (the `env -i HOME=/tmp`
wrapper of the other calls would hide it).
1. Local gates, power, cert (7200 s), caffeinate: binding 3's reviewed code, kept verbatim (§8, DerivedDiffs).
2. A preflight script, sent by `bash -s`, that writes nothing and prints one tagged line per fact, each command's
   status on its own line (`HOST-RC`, `HOST`, `TOOL`, `TARV-RC`, `TARV`, `HSI-RC`, `HSI …`, `ANCESTOR`, `ROOT`,
   `PREFLIGHT-END`). The connect parses it exactly and refuses on any other line or a repeated tag. It requires:
   hostname rc 0 and one `loginNN`; hsi at `/usr/bin/hsi` (`RECEIPT-20260812-hpss-space-audit.md`, login11) and
   `/usr/bin/python3`; tar, sha256sum, stat, find and readlink at file paths, not functions or aliases; `tar --version`
   rc 0, starting `tar (GNU tar) `; `hsi -q "ls -l <tar>"` rc 0, listing the archive in its recorded directory once, as
   a regular file of its recorded 7463485440 bytes (the 12-06 receipt's `hsi-ls-after.txt` came from the same command
   form, `eavail139_a9_hpss.sh:220`); no component of `NEW` a symlink (on 12-10 login05 resolved
   `/pscratch/sd/j/josephrb/period-stage-20261210` to itself: `period-stage-20261210/run-20261210T223530Z/s.out`); and
   `NEW` absent (`test ! -e && test ! -L`). The stage takes no `EAV139_EXEMPT_JOBS`: it runs no fence, and a set list
   refuses 3.
3. showquota: binding 3's rule verbatim, with `NEED_BYTES` = the stage's bound (§7).
4. `mkdir -m 700 NEW` (never `-p`; umask 077), then `NEW/stage-in/` with the three committed lists:
   `stage-members.txt` (111 tar members), `stage-hpss.sha256` (their pinned digests, as `staged/<member>`),
   `stage-scratch.tsv` (the 8 validation references, each with its scratch sources in order).
5. `eav139_order3_stage.sh`, sent by `bash -s` with ROOT, the three lists' sha256s, the tar's sha256 and its HPSS path
   as arguments. It (set -C, umask 077, LC_ALL=C; `unset PYTHONPATH PYTHONHOME TAR_OPTIONS CDPATH BASH_ENV ENV
   GREP_OPTIONS`; HOME stays for hsi's `~/.netrc`; GNU tar required):
   - refuses unless the host is a login node, no Slurm job is set, the tools exist, the lists are at their shas and
     agree (111 members; 8 references disjoint from them, every name a plain relative path);
   - **refs first** (class (a)): for each of the 8, tries its sources in order: lstat, then an `O_NOATIME|O_NOFOLLOW`
     read (a failed open or read is recorded and the next source tried; the opened file's dev/inode must be the
     stat'ed one), sha256, the dev/inode/size/atime/mtime unchanged, an `O_EXCL` write to `NEW/staged/...`. It writes `stage/refs.json`
     (every attempt's stat and result, and the RETENTION GAP line, §9). Any reference with no good source STOPs before
     HPSS is touched;
   - **the tar** (condition (1)): `hsi -q "get NEW/stage/<tar> : <HPSS path>" < /dev/null`; its sha256 must be
     `3352e242…` or it is removed and the stage STOPs; a Python tarfile pass over the WHOLE archive refuses it if ANY
     member has an absolute name or a `..` component, or is a link or special file, and requires each named member
     to be exactly one regular file; then
     `tar -xf … --no-recursion --keep-old-files --no-same-owner --no-same-permissions --files-from stage-in/members.txt`
     into `NEW/staged/`; `sha256sum --strict -c` over all 111; then **C-EXACT**: `staged/` holds exactly the 111
     members and the 8 references, each a regular single-link file at its committed sha256, and nothing else;
   - removes the fetched tar (a literal path under `NEW/stage`), writes `NEW/STAGE-PASS.txt` = `STAGE PASS`, and prints
     one `STAGE PASS <utc> members=111 refs=8 tar=<sha>` line. Exit 9 on any STOP.
6. The connect fetches `refs.json` and `stage.log` (also on a STOP) and refuses 8 on any `[STOP]` or nonzero rc. On a
   PASS both records must have been read, and it requires: exactly one line
   `STAGE PASS <utc> members=111 refs=8 tar=<this tar's sha>`; `STAGE-PASS.txt` byte for byte `STAGE PASS\n`; and
   `refs.json` (schema `eav139-order3-refs/1`) recording each of `stage-scratch.tsv`'s 8 references once, copied
   once, at its committed sha256, from one of its listed sources.

**The JOB connect** (`eav139_order3_connect.sh submit OUT M` / `fetch JID OUT M`). It submits ONE `debug` job
(`eav139_order3`, 1 node, 00:30:00). Binding 3's submit gates are kept: the squeue/sacct fence (twice), showquota,
symlink-component and existence checks, the PURGE-AGE stat-only listing, `sbatch --test-only`, the remote sha256 of
every pinned file, the CPU-balance gate (since rev 10 the m3246_g gate, §18), the log append, and the template's registration row (cov2d's P rev 3 for
guard rev 13, kept verbatim since r5): one `sacct -X -n -P -j <jid> -o JobID,JobName,State` row naming the job id and
name, read once more after 10 s if missing. It must be exactly one non-empty line matching `<jid>|eav139_order3|<STATE>`,
else refuse 6 with "IS submitted and logged". What order 3 changes:
- the checked paths are `NEW`, `NEW/STAGE-PASS.txt`, `NEW/staged` and A1; the purge-age set is A1 plus every staged
  copy (120 paths);
- before the deploy clone, the remote requires `STAGE-PASS.txt` to be exactly `STAGE PASS`, `staged/` not a link, and
  none of `deploy/`, `inputs.json`, `gen5d/`, `gen5d_fluxfix/`, `code/`, `env/`, `tmp/`, `cnull/` or the job script
  (`test ! -e && test ! -L`); then `git clone` + `checkout M`, clean;
- the job script is filled with `M` and the laptop `inputs.json` sha256 (`__M__`, `__INPUTS_SHA__`), which the job
  checks before any read;
- `inputs.json` is written with `set -C` after `test ! -e`, and is part of the remote digest check;
- fetch: QOS `debug`; a tar of the small files only (`verify-*.json`, `order3-receipt.json`, `STAGE-PASS.txt`, and
  the regular files of `stage/ cnull/ env/ gen5d/ gen5d_fluxfix/` to `-maxdepth 4` and under 64 MiB (`-size -64M`),
  except `*.npz/*.root/*.tar`; never `staged/` or `deploy/`), its NUL list in a `mktemp` file under `NEW`, extracted
  under a member allowlist; the evidence (§4).

**The job** (`eav139_order3.sbatch`; the shape of `measurement-paper/phase1/mp3b/mp3b_job.sh`, `a699b9b5`: a COPY
of `setup_nuwro.sh` sourced in a subshell, no `set -u`, then the conda `root_6_28` env with `unset PYTHONPATH`).
Every step STOPs the job on a nonzero rc. r2 (read 1): umask 077; `HOME=/global/homes/j/josephrb` set explicitly (the
connect submits under `env -i HOME=/tmp`); `conda_on` checks the hook, eval and activate statuses and then requires
`CONDA_PREFIX` = `…/.conda/envs/root_6_28` and `command -v python3` = its `bin/python3`, so a wrong HOME or env
fails closed; the deploy HEAD must be M and `inputs.json` its filled sha256 before anything reads them; `code env tmp
gen5d gen5d_fluxfix cnull` are each refused if they exist, then made (never `-p`). `GS = NEW/staged/MINERvA-OmniFold/3d-unfolding/genie`,
`SS = NEW/staged/s5p-20260926`, `T = NEW/deploy`.
0. The root holds `STAGE-PASS.txt` (`STAGE PASS`), `staged/`, a clean `deploy/` and `inputs.json`; no `gen5d/` or
   `gen5d_fluxfix/` yet. The 135 macro is `git show 2953727fc^:…/nuwro_to_flat_5d.C` from deploy, checked `01e89fb2…`;
   the 139 macro is deploy's own, checked `f4d79dac…`.
1. **C-INPUT before:** the driver's `verify --tag before` (every input and both C-NULL references at their committed
   digests where the job reads them), under the C-ORIGINALS guard. Prints `VERIFY before OK n=123`.
2. **UPS env, the 135 re-flatten** (`TMPDIR=NEW/tmp`, `GENIE_COMPAT=NEW/env/genie_compat`, `source env/nuwro/… ||
   STOP`, `root -n`, so no `~/.rootrc` or rootlogon is read): the 135 macro on `GS/work_nuwro_p1/nuwro_p1.root` and on
   `SS/gen5d_fluxfix/supp/nuwro/nuwro_supp.root` → `NEW/cnull/cnull_{p1,supp}.root`.
   **2b. conda, C-NULL** (rev 11, §19): the driver's `cnull`, MP-3b's control C1. Each frozen reference at its
   `inputs.json` digest (`385d5ba6…`, `2a4ad552…`; whole file), then the fresh file equal to it in the twelve named
   branches of `nuwro_obs` (dtype and values, `np.array_equal`, `equal_nan`) and in `nTotal`, with the same branch set
   and at least one entry. `cnull/cnull.json`; `C-NULL PASS`. Nothing of 139 runs before it.
   **2c. UPS env from its own copy** (`env/nuwro139`): the 139 macro on p1..p8 (→ `NEW/gen5d/nuwro_flat5d/`) and on
   the supplement (→ `NEW/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root`). `FLATTEN 139 OK`.
3. **conda, the driver's build** (`eav139_order3_build.py build`), each step a script run by `runpy` under the
   C-ORIGINALS guard (`exec` mode) or an in-process call after `redirect()`:
   - `gen_to_xsec5d.py --generator {genie_cv, genie_mec, nuwro, gibuu} --genie-dir GS --out NEW/gen5d/<key>_xsec5d.npz`
     (NuWro also `--nuwro-flat5d-glob NEW/gen5d/nuwro_flat5d/nuwro_flat5d_p*.root --nuwro-raw-glob GS/work_nuwro_p*/nuwro_p*.root`);
   - Tune v1: `s5p_mc_truth_pred.py --npz A1 --expect-npz-sha256 3fcf34c2… --out NEW/gen5d/mnvtune_v1_xsec5d.npz`
     (before the supplements: `gen5d_flux_supplement.py:299` reads it);
   - phi_t: COPY the staged `phi_t.npz` (`bbcbade3…`) and `phi_t.json` (`145f5b2c…`) into `NEW/gen5d_fluxfix/`. The
     `phi-t` command is EXCLUDED (the director, 2026-12-04); a test shows the plan cannot reach it;
   - `gen5d_flux_reweight.py reweight --generator {genie_cv, genie_mec, nuwro} --out-dir NEW/gen5d_fluxfix
     --gen5d-dir NEW/gen5d --gen5d-tree T --genie-dir GS`;
   - `redirect()` then points the UNCHANGED modules at the job: `gfr.S5P/REPO` and `gfr.DEFAULTS` (out_dir, gen5d_dir,
     gen5d_tree, genie_dir, gibuu_jobcard = the deploy copy); `sup.S5P/OUT/SUPP/FLUX_SUPP/GRAPHS_50/GRAPHS_100/
     SUPP_FILES` to staged paths, with `SUPP_FILES["nuwro"]` = the step-2 re-flatten. It asserts `gibuu_flux` is the
     CVMFS entry and that every module path is under `NEW` or `/cvmfs`. Then `cmd_supplement` for genie_cv, genie_mec,
     nuwro, and `cmd_gibuu` (this is how `mp3b_build.py:54-66` used the same two modules);
   - the receipt `order3-receipt.json` (`eav139-order3-receipt/2`): sha256 and size of every `*.npz` under
     `NEW/gen5d/` and `NEW/gen5d_fluxfix/`. `BUILD OK products=<n>`.
4. **C-INPUT after:** `verify --tag after` (the staged inputs are unchanged). `VERIFY after OK n=123`, then
   `ORDER3 PASS`.

## 4. Controls

- **C-ORIGINALS** (the director, condition (2)): the job reads ONLY staged copies, the deploy clone, A1 and the CVMFS
  flux. Enforced three ways:
  - in the job: `guard()` installs an audit hook on open/listdir/scandir/glob/copy/mkdir/remove/rename/rmdir/symlink/
    link/truncate/chmod that raises `PermissionError("C-ORIGINALS: …")` for any realpath under `/pscratch/sd/j/josephrb`
    that is not under `NEW` and not A1; and on subprocess.Popen/os.posix_spawn/os.exec/os.system it refuses any argv
    word (split on `=` too) whose realpath is such a path, since a child does not inherit the hook;
  - a detector for what the hook cannot see (ROOT's C++ I/O, children): `verify` records the stat-only atime of every
    original order-3 path before and after; a moved atime is REPORTED (`NOTE originals_atime_moved`, and in
    `verify-after.json`), not a STOP, since another lane may read a shared original meanwhile (§10);
  - statically: a test asserts that `plan()`'s every argument, `redirect()`'s every module global, and the job script
    name no original order-3 root;
  - in fresh interpreters: tests open an original path directly, through a symlink, and from a runpy'd script, and
    each is refused; A1 is allowed.
- **C-NULL** (step 2b, rev 11): the 135 macro's re-flatten in this job's environment equals the frozen flat files in
  the twelve C1 branches and `nTotal` (MP-3b's C1), and each frozen file is at its whole-file digest. Not the fresh
  file's own digest: a fresh ROOT file's bytes differ even when its trees are equal (§19).
- **C-INPUT** (steps 1 and 4): all 121 inputs and the 2 C-NULL references at their committed digests, where the job
  reads them. The stage already checked the 111 tar members and the 8 references once (§3).
- **C-EXACT** (read 1): the converters glob, so an unlisted file would be read without a digest check. The stage and
  both `verify` runs require `staged/` to hold exactly the listed files, each a regular single-link file.
- **C-WRITE:** the stage makes `NEW` (refuse-if-exists, no `-p`); every remote write is under `NEW` (harness-tested
  per call); the job refuses if `gen5d/` or `gen5d_fluxfix/` exists.
- **C-FENCE:** cov2d answered 2026-12-12 that nothing in this design touches the protected set (the 36 paths), with no
  O_NOATIME or DTN requirement. At fence time cov2d checks: L08 (an input opened without O_NOATIME that the job's own
  atime guards watch is a BLOCKER); the submit OUT's one squeue line naming the job id and name; job names in
  `[a-z0-9_]`, one family per connect (`eav139_order3_stage` connects only, no job; `eav139_order3` one job); `NEW`
  refuse-if-exists; extraction confined to `staged/` (no absolute names, `..` or links). No CFS path is touched.

**Fetch evidence** (the job connect refuses 7 otherwise; r2 made it strict): one `sacct` row COMPLETED 0:0 `debug`
m3246 (since rev 10: `gpu_debug` m3246_g, §18); each of the six PASS lines exactly once, with `VERIFY before/after OK n=123`, the `C-NULL PASS` line naming the
two `inputs.json` reference digests, and `BUILD OK products=<the receipt's count>`; both verify records tagged, with
`bad` empty and their rows equal, in order, to `inputs.json`'s (at, want), every got = want; the receipt's schema
`eav139-order3-receipt/2` and tree `NEW/deploy`, every row a unique `.npz` under `NEW/gen5d*` with a sha256 and bytes >
0, every planned `.npz` present; `phi_t.npz`'s row at its recorded digest; `STAGE-PASS.txt` exactly `STAGE PASS`; and
then a remote `sha256sum` of every product plus the `phi_t.json` copy, byte-equal to the receipt and `inputs.json`
pins (`OUT/products.sha256` vs `OUT/products-remote.sha256`).

## 5. Read set (the director's four classes, all APPROVED 2026-12-12)

| class | what | where the job reads it | checked against |
|---|---|---|---|
| HPSS tar (109 inputs + 2 C-NULL refs) | the gst, flux and graphs files; `work_nuwro_p{1..8}`; the 80 GiBUU `FinalEvents.dat`; the s5p `gen5d_fluxfix/{phi_t.*, supp/}`; the NuWro parity refs (class (b)) | `NEW/staged/<member>` | `hpss-20261206d` `pinned.sha256` (353 rows) |
| (a) 8 validation references | `{genie_cv, genie_mec, nuwro_cv, gibuu_cv}_xsec3d.root` and `…_xsec_eavailW.root` (`gen_to_xsec5d.py:486-489`) | `NEW/staged/…`, copied by the stage | `state/s5p/gen5d/gen5d-build.json` |
| (c) deploy | `setup_nuwro.sh` (`15007d6f`), the GiBUU jobcard (`d00a622c`), all code | `NEW/deploy` (clone at M) | the connect's pins + remote sha256 |
| (d) in place | the CVMFS GiBUU flux (`37b56a0a`); A1 (`3fcf34c2`, `eav139-b1-run2/out/of_inputs_5d_v2.npz`) | in place | `gen5d-fluxfix.json`; the binding-u1 configs |

`inputs.json` (schema `eav139-order3-inputs/2`, 121 inputs + 2 cnull) is written by `make_inputs_order3.py` from those
records; no digest is typed. `--check` regenerates and compares.

## 6. Purge clock (the 12-06 stat-only listing, `../scoping-order3/receipts/atime-20261206/`)

pscratch purges by atime at 56 days, and O_NOATIME reads do not refresh atime. Computed from that listing's oldest
regular-file atime per root:

| reaches 56 days | inputs |
|---|---|
| 2026-12-17 | `genie_mefhc_mec_ALL.gst.root`, `xsec_graphs.root`, `work_gibuu_arr` |
| 2026-12-18 | `s5p-20260926/gen5d`, `gen5d_fluxfix` |
| 2026-12-19 | `genie_mefhc_cv_ALL.gst.root`, `flux_mefhc_numu.root` |

With staging, the job no longer depends on those originals: the staged copies are new files (atime = the stage), and
the job connect's PURGE-AGE gate lists A1 and every staged copy. Only the 8 validation references are read from
their scratch originals, once, by the stage (O_NOATIME). The 12-06 listing did not stat those 8 files; the oldest
inputs in their directory reach 56 days on 2026-12-17, so **the stage runs before 2026-12-17**, and `refs.json`
records each source's atime. The 12-15T12:00Z milestone stands.

## 7. Cost

- **The stage:** login node, 0 node-h. Disk bound `NEED_BYTES` = 14927741195: the fetched tar (7463485440, hsi ls)
  + every byte the tar holds (7463207179, the receipt's `files:/bytes:` line, an upper bound on the 111 members)
  + 1 MiB for the 8 references and the records (older listings put each at 5-50 KB). The tar is removed after the
  check, so the steady state is about 7.5 GB.
- **The job:** one `debug` node, 00:30:00, so the cap is 0.5 node-h; about 10 minutes expected (9 flattens at
  30-60 s, 4 builds at 15-140 s, the reweights and supplements, C-NULL first). Disk bound `NEED_BYTES` = 2893669273:
  twice the 135 `gen5d/` + `gen5d_fluxfix/` bytes (the 12-06 listing) plus the deploy clone
  (`receipts/local-20261212/deploy-size.txt`).

## 8. The package (as built)

| file | role |
|---|---|
| `make_inputs_order3.py` → `inputs.json`, `stage-members.txt`, `stage-hpss.sha256`, `stage-scratch.tsv` | the inputs and the stage lists, from committed records |
| `eav139_order3_stage.sh` | the remote stage (§3) |
| `eav139_order3.sbatch`, `eav139_order3_build.py` | the job and its driver (verify / build / exec, the guard, redirect) |
| `make_connect_order3.py` → `eav139_order3_stage_connect.sh`, `eav139_order3_connect.sh` | the two connects, by counted anchored block replacements in `../binding3/eavail139_b3p_connect.template.sh`; `--check` |
| `test_eav139_order3_build.py` → `tests-build.txt` | 67 tests (laptop or VM), incl. the label (AST), `conda_on` run against a fake conda, and rev 6's macro-name and `flat()` tests (one runs the real ROOT; skipped without it) |
| `test_eav139_order3_stage.py` → `tests-stage.txt` | 27 tests on the VM (GNU tar/stat, O_NOATIME, /proc): a fake pscratch, shims for hostname and hsi, a recorder in front of the real tar (every hsi and tar call's stdin is measured), and C-EXACT run on built trees |
| `test_connect_order3.py` → `tests-connect.txt` | 64 tests (laptop, macOS-only: caffeinate/pmset/ioreg): both connects run for real against a stub ssh; DerivedDiffs pins every replaced template span by first and last line and the sha256 of the lines it replaces |
| `mutants_order3.py` → `mutants-*.json` | 131 mutants, named-target scoring: 76 on the VM (stage 23, build 26, label 1, sbatch 26, rev 6 added 11) and 55 on the laptop (stagec 26, jobc 29, rev 6 added 1); `--names` reruns named ones |
| `binding-delta.txt` | the receipt-binding change 467 → 470 (the 3 `inputs.json` pins no other receipt held), measured on main after #2097; re-run unchanged at rev 6 |

Runs: build 62 OK and stage 27 OK (VM) at `8e28d098`; the VM mutants 65/65 at `7acb448a` (`mutants-vm.json`). The
build, stage and sbatch files are unchanged since then. Connect 64 OK at `72bd9138` (r5). The laptop connect mutants,
under ops slots, came to 54/54. `mutants-connect.json` holds the full run at `03f080a5`, 51/55. `mutants-connect-rerun1.json` (`892e764f`) and
`mutants-connect-rerun2.json` (`4b213562`) kill the other 3, after their tests were made to assert their own gate and
INPUTS_SHA_OFF's replacement was fixed. PASS_LINES_ANY was dropped as equivalent, since each PASS line also passes an
exact check since r3. Total: 119 mutants, every one killed. Still to come before PR:head: the binding delta from main
merged after #2097 (expected 467 -> 470).

## 9. OPEN, and scope decisions

- **RETENTION GAP:** the 8 validation references have no HPSS or CFS copy (a sha grep of origin/main found only
  records and two scratch staging copies). The stage's `refs.json` names it; the ops ledger carries "8 gen5d validation
  refs, single-copy on scratch", and a CFS copy job (a new job-name family, its own GO and cov2d window) is LR's,
  PR:head 2026-12-14T18:00Z, done 2026-12-16T12:00Z.
- **F1 (GENIE v3 at 139.57, `gen5d_v3.py`): OUT of this binding.** The declaration (§2, lines 106-108) says F1 has left
  the core and is a precondition of Option F only, run after order 3. If Option F is chosen, its v3 grid is a
  follow-on package reading this job's staged inputs.
- **`marginals`: OUT.** `gen5d_flux_reweight.py cmd_marginals` is "checks 4 and 6", a validation printout; no consumer in
  §1 reads a marginals product.
- **The 2k config at 139:** `pv-ladder/config.json` names the 135 paths; 2k's package points to `NEW`, with the shas
  from this job's receipt.
- **P5 (GENCMP raw samples):** stays OPEN and off this binding.

## 10. Read 1 (r1 at `96fddcd6`): findings and dispositions

Reports: `reads/read1-codex-school2.txt` (C1-C21) and `reads/read1-agy.txt` (A1-A14), with their run records
(`reads/read1-*-run.txt`: account, model, effort, argv, head, rc, report sha256). FIXED = changed in r2 with a test;
NO CHANGE = kept, for the reason given.

| finding | disposition |
|---|---|
| C20 label says 135 MeV over a 139.57 subtraction | FIXED: `gen_to_xsec5d.py` derives the label from `g3d.MASS_PI_PM` and `g3d.MASS_P` (director APPROVED 12-12); `Label` tests (AST) and mutant LABEL_TYPED. All 8 committed gen5d metas date from 10-28, before the 11-30 constant change, so their labels are right |
| C13, A9 job continues after env setup fails; HOME=/tmp | FIXED: explicit HOME; `conda_on` statuses plus the CONDA_PREFIX and python path; `source … \|\| STOP` |
| C14 compute trusts a mutable manifest | FIXED: the deploy HEAD = M and the `inputs.json` sha256, both filled by the connect, checked before any read |
| C10 batch and fetch writes can escape | FIXED: umask 077; each job dir refused if it exists, no `-p`; the fetch list a `mktemp` under `NEW` |
| C12, C3 inputs no digest enumerates; final tree check | FIXED: C-EXACT in the stage and in both `verify` runs |
| C15, A10, A11 `EVIDENCE OK` is vacuous | FIXED: the strict fetch evidence (§4) and the remote re-hash, incl. `phi_t.json` |
| C8, A3 SUBMITTED-ROW printed, not verified | FIXED: one exact row or refuse 7, never a resubmit |
| C5, A4 preflight masks a status, mixes sources | FIXED: the tagged preflight script (§3 step 2) |
| C6, A6 stage can pass after losing evidence; loose PASS checks | FIXED: both records required on a PASS; the exact PASS line and STAGE-PASS bytes; the refs bound to `stage-scratch.tsv` |
| C4, A1 a failed reference read skips the fallback | FIXED: try/except OSError records the attempt and tries the next source; the fstat identity check |
| A5, C2 (in part) TAR_OPTIONS and the environment | FIXED: the stage's env scrub and the GNU tar check |
| A7 the guard omits os.link and children | FIXED: os.link guarded; the spawn-argv hook |
| A8 ROOT reads rootrc; TMPDIR; GENIE_COMPAT | FIXED: `root -n`; TMPDIR and GENIE_COMPAT under `NEW` |
| C16, A12 a replacement can delete a reviewed gate | FIXED: every span pinned (first, last, sha256 of the replaced template lines) |
| C17, A13, C18 tests substitute for remote gates; strings over execution | FIXED where the harness can execute: the preflight is a real script whose argv and stdin are asserted; `conda_on` runs against a fake conda. RESIDUAL: the remote commands themselves run only on NERSC; the stub answers them |
| C19 two stage tests pass without their check | FIXED: consistent `..` lists asserting the plain-path refusal; hsi and tar stdin measured from /proc |
| C21, A14 fetch limits not documented | FIXED: §3 names `-maxdepth 4` and `-size -64M` |
| A2 a failed get or extract leaves a partial tar | NO CHANGE: by design every STOP leaves `NEW` in place for the record, `STAGE-PASS.txt` is never written, and a later stage connect refuses the existing root |
| C1, C2 (rest) TOCTOU on our own scratch dirs; the hashed tar vs the extracted one | NO CHANGE: the threat model is accident on a single user's 0700 tree, not an attacker racing our own processes; `NEW` is new, 0700, its components checked (no symlink), and the tar is hashed and extracted under it by one script |
| C7 the fence parses malformed accounting data | NO CHANGE: binding 3's reviewed fence code, kept verbatim (DerivedDiffs), and fenced by cov2d at window time |
| C9 GO and ack are presence checks | NO CHANGE: by design (director B4); the release is external, recorded in `code.txt` beside the ack |
| C11 C-ORIGINALS misses native I/O and pre-guard opens | RESIDUAL, reported: the redirected and statically checked paths, the spawn-argv hook and the originals-atime detector bound it; a moved atime is reported, not a STOP |

## 11. Read 2 (r2 at `29f8c725`): findings and dispositions

Report: `reads/read2-codex-school2.txt` (findings 1-14 and a table of read-1 IDs). The run record
(`reads/read2-codex-school2-run.txt`) gives the account, model, effort, argv, head, rc and the report's sha256. The
read was codex-school2, gpt-6.2-sol at high effort; ops routed it because agy was OVER. FIXED = changed in r3 with a test and a
mutant; NO CHANGE and RESIDUAL as in §10.

| finding | disposition |
|---|---|
| 5 the deploy freshness check fails open under `set -e` | FIXED (the one real fail-open): every compound remote test ends `\|\| exit 9`; `test_deploy_fragment_refuses_for_real` runs the logged remote command in `/bin/sh` on a temp root with an existing dir, a dangling link, a record link, a marker with an extra line and a symlinked `staged/`, and requires rc 9 with no git call. Mutants DEPLOY_LOOP_FAILOPEN, DEPLOY_RECORDS_OFF, STAGE_PASS_UNCHECKED |
| 1 fetch can certify the wrong product set | FIXED in part: a remote `stat -c '%F\|%h\|%s\|%n'` (no `-L`) of every product and `phi_t.json` must show a regular file with one link, at the receipt's size, before the re-hash (STAT_* mutants). NO CHANGE: extra `.npz` rows stay allowed, since a converter may write a side product. They are listed in `evidence.txt`, and they are stat-checked and re-hashed like the planned ones. Grid content checks belong to the consumers (2k) |
| 2 receipt paths reach the remote shell as text | FIXED: every receipt path must match `[A-Za-z0-9._/-]+` under `NEW/gen5d*` with no `/../`, `/./` or `//` before any remote call (PATH_* mutants). The 14 planned paths plus a few extras are far below the argument limit |
| 3 C-EXACT walks: symlinked top, skipped subtree, missing discarded, hash before link check | FIXED: both walks lstat the `staged/` top and stop on a walk error. The driver names missing files and hashes only after the type and link check. The stage's coreutils check runs after C-EXACT, and its own test runs its lines alone (STAGED_TOP_OFF, WALK_ERROR_OFF, EXACT_MISSING_OFF, EXACT_TOP_OFF, EXACT_WALK_ERROR_OFF, SUMS_OFF). NO CHANGE: the member count is pinned through `stage-members.txt`'s sha (111 names), so a smaller set cannot be consistently pinned. A file appearing only between the two verifies is outside the accident model |
| 4 the manifest is reopened; a preexisting record is followed | FIXED: the job refuses an existing (or linked) `verify-before.json`, `verify-after.json` or `order3-receipt.json`, and the deploy check refuses them too (RECORDS_REFUSE_OFF). NO CHANGE: `inputs.json` is checked against its committed digest before any read and lives in the job's own 0700 root. Nothing else writes there during the job |
| 6 the archive row under another heading; stderr merged into the parser | FIXED: the archive row must be the line right after its directory's heading, and the preflight's stderr goes to `preflight.err` (ROW_UNDER_OFF, PREFLIGHT_STDERR_MERGED). NO CHANGE: the stage does not re-resolve hsi; it runs in the same login environment the preflight just checked, and a failed `hsi get` stops it |
| 7 log and marker consumers | FIXED: one byte check of `STAGE PASS` in every consumer (deploy `cmp`, the job's `cmp`, fetch reads bytes) (MARKER_CMP_OFF, STAGE_PASS_TEXT). NO CHANGE: stdout, not the `tee` log, is the authoritative stage record. The STOP scan reads a file its own shell has just created. The bash `=~` anchors reject a doubled PASS line |
| 8 BASH_ENV; the running interpreter | FIXED: preflight and stage run as `env -u BASH_ENV -u ENV bash -s`; `conda_on` requires an empty `PYTHONHOME` and the running `python3 -I`'s `sys.prefix` = the env (PREFLIGHT_BASH_ENV_KEPT, STAGE_LOGIN_ENV_TO_RB, PYTHONHOME_OFF, SYS_PREFIX_OFF) |
| 9 spawn and link path forms; native I/O | RESIDUAL, as §10 C11: every planned argument is absolute and statically checked. The spawn hook and the atime detector are defense in depth, not the control |
| 10 an initial lstat error skips the fallback | FIXED: any OSError from the first lstat is recorded (`refused: lstat …`) and the next source tried; the descriptor is fstat'ed before close and compared (LSTAT_OSERROR_OFF) |
| 11 the inherited fence parses malformed accounting | NO CHANGE, as §10 C7: the template's reviewed code, kept verbatim, and cov2d's window |
| 12 tests stub the remote gates; MKROOT_P by inspection; spans unenforced | FIXED: the deploy fragment runs for real (above); `test_call_order_and_environments` refuses any `mkdir -p`; the generator refuses unless its replaced spans equal `SPAN_PINS`, and a test holds that table equal to the harness's. RESIDUAL: the other remote commands run only on NERSC |
| 13 FLATTEN/ORDER3 lines and the SUBMITTED row are loose | FIXED: both lines must match exactly with a UTC stamp; the SUBMITTED row must name a real state, and the file must hold exactly one line (EXACT_LINES_OFF, SUBMITTED_STATE_ANY, SUBMITTED_ROW_OFF) |
| 14 a large `stage.log` can be dropped; §2 stale | FIXED: §2 corrected. NO CHANGE: `stage.log` and `refs.json` are fetched by the stage connect itself, which refuses a PASS without both; the job's top-level records are named, not size-filtered |

## 12. Read 3 (r3 at `1dd0116f`, a delta read): findings and dispositions

Report: `reads/read3-codex-school2.txt` (findings 1-10, and a verdict per read-2 finding). Run record:
`reads/read3-codex-school2-run.txt` (codex-school2, gpt-6.2-sol, effort medium, as routed by ops). Read 3 found
read-2 findings 5 and 10 CLOSED, and 4 and 14 DISPOSITION OK. Its other verdicts are answered by the rows below.

| finding | disposition |
|---|---|
| 2 `verify` can hash through a linked staged dir | FIXED: a staged input is hashed only if the walk saw it as a regular file. A test replaces a staged dir with a link and asserts its leaf is never hashed and is named missing (HASH_THROUGH_LINK) |
| 4 the adjacency check and the row can be two different lines | FIXED: the first line under the heading must equal the selected row (ROW_ADJACENT_LOOSE; the reader's case is in the test). NO CHANGE for the rest, as §11 row 6: the HSI listing is captured whole before it is tagged, and the stage runs in the environment the preflight checked |
| 8 (part) an unterminated banner after the squeue row | FIXED: the file must equal the one row plus LF, by `cmp` (SUBMITTED_FILE_LOOSE). NO CHANGE: calendar validation of the UTC stamps. The pattern already pins the shape, and the stamps are the job's own `date -u` output |
| 9 the generator could write one connect and then refuse the other | FIXED: both are built and span-checked first. A test refuses each output in turn and asserts nothing is written |
| 10 (part) every real-shell deploy fixture expects refusal | FIXED: a clean root runs the same fragment to rc 0 and reaches git, so the refusals are not vacuous. NO CHANGE: the sbatch upload's first test, which is the template's line; `set -C` makes its `cat >` fail on an existing file |
| 6 (part) user site; the probe's status | FIXED: the driver runs with `-s`. NO CHANGE: a `python3 -I -c` that prints the env's prefix and then exits nonzero is outside the accident model. Hooks running before TMPDIR is set write only the user's own temp files |
| 7 (part) an empty stat list | FIXED: the stat check requires a nonempty list (a normal fetch always lists `phi_t.json`). NO CHANGE: the argument bound. 14 planned paths plus side products is orders of magnitude below ARG_MAX, and an overflow fails the ssh call, which refuses 6 |
| 1 unlisted products; symlinked parents; grid content | NO CHANGE, as §11 row 1: the job creates `gen5d*/` and every subdir itself (fresh, refuse-if-exists), so a symlinked parent needs a foreign writer in a 0700 tree. Extras are listed and checked. Grid content is validated by the consumer (2k), and the evidence names the products it checked |
| 3 the inherited fence | NO CHANGE, as §10 C7 and §11 row 11 |
| 5 log, STOP scan, refs fields | NO CHANGE, as §11 row 7. `refs.json`'s required fields (the 8 rows, sha, source) are checked; its UTC and retention notes are informational |
| read-2 9 (spawn path forms) | RESIDUAL, as §10 C11 |

Recommendation recorded for the director: read 4 is not needed. Read 3's two new defects were fixed with tests and
mutants. Its remaining items repeat dispositions already taken under the single-user accident model, or ask for
attacker-grade checks.

## 13. Rev 6: job 63062532 failed on the 135 macro's file name

**What happened.** The job (submitted 2026-12-12 under DIR-GO-ORDER3JOB-20261212) ended FAILED, ExitCode 3, after
54 s. The diagnostic fetch (`receipts/diagfetch-20261212T083439Z`, committed unread at `6546e74e`) shows
`[STOP] C-NULL FAIL p1` and `sha256sum: cnull_p1.root: No such file or directory`. `cnull/cnull_p1.log` reads:
"warning: Failed to call `nuwro_to_flat_5d_135(...)` to execute the macro. Add this function or rename the macro.
Falling back to `.L`." `root -q 'X.C(args)'` calls the function named after the file. Rev 5 staged the 135 macro as
`code/nuwro_to_flat_5d_135.C`, but its function is `nuwro_to_flat_5d`. ROOT only loaded it and exited 0, so
`|| exit 4` never fired, and the C-NULL sha check stopped the job with rc 5. Reproduced on the laptop (homebrew ROOT
6.36): the same function body under the renamed file gives rc 0, the same warning and no output; under its own name it
writes the file. No rev-5 test ran ROOT, so nothing could see the dispatch rule.

**The fix.**
- The 135 macro is staged under its own name, `code/135/nuwro_to_flat_5d.C` (`code/135` is made fresh, no `-p`).
- After staging, each macro must define `void <basename>(const char* fin, const char* fout) {`, or the job stops
  with rc 2 before any root call.
- Every root call goes through `flat()`. It stops in five cases, so root's rc alone decides nothing:
  - the output already exists;
  - root returns a nonzero rc;
  - the call's log contains "Failed to call" (only grep rc 1, a clean scan, passes);
  - the log is unreadable;
  - the output is missing, empty, or not a regular file.

  The calls keep their exit codes: 4 for C-NULL, 6 for the 139 flatten.

**Tests (all 5 fail at rev 5; run on the laptop with homebrew ROOT 6.36 against main `6347f8b9`'s sbatch. On the VM,
which has no ROOT, the real-ROOT test is skipped, and the mutant harness accepts that one SKIP only on a host without
`root`, recording it as `skipped_no_root`):** the staged basenames against the real 135 blob
(`2953727fc^`) and the 139 file; the guard loop run verbatim on a renamed copy; `flat()` run verbatim against a stub
`root` (rc 0 with no output, an empty output, the warning with or without an output, rc 3 with an output, and a good
call); every root call going through `flat()` with its exit code; and one real-ROOT test (`flat()` with a stand-in body
under both names, skipped without ROOT; the NuWro macros need `event1.h` and NuWro's library).

**The job root moved** to `eav139-order3-20261214`, so rev 6 needs a new STAGE run and a new JOB run, each under its
own GO. `eav139-order3-20261213` (about 15 GB) holds dirs the job refuses to reuse. It is on ops' cleanup list as
a candidate (owner LR) and is not removed without the director's separate go.

**Bindings.** Both connects are regenerated (the job root, and the job connect's sbatch pin). No JSON changed: the
binding delta is still 467 -> 470 with 3 added rows (`binding_delta.py` re-run at rev 6). No connect logic changed:
`git diff` of each connect shows only the `ROOT=` line and, in the job connect, the sbatch's pin line. `make_connect_order3.py
--check` gives `connects: OK`.

**Read 5** (`reads/read5-codex-school2.txt`, codex-school2, gpt-6.2-sol, effort high, at `007ce626`) returned
RESULT: GO. Notes 1, 2, 4 and 6 confirm the fix, the exit codes, the mutant targets and the root move.

| finding | disposition |
|---|---|
| 3 `flat()` could pass a no-op root on a preexisting output, and took grep rc 2 as a clean log | FIXED: `flat()` refuses an existing output (or a link there), passes only grep rc 1, and requires a regular, nonempty, unlinked output. There are 3 new stub cases and 3 mutants (FLAT_PREEXISTING_OK, FLAT_GREP_ERROR_OK, FLAT_LINK_OK) |
| 5 the routing test counted one exact flag spelling; the real-ROOT test put an unquoted path into the shell | FIXED: any `root` invocation in command position, whatever its flags, must occur exactly once (inside `flat()`). The macro path is passed as a quoted variable. NO CHANGE: the `[STOP]` texts in the stub cases. Every refusal returns 1, so the text is the only way to tell which guard fired |
| 7 two binding-delta ranges | FIXED: the §8 row now gives the current range, 467 → 470 |
| 4 (note) qualify the test claim | FIXED: the run conditions are stated above |

**Rev 6 runs.**
- `tests-build.txt`: 67 OK, verbose, on the laptop at `725c8282` with homebrew ROOT 6.36. The real-ROOT test RAN and passed.
- `tests-realroot-r6.txt`, the director's condition:
  - (A) that test passes at `725c8282`;
  - (B) at rev 5 (main `6347f8b9` plus this test file) it errors, and the basename test fails;
  - (C) rev 5's C-NULL line, run verbatim with real ROOT on rev 5's staging name, gives rc 0 with no output and the
    "Failed to call" warning: job 63062532's failure;
  - (D) rev 6's `flat()` refuses that file (rc 1) and passes the own-name copy.
- `tests-connect.txt`: 65 OK at `a59c60c7`, the squeue `--all` fix included. The later `aec6ee97` changed only one
  assertion of the call-order test.
- VM (`vm_campaign.sh` at `0a235aec`): build 67 OK (1 skip, no ROOT there), stage 27 OK.
- `mutants-vm-r6.json`: 76/76 killed (stage 23, build 26, label 1, sbatch 26), `skipped_no_root` = the real-ROOT test
  only. The 54 laptop connect mutants were not re-run, because the connects changed only in their `ROOT=` and sbatch
  pin lines.

**The fence sees hidden partitions (the acting director's D01, 2026-12-12).** The job connect's squeue fence came
verbatim from the binding-3 template: `squeue -h -u josephrb`, without `--all`, which hides jobs in hidden partitions
such as the cron xfer one. Rev 6 replaces that one template line (span 152, pinned) with `squeue --all -h -u josephrb`,
in both the first snapshot and the re-check before `sbatch`. The test stub lists a hidden-partition job only under
`--all`, and `test_fence_sees_hidden_partition_jobs` requires refusal 5 with no `sbatch --parsable`. The mutant
SQUEUE_FENCE_NO_ALL (jobc) drops `--all`. Its run at `aec6ee97` (laptop, ops slot) gives 1/1 killed
(`mutants-connect-r6.json`, `mutants-connect-r6-run.txt`). The first attempt was INVALID: the call-order test raised
StopIteration, an ERROR, so it now fails by assertion. The stage connect runs no squeue.


## 14. Rev 7: job 63095589 failed at the C-NULL root call (no libssl.so.10 for the UPS ROOT)

**What happened.** The rev 6 job (DIR-GO-ORDER3JOB-R6-20261212, submitted 2026-12-13T00:29Z) ended FAILED, ExitCode
3:0, after 1:14. The diagnostic fetch (DIR-GO-ORDER3LOGS-R6-20261213; `receipts/diagfetch-r6-20261213T004424Z`,
committed at `db0ffb72`) shows:
- `job.out`: "VERIFY before OK n=123", then the STOP lines:
  - `[STOP] root rc=1 on …/code/135/nuwro_to_flat_5d.C -> cnull_p1.root`;
  - `[STOP] the UPS step (rc=4: …)`.
  rev 6's `flat()` caught it on root's rc, as designed.
- `out/cnull/cnull_p1.log`:
  - "libssl.so.10: cannot open shared object file: No such file or directory";
  - "Failed to load library …/root/v6_22_08d/Linux64bit+3.10-2.17-e20-p392-debug/lib/libTree.so";
  - `TTree::TTree` unresolved.

**Cause: a package defect.** The node and the inputs were fine.
- The sbatch set `GENIE_COMPAT=$NEW/env/genie_compat`, a dir it had just made empty, and `setup_nuwro.sh` (:31-38)
  adds only `libxxhash.so.0` there.
- The SL6 shims the UPS ROOT needs, `libssl.so.10` and `libcrypto.so.10`, are made only by `setup_genie.sh` (:48-58,
  from the MINERvA `sl6_fnal_python3` container). They live in `$HOME/.genie_compatlibs`, the default dir that MP-3b
  and the September builds used.
- The rev 6 test `test_home_and_conda_are_explicit_and_verified` asserted the `GENIE_COMPAT=$NEW/env/genie_compat`
  string, so it locked the defect in (ops-director, 2026-12-13).
- The laptop real-ROOT test runs homebrew ROOT, not the UPS ROOT, so it could not see this.

**The fix** (the director's GO to build rev 7, 2026-12-13, conditions (1)-(5)):
1. **The shim, in-job.** After the job dirs are made and before anything else, `shim()` links into
   `env/genie_compat`:
   - the two pinned real targets of `3d-unfolding/genie/pg_pins.json` `compat_libs`:
     - `libssl.so.10` → `…/sl6_fnal_python3/usr/lib64/libssl.so.1.0.1e`, sha256 `09014658…`;
     - `libcrypto.so.10` → `…/libcrypto.so.1.0.1e`, sha256 `e2d490bd…`;
     each must be a regular, unlinked file at its sha, or the job stops with rc 2;
   - `setup_genie.sh`'s four pcre names, each linked only where its target exists, as `setup_genie.sh` does (a
     skipped name is logged).

   A shim name that already exists is refused. `libxxhash.so.0` stays `setup_nuwro.sh`'s own link. The same three
   pins (libssl, libcrypto, libxxhash) are the ones the nuwro17 n2 jobs check in `$HOME/.genie_compatlibs`
   (`n2-job.sh:36`).
2. **The real-env probe**, right after the shim and before the macro staging, verify-before and C-NULL:
   - the probe's OWN copy of `setup_nuwro.sh` (`env/probe/`, as MP-3b gives each task one) is sourced with this
     `GENIE_COMPAT`, so the UPS step's `env/nuwro/` copy and its `nuwro_home_dbg` links are still made once;
   - root runs a macro that constructs a TTree, checks that `Branch()` returned a branch and that `Fill()` wrote
     bytes, and checks one entry;
   - the probe passes only if root's rc is 0, the scan for "cannot open shared object", "Failed to load library",
     "unresolved while linking" or "Failed to call" is clean (grep rc 1 only; rc 2, an unreadable log, is not clean),
     and the log has the exact marker line `PROBE TTREE OK`;
   - otherwise `[STOP] the UPS ROOT env probe failed`, exit 3.

   A repeat of this failure now costs about a minute of the job. The probe's logs (`env/probe/probe.log` and `env/probe/setup.log`) are among
   the regular files the fetch brings back.
3. **D01 sweep** of every `GENIE_COMPAT=` assignment in `*.sh`, `*.sbatch` and `*.py` on main (receipts excluded):

   | file | sets GENIE_COMPAT to | verdict |
   |---|---|---|
   | `3d-unfolding/genie/setup_genie.sh:49` | `${GENIE_COMPAT:-$HOME/.genie_compatlibs}` | OK: it fills the dir it uses |
   | `3d-unfolding/genie/setup_genie_v3.sh:37` | the same default | OK: it requires libssl/libcrypto present (:38) |
   | `3d-unfolding/genie/setup_nuwro.sh:31` | the same default | OK on its default. It is this defect when the caller redirects it to an empty dir |
   | `fd/fdbias-v2-20261130/nuwro17/n2/{n2,n2b,n2c}-job.sh`, `n2-job.template.sh`, `submit-remote{,-n2b,-n2c}.sh` | `$SHIM` = `$HOME/.genie_compatlibs`, sha-checked by `SHIM_PINS` | OK: the populated dir, pinned |
   | `binding-order3/eav139_order3.sbatch` | `$NEW/env/genie_compat` | THE DEFECT; fixed here |

   `measurement-paper/phase1/mp3b/mp3b_job.sh` sets no `GENIE_COMPAT` (the default). ops-director's own sweep
   (2026-12-13) found the same: only this package has the defect.
4. **Fresh job root** `eav139-order3-20261215`. `date -u` gave 20261213, but that root and `…-20261214` both exist
   (revs 5 and 6), so the token is `date -u -v+2d`. The old root `/pscratch/sd/j/josephrb/eav139-order3-20261214` is left untouched.
   Ops registered that root (`eav139-order3-20261214`) in the pscratch inventory (owner LR), purge-eligible after rev
   7's fetch.
5. **Re-pin + re-fence.** Both connects are regenerated: the `ROOT=` line, and the job connect's sbatch pin.
   - No JSON changed and `inputs.json` is unchanged, so the hash-binding inventory is unchanged by rev 7.
   - cov2d re-fences at the merged M before the STAGE GO.

**Tests** (`test_eav139_order3_build.py`, 73):
- **Pin checks:** the shim's pins equal `pg_pins.json` `compat_libs` (target path and sha), its container equals
  `setup_genie.sh`'s `MINERVA_CONTAINER`, and its pcre names equal `setup_genie.sh`'s list.
- **Ordering:** the shim and the probe come after the dir creation and before the macro staging, `# 1. C-INPUT`,
  `# 2. UPS env` and the first C-NULL `flat`; `setup_nuwro.sh` is copied exactly once.
- **Stub runs of the section, verbatim:** `MC` points at a fake container, the pins at its files, and a stub `root`
  fails like the UPS ROOT unless `$GENIE_COMPAT/libssl.so.10` exists.
  - A filled shim passes and leaves the four expected links.
  - Each of these STOPs before any C-NULL root call:
    - job 63095589's state (no shim lines: an empty shim dir), exit 3;
    - only libssl missing, exit 3;
    - a wrong libssl or libcrypto pin, exit 2;
    - a missing target, exit 2;
    - a linked target, exit 2;
    - an existing shim link, exit 2;
    - a probe log with "Failed to load library", exit 3;
    - a silent root, exit 3;
    - root rc 1 with the marker, exit 3;
    - a prefixed marker (`XPROBE TTREE OK`), exit 3;
    - an unreadable probe log, exit 3;
    - a directory planted at a shim name, exit 2.

  The stub run's `HOME` is an empty dir, so no `~/.genie_compatlibs` can stand in for the shim.
- **Real-ROOT test:** the probe macro the sbatch writes, under the laptop's ROOT (skipped without ROOT, allowed as
  `skipped_no_root` on the VM).
- The root-routing test now counts two root invocations: `flat()`'s and the probe's.

**Mutants:** 13 new sbatch mutants (`SHIM_*`, `PROBE_*` in `mutants_order3.py`), each assigned to a test that
kills it by behaviour where one exists.

**Runs:**
- `tests-build.txt`: 73 OK, verbose, on the laptop at `4857c1bd` (clean tree) with homebrew ROOT. The real-ROOT tests,
  including `test_real_root_runs_the_probe_macro`, RAN and passed (0 skips).
- `tests-connect.txt`: 65 OK at `d687d3fa`. `4857c1bd` changed only `test_eav139_order3_build.py`.
- The VM campaigns at `13158b3a` (86/87) and `d687d3fa` (88/89) each marked `SHIM_SSL_OFF` INVALID: with the libssl
  shim line gone, `str.index` raised in two tests, an ERROR the runner never counts as a kill. `4857c1bd` looks the
  rev 7 anchors up through `SBatch.at()`, which asserts the anchor first, so a removed anchor is a FAIL.
- `mutants-vm-r7.json`: 89/89 killed at `4857c1bd` (stage 23, build 26, label 1, sbatch 39), VM campaign
  `order3r7-mut3`, 05:18:23Z to 05:28:34Z, rc 0, clone clean after; log `mutants-vm-r7-run.txt`. The controls were build 73
  and stage 27, all OK.

**Read 6** (`reads/read6-codex-school2.txt`, codex-school2, gpt-6.2-sol, effort high, read-only, at `9e0de522`;
prompt `reads/read6-prompt.txt`, run record `reads/read6-codex-school2-run.txt`) returned RESULT: GO. Notes 1, 2 and 6
confirm the fix, the fail-closed shim and the root references.

| finding | disposition |
|---|---|
| 3 the probe's error scan let grep rc 2 fall through; the macro did not check `Branch()` or `Fill()` | FIXED: only grep rc 1 passes; the macro exits 1 unless `Branch()` returns a branch and `Fill()` writes bytes. New cases: a prefixed marker and an unreadable log |
| 4 a second source of `setup_nuwro.sh` re-runs `ln -sf` onto the `data` dir link (a write attempt into CVMFS) | FIXED without touching the pinned `setup_nuwro.sh`: the probe sources its own copy in `env/probe/`, so each copy is sourced once. The UPS step's copy line is rev 6's again |
| 5 some mutant kills came from source text or the fixture, not behaviour | FIXED: `SHIM_SSL_OFF` and `PROBE_COMPAT_HOME` now target the filled-shim run (the stub's `HOME` is empty), `PROBE_RC_IGNORED` the STOP cases; a planted directory tests the overwrite guard; new `PROBE_MARKER_SUBSTRING` and `PROBE_SHARES_UPS_COPY` |
| 6 (note) say which root the purge registration covers | FIXED: item 4 names it |

## 15. r7 job submit REFUSED by the second fence; the exempt grammar cannot name a pending array (KNOWN_ISSUES 120)

**What happened (2026-12-13).** The r7 stage passed at 19:35:58Z (members=111 refs=8;
`receipts/stage-r7-20261213T193327Z/`). The job connect's check-only run returned rc 0. The submit's first fence
(`squeue.txt`, empty) was clear at 19:39:45Z. The connect then cloned `deploy`, wrote the sbatch and `inputs.json`
at the job root, passed the remote sha check and the CPU gate (23.4 node-h left), and ran the second fence
(connect line 321, immediately before `sbatch`). By then RS5's validation jobs were pending:
`63124004|ensll5d_validation_first`, `63124005_[0-4%5]|ensll5d_validation_main` and
`63124007_[0-4%5]|ensll5d_validation_repeat`. The fence refused with rc 5 at 19:43:30Z and no job was submitted
(`receipts/job-r7-20261213T193931Z/squeue-2.txt`, `squeue-fence-2.txt`, `console.txt`). The cov2d window was opened
with an empty exempt list, because RS5 had nothing queued at the first fence. The fence worked as designed.

**The design gap.** The fence (connect lines 168–181) compares each squeue row's `%i|%j` with the exempt pairs
exactly. The exempt grammar (line 95) accepts only `^[0-9]+(_[0-9]+)?:name`. A pending array is listed by squeue as
one row, `63124005_[0-4%5]`, so no allowed entry can match it. While RS5 (or any lane) has a pending array, an
order3 submit can never pass its fence, even with the cov2d ack naming those jobs. A running array is listed per task
(`63124005_0`), which the grammar can name.

**Fix options (owner LR + cov2d; due before the next order3 attempt):**
1. Widen the grammar to admit squeue's pending-array form, `^[0-9]+(_\[[0-9,%-]+\])?:name` as well as `_[0-9]+`, and
   keep the exact match. The ack must then name the literal row squeue prints, which changes as tasks start.
2. Match by the array base id: an exempt `63124005:ensll5d_validation_main` covers every row whose id is
   `63124005` or starts with `63124005_` and whose name matches. The ack names one stable pair per array.
Option 2 is the simpler one for cov2d to write. Either needs a test with a pending-array stub row, a mutant, and a
director sha GO, because the connect is a launch driver.

**State left at the job root.** Line 271 refuses a submit while `deploy`, `inputs.json` or the sbatch exist at
`/pscratch/sd/j/josephrb/eav139-order3-20261215`, and the refused run left all three. A cleanup of exactly those three
literal paths needs its own director GO. It must refuse if it would touch `staged/` or `STAGE-PASS.txt`, and it must
not run inside an RS5 window. The stage stays valid (director, 2026-12-13).

**Why RS5's jobs appeared: two overlapping cov2d windows.** cov2d's window ledger (`~/.cov2d/window-ledger.tsv`,
lines 817–825 as of 19:52Z) shows `ACK-COV2D-ORDER3JOB-R7-20261213T193909Z` OPEN at 19:39:09Z (families
`eav139_order3`). While that window was still open, cov2d opened `ACK-COV2D-RS5SUBMIT-20261213T194058Z` at 19:40:58Z
for ens-build (families `ensll5d_validation_first,_main,_repeat`). RS5 registered 63124004, 63124005 and 63124007 at
19:45:30Z, and our window was released at 19:46:53Z. Each connect fences on every job of ours, so two windows open at
once can refuse each other. A third fix, at the window level: **cov2d does not open a submit window while another
submit window is OPEN, unless that window's ack lists the other's families as exempt**, which also needs the array
grammar above. The grammar fix alone does not prevent the race, because our ack was written before RS5's window
existed.

## 16. Rev 8: exemptions by job or array BASE id (KNOWN_ISSUES 120)

**The change** (agreed with cov2d, 2026-12-13; cov2d's registry and `release --register` record arrays by base id).
`EAV139_EXEMPT_JOBS` accepts `BASE:name` only, where BASE is a job id or an array's base id. The fence maps an squeue
row's id `BASE`, `BASE_N` or `BASE_[digits , % -]` to BASE and needs the name to match exactly. A row with any other id
form, for example a heterogeneous component `BASE+0`, is never exempt. Two new generator blocks replace template
spans 71–79 (the D2 grammar) and 156–162 (the fence matcher). Both are pinned in `SPAN_PINS` and the harness's
`PINNED_SPANS`; the kept template lines go from 279 to 263. The stage connect is byte-identical (`8d6216aa…`). The
job connect's sha256 is `01db69a8879984ca597106d03cbdcb4a609b410f97a6f6e2d343d24eae6cb8d9`.

**Window level (cov2d, 2026-12-13).** cov2d no longer opens a second submit window while one is OPEN, unless each
ack carries the other's families as exempt. In practice it serializes: the second ack is built from the registry
after the first window's REGISTER.

**Tests** (`test_connect_order3.py`, class `TestSubmit`):
- `test_fence_exempts_a_pending_array_by_its_base_id`: r7's three RS5 rows replayed with the base-id ack; both
  fences pass and exactly one `sbatch --parsable` runs.
- `test_fence_exempts_running_tasks_by_base_id`.
- `test_fence_base_id_refusals`, eight rows each refused 5 with no sbatch: unlisted; base matches but name differs;
  a longer id that starts with the base; a shorter id the base starts with; `_x`; `_[a]`; `+0`; one listed array
  beside an unlisted one.
- `test_exempt_grammar_is_base_id_only`: task form, range form, empty name, empty id and an `eav139_` name each
  refuse 3 before any call.

**Mutants** (jobc): FENCE_EXACT_ONLY, FENCE_NAME_IGNORED, FENCE_ANY_SUFFIX, FENCE_BRACKET_ANY, GRAMMAR_TASK_OK,
GRAMMAR_NAME_EMPTY. Run at `8e1dc17d` on the laptop (ops self-gated slot), 20:32:54Z to 20:48:06Z, rc 0: control 67 tests OK, **6/6 killed**, each by an assertion FAIL of its named test (`mutants-connect-ki120.json`, `mutants-connect-ki120-run.txt`, which records an overlap with fs4's mutants; no kill was by a timeout or timing assert).

**Before the next order3 submit:** the director's sha GO for this connect; the r7 cleanup
(`cleanup-r7/o3r7-cleanup.sh`) under its own GO; a fresh OUT; a new cov2d window whose ack lists any live foreign
jobs as `BASE:name`.

## 17. Rev 9: the connects run on a Linux fleet host (order3 portability, the director's ruling 2026-12-14)

**Why.** The laptop sleeps, so the NERSC lanes moved to omni-fleet (Linux). The director put the order3 part of the
fleet portability sweep into #2166, LR's, so that the KI 120 change and the port cannot conflict. A fleet run of
`test_connect_order3.py` at `5747edc6` refused at `setUpModule` (macOS only). Both connects also started
`/usr/bin/caffeinate` unconditionally (template lines 129–137).

**The change.**
- pmset and ioreg already ran only inside the Darwin arm of the rendered fleet power predicate (#2167), so they are
  unchanged.
- A new generator span, AWAKE, replaces template lines 129–137 in both connects. It is pinned in `SPAN_PINS` and
  `PINNED_SPANS` (sha256 `6118459d…`) and dispatches on `/usr/bin/uname -s`:
  - Darwin: the template's lines 130–136, byte for byte.
  - Linux: a no-op, reached only if POWER is the predicate's `power: fleet <host>`; otherwise it refuses with rc 3.
    `CAF=$$`, so ssh_live's and the later `kill -0 "$CAF"` checks hold for the script's life.
  - Any other OS, or a failed uname: refuse 3.
- Kept template lines: job 263 → 254, stage 95 → 86.
- `o3r7-cleanup.sh` is unchanged (`dc8732f2…`). Its `PY=/Users/josephbailey/miniconda3/bin/python3` and
  `LEDGER=/Users/josephbailey/.cov2d/window-ledger.tsv` resolve on omni-fleet through the bind mount
  `/dev/sda1[/home/agent]` on `/Users/josephbailey` (same dev:inode). So its ledger is `/home/agent/.cov2d/window-ledger.tsv`,
  which matches cov2d's provisional fleet path.
- certleft has no `date -j`: it parses `ssh-keygen -L` with python3, which is the same on Linux, and the harness cert
  covers it. `shasum` is `/usr/bin/shasum` on the fleet.
- `umask 077` was already the first command of all three launchers, before any mkdir (D01, director 2026-12-14);
  it is now tested.

**Tests** (`test_connect_order3.py`):
- `setUpModule` accepts macOS with caffeinate, or a Linux host that the COMMITTED predicate helper
  (`fleet-power/power_linux.sh`, sourced on this checkout's HEAD) passes, with strace present.
- On Linux the pmset, ioreg and caffeinate stubs only record a run and fail, and `Rig.run` asserts after every case
  that none ran.
- Class `TestPortability`:
  - no pmset/ioreg/caffeinate token in any Linux arm, and every line that runs one sits by position inside a Darwin arm
  - the AWAKE Darwin arm equals template lines 130–136
  - the AWAKE block is identical in both connects and equals the generator's
  - the Linux arm refuses every POWER but `power: fleet <host>`
  - dispatch through a fake uname, with a caffeinate stand-in: an unknown OS, an empty name, a failed uname, and
    Darwin without a live keep-awake each refuse 3
  - `strace -f` execve traces of full stage, submit and fetch runs show no pmset/ioreg/caffeinate exec or attempt, and
    every ssh exec'd is the stub; a control proves the detector catches each tool
  - the full launchers against a disposable checkout whose committed allowlist drops this host refuse 3 with no ssh
    and no OUT
  - umask before any mkdir, and OUT 0700 with group/other-free files under an inherited umask 0002
  - a Darwin-only caffeinate case
- Linux at `003d5f0f`: TestPortability 11 tests OK (1 Darwin skip).
- DerivedDiffs compares `render_power.apply(build)` with the committed connect. The raw comparison had failed since
  #2167 rendered the predicate in; it only ever ran on macOS.

**Mutants** (8 new; the connect set is now 69): AWAKE_LINUX_NO_PREDICATE, AWAKE_LINUX_LOOSE, AWAKE_CAF_EMPTY,
AWAKE_ANY_OS, AWAKE_UNAME_FAIL_OPEN, AWAKE_STAGE_DRIFT, UMASK_OFF_JOB, UMASK_OFF_STAGE. The fleet slot run records
are `mutants-connect-fleet.json` and `-run.txt`.

**Read 7** (`reads/read7-codex-school2.txt`, codex-school2, gpt-6.2-sol, effort high, read-only, at `86167362`;
prompt and packet manifest `reads/read7-prompt.txt`, run record `reads/read7-codex-school2-run.txt`; its attempt 1 was
void, with no file read) returned VERDICT: FAIL. Dispositions:
1. BLOCKER, the xtrace proof misses nested and child execs: FIXED. An strace -f execve trace with failed attempts
   included, a detector control, and a caffeinate marker stub.
2. BLOCKER, no full-launcher refusal test and no call assertions: FIXED.
   - The allowlist-exclusion test covers stage, submit and fetch: rc 3, zero ssh, no OUT.
   - The positive runs assert stub ssh calls and cover fetch.
   - Network isolation is not available: `unshare -rn` fails (`write failed /proc/self/uid_map: Operation not
     permitted`). The exec trace's "every ssh is the stub" covers an absolute-path ssh regression instead.
3. MAJOR, a window between `kill -0 "$CAF"` and the ssh exec: NO CHANGE, pre-existing. Darwin has had the same window
   since the binding 3 template, and the Linux arm inherits it unchanged: a launcher killed after the check leaves at
   most the one ssh command it had already forked. This is for the director as a family item, not this port.
4. MAJOR, the fake-Darwin case could start a real caffeinate: FIXED (a stand-in replaces it).
5. MAJOR, the class-level scoring and the umask mutants run on HEAD: NO CHANGE, the premise does not hold.
   `mutants_order3.py` commits each connect mutant in its clone before the run ("the harness runs the connect from a
   clean clone at HEAD: commit it"). A kill counts only on a FAIL of the NAMED test with no ERROR, and SKIPs are
   recorded per test in the JSON.
6. MAJOR, setup re-implements the predicate: FIXED (the committed helper is sourced). A setup refusal fails the
   control, and the runner then exits 3 for the whole run, which is fail-closed.
7. MAJOR, an unchecked `date -u … > "$OUT/start_utc.txt"`, and the cleanup's `start.txt` group status: NO CHANGE,
   pre-existing kept template line and approved cleanup bytes. Both are record-only. OUT was made by the line before
   (`mkdir`, not `-p`), so `set -C` cannot trip, and no gate reads either file. This is for the director as a family
   item.
8. MINOR, AWAKE's own uname runs after `mkdir OUT`: NO CHANGE. A failure refuses (fail-closed), and an OUT left by a
   refusal is the norm for every post-mkdir refusal. AWAKE stays independent of the rendered block's variables. The
   POWER-provenance part is covered by #2's full refusal test.
9. MINOR, the content-based placement check and StopIteration errors: FIXED (placement by position, the exact
   Darwin arm, assertion failures).

**Read 8** (`reads/read8-codex-school2.txt`, codex-school2, gpt-6.2-sol, effort high, read-only, a delta read at
`003d5f0f`; prompt and packet manifest `reads/read8-prompt.txt`, run record `reads/read8-codex-school2-run.txt`)
returned VERDICT: FAIL with 10 items. The fixes are in `4101e101`. The director then capped the reviews (no read 9):
each item is proven by the named test or mutant below, run on the fleet at `4101e101`.

**Egress.** `unshare -rn` is not permitted on omni-fleet. The traced runs instead deny the network to the whole
process tree: `strace -f -ff -qq -xx -e trace=execve,execveat,connect,sendto,sendmsg
-e inject=connect,sendto,sendmsg:error=ENETUNREACH`. The director accepted this as the stand-in for a network
namespace (2026-12-14). It supersedes the read 7 #2 note above that network isolation is not available.

**Item → proof** (reads 7 and 8 share the numbering; a read 8 item is its delta review of the read 7 item):

| # | Item | Disposition | Proven by |
|---|---|---|---|
| 1 | The exec trace can miss split, escaped or `execveat` records | FIXED (`-ff` one file per process, `-xx` exact paths, `execve`+`execveat`; `execs()` fails on any exec line it cannot parse) | `test_exec_trace_control_detects_forbidden_tools`: a failed attempt at an absent path containing a space is seen; the same `assert_no_forbidden_exec` rejects the control's trace; an unparseable record fails |
| 2 | Any three ssh calls pass; no egress denial | FIXED (each mode's own ssh steps in order, `MODE_CALLS`; egress denied by strace inject, any non-injected network call fails) | `test_linux_runs_exec_no_macos_tool` (stage, submit, fetch); `test_linux_host_not_in_the_allowlist_makes_no_call` (rc 3, no ssh exec, no OUT, under the same trace) |
| 3 | The window between `kill -0 "$CAF"` and the ssh exec | ACCEPTED by the director as pre-existing (2026-12-14) | KNOWN_ISSUES 122, owner LR, due 2026-12-20 |
| 4 | The control could start a real `/usr/bin/caffeinate` | FIXED (the control and the dispatch case use a stand-in; no real caffeinate path is run) | `test_exec_trace_control_detects_forbidden_tools`, `test_awake_dispatch_by_os_fails_closed`; mutants `AWAKE_ANY_OS`, `AWAKE_UNAME_FAIL_OPEN` |
| 5 | The mutant scoring and the umask mutants might run on HEAD | NO CHANGE: the runner commits each connect mutant in its clone, and a kill needs a FAIL of the named test with no ERROR. The named test passes at the unmutated head (`tests-connect.txt`), so a FAIL can only come from the mutated bytes | `mutants-connect-fleet.json` (68 of 69) and `mutants-connect-fleet-fence.json` (FENCE_RECHECK_OFF): the per-mutant verdict and named test for all 69, the 8 new ones included |
| 6 | Setup sources working-tree bytes; status lost; marker optional | FIXED (`predicate()` sources the helper as committed at HEAD under `env -i`, propagates its status, requires exactly one `PP-POWER` marker) | `setUpModule` refuses otherwise, and the runner then exits 3 for the whole run; mutants `AWAKE_LINUX_NO_PREDICATE`, `AWAKE_LINUX_LOOSE`, `AWAKE_CAF_EMPTY` (named test `test_linux_awake_needs_the_fleet_predicate_pass`) |
| 7 | Record-only receipt writes are not status-checked | ACCEPTED by the director as pre-existing (2026-12-14) | KNOWN_ISSUES 123, owner LR, due 2026-12-20 |
| 8 | POWER could be overwritten after the predicate | FIXED (new test) | `test_linux_awake_records_this_runs_predicate`: this host's committed label is changed and a conflicting POWER inherited; `awake.txt` must hold the new label |
| 9 | Arm boundaries and exempt diagnostics too loose | FIXED (each arm ends at its own plain `;;`; exempt diagnostics match complete lines; a wrong Darwin arm count is an assertion failure) | `test_linux_arms_name_no_macos_tool`, `test_awake_darwin_arm_is_the_template_lines` |
| 10 | A missing or short `awake.txt` raised instead of failing | FIXED (presence and line count asserted first) | `test_linux_awake_records_this_runs_predicate` |
| D01 | umask before any mkdir | already in place; now tested | `test_umask_077_comes_before_any_mkdir`, `test_outputs_are_private_under_an_inherited_umask_0002`; mutants `UMASK_OFF_JOB`, `UMASK_OFF_STAGE` |
| — | The AWAKE span must be the same in both connects | new test | `test_awake_span_is_one_and_the_same_in_both_connects`; mutant `AWAKE_STAGE_DRIFT` |

**Fleet slot runs** (ops slots, nice 19, OMP/BLAS threads 1, `/usr/bin/python3` 3.12.3, omni-fleet, 8 CPUs):
- At `4101e101`, `tests-connect-fleet.txt`: 81 tests, OK (1 Darwin-only skip), 287 s. In the same slot the mutant control then refused in the
  runner's own sparse clone, so no mutant ran (`mutants-connect-fleet-refused.json`). Since #2167 the generator imports
  `docs/orchestration/fleet-power/render_power.py`, and the runner's SPARSE list did not carry it (9 ERRORs). The control
  also counted the Darwin-only SKIP as not OK.
- `2a2c4410` changed only `mutants_order3.py`: SPARSE carries `fleet-power/` and `fleet-hosts.txt`, and the control
  accepts that one SKIP, only off Darwin, as it already did for the real-ROOT one. The connects and the tests are
  unchanged.
- At `2a2c4410` (a second ops slot), `mutants-connect-fleet.json` and `mutants-connect-fleet-run.txt`: the control 81 tests OK (the Darwin skip accepted and recorded); 68 of 69 killed. FENCE_RECHECK_OFF was INVALID (an ERROR, not a FAIL, in `test_fence_exempts_a_pending_array_by_its_base_id`).
- That ERROR was a test bug of rev 8 (KI 120): the base-id test read `squeue-fence-2.txt` without checking that it
  exists, and FENCE_RECHECK_OFF removes that fence. The KI 120 laptop run covered only its 6 named mutants; the last
  full run (`03f080a5`, before KI 120) killed FENCE_RECHECK_OFF. `dcf1c8cd` asserts that the record exists first (a
  FAIL, not an ERROR).
- At `dcf1c8cd` (a third ops slot, a 690 s cap), `mutants-connect-fleet-fence.json` and `-fence-run.txt`: the control
  passed again (the full suite at the final test bytes), and FENCE_RECHECK_OFF was killed (`test_fence` FAIL, +3, no
  ERROR). **The connect set is 69/69 on the fleet.**
- The runner's clone is a sparse git checkout, not a copy, and carries `docs/orchestration/fleet-power/` whole
  (DIR-RULING-MIRROR-FLEETPOWER-20261214). A mutant whose anchor does not occur exactly once is INVALID, never
  killed.

**The fleet EAV139_LOG** (the director's ruling and approval, 2026-12-14): `eav139-log-seed-20261214/`. 17 jobs, from
the committed sacct census: 9 lines byte-identical to committed log lines, and 8 `SEED-GAP` lines naming their committed
source line. `check_eav139_seed.py` gated the install: every job terminal in a committed record, every eav139_ job in
those records seeded; 12 plants refused. It is installed at `/home/agent/eav139-fleet/EAV139_LOG.txt` with the draft's
sha256. The laptop log, reconciled later, is equal on all 17 (`reconcile-laptop.txt`).

**KNOWN_ISSUES 122 and 123** record read items 3 and 7 (pre-existing, accepted by the director for this launch).

## 18. Rev 10: the job on one m3246_g gpu node (the director, 2026-12-15)

The director (2026-12-15, answering Joseph's question why the CPU-blocked items cannot run on GPU nodes): the order 3 r7
JOB and the 2k prep job leave the m3246 CPU allocation. A DRAFT, not run; it goes to the director as shas and diffs
before any mutant run, then suites, targeted mutants, CI and a GO.

- **The job script** binds `-A m3246_g -C gpu -q debug -N 1 --gpus-per-node=4 --exclusive`: the form every m3246_g job
  in this repo uses (the LL5D and refree logins; the refree smoke's sacct shows QOS `gpu_debug`, partition `gpu_ss11`,
  `gres/gpu:4`). The job uses no GPU: its steps are single-core macros and the conda driver (8 threads), which one
  64-core, 256 GB gpu node holds. The director named `--gpus=0/--gres=none` (the E witness and LL5D precedent);
  `--gres=none` is the LL5D logins' `srun` step flag, and an sbatch with no GPU request on `-C gpu` (the E witness) has
  no sacct record here, so the proven request is used. This job has no `srun` step.
- **The gate**: binding 3's CPU-balance gate (template lines 285-309, pinned in SPAN_PINS) becomes the pilot logins'
  m3246_g rule (`login_refree.sh:64-66`): iris's single parseable `m3246_g` row; the job script must bind exactly
  `#SBATCH -A m3246_g` and `#SBATCH -C gpu`; the HELD node-h (LIMIT_S / 3600 × `#SBATCH -N`, 0.50) must be at most half
  of (Allocated − Charged). It writes `gpu-balance.txt` and refuses 7 `gpu balance: …`.
- **The fetch** wants one sacct row COMPLETED 0:0 `gpu_debug` `m3246_g`.
- **The fallback**: the CPU path is this package before rev 10 (`git revert` of the rev 10 commits). A runtime flag would
  need a second job script and a second gate under the same pins, which is not cheap; the 2k package follows the same
  way (its PARENT_SHA256 pins this connect).
- Tests: GPU-gate pass, refusal (half, missing, doubled, garbled, no m3246_g row) and edge cases through the rig; the
  gate's own program on planted job scripts (CPU account, no account, CPU node, no constraint, a second account, two
  `-N`, none); the fetch refuses the CPU row (`debug`, `m3246`). Mutants: QOS_ANY re-anchored; ACCOUNT_ANY,
  GPU_HALF_OFF, GPU_ROW_CPU, GPU_BINDS_OFF, GPU_GATE_RC (jobc); ACCOUNT_CPU, CONSTRAINT_CPU, NO_EXCLUSIVE (sbatch).
- **The targeted run** at `2d3f1262` (ops slot 2, the director's authorization 12-15): r1 stopped at its census
  (a census defect: the runner counts unique method names, and two names are defined twice since before rev 10); r2,
  with the census fixed, killed 15/15: order 3 connect 6/6, job script 3/3, 2k 6/6.
  `receipts/mutants-gpu-2d3f1262/` (README.txt, r1/, r2/).

## 19. Rev 11: job 63352965 FAILED at C-NULL; C-NULL becomes MP-3b's C1 (DIR-RULING-ORDER3-R11-20261217)

**What happened.** The r7 JOB (GO 2, DIR-GO-ORDER3-R7-JOB-20261216) was submitted at 09:27Z on 2026-12-17 as
`63352965`. It FAILED 3:0 after 110 s on `nid002868`. The fetch (DIR-OK-ORDER3-R7-FETCH-20261217) is
`receipts/fetch-r7-20261217T093524Z/`, and its `DIAGNOSIS.txt` has the detail. Everything before C-NULL passed:
`ENV PROBE OK` (rev 7's shim held), both macros at their pins, `VERIFY before OK n=123`. Both 135 re-flattens ran with
rc 0 and the right counts (250000 and 100000 events). The job then stopped at
`[STOP] C-NULL FAIL p1 8d1c9f78…  cnull_p1.root`: the fresh file's whole-file sha256 was not the frozen file's.

**Cause: the check was misspecified, and it could not pass.**
- Rev 1-10 compared the fresh file's whole-file sha256 with the frozen file's.
- Their basis was premise P3 (`../scoping-order3/ORDER3-PREMISES-20261211.md`), which called MP-3b's control C1 "bitwise".
- C1 compares branches. `mp3b_build.py` `converter_control` checks twelve branches with `np.array_equal` and `nTotal`,
  and its record (`state/measurement-paper/phase1/mp3b/runA/out_r2/build_k0/mp3b_build.json` `stages/C1_converter`)
  passed on that basis.
- MP-3b's own re-flattened files had other file digests than the frozen ones:
  `state/measurement-paper/phase1/mp3b/runA/gen/output_sha256.txt:61-62`, `flat5d_C12_p1.root` `bfb84479…` against the
  frozen `385d5ba6…`, and `flat5d_C12_supp.root` `a4c21e38…` against `2a4ad552…`.
- No earlier job reached this compare with a real file. Rev 5/6 wrote no file; rev 7 stopped at libssl. The tests used
  synthetic files.

**Rev 11 (the director's conditions a-e):**
- **(a) The compare.** The driver's new `cnull` mode (`eav139_order3_build.py`, `C1_BRANCHES`, `c1_read`, `c1_compare`,
  `cnull`) runs in the conda `root_6_28` env, which is the env MP-3b ran C1 in (`mp3b_job.sh:103-111`). It uses PyROOT's
  `RDataFrame("nuwro_obs").AsNumpy` and `nTotal`, as `converter_control` does.
  - The twelve branches are named in code: `cc pt pz eavail W weight Enu Q2 q0 q3 dyn hitnuc`. A test holds them equal to
    the C1 record's keys, to `mp3b_build.py`'s `FLAT_BRANCHES` and to the 135 macro's `Branch()` calls.
  - Both files must hold those twelve, at least one entry and equal `nTotal`. Further branches are recorded in
    `cnull.json`, not gated (read 1, item 3: C1 proved the twelve, not the frozen files' whole schema).
  - Every PyROOT failure (open, no tree, no `nTotal`, a missing column, the import itself) is a `Stop` naming the file,
    so the job prints `[STOP] C-NULL FAIL <p1|supp>: ...` and never a bare traceback (read 1, item 7).
  - Each FROZEN reference keeps its whole-file digest check, before ROOT opens anything.
  - It writes `cnull/cnull.json` (never over one) with every per-branch result and both files' digests. It prints the
    same `C-NULL PASS p1 <ref> supp <ref> <UTC>` line, so the fetch's evidence check is unchanged.
- **Fail-fast order.** The order is: the 135 flatten (UPS, `env/nuwro`), then `cnull` (conda), then the 139 flatten
  (UPS, from its own copy `env/nuwro139`, made with the other job dirs).
  - Read 6 still holds: each copy of `setup_nuwro.sh` is sourced once.
  - A C1 failure stops the job about 2 min in, before any 139 work. A test runs steps 2-2c verbatim with stubs and checks
    this: a C1 failure leaves no 139 call; a pass makes the nine.
- **(b) Real-input premise.** The receipt is MP-3b's C1 record: runA, a re-flatten at `bfb84479…` that is C1-equal to
  the frozen `385d5ba6…` (and the supplement `a4c21e38…` to `2a4ad552…`).
  - That was the same macro (`01e89fb2`), the same `setup_nuwro.sh` (`15007d6f`), the same raws and the same conda env,
    on `nid004146`, 2026-10-20.
  - THIS job's UPS re-flatten has NOT yet been shown C1-equal. The rev-11 job is the first real test, and it stops right
    after the compare.
- **(c) A real pair, locally.** None is reachable. The fleet holds no flat, raw or cnull ROOT file (a find over
  /home/agent, /srv, /data, /mnt, 2026-12-17), and it has no ROOT, PyROOT or uproot. The r7 `cnull_p1.root` stays on
  NERSC, because the fetch tars no `*.root`. Cleanup 2 keeps that pair (see below), so a real C1 probe stays possible.
  - The tests run the compare on numpy arrays behind a stand-in for PyROOT's interface. They test the logic, not the
    premise.
  - The laptop's homebrew ROOT is not reachable from the fleet.
- **(d)** The D01 sweep of the other launch packages is a separate record (due 2026-12-18T12:00Z).
- **(e)** A HIGH-floor second read of the launch diff before the GO, through ops' reader tiers.

**Read 1** (`reads/read9-codex-school-r11/`: codex-school gpt-6.2-sol, effort high, on `4790a207`, 2026-12-17T10:00Z; prot check CLEAN,
P01 PASS). VERDICT: UNSAFE, 9 findings. Dispositions:
1. BLOCKER, two invalid mutants. FIXED. `CNULL_NO_NTOTAL_OK` raised AttributeError and `CNULL_RECORD_OVERWRITE` hit
   O_EXCL's FileExistsError, so both were ERRORs. `c1_read` now tests `nTotal` after the read, the O_EXCL open's error
   is a `Stop`, and the record test asserts ROOT never opened. The same pass found three more ERROR mutants the read did
   not name (`C1_NAN_UNEQUAL`, `CNULL_SUPP_SKIPPED`, `ENV139_SHARED`). The pass-expecting tests now turn any exception
   into a FAIL (`passing()`, `stop_of()`, `find` for the ordering asserts). All 19 C1/CNULL build rows and the 4 rev-11
   sbatch rows were spot-checked on a scratch copy against their test classes: each a FAIL, no ERROR. The full run is
   the slot's.
2. MAJOR, the cleanup deleted the real r7 pair. FIXED. Cleanup 2 moves `cnull/` whole to a kept dir. A C1 probe on it
   is a separate director decision.
3. MAJOR, the exact branch set. FIXED, as above: the twelve must be present; extras are recorded.
4. MAJOR, the cleanup's unverified contents and squeue gap. FIXED. The dry's inventory digest binds the run, deploy's
   git status (ignored and untracked included) is printed, and squeue is checked again just before the first change.
5. MAJOR, the ledger regex. FIXED. Fields are parsed as `key=value`, the lane is compared exactly, families are split on
   commas and matched by prefix, and an unparsable OPEN row refuses.
6. MAJOR, the submit wrapper's pin. OPEN until the GO package. A new submit driver pins the final connect sha and goes
   to the director by sha before it runs; the r7 `fetch.sh` is not reused for the submit.
7. MINOR, PyROOT exceptions. FIXED, as above, with tests for a raised open, an AsNumpy missing column and a failed import.
8. MINOR, a partial removal after exit 6 or 9. FIXED (documented). The run prints `REMOVING` before its first change; a
   failure after that line is reconciled read-only under its own GO, never by a rerun.
9. MINOR, apparent bytes. FIXED. Apparent and allocated bytes are both reported; ops' projection uses allocated.

The same fixes found two SBatch assertions that were already failing at `4790a207` (the conda-step count and the
`GENIE_COMPAT` count, both now 3 with the cnull and 139 steps). They are fixed here, before any slot run of the suite.

**Slot run at `67df89cf`** (ops OK 10:18Z, fleet): tests rc 0 (build 93 OK, connect 85 OK, generator and login-pins
OK); mutants `--only build,sbatch` 90/91. `CNULL_IMPORT_UNWRAPPED` was INVALID: `stop_of()` failed inside its `except`,
so the chained traceback started a line with `ModuleNotFoundError`, which the runner reads as a broken module. Both
helpers now fail outside the `except`. The read record moved to `reads/read9-codex-school-r11/`, so the outside-reads
gate finds `p01-filter.txt` beside the report.

**Connect.** Regenerated: only the two FILES_SHA lines (the driver, the job script) change. The stage connect is
byte-identical. The `login-pins.txt` ACTIVE-FILES line follows.

**Cleanup 2** (`cleanup-r7/o3r7-cleanup-2.sh`, the director's item 3).
- It removes what the submit and the job left, so the connect's job-root check can pass. That is `deploy`, the
  sbatch, `inputs.json`, `binding-files.sha256`, `verify-before.json`, `code/`, `env/`, `tmp/`, `gen5d/` and
  `gen5d_fluxfix/`. It MOVES `cnull/` to `/pscratch/sd/j/josephrb/eav139-order3-r7-cnull-20261217/` (read 1, item 2).
- It names literal paths only, and makes one ssh. Every target is identity-checked first: the deploy HEAD = M
  `57fc46c0`, and the five files at their receipt digests, `cnull_p1.root` included.
- `staged/`, `STAGE-PASS.txt`, `stage/` and the job outputs stay. The staged fingerprint is taken before and after.
- `dry` prints apparent and allocated target bytes (ops' projection uses allocated) and an inventory digest, which the
  run must be given (`CLEANUP_INVENTORY`). The detail is in `cleanup-r7/README.md`.
- Its squeue and ledger RS5 fences match the prefix `ensll5d`. The r7 cleanup's `ensll5d_` missed today's
  `ensll5ddbg_rerun`, and a test case now covers it.
- It runs under its own GO (`DIR-GO-ORDER3CLEAN-2-YYYYMMDD`) and a cov2d window.

