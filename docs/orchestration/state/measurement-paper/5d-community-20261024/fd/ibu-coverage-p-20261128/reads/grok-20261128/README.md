# The independent Grok read of IBUCOV-P's code (2026-11-28)

- `prompt.txt`, `report.txt` (verbatim), `stderr.txt` (empty), `grok_version.txt`, `run.txt`.
- **Its findings:** no BLOCKER, 2 MAJOR, 4 MINOR. All were fixed before the mutation run that the receipt records.

## What the reader read outside its working directory (disclosed; director's ruling, 2026-11-28)

The read ran with `--cwd` on the code worktree. It nonetheless read cov2d's local copies of OmniFold's C_T′
(`/Users/josephbailey/cov2d-work/g2r/t2a-g2r/in/<T>/g2r/blocks_g2r_<T>.npz`, AR23 `c060cb40…`, G18 `55ad7cc4…`). Those
files are outside the worktree, and the read happened before cov2d's no-objection to this lane's copy.
- Nothing was written, copied or moved.
- **What it computed, in memory:**
  - OmniFold's controls (C-DELTA, C-OF, C-SA, C-T2A, C-G7), all passing;
  - calls to `score` on the two IBU estimates, of which the report gives only that they return and the Cholesky gaps'
    size.
- **It computed or reported no IBU reading:** no grade, count, χ², label or split.
- **The director's ruling:** a process slip, not a data incident; cov2d was told by the director; the report is
  committed as-is.
- **From then on,** every reader prompt says to read only inside its tree and to compute nothing on data files, and
  reads run from a directory holding only the copied inputs (a `git archive`).
