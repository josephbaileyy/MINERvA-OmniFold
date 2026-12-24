# Copy HPSS (universes): post-archive verdict

Job 63027160 (`enscopy_hpss`) ran under DIR-GO-COPY-HPSS-20261211. It was submitted at M
`edee0c28745873af76a433ecb458b50cd41e8cc9` (connect `5436265b…`, login `6b970879…`); the submit OUT is
`../universes-hpss-submit-20261211T184855Z/`. Its output came back by the fetch OUT
`../universes-hpss-fetch-20261211T190357Z/s.out` (DIR-GO-COPY-HPSSFETCH-20261211).

`verify_hpss.py` checks that fetch against two committed fetches: the list fetch
(`../../universes-list/universes-list-fetch-20261211T125750Z/s.out`, list.tsv sha256
7a33c66e3d6e24efb193637d4fa81da8b879a4e1c65f4306583e427d20029340) and the copy fetch
(`../../universes-copy/universes-copy-fetch-20261211T142717Z/s.out`, COPY.SHA256SUMS sha256
d549a9ab8268ea2dc4928a619bae52888d346f950b1cd975e4282b06e24a4be7 and COPY-RECORD.json).

Command, run from `runs/` (all paths are repo-relative):

    python3 -I universes-hpss/hpss-check/verify_hpss.py \
        universes-hpss/universes-hpss-fetch-20261211T190357Z/s.out \
        universes-list/universes-list-fetch-20261211T125750Z/s.out \
        universes-copy/universes-copy-fetch-20261211T142717Z/s.out \
        7a33c66e3d6e24efb193637d4fa81da8b879a4e1c65f4306583e427d20029340 \
        d549a9ab8268ea2dc4928a619bae52888d346f950b1cd975e4282b06e24a4be7 63027160 \
        /home/j/josephrb/mnv-ensemble-copy-20261211/ensemble-arraysa-universes-20261211T033148Z.tar

Result (`verdict.txt`): **VERDICT PASS (0 failed)**, H1a–H8.

The verifier was tested before it was used on this fetch. `make_plant.py` builds a synthetic fetch from the same
committed list and copy fetches. The good fetch gives rc 0, and each planted fault gives rc 1 at its intended check:
a member digest (H2, H2b), a dropped member (H2, H2b, H4), the read-back stream sha (H3), hashverify (H6), and sacct
(H8). `plant-tests.txt` has the results.

## What the archive holds (the director's checks)

- **Members:** 1574 = the 1572 list files + `COPY.SHA256SUMS` + `COPY-RECORD.json`. They are all under
  `ensemble-arraysa-universes-20261211T033148Z/`, the CFS copy's basename, in list order.
- **Bytes:** the member bytes are 25,799,436,682 = 25,799,261,794 (list files) + 174,329 (sums) + 559 (record).
  The job's pass 1 printed the same (`pass 1: 1574 members, 25799436682 bytes`). The tar stream is 25,801,000,960 B,
  which `hsi ls -l` after the rename also shows. The 1,564,278 B difference is the tar headers, padding and end
  blocks.
- **Member sums against d549a9ab:** H2 shows the job's `manifest.tsv` is exactly the expected (digest, size, name)
  list. H2b counts it directly: 1572 of 1572 COPY.SHA256SUMS rows are archive members at that digest. The job's
  stream step refuses any member whose streamed bytes hash differently from the pinned sums
  (`ensemble_hpss.py stream`).
- **Full read-back:** yes, measured, not inferred from the exit code. `hsi get` returned all 25,801,000,960 B
  (get.log). The job re-read the archive from HPSS: `read-back: 1574 members, 1574 equal to the manifest of 1574;
  stream sha256 4119dfe1… EQUAL` (H3). Each member was re-hashed from the HPSS bytes and compared as
  (sha256, size, name) with the manifest, and the whole stream's sha256 equals the put stream's. The independent
  `tar -tvf` of the same bytes lists 1574 members with names, sizes and order equal to the manifest (H4, parsed here
  from tvf.txt). HPSS's own `hashcreate`/`hashverify` (md5) are rc 0 / OK.
  - Limit: the fetch holds the job's read-back summary line and its full tvf listing. It does not hold the 1574
    per-member read-back digests, which `ensemble_hpss.py verify` keeps in memory and compares there. So the
    per-member equality is the job's comparison, read from its output; it is not recomputed here.
- **Source unchanged:** `members after: 1574 of 1574 unchanged` (inode, size, mtime and ctime of each CFS member
  after the read-back) (H5).
- **CFS source visible on the xfer node** (the open question on Licenses `scratch:1,hpss:1`, no `u2`): yes.
  hpss.out shows `node login15 … dest /global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/ensemble-arraysa-universes-20261211T033148Z`,
  and pass 1 lstat'd all 1574 members there.

## Throughput

sacct: start 2026-12-11T18:51:26Z, end 18:58:29Z, ElapsedRaw 423 s (sacct prints PT: 10:51:26–10:58:29), COMPLETED
0:0 on login15, MaxRSS 223740K.
- Whole job: 25,801,000,960 B / 423 s = 61.0 MB/s per pass. That is 122.0 MB/s across the put and the get together,
  plus the pilot, hashcreate, hashverify and the checks.
- hsi's own rates, verbatim: put `25801000960 bytes, 240794.8 KBS (cos=5)`; get `25801000960 bytes, 127382.2 KBS`.
- Read 3 estimated an hpss hour would need about 14.3 MB/s across both transfers. This run used 7:03 of its 02:00:00
  limit.

## Notes

- HPSS quota: before the job it was 479.92 GiB of 512.00 GiB (93.7%) charged to m3246. `quota-after.txt` is
  byte-identical to `quota-before.txt`, so the HPSS accounting had not updated by the end of the job. Adding this
  archive's 24.03 GiB gives about 503.95 GiB, 98.4%. A further archive of this size would not fit.
- The CFS copy is untouched by this phase; it was only read.
