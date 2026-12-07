# For Joseph: removing part of one scratch directory, phase 1 (2026-12-07)

**What it is.** `/pscratch/sd/j/josephrb/ibucov-f-run2/` is the working directory of one finished coverage study:
39,498 files, 714 GB in all. A read-only listing on 2026-12-07 counted every file (0 errors). Nothing has been deleted.

**Phase 1 removes only files that have a recorded copy elsewhere. Nothing is lost in this phase.** It frees
543 GB (542,639,999,029 bytes). It needs your answer first, then cov2d's check and the director's go.

**What phase 1 removes, and where each kind is kept:**
1. **Twelve input copies (540.6 GB).** The ten lateral-systematic files and the two 2D input files. Each is a copy
   of a file on the project disk (CFS). For each one, a record in the repository shows the project-disk file with
   the same checksum as this copy.
2. **A copy of the code (2.0 GB, 36,258 files and links).** It is the repository as at a commit on main: every file
   matches git by name, kind and size. Its `.git` folder is the repository's own history.
3. **3,426 run outputs and job files (0.09 GB).** Each has a file saved in the repository with the same name (or
   the name plus `.txt`) and the same size.

**What phase 1 keeps (171.6 GB, 43 files), and why:**
- **The 171 GB universe file.** It is the only second copy of a protected original that has no project-disk or tape
  copy yet. It stays until a copy of those bytes on the project disk has been made and checked; the
  plan approved on 2026-12-07 is to make that copy from this file, so that the protected original is not opened.
- **One map file (0.14 GB).** Its original is said to be on tape, but no record in the repository yet shows the
  same checksum. It stays until one does.
- **Five small inputs (0.26 GB).** Two pseudo-data files, a library build, a flux file and one file generated here.
  No copy is kept off scratch. cov2d will put them on tape from these copies; they stay until that is done.
- **36 small run files (46 MB).** Fifteen job logs, four checksum lists, four smoke-test results, one
  reproducibility result, seven batch scripts and five temporary submission files. None was ever saved under its
  own name. Ten have a saved file of the same size under another name, which does not show they are the same. They
  stay for a small rescue copy, planned after phase 1.

The folders that hold these files stay, and so does the directory itself.

Your answer is yes or no to phase 1. Removing anything that is kept will be a later question.
