#!/bin/bash
# DIR-RULING-PSCRATCH-INODES-1220 (2): delete ONLY <PW>/deploy/wrapper and the producer worktrees under <PW>/deploy, in
# the pinned PWs. Rev 9 (CLEANUP9-REV-1222): THREE PWs: set A batch 3's STOPPED submit of 2026-12-22 (jobs 63695598,
# 63695600, 63695602, all cancelled before they started; the wrapper clone plus ONE producer worktree), the first seeds debug of
# 2026-12-12 (job 63049284; the wrapper clone plus ONE producer worktree) and ll5d-pilot-part's re-smoke of 2026-12-11, whose login
# refused before any job (the wrapper clone only). Batch 3's live run, ensemble-arraysa-setA139b3-20261222T165400Z, and the seeds
# debug on ops' keep-list, ensemble-debug-arraysa-seeds-20261219T130718Z, are other PWs and no rows.
# Sent by connect_cleanup.sh as `bash --noprofile --norc -s delete` under `env -i`.
# Everything is pinned below as literals: the PWs, each wrapper's deploy M, and each PW's exact deploy children.
# PRECHECK, all pinned PWs, before ANY removal (one failure: STOP, nothing removed):
#   PW and PW/deploy are real dirs (no link); the sorted children of PW/deploy are EXACTLY the pinned names;
#   wrapper is a dir with a .git DIR and HEAD == the pinned M; each producer-<c> is a dir whose .git is a FILE
#   naming "gitdir: <PW>/deploy/wrapper/.git/worktrees/..." and whose HEAD == c; and each child's files, dirs
#   (find -xdev) and DIRTY (git status --porcelain --ignored --untracked-files=all | wc -l) are EXACTLY the COUNTS
#   pinned below from the committed listing (DIRECTOR S1, 2026-12-20). Rev 9: its five rows are
#   from receipts/list-20261222T201128Z (575c9607...); rev 8's four rows came from receipts/list-20261222T160250Z (9bfc65fa...); rev 7's six rows came from receipts/list-20261222T151416Z (fe496261...); rev 4's four rows came from receipts/list-20261221T230754Z,
#   rev 2's row came from receipts/list-20261221T122848Z (505e0aad...), rev 1's from receipts/list-20261220T113914Z.
#   LOCKED (rev 9; rev 8's delete stopped half-way at a copy another run had write-locked): PW/deploy itself and every directory
#   under each pinned child must be ours and u=rwx, because rm needs both in every directory it empties; any other
#   count, or a count that cannot be made, STOPs here, with nothing removed.
# KEEP (rev 4; U139-WEIGHTS-KEEP-1221, CENSUS-KEEP-ROUTE): the production and central PWs below hold per-event columns
#   and are never a deletion target. keep_guard STOPs, for every ROWS PW and its deploy BEFORE the COUNTS check and the
#   precheck, and again for each removal target just before its rm, if the path is not absolute and canonical, is or
#   lies inside a KEEP path, contains one, or resolves (realpath -e) to one or into one. Rev 5 (the outside review of
#   #2519): also if a KEEP path resolves to a place inside it (D2), and if any of these paths cannot be resolved for a
#   reason other than being absent (D4: a dangling link, a link loop, a permission or I/O error).
# Then, per pinned row, producers first and the wrapper last: rm -rf --one-file-system -- "${PW:?}/deploy/${NAME:?}".
# Then per PW: REMAINING <n> (ls -A PW/deploy | wc -l; not 0 STOPs, rev 5 D11; PW/deploy itself stays). Nothing else under PW
# is touched (each PW's debug/, first/, main/, repeat/, logs/, tables/ and the rest stay).
set -u -o pipefail
[ "$#" -eq 1 ] && [ "$1" = delete ] || { echo "STOP usage: delete"; exit 2; }
export LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
KEEP='/pscratch/sd/j/josephrb/ensemble-refree-leg-20261211
/pscratch/sd/j/josephrb/ensemble-arraysa-universes139-20261221T031354Z
/pscratch/sd/j/josephrb/ensemble-arraysa-seeds-20261219T135543Z
/pscratch/sd/j/josephrb/ensemble-arraysa-seeds139-20261219T223544Z
/pscratch/sd/j/josephrb/ensemble-arraysa-laterals139-20261218T142603Z
/pscratch/sd/j/josephrb/ensemble-arraysa-periods139-20261219T061733Z'
resolve() {   # resolve <path>: its real path; nothing, rc 0, if it is absent; rc 1 if it cannot be resolved
  local r
  if r=$(realpath -e -- "$1" 2>&1); then printf '%s\n' "$r"; return 0; fi
  [[ $r == *": No such file or directory" ]] && [ ! -e "$1" ] && [ ! -L "$1" ]
}
keep_guard() {   # keep_guard <path>: STOP unless the path is clear of every KEEP path (see the header)
  local p=$1 k q rp rk
  case "$p" in /*) ;; *) stop "KEEP: $p is not an absolute path" ;; esac
  case "$p" in *//*|*/./*|*/../*|*/.|*/..|*/) stop "KEEP: $p is not a canonical path" ;; esac
  rp=$(resolve "$p") || stop "KEEP: $p cannot be resolved"
  rp=${rp:-$p}
  while IFS= read -r k; do
    for q in "$p" "$rp"; do
      case "$q" in "$k"|"$k"/*) stop "KEEP: $p is or lies inside KEEP $k" ;; esac
      case "$k" in "$q"/*) stop "KEEP: $p contains KEEP $k" ;; esac
    done
    rk=$(resolve "$k") || stop "KEEP: KEEP $k cannot be resolved"
    [ -n "$rk" ] || continue
    case "$rp" in "$rk"|"$rk"/*) stop "KEEP: $p resolves into KEEP $k" ;; esac
    case "$rk" in "$rp"/*) stop "KEEP: KEEP $k resolves inside $p" ;; esac
  done <<< "$KEEP"
}
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
# PW | deploy M of its wrapper | the producer commits of its worktrees (space-separated)
ROWS='/pscratch/sd/j/josephrb/ensemble-arraysa-setA139b3-20261222T164136Z|9a61ac61e52052be80f1fa7af31ea56bcf5b5864|1a08792570e688c0ff428a5d0c57848559b49531
/pscratch/sd/j/josephrb/ensemble-debug-arraysa-seeds-20261212T021001Z|f0fdc911aaf4b631ab58e8b3cacd925991b4a42e|4231b14de5ea693e92cb31b1358a816b5c2f6625
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke-20261211|077bb06057cf782498efcfa30556b1f1d4f90e5f|'
# <PW>/deploy/<name> | files | dirs | dirty, one row per child, from the committed listing's COUNT and DIRTY lines
COUNTS='/pscratch/sd/j/josephrb/ensemble-arraysa-setA139b3-20261222T164136Z/deploy/producer-1a08792570e688c0ff428a5d0c57848559b49531|1147|107|0
/pscratch/sd/j/josephrb/ensemble-arraysa-setA139b3-20261222T164136Z/deploy/wrapper|16700|2041|0
/pscratch/sd/j/josephrb/ensemble-debug-arraysa-seeds-20261212T021001Z/deploy/producer-4231b14de5ea693e92cb31b1358a816b5c2f6625|23980|2235|0
/pscratch/sd/j/josephrb/ensemble-debug-arraysa-seeds-20261212T021001Z/deploy/wrapper|49529|5348|0
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke-20261211/deploy/wrapper|48687|5150|0'
measure() {   # measure <child dir>: "<files> <dirs> <dirty>"
  local f d k
  f=$(find "$1" -xdev ! -type d | wc -l) && d=$(find "$1" -xdev -type d | wc -l) \
    && k=$(git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$1" status --porcelain --ignored --untracked-files=all | wc -l) || return 1
  echo "$f $d $k"
}
locked() {    # locked <dir> [find options]: how many of its directories are not ours or not open to us (u=rwx)
  find "$1" -xdev "${@:2}" -type d ! \( -user "$(id -u)" -perm -u=rwx \) | wc -l
}
pinned() {    # pinned <child dir>: its ONE COUNTS row as "<files> <dirs> <dirty>" (rc 1 if none or several)
  awk -F'|' -v p="$1" '$1 == p {n++; r = $2 " " $3 " " $4} END {if (n == 1) print r; else exit 1}' <<< "$COUNTS"
}
head_of() { git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$1" rev-parse HEAD 2>/dev/null; }
# --- KEEP, before anything else
while IFS='|' read -r PW M PRODS; do keep_guard "$PW"; keep_guard "$PW/deploy"; done <<< "$ROWS"
# --- precheck (all PWs; no removal yet)
[ "$COUNTS" != PENDING ] || stop "the listing's counts are not pinned yet (COUNTS is PENDING)"
while IFS='|' read -r PW M PRODS; do
  DD=$PW/deploy
  [ ! -L "$PW" ] && [ -d "$PW" ] && [ ! -L "$DD" ] && [ -d "$DD" ] || stop "$DD is missing or a link"
  want=$( { echo wrapper; for c in $PRODS; do echo "producer-$c"; done; } | sort | tr '\n' ' ')
  have=$(find "$DD" -mindepth 1 -maxdepth 1 -printf '%f\n' | sort | tr '\n' ' ') || stop "cannot list $DD"
  [ "$have" = "$want" ] || stop "$DD holds [$have], not exactly [$want]"
  l=$(locked "$DD" -maxdepth 0) || stop "$DD cannot be checked for write permission"
  [ "$l" = 0 ] || stop "$DD is LOCKED: it is not ours or not writable"
  W=$DD/wrapper
  [ ! -L "$W" ] && [ -d "$W" ] && [ ! -L "$W/.git" ] && [ -d "$W/.git" ] || stop "$W is not a clone (a dir with a .git dir)"
  [ "$(head_of "$W")" = "$M" ] || stop "$W HEAD is not $M"
  for c in $PRODS; do
    P=$DD/producer-$c
    [ ! -L "$P" ] && [ -d "$P" ] && [ ! -L "$P/.git" ] && [ -f "$P/.git" ] || stop "$P is not a worktree (a dir with a .git file)"
    g=$(head -c 4096 "$P/.git" | head -n 1)
    [[ $g == "gitdir: $W/.git/worktrees/"* ]] || stop "$P/.git does not name a worktree of $W"
    [ "$(head_of "$P")" = "$c" ] || stop "$P HEAD is not $c"
  done
  for NAME in wrapper $(for c in $PRODS; do echo "producer-$c"; done); do
    X=$DD/$NAME
    l=$(locked "$X") || stop "$X cannot be checked for write permission"
    [ "$l" = 0 ] || stop "$X is LOCKED: $l of its directories are not ours or not writable"
    want_c=$(pinned "$X") || stop "$X has no single COUNTS row"
    have_c=$(measure "$X") || stop "cannot measure $X"
    [ "$have_c" = "$want_c" ] || stop "$X files/dirs/dirty are [$have_c], not the listed [$want_c]"
  done
  echo "PRECHECK OK $DD [$want]"
done <<< "$ROWS"
# --- removals: producers first, the wrapper last; each a pinned PW literal plus a pinned name
while IFS='|' read -r PW M PRODS; do
  for NAME in $(for c in $PRODS; do echo "producer-$c"; done) wrapper; do
    keep_guard "${PW:?}/deploy/${NAME:?}"
    rm -rf --one-file-system -- "${PW:?}/deploy/${NAME:?}" || stop "rm ${PW}/deploy/${NAME} failed"
    [ ! -e "${PW}/deploy/${NAME}" ] && [ ! -L "${PW}/deploy/${NAME}" ] || stop "${PW}/deploy/${NAME} still exists"
    echo "REMOVED ${PW}/deploy/${NAME}"
  done
  n=$(ls -A "${PW:?}/deploy" | wc -l) || stop "cannot count ${PW}/deploy"
  echo "REMAINING $n ${PW}/deploy"
  [ "$n" -eq 0 ] || stop "$n children remain under ${PW}/deploy"
done <<< "$ROWS"
echo "end=$(date -u +%FT%TZ) rc=0"
