# Read 2: EAVAIL139 Part 2 code, after read 1's fixes

You are a reviewer. This is read-only. Read only inside this directory and never open any path outside it: paths
named in the code, such as /pscratch/... or a home directory, belong to other lanes and must not be opened. Compute
nothing on data files. Write nothing: your answer goes to standard output only. No network.

## Inputs (all in `in/`)

- `eavail139_patch.py` (sha256 f6446839…): the patch tool after read 1's fixes.
- `test_eavail139_patch.py` (023c6162…): its tests. `eavail139_patch_testrun.py` is the macOS-only wrapper that
  stands in the O_NOATIME bit for the subprocess tests; the production code has no such bypass.
- `eavail139_mutation.py` (db586515…): the mutation runner, 102 mutants. Its docstring lists what is not mutated and
  why.
- `part2.diff`: the whole Part 2 change against the base. `read1-fixes.diff`: only the changes made after read 1.
- `read1/`: read 1's two reports (`codex-read1.md`, `grok-read1.txt`) and `DISPOSITIONS-read1.md`, which records how
  each finding was fixed, ruled on or accepted.

## What the code must satisfy

The tool reads inputs that another lane ("cov2d") protects. Its terms, verbatim:

> 1. Every open of a protected file is O_RDONLY|O_NOATIME|O_NOFOLLOW. [...] read the bytes through an O_NOATIME fd and
> load from memory. If O_NOATIME is refused (EPERM, because the owner isn't the caller), STOP with no fallback.
> 2. No hard links into the new directory. Copy [...] with O_NOATIME reads, and re-hash each copy against its source's
> sha.
> 3. [...] an lstat of each protected file read, before and after, on the same node, with atime, mtime, size and
> inode; any change in mtime, size or inode is a STOP; an atime change is reported to me with the row. Lustre atime is
> lazy and per-client, so I read it as a flag, not proof.
> 4. Writes never go under any of my 36 protected paths [...]. Name the output dirs in the binding.

For the one copied file (bkg_dump.npz): one O_NOATIME read into a new file outside every protected path; the copy's
sha256 equal to the original's, taken in the same pass; an lstat before and after; the reruns name the copy.

The director's order: MEFHC first, with a fallback to universes_full only on a C-NULL refusal; the bank copy gated
on a fail-closed free-space check.

## Rulings and limits already decided (judge whether the code implements them; do not re-argue them)

- **atime is reported, not refused** (cov2d's term 3; cov2d's own snapshot comparison is the enforcing check).
- **The MC_npip gap.** C-NULL cannot check MC_npip, the shift's own input, because the v1 dump holds no npip. This is a
  documented limit. Each receipt records `npip_as_read`, the sha256 (int64 little-endian) and count of the column as
  read from the omnifile used, so a later audit can compare candidates.
- **The ctime-tick limit.** Kernel timestamps come from a coarse clock, so an in-place rewrite of the same length
  within one clock tick of the file's last change, with its mtime restored, keeps its ctime and is not seen by the read
  guard. No legitimate writer of a protected file does this; content is checked by sha256 against committed records.
- **ROOT reads.** ROOT opens the omnifile through its own fd, without O_NOATIME. cov2d confirmed that none of the three
  omnifiles is protected. The tool refuses a symlinked omnifile and one at or under a `--protected-list` path,
  brackets the whole ROOT read with lstats, and records it in the receipt.
- **The protected list** is cov2d's 36 paths, passed as `--protected-list`. Paths are compared both as given and fully
  resolved; a symlinked parent is not by itself refused.

## Questions

1. For each of read 1's findings marked FIX in `DISPOSITIONS-read1.md`, does the code now do what the disposition
   says? Name any that is incomplete, with the line.
2. Did the fixes introduce new defects? Look especially at:
   - `read_noatime`'s new control flow (the `try`/`except BaseException`/`finally` and where READS is written);
   - `copy_noatime`'s single-fd write and re-hash, and its cleanup on failure;
   - `open_source`/`close_source` (every path that opens a source must close it, with or without the check);
   - `refuse_protected` and `_forms` (a path that escapes; a legitimate output wrongly refused);
   - the rename order;
   - the detector's receipt rules;
   - the bank's single listing.
3. Any input read that still bypasses the guard, any path that can create a hard link, overwrite an existing file, or
   publish a copy whose bytes are not the source's?
4. Tests and mutants: is there a guard that no test would catch being removed, beyond those the runner's docstring
   lists as not mutated? Is any listed "not mutated" reason wrong?

## How to answer

A numbered list of findings, each labelled MAJOR (a protected file read without O_NOATIME, linked, written, or
accepted after a change; or a wrong output trusted), MINOR (a real defect of lesser consequence) or NIT. Give the
file and line, what is wrong, and a concrete failing case for each. Say plainly when you find nothing for a question.
End with one line exactly: VERDICT: READY or VERDICT: NOT READY (n MAJOR).
