# EAVAIL139 order 3 binding (r1, 2026-12-12): the A9 generator grids at 139.57 MeV, from STAGED inputs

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
- **Unchanged since the September build:** `gen_to_xsec5d.py` is `1608acd5…`, which is `gen5d-build.json` `code.files`.
- **Changed, and only in the constant:**
  - `genie_to_xsec3d.py` and `gibuu_to_xsec3d.py` (2953727f, then 1f4f8920 for genie_to_xsec3d):
    `MASS_PI = 0.13957`;
  - `nuwro_to_flat_5d.C` (2953727f): `MPI = 0.13957`, macro `f4d79dac…`. Its parent, `01e89fb2…`, is the 135 macro
    of `gen5d-build.json`.
  - `git diff` of each commit on these files shows only the constant line and its comment. GiBUU's E_avail in the
    supplement reads `gib3d.MASS_PI` (`gen5d_flux_supplement.py:465`).
## 3. The job root, and the two connects

`NEW = /pscratch/sd/j/josephrb/eav139-order3-20261213` (a label fixed in `make_connect_order3.py`, not a date promise).

**The STAGE connect** (`eav139_order3_stage_connect.sh stage OUT M`). It submits no job. It runs on a Perlmutter
LOGIN node through `saul.nersc.gov`, not on a DTN: the RSN kit's DTN probe (2026-11-12) found no `hsi` on dtn01, and
`htar` is user-blocked on login (`probe-htar-20261206`). The HPSS verb is `hsi -q "get <local> : <HPSS path>"`
(`/usr/bin/hsi`), run in the login environment, because hsi reads its token from `~/.netrc` (the `env -i HOME=/tmp`
wrapper of the other calls would hide it).
1. Local gates, power, cert (7200 s), caffeinate: binding 3's reviewed code, kept verbatim (§8, DerivedDiffs).
2. A preflight that writes nothing: exactly one `loginNN` host line; hsi, GNU tar, sha256sum, stat, find, readlink and
   `/usr/bin/python3` present; `hsi -q 'ls -l <tar>'` lists the archive once at its recorded 7463485440 bytes
   (`hpss-stdout.txt`, section `hsi-ls-after.txt`); and `test ! -e NEW && test ! -L NEW` holds.
3. showquota: binding 3's rule verbatim, with `NEED_BYTES` = the stage's bound (§7).
4. `mkdir -m 700 NEW` (never `-p`; umask 077), then `NEW/stage-in/` with the three committed lists:
   `stage-members.txt` (111 tar members), `stage-hpss.sha256` (their pinned digests, as `staged/<member>`),
   `stage-scratch.tsv` (the 8 validation references, each with its scratch sources in order).
5. `eav139_order3_stage.sh`, sent by `bash -s` with ROOT, the three lists' sha256s, the tar's sha256 and its HPSS path
   as arguments. It (set -C, umask 077, LC_ALL=C, `unset PYTHONPATH`):
   - refuses unless the host is a login node, no Slurm job is set, the tools exist, the lists are at their shas and
     agree (111 members; 8 references disjoint from them, every name a plain relative path);
   - **refs first** (class (a)): for each of the 8, tries its sources in order: lstat, then an `O_NOATIME|O_NOFOLLOW`
     read, sha256, the size/atime/mtime unchanged, an `O_EXCL` write to `NEW/staged/...`. It writes `stage/refs.json`
     (every attempt's stat and result, and the RETENTION GAP line, §9). Any reference with no good source STOPs before
     HPSS is touched;
   - **the tar** (condition (1)): `hsi -q "get NEW/stage/<tar> : <HPSS path>" < /dev/null`; its sha256 must be
     `3352e242…` or it is removed and the stage STOPs; a Python tarfile pass over the WHOLE archive refuses it if ANY
     member has an absolute name or a `..` component, or is a link or special file, and requires each named member
     to be exactly one regular file; then
     `tar -xf … --no-recursion --keep-old-files --no-same-owner --no-same-permissions --files-from stage-in/members.txt`
     into `NEW/staged/`; `sha256sum --strict -c` over all 111; no links under `staged/`; the file count is 111 + 8;
   - removes the fetched tar (a literal path under `NEW/stage`), writes `NEW/STAGE-PASS.txt` = `STAGE PASS`, and prints
     one `STAGE PASS <utc> members=111 refs=8 tar=<sha>` line. Exit 9 on any STOP.
6. The connect fetches `refs.json` and `stage.log` (also on a STOP), refuses 8 on any `[STOP]` or nonzero rc, then
   requires exactly one `STAGE PASS` line, `STAGE-PASS.txt` saying `STAGE PASS`, and 8 copied references.

**The JOB connect** (`eav139_order3_connect.sh submit OUT M` / `fetch JID OUT M`). It submits ONE `debug` job
(`eav139_order3`, 1 node, 00:30:00). Binding 3's submit gates are kept: the squeue/sacct fence (twice), showquota,
symlink-component and existence checks, the PURGE-AGE stat-only listing, `sbatch --test-only`, the remote sha256 of
every pinned file, the CPU-balance gate, the log append, and (cov2d's rev 13 release) one `SUBMITTED-ROW` squeue line
naming the job id and name. What order 3 changes:
- the checked paths are `NEW`, `NEW/STAGE-PASS.txt`, `NEW/staged` and A1; the purge-age set is A1 plus every staged
  copy (120 paths);
- before the deploy clone, the remote requires `STAGE PASS`, `staged/` not a link, and no `deploy/`, `inputs.json`,
  `gen5d/`, `gen5d_fluxfix/` or job script yet; then `git clone` + `checkout M`, clean;
- `inputs.json` is written with `set -C` after `test ! -e`, and is part of the remote digest check;
- fetch: QOS `debug`; a tar of the small files only (`verify-*.json`, `order3-receipt.json`, `STAGE-PASS.txt`, and
  the regular files of `stage/ cnull/ env/ gen5d/ gen5d_fluxfix/` except `*.npz/*.root/*.tar`; never `staged/` or
  `deploy/`), extracted under a member allowlist; the evidence (§4).

**The job** (`eav139_order3.sbatch`; the shape of `measurement-paper/phase1/mp3b/mp3b_job.sh`, `a699b9b5`: a COPY
of `setup_nuwro.sh` sourced in a subshell, no `set -u`, then the conda `root_6_28` env with `unset PYTHONPATH`).
Every step STOPs the job on a nonzero rc. `GS = NEW/staged/MINERvA-OmniFold/3d-unfolding/genie`,
`SS = NEW/staged/s5p-20260926`, `T = NEW/deploy`.
0. The root holds `STAGE-PASS.txt` (`STAGE PASS`), `staged/`, a clean `deploy/` and `inputs.json`; no `gen5d/` or
   `gen5d_fluxfix/` yet. The 135 macro is `git show 2953727fc^:…/nuwro_to_flat_5d.C` from deploy, checked `01e89fb2…`;
   the 139 macro is deploy's own, checked `f4d79dac…`.
1. **C-INPUT before:** the driver's `verify --tag before` (every input and both C-NULL references at their committed
   digests where the job reads them), under the C-ORIGINALS guard. Prints `VERIFY before OK n=123`.
2. **UPS env, C-NULL first:** the 135 macro on `GS/work_nuwro_p1/nuwro_p1.root` and on
   `SS/gen5d_fluxfix/supp/nuwro/nuwro_supp.root` must give the `inputs.json` cnull digests bitwise (`385d5ba6…`,
   `2a4ad552…`; MP-3b's control C1). `C-NULL PASS`. Then the 139 macro on p1..p8 (→ `NEW/gen5d/nuwro_flat5d/`) and on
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
    truncate/chmod that raises `PermissionError("C-ORIGINALS: …")` for any realpath under `/pscratch/sd/j/josephrb`
    that is not under `NEW` and not A1;
  - statically: a test asserts that `plan()`'s every argument, `redirect()`'s every module global, and the job script
    name no original order-3 root;
  - in fresh interpreters: tests open an original path directly, through a symlink, and from a runpy'd script, and
    each is refused; A1 is allowed.
- **C-NULL** (step 2): the 135 macro reproduces the frozen flat files bitwise in this job's environment.
- **C-INPUT** (steps 1 and 4): all 121 inputs and the 2 C-NULL references at their committed digests, where the job
  reads them. The stage already checked the 111 tar members and the 8 references once (§3).
- **C-WRITE:** the stage makes `NEW` (refuse-if-exists, no `-p`); every remote write is under `NEW` (harness-tested
  per call); the job refuses if `gen5d/` or `gen5d_fluxfix/` exists.
- **C-FENCE:** cov2d answered 2026-12-12 that nothing in this design touches the protected set (the 36 paths), with no
  O_NOATIME or DTN requirement. At fence time cov2d checks: L08 (an input opened without O_NOATIME that the job's own
  atime guards watch is a BLOCKER); the submit OUT's one squeue line naming the job id and name; job names in
  `[a-z0-9_]`, one family per connect (`eav139_order3_stage` connects only, no job; `eav139_order3` one job); `NEW`
  refuse-if-exists; extraction confined to `staged/` (no absolute names, `..` or links). No CFS path is touched.

**Fetch evidence** (the job connect refuses 7 otherwise): one `sacct` row COMPLETED 0:0 `debug` m3246; each of the six
PASS lines exactly once; both verify records clean over all 123 rows; the receipt names every `.npz` output of
`plan()` with a sha256; the phi_t copy at its recorded digest.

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
| `test_eav139_order3_build.py` → `tests-build.txt` | 42 tests (laptop) |
| `test_eav139_order3_stage.py` → `tests-stage.txt` | 17 tests on the VM (GNU tar/stat, O_NOATIME), a fake pscratch and shims for hostname and hsi |
| `test_connect_order3.py` → `tests-connect.txt` | 46 tests (laptop, macOS-only: caffeinate/pmset/ioreg): both connects run for real against a stub ssh; DerivedDiffs |
| `binding-delta.txt` | the receipt-binding change 464 → 467 (3 files the connects pin), PENDING the director at PR:head |

Still to come before PR:head: mutants (the VM for the stage and driver classes; the connect harness is macOS-only),
and two reader families.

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
