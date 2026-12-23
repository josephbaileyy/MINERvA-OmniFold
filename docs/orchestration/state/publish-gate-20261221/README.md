# PUBLISH-GATE-CHECK: pr_precheck.sh CHECK 7 (infra-247, 2026-12-21)

## Why

Merging #2484 put a "not published" reissue npz
(`setA-completeness-20261212/rebuild/out-20261221/reissue-prepared/covariance_eavailW.npz`) onto public main. The
director's merge precheck had no check for data products.

## The tool and its install

`~/director-tools/hub/pr_precheck.sh` is a hub tool. It is not in this repository, so this directory holds only its
receipt and this note.
- Before: sha256 3a2e2250ab5b9de06d063920b125b498dc2b9f63368392658007136aad28855b. It is kept as `pr_precheck.sh.before`.
- After: sha256 e9a8969f440c9eb82749f7c855e514ca192b84ea368ca77330634180d4273f95. The director OK'd it (DIR-OK), and it
  was installed 2026-12-21 ~17:22Z.
- Revert: `cp -p ~/director-tools/hub/pr_precheck.sh.before ~/director-tools/hub/pr_precheck.sh`

## What CHECK 7 does

It looks at the files the PR adds or changes against the merge-base (`git diff --no-renames --diff-filter=d -z`), so
deleting a file never counts. A file is a data product if it is:
- anywhere in the repo: `*.npz *.npy *.root *.h5 *.hdf5 *.parquet` (each also with .gz/.bz2/.xz/.zst), or an archive
  `*.zip *.tar *.tgz *.tar.{gz,bz2,xz,zst}`;
- or `*.json *.csv *.tsv *.yaml *.yml` under a directory whose name starts with `release-package`, `result-products` or
  `reissue`, or under `rebuild/out*/`.

Matching ignores case. Logs, notes and code (`.txt .md .py`) never count.

Every data product needs a row in `~/director-tools/hub/resume/publish-acts.tsv`: `PR HEAD PATH SHA256 DESK-REF`.
The row must match the PR, its exact head, the path, and the sha256 of the blob at HEAD:PATH, and DESK-REF must be the
desk's record that Joseph saw the file. Rows are written only from a desk-relayed Joseph decision. Each product prints
on its own line with its sha256, its size, and why it is covered or not. Any uncovered product fails the check.

## Evidence

- Self-test: 59 of 59, 14 of them new for CHECK 7: hit, miss, row present, stale head, wrong sha, missing desk-ref,
  malformed row, deletion, a non-ASCII path, and the release-directory patterns.
- Replay on #2484 (head 2078f311, merge-base 771067c6), run read-only: all 5 of its data products are caught (4 json under
  `rebuild/out-20261221/`, and the npz).
- Over the last 60 merges on main (2026-12-20 08:20Z to 2026-12-21 13:15Z), only #2484 hits.
- Verify run after install, on open #2495: all 7 checks OK; CHECK 7 reported "no data products (11 ...)".
- Hand mutants: `receipts/mutants-pr_precheck-check7-e9a8969f…txt`, 13 of 13 killed (slot 2, 2026-12-21).
