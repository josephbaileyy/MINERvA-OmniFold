#!/bin/bash
# DIR-RULING-PSCRATCH-INODES-1220 (2): delete ONLY <PW>/deploy/wrapper and the producer worktrees under <PW>/deploy, in
# the pinned PWs. Rev 2 (S0F2-WRAPPER-RM-1221): ONE PW, the s0f run-2 work dir, whose deploy holds only the wrapper
# clone (no producers); the logic is rev 1's, unchanged. Sent by connect_cleanup.sh as `bash --noprofile --norc -s delete` under `env -i`.
# Everything is pinned below as literals: the PWs, each wrapper's deploy M, and each PW's exact deploy children.
# PRECHECK, all pinned PWs, before ANY removal (one failure: STOP, nothing removed):
#   PW and PW/deploy are real dirs (no link); the sorted children of PW/deploy are EXACTLY the pinned names;
#   wrapper is a dir with a .git DIR and HEAD == the pinned M; each producer-<c> is a dir whose .git is a FILE
#   naming "gitdir: <PW>/deploy/wrapper/.git/worktrees/..." and whose HEAD == c; and each child's files, dirs
#   (find -xdev) and DIRTY (git status --porcelain --ignored --untracked-files=all | wc -l) are EXACTLY the COUNTS
#   pinned below from the committed listing (DIRECTOR S1, 2026-12-20). Rev 2: from receipts/list-20261221T122848Z
#   (s.out sha256 505e0aad..., GO-S0F2-WRM-LIST-1221; cov2d verify 12-21 12:3xZ: wrapper 54292 files / 6320 dirs, DIRTY 0);
#   rev 1's rows came from receipts/list-20261220T113914Z (cov2d sha256 093b9c19...).
# Then, per pinned row, producers first and the wrapper last: rm -rf --one-file-system -- "${PW:?}/deploy/${NAME:?}".
# Then per PW: REMAINING <n> (ls -A PW/deploy | wc -l; 0 expected; PW/deploy itself stays). Nothing else under PW
# is touched (rev 2: the rest of TOP2r/work and of TOP2r stays; DESIGN 3527def8 NOT TOUCHED).
set -u -o pipefail
[ "$#" -eq 1 ] && [ "$1" = delete ] || { echo "STOP usage: delete"; exit 2; }
export LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
# PW | deploy M of its wrapper | the producer commits of its worktrees (space-separated)
ROWS='/pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213/work|d2d4128621ac4ed5d81027e4fd5f9d7156db28b7|'
# <PW>/deploy/<name> | files | dirs | dirty, one row per child, from the committed listing's COUNT and DIRTY lines
COUNTS='/pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213/work/deploy/wrapper|54292|6320|0'
measure() {   # measure <child dir>: "<files> <dirs> <dirty>"
  local f d k
  f=$(find "$1" -xdev ! -type d | wc -l) && d=$(find "$1" -xdev -type d | wc -l) \
    && k=$(git -c core.hooksPath=/dev/null -C "$1" status --porcelain --ignored --untracked-files=all | wc -l) || return 1
  echo "$f $d $k"
}
pinned() {    # pinned <child dir>: its ONE COUNTS row as "<files> <dirs> <dirty>" (rc 1 if none or several)
  awk -F'|' -v p="$1" '$1 == p {n++; r = $2 " " $3 " " $4} END {if (n == 1) print r; else exit 1}' <<< "$COUNTS"
}
head_of() { git -c core.hooksPath=/dev/null -C "$1" rev-parse HEAD 2>/dev/null; }
# --- precheck (all PWs; no removal yet)
[ "$COUNTS" != PENDING ] || stop "the listing's counts are not pinned yet (COUNTS is PENDING)"
while IFS='|' read -r PW M PRODS; do
  DD=$PW/deploy
  [ ! -L "$PW" ] && [ -d "$PW" ] && [ ! -L "$DD" ] && [ -d "$DD" ] || stop "$DD is missing or a link"
  want=$( { echo wrapper; for c in $PRODS; do echo "producer-$c"; done; } | sort | tr '\n' ' ')
  have=$(find "$DD" -mindepth 1 -maxdepth 1 -printf '%f\n' | sort | tr '\n' ' ') || stop "cannot list $DD"
  [ "$have" = "$want" ] || stop "$DD holds [$have], not exactly [$want]"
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
    want_c=$(pinned "$X") || stop "$X has no single COUNTS row"
    have_c=$(measure "$X") || stop "cannot measure $X"
    [ "$have_c" = "$want_c" ] || stop "$X files/dirs/dirty are [$have_c], not the listed [$want_c]"
  done
  echo "PRECHECK OK $DD [$want]"
done <<< "$ROWS"
# --- removals: producers first, the wrapper last; each a pinned PW literal plus a pinned name
while IFS='|' read -r PW M PRODS; do
  for NAME in $(for c in $PRODS; do echo "producer-$c"; done) wrapper; do
    rm -rf --one-file-system -- "${PW:?}/deploy/${NAME:?}" || stop "rm ${PW}/deploy/${NAME} failed"
    [ ! -e "${PW}/deploy/${NAME}" ] && [ ! -L "${PW}/deploy/${NAME}" ] || stop "${PW}/deploy/${NAME} still exists"
    echo "REMOVED ${PW}/deploy/${NAME}"
  done
  n=$(ls -A "${PW:?}/deploy" | wc -l) || stop "cannot count ${PW}/deploy"
  echo "REMAINING $n ${PW}/deploy"
done <<< "$ROWS"
echo "end=$(date -u +%FT%TZ) rc=0"
