# HPSS copy of tier3-design's five held stage files (cov2d's small tape job, 2026-12-07)

<!-- absence-ok: this README states what the tool never reads or writes and which files have no kept copy; each statement cites the script line, test or committed record that carries it -->

**Why.** Five of the files tier3-design staged for IBUCOV-F run 2 have no kept copy anywhere else
(`run2-removal/package/KEPT-ELSEWHERE.md`). The run-2 removal holds them (`HELD.tsv`: "no kept copy; cov2d will put
it on tape from this copy; held until that job ends"). The director asked for a tape copy as its own package, with
every member re-read from tape, to run in the PET/A window. The files are read in place and never moved or changed.

| FILE under `/pscratch/sd/j/josephrb/ibucov-f-run2/stage/` | bytes | sha256 | record |
|---|---|---|---|
| `flux_integral_universes_MEFHC.root` | 6,396 | `5eecae84…` | `staged.txt:1` |
| `libRooUnfold.so` | 17,319,792 | `0b34e1e3…` | `staged.txt:3` |
| `data_5731000.root` | 51,502,188 | `7f2b1e71…` | `staged.txt:4` |
| `data_5721000.root` | 51,455,930 | `82c33320…` | `staged.txt:5` |
| `g2r_map_uni-staged.npz` | 143,985,900 | `bb3c80ed…` | `remap.txt:1` |

The total is 264,270,206 B. `staged.txt` and `remap.txt` are in
`fd/ibu-coverage-f-20261128/receipts/connects-20261202/stage-20261202T130521Z/` (committed at `ce1ccc80`). `remap.txt`
records no size for the remapped map, so its size comes from tier3's run-2 listing (`raw.tsv:43986`, `b36d6929`).
`HELD.tsv` at `c5398758` gives the same five sizes. The script's `PINS` block holds the full digests. It was generated
by command from these records, and the test's static checks compare it with them by `git show`.

The flux file is also the one `baseline_flux` file that purge audit B and B′ did not archive (see the correction in
`../README.md`).

## What it reads and writes

- **Remote reads:** the five FILES, each opened once with `O_NOATIME | O_NOFOLLOW`. No FILE is one of the 36
  protected paths or under one: the script refuses that before anything is written, and the test checks the real
  block. No CFS path is named.
- **Remote writes:**
  - the new lane `/pscratch/sd/j/josephrb/cov2d-stage5-hpss-20261207/`. It keeps the staged copies, the local tar
    (about 264 MB each) and the run's records in `hpss/`;
  - the HPSS directory `/home/j/josephrb/cov2d-stage5-hpss-20261207/`. That holds `cov2d-stage5-20261207.tar`, and
    its `.part` name until every check has passed.
- **Local writes:** the OUT folder only.

## The script

`cov2d_stage5_hpss.sh` is a variant of purge audit B's `cov2d_protected_hpss.sh` (`f50c1d9d`, run on 2026-12-06 with
rc 0). `diff-from-b.txt` holds the whole difference:
- **Inputs.** The five FILES of the `PINS` block (`<path> <size> <sha256> <record>`) replace B's three protected files.
  The script checks the line count (5), the field count (4), that each size is digits and each sha256 64 lowercase
  hex, that no FILE is named twice and that the sizes sum to `TOTAL`.
- **Gate inversion.** Each FILE must be a direct child of `ibucov-f-run2/stage` and must NOT be a protected path or
  under one. B required the opposite.
- **Pins.** The staging step compares each FILE's bytes read and their sha256 with its pin. It stops before HPSS on
  any difference ("PIN MISMATCH", rc 9).
- **Re-read.** The staged copies, and every member extracted from the archive read back from tape, are checked by
  `sha256sum -c` against `pins.sha256`. That file is written from the `PINS` block, not from digests computed in the
  run.
- **Stdin.** Every `hsi` and `hpssquota` call reads `/dev/null`, as fbtars does. The script arrives on `bash -s`'s
  stdin.

The rest is B's: the lstat, fstat and lstat-after checks, atime included; the local tar listing; the quota and
archive-name checks; hsi put to the `.part` name; hashcreate and hashverify; hsi get and `cmp` with the local tar;
removing the retrieved copies by name; a final lstat of each FILE; and only then `hsi mv` to the final name.
Exit codes: 0 = archived and verified; 9 = stopped before writing to HPSS; 1 = stopped or failed after.

## The launcher

`connect_stage5_hpss.sh <GO sha of this launcher> <cov2d window token> [--check-only]` is a variant of the set-2
launcher `../cfs-set2/connect_cfs_set2.sh` (the difference: `diff-launcher-from-set2.txt`). It pins the script's
sha256 and checks the GO sha, AC power, the held window and that at least 3,600 s are left on the cert. It then makes one
ssh to saul with the remote command `exec timeout -k 10 2400 nice -n 19 bash -s`, inside a local wall of 2,700 s. B ran
under `nice -n 19 bash -s` in the login environment, where hsi and hpssquota are on PATH. The OUT is
`~/cov2d-data/stage5-hpss/hpss-<UTC>/`, holding:
- `hpss-stdout.txt` and `hpss-stderr.txt`;
- `ssh-rc.txt`;
- both shas;
- `remote-command.txt`, `window.txt` and `utc.txt`.

It is committed before it is read. A "PIN MISMATCH" is an incident to the director first.

A FAILED report after the rename means "look": the archive may already be at its final name, so check with
`hsi ls -l` before any rerun. A rerun needs the lane removed, or a new lane name and sha, because an existing lane is
refused.

## Receipts

- `test_cov2d_stage5_hpss.py`, run with /usr/bin/python3 3.9.6. Its receipt is `test-stage5.out.txt`.
  - It runs the script through `bash -s`, as on saul, against stub hsi, hpssquota, sha256sum and tar. The stub hsi and
    hpssquota record whether their stdin was empty, so a tool that could read the rest of the script fails the run.
  - The `PINS` block is rewritten for small synthetic files.
  - Its cases cover pin mismatches (sha and size), the count, field, duplicate and total gates, a protected FILE, a FILE
    under a protected directory, a FILE outside the stage or in a subdirectory of it, a symlinked component and B's
    stops.
  - It runs the launcher's gates with a fake ssh and pmset and real `ssh-keygen` certificates.
  - Its static checks compare the real block with the committed records, `HELD.tsv` and `REMOVAL-MANIFEST.tsv`, and
    check the real launcher's pin of the real script.
- `report-agy.txt` is agy's read of revision 1 (ACCEPT WITH MINOR). `response-agy.txt` says what revision 2 changed
  (`diff-rev1-rev2.txt`) and why the rest stays.
- `mutants_cov2d_stage5_hpss.py` runs one exact substitution per mutant, in a temp copy of the script or the launcher.
  Its receipt is `mutants-stage5.txt`. Each declared survivor is listed there with its reason.
- `fence_stage5.py <M> <script> <launcher>` is adapted from `../cfs-set2/fence_cfs2.py`: exit 0 is CLEAR, 3 is NOT
  CLEAR. It takes the read/write set from the two files. It gates:
  - any relation of the five FILES, the lane and the remote tools with the 36 and the union;
  - EQUAL or UNDER relations for lookups and ancestors;
  - the uses of `$PROT`, the listings and the Python opens;
  - atime-named files at M that name the stage directory or the lane.

  `fence-trial-c5398758.txt` holds its trial at main `c5398758` (CLEAR) and three planted copies (each NOT CLEAR). At
  launch it runs at M, with `fence_run2remove.py` for the removal rule.

CLOSED 2026-12-19 (DIR D01 sweep e1cc7882): laptop-only; refuses on the fleet at pmset; it reads the NERSC cert, so never port it as is. Revival = a new fleet rev with a check-only against the real window.lock first.
