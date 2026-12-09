# ENSEMBLE §7 item 3: the class copy (pscratch → CFS → HPSS)

The authority is `../ENSEMBLE-DECLARATION.md` §7.3:

> to CFS, through a cov2d-reviewed copy tool on a dtn or compute node … never a login × CFS read. Then to HPSS by
> streamed `tar | hsi put`, with a manifest and a retrieval check.

Its erratum says `ibucov_f_remote.py` is not the copy route, and that file stays unread. This package copies ONE
class at a time, after the class verifier (`../class-verifier-20261209/`) has passed it. Nothing here has run on NERSC.

## The three phases

Each phase is one submit on its own director GO, inside a cov2d rev 11 window, and each is ONE xfer-QOS job, which
charges no CPU or GPU node-h. The connect is attached, and the OUT is committed before it is read.

| phase | job | reads | writes | pinned by |
|---|---|---|---|---|
| `list` | `ensemble_copy_list.py` | the class stage on pscratch | `$CR/<class>/list/list.tsv` | the class verifier's report, manifest and repeats (the class row) |
| `copy` | `ensemble_copy.py` | the stage (pscratch) | a NEW CFS dir `$DEST_PARENT/<dest_name>`, plus pscratch copies of `COPY.SHA256SUMS` and `COPY-RECORD.json` | the list's sha256 (the GO) |
| `hpss` | `ensemble_hpss.sh` + `ensemble_hpss.py` | the CFS copy | `<hpss_dir>/<archive_name>.tar` on HPSS | the list's and the sums' sha256 (the GO) |

`$CR` is `/pscratch/sd/j/josephrb/ensemble-copy-20261209`. `$DEST_PARENT` is `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209`.

- **CFS is touched only inside the jobs.** The login step reads only pscratch: the earlier phases' `list.tsv`,
  `COPY.SHA256SUMS` and `copy.out`, at the GO's shas. The fetch reads only pscratch. The copy job writes the two record
  files back to pscratch at the digest its DONE line printed, so no later step needs CFS.
- **xfer-QOS jobs run on xfer nodes,** which are login-class hosts on the cron partition
  (`RECEIPT-20260820-oi50-hashverify.md`: login06; `RECEIPT-20260925-d3-hpss-backup-of-nine-sole-copy-objects.md`:
  login16). An xfer job is NOT a compute job; cov2d corrected its earlier label. cov2d's #1922 fence review (2026-12-09)
  **allows xfer × CFS for the copy and HPSS phases**. The CFS I/O is a write to a NEW directory and a read-back of that
  same copy, both unprotected, and fence() refuses all 36 before any open. The login × CFS ban (director, 12-01) covers
  reads of the 36. If the package ever read a CFS path it did not create, that read would fall back under the ban.
- **The CFS parent is `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209`.** `.../josephrb` itself is ABOVE a
  protected path, so the fence would refuse every copy; this was cov2d's B1. The copy job creates the parent with one
  `mkdir` (not `-p`) when it is absent. A test fences the REAL literals: this parent and `$CR` in `copy_login.sh` and
  `copy_fetch.sh`. `copy_spec.py` fences every row path, including `hpss_dir`.

## Commands (laptop, from this directory, on the director's GO)

```
connect_ensemble_copy.sh <this file's sha256> <cov2d token> submit <M> <class> list   [--check-only]
connect_ensemble_copy.sh <sha> <token> fetch <class> list                              # commit the OUT unread
connect_ensemble_copy.sh <sha> <token> submit <M> <class> copy <list sha256>
connect_ensemble_copy.sh <sha> <token> fetch <class> copy
connect_ensemble_copy.sh <sha> <token> submit <M> <class> hpss <list sha256> <sums sha256>
connect_ensemble_copy.sh <sha> <token> fetch <class> hpss
```

M is a commit holding this package and the class's row in `copy-specs.json`. The committed table has NO rows: a row is
added, from the class verifier's receipts, once that class has landed. After each submit:
- register the job id with cov2d (`cov2d-window-release.sh TOKEN --register 'ID:enscopy_<phase>' --fence FENCE_OUT
  --out COMMIT:PATH`);
- schedule a status check at start + 10 min (the director's rule for every submit).

Each fetch's OUT gives the sha the next GO names:
- `list.tsv` from the list fetch;
- `COPY.SHA256SUMS` from the copy fetch, which equals `sums_sha256=` in its DONE line.

## Files

| file | what it is |
|---|---|
| `ensemble_copy_list.py` | (a) the copy list (`ensemble-copy-list/1`) of one verified class: its evidence, rejected attempts and receipts. A census must equal the list exactly. |
| `ensemble_copy.py` | (b) the copy: the fence; pass 1 (lstat only); then, per file, O_NOATIME/O_NOFOLLOW open, the key check, an exclusive partial, fsync, a re-read, and a link. `COPY.SHA256SUMS` and `COPY-RECORD.json` are written exclusively. |
| `ensemble_hpss.sh`, `ensemble_hpss.py` | (c) the archive, on cov2d's b2 stream: GNU tar into `hsi put -`, each member at its sums digest; hashcreate and hashverify; a read-back teed into `tar -tvf -` while the stream and every member are re-hashed; then `hsi mv` from the part name to the final name. |
| `sbatch_ensemble_copy.sh` | (d) the job script for the three phases: the deploy at M (clean, bound blobs), the class row, then one phase. It fills `ensemble_hpss.sh`'s value block in the job. |
| `copy_login.sh`, `copy_fetch.sh`, `connect_ensemble_copy.sh` | (d) the login step (gates, deploy, one sbatch), the read-only fetch, and the laptop launcher. The launcher's gates, snapshot and ssh step are `connect_latredump.sh`'s (#1898) unchanged. |
| `copy_spec.py`, `copy-specs.json` | one strict row per class, printed as `S_*=` lines that are safe to eval |
| `fill_pins.py` | writes the bound blobs into `copy_login.sh` and the two script pins into the launcher; `--check` fails on drift |

## cov2d's fences (2026-12-09), and where each is met

- **(i) The read set is disjoint from the 36, with no `.tape` component, and no login × CFS.**
  - The 36 are embedded in `ensemble_copy.py`, from the committed `production-config.ready.json`, at a pinned sha256
    (test: `Protected`).
  - `fence()` refuses EQUAL, UNDER and ABOVE, by spelling and by realpath. It covers the stage, every listed path,
    the receipts, DEST_PARENT, DEST and every HPSS member, before any open.
  - `clean_parts()` refuses an empty, `.`, `..` or `.tape` component; `copy_spec.py` refuses the same in every row
    path.
  - At M, cov2d gets the exact source list: the list phase's `list.tsv`, which is the copy's whole read set.
- **(ii) cov2d_ssh_gate CLEAR.** `cov2d_ssh_gate.py` on the five shells gives "SSH GATE: CLEAR (0 finding(s) in
  5 file(s))". The one ssh runs with `-F /dev/null -o ControlPath=none -o ProxyJump=none -o ProxyCommand=none`.
- **(iii) A rev 11 window.**
  - The launcher refuses without the held token in `~/.cov2d/window.lock`.
  - Reserves, per cov2d's ruling: `pscratch=4` for ALL three phases (`NEED_KIB` is 4 GiB); `cfs=0` for list and
    hpss; for copy, `cfs` = ceil(cap_bytes / 2^30) GiB. The copy refuses a list whose total exceeds `cap_bytes`.
  - `cpu=0 gpu=0` holds only if the GO request cites a receipt showing an earlier xfer job charged 0 node-h (sacct or
    iris for oi50 or a b2 HPSS job). Without one, reserve the wall in node-h.
  - FENCE_OUT is cov2d's own fence output, written at M under `cov2d-fences-20261207/ens-copy-<M8>/`:
    - list: the code at M plus the class row;
    - copy: the same, plus the class's `list.tsv`;
    - hpss: the same, plus the copy's record members.
- **(iv) Register the job ids** with `cov2d-window-release.sh --register` after each submit (Commands, above).
- **(v) `..` and symlinked components are refused before anything opens.** Pass 1 lstats every component of the stage
  and of each path. A link is refused, and each file must be its own realpath. The opens are O_NOFOLLOW.

## Premises to confirm on the real entrypoint (the smoke)

The director requires a real-entrypoint smoke before the first submit. Its natural form is the first class's `list`
phase: it is read-only on pscratch and runs every link of the chain except CFS and HPSS. The `hpss` phase carries its
own put/get pilot. These premises are measured there, not assumed:
- root_6_28's python (`-I -B`, without `-S`) imports numpy, which the class verifier needs. The job checks this and
  records the version.
- `sbatch -q xfer --licenses=SCRATCH` is accepted (the repo's precedent: `hpss_preserve_negweight.sh`), and the job
  sees pscratch and, for copy and hpss, CFS.
- GNU tar's `-tvf -` line format is the one `ensemble_hpss.py tvf` parses (cov2d's b2 parsed the same format).
  - If tar stops reading before the stream's end, tee fails and the archive keeps its part name (fail-closed).

## Tests

- `test_ensemble_copy.py` (30): the list and the copy, on the class verifier's fixture, verified by the real verifier
  first.
- `test_ensemble_hpss.py` (28): the filled `ensemble_hpss.sh` under bash, with stub hsi and hpssquota (a fake HPSS
  dir) and a GNU-style `tar -tvf`. It covers the happy path, every refusal before HPSS, and every failure after the
  stream (the archive is not renamed).
- `test_ensemble_copy_launch.py` (31):
  - `copy_spec`; the pins; the ssh options;
  - **list → copy → hpss end to end through the real job script** on the fixture, with a fake CFS and stub hsi;
  - the job's, the login's, the launcher's and the fetch's refusals.
  - GNU `sha256sum -c --quiet`, `find -printf` and `stat -c` are Python stand-ins (macOS has none of them).

```
python3 -B test_ensemble_copy.py && python3 -B test_ensemble_hpss.py && python3 -B test_ensemble_copy_launch.py
python3 -B fill_pins.py --check
```

## Mutants

`mutants_ensemble_copy.py` defines 103 mutants across the nine files; each one removes or weakens one check.
- It runs on a mirror, with a baseline first.
- After each mutation, `fill_pins.py` refills the mirror's pins, so the pins test alone cannot kill a mutant.
- It runs all three suites.

- **Run 1** at `6facaf16` (`mutants-ensemble-copy-run1.txt`): baseline PASS; 88 of 98 killed.
  - Eight survivors were test gaps. Tests for them landed at `a5f25ae4`: C19, C20, C23, L13, H3, H8, G7, K5.
  - Two are **declared equivalent**, and their checks are kept as defence in depth:
    - **C13** (pass-1 realpath): `lstat_dirs` already refuses a symlinked component, and the path is normalized by
      the fence;
    - **C16** (the copied size): pass 1 fixes the size, and the unchanged key after the read fixes it again.
- **Run 2** at `2884f32a` (`mutants-ensemble-copy-run2.txt`, `--only` the eight): baseline PASS, **8 of 8 killed**. All 98 are
  now killed except the two declared equivalents.
- **Run 3** at `e795d560` (`mutants-ensemble-copy-run3.txt`, `--only` D1–D5 and J3): baseline PASS, **6 of 6 killed**.
  - D1–D5 are new with cov2d's B1 fix: DEST_PARENT back at the old parent, which is ABOVE protected paths; CR at the
    pscratch root in the login step and in the fetch; the class row's paths not fenced; DEST_PARENT never created.
  - J3's anchor moved with the B1 edit, so it was re-run.
  - All 103 are killed except the two declared equivalents.

## Still to do

- The PR (stacked on #1918, whose class verifier the list builder imports). Once #1918 merges: merge main in, change
  the base to main (no rebase), and regenerate the manifest before any CI grant.
- ONE second read of the whole package, on whichever reader is free first: Copilot CLI, codex-school or agy (director, 2026-12-09).
- cov2d's fence review, then CI on a grant.
- Per class: its row in `copy-specs.json` (a merge); then the three GOs.
