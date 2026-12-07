# For Joseph: removing one scratch directory (DRAFT, 2026-12-07)

**What it is.** `/pscratch/sd/j/josephrb/ibucov-f-run2/` is the working directory of one finished coverage study. It
holds 39,498 files, 714 GB in all, almost all of it input copies. A read-only listing on 2026-12-07 counted every file
(0 errors). Nothing has been deleted. Removal needs your answer first, then cov2d's check and the director's go.

**What is in it, and where else it is kept:**
1. **Input copies (712 GB, 19 files).** All but one were copied in from elsewhere, and each copy's checksum was
   recorded.
   - The big ones, the ten lateral-systematic files (538 GB) and two 2D files, are copies of files that sit on the
     project disk (CFS).
   - The 171 GB universe file is a copy of a scratch file. cov2d copied that file to the project disk today; its record
     is not yet merged.
   - Four small inputs (about 0.26 GB in all) are copies of scratch files that no record shows kept anywhere else.
   - One file (0.14 GB) was generated here, not copied. It is held back from removal until the director rules.
2. **Run outputs (0.14 GB, 3,462 files).** 3,426 are already saved in the repository, matched by name and size. The
   other 36 are listed by name.
3. **A copy of the code (2 GB).** It is the repository exactly as at a commit on main. No file differs from git.
4. **Small job files** are counted with item 2.

**What could not be recovered after removal:**
- **Never saved, lost for good:** 15 run logs (about 45 MB, the GPU jobs' own log files); the 4 result files of the
  smoke test; 1 result file of the reproducibility test; 1 copy of a pilot batch script; and 5 temporary submission
  files. The 4 checksum files and 6 batch scripts left in the 36 have same-size copies saved under other names.
- **Lost only if their scratch originals are also gone:** the four small inputs in item 1 (about 0.26 GB). This page
  does not know whether those originals still exist.
- **Everything else** is kept elsewhere: on the project disk, in the repository, or in the code's own history.

Your answer is yes or no to removing all of it except the one held-back file. A narrower answer works too, for example
keeping the logs.
