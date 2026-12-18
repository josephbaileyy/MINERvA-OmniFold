# pscratch cleanup dry run (read-only)

Ops' dry run over the 45 cleanup candidates in `delete-candidates-slice-20261217.tsv` (pinned:
sha256 5012b10300b41cae1f5ab9705c964d01033908e12109b12df0eb6b2428f4f547). Rev 3, DIR-RULING-PSCRATCH-20261217 item 1:
a ~50 GiB slice (13 whole runs, 45 roots, 50.89 GiB, 942,311 inodes, newest mtime 2026-11-06T15:19:15Z) of the 151
roots in ops' 12-12 candidate list (hub/pscratch-cleanup-candidates-roots-20261212.tsv) that run 2 never probed, in that
list's rank order (oldest runs first). The 155 roots run 2 probed and did not find SAFE are not candidates. The TSV
passes hub/prot_two_form_check.py (both forms, prot.txt 9de02274). Runs 1-2 (322 roots, `delete-candidates-124.tsv`,
50c69a81) are in git history and `../dryrun-receipts/`. Nothing is deleted. Under the director's GO: Option B and the atime terms
as for the pscratch listing.

## Files
- `prober.py`: remote, Python 3.6, stdlib. One record per candidate root; remote verdict EXCLUDED | NEEDS-OWNER |
  SAFE-PENDING-ORIGIN.
- `connect_pscratch_dryrun.sh TOKEN OUTDIR`: one ssh to a saul login node. It runs these gates in order: loginNN host,
  exact HOME, `squeue --all` empty, `sacct` with no unended job of ours (14 days). Then it ships the prober, the TSV and
  prot.txt into a private `$HOME/.psdry.*` dir, re-checks their sha256 remotely, runs the prober niced (cap 5400 s,
  per-root 300 s), streams `probe.json` and `probe.txt` back and removes the dir. Exits: 0 ok, 2 local refusal,
  3 failure, 4 host/HOME, 5 job gate.
- Links above the work: the NERSC home dir is a symlink (the first real run refused on it: receipt efa22857, login22).
  The prober therefore checks the run dir BY ITSELF (prefix, no `..`, lstat: not a link, a dir, our uid, mode 0700)
  and never its parent; files inside the run dir (TSV, prot list, out dir) also need a non-link parent. The user dir
  is checked once by `realpath` against `ROOT_REAL` (a mismatch refuses the run; `probe.json` records
  `root_realpath`); the no-link chain starts BELOW it. The fence runs every behaviour probe three times: home a
  symlink (as on NERSC), home a plain dir, and home and user dir both symlinks.
- `finalize.py --probe OUTDIR/probe.json --tsv delete-candidates-124.tsv --repo <laptop clone> --out NEWDIR`: laptop.
  It runs `git fetch origin` once, checks each HEAD (and each local branch or stash tip) against `refs/remotes/origin/*`,
  and writes `dryrun.tsv`, `dryrun.json` and `summary.txt`.
- `fence_pscratch_dryrun.py`, `plants_pscratch_dryrun.py`: the fence (one RESULT line) and its plants.

## Verdicts
- **EXCLUDED** (never delete) if any of these holds:
  - a symlink or missing component on the path to the root, or the root is not a dir;
  - `.git` is a symlink;
  - a `.git` file whose gitdir is outside the root, under a protected path, or inside a protected ancestor;
  - repo config defines a filter driver, or commondir/alternates point outside the root;
  - no HEAD, or a git error or timeout;
  - the HEAD is not on origin (finalize);
  - not probed before the cap.
- **NEEDS-OWNER**: modified or staged entries; any untracked or ignored path outside the allowlist; submodules; a
  local branch or stash not on origin; any deploy dir without `.git`. The owner is the TSV's `run` column.
- **SAFE**: a clean git root whose untracked and ignored paths are all allowlisted, whose HEAD and local refs are on
  origin, and with no other reason.
- **finalize, after 2026-12-12 run 2** (director rulings):
  - Durable HEAD (D01): a SAFE root's HEAD must also be an ancestor of origin/main or of a pushed
    `refs/tags/evidence/*` tag. Otherwise it is NEEDS-OWNER, "HEAD only on a branch that may be deleted".
  - Reverse borrow pass: a SAFE root that a kept candidate borrows from becomes NEEDS-OWNER, "<kind> target of
    <borrower> (kept)". The kind is alternates, commondir or gitdir.
  - The re-finalized run 2 is in `../dryrun-receipts/run2-20261212T132307Z/final-reverse/`.
  - The pass only sees what the probe recorded. The probe never read http-alternates, and non-candidate listing roots
    were never probed. The deleter's live borrowed-by gate (`../delete-package/`) is therefore the binding check.
- The plant runner checks anchors only by default. `--run` runs the full suite and needs an ops slot.

## Build/cache allowlist (as in prober.py)
A path is allowlisted when any directory component is `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`,
`.ipynb_checkpoints`, `build`, `.eggs`, `.tox`, `.nox`, or ends with `.egg-info`, or when its file name ends with
`.pyc`, `.pyo`, `.o`, `.so`, `.a`.

## Git calls (remote)
`/usr/bin/git -C <exact TSV root> -c core.fsmonitor=false -c status.showUntrackedFiles=all` plus one of:
- `rev-parse --verify -q HEAD`
- `symbolic-ref -q HEAD`
- `for-each-ref --format=... refs/heads refs/stash`
- `status --porcelain=v1 --ignored -z --ignore-submodules=all`

The environment is built from scratch: PATH=/usr/bin:/bin, LANG/LC_ALL=C, HOME=the private run dir,
GIT_OPTIONAL_LOCKS=0, GIT_CONFIG_NOSYSTEM=1, GIT_TERMINAL_PROMPT=0. No GIT_* or SLURM_* variable is inherited. There
is no fetch and no network on the remote side.

## Notes for reading the result
- **Remote URLs:** each git root's remote URLs are read from `.git/config` (text only, no git call), with any
  `user:password@` part removed. finalize checks reachability against ONE laptop repo's origin. A root cloned from
  another upstream (e.g. the MINERvA101 tool repos) is therefore EXCLUDED "HEAD not on origin" unless finalize is
  pointed at that repo. summary.txt groups those roots by remote URL.
- **Worktrees:** a git-file root whose gitdir lives in another repo's `.git/worktrees/` is EXCLUDED by rule (gitdir
  outside the root). Its main repo is named so the owner can prune the worktree there.
