#!/bin/bash
# DIR-RULING-PSCRATCH-INODES-1220 (2), rev 2 (DD rows; eav139, 2026-12-20): delete ONLY <DD>/wrapper and the producer
# worktrees <DD>/producer-<c> of each pinned deploy dir DD. Sent by connect_cleanup.sh as `bash --noprofile --norc -s
# delete` under `env -i`. A DD is <PW>/deploy or <PW>/verify-<UTC>/deploy under $P (a verify deploy: wrapper only, no
# producers). Everything is pinned below as literals: the DD rows (the ROWS block, written by fill_cleanup_rows.py from
# rows.tsv; the same block as list_deploy.sh's) and each child's counts (COUNTS).
# PRECHECK, all rows, before ANY removal (one failure: STOP, nothing removed):
#   each row: M and each producer 40 hex, no DD twice, no producer twice in a row;
#   DD is of one of the two forms, the PW component neither . nor .., no link at PW, verify-<UTC> or DD, each a dir,
#   and realpath(DD) == DD; the sorted children of DD are EXACTLY wrapper plus producer-<c> per pinned c (wrapper alone
#   when producers is empty); wrapper is a dir with a .git DIR and HEAD == the pinned M, and wrapper/.git/worktrees
#   holds exactly as many entries as there are producers (absent counts as 0: a verify deploy has none); each
#   producer-<c> is a dir whose .git is a FILE naming "gitdir: <DD>/wrapper/.git/worktrees/..." and whose HEAD == c;
#   and each child's files, dirs (find -xdev) and DIRTY (git status --porcelain --ignored --untracked-files=all | wc -l)
#   are EXACTLY the COUNTS pinned below from the committed listing (DIRECTOR S1, 2026-12-20; COUNTS='PENDING' until
#   then: refuses).
# Then, per pinned row, producers first and the wrapper last: rm -rf --one-file-system -- "${DD:?}/${NAME:?}".
# Then per DD: REMAINING <n> (ls -A DD | wc -l; 0 expected; DD itself stays). Nothing else under PW is touched (MS139
# smoke: logs/, main/, repeat/ stay, LR 2026-12-20; a verify dir's other files stay).
set -u -o pipefail
[ "$#" -eq 1 ] && [ "$1" = delete ] || { echo "STOP usage: delete"; exit 2; }
export LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
P=/pscratch/sd/j/josephrb
# --- ROWS (written by fill_cleanup_rows.py from rows.tsv; its --check fails on any drift): DD|M|producers
ROWS='/pscratch/sd/j/josephrb/ensemble-ms139-smoke-20261218/deploy|a6acb7ac1ac7bd92d3ce366b986edd267eb50d5c|abdc88c52b909cfc1eb658ae97bd9defc8f640e7 ee299e106ca0a79fc5710666a9bcb3a9587f4677
/pscratch/sd/j/josephrb/ensemble-debug-arraysa-laterals139-20261218T111937Z/deploy|68273e627981993d03c901b6ed918719edbe2532|c1cba7bfb214a82abde5580c72c9ef3c4704e73f
/pscratch/sd/j/josephrb/ensemble-debug-arraysa-seeds139-20261219T215058Z/deploy|543495adca7bd27f5c187d9b810fcba5a470e872|a4fde1d9cae498d39161dd0478de95258db36c69'
# --- end ROWS
# <DD>/<name> | files | dirs | dirty, one row per child, from the committed listing's COUNT and DIRTY lines
COUNTS='PENDING'
ddcheck() {   # ddcheck <DD>: rc 0 iff DD is <P>/<pw>/deploy or <P>/<pw>/verify-<UTC>/deploy, pw neither . nor .., no
              # link at PW, verify-<UTC> or DD, each a dir, and realpath(DD) == DD
  local dd=$1 n pw vd=
  [[ $dd =~ ^"$P"/([A-Za-z0-9_][A-Za-z0-9._-]*)(/verify-[0-9]{8}T[0-9]{6}Z)?/deploy$ ]] || return 1
  n=${BASH_REMATCH[1]}
  case "$n" in .|..) return 1 ;; esac
  pw=$P/$n
  [ -n "${BASH_REMATCH[2]}" ] && vd=$pw${BASH_REMATCH[2]}
  [ ! -L "$pw" ] && [ -d "$pw" ] || return 1
  [ -z "$vd" ] || { [ ! -L "$vd" ] && [ -d "$vd" ]; } || return 1
  [ ! -L "$dd" ] && [ -d "$dd" ] || return 1
  [ "$(realpath -e -- "$dd" 2>/dev/null)" = "$dd" ]
}
rowcheck() {  # rowcheck <M> <producers>: rc 0 iff M and each producer are 40 hex and no producer repeats (pure bash)
  local c seen=" "
  [[ $1 =~ ^[0-9a-f]{40}$ ]] || return 1
  for c in $2; do
    [[ $c =~ ^[0-9a-f]{40}$ ]] || return 1
    [[ $seen == *" $c "* ]] && return 1
    seen+="$c "
  done
  return 0
}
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
# --- precheck (all rows; no removal yet)
[ "$COUNTS" != PENDING ] || stop "the listing's counts are not pinned yet (COUNTS is PENDING)"
[ -z "$(cut -d'|' -f1 <<< "$ROWS" | sort | uniq -d)" ] || stop "a DD is listed twice in ROWS"
while IFS='|' read -r DD M PRODS; do
  rowcheck "$M" "$PRODS" || stop "the row for $DD is malformed (M or a producer not 40 hex, or a producer twice)"
  ddcheck "$DD" || stop "$DD is not <PW>/deploy or <PW>/verify-<UTC>/deploy, or is missing or a link"
  want=$( { echo wrapper; for c in $PRODS; do echo "producer-$c"; done; } | sort | tr '\n' ' ')
  have=$(find "$DD" -mindepth 1 -maxdepth 1 -printf '%f\n' | sort | tr '\n' ' ') || stop "cannot list $DD"
  [ "$have" = "$want" ] || stop "$DD holds [$have], not exactly [$want]"
  W=$DD/wrapper
  [ ! -L "$W" ] && [ -d "$W" ] && [ ! -L "$W/.git" ] && [ -d "$W/.git" ] || stop "$W is not a clone (a dir with a .git dir)"
  [ "$(head_of "$W")" = "$M" ] || stop "$W HEAD is not $M"
  np=$(wc -w <<< "$PRODS")
  if [ -e "$W/.git/worktrees" ] || [ -L "$W/.git/worktrees" ]; then
    [ ! -L "$W/.git/worktrees" ] && [ -d "$W/.git/worktrees" ] || stop "$W/.git/worktrees is not a dir"
    nw=$(find "$W/.git/worktrees" -mindepth 1 -maxdepth 1 | wc -l) || stop "cannot list $W/.git/worktrees"
  else
    nw=0
  fi
  [ "$nw" -eq "$np" ] || stop "$W/.git/worktrees holds $nw entries, not the $np pinned producers"
  for c in $PRODS; do
    Q=$DD/producer-$c
    [ ! -L "$Q" ] && [ -d "$Q" ] && [ ! -L "$Q/.git" ] && [ -f "$Q/.git" ] || stop "$Q is not a worktree (a dir with a .git file)"
    g=$(head -c 4096 "$Q/.git" | head -n 1)
    [[ $g == "gitdir: $W/.git/worktrees/"* ]] || stop "$Q/.git does not name a worktree of $W"
    [ "$(head_of "$Q")" = "$c" ] || stop "$Q HEAD is not $c"
  done
  for NAME in wrapper $(for c in $PRODS; do echo "producer-$c"; done); do
    X=$DD/$NAME
    want_c=$(pinned "$X") || stop "$X has no single COUNTS row"
    have_c=$(measure "$X") || stop "cannot measure $X"
    [ "$have_c" = "$want_c" ] || stop "$X files/dirs/dirty are [$have_c], not the listed [$want_c]"
  done
  echo "PRECHECK OK $DD [$want]"
done <<< "$ROWS"
# --- removals: producers first, the wrapper last; each a pinned DD literal plus a pinned name
while IFS='|' read -r DD M PRODS; do
  for NAME in $(for c in $PRODS; do echo "producer-$c"; done) wrapper; do
    rm -rf --one-file-system -- "${DD:?}/${NAME:?}" || stop "rm ${DD}/${NAME} failed"
    [ ! -e "${DD}/${NAME}" ] && [ ! -L "${DD}/${NAME}" ] || stop "${DD}/${NAME} still exists"
    echo "REMOVED ${DD}/${NAME}"
  done
  n=$(ls -A "${DD:?}" | wc -l) || stop "cannot count ${DD}"
  echo "REMAINING $n ${DD}"
done <<< "$ROWS"
echo "end=$(date -u +%FT%TZ) rc=0"
