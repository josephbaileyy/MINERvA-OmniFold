#!/bin/bash
# DIR-RULING-PSCRATCH-INODES-1220 (2), rev 2 (DD rows; eav139, 2026-12-20): the READ-ONLY, count-only listing of the
# pinned deploy dirs (DD). Sent by connect_cleanup.sh as `bash --noprofile --norc -s list` under `env -i`. It writes
# nothing and prints no file's contents or names below DD's children: only counts, the wrapper's HEAD commit and, per
# git child, the number of status lines (computing them reads the tree; GIT_OPTIONAL_LOCKS=0 keeps it from writing the
# index). It touches no path outside the DD literals of the ROWS block (fill_cleanup_rows.py, from rows.tsv; the same
# block as delete_deploy.sh's). A DD is <PW>/deploy or <PW>/verify-<UTC>/deploy under $P, with no link at PW, at
# verify-<UTC> or at DD, and realpath(DD) == DD.
#   DD <DD>
#   CHILD <name> <dir|file|link|other> <dir-with-.git|file-.git|none>     every direct child of DD, sorted
#   COUNT <name> <files> <dirs>                                           find -xdev counts (dirs include the child)
#   DIRTY <name> <n|nogit>               once per CHILD, after its COUNT: for a git dir, git status --porcelain
#                                        --ignored --untracked-files=all | wc -l; else nogit
#                                        (GIT_OPTIONAL_LOCKS=0: status takes no lock and never rewrites the index)
#   HEAD <sha>                                                            git -C <DD>/wrapper rev-parse HEAD
#   end=<UTC> rc=<0|1>                rc 1: a bad row, a DD not of the two forms, missing or behind a link, or an odd name
set -u -o pipefail
[ "$#" -eq 1 ] && [ "$1" = list ] || { echo "STOP usage: list"; exit 2; }
export LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
P=/pscratch/sd/j/josephrb
# --- ROWS (written by fill_cleanup_rows.py from rows.tsv; its --check fails on any drift): DD|M|producers
ROWS='/pscratch/sd/j/josephrb/ensemble-ms139-smoke-20261218/deploy|a6acb7ac1ac7bd92d3ce366b986edd267eb50d5c|abdc88c52b909cfc1eb658ae97bd9defc8f640e7 ee299e106ca0a79fc5710666a9bcb3a9587f4677
/pscratch/sd/j/josephrb/ensemble-debug-arraysa-laterals139-20261218T111937Z/deploy|68273e627981993d03c901b6ed918719edbe2532|c1cba7bfb214a82abde5580c72c9ef3c4704e73f
/pscratch/sd/j/josephrb/ensemble-debug-arraysa-seeds139-20261219T215058Z/deploy|543495adca7bd27f5c187d9b810fcba5a470e872|a4fde1d9cae498d39161dd0478de95258db36c69'
# --- end ROWS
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
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
rc=0
[ -z "$(cut -d'|' -f1 <<< "$ROWS" | sort | uniq -d)" ] || { echo "BAD-ROWS a DD is listed twice"; rc=1; }
while IFS='|' read -r DD M PRODS; do
  echo "DD $DD"
  rowcheck "$M" "$PRODS" || { echo "BAD-ROW $DD"; rc=1; continue; }
  if ! ddcheck "$DD"; then echo "MISSING-OR-LINK $DD"; rc=1; continue; fi
  while IFS= read -r -d '' p; do
    n=${p##*/}
    if ! [[ $n =~ ^[A-Za-z0-9._-]+$ ]]; then echo "CHILD-ODDNAME (not printed)"; rc=1; continue; fi
    if [ -L "$p" ]; then t=link; elif [ -d "$p" ]; then t=dir; elif [ -f "$p" ]; then t=file; else t=other; fi
    if [ -L "$p/.git" ]; then g=none; elif [ -d "$p/.git" ]; then g=dir-with-.git; elif [ -f "$p/.git" ]; then g=file-.git; else g=none; fi
    echo "CHILD $n $t $g"
    if [ "$t" = dir ]; then
      f=$(find "$p" -xdev ! -type d | wc -l) && d=$(find "$p" -xdev -type d | wc -l) || { echo "COUNT $n unreadable"; rc=1; continue; }
      echo "COUNT $n $f $d"
    fi
    if [ "$t" = dir ] && [ "$g" != none ]; then
      k=$(git -c core.hooksPath=/dev/null -C "$p" status --porcelain --ignored --untracked-files=all | wc -l) \
        || { echo "DIRTY $n unreadable"; rc=1; continue; }
      echo "DIRTY $n $k"
    else
      echo "DIRTY $n nogit"
    fi
  done < <(find "$DD" -mindepth 1 -maxdepth 1 -print0 | sort -z)
  if [ -d "$DD/wrapper/.git" ] && [ ! -L "$DD/wrapper" ]; then
    echo "HEAD $(git -c core.hooksPath=/dev/null -C "$DD/wrapper" rev-parse HEAD 2>/dev/null || echo unreadable)"
  fi
done <<< "$ROWS"
echo "end=$(date -u +%FT%TZ) rc=$rc"
exit "$rc"
