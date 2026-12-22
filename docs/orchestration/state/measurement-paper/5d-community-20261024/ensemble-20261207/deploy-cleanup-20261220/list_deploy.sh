#!/bin/bash
# DIR-RULING-PSCRATCH-INODES-1220 (2); rev 8: the READ-ONLY, count-only listing of three finished deploy dirs: periodsfix's
# production PW (the wrapper clone at its M and one producer worktree) and eav139's two class verifies of setA139 batch 1
# (a wrapper clone each, no producer).
# Sent by connect_cleanup.sh as `bash --noprofile --norc -s list` under `env -i`. It writes nothing and prints no
# file's contents or names below DD's children: only counts, the wrapper's HEAD commit and, per git child, the number of
# status lines (computing them reads the tree; GIT_OPTIONAL_LOCKS=0 keeps it from writing the index). It
# touches no path outside the two literal "<PW>/deploy" dirs below.
#   DD <PW>/deploy
#   CHILD <name> <dir|file|link|other> <dir-with-.git|file-.git|none>     every direct child of DD, sorted
#   COUNT <name> <files> <dirs>                                           find -xdev counts (dirs include the child)
#   DIRTY <name> <n|nogit>               once per CHILD, after its COUNT: for a git dir, git status --porcelain
#                                        --ignored --untracked-files=all | wc -l; else nogit
#                                        (GIT_OPTIONAL_LOCKS=0: status takes no lock and never rewrites the index)
#   HEAD <sha>                                                            git -C <DD>/wrapper rev-parse HEAD
#   end=<UTC> rc=<0|1>                                                    rc 1: a DD missing or a link, or an odd name
set -u -o pipefail
[ "$#" -eq 1 ] && [ "$1" = list ] || { echo "STOP usage: list"; exit 2; }
export LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
rc=0
for PW in /pscratch/sd/j/josephrb/ensemble-arraysa-periodsfix-20261222T132828Z \
          /pscratch/sd/j/josephrb/ensemble-arraysa-setA139-20261222T091021Z/verify-20261222T113648Z \
          /pscratch/sd/j/josephrb/ensemble-arraysa-setA139-20261222T091021Z/verify-20261222T145133Z; do
  DD=$PW/deploy
  echo "DD $DD"
  if [ -L "$PW" ] || [ ! -d "$PW" ] || [ -L "$DD" ] || [ ! -d "$DD" ]; then echo "MISSING-OR-LINK $DD"; rc=1; continue; fi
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
done
echo "end=$(date -u +%FT%TZ) rc=$rc"
exit "$rc"
