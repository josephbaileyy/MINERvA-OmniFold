# IBUCOV-F run-2 removal package (close-out step 3; DRAFT 2026-12-07)

**Status: nothing has been deleted, and nothing runs before the director's GO.** The order is the director's
(2026-12-07): the listing PR (#1815), the kept-elsewhere table, the plain-words page for Joseph, then this manifest
and remover with tests and mutants, ONE second-family read, cov2d's fence and ack, and the director's GO to this lane
and to cov2d.

**Joseph's answer to [`FOR-JOSEPH.md`](FOR-JOSEPH.md)**, typed in the desk session at 2026-12-07T16:14:57.072Z
(verified in the desk transcript by the director), where desk's question 2 was "Scratch phase 1: 'yes', 'yes to 1
and 2 only', or 'no'": "1. push. 2. yes". This is not the GO.

## What is here

| file | what it is |
|---|---|
| [`KEPT-ELSEWHERE.md`](KEPT-ELSEWHERE.md), `kept_elsewhere.py`, `kept-{stage,outputs,deploy}.tsv` | step 2: for each listed path, where else a copy is on record |
| [`FOR-JOSEPH.md`](FOR-JOSEPH.md) | step 3a: the one-page plain-words question, for the director to send through desk |
| `make_removal_manifest.py` | writes the four files below from committed records, each sha256-pinned |
| `REMOVAL-MANIFEST.tsv` | the literal-path manifest: `kind<TAB>size<TAB>path relative to the root` |
| `HELD.tsv` | every listed path not in the manifest, with its reason |
| `REMOVAL-TOTALS.txt` | the input pins, both sha256s, counts and bytes |
| `ibucovf_run2_remove.py` | the remover's source, with two placeholders for the manifest |
| `ibucovf_run2_remove_payload.py` | the same source with the manifest and the held list filled in: the program the driver sends |
| `ibucovf_run2_remove.sh` | the connect driver: gates, ONE ssh, the local check, SHA256SUMS |
| `test_ibucovf_run2_remove.py`, `mutants_ibucovf_run2_remove.py`, `mutation.txt` | the tests, the mutant runner and its result |

## The manifest: phase 1 (the director's ruling, 2026-12-07)

Phase 1 removes only what has a recorded copy elsewhere, so nothing is lost.
- **In it:** the 12 stage files copied from CFS (stage/laterals/ x 10, `runEventLoopOmniFold_MEFHC.root`,
  `runEventLoopMC_MEFHC.root`), each only if a committed record holds its CFS source path and the staged sha256 on
  one line; deploy/ whole; the 3,426 output and job files with a committed file of the same name and size; and every
  directory all of whose listed contents are in it (deploy/ and stage/laterals/).
- **Held, one reason per row, in `HELD.tsv`:** the other 7 stage files, the 36 unmatched output and job files, the
  6 directories that hold them, and the root.
- **Inputs, each pinned by sha256 in the generator:** the listing (`raw.tsv`), the stager's `staged.txt`, the two
  CFS-source records (`../../../receipts-cov2d/staging/manifest.tsv`,
  `../../../receipts-ibub/connect/run-61924744/connect-run.log.txt`), `kept-outputs.tsv` and `kept-deploy.tsv`.
- **Order:** files and links by path, then directories deepest first. There is no root row.
- `REMOVAL-TOTALS.txt` gives the counts and both sha256s: 43,951 rows (39,455 files, 241 symlinks, 4,255
  directories), freeing 542,639,999,029 B; 50 held rows (43 files, 171,571,433,076 B). Together they are the listing:
  44,000 entries, 714,211,432,105 B.
- `python3 -I -B make_removal_manifest.py --check` regenerates the four outputs in memory and refuses unless the
  committed files equal them.

## The remover

The payload runs on a Perlmutter login node as `/usr/bin/python3 -I -B -` (3.6; the source parses under 3.6's
grammar). For each row in order it:
1. walks from the root to the parent directory by descriptor, opening each component with
   `O_RDONLY|O_DIRECTORY|O_NOFOLLOW`, so a directory swapped for a symlink is refused, never followed;
2. `lstat`s the name under the parent's descriptor;
3. removes it only if it is still the listed kind, on the root's device, and (for a file or a link) the listed size:
   `unlink` for a file or link, `rmdir` for a directory, both under the parent's descriptor;
4. writes one row: `DONE`, `ABSENT` (already gone: passed over), or `STOP <reason>`.

Before any row it refuses if a manifest path is on the held list, is a directory above a held path, or is the
root while anything is held; at run time it stops on a held path. It stops at the first mismatch or error. There is no recursive delete, no shell and no path built from a variable;
every path comes from the manifest, whose sha256 is checked before any row. A rerun resumes: rows already removed are
`ABSENT`. It stops itself after 600 s. Exit status: 0 complete; 3 a STOP row (an lstat, rmdir or unlink error included); 1 a
REFUSED before any row, or the wall (no END line). Rows are written as UTF-8 bytes. The driver refuses (exit 7) unless
the summary fits the remote exit: complete with exit 0, one STOP with exit 3.

## The driver

`bash ibucovf_run2_remove.sh <sha256 of the driver named in the GO> <cov2d window token> [--check-only]`

The gates are those of the listing driver (`../ibucovf_run2_list.sh`): self-sha equals the GO's, the token format,
ssh and perl present, AC power, lid open, the payload's sha256 pin (`PY_SHA`), the cert > 30 min, then (not under
`--check-only`) cov2d's window lock with this token and a future `launch_by_utc`. ONE ssh to saul.nersc.gov runs the
payload under `env -i`, `timeout -k 10 900`, `nice -n 19` and `ionice -c 3`, with a local wall of 960 s. OUT is
`~/ibucov-data/connects/run2-remove-<UTC>/`: `remove.tsv`, `remove.err`, `summary.json`, `check.txt`, `SHA256SUMS`.

Exit codes: 0 complete; 2 usage; 3 a local gate; 4 the cert; 6 the connect (or a remote REFUSED); 7 the output check;
**8 the remover stopped at a mismatch: terminal; tell cov2d and the director; a rerun needs a new GO.**

No grade, count or label from any readout appears in this package. It names paths and digests only.
