# pscratch cleanup DELETE package

**ROUND 4 (2026-12-18, ops; DIR-RULING-PSCRATCH-DELETE-R4-1218 (A)).** Same 42-root list, deleter and builder as round 3.
The round-3 connect was refused at 09:30:25Z by its own `local_gate.py` (rc 2, before any ssh; receipt
`../delete-receipts/refused-20261218T093025Z/`): 11 lines in recently changed files on origin/main name a shared clone.
The director reviewed them (all are text about local mutation-runner mirrors, a guard that refuses alternates, or a read)
and ruled them allowed by name. Changes:
- `local-gate-allow.tsv` (new): exactly those 11 rows, each `path`, `line`, `blob` (the file's blob id at origin/main),
  `line_sha256` (sha256 of the exact line) and `text`. `local_gate.py` pins it as `ALLOW_SHA` and lets a hit pass, printed as
  `ALLOWED`, only on an exact match of all four keys. Any edit to an allowed file changes its blob, so its hits refuse again;
  any new hit refuses as before. The connect re-pins `GATE_SHA`.
- Fence: `LOCAL-GATE-ALLOW` (11 rows, pinned, matching keys), four new fixture probes (`LOCAL-GATE-PROBE-ALLOWED`,
  `-ALLOW-STALE` (wrong blob), `-ALLOW-LINE` (wrong line), `-ALLOW-SHA` (unpinned file)), and `LOCAL-GATE-REAL`: the package's
  `local_gate.py` run on `--repo` exactly as the connect runs it. Round 3's fence modelled the gate on fixtures only, so the
  refusal showed up only at connect time; now the GO-time fence shows it.
- Plants: 4 new real plants (allow file loses a row; allow ignores the blob; allow ignores the line; no ALLOW_SHA check) and
  1 new control (allow file rewritten byte-identical): 118 = 112 real + 6 controls. The plant runner re-pins `ALLOW_SHA` before
  `GATE_SHA`.

**ROUND 3 (2026-12-18, ops; DIR-RULING-PSCRATCH-HEADROOM-1218 (A)).** The current list is the 42 SAFE roots of dry run 3
(`../dryrun-receipts/run3-20261217T142314Z/finalize/dryrun.json`, 45 roots: SAFE 42, NEEDS-OWNER 0, EXCLUDED 3), held 0,
allowed 0: 880,737 inodes, 47.53 GiB, every HEAD durable via origin/main. Changes from round 2:
- `build_delete_list.py` N_FINAL 45; `deleter.py` N_LIST 42 and LIST_SHA 3af7b1e4; the connect re-pinned (LIST_SHA, DELETER_SHA).
- Run 3 was finalized 12-17 by the pre-12-12 `finalize.py` (2e237767), which had neither the reverse borrow pass nor the
  durable-HEAD rule, so its record has ONE file and no `head_durable`. The builder re-checks durability; the fence now
  runs the reverse pass on the record (must move nothing) and on it with one injected borrow (must move that root),
  and re-derives each SAFE HEAD's durability against the laptop clone's origin/main.
- The fence reads the 12-12 fix-up rows' HEAD/inodes/basis from the ROUND-2 delete list, by `git show` at ab74f1d8,
  pinned by sha aca2e645 (the round-3 list no longer holds those roots). The fix-up modes are unchanged.
- The fence needs CPython 3.9 (its static gates compare 3.9 `ast.unparse` text; the PYTHON-3.9 gate refuses other
  versions). On omni-fleet: `/home/agent/.local/share/uv/python/cpython-3.9-linux-x86_64-gnu/bin/python3.9`.
- Plants: round-2 anchors replaced (d5617470 hold, sf1 allow, the 0.88 GiB row, the PET reverse move); 111 plants.
The sections below describe round 2 and still hold for the code.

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
  source), re-run, then re-pin the new shas in `deleter.py` (LIST_SHA, N_LIST) and the connect (LIST_SHA,
  DELETER_SHA). The fence checks that the pins agree.
- `delete-list.tsv` is the per-root baseline: HEAD, status counts, root mtime, newest mtime, inodes, the durable ref,
  and the allow basis.
- `listing-roots.tsv` holds all 573 listing roots, for the borrowed-by gate.
- `deleter.py` is the remote half. Its header lists the order: gates, borrowed-by scan (listing roots plus new
  top-level dirs), fixed-point pass, ASK before each root, per-root re-check, rm, deadline, STOP-ON-FIRST. It runs in
  `--mode dry`, `--mode delete`, or the fix-up modes `--mode fixup-dry` / `--mode fixup` (section below).
- `local_gate.py` (laptop, pinned in the connect) is the post-listing gate, director ruling (2a).
- `connect_pscratch_delete.sh TOKEN OUTDIR MODE` makes one ssh to a saul login node.
  - EXCLUSIVE in code, at start: `~/.cov2d/window.lock` must hold exactly one block (any lane, HELD or PENDING,
    counts), and it must be this token's: lane cov2d, zero reserve, `families=pscratch_delete`.
  - LOCAL GATE before the ssh: `local_gate.py` must end `LOCAL GATE OK` with rc 0.
  - Remote gates: loginNN, exact HOME, `squeue --all` empty, sacct with no unended job of ours.
  - It re-checks the shipped sha256, runs the deleter (nice 19, self-deadline 4200 s) and fetches
    `delete-receipt.tsv` and `deleter.json`. The deleter's stdout (its verdict lines and ASKs) lands in `console.txt`.
  - EXCLUSIVE during the run, before EACH root (see below). Exit 7 = STOPPED, exit 8 = STOP-ON-FIRST: release the window and report.
  - Local wall: 5100 s.
- `fence_pscratch_delete.py` and `plants_pscratch_delete.py` are the fence and its plants. The plant runner checks
  anchors only by default; `--run --repo CLONE [--shard K/N]` runs the full suite (or shard K of N: the real plants
  dealt round-robin, each exactly once across the shards; every control and the baseline in every shard) and needs an
  ops slot; `--plan N` prints and checks the shard split without running anything; `--one NAME --repo CLONE --out
  FILE` runs one plant and keeps the fence's full output. The 4-worker runner is
  `~/cov2d-ops/scratchpad-20261212/pscratch-delete/run_plants_4.sh PKG_DIR REPO OUTDIR` (nice 19, BLAS/OMP threads 1,
  /usr/bin/python3 3.9). Its merged `summary.txt` gives own-gate N/total, the controls, start/end UTC and each shard
  output's sha256. It fails closed on a missing shard, rc != 0, a baseline that is not CLEAR, a MISSED plant, a
  tripped control, or a real plant that ran zero or two times. The fence runs each section under its own try and
  never returns early after a failed run, so one broken probe cannot hide the others; every verdict gate also counts
  receipt rows, so a duplicated row cannot hide behind a later one.

## Rules carried here (director rulings of 2026-12-12)
- **Delete set** = final SAFE (167), minus holds (4 today), minus any root without a durable HEAD: 163 roots.
- **Durable HEAD (D01, also in finalize.py):** the HEAD must be an ancestor of origin/main, or of a pushed
  `refs/tags/evidence/*` tag. Of the 163, 155 are on main. 8 are only in `evidence/preserved-pet-gate6-strategy-20260825-a05baab1`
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
- **EXCLUSIVE during the run (ruling 1, binding):** the remote script goes in over the ssh's stdin as ONE function, so
  bash parses all of it before anything runs and the rest of stdin belongs to the deleter. Before each root it may
  delete (dry mode too), the deleter prints `ASK <n> <path>` and waits for one line. The laptop connect re-reads the
  lock and answers `GO` only if the lock still holds exactly our one block and `<n> <path>` is that row of the list;
  otherwise `STOP`, and every later ASK gets `STOP` too. On anything but `GO` (or EOF, or 300 s of silence) the deleter
  starts no further root, records the rest NOT-STARTED, and writes its receipt. The connect fetches it and exits 7.
  A root already being deleted when another window opens finishes; the next root does not start. Tested with a fake
  lock in the fence: a block planted after root 1 stops the run before root 2.
- **Post-listing roots (ruling 2, binding):**
  - (a) `local_gate.py`, before the ssh: `git fetch origin`, then every file under `docs/` and `nd-unfolding/` that
    changed on origin/main since 2026-12-12T11:12:00Z (commit time, plus every first-parent step since then, so an
    older branch merged after the start counts) is grepped for `clone` with `--shared`, `--reference`, `--local` or
    `-s`, or `objects/info/alternates`, or `GIT_ALTERNATE_OBJECT_DIRECTORIES`. Excluded: this listing dir, test and
    stand-in files (a `tests`/`test`/`standin`/`standins` path component, `test_*`) and mutation runners (`mutants_*`).
    Excluded hits print as EXCLUDED; any other hit refuses and names `file:line`.
  - (b) the deleter: ONE readdir of `/pscratch/sd/j/josephrb` (the top only). Each top-level dir that is not a listing
    root and not protected is read like a listing root (alternates, http-alternates, commondir; a `.git` file's
    gitdir) and joins the borrowers as a survivor, so a delete root it names is REFUSED. Names are exact (path or
    path + `/`); a lookalike names nothing. Top-level links are listed in `deleter.json`, not followed. Children of
    those dirs are NOT read: that would need a readdir of each, so this covers the top level only.
- **Recent mentions (D01, builder):** a delete root named (then `/` or any non-path character) in an origin/main file
  changed since 2026-12-01 refuses the build unless it is held or has an allow row. Excluded: this listing dir and
  `MANIFEST.tsv`. Today's hits: sf1 (allowed, above); `pet-amended-exec-20260915` and `pet-optimizer-exec-20260915`
  (allowed: named only in `nd-unfolding/tests/s1_neither_inventory.tsv`, a text inventory); `s1-20261024/deploy/d5617470`
  (held: eav139); and three held NEEDS-OWNER for a ruling, `k0r2/clean`, `s5p-parallel-reproduction/fresh-3a80aa74`
  and `exec-20260907` (their reasons are in `hold-roots.tsv`).
- **eav139:** `s1-20261024/deploy/d5617470` stays HELD this round (eav139 12-12: not read at run time; owner releases
  it for a LATER round). eav139 objects if `s1-20261024` as a whole, or its `s1_assembly.npz`, ever joins a list.
- **Re-check before rm:** the chain below ROOT has no link. The root is a dir owned by us. Root mtime, `.git` dir,
  repo config, HEAD and status counts (changed, untracked, ignored) must match the dry run. The newest mtime of the
  whole tree (lstat walk) must equal the listing's. Any change makes the root SKIPPED, with the reason.

## FIX-UP of the 16 INCOMPLETE roots (2026-12-12; needs its own director GO)
The 16:04Z delete run (`../delete-receipts/run-20261212T160424Z/`) deleted 147 roots and left 16 INCOMPLETE: `rm -rf`
hit `Permission denied` under deliberate A-2(g) read-only deploy dirs (`mnv_source_manifest.py --apply-readonly`). The
deleter also went on past the first INCOMPLETE, against the GO's "stop at the first unexpected error" (an incident).
This revision adds:
- **STOP-ON-FIRST (every mode, binding):** the first INCOMPLETE stops the run. No further root starts, the rest are
  NOT-STARTED (`STOP-ON-FIRST: row n ...`), and the connect exits **8** (release the window and report). In the fix-up
  modes, ANY verdict other than DELETED / FIXUP-DRY-OK stops the run the same way. ANY REFUSED row exits 8 in every
  mode, the borrowed-by-unknown and borrow-cycle pre-pass refusals included: the connect counts INCOMPLETE, REFUSED
  and STOP-ON-FIRST rows itself, so an all-REFUSED run never reads as PSDEL OK (fence CONNECT-ALLREFUSED-DELETE-19).
- **A-2(g) measure:** in dry and delete mode, the newest-mtime walk counts the dirs without u+w. Each verdict reason ends
  `non-writable dirs before rm: N`, and `deleter.json` carries the counts.
- **showquota** runs on the remote before and after the deleter. Both outputs go to `OUTDIR/showquota.txt` (inode %).
- **Fix-up inputs** (`make_fixup_inputs.py`, laptop):
  - `fixup-list-16.tsv` holds the INCOMPLETE rows of the committed receipt, with the delete list's HEAD, inodes and
    basis, the receipt row number, and the run's start (16:08:54Z) as the cutoff.
  - `fixup-tracked.tsv` is `git ls-tree -r` of each row's HEAD in the laptop clone (32,241 paths).
  - Both are pinned in the deleter (FIX_SHA, TRACKED_SHA) and the connect. The fence re-derives both from the receipt,
    the delete list and the laptop clone.
- **`--mode fixup-dry` / `--mode fixup`** take the fix-up list in place of the delete list. All the run gates still
  apply: borrowed-by scan, ASK/GO before each root, chain, owner. HEAD and status cannot be re-checked on a partial
  tree, so ONE `os.walk` (followlinks=False, lstat only) checks each root instead:
  - **IDENTITY** (director-bailey): every remaining path must be tracked at the recorded HEAD (a dir: a prefix of a
    tracked path), a leftover `.git`, or build/cache allowlisted exactly as the dry run's prober. Anything else is
    REFUSED. A wrong HEAD shows up the same way, as paths that HEAD does not track.
  - **CUTOFF:** no remaining file may be newer than the delete run's start, else SKIPPED.
  - **fixup-dry** changes nothing and reports each root's count of read-only dirs.
  - **fixup** then gives u+w to exactly those walked dirs, then runs `rm -rf -- <exact root>`. Each dir is opened
    O_NOFOLLOW|O_DIRECTORY, its realpath must be inside the root, it must have the same dev/inode the walk saw and be
    ours, and `os.fchmod` on that fd adds only u+w. A link is never followed, and nothing outside the root changes.
    Files need no change, since unlinking a file needs only u+w on its parent dir.
- **Order for the GO:** fence CLEAR at the merged M, then plants `--run` in an ops slot, then the GO bundle. Then
  ONE window (FAMILIES `pscratch_delete`, zero reserve, exclusive): **fixup-dry first**. Run `fixup` only if all 16 are
  FIXUP-DRY-OK, or on the director's ruling over the rest. The fix-up needs no unended job of ours (the remote job
  gate refuses otherwise).
- The fence must run under `/usr/bin/python3` (its shebang). Its static gates compare `ast.unparse` text, which differs
  across Python versions. Another version fails closed.

## Notes
- The 20 `deploy` roots in the delete set are deploy-like by NAME only. Each has a `.git` dir (a clean checkout); the
  TSV kind came from the listing's name pattern. A deploy root without `.git` is never SAFE.
- The newest-mtime baseline is the listing's (11:12–12:02Z). A root changed after that is SKIPPED, which fails safe.
- The EXCLUSIVE check runs at connect time and again before each root. A window that opens mid-run stops the run
  before its next root; the root in progress finishes.
- Protected top-level dirs are never read, so a protected dir that borrows from a delete root would not be seen. The
  protected list is the pinned 36 lines; none of them is in the delete set or contains a delete root.
