# Read 3 (of a 4-read cap): EAVAIL139 Part 2 code, after read 2's fixes

You are a reviewer. This is **read 3 of at most 4**. If no reader finds a BLOCKER or MAJOR here, the code goes to its
binding. Read-only: read only inside this directory, never open a path outside it (paths in the code such as
/pscratch/... belong to other lanes), compute nothing on data files, write nothing (answer on standard output), and no
network.

## Inputs (all in `in/`)

- `eavail139_patch.py` (9a502665…), the tool at the new head; `test_eavail139_patch.py` (b1055abf…); the macOS-only
  test wrapper `eavail139_patch_testrun.py` (it stands in the O_NOATIME bit; the production code has no bypass);
  `eavail139_mutation.py` (c47ca580…), 130 mutants, whose docstring lists what is not mutated and why.
- `read2-fixes.diff`: exactly the changes made after read 2.
- `read2/`: read 2's reports (`codex-read2.txt`, `grok-read2.txt`) and `DISPOSITIONS.txt` (R2-A to R2-O: how each
  finding was fixed, plus a gap found while testing the fixes on Linux, and the director's rulings).

## The terms (cov2d, verbatim excerpts)

> Every open of a protected file is O_RDONLY|O_NOATIME|O_NOFOLLOW [...] read the bytes through an O_NOATIME fd and load
> from memory. If O_NOATIME is refused (EPERM [...]), STOP with no fallback. No hard links into the new directory. Copy
> [...] with O_NOATIME reads, and re-hash each copy against its source's sha. [...] an lstat of each protected file read,
> before and after [...]; any change in mtime, size or inode is a STOP; an atime change is reported [...]. Writes never
> go under any of my 36 protected paths.

## Decided; judge only whether the code implements them

- atime is reported, not refused (cov2d's term; cov2d's snapshot comparison is the enforcing check).
- **The MC_npip gap:** C-NULL cannot check MC_npip; each receipt records `npip_as_read` (sha256 and count as read).
- **The ctime-tick limit:** an in-place same-size rewrite within one clock tick, with mtime restored, is not seen.
- **Concurrent-writer residuals:** a symlink swapped in between open_source's lstat and TFile.Open; and a same-size
  substitute written onto a reused inode within one clock tick (the identity is (dev, ino, size, mtime_ns), one
  link, a regular file). Both need a concurrent writer under the tool's own namespace, and both are stated in the
  binding.
- ROOT opens the omnifile by path, without O_NOATIME. cov2d confirmed that the three omnifiles are unprotected. The
  tool requires one link, refuses the inode of a listed file, and refuses a path at or under a listed one.
- The protected list is resolved from its raw text. An absent listed path is treated as a directory. A listed regular
  file blocks every output under its parent directory, at any depth.

## Questions

1. For each R2 item marked FIX, does the code now do what the disposition says? Name any that is incomplete, with
   the line.
2. Did read 2's fixes introduce defects? Look especially at:
   - `publish` and its rollback;
   - `check_dir_files`;
   - the `source` context manager, with `open_source` and `close_source`;
   - `copy_noatime`'s identity and cleanup;
   - `refuse_protected`;
   - the detector's exact file-set rule;
   - the denominator digest binding.
3. Is there still any input read that bypasses the guard, any path that creates a hard link, any overwrite of an
   existing file, or any published output whose bytes are not what the receipt says?
4. Is any guard uncaught by both the tests and the 130 mutants, beyond the runner's stated not-mutated list?

## How to answer

A numbered list. Label each finding BLOCKER, MAJOR (a protected file read without O_NOATIME, linked, written, or
accepted after a change; or a wrong output trusted), MINOR or NIT. Give the file and line, the defect, and a concrete
failing case. Do not re-raise a decided item or a stated residual, unless the code does not implement it as stated.
Say plainly when a question has no findings. End with one line exactly: VERDICT: READY or VERDICT: NOT READY (n
BLOCKER/MAJOR).
