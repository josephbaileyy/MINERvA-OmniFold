# stage0fetch-20261212: the KI-113 exact rebuild's inputs, from HPSS and pscratch to the laptop

Status: **package built, not run.** It runs only on the director's GOs (submit, then fetch) for the connect's sha,
its mode and M, inside cov2d windows whose FAMILIES is `enss0_fetch`.

**Asked by** the director, 2026-12-12, urgent: Joseph's v1 posting decision waits on the KI-113 exact rebuild
(ibu-chi, PR #2108).
- **Milestone:** files local at 2026-12-12T12:30Z, re-dated from 10:00Z when group (b) was added.
- **Cloned from** `tapestage-20261212` (merged #2088, run PASS 2026-12-12). Its stream, pins, promotion, rollback, gates
  and step are unchanged unless stated below.

## What it stages

| group | source | members | pins |
|---|---|---|---|
| `s0` (a) | HPSS `/home/j/josephrb/mnv-5d-stage0-inputs-20261023/stage0-inputs.tar` | 53 | rows of `5d-design-20261023/stage0/INVENTORY.sha256` |
| `a3` (b) | pscratch `/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/` | 103 | `a3_rounding_shifts.json` "inputs" |

**s0** is the 5D Stage 0 tar. Its record is 3,303,587,840 B, sha256 `5bd51c14…`, md5 `cb72a4b1…` (receipts-P/preserve.log
lines 5 and 8). The 53 members are selected by command (make_tapestage.py `selected`) from INVENTORY.sha256, 425 rows:
- set A's `data_b<b>_j<100+b>.npz` (b = 1..50; lines 148-158, 160-170 and 172-199);
- the central `data_b-_j-.npz` (line 220);
- `nd-unfolding/of_inputs_5d.npz` (line 424);
- `s5c-20260924/runs/p2/bkg_dump.npz` (line 425, sha256 `2addac8f…`, 16,017,201 B): REF-G1's p2 background dump, added
  by the director 2026-12-12 for the REF-G1 measurement in Joseph's 14:00Z report.

The first 52 are exactly ibu-chi's list (TSV ce7fa97d, cross-checked 2026-12-12). Each member's bytes come from a
committed record of the same sha256: RELEASE-MANIFEST.tsv for the 51 data files, the pscr-20261112 fetch record for
of_inputs_5d.npz (1,548,438,020 B), and for bkg_dump.npz the 2026-11-11 shared_inputs htar verify log
(`fd/retention-20261110/hpss-20261111/cluster/logs/htar-shared_inputs.log.txt:8`), joined by path to
`manifests/SHA256SUMS.shared_inputs:2`. All 53 are recorded; the stager would accept null and gate on sha256 alone.

**a3** is A3-r16's inputs: 3 `data_R_*.npz` and `boot/boot_b1..b100.npz`, 12,293,996 B in all. These are exactly
ibu-chi's TSV 43d624c1. They are in no HPSS tar. Plain reads are allowed (the director: a legitimate use, not an atime
refresh).

**Group (c)**, the Fig. 3 RPD files, is approved but NOT in this run. The director: build it as a second run under the
same package and fence, with its own GO, after (a)+(b).

## What changed from tapestage

`stage_tape.py`:
- One HPSS group. `pscratch_copy` must be null, and the source sha256 is required.
- Link members (the director approved this, 2026-12-12). tar printed "Removing leading `/` … from hard link targets"
  when it wrote the Stage 0 tar, but the preserve report's correction (director, 2026-10-25,
  `5d-design-20261023/STAGE0-PRESERVE-REPORT.md:52`) says there is no evidence of any hard link: GNU tar prints that
  line without one. The rule below handles either case. INVENTORY has 3 duplicate-sha groups, all outside the 53.
  - An UNLISTED hard link or symlink is read past and counted (`links_skipped`).
  - A LISTED member that is a link STOPs.
  - A device or fifo anywhere STOPs.
- An s0 member's `bytes` may be null (its sha256 is the gate). The key itself must be present.
- a3: A3_DIR must resolve under `/pscratch/sd/j/josephrb/` (A3_ROOT; a link at or above A3_DIR, cov2d's fence
  note), else every a3 file is unstaged as BAD and s0 goes on; the receipt records `a3_dir_real`. Each file's
  directory must resolve to the same path under the resolved A3_DIR (no linked directory below it)
  with no `.tape` component; the file is opened O_RDONLY|O_NOFOLLOW|O_NONBLOCK (a fifo cannot block), must be regular
  and of its pinned size, is copied to `.partial` while hashing, and is re-read at the same inode.
  - A file that is missing, a link, behind a linked directory, of another size or of another sha256, or that raises
    any OS error while opened, read or copied, is listed in the receipt's `unstaged` with its reason (MISSING /
    UNREADABLE / BAD), and its copy is set aside as `.REFUSED`. The run goes on.
  - The verdict is PARTIAL (exit 0) when any are unstaged, else PASS.
  - An s0 STOP still promotes nothing, a3 included.

`login_tapestage.sh`, `sbatch_tapestage.sh`:
- one mode, `submit`;
- groups `s0,a3`;
- job `enss0_fetch` (squeue gate `enss0_*`);
- TOP `/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212`;
- NEED_KIB = ceil(1.5 × (tar + a3 bytes) / 1024) = 4,857,249.

`connect_tapestage.sh` `fetch` makes two steps in one call:
- **s:** `fetch_tapestage.sh`, read-only. As before, it prints sacct, the logs, RECEIPT.json, SHA256SUMS and a MANIFEST
  re-hashing every file under TOP.
- **t:** `send_stage0.sh` (`bash -s send`). It clears `TAR_OPTIONS`. It refuses unless RECEIPT.json has exactly one
  `"verdict"` line and it is the top-level line `"verdict": "PASS"` or `"PARTIAL"`. It writes ONE tar stream to stdout:
  RECEIPT.json, SHA256SUMS and exactly the files SHA256SUMS lists. Each row must be `<sha256>  s0/…` or `a3/…` with
  no dot-led component; each file must be regular, not a link, with no linked directory on its path. So a3 `.REFUSED`
  set-asides are never sent, and a PARTIAL arrives as a PARTIAL. That stream is piped only into the pinned snapshot of
  `recv_stage0.py`, which:
  - requires each destination to be its own physical path (no link anywhere on it) and its parent to be ours with no
    group/other access, re-checking what the launcher checked;
  - checks every file against the pinned table (TABLE_SPEC);
  - writes each file as `<name>.partial` (O_EXCL), then links it to `<name>` and sets it 0444 at its pin, else
    renames it `.REFUSED`. A stream cut inside a file leaves only `<name>.partial`, named in `recv.json` as
    `incomplete`, and the files already received stay listed;
  - requires SHA256SUMS, whose rows must be exactly the received files and their sha256;
  - writes `recv.json`, `remote-RECEIPT.json` and `remote-SHA256SUMS` into the OUT.

  PASS / PARTIAL require every s0 file. Missing a3 files must equal the stager's `unstaged`. Else STOP: exit 2, and
  the connect exits 5.
- **Before any fetch connect,** these are checked (exit 3): the sender, receiver and table digests, and empty
  destinations (an unlistable destination refuses).
  - Each destination and its parent must be plain directories of ours without group or other write, each its own
    physical path (`pwd -P`), and the parent (`ki113-rebuild`) must have no group or other access.
  - The fetch cert gate needs WALL + step t's 1800 s + 900 s (3,900 s), so step t cannot be refused for the cert
    after step s passed.
  - Named residual: the home directory is 0777 (Joseph's call, 2026-12-08), so the inherited whole-path `safe_dir`
    walk cannot be used here. The 0700 parent bounds it.
- The products are never committed. The OUT holds only text: logs, receipts and the receiver's record.

## Procedure

1. cov2d fences this package (shas, sources, plants). Then FENCE_OUT goes to the director, and the director sends the
   submit GO naming `connect_tapestage.sh`'s sha256, mode `submit` and M. `enss0_fetch` is a new family.
2. cov2d opens a window with FAMILIES `enss0_fetch`, a reserve of about 0.05 cpu node-h (1 h walltime bound) and
   about 5 GB of pscratch.
3. curl check, then `--check-only`, then ONE connect from a checkout at M:
   `bash connect_tapestage.sh <sha> <token> submit <M>`. Commit the OUT unread. Register the job with cov2d.
4. After the job ends, in a fetch window: `--check-only`, then `bash connect_tapestage.sh <sha> <token> fetch`.
   Commit the OUT unread, then read it and check `recv.json` and the local files.

## Files

- `stage_tape.py`: the stager.
- `sbatch_tapestage.sh`: the job script.
- `login_tapestage.sh`: the login step.
- `connect_tapestage.sh`: the laptop launcher.
- `fetch_tapestage.sh`: fetch step s.
- `send_stage0.sh`: fetch step t, the remote side.
- `recv_stage0.py`: fetch step t, the laptop side.
- `make_tapestage.py`: the table and pins generator; `--check` fails on any drift.
- `tables/stage.json`: the generated table.
- `test_tapestage.py`: 104 tests. Run it with `TMPDIR` under a private 0700 base.
- `mutants_tapestage.py`: 175 mutants. They run on the VM (`vm_campaign.sh`).
- `read-1/`: the one scoped HIGH read (codex-school2, gpt-6.2-sol, high), NOT-READY with 2 BLOCKER, 8 MAJOR and 2
  MINOR; `DISPOSITIONS.txt` gives each one's fix, test and mutant. The fixes themselves are unread (the director:
  one read only).
