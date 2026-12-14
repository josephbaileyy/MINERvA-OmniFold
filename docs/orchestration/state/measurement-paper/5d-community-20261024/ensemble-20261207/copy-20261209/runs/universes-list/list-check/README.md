# Universes copy list: the independent check (2026-12-11)

`expect.py` derives the expected list from committed fetches only. No reader's number is used.
- `arrays-a-run-20261211/fetch-20261211T051000Z/s.out`: the production fetch's PW MANIFEST, covering every file but
  `deploy/` at 05:10Z, before the verify. Rows under the 186 attempts from the verify's class-manifest and
  class-repeats are evidence; every other row must be a pinned context file of the row.
- `verify-arrays-run-20261211/fetch-20261211T074107Z/s.out`: the three receipts, at their sizes and digests.

`python3 -I expect.py <ensemble-20261207 dir> <list.tsv>` parses the list with `ensemble_copy.parse_list`. It
compares each path's kind and size, and each digest wherever the production MANIFEST holds one (1385 of 1572; the
others are 64 MiB or more, size-only there; a size-only context file is compared with the row's pin). Exit 0 on a
MATCH, 1 on any difference. It was tested on a list built from the expectation (rc 0) and on a list with one size
planted +1 B (rc 1).

`compare.txt` holds its output on list.tsv, extracted from the fetch OUT `../universes-list-fetch-20261211T125750Z/s.out`.
The extracted bytes hash to the OUT's stated 7a33c66e3d6e24efb193637d4fa81da8b879a4e1c65f4306583e427d20029340.

| | expected (fetches) | listed |
|---|---|---|
| files | 1572 (evidence 1116, context 453, receipt 3) | 1572 |
| bytes | 25799261794 | 25799261794 |
| result | | MATCH, 0 differences |

Read 6's partial reconstruction (1,572 files, 25,799,261,794 B) agrees with this. It was never a pass criterion.

## Why the job took 25 s (sacct ElapsedRaw 25; job log 12:46:07Z to 12:46:26Z)

The list step does not re-read the evidence. From `ensemble_copy_list.py` at M, it HASHES:
- the 186 done markers (`v.load_hashed`, 106,911 B);
- the 453 context files (`context_sha`, streamed, 1,218,257,881 B; one of them,
  `first/table/of_inputs_5d.table.npz`, is 1,215,420,643 B);
- the 3 receipts (`pinned`, 235,950 B).

That is 642 files and 1,218,600,742 B, about 64 MB/s over 19 s. The other 930 evidence files (24,580,661,052 B) are
only lstat'd in the census. Each one's digest comes from its attempt's done marker, which the verifier checked
against the bytes, and the copy phase re-hashes every byte against it. The 1385 digests compared with the production
MANIFEST, hashed independently at 05:10Z, all agree.
