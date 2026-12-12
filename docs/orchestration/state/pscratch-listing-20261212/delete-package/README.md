# pscratch cleanup DELETE package

This package deletes the SAFE roots of the run-2 dry run (`../dryrun-receipts/run2-20261212T132307Z/`) under the
director's DELETE GO. It is not live until that GO. Its window declares FAMILIES `pscratch_delete`, zero reserve, with
a plain release, and runs in the reserved slot. It must release by 2026-12-13T00:30Z.

## Files
- `build_delete_list.py` (laptop) builds `delete-list.tsv`, `listing-roots.tsv` and `build-summary.txt` from:
  - `../dryrun-receipts/run2-20261212T132307Z/final-reverse/dryrun.json.txt`, the run-2 probe re-finalized with the
    reverse borrow pass and the durable-HEAD rule;
  - `../listing-20261212T111213Z/listing.json`;
  - `hold-roots.tsv`;
  - `allow-pinned.tsv`;
  - `../dryrun-package/prot.txt`.

  Re-running it is how an objection lands: add one `hold-roots.tsv` row (path, verdict KEEP or NEEDS-OWNER, reason,
  source), re-run, then re-pin the new shas in `deleter.py` (LIST_SHA) and the connect (LIST_SHA, DELETER_SHA). The
  fence checks that the pins agree.
- `delete-list.tsv` is the per-root baseline: HEAD, status counts, root mtime, newest mtime, inodes, the durable ref,
  and the allow basis.
- `listing-roots.tsv` holds all 573 listing roots, for the borrowed-by gate.
- `deleter.py` is the remote half. Its header lists the order: gates, borrowed-by scan, fixed-point pass, per-root
  re-check, rm, deadline. It runs in `--mode dry` or `--mode delete`.
- `connect_pscratch_delete.sh TOKEN OUTDIR MODE` makes one ssh to a saul login node.
  - EXCLUSIVE in code: `~/.cov2d/window.lock` must hold exactly one block (any lane, HELD or PENDING, counts), and it
    must be this token's: lane cov2d, zero reserve, `families=pscratch_delete`.
  - Remote gates: loginNN, exact HOME, `squeue --all` empty, sacct with no unended job of ours.
  - It re-checks the shipped sha256, runs the deleter (nice 19, self-deadline 4200 s) and fetches
    `delete-receipt.tsv` and `deleter.json`.
  - Local wall: 5100 s.
- `fence_pscratch_delete.py` and `plants_pscratch_delete.py` are the fence and its plants. The plant runner checks
  anchors only by default; `--run` runs the full suite and needs an ops slot.

## Rules carried here (director rulings of 2026-12-12)
- **Delete set** = final SAFE (167), minus holds, minus any root without a durable HEAD.
- **Durable HEAD (D01, also in finalize.py):** the HEAD must be an ancestor of origin/main, or of a pushed
  `refs/tags/evidence/*` tag. 159 are on main. 8 are only in `evidence/preserved-pet-gate6-strategy-20260825-a05baab1`
  (7) and `evidence/preserved-pet-gate6-gap1-20260830-310d7e63` (1).
- **Reverse borrow pass (finalize.py):** `pet-matrix-exec-20260916` is NEEDS-OWNER. It is the alternates target of the
  kept `pet-a1-exec-20260918`.
- **Pinned inputs:** the builder reports every path pinned in an origin/main `docs/**/inputs-sha256.txt` that lies in
  a SAFE root. A hit in a delete root refuses the build unless `allow-pinned.tsv` names that root. The basis goes into
  the list and into the deleter's receipt line. One allow row:
  `methods-paper/sf1-20261019/deploy-4f5a613f`. It is named in LL5D newpins and the old Stage F sf1 manifest, at lines
  44-49 of both, but LL5D does not read it. It is a clean checkout of 4f5a613f, which is an ancestor of origin/main.
- **Borrowed-by (binding, live):** before any delete, the deleter reads the alternates, http-alternates and commondir
  of every listing root, and the gitdir (plus its commondir) of a `.git` file. It reads exact paths with O_NOATIME and
  no readdir.
  - A delete root that a surviving root names is REFUSED. Surviving means a listing root not in the delete set, or a
    delete root that was skipped, refused or not started.
  - Any unreadable borrower refuses every delete.
  - The dry run's probe never read http-alternates, and the other 251 listing roots were never probed. That is why
    this live gate, not finalize, is binding.
- **Re-check before rm:** the chain below ROOT has no link. The root is a dir owned by us. Root mtime, `.git` dir,
  repo config, HEAD and status counts (changed, untracked, ignored) must match the dry run. The newest mtime of the
  whole tree (lstat walk) must equal the listing's. Any change makes the root SKIPPED, with the reason.

## Notes
- The 20 `deploy` roots in the delete set are deploy-like by NAME only. Each has a `.git` dir (a clean checkout); the
  TSV kind came from the listing's name pattern. A deploy root without `.git` is never SAFE.
- The newest-mtime baseline is the listing's (11:12–12:02Z). A root changed after that is SKIPPED, which fails safe.
- The connect's EXCLUSIVE check runs at connect time. A window that opens after it does not stop a running delete.
