# Read request: EAVAIL139 Part 2 code (the patch tool's protected-input reads, copies, source fallback, free-space gate, copy mode)

You are a reviewer. This is a read-only review: do not modify any file, run nothing that writes, and do not use the
network. Read only inside this directory; never open any path outside it (paths named in the code, such as
/pscratch/... or a home directory, are other lanes' files and must not be opened). Compute nothing on data files. Write
nothing: your answer goes to standard output only. Everything you need is in `in/` next to this file:

- `in/part2.diff`: the whole change against the base (main 30996b5e1 to ab08435c9), restricted to nd-unfolding/.
- `in/eavail139_patch.py`: the patch tool after the change (sha256 213961de…).
- `in/test_eavail139_patch.py`: its tests (55c0ddb7…). `in/eavail139_patch_testrun.py` is the macOS-only wrapper
  that stands in the O_NOATIME bit for the subprocess tests (f3f46404…).
- `in/eavail139_mutation.py`: the mutation runner (455a90af…), 75 mutants. Each is one exact edit, run against the
  named tests, killed if any fails.

## What the code must satisfy

The tool reads inputs that another lane ("cov2d") protects: its scientific result depends on those files' access
times not changing. cov2d's terms, verbatim:

> Part 2: every read O_RDONLY|O_NOATIME|O_NOFOLLOW through an fd into memory, STOP on EPERM; lstat before and after
> (atime, mtime, size, inode); no links to it; no writes near it.
> If the detector dump would be re-run with `--bkg` pointing at that path, its reader must also open it O_NOATIME. A
> plain np.load inside the dump code would not.

For the one file to be copied (bkg_dump.npz):

> one read of the original with O_RDONLY|O_NOATIME|O_NOFOLLOW into a new file outside every protected path;
> the copy's sha256 must equal the original's, taken in the same pass;
> lstat the original before and after;
> the reruns' bound argv and configs name the copy's path and sha, never the original's.

The director's order for this code, verbatim:

> - protected reads through an O_NOATIME fd into memory, copy rather than link, lstat before and after, all per
>   cov2d's terms;
> - MEFHC-first with a C-NULL fallback to universes_full;
> - [...]
> - the bank copy gated on the IBUCOV-F removal, with a fail-closed free-space check.

The author's reading of these terms, which you should challenge where you disagree:

- A change in mtime, size, inode or device during a read is a refusal; a change in atime is recorded and reported in
  the receipt, not refused (Lustre atime is lazy and per-client).
- Without O_NOATIME on the platform, the tool refuses; there is no fallback in the production code. The macOS tests
  stand the flag in, and the guard tests were also run on Linux with the real flag (13 passed).
- "MEFHC first, fall back on a C-NULL refusal" means: only a refusal whose message starts with "C-NULL" moves on to
  the next `--omnifile`; any other refusal (a marked or post-cutoff source, an unreadable file) stops at once.
- The free-space gate is statvfs on the destination's filesystem; the binding's login-side driver will also check
  the user's quota, which a compute node cannot.

## Questions

1. Does any input read in the tool bypass `read_noatime` (a plain `open`, `np.load(path)`, `Path.read_text`,
   `os.stat` that follows links where lstat is needed, a ROOT `TFile.Open` of a protected file, etc.)? Name the
   line. Distinguish inputs from the tool's own code and outputs (`sha256_own` is meant for those).
2. Is `read_noatime`'s guard sound: the lstat before, the fstat-vs-lstat check after the open, the lstat after,
   the byte count? Is there a window or a case (symlink, a file replaced by rename, a short read, an exception
   mid-read) where a changed input is accepted, or where the tool leaves a partial output at a path a caller reads?
3. Can any path through `copy_noatime`, the detector and bank modes or `copy_one` create a hard link, overwrite an
   existing file, or leave a copy whose bytes are not the source's?
4. The fallback: can a non-C-NULL problem with the first source be mistaken for a C-NULL refusal (or vice versa),
   so that the tool falls through when it should stop, or stops when it should fall through?
5. The free-space gate: does it fail closed (on statvfs errors, on a `--require-free-bytes` below the bytes copied,
   on the order of the check relative to the first write)?
6. **A documented limit; judge it.** The runner does not mutate patch_detector's per-copy digest check
   (`if written[name] != rec["files_sha256"][name]`). The author argues that under the local harness the mutant is
   equivalent: the run has already checked every source file against the receipt, and `copy_noatime` refuses a
   copy that does not re-hash to the bytes it read. Could a test (for example a tampered receipt, or a source file
   changed between the receipt check and the copy) make that mutant non-equivalent? If so, describe the test.
7. Are there guards in the change that no test would catch being removed, beyond the 75 mutants listed? Name them.
8. Anything else that is wrong: correctness, a test that passes for the wrong reason, a receipt field that misstates
   what happened.

## How to answer

A numbered list of findings, each labelled MAJOR (it would let a protected file be read without O_NOATIME, linked,
written, or accepted after a change; or a wrong output be trusted), MINOR (a real defect of lesser consequence) or
NIT. For each: the file and line, what is wrong, and a concrete failing case. Say plainly when you find nothing for a
question. Do not propose rewrites beyond what a finding needs.
