# EAVAIL139 P diagnosis: the cv read (2026-12-06)

**Why.** P's job 62727334 STOPped (receipt `../receipts/fetch-20261206/`). The cv family's equiv unit refused with
"the patch has 0 sentinel rows (by value), not the expected 2801". The director's ruling 3 (2026-12-06) asks for one
read-only measurement before the mask is fixed. The same read settles U-A's 2a risk (c): whether binding 1's A1 and A2
outputs agree row by row outside the sentinel rows, as `s5p_universe.check_alignment` (@d5617470:66-80) requires.

**The script.** `eavail139_cvread.py`, standard library plus numpy. Its three input paths and cov2d's protected list
(binding 3's `protected-list.txt`, sha `8573f1f7…`, 36 entries) are embedded, so one sha256 pins both.
- The inputs, all unprotected pscratch, are taken from the producers' own records:
  - `eav139-b1-run2/out/of_inputs_5d_v2.npz` (A1) and `eav139-b1-run2/out/bank_v2/cv.npz` (A2), from
    `../../binding1/receipts/fetch-run2-20261203/fetch-run2-20261203/out/check.stdout.txt`;
  - `eav139-b3-p/cv/out/cv5d_redump139.npz`, from `../receipts/fetch-20261206/out/cv/out/redump-cv5d.stdout.txt`.
- Each is tested against all 36 protected paths (EQUAL, UNDER, ABOVE) before any open; none is related, and no atime
  file on main names any of them.
- Every open is `O_RDONLY | O_NOATIME | O_NOFOLLOW`, of a regular file, with an lstat identity (ino, dev, size,
  mtime_ns, ctime_ns, atime_ns) before and after. Any change exits 4. Nothing is written.
- It prints one JSON object of counts and sha256s of row-index arrays, never an array.

**What it measures.**
1. Per MCgen column of A1 and A2: rows == -9999, < -9000, non-finite.
2. `check_alignment` reproduced on A1 against A2: the MCreco, pass_reco, pass_truth and measured equalities; the
   sentinel mask `any(isnan(A2)) & any(A1 < -9000)` and its count; rows differing outside it, per column.
3. The redump overlap: for each candidate mask (column c == -9999, or any column < -9000), its count, its index
   sha256, and whether A1's other rows equal the redump's, in order, in MCreco, pass_reco and pass_truth, with
   per-column counts of differing MCgen rows.

**The connect** (one, on the director's GO on this script's sha256 and cov2d's ack; a login node, since all three
inputs are on pscratch, not CFS; the job's conda python, which has numpy):

```
ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 saul.nersc.gov \
  'ulimit -v 8388608 && env -i PATH=/usr/bin:/bin HOME=/tmp OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 19 /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 -I -B -' \
  < eavail139_cvread.py > cvread.json 2> cvread-err.txt; echo $? > rc.txt
```

The memory guard (the director's GO condition, 2026-12-06): `ulimit -v 8388608` caps the remote python's virtual memory
at 8 GiB, so a surprise in the inputs fails the read instead of hogging the login node; BLAS threads are 1, so the
library's per-thread buffers stay inside the cap.

```
```

**Tests.** `test_eavail139_cvread.py`, 9 tests, on macOS (where O_NOATIME is a stand-in and atime is left out of the
identity, which the real flag guarantees on Linux). The arrays are synthetic: the tests check the counting, the
refusals (protected relation before any open; an edited protected list; no O_NOATIME; a symlink input) and a change
during the read, not the answer. The answer is the read's real output, which becomes the fixture for the mask fix.
