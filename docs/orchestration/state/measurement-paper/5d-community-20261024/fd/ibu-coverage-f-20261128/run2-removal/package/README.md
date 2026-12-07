# IBUCOV-F run-2 removal package (close-out step 3; DRAFT 2026-12-07)

**Status: nothing has been deleted, and nothing runs before the director's GO.** The order is the director's
(2026-12-07): the listing PR (#1815), the kept-elsewhere table, the plain-words page for Joseph, then this manifest
and remover with tests and mutants, ONE second-family read, cov2d's fence and ack, and the director's GO to this lane
and to cov2d. The manifest waits for Joseph's answer to [`FOR-JOSEPH.md`](FOR-JOSEPH.md).

## What is here

| file | what it is |
|---|---|
| [`KEPT-ELSEWHERE.md`](KEPT-ELSEWHERE.md), `kept_elsewhere.py`, `kept-{stage,outputs,deploy}.tsv` | step 2: for each listed path, where else a copy is on record |
| [`FOR-JOSEPH.md`](FOR-JOSEPH.md) | step 3a: the one-page plain-words question, for the director to send through desk |
| `make_removal_manifest.py` | writes the three files below from the committed listing (`raw.tsv`, sha256 pinned) |
| `REMOVAL-MANIFEST.tsv` | the literal-path manifest: `kind<TAB>size<TAB>path relative to the root` |
| `REMOVAL-TOTALS.txt` | its sha256, counts and bytes by kind, and the held path |
| `ibucovf_run2_remove.py` | the remover's source, with two placeholders for the manifest |
| `ibucovf_run2_remove_payload.py` | the same source with the manifest filled in: the program the driver sends |
| `ibucovf_run2_remove.sh` | the connect driver: gates, ONE ssh, the local check, SHA256SUMS |
| `test_ibucovf_run2_remove.py`, `mutants_ibucovf_run2_remove.py`, `mutation.txt` | the tests, the mutant runner and its result |

## The manifest

- **Source:** `../../receipts/connects-20261207/run2-list-20261207T131558Z/raw.tsv` (sha256 `d03e5ade…`, pinned in
  the generator), whose END line has 0 errors and 0 xdev.
- **Order:** every file and symlink, by path; then every directory, deepest first; then the root, last.
- **Held back until the director rules:** `stage/g2r_map_uni-staged.npz`. It, its ancestor `stage/`, and the root are
  left out, since an rmdir of a non-empty directory fails. The manifest therefore has no root row: after a complete
  run, `ibucov-f-run2/stage/g2r_map_uni-staged.npz` is the only thing left.
- `REMOVAL-TOTALS.txt` gives the counts: 43,998 rows (39,497 files, 241 symlinks, 4,260 directories). The file and
  link bytes sum to the listing's total less the held file.
- `python3 -I -B make_removal_manifest.py --check` regenerates the three outputs in memory and refuses unless the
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

It stops at the first mismatch or error. There is no recursive delete, no shell and no path built from a variable;
every path comes from the manifest, whose sha256 is checked before any row. A rerun resumes: rows already removed are
`ABSENT`. It stops itself after 600 s. Exit status: 0 complete; 3 a STOP row; 1 a REFUSED before any row.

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
