# Copy COPY (universes): post-copy verdict

`verify_copy.py` checks the fetched OUT (`../universes-copy-fetch-20261211T142717Z/s.out`) against the committed copy
list (list.tsv as extracted from the list fetch OUT `../../universes-list/universes-list-fetch-20261211T125750Z/s.out`,
the same extraction that `../../universes-list/list-check/` used; sha256 7a33c66e3d6e24efb193637d4fa81da8b879a4e1c65f4306583e427d20029340),
for job 63018083.

Command (from this directory):

    python3 -I verify_copy.py ../universes-copy-fetch-20261211T142717Z/s.out <list.tsv> \
        7a33c66e3d6e24efb193637d4fa81da8b879a4e1c65f4306583e427d20029340 63018083

Checks:
- V1: the list's sha256 is the pinned one.
- V2: the fetched COPY.SHA256SUMS is present: 1572 lines, sorted, unique, LF.
- V3: every list path appears in it with the list's sha, and nothing extra.
- V4: copy.out's DONE line gives files, bytes and the sums sha.
- V5: COPY-RECORD.json agrees, including the job, with atime_moved = 0.
- V6: sacct shows COMPLETED 0:0.

It was tested before use: a good OUT gives rc 0, a planted sha change rc 1, and a missing row rc 1.

Result (`verdict.txt`): **VERDICT PASS (0 failed)**. That is 1572 files and 25,799,261,794 B written to
`/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/ensemble-arraysa-universes-20261211T033148Z`. sacct shows
COMPLETED 0:0, RunTime 195 s, on login22. The start+10 attribute check by cov2d also matched.

`verify_copy.py` compares the job's own digests of the copied files with the list's digests, which come from the
production stage. It does not re-read the CFS tree independently. The HPSS phase archives that same CFS tree.
