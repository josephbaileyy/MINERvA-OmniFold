# F1 GENIE v3 sample survival, stat only (tier3-design, 2026-12-14)

Ordered by DIR-RULING-S3-TUNES-VS-DATA-20261214, item 2. pscratch purges by access time. The F1 samples were written on
2026-10-28 (FD-F1-REPORT.md), so an untouched file would be purged around 2026-12-23. The v2 sixteen-region comparison
(ruling 1) needs each tune's own absolute prediction:
- gen5d `*_xsec5d.npz`, with `normalisation.convention` "sigma_totcc/13 x N_bin/N_cc";
- or, failing that, the gst sample with its splines and flux.

This check says whether those files still exist. Run it before anyone decides between "stage a copy" (its own GO) and
"regenerate" (about 0.31 node-h, FD-F1-REPORT.md:136).

**CITABLE FOR:** each of the 9 listed paths existed (or not) as a regular file at the run time, with its size and its
access and modify ages.

**NOT CITABLE FOR:**
- any file's contents or digest (nothing is read);
- that a file will still exist later;
- any comparison with data.

## What it does

`f1_survival_stat.sh <path of its staged copy>` calls `stat -c '%F|%s|%X|%Y'` once on each of 9 exact paths. It
lists no directory, reads no contents, writes nothing and moves no access time. It deletes its staged copy at exit.

Exit codes:
- 0: all 9 found;
- 1: at least one missing or not a regular file;
- 2: refused, before any stat.

**The 9 paths, all from committed records** (`fd/receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS`, and the two
`gen5d/*.meta.json` `inputs` and `normalisation` fields):
- `f1b3/gen5d/genie_v3_{ar23,g18}_xsec5d.{npz,meta.json}`;
- `f1b3/gst/genie_v3_{ar23,g18}_ALL.gst.root`;
- `f1a/graphs_{AR23_20i_00_000,G18_10a_02_11b}.root`;
- `f1a/flux_phi_t_0_100.root`.

All are under `/pscratch/sd/j/josephrb/fd-f1-20261027`.

**The protected path** (cov2d, 2026-12-14, from `cov2d-purge-audit-20261206/cov2d_protected_listing.py` PROTECTED,
sha256 8573f1f7…, = binding3/protected-list.txt; also `cov2d_protected_hpss.sh:45`):
- `fd-f1-20261027/f1b3/prep` is PROTECTED, and `fd-f1-20261027/` and `fd-f1-20261027/f1b3/` are its ancestors.
- No path here is at, under or above prep. No ancestor is listed: stat resolves each exact path by lookup only, which is
  option (a) in cov2d's answer.
- The script refuses (exit 2, no stat output) on any of:
  - a path at or under prep;
  - a path count other than 9;
  - a path outside the root;
  - a path containing `..`, `//` or a trailing `/`.
- cov2d fences the path list (EQUAL/UNDER/ABOVE against the 36 paths) before the director's GO.

## How it runs (after cov2d's fence and the director's GO, by whoever holds the NERSC session)

One foreground ssh to a Perlmutter login node, pscratch only. Login × CFS is not touched. The script goes in on stdin,
is staged in /dev/shm and checked at its sha256 before it runs:

    ssh <login> 'f=$(mktemp /dev/shm/f1surv.XXXXXX) && cat > "$f" &&
      [ "$(sha256sum < "$f" | cut -d" " -f1)" = <SHA256 of f1_survival_stat.sh> ] && bash "$f" "$f"; rc=$?;
      rm -f -- "$f"; exit $rc' < f1_survival_stat.sh

Read ssh's rc unpiped. The session output is committed here as `f1-survival-session.txt`.

## Tests

`python3 -I -B test_f1_survival_stat.py`: 10 tests on planted copies, with the root swapped for a temp dir. They cover:
- all found → 0; one missing → 1; a directory in a file's place → 1; nothing planted → 1, with 9 MISSING;
- a prep path, prep itself, a 10th path, a path outside the root and a `..` path → 2, with nothing stat()ed;
- the staged copy is gone after each run;
- no listing, copying or touching command, and no glob outside the case patterns.

## Result (2026-12-14T06:08:21Z, login24, DIR-GO-F1-SURVIVAL-STAT-20261214; `f1-survival-session.txt`)

**`F1-SURVIVAL :: ALL-FOUND :: listed=9`**, ssh rc 0, with the script's own sha256 632457b4… printed on the node.

| path | bytes |
|---|---:|
| gen5d ar23 npz | 1,619,792 |
| gen5d g18 npz | 1,620,024 |
| gst ar23 | 603,130,246 |
| gst g18 | 597,980,640 |

Every access age is **46.7 days**. Under the 8-week (56-day) access-time purge, the files have about 9 days left, so
untouched they go around **2026-12-23**. Above the director's ~40-day mark, so a copy before then needs its own GO. This
check moved no access time.
