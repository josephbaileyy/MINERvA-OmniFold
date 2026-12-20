# Connect mutants F7–F13 at dce417ff (2026-12-19, targeted)

- Slot: FLEET slot 1. The ops GO was at 01:32:03Z, gated on DIR-OK-F0-B-DRIVER-MUTANTS, which names fetch_f0.sh e7ffeeb1,
  connect_f0.sh ea8d6d5d and login_f0.sh 31494c33 (unchanged). START and END rows are in hub/mutant-slots.txt (lane eav139).
- Driver: `tests/mutants_f0_connect.py`, sha256 2fe6cb6407b17d1d18b3dfa4b22ebbe9b320e4fda395a30f02cc91f9e9bd9ce6, run as
  `python3 -I tests/mutants_f0_connect.py --only F7-rr-linked-outdir-listed,F8-rr-plain-unchecked,F9-rr-64k-read,F10-rr-no-size-limit,F11-rr-bytes-uncounted,F12-rr-json-not-read,F13-rr-absent-outdir-skipped`
  from `launch/`. The checkout was a detached mirror at dce417ff3a24914960d55313b3f4e2d54d464019 (porcelain 0 before
  and after, removed after), with nice 19, BLAS threads 1 and a private TMPDIR.
- Run: pid 2704050, start 2026-12-19T01:39:47Z, end 2026-12-19T01:47:02Z. It ran serially, after the pre-verdict run
  (../../../gates/mutant-runs/20261219-dce417ff/README.txt).
- Result (`connect-F7-F13-dce417ff.txt`, verbatim): LIVE rc=0 and BASELINE rc=0, with skips 0 each.
  MUTANTS killed=7/7, survivors none.
- What F7–F13 cover: the (B) run-record block that DIR-RULING-F0-D02-SCOPE-1219 added to fetch_f0.sh. That is:
  - a linked out dir that is listed;
  - plain() not checked;
  - a 64 KiB record that is read;
  - no size limit;
  - bytes not counted;
  - the ensemble-union json not read;
  - an absent out dir that is reported SKIPPED.
- F1–F6 were not re-run. The last full connect run is ../20261218-149162e1-plus-94b3de67/connect-full-run-149162e1.txt
  (killed=59/59). Since 149162e1, fetch_f0.sh has changed only by dce417ff's 17-line insertion, with 0 lines removed
  (`git diff 89e1c5fb6 dce417ff3`). connect_f0.sh and login_f0.sh changed only in pin lines: SL_SHA and a SHA256 row at
  e1f529475, and SF_SHA at dce417ff.
